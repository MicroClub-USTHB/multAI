"""Favourites and albums (issue #144)."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.container import Container, get_container
from app.deps.token_auth import MobileUserSchema, require_onboarded_mobile_user
from app.router.mobile.photos import _photo_items

router = APIRouter()


class AlbumBody(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)


class AlbumPhotosBody(BaseModel):
    photo_ids: list[UUID] = Field(..., min_length=1, max_length=200)


def _album(a: object) -> dict[str, object]:
    return {
        "id": str(a.id),  # type: ignore[attr-defined]
        "name": a.name,  # type: ignore[attr-defined]
        "created_at": a.created_at.isoformat(),  # type: ignore[attr-defined]
        "photo_count": getattr(a, "photo_count", 0),
        "cover_photo_ids": [str(p) for p in getattr(a, "cover_photo_ids", [])],
    }


@router.get("/favorites")
async def list_favorites(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> dict[str, object]:
    rows, total = await container.user_collections_service.list_favorites(
        user.user_id, limit=limit, offset=offset
    )
    items = await _photo_items(rows, user_id=user.user_id, container=container)
    return {"items": items, "total": total}


@router.put("/favorites/{photo_id}", status_code=204)
async def add_favorite(
    photo_id: UUID,
    user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> None:
    await container.user_collections_service.add_favorite(user.user_id, photo_id)


@router.delete("/favorites/{photo_id}", status_code=204)
async def remove_favorite(
    photo_id: UUID,
    user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> None:
    await container.user_collections_service.remove_favorite(user.user_id, photo_id)


@router.get("/albums")
async def list_albums(
    user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> list[dict[str, object]]:
    return [_album(a) for a in await container.user_collections_service.list_albums(user.user_id)]


@router.post("/albums", status_code=201)
async def create_album(
    body: AlbumBody,
    user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> dict[str, object]:
    return _album(await container.user_collections_service.create_album(user.user_id, body.name))


@router.patch("/albums/{album_id}")
async def rename_album(
    album_id: UUID,
    body: AlbumBody,
    user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> dict[str, object]:
    return _album(
        await container.user_collections_service.rename_album(user.user_id, album_id, body.name)
    )


@router.delete("/albums/{album_id}", status_code=204)
async def delete_album(
    album_id: UUID,
    user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> None:
    await container.user_collections_service.delete_album(user.user_id, album_id)


@router.get("/albums/{album_id}/photos")
async def list_album_photos(
    album_id: UUID,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> list[dict[str, object]]:
    rows = await container.user_collections_service.list_album_photos(
        user.user_id, album_id, limit=limit, offset=offset
    )
    return await _photo_items(rows, user_id=user.user_id, container=container)


@router.post("/albums/{album_id}/photos", status_code=204)
async def add_album_photos(
    album_id: UUID,
    body: AlbumPhotosBody,
    user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> None:
    await container.user_collections_service.add_photos(user.user_id, album_id, body.photo_ids)


@router.delete("/albums/{album_id}/photos", status_code=204)
async def remove_album_photos(
    album_id: UUID,
    body: AlbumPhotosBody,
    user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> None:
    await container.user_collections_service.remove_photos(user.user_id, album_id, body.photo_ids)
