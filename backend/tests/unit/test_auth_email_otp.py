import uuid
import json
from unittest.mock import AsyncMock, MagicMock, patch, ANY
import pytest

from app.service.users import AuthService
from app.schema.request.mobile.auth import MobileRegisterRequest, RegisterVerifyRequest


@pytest.fixture
def mock_user_querier() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def mock_device_querier() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def mock_session_querier() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def mock_face_embedding_service() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def mock_redis() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def mock_refresh_token_querier() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def auth_service(
    mock_user_querier: AsyncMock,
    mock_device_querier: AsyncMock,
    mock_session_querier: AsyncMock,
    mock_face_embedding_service: AsyncMock,
    mock_refresh_token_querier: AsyncMock,
) -> AuthService:
    return AuthService(
        user_querier=mock_user_querier,
        device_querier=mock_device_querier,
        session_querier=mock_session_querier,
        face_embedding_service=mock_face_embedding_service,
        refresh_token_querier=mock_refresh_token_querier,
    )


@pytest.mark.asyncio
@patch("app.service.users.settings.environment", "production")
@patch("app.service.users.NatsClient.js_publish")
async def test_mobile_register_sends_otp(
    mock_publish: AsyncMock,
    auth_service: AuthService,
    mock_redis: AsyncMock,
    mock_user_querier: AsyncMock,
) -> None:
    req = MobileRegisterRequest(
        email="test@example.com",
        password="Password1!",
        device_name="iPhone",
        device_type="iOS",
        physical_device_id=uuid.uuid4(),
    )
    mock_user_querier.get_user_by_email.return_value = None
    mock_redis.incr.return_value = 1

    res = await auth_service.mobile_register(redis=mock_redis, req=req)

    assert res.status == "pending_verification"
    assert res.email == "test@example.com"
    assert mock_redis.set.call_count == 2

    mock_publish.assert_called_once()
    args, _ = mock_publish.call_args
    assert args[0] == "email.send_otp"
    payload = json.loads(args[1])
    assert payload["email"] == "test@example.com"
    assert "otp" in payload


@pytest.mark.asyncio
async def test_verify_mobile_register_success(
    auth_service: AuthService,
    mock_redis: AsyncMock,
    mock_user_querier: AsyncMock,
    mock_device_querier: AsyncMock,
    mock_session_querier: AsyncMock,
) -> None:
    device_id = uuid.uuid4()
    req = RegisterVerifyRequest(
        email="test@example.com",
        password="Password1!",
        device_name="iPhone",
        device_type="iOS",
        physical_device_id=device_id,
        otp="123456",
    )

    mock_redis.get.side_effect = [
        "123456",
        json.dumps({"hashed_password": "hashed_pass"}),
    ]

    mock_user = AsyncMock()
    mock_user.id = uuid.uuid4()
    mock_user.email = "test@example.com"
    mock_user.blocked = False
    mock_user_querier.create_user.return_value = mock_user

    mock_session_querier.lock_user_sessions = AsyncMock(return_value=None)

    async def _empty_evict(*, user_id, id, session_limit):
        return
        yield  # pragma: no cover

    mock_session_querier.evict_overflow_sessions = MagicMock(side_effect=_empty_evict)

    mock_session = AsyncMock()
    mock_session.id = uuid.uuid4()
    mock_session_querier.upsert_session.return_value = mock_session

    # FIX 1: Mock the new lookup method to return None (device not found)
    mock_device_querier.get_device_by_physical_id.return_value = None
    # FIX 2: Mock create_device to return a truthy device
    mock_device_querier.create_device.return_value = AsyncMock()

    with patch(
        "app.service.users.SessionService.cache_session_for_auth",
        new_callable=AsyncMock,
    ):
        res = await auth_service.verify_mobile_register(redis=mock_redis, req=req)

    assert res.is_new_user is True
    assert res.user_id == mock_user.id
    mock_user_querier.create_user.assert_called_once_with(
        email="test@example.com", hashed_password="hashed_pass", discord_id=None
    )
    deleted = {c.args[0] for c in mock_redis.delete.call_args_list}
    assert deleted == {
        "otp:test@example.com",
        "otp_attempts:test@example.com",
        "pending_user:test@example.com",
    }


@pytest.mark.asyncio
async def test_mobile_register_resend_otp_success(
    auth_service: AuthService,
    mock_redis: AsyncMock,
) -> None:
    email = "test@example.com"
    mock_redis.get.return_value = '{"hashed_password": "fake"}'
    mock_redis.incr.return_value = 1

    with (
        patch("app.service.users.settings.environment", "production"),
        patch(
            "app.service.users.NatsClient.js_publish", new_callable=AsyncMock
        ) as mock_publish,
    ):
        res = await auth_service.mobile_register_resend_otp(
            redis=mock_redis, email=email
        )

    assert res.status == "pending_verification"
    assert res.message == "New OTP sent to email"
    assert res.email == email
    mock_redis.get.assert_called_with(f"pending_user:{email}")
    mock_redis.set.assert_called_with(f"otp:{email}", ANY, expire=600)
    mock_publish.assert_called_once()


@pytest.mark.asyncio
async def test_mobile_register_resend_otp_not_found(
    auth_service: AuthService,
    mock_redis: AsyncMock,
) -> None:
    from fastapi import HTTPException

    email = "test@example.com"
    mock_redis.incr.return_value = 1
    mock_redis.get.return_value = None

    with pytest.raises(HTTPException) as exc_info:
        await auth_service.mobile_register_resend_otp(redis=mock_redis, email=email)

    assert exc_info.value.status_code == 404
    assert "No pending registration found" in exc_info.value.detail


