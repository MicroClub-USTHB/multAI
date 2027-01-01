"""Conditional responses for stored photos.

A photo's bytes never change once stored (a new photo gets a new id and
storage key), so an entity tag derived from them lets a client that already
holds the image get a 304 instead of downloading megabytes again.
"""

from __future__ import annotations

import hashlib
from uuid import UUID

# Members: the browser keeps the image but asks before each reuse. The access
# check runs every time, so a photo that is rejected, or that the member can
# no longer see, stops showing at once instead of living on in a cache.
MEMBER_PHOTO_CACHE_CONTROL = "private, no-cache"
# Staff: reused for an hour without asking.
STAFF_PHOTO_CACHE_CONTROL = "private, max-age=3600"


def photo_etag(photo_id: UUID, storage_key: str, variant: str | None = None) -> str:
    """Tag of the original, or of one of its smaller copies."""
    source = f"{photo_id}:{storage_key}"
    if variant is not None:
        source = f"{source}:{variant}"
    digest = hashlib.sha256(source.encode()).hexdigest()
    return f'"{digest[:32]}"'


def storage_etag(tag: str) -> str:
    """Tag of a file whose bytes can be replaced, from storage's own tag of
    them: known before the file is read."""
    return f'"{hashlib.sha256(tag.encode()).hexdigest()[:32]}"'


def etag_matches(if_none_match: str | None, etag: str) -> bool:
    """Whether an If-None-Match header names this entity tag (weak or not)."""
    if not if_none_match:
        return False
    for candidate in if_none_match.split(","):
        candidate = candidate.strip()
        if candidate == "*":
            return True
        if candidate.removeprefix("W/") == etag:
            return True
    return False
