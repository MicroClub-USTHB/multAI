"""Micro Club members sign in with MCID: no password, no OTP."""

import uuid
from dataclasses import replace
from datetime import datetime, timezone
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.schema.internal.mcid_member import McidMember
from app.schema.request.mobile.auth import SsoDeviceRequest
from app.service.users import AuthService
from db.generated.models import User

DEVICE = SsoDeviceRequest(
    physical_device_id=uuid.uuid4(), device_name="Chrome on Android", device_type="web"
)
MEMBER = McidMember(
    discord_id="123456789012345678",
    email="sara@example.com",
    name="Sara",
    is_club_member=True,
)


def _user(**changes: Any) -> User:
    now = datetime.now(timezone.utc)
    user = User(
        id=uuid.uuid4(),
        email="sara@example.com",
        hashed_password=None,
        created_at=now,
        updated_at=now,
        display_name=None,
        face_embedding=None,
        deleted_at=None,
        blocked=False,
        avatar_key=None,
        discord_id=None,
    )
    return replace(user, **changes)


@pytest.fixture
def users() -> AsyncMock:
    querier = AsyncMock()
    querier.get_user_by_discord_id.return_value = None
    querier.get_user_by_email.return_value = None
    querier.create_user.side_effect = lambda **kw: _user(
        email=kw["email"], discord_id=kw["discord_id"]
    )
    querier.update_user_discord_id.side_effect = lambda **kw: _user(
        id=kw["id"], discord_id=kw["discord_id"]
    )
    querier.update_user.side_effect = lambda **kw: _user(
        id=kw["id"], display_name=kw["display_name"]
    )
    querier.get_user_by_id_for_update.side_effect = lambda **kw: _user(id=kw["id"])
    return querier


@pytest.fixture
def service(users: AsyncMock) -> AuthService:
    service = AuthService(
        user_querier=users,
        device_querier=AsyncMock(),
        session_querier=AsyncMock(),
        face_embedding_service=AsyncMock(),
        refresh_token_querier=AsyncMock(),
    )
    service._create_mobile_session = AsyncMock(  # type: ignore[method-assign]
        side_effect=lambda **kw: MagicMock(
            user_id=kw["user"].id, is_new_user=kw["is_new_user"], device=kw["req"]
        )
    )
    return service


async def test_a_new_member_gets_an_account_without_a_password(
    service: AuthService, users: AsyncMock
) -> None:
    result = await service.mcid_login(AsyncMock(), MEMBER, DEVICE)

    users.create_user.assert_awaited_once_with(
        email="sara@example.com", hashed_password=None, discord_id=MEMBER.discord_id
    )
    users.update_user.assert_awaited_once()  # takes the club's name for them
    assert users.update_user.await_args.kwargs["display_name"] == "Sara"
    assert result.is_new_user is True
    assert result.device is DEVICE


async def test_a_member_already_linked_signs_into_the_same_account(
    service: AuthService, users: AsyncMock
) -> None:
    linked = _user(discord_id=MEMBER.discord_id, display_name="Sara B.")
    users.get_user_by_discord_id.return_value = linked

    result = await service.mcid_login(AsyncMock(), MEMBER, DEVICE)

    assert result.user_id == linked.id
    assert result.is_new_user is False
    users.create_user.assert_not_awaited()
    users.get_user_by_email.assert_not_awaited()


async def test_an_email_account_is_linked_to_the_member(
    service: AuthService, users: AsyncMock
) -> None:
    existing = _user(display_name="Sara B.")  # signed up with email and password
    users.get_user_by_email.return_value = existing

    result = await service.mcid_login(AsyncMock(), MEMBER, DEVICE)

    users.update_user_discord_id.assert_awaited_once_with(
        discord_id=MEMBER.discord_id, id=existing.id
    )
    users.create_user.assert_not_awaited()
    assert result.user_id == existing.id
    assert result.is_new_user is False


async def test_an_email_linked_to_another_member_is_refused(
    service: AuthService, users: AsyncMock
) -> None:
    users.get_user_by_email.return_value = _user(discord_id="999")

    with pytest.raises(HTTPException) as exc:
        await service.mcid_login(AsyncMock(), MEMBER, DEVICE)

    assert exc.value.status_code == 409
    users.update_user_discord_id.assert_not_awaited()


async def test_a_member_without_an_email_gets_an_account_by_discord_id(
    service: AuthService, users: AsyncMock
) -> None:
    """MCID's email is optional: the account is then keyed by the Discord id,
    under an address that can never receive mail, and linked to no other."""
    await service.mcid_login(AsyncMock(), replace(MEMBER, email=None), DEVICE)

    users.create_user.assert_awaited_once_with(
        email="mcid-123456789012345678@mcid.invalid",
        hashed_password=None,
        discord_id="123456789012345678",
    )
    users.get_user_by_email.assert_not_awaited()


async def test_a_member_without_an_email_is_found_again_by_discord_id(
    service: AuthService, users: AsyncMock
) -> None:
    users.get_user_by_discord_id.return_value = _user(
        email="mcid-123456789012345678@mcid.invalid",
        discord_id="123456789012345678",
    )

    await service.mcid_login(AsyncMock(), replace(MEMBER, email=None), DEVICE)

    users.create_user.assert_not_awaited()


async def test_someone_outside_the_club_is_refused(
    service: AuthService, users: AsyncMock
) -> None:
    with pytest.raises(HTTPException) as exc:
        await service.mcid_login(
            AsyncMock(), replace(MEMBER, is_club_member=False), DEVICE
        )

    assert exc.value.status_code == 403
    users.get_user_by_discord_id.assert_not_awaited()


async def test_a_blocked_member_is_refused(
    service: AuthService, users: AsyncMock
) -> None:
    users.get_user_by_discord_id.return_value = _user(discord_id=MEMBER.discord_id)
    users.get_user_by_id_for_update.side_effect = lambda **kw: _user(
        id=kw["id"], blocked=True
    )

    with pytest.raises(HTTPException) as exc:
        await service.mcid_login(AsyncMock(), MEMBER, DEVICE)

    assert exc.value.status_code == 403
    service._create_mobile_session.assert_not_awaited()  # type: ignore[attr-defined]


def test_the_member_is_read_from_mcids_token_exchange() -> None:
    member = McidMember.from_exchange(
        {
            "token": "sess",
            "member": {
                "id": "42",
                "username": "sara_b",
                "globalName": "Sara B",
                "displayName": None,
                "preferredName": "Sara",
                "email": " Sara@Example.COM ",
                "isClubMember": True,
            },
        }
    )

    assert member == McidMember(
        discord_id="42", email="sara@example.com", name="Sara", is_club_member=True
    )


@pytest.mark.parametrize(
    "data", [{}, {"member": None}, {"member": {"id": ""}}, {"member": "x"}]
)
def test_an_answer_without_a_member_is_rejected(data: dict[str, Any]) -> None:
    assert McidMember.from_exchange(data) is None


def test_a_member_is_only_a_club_member_when_mcid_says_so() -> None:
    member = McidMember.from_exchange({"member": {"id": "42", "username": "sara"}})

    assert member is not None
    assert member.is_club_member is False
    assert member.email is None
    assert member.name == "sara"
