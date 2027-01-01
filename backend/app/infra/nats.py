import dataclasses
from enum import Enum
from collections.abc import Awaitable
from typing import Any, Callable, Optional
from nats.aio.client import Client as NATS
from nats.js.client import JetStreamContext
from nats.js.api import ConsumerConfig, DeliverPolicy, AckPolicy, StreamConfig
from nats.js.errors import APIError, NotFoundError
from nats.aio.msg import Msg
from pydantic import BaseModel

from app.core.config import settings
from app.core.constant import (
    AUDIT_EVENT_SUBJECT,
    FINAL_BUCKET_CLEANUP_STREAM,
    FINAL_BUCKET_CLEANUP_SUBJECT,
    NOTIFICATION_EVENT_SUBJECT,
    PHOTO_PROCESS_STREAM,
    UPLOAD_GROUP_IMPORT_STREAM,
    UPLOAD_GROUP_IMPORT_SUBJECT,
)
from app.core.logger import logger


# A message that keeps failing is retried this many times in all, with a
# growing delay (5 s, 10 s, 20 s ... capped at 5 min: about 20 min end to
# end), then dropped. Long enough to ride out a database or storage restart.
MAX_DELIVERIES = 10
RETRY_BASE_SECONDS = 5
RETRY_MAX_SECONDS = 300


def retry_delay_seconds(delivered: int) -> int:
    return min(RETRY_BASE_SECONDS * 2 ** max(delivered - 1, 0), RETRY_MAX_SECONDS)


class Message(BaseModel):
    data: dict[str, Any]


class NatsSubjects(Enum):
    USER_SIGNUP = "user.signup"
    USER_LOGIN = "user.login"
    USER_LOGOUT = "user.logout"
    NOTIFICATION_EVENT = NOTIFICATION_EVENT_SUBJECT
    AUDIT_EVENT = AUDIT_EVENT_SUBJECT
    STAFF_UPLOAD_GROUP_IMPORT_REQUESTED = UPLOAD_GROUP_IMPORT_SUBJECT
    STAFF_UPLOAD_GROUP_CREATED = "staff.upload_group.created"
    STAFF_UPLOAD_GROUP_APPROVED = "staff.upload_group.approved"
    STAFF_UPLOAD_GROUP_REJECTED = "staff.upload_group.rejected"
    FINAL_BUCKET_CLEANUP = FINAL_BUCKET_CLEANUP_SUBJECT
    STAFF_UPLOAD_REQUEST_CREATED = "staff.upload_request.created"
    STAFF_UPLOAD_REQUEST_APPROVED = "staff.upload_request.approved"
    STAFF_UPLOAD_REQUEST_REJECTED = "staff.upload_request.rejected"
    PHOTO_PROCESS = "photo.process"
    PHOTO_DRIVE_SYNC_REQUESTED = "photo.drive_sync.requested"
    EMAIL_SEND_OTP = "email.send_otp"


SUBJECT_TO_STREAM: dict[str, str] = {
    NatsSubjects.USER_SIGNUP.value: "auth_stream",
    NatsSubjects.USER_LOGIN.value: "auth_stream",
    NatsSubjects.USER_LOGOUT.value: "auth_stream",
    NatsSubjects.NOTIFICATION_EVENT.value: "notification_stream",
    NatsSubjects.AUDIT_EVENT.value: "audit_stream",
    NatsSubjects.STAFF_UPLOAD_GROUP_IMPORT_REQUESTED.value: UPLOAD_GROUP_IMPORT_STREAM,
    NatsSubjects.STAFF_UPLOAD_GROUP_CREATED.value: "upload_group_stream",
    NatsSubjects.STAFF_UPLOAD_GROUP_APPROVED.value: "upload_group_stream",
    NatsSubjects.STAFF_UPLOAD_GROUP_REJECTED.value: "upload_group_stream",
    NatsSubjects.FINAL_BUCKET_CLEANUP.value: FINAL_BUCKET_CLEANUP_STREAM,
    NatsSubjects.STAFF_UPLOAD_REQUEST_CREATED.value: "upload_request_stream",
    NatsSubjects.STAFF_UPLOAD_REQUEST_APPROVED.value: "upload_request_stream",
    NatsSubjects.STAFF_UPLOAD_REQUEST_REJECTED.value: "upload_request_stream",
    NatsSubjects.PHOTO_PROCESS.value: PHOTO_PROCESS_STREAM,
    NatsSubjects.PHOTO_DRIVE_SYNC_REQUESTED.value: "drive_sync_stream",
    NatsSubjects.EMAIL_SEND_OTP.value: "email_stream",
}


