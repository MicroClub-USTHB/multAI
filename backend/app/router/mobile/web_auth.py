"""Member auth for the browser (the PWA in pwa/).

Same accounts, sessions and services as the mobile routes in auth.py, with one
difference: the refresh token never reaches JavaScript. It is set in an httpOnly,
SameSite=Strict cookie scoped to these routes, and the JSON body only carries the
short-lived access token, which the PWA keeps in memory and sends as a Bearer
header to every other /user/* route (so get_current_mobile_user is unchanged).

Cookie-authenticated routes (refresh, logout) also require the X-Requested-With
header: a cross-site page cannot add it without a CORS preflight, which fails.
"""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import uuid

from app.container import Container, get_container
from app.core.config import settings
from app.core.exceptions import AppException
from app.deps.rate_limit import RateLimiter
from app.deps.token_auth import MobileUserSchema, get_current_mobile_user
from app.router.mobile import auth as mobile_auth
from app.schema.request.mobile.auth import (
    MobileLoginRequest,
    MobileRegisterRequest,
    RegisterVerifyRequest,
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