@pytest.mark.asyncio
@patch("app.service.users.settings.environment", "production")
@patch("app.service.users.settings.OTP_FIXED_CODE", "000000")
@patch("app.service.users.NatsClient.js_publish", new_callable=AsyncMock)
async def test_mobile_register_uses_the_fixed_otp_without_email(
    mock_publish: AsyncMock,
    auth_service: AuthService,
    mock_redis: AsyncMock,
    mock_user_querier: AsyncMock,
) -> None:
    req = MobileRegisterRequest(
        email="test@example.com",
        password="Password1!",
        device_name="iPhone",
        device_type="iOS",
        physical_device_id=uuid.uuid4(),
    )
    mock_user_querier.get_user_by_email.return_value = None
    mock_redis.incr.return_value = 1

    res = await auth_service.mobile_register(redis=mock_redis, req=req)

    assert res.status == "pending_verification"
    mock_redis.set.assert_any_call("otp:test@example.com", "000000", expire=600)
    mock_publish.assert_not_called()


@pytest.mark.asyncio
@patch("app.service.users.settings.environment", "production")
@patch("app.service.users.settings.OTP_FIXED_CODE", "000000")
@patch("app.service.users.NatsClient.js_publish", new_callable=AsyncMock)
async def test_resend_otp_uses_the_fixed_otp_without_email(
    mock_publish: AsyncMock,
    auth_service: AuthService,
    mock_redis: AsyncMock,
) -> None:
    mock_redis.get.return_value = json.dumps({"hashed_password": "h"})
    mock_redis.incr.return_value = 1

    await auth_service.mobile_register_resend_otp(
        redis=mock_redis, email="test@example.com"
    )

    mock_redis.set.assert_any_call("otp:test@example.com", "000000", expire=600)
    mock_publish.assert_not_called()


def test_otp_fixed_code_must_be_six_digits() -> None:
    from pydantic import ValidationError

    from app.core.config import Settings

    assert Settings(OTP_FIXED_CODE=" 000000 ").OTP_FIXED_CODE == "000000"
    assert Settings(OTP_FIXED_CODE="").OTP_FIXED_CODE == ""
    with pytest.raises(ValidationError):
        Settings(OTP_FIXED_CODE="1234")


def _verify_request(otp: str) -> RegisterVerifyRequest:
    return RegisterVerifyRequest(
        email="test@example.com",
        password="Password1!",
        device_name="iPhone",
        device_type="iOS",
        physical_device_id=uuid.uuid4(),
        otp=otp,
    )


@pytest.mark.asyncio
async def test_wrong_registration_code_is_counted(
    auth_service: AuthService, mock_redis: AsyncMock, mock_user_querier: AsyncMock
) -> None:
    mock_redis.get.return_value = "123456"
    mock_redis.incr.return_value = 1

    with pytest.raises(Exception) as exc:
        await auth_service.verify_mobile_register(
            redis=mock_redis, req=_verify_request("000000")
        )

    assert "Invalid or expired OTP" in str(exc.value)
    mock_redis.incr.assert_awaited_once_with("otp_attempts:test@example.com")
    mock_redis.expire.assert_awaited_once_with("otp_attempts:test@example.com", 600)
    mock_redis.delete.assert_not_awaited()
    mock_user_querier.create_user.assert_not_awaited()


@pytest.mark.asyncio
async def test_fifth_wrong_registration_code_burns_the_code(
    auth_service: AuthService, mock_redis: AsyncMock, mock_user_querier: AsyncMock
) -> None:
    mock_redis.get.return_value = "123456"
    mock_redis.incr.return_value = 5

    with pytest.raises(Exception) as exc:
        await auth_service.verify_mobile_register(
            redis=mock_redis, req=_verify_request("000000")
        )

    assert "Too many wrong codes" in str(exc.value)
    deleted = {c.args[0] for c in mock_redis.delete.call_args_list}
    assert deleted == {"otp:test@example.com", "otp_attempts:test@example.com"}
    mock_user_querier.create_user.assert_not_awaited()


@pytest.mark.asyncio
async def test_burned_code_fails_even_when_guessed_right(
    auth_service: AuthService, mock_redis: AsyncMock, mock_user_querier: AsyncMock
) -> None:
    # Once burned the code is gone from Redis: the right code no longer works.
    mock_redis.get.return_value = None

    with pytest.raises(Exception) as exc:
        await auth_service.verify_mobile_register(
            redis=mock_redis, req=_verify_request("123456")
        )

    assert "Invalid or expired OTP" in str(exc.value)
    mock_redis.incr.assert_not_awaited()
    mock_user_querier.create_user.assert_not_awaited()


@pytest.mark.asyncio
@patch("app.service.users.settings.environment", "production")
@patch("app.service.users.settings.OTP_FIXED_CODE", None)
@patch("app.service.users.NatsClient.js_publish")
async def test_a_new_code_resets_the_wrong_attempts(
    mock_publish: AsyncMock, auth_service: AuthService, mock_redis: AsyncMock
) -> None:
    mock_redis.get.return_value = json.dumps({"hashed_password": "x"})
    mock_redis.incr.return_value = 1

    await auth_service.mobile_register_resend_otp(
        redis=mock_redis, email="test@example.com"
    )

    mock_redis.delete.assert_any_await("otp_attempts:test@example.com")
    mock_publish.assert_called_once()