class NatsClient:
    _nc: Optional[NATS] = None
    _js: Optional[JetStreamContext] = None

    @staticmethod
    async def connect(
        *,
        host: str | None = None,
        port: int | None = None,
        user: str | None = None,
        password: str | None = None,
    ) -> None:
        if NatsClient._nc is None:
            nc = NATS()
            await nc.connect(
                servers=[
                    f"nats://{host or settings.NATS_HOST}:{port or settings.NATS_PORT}"
                ],
                user=user or settings.NATS_USER,
                password=password or settings.NATS_PASSWORD,
            )
            NatsClient._nc = nc
            NatsClient._js = nc.jetstream()  # type: ignore

    @staticmethod
    async def close() -> None:
        if NatsClient._nc and not NatsClient._nc.is_closed:
            try:
                await NatsClient._nc.drain()
                await NatsClient._nc.close()
            finally:
                NatsClient._nc = None
                NatsClient._js = None

    @staticmethod
    async def publish(subject: NatsSubjects | str, message: bytes) -> None:
        if NatsClient._nc is None:
            await NatsClient.connect()
        nc = NatsClient._nc
        assert nc is not None
        subject_name = subject.value if isinstance(subject, NatsSubjects) else subject
        await nc.publish(subject_name, message)

    @staticmethod
    async def subscribe(
        subject: NatsSubjects | str, callback: Callable[[Any], Any]
    ) -> None:
        if NatsClient._nc is None:
            await NatsClient.connect()
        nc = NatsClient._nc
        assert nc is not None

        async def _wrapper(msg: Msg) -> None:
            await callback(msg.data)

        subject_name = subject.value if isinstance(subject, NatsSubjects) else subject
        await nc.subscribe(subject_name, cb=_wrapper)  # type: ignore

    @staticmethod
    async def js_publish(
        subject: NatsSubjects | str, message: bytes, stream_name: str | None = None
    ) -> None:
        if NatsClient._js is None:
            await NatsClient.connect()
        js = NatsClient._js
        assert js is not None
        subject_name = subject.value if isinstance(subject, NatsSubjects) else subject
        resolved_stream = stream_name or SUBJECT_TO_STREAM.get(subject_name)
        if resolved_stream is None:
            logger.warning(
                f"No stream mapped for subject {subject_name}, but js_publish was called."
            )
            return await NatsClient.publish(subject, message)

        await NatsClient.ensure_stream(
            stream_name=resolved_stream, subjects=[subject_name]
        )
        await js.publish(subject_name, message, stream=resolved_stream)

    @staticmethod
    async def js_subscribe(
        subject: NatsSubjects | str,
        callback: Callable[[Any], Any],
        stream_name: str | None = None,
        durable_name: str | None = None,
        ack_policy: AckPolicy = AckPolicy.EXPLICIT,
        max_ack_pending: int | None = None,
        ack_wait_seconds: float | None = None,
        max_deliver: int | None = None,
        on_give_up: Callable[[bytes, Exception, int], Awaitable[None]] | None = None,
    ) -> None:
        """Push-subscribe a durable consumer.

        on_give_up, when given, is called with the message data, the last
        error and the number of deliveries once the message has failed its
        final retry, before it is
        terminated, so the caller can record the failure somewhere visible.

        max_ack_pending, ack_wait_seconds and max_deliver, when given, are
        applied to the consumer on the server, including one that already
        exists (nats-py would otherwise keep its old settings). A callback
        that handles one message at a time needs the first two: few messages
        handed out at once, and enough time for each before the server
        redelivers it. max_deliver stops a message that kills the process
        (out of memory) from being redelivered forever: a crash raises no
        exception, so the retry limit of the wrapper never sees it.
        """
        if NatsClient._js is None:
            await NatsClient.connect()

        subject_name = subject.value if isinstance(subject, NatsSubjects) else subject
        resolved_stream = stream_name or SUBJECT_TO_STREAM.get(subject_name)
        if not resolved_stream:
            raise ValueError(
                f"Cannot js_subscribe to {subject_name}: no stream mapped."
            )

        resolved_durable = durable_name or f"{resolved_stream}_consumer"

        await NatsClient.ensure_stream(
            stream_name=resolved_stream, subjects=[subject_name]
        )

        create_config: ConsumerConfig | None = None
        if any(v is not None for v in (max_ack_pending, ack_wait_seconds, max_deliver)):
            create_config = await NatsClient._apply_consumer_limits(
                stream_name=resolved_stream,
                durable_name=resolved_durable,
                max_ack_pending=max_ack_pending,
                ack_wait_seconds=ack_wait_seconds,
                max_deliver=max_deliver,
            )

        async def _wrapper(msg: Msg) -> None:
            try:
                await callback(msg.data)
            except Exception as exc:
                await NatsClient._settle_failed_message(
                    msg, subject_name, exc, on_give_up=on_give_up
                )
                return
            await msg.ack()

        js = NatsClient._js
        assert js is not None
        await js.subscribe(
            subject=subject_name,
            stream=resolved_stream,
            durable=resolved_durable,
            cb=_wrapper,
            deliver_policy=DeliverPolicy.NEW,
            config=create_config,
            # ack_policy=ack_policy
        )

    @staticmethod
    async def _settle_failed_message(
        msg: Msg,
        subject_name: str,
        exc: Exception,
        on_give_up: Callable[[bytes, Exception, int], Awaitable[None]] | None = None,
    ) -> None:
        """Retry a failed message later, then give up on it.

        A bare nak redelivers at once and forever, so one message that can
        never succeed (a missing enum value, a deleted row) kept a worker and
        the database busy without end. Retries now wait longer each time, and
        after MAX_DELIVERIES the message is terminated and logged.
        """
        try:
            delivered = msg.metadata.num_delivered
        except Exception:
            delivered = 1
        if delivered >= MAX_DELIVERIES:
            logger.error(
                "Giving up on a message from %s after %d deliveries: %s",
                subject_name,
                delivered,
                exc,
                exc_info=exc,
            )
            if on_give_up is not None:
                try:
                    await on_give_up(msg.data, exc, delivered)
                except Exception:
                    logger.exception(
                        "Recording the give-up of a message from %s failed",
                        subject_name,
                    )
            await msg.term()
            return
        delay = retry_delay_seconds(delivered)
        logger.warning(
            "Message from %s failed (delivery %d of %d), retrying in %ds: %s",
            subject_name,
            delivered,
            MAX_DELIVERIES,
            delay,
            exc,
        )
        await msg.nak(delay=delay)

    @staticmethod
    async def _apply_consumer_limits(
        *,
        stream_name: str,
        durable_name: str,
        max_ack_pending: int | None,
        ack_wait_seconds: float | None,
        max_deliver: int | None = None,
    ) -> ConsumerConfig | None:
        """Update an existing durable consumer to these limits and return None,
        or return them as the config to create it with. All are settings the
        server lets a live consumer change, so no pending message is lost."""
        limits: dict[str, Any] = {}
        if max_ack_pending is not None:
            limits["max_ack_pending"] = max_ack_pending
        if ack_wait_seconds is not None:
            limits["ack_wait"] = ack_wait_seconds
        if max_deliver is not None:
            limits["max_deliver"] = max_deliver

        js = NatsClient._js
        assert js is not None
        try:
            info = await js.consumer_info(stream_name, durable_name)
        except NotFoundError:
            return ConsumerConfig(**limits)

        current = info.config
        if any(getattr(current, key) != value for key, value in limits.items()):
            await js.add_consumer(
                stream_name, config=dataclasses.replace(current, **limits)
            )
            logger.info(
                "Updated consumer %s/%s: %s",
                stream_name,
                durable_name,
                ", ".join(f"{key}={value}" for key, value in limits.items()),
            )
        return None

    @staticmethod
    async def ensure_stream(*, stream_name: str, subjects: list[str]) -> None:
        if NatsClient._js is None:
            await NatsClient.connect()
        js = NatsClient._js
        assert js is not None
        try:
            info = await js.stream_info(stream_name)
        except NotFoundError:
            await js.add_stream(  # type: ignore
                name=stream_name,
                config=StreamConfig(
                    name=stream_name,
                    subjects=subjects,
                ),
            )
            return

        # A stream holds one subject per kind of message, and each publisher and
        # worker only names its own: add the ones an existing stream lacks.
        missing = [s for s in subjects if s not in (info.config.subjects or [])]
        if not missing:
            return
        info.config.subjects = [*(info.config.subjects or []), *missing]
        try:
            await js.update_stream(config=info.config)
        except APIError as exc:
            # E.g. a wildcard already covers them: publishing will tell.
            logger.warning("Could not add %s to stream %s: %s", missing, stream_name, exc)
