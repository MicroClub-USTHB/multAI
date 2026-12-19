"""
Unit tests for PhotoApprovalService.

All queriers and the storage service are mocked — no live infrastructure.
Tests cover: approve/reject/pending decision logic, storage cleanup on rejection,
audit logging, and error resilience.
"""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.exceptions import HTTPException

from app.service.photo_approval import PhotoApprovalService
from app.core.constant import AuditEventType


# ---------------------------------------------------------------------------
# Minimal stubs for DB models
# ---------------------------------------------------------------------------


def _make_approval(decision: str, user_id: uuid.UUID | None = None) -> MagicMock:
    a = MagicMock()
    a.decision = decision
    a.user_id = user_id or uuid.uuid4()
    return a


def _make_photo(storage_key: str = "photos/test.jpg") -> MagicMock:
    p = MagicMock()
    p.storage_key = storage_key
    return p


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def approval_querier() -> AsyncMock:
    from db.generated import photo_approvals as pa_queries

    q = MagicMock(spec=pa_queries.AsyncQuerier)
    q.update_photo_approval_decision = AsyncMock()
    q.delete_photo_approvals_by_photo_id = AsyncMock()
    q.get_photo_approvals_by_photo_id = MagicMock()  # async generator
    return q


@pytest.fixture
def photo_querier() -> AsyncMock:
    from db.generated import photos as photo_queries

    q = MagicMock(spec=photo_queries.AsyncQuerier)
    q.update_photo_status = AsyncMock(return_value=None)
    q.get_photo_by_id = AsyncMock(return_value=_make_photo())
    return q


@pytest.fixture
def photo_face_querier() -> AsyncMock:
    from db.generated import photo_faces as face_queries

    q = MagicMock(spec=face_queries.AsyncQuerier)
    q.delete_photo_faces_by_photo_id = AsyncMock()
    return q


@pytest.fixture
def storage_service() -> AsyncMock:
    from app.service.staged_upload_storage import StagedUploadStorageService

    svc = MagicMock(spec=StagedUploadStorageService)
    svc.delete_storage_key = AsyncMock()
    return svc


@pytest.fixture
def audit_service() -> AsyncMock:
    from app.service.audit import AuditService

    svc = MagicMock(spec=AuditService)
    svc.create_record = AsyncMock()
    return svc


def _make_service(
    approval_querier: AsyncMock,
    photo_querier: AsyncMock,
    storage_service: AsyncMock,
    audit_service: AsyncMock | None = None,
    variant_service: AsyncMock | None = None,
    photo_face_querier: AsyncMock | None = None,
    photo_review_querier: AsyncMock | None = None,
) -> PhotoApprovalService:
    if photo_review_querier is None:
        photo_review_querier = AsyncMock()
        photo_review_querier.has_open_photo_review.return_value = False
    return PhotoApprovalService(
        photo_approval_querier=approval_querier,
        photo_querier=photo_querier,
        photo_face_querier=photo_face_querier or AsyncMock(),
        photo_review_querier=photo_review_querier,
        storage_service=storage_service,
        audit_service=audit_service,
        variant_service=variant_service or AsyncMock(),
    )


def _mock_async_iter(items: list[object]):  # type: ignore[type-arg]
    """Return a MagicMock that behaves like an async for loop."""

    async def _gen():  # type: ignore[return]
        for item in items:
            yield item

    return _gen()


# ===========================================================================
# 1. All decisions == "approved" → photo status becomes "approved"
# ===========================================================================


