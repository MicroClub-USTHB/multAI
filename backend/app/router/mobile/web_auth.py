"""Member auth for the browser (the PWA in pwa/).

Same accounts, sessions and services as the mobile routes in auth.py, with one
difference: the refresh token never reaches JavaScript. It is set in an httpOnly,
SameSite=Strict cookie scoped to these routes, and the JSON body only carries the
short-lived access token, which the PWA keeps in memory and sends as a Bearer
header to every other /user/* route (so get_current_mobile_user is unchanged).

Cookie-authenticated routes (refresh, logout) also require the X-Requested-With
header: a cross-site page cannot add it without a CORS preflight, which fails.
"""

import logging
import secrets
from typing import Annotated

from fastapi import (
    APIRouter,
    Cookie,
    Depends,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
)
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, ValidationError
import uuid

from app.container import Container, get_container
from app.core.config import settings
from app.core.constant import AuditEventType
from app.core.exceptions import AppException
from app.deps.rate_limit import RateLimiter
from app.deps.token_auth import MobileUserSchema, get_current_mobile_user
from app.router.mobile import auth as mobile_auth
from app.schema.internal.mcid_member import McidMember
from app.schema.request.mobile.auth import (
    DeleteAccountRequest,
    MobileLoginRequest,
    MobileRegisterRequest,
    RegisterVerifyRequest,
    SsoDeviceRequest,
)
from app.schema.response.mobile.auth import MobileAuthResponse, RegisterPendingResponse

router = APIRouter(prefix="/auth/web", tags=["user-web-auth"])

CSRF_HEADER_VALUE = "multai-pwa"


class WebAuthResponse(BaseModel):
    access_token: str
    session_id: str
    expires_in: int
    user_id: uuid.UUID
    is_new_user: bool = False


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        key=settings.WEB_REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=settings.MOBILE_SESSION_ABSOLUTE_DAYS * 24 * 60 * 60,
        path=settings.WEB_REFRESH_COOKIE_PATH,
        httponly=True,
        secure=settings.environment != "dev",
        samesite="strict",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.WEB_REFRESH_COOKIE_NAME,
        path=settings.WEB_REFRESH_COOKIE_PATH,
        httponly=True,
        secure=settings.environment != "dev",
        samesite="strict",
    )


def _to_web(result: MobileAuthResponse, response: Response) -> WebAuthResponse:
    _set_refresh_cookie(response, result.refresh_token)
    return WebAuthResponse(
        access_token=result.access_token,
        session_id=result.session_id,
        expires_in=result.expires_in,
        user_id=result.user_id,
        is_new_user=result.is_new_user,
    )


def _require_csrf_header(
    x_requested_with: Annotated[str | None, Header()] = None,
) -> None:
    if x_requested_with != CSRF_HEADER_VALUE:
        raise AppException.forbidden("Missing X-Requested-With header")


@router.post(
    "/register",
    response_model=RegisterPendingResponse | WebAuthResponse,
    dependencies=[Depends(RateLimiter(requests=5, window=60))],
)
async def web_register(
    req: MobileRegisterRequest,
    request: Request,
    response: Response,
    container: Container = Depends(get_container),
) -> RegisterPendingResponse | WebAuthResponse:
    result = await mobile_auth.mobile_register(req, request, container)
    if isinstance(result, MobileAuthResponse):
        return _to_web(result, response)
    return result


@router.post(
    "/register/verify",
    response_model=WebAuthResponse,
    dependencies=[Depends(RateLimiter(requests=10, window=60))],
)
async def web_register_verify(
    req: RegisterVerifyRequest,
    request: Request,
    response: Response,
    container: Container = Depends(get_container),
) -> WebAuthResponse:
    result = await mobile_auth.mobile_register_verify(req, request, container)
    return _to_web(result, response)


