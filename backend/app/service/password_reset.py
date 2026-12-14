"""Forgotten member passwords (issue #142).

1. `request_code(email)`: a 6-digit code is e-mailed for 10 minutes. Always
   silent about whether the address has an account.
2. `verify_code(email, otp)`: the code becomes a reset token for 15 minutes.
   Five wrong codes burn the code.
3. `reset(token, password)`: the password changes and every session of the
   member is signed out.
"""

import hashlib
import json
import secrets
import uuid

from app.core.exceptions import AppException
from app.core.logger import logger
from app.core.securite import hash_password
from app.infra.nats import NatsClient
from app.infra.redis import RedisClient
from app.service.session import SessionService
from db.generated import session as session_queries
from db.generated import user as user_queries

CODE_TTL = 600
TOKEN_TTL = 900
MAX_ATTEMPTS = 5


def _code_key(email: str) -> str:
    return f"pwreset:code:{email.lower()}"


def _attempts_key(email: str) -> str:
    return f"pwreset:attempts:{email.lower()}"


def _token_key(token: str) -> str:
    # Only a hash of the token sits in Redis.
    return f"pwreset:token:{hashlib.sha256(token.encode()).hexdigest()}"


class PasswordResetService:
    def __init__(
        self,
        *,
        user_querier: user_queries.AsyncQuerier,
        session_querier: session_queries.AsyncQuerier,
        redis: RedisClient,
        fixed_code: str | None = None,
    ) -> None:
        self.user_querier = user_querier
        self.session_querier = session_querier
        self.redis = redis
        self.fixed_code = fixed_code

    async def request_code(self, email: str) -> None:
        user = await self.user_querier.get_user_by_email(email=email)
        # Members who only sign in with MCID have no password to reset.
        if not user or not user.hashed_password or user.blocked:
            logger.info("password reset asked for an address without a password account")
            return
        code = self.fixed_code or "".join(secrets.choice("0123456789") for _ in range(6))
        await self.redis.set(_code_key(email), code, expire=CODE_TTL)
        await self.redis.delete(_attempts_key(email))
        if self.fixed_code:
            logger.warning("fixed password-reset code in use, no email sent to %s", email)
            return
        await NatsClient.js_publish(
            "email.send_otp",
            json.dumps({"email": email, "otp": code, "purpose": "password_reset"}).encode(),
        )

    async def verify_code(self, email: str, otp: str) -> str:
        stored = await self.redis.get(_code_key(email))
        if not stored:
            raise AppException.unauthorized("Invalid or expired code")
        if not secrets.compare_digest(stored, otp):
            attempts = await self.redis.incr(_attempts_key(email))
            if attempts == 1:
                await self.redis.expire(_attempts_key(email), CODE_TTL)
            if attempts >= MAX_ATTEMPTS:
                await self.redis.delete(_code_key(email))
            raise AppException.unauthorized("Invalid or expired code")
        user = await self.user_querier.get_user_by_email(email=email)
        if not user:
            raise AppException.unauthorized("Invalid or expired code")
        await self.redis.delete(_code_key(email))
        await self.redis.delete(_attempts_key(email))
        token = secrets.token_urlsafe(32)
        await self.redis.set(_token_key(token), str(user.id), expire=TOKEN_TTL)
        return token

    async def reset(self, token: str, new_password: str) -> None:
        user_id = await self.redis.get(_token_key(token))
        if not user_id:
            raise AppException.unauthorized("This reset link has expired. Ask for a new code.")
        await self.redis.delete(_token_key(token))
        uid = uuid.UUID(user_id)
        updated = await self.user_querier.update_user_password(
            hashed_password=hash_password(new_password), id=uid
        )
        if not updated:
            raise AppException.not_found("User not found")
        # Whoever had the old password is signed out everywhere.
        session_ids = [s.id async for s in self.session_querier.list_sessions_by_user(user_id=uid)]
        await self.session_querier.delete_all_user_sessions(user_id=uid)
        for sid in session_ids:
            await SessionService.delete_session_cache(self.redis, sid)