class TestApproveDecision:
    @pytest.mark.asyncio
    async def test_all_approved_sets_photo_status(
        self,
        approval_querier: AsyncMock,
        photo_querier: AsyncMock,
        storage_service: AsyncMock,
    ) -> None:
        photo_id = uuid.uuid4()
        user_id = uuid.uuid4()
        approvals = [_make_approval("approved"), _make_approval("approved")]

        approval_querier.update_photo_approval_decision.return_value = MagicMock()
        approval_querier.get_photo_approvals_by_photo_id.return_value = (
            _mock_async_iter(approvals)
        )

        service = _make_service(approval_querier, photo_querier, storage_service)
        result = await service.decide(
            photo_id=photo_id, user_id=user_id, decision="approved"
        )

        assert result == "approved"
        photo_querier.update_photo_status.assert_called_once_with(
            id=photo_id, status="approved"
        )

    @pytest.mark.asyncio
    async def test_all_approved_does_not_delete_storage(
        self,
        approval_querier: AsyncMock,
        photo_querier: AsyncMock,
        storage_service: AsyncMock,
    ) -> None:
        photo_id = uuid.uuid4()
        user_id = uuid.uuid4()
        approvals = [_make_approval("approved")]

        approval_querier.update_photo_approval_decision.return_value = MagicMock()
        approval_querier.get_photo_approvals_by_photo_id.return_value = (
            _mock_async_iter(approvals)
        )

        service = _make_service(approval_querier, photo_querier, storage_service)
        await service.decide(photo_id=photo_id, user_id=user_id, decision="approved")

        storage_service.delete_storage_key.assert_not_called()


# ===========================================================================
# 2. One refusal → the team is asked, nothing is deleted
# ===========================================================================


class TestRefusal:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("others", [[], ["approved"], ["approved", "pending"]])
    async def test_a_refusal_opens_a_review_and_deletes_nothing(
        self,
        approval_querier: AsyncMock,
        photo_querier: AsyncMock,
        photo_face_querier: AsyncMock,
        storage_service: AsyncMock,
        others: list[str],
    ) -> None:
        photo_id, user_id = uuid.uuid4(), uuid.uuid4()
        approval_querier.update_photo_approval_decision.return_value = MagicMock()
        approval_querier.get_photo_approvals_by_photo_id.return_value = (
            _mock_async_iter([_make_approval(d) for d in [*others, "rejected"]])
        )
        reviews = AsyncMock()

        service = _make_service(
            approval_querier,
            photo_querier,
            storage_service,
            photo_face_querier=photo_face_querier,
            photo_review_querier=reviews,
        )
        result = await service.decide(
            photo_id=photo_id, user_id=user_id, decision="rejected"
        )

        assert result == "in_review"
        photo_querier.update_photo_status.assert_called_once_with(
            id=photo_id, status="pending"
        )
        reviews.open_photo_review.assert_awaited_once_with(
            photo_id=photo_id, requested_by=user_id
        )
        storage_service.delete_storage_key.assert_not_awaited()
        photo_face_querier.delete_photo_faces_by_photo_id.assert_not_awaited()
        approval_querier.delete_photo_approvals_by_photo_id.assert_not_awaited()


# ===========================================================================
# 2b. The team removes the photo → file, copies, faces and approvals go
# ===========================================================================


class TestRemovalByTheTeam:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("storage_down", [False, True])
    async def test_everything_is_deleted_even_if_storage_fails(
        self,
        approval_querier: AsyncMock,
        photo_querier: AsyncMock,
        photo_face_querier: AsyncMock,
        storage_service: AsyncMock,
        storage_down: bool,
    ) -> None:
        photo_id = uuid.uuid4()
        photo_querier.get_photo_by_id.return_value = _make_photo("photos/refused.jpg")
        approval_querier.get_photo_approvals_by_photo_id.return_value = (
            _mock_async_iter([_make_approval("approved"), _make_approval("rejected")])
        )
        if storage_down:
            storage_service.delete_storage_key.side_effect = Exception("MinIO down")
        reviews, variants = AsyncMock(), AsyncMock()
        reviews.decide_photo_review.return_value = MagicMock(photo_id=photo_id)

        service = _make_service(
            approval_querier,
            photo_querier,
            storage_service,
            variant_service=variants,
            photo_face_querier=photo_face_querier,
            photo_review_querier=reviews,
        )
        await service.remove_reviewed(uuid.uuid4(), staff_id=uuid.uuid4())

        photo_querier.update_photo_status.assert_called_once_with(
            id=photo_id, status="rejected"
        )
        storage_service.delete_storage_key.assert_awaited_once_with(
            "photos/refused.jpg"
        )
        variants.delete.assert_awaited_once_with(photo_id)
        photo_face_querier.delete_photo_faces_by_photo_id.assert_awaited_once_with(
            photo_id=photo_id
        )
        approval_querier.delete_photo_approvals_by_photo_id.assert_awaited_once_with(
            photo_id=photo_id
        )