@router.post(
    "/login",
    response_model=WebAuthResponse,
    dependencies=[Depends(RateLimiter(requests=5, window=60))],
)
async def web_login(
    req: MobileLoginRequest,
    request: Request,
    response: Response,
    container: Container = Depends(get_container),
) -> WebAuthResponse:
    result = await mobile_auth.mobile_login(req, request, container)
    return _to_web(result, response)


@router.post(
    "/refresh",
    response_model=WebAuthResponse,
    dependencies=[
        Depends(_require_csrf_header),
        Depends(RateLimiter(requests=10, window=60)),
    ],
)
async def web_refresh(
    response: Response,
    container: Container = Depends(get_container),
    refresh_token: Annotated[
        str | None, Cookie(alias=settings.WEB_REFRESH_COOKIE_NAME)
    ] = None,
) -> WebAuthResponse | JSONResponse:
    if not refresh_token:
        raise AppException.unauthorized("No session")
    try:
        result = await container.auth_service.refresh_token(
            container.redis, refresh_token
        )
    except HTTPException as exc:
        if exc.status_code not in (401, 403):
            raise
        # A dead refresh token must not stay in the browser and be retried forever.
        # FastAPI drops the injected Response when a route raises, so the cookie is
        # cleared on a response built here.
        failed = JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
        _clear_refresh_cookie(failed)
        return failed
    return _to_web(result, response)


@router.post("/logout", dependencies=[Depends(_require_csrf_header)])
async def web_logout(
    response: Response,
    container: Container = Depends(get_container),
    current_user: MobileUserSchema = Depends(get_current_mobile_user),
) -> dict[str, str]:
    result = await mobile_auth.logout(container, current_user)
    _clear_refresh_cookie(response)
    return result


@router.post("/delete-account", dependencies=[Depends(_require_csrf_header)])
async def web_delete_account(
    req: DeleteAccountRequest,
    response: Response,
    container: Container = Depends(get_container),
    current_user: MobileUserSchema = Depends(get_current_mobile_user),
) -> dict[str, str]:
    result = await mobile_auth.delete_my_account(req, current_user, container)
    _clear_refresh_cookie(response)
    return result


# --- Sign in with MCID (Micro Club members) ---------------------------------
#
# A browser redirect, not a fetch: /mcdi/login sends the member to MCID, which
# sends them back to /mcdi/callback with a one-time code. The callback trades
# it for the member's identity, opens a session as a password login would, and
# sends the browser to the PWA with the refresh cookie set; the PWA picks the
# session up on start, from that cookie. Errors go back to the PWA's sign-in
# page as ?mcid_error=<reason>.
#
# The state ties the callback to the browser that started the login: it is in
# a cookie, and the device the session is for is stored under it in Redis for
# a few minutes, once.

logger = logging.getLogger(__name__)

MCDI_STATE_COOKIE = "multai_mcdi_state"
MCDI_STATE_TTL_SECONDS = 600


def _mcdi_state_key(state: str) -> str:
    return f"mcdi_member_login:{state}"


def _mcdi_cookie_path() -> str:
    return f"{settings.WEB_REFRESH_COOKIE_PATH}/mcdi"


def _pwa_url(path: str = "") -> str:
    base = settings.PWA_URL or (
        (settings.FRONTEND_URL or (settings.CORS_ORIGINS or [""])[0]).rstrip("/")
        + "/app"
    )
    return f"{base.rstrip('/')}/{path.lstrip('/')}"


def _to_pwa_login(reason: str) -> RedirectResponse:
    response = RedirectResponse(_pwa_url(f"login?mcid_error={reason}"), status_code=303)
    response.delete_cookie(MCDI_STATE_COOKIE, path=_mcdi_cookie_path())
    return response


def _login_error_reason(exc: HTTPException) -> str:
    if exc.status_code == 403:
        return "blocked"
    if exc.status_code == 400:
        return "no_email"
    if exc.status_code == 409:
        return "email_taken"
    return "server"


