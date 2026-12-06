from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class PhotoWorkerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PHOTO_WORKER_")

    stream_name: str = Field("photo_processing")
    durable_name: str = Field("photo_processing_worker")
    similarity_threshold: float = Field(0.5)
    # Photos are analysed one at a time, a few seconds each. The consumer only
    # hands out this many at once, and waits this long for each before
    # redelivering it; otherwise a large import is analysed several times.
    max_in_flight: int = Field(4, ge=1)
    ack_wait_seconds: float = Field(300.0, gt=0)


settings = PhotoWorkerSettings()  # type: ignore