class TestDecisionsKeepApprovals:
    @pytest.mark.asyncio
    async def test_second_rejection_after_cleanup_returns_404(
        self,
        approval_querier: AsyncMock,
        photo_querier: AsyncMock,
        storage_service: AsyncMock,
    ) -> None:
        """Once approvals are deleted, another decision finds nothing (404)."""
        photo_id = uuid.uuid4()
        approval_querier.update_photo_approval_decision.return_value = None

        service = _make_service(approval_querier, photo_querier, storage_service)
        with pytest.raises(HTTPException) as exc_info:
            await service.decide(
                photo_id=photo_id, user_id=uuid.uuid4(), decision="rejected"
            )

        assert exc_info.value.status_code == 404
        approval_querier.delete_photo_approvals_by_photo_id.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_approval_does_not_delete_approval_rows(
        self,
        approval_querier: AsyncMock,
        photo_querier: AsyncMock,
        storage_service: AsyncMock,
    ) -> None:
        approval_querier.update_photo_approval_decision.return_value = MagicMock()
        approval_querier.get_photo_approvals_by_photo_id.return_value = (
            _mock_async_iter([_make_approval("approved")])
        )

        service = _make_service(approval_querier, photo_querier, storage_service)
        await service.decide(
            photo_id=uuid.uuid4(), user_id=uuid.uuid4(), decision="approved"
        )

        approval_querier.delete_photo_approvals_by_photo_id.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_pending_does_not_delete_approval_rows(
        self,
        approval_querier: AsyncMock,
        photo_querier: AsyncMock,
        storage_service: AsyncMock,
    ) -> None:
        approval_querier.update_photo_approval_decision.return_value = MagicMock()
        approval_querier.get_photo_approvals_by_photo_id.return_value = (
            _mock_async_iter([_make_approval("approved"), _make_approval("pending")])
        )

        service = _make_service(approval_querier, photo_querier, storage_service)
        await service.decide(
            photo_id=uuid.uuid4(), user_id=uuid.uuid4(), decision="approved"
        )

        approval_querier.delete_photo_approvals_by_photo_id.assert_not_awaited()


class TestFaceDataIsKept:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("decisions", [["approved"], ["approved", "pending"]])
    async def test_faces_are_kept_while_the_photo_is_not_rejected(
        self,
        approval_querier: AsyncMock,
        photo_querier: AsyncMock,
        storage_service: AsyncMock,
        photo_face_querier: AsyncMock,
        decisions: list[str],
    ) -> None:
        approval_querier.update_photo_approval_decision.return_value = MagicMock()
        approval_querier.get_photo_approvals_by_photo_id.return_value = (
            _mock_async_iter([_make_approval(d) for d in decisions])
        )

        service = _make_service(
            approval_querier,
            photo_querier,
            storage_service,
            photo_face_querier=photo_face_querier,
        )
        await service.decide(
            photo_id=uuid.uuid4(), user_id=uuid.uuid4(), decision="approved"
        )

        photo_face_querier.delete_photo_faces_by_photo_id.assert_not_awaited()


def test_delete_faces_sql_targets_photo_id() -> None:
    from db.generated import photo_faces as face_queries

    sql = face_queries.DELETE_PHOTO_FACES_BY_PHOTO_ID
    assert "DELETE FROM photo_faces" in sql
    assert "photo_id = :p1" in sql


def test_list_approvals_sql_excludes_rejected_photos() -> None:
    from db.generated import photo_approvals as pa_queries

    sql = pa_queries.LIST_APPROVALS_BY_USER_AND_STATUS
    assert "JOIN photos" in sql
    assert "p.status <> 'rejected'" in sql


def test_delete_approvals_sql_targets_photo_id() -> None:
    from db.generated import photo_approvals as pa_queries

    sql = pa_queries.DELETE_PHOTO_APPROVALS_BY_PHOTO_ID
    assert "DELETE FROM photo_approvals" in sql
    assert "photo_id = :p1" in sql


# ===========================================================================
# 3. Pending approvals → returns "pending", no status update
# ===========================================================================