@router.get(
    "/mcdi/login",
    dependencies=[Depends(RateLimiter(requests=10, window=60))],
)
async def web_mcdi_login(
    physical_device_id: Annotated[str, Query()] = "",
    device_name: Annotated[str, Query()] = "",
    device_type: Annotated[str, Query()] = "",
    container: Container = Depends(get_container),
) -> RedirectResponse:
    if not (settings.MCDI_REDIRECT_URI_MEMBER and settings.MCDI_PROJECT_ID):
        logger.error("mcdi member login: MCDI_REDIRECT_URI_MEMBER is not set")
        return _to_pwa_login("unavailable")
    try:
        device = SsoDeviceRequest(
            physical_device_id=physical_device_id,  # type: ignore[arg-type]
            device_name=device_name,
            device_type=device_type,
        )
    except ValidationError:
        return _to_pwa_login("device")

    state = secrets.token_urlsafe(32)
    await container.redis.set(
        _mcdi_state_key(state),
        device.model_dump_json(),
        expire=MCDI_STATE_TTL_SECONDS,
    )
    response = RedirectResponse(
        container.mcdi_service.get_sso_authorize_url(
            redirect_uri=settings.MCDI_REDIRECT_URI_MEMBER, state=state
        ),
        status_code=303,
    )
    # Lax, not Strict: it has to come back on MCID's redirect to the callback.
    response.set_cookie(
        key=MCDI_STATE_COOKIE,
        value=state,
        max_age=MCDI_STATE_TTL_SECONDS,
        path=_mcdi_cookie_path(),
        httponly=True,
        secure=settings.environment != "dev",
        samesite="lax",
    )
    return response


@router.get("/mcdi/callback")
async def web_mcdi_callback(
    request: Request,
    code: Annotated[str | None, Query()] = None,
    state: Annotated[str | None, Query()] = None,
    error: Annotated[str | None, Query()] = None,
    container: Container = Depends(get_container),
) -> RedirectResponse:
    if error:
        logger.warning("mcdi member login: MCID answered %s", error)
        return _to_pwa_login("cancelled" if error == "access_denied" else "mcid")

    cookie_state = request.cookies.get(MCDI_STATE_COOKIE)
    if not (
        code and state and cookie_state and secrets.compare_digest(state, cookie_state)
    ):
        return _to_pwa_login("expired")

    stored = await container.redis.get(_mcdi_state_key(state))
    await container.redis.delete(_mcdi_state_key(state))
    if not stored:
        return _to_pwa_login("expired")
    device = SsoDeviceRequest.model_validate_json(stored)

    try:
        data = await container.mcdi_service.exchange_code(
            code=code, redirect_uri=settings.MCDI_REDIRECT_URI_MEMBER
        )
    except HTTPException:
        return _to_pwa_login("mcid")

    member = McidMember.from_exchange(data)
    if member is None:
        logger.error("mcdi member login: no member in MCID's answer")
        return _to_pwa_login("mcid")
    if not member.is_club_member:
        return _to_pwa_login("not_member")

    # Only the identity was needed: multAI keeps its own session.
    mcid_token = data.get("token")
    if isinstance(mcid_token, str) and mcid_token:
        await container.mcdi_service.logout(mcid_token)

    try:
        result = await container.auth_service.mcid_login(
            container.redis, member, device
        )
    except HTTPException as exc:
        return _to_pwa_login(_login_error_reason(exc))

    await container.audit_service.create_record(
        event_type=(
            AuditEventType.USER_SIGNUP
            if result.is_new_user
            else AuditEventType.USER_LOGIN
        ),
        user_id=result.user_id,
        metadata={"endpoint": "web_mcdi"},
    )

    response = RedirectResponse(_pwa_url(), status_code=303)
    _set_refresh_cookie(response, result.refresh_token)
    response.delete_cookie(MCDI_STATE_COOKIE, path=_mcdi_cookie_path())
    return response
