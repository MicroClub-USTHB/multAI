"""A member leaves: their whole account, or only their face.

Both undo what the matching did with their face and settle the group photos
that were waiting for their answer:

- others are still asked: the photo waits for them;
- everyone left has accepted: it goes out, as for anyone in it who is not a
  member;
- nobody is left: it stays as it was.

A photo they refused never goes out because they left: while they are a member
their refusal stands, and once the account is gone the request to remove it
stays open until the team decides (HoldReviewsRefusedByMember).

Everything in the database is one transaction, committed here and not at the
end of the request: FastAPI commits after the answer is sent, and the caches
and files must only go once the rows are really gone, before the app reads the
account again.

Event photos belong to the event and stay, including those the member sent and
the team accepted.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.constant import RedisKey
from app.core.exceptions import AppException
from app.core.logger import logger
from app.core.securite import verify_password
from app.infra.redis import RedisClient
from app.service.photo_approval import PhotoApprovalService
from app.service.session import SessionService
from app.service.staged_upload_storage import StagedUploadStorageService
from app.service.user_notification import UserNotificationService
from app.service.users import AuthService
from db.generated import member_uploads as member_upload_queries
from db.generated import photo_approvals as photo_approval_queries
from db.generated import photo_faces as photo_face_queries
from db.generated import photo_reviews as photo_review_queries
from db.generated import photos as photo_queries
from db.generated import session as session_queries
from db.generated import user as user_queries
from db.generated.models import User


class AccountDeletionService:
    def __init__(
        self,
        *,
        conn: AsyncConnection,
        redis: RedisClient,
        user_querier: user_queries.AsyncQuerier,
        session_querier: session_queries.AsyncQuerier,
        photo_querier: photo_queries.AsyncQuerier,
        photo_face_querier: photo_face_queries.AsyncQuerier,
        photo_approval_querier: photo_approval_queries.AsyncQuerier,
        photo_review_querier: photo_review_queries.AsyncQuerier,
        member_upload_querier: member_upload_queries.AsyncQuerier,
        photo_approval_service: PhotoApprovalService,
        notification_service: UserNotificationService,
        auth_service: AuthService,
        storage: StagedUploadStorageService,
    ) -> None:
        self._conn = conn
        self._redis = redis
        self._users = user_querier
        self._sessions = session_querier
        self._photos = photo_querier
        self._faces = photo_face_querier
        self._approvals = photo_approval_querier
        self._reviews = photo_review_querier
        self._uploads = member_upload_querier
        self._approval_service = photo_approval_service
        self._notifications = notification_service
        self._auth = auth_service
        self._storage = storage

    async def check_password(self, user_id: UUID, password: str | None) -> None:
        """Accounts that only sign in with MCID have no password to give."""
        user = await self._users.get_user_by_id(id=user_id)
        if user is None:
            raise AppException.not_found("User not found")
        if user.hashed_password is None:
            return
        if not password:
            raise AppException.bad_request("Enter your password to delete your account")
        # 403, not 401: the session is fine, and the PWA would refresh it.
        if not verify_password(password, user.hashed_password):
            raise AppException.forbidden("Wrong password")

    async def delete_account(self, user_id: UUID) -> User:
        user = await self._lock(user_id)
        session_ids = [
            s.id async for s in self._sessions.list_sessions_by_user(user_id=user_id)
        ]
        staged_files = [
            key
            async for key in self._uploads.list_pending_member_upload_keys(
                user_id=user_id
            )
        ]
        await self._reviews.hold_reviews_refused_by_member(user_id=user_id)
        waiting = await self._drop_pending_approvals(user_id)
        # Everything else of theirs goes with the row (ON DELETE CASCADE).
        await self._users.delete_user(id=user_id)
        await self._settle(waiting)
        await self._conn.commit()

        for session_id in session_ids:
            await SessionService.delete_session_cache(
                redis=self._redis, session_id=session_id
            )
        await self._forget_onboarded(user_id)
        for key in staged_files:
            await self._delete_file(key)
        if user.avatar_key:
            await self._auth.delete_avatar_bytes(avatar_key=user.avatar_key)
        logger.info(
            "Account %s deleted: %d session(s), %d group photo(s) no longer "
            "waiting for them, %d staged file(s)",
            user_id,
            len(session_ids),
            len(waiting),
            len(staged_files),
        )
        return user

    async def delete_face(self, user_id: UUID) -> None:
        """Safe to repeat: without a face there is nothing left to undo."""
        await self._lock(user_id)
        await self._users.clear_user_embedding(id=user_id)
        own_photos = [
            face_id
            async for face_id in self._faces.delete_face_matches_for_user(
                user_id=user_id
            )
        ]
        waiting = await self._drop_pending_approvals(user_id)
        for photo_id in waiting:
            await self._notifications.mark_photo_approval_read(
                user_id=user_id, photo_id=photo_id
            )
        await self._settle(waiting)
        await self._conn.commit()

        await self._forget_onboarded(user_id)
        logger.info(
            "Face of user %s removed: %d own photo(s) unlinked, %d group "
            "photo(s) no longer waiting for them",
            user_id,
            len(own_photos),
            len(waiting),
        )

    async def _lock(self, user_id: UUID) -> User:
        # The photos before the member: someone answering one of them holds
        # it and may be about to write a notification to this member.
        await self._users.lock_deletions()
        waiting = [
            photo_id
            async for photo_id in self._approvals.list_pending_approval_photo_ids_for_user(
                user_id=user_id, event_id=None
            )
        ]
        await self._photos.lock_photos(photo_ids=waiting)
        user = await self._users.get_user_by_id_for_update(id=user_id)
        if user is None:
            raise AppException.not_found("User not found")
        return user

    async def _drop_pending_approvals(self, user_id: UUID) -> list[UUID]:
        return [
            photo_id
            async for photo_id in self._approvals.delete_pending_approvals_for_user(
                user_id=user_id
            )
        ]

    async def _settle(self, photo_ids: list[UUID]) -> None:
        for photo_id in photo_ids:
            await self._approval_service.settle(photo_id, publish_if_nobody_left=False)

    # The rows are gone by now: a cache or a file that resists must not turn
    # the deletion into an error.

    async def _forget_onboarded(self, user_id: UUID) -> None:
        try:
            await self._redis.delete(
                RedisKey.UserOnboarded.value.format(user_id=user_id)
            )
        except Exception as exc:
            logger.warning("Could not drop the face cache of %s: %s", user_id, exc)

    async def _delete_file(self, key: str) -> None:
        try:
            await self._storage.delete_storage_key(key)
        except Exception as exc:
            logger.warning("Could not delete %s: %s", key, exc)
