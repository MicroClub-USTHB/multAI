"""Zips: a whole event, and the member's backup with its restore."""

import os
import uuid
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from app.container import Container, get_container
from app.core.exceptions import AppException
from app.deps.rate_limit import RateLimiter
from app.deps.token_auth import MobileUserSchema, require_onboarded_mobile_user
from app.service.photo_archive import (
    BACKUP_VERSION,
    MAX_PHOTOS,
    ArchivePhoto,
    new_manifest,
    safe_name,
    write_zip,
)

router = APIRouter()
PAGE = 100


def _zip_response(path: str, filename: str, written: int) -> FileResponse:
    return FileResponse(
        path,
        media_type="application/zip",
        filename=filename,
        headers={"X-Photo-Count": str(written), "Cache-Control": "private, no-store"},
        background=BackgroundTask(os.unlink, path),
    )


async def _reader(container: Container, user_id: uuid.UUID):  # type: ignore[no-untyped-def]
    async def read(photo_id: uuid.UUID) -> tuple[bytes, str, str]:
        return await container.user_photo_service.get_photo_bytes(user_id=user_id, photo_id=photo_id)

    return read


@router.get(
    "/photos/event/{event_id}/download",
    dependencies=[Depends(RateLimiter(requests=3, window=60))],
)
async def download_event(
    event_id: uuid.UUID,
    user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> FileResponse:
    """Every photo the member can see in one event, as one zip."""
    if not await container.participant_querier.is_user_in_event(event_id=event_id, user_id=user.user_id):
        raise AppException.forbidden("You haven't joined this event")
    event = await container.event_querier.get_event_by_id(id=event_id)
    folder = safe_name(event.name if event else "Event")
    photos: list[ArchivePhoto] = []
    offset = 0
    while len(photos) <= MAX_PHOTOS:
        page = await container.user_photo_service.list_event_photos(
            user_id=user.user_id, event_id=event_id, sort="asc", limit=PAGE, offset=offset
        )
        photos += [ArchivePhoto(id=p.id, folder=folder, taken=p.taken_at or p.created_at) for p in page]
        if len(page) < PAGE:
            break
        offset += PAGE
    if not photos:
        raise AppException.not_found("No photos to download in this event yet")
    path, written = await write_zip(photos, await _reader(container, user.user_id))
    return _zip_response(path, f"{folder}.zip", written)


@router.get("/backup", dependencies=[Depends(RateLimiter(requests=2, window=300))])
async def download_backup(
    user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> FileResponse:
    """Every photo the member is in, one folder per event, plus backup.json
    (favourites, albums, settings) to restore them later."""
    names: dict[uuid.UUID, str] = {
        e.id: safe_name(e.name) for e in await container.event_service.get_my_events(user.user_id)
    }
    photos: list[ArchivePhoto] = []
    offset = 0
    while len(photos) <= MAX_PHOTOS:
        page = await container.user_photo_service.list_photos(
            user_id=user.user_id, sort="asc", limit=PAGE, offset=offset
        )
        photos += [
            ArchivePhoto(id=p.id, folder=names.get(p.event_id, "Other"), taken=p.taken_at or p.created_at)
            for p in page
        ]
        if len(page) < PAGE:
            break
        offset += PAGE

    collections = container.user_collections_service
    favorites: list[str] = []
    offset = 0
    while True:
        rows, _total = await collections.list_favorites(user.user_id, limit=PAGE, offset=offset)
        favorites += [str(r.id) for r in rows]
        if len(rows) < PAGE:
            break
        offset += PAGE
    albums: list[dict[str, Any]] = []
    for album in await collections.list_albums(user.user_id):
        ids: list[str] = []
        offset = 0
        while True:
            rows = await collections.list_album_photos(user.user_id, album.id, limit=PAGE, offset=offset)
            ids += [str(r.id) for r in rows]
            if len(rows) < PAGE:
                break
            offset += PAGE
        albums.append({"name": album.name, "photo_ids": ids})

    prefs = await container.user_preferences_service.get(user.user_id)
    manifest = {
        **new_manifest(user_id=user.user_id, email=user.email),
        "photo_ids": [str(p.id) for p in photos],
        "favorites": favorites,
        "albums": albums,
        "preferences": prefs.as_dict(),
    }
    path, written = await write_zip(photos, await _reader(container, user.user_id), manifest=manifest)
    return _zip_response(path, "MultiAI-backup.zip", written)


class BackupAlbum(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    photo_ids: list[uuid.UUID] = Field(default_factory=list, max_length=MAX_PHOTOS)


class BackupManifest(BaseModel):
    app: str
    version: int
    favorites: list[uuid.UUID] = Field(default_factory=list, max_length=MAX_PHOTOS)
    albums: list[BackupAlbum] = Field(default_factory=list, max_length=200)
    preferences: dict[str, bool] = Field(default_factory=dict)


class RestoreResult(BaseModel):
    favorites: int
    albums: int
    album_photos: int
    skipped_photos: int
    preferences: bool


@router.post(
    "/backup/restore",
    response_model=RestoreResult,
    dependencies=[Depends(RateLimiter(requests=5, window=300))],
)
async def restore_backup(
    manifest: BackupManifest,
    user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> RestoreResult:
    """Brings back favourites, albums and settings from backup.json. Photos the
    member can no longer see are skipped; albums with the same name are merged."""
    if manifest.app != "multai" or manifest.version > BACKUP_VERSION:
        raise AppException.bad_request("This file is not a MultiAI backup this app can read")
    collections = container.user_collections_service
    skipped: set[uuid.UUID] = set()

    favorites = 0
    for pid in dict.fromkeys(manifest.favorites):
        try:
            await collections.add_favorite(user.user_id, pid)
            favorites += 1
        except Exception:
            skipped.add(pid)

    existing = {a.name.strip().lower(): a.id for a in await collections.list_albums(user.user_id)}
    albums = album_photos = 0
    for album in manifest.albums:
        key = album.name.strip().lower()
        album_id = existing.get(key)
        if album_id is None:
            album_id = (await collections.create_album(user.user_id, album.name)).id
            existing[key] = album_id
            albums += 1
        for pid in dict.fromkeys(album.photo_ids):
            try:
                await collections.add_photos(user.user_id, album_id, [pid])
                album_photos += 1
            except Exception:
                skipped.add(pid)

    allowed = {
        "auto_approve_group_photos",
        "notify_all",
        "notify_new_pictures",
        "notify_fully_approved",
        "notify_needs_approval",
    }
    prefs = {k: v for k, v in manifest.preferences.items() if k in allowed}
    if prefs:
        await container.user_preferences_service.update(user.user_id, **prefs)
    return RestoreResult(
        favorites=favorites,
        albums=albums,
        album_photos=album_photos,
        skipped_photos=len(skipped),
        preferences=bool(prefs),
    )
