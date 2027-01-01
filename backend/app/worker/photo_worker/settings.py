from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class PhotoWorkerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PHOTO_WORKER_")

    stream_name: str = Field("photo_processing")
    durable_name: str = Field("photo_processing_worker")
    similarity_threshold: float = Field(0.5)
    # A photo with several faces where a single member is recognised goes
    # straight to them, like a photo of them alone, when their face is the
    # main one (at least this share of the area of the largest face) and the
    # match is clear (distance below the max). Otherwise they are asked to
    # approve it, as for any group photo. A max of 0 turns this off.
    # Read by the photo worker and the API (past photos, "not me").
    single_member_max_distance: float = Field(0.35, ge=0)
    single_member_min_face_share: float = Field(0.5, ge=0, le=1)
    # The consumer only hands out this many photos at once, and waits this
    # long for each before redelivering it; otherwise a large import is
    # analysed several times. Each photo in flight holds its decoded image
    # next to the model (~800 MB): 4 at once went past the container's memory
    # limit and got the worker killed during a 1460-photo import.
    max_in_flight: int = Field(2, ge=1)
    ack_wait_seconds: float = Field(300.0, gt=0)
    # Deliveries before the server gives up on a photo. Above the retry limit
    # of NatsClient (10), so it only stops a photo that kills the worker
    # every time it is analysed.
    max_deliver: int = Field(12, ge=1)


settings = PhotoWorkerSettings()  # type: ignore