class TestPendingDecision:
    @pytest.mark.asyncio
    async def test_pending_approval_returns_pending(
        self,
        approval_querier: AsyncMock,
        photo_querier: AsyncMock,
        storage_service: AsyncMock,
    ) -> None:
        photo_id = uuid.uuid4()
        user_id = uuid.uuid4()
        approvals = [_make_approval("approved"), _make_approval("pending")]

        approval_querier.update_photo_approval_decision.return_value = MagicMock()
        approval_querier.get_photo_approvals_by_photo_id.return_value = (
            _mock_async_iter(approvals)
        )

        service = _make_service(approval_querier, photo_querier, storage_service)
        result = await service.decide(
            photo_id=photo_id, user_id=user_id, decision="approved"
        )

        assert result == "pending"

    @pytest.mark.asyncio
    async def test_pending_does_not_update_photo_status(
        self,
        approval_querier: AsyncMock,
        photo_querier: AsyncMock,
        storage_service: AsyncMock,
    ) -> None:
        photo_id = uuid.uuid4()
        user_id = uuid.uuid4()
        approvals = [_make_approval("pending"), _make_approval("pending")]

        approval_querier.update_photo_approval_decision.return_value = MagicMock()
        approval_querier.get_photo_approvals_by_photo_id.return_value = (
            _mock_async_iter(approvals)
        )

        service = _make_service(approval_querier, photo_querier, storage_service)
        await service.decide(photo_id=photo_id, user_id=user_id, decision="approved")

        photo_querier.update_photo_status.assert_not_called()


# ===========================================================================
# 4. Not found → raises 404
# ===========================================================================


class TestNotFound:
    @pytest.mark.asyncio
    async def test_not_found_raises_404(
        self,
        approval_querier: AsyncMock,
        photo_querier: AsyncMock,
        storage_service: AsyncMock,
    ) -> None:
        photo_id = uuid.uuid4()
        approval_querier.update_photo_approval_decision.return_value = None  # not found

        service = _make_service(approval_querier, photo_querier, storage_service)
        with pytest.raises(HTTPException) as exc_info:
            await service.decide(
                photo_id=photo_id, user_id=uuid.uuid4(), decision="approved"
            )
        assert exc_info.value.status_code == 404


# ===========================================================================
# 5. Audit logging
# ===========================================================================


class TestAuditLogging:
    @pytest.mark.asyncio
    async def test_audit_called_with_correct_event_type(
        self,
        approval_querier: AsyncMock,
        photo_querier: AsyncMock,
        storage_service: AsyncMock,
        audit_service: AsyncMock,
    ) -> None:
        photo_id = uuid.uuid4()
        user_id = uuid.uuid4()
        approvals = [_make_approval("approved")]

        approval_querier.update_photo_approval_decision.return_value = MagicMock()
        approval_querier.get_photo_approvals_by_photo_id.return_value = (
            _mock_async_iter(approvals)
        )

        service = _make_service(
            approval_querier, photo_querier, storage_service, audit_service
        )
        await service.decide(photo_id=photo_id, user_id=user_id, decision="approved")

        audit_service.create_record.assert_called_once()
        call_kwargs = audit_service.create_record.call_args.kwargs
        assert call_kwargs["event_type"] == AuditEventType.PHOTO_APPROVAL_DECIDED
        assert call_kwargs["user_id"] == user_id
        assert str(photo_id) in str(call_kwargs["metadata"])

    @pytest.mark.asyncio
    async def test_no_audit_without_audit_service(
        self,
        approval_querier: AsyncMock,
        photo_querier: AsyncMock,
        storage_service: AsyncMock,
    ) -> None:
        """When audit_service=None, no error must be raised."""
        photo_id = uuid.uuid4()
        approvals = [_make_approval("approved")]

        approval_querier.update_photo_approval_decision.return_value = MagicMock()
        approval_querier.get_photo_approvals_by_photo_id.return_value = (
            _mock_async_iter(approvals)
        )

        # No audit_service passed → audit_service=None
        service = _make_service(
            approval_querier, photo_querier, storage_service, audit_service=None
        )
        await service.decide(
            photo_id=photo_id, user_id=uuid.uuid4(), decision="approved"
        )
        # no assertion needed — just must not raise
