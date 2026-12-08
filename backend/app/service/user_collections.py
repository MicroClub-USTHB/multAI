"""Favourites and albums of a member (issue #144). A photo can only be added
when the member may see it (UserPhotoService.get_viewable_photo)."""

import uuid
from typing import Any

from app.core.exceptions import AppException
from app.service.user_photo import UserPhotoService
from db.generated import user_collections as collection_queries
from db.generated.models import UserAlbum


class UserCollectionsService:
    def __init__(
        self,
        querier: collection_queries.AsyncQuerier,
        photo_service: UserPhotoService,
    ) -> None:
        self.q = querier
        self.photos = photo_service

    # --- Favourites ---

    async def add_favorite(self, user_id: uuid.UUID, photo_id: uuid.UUID) -> None:
        await self.photos.get_viewable_photo(user_id=user_id, photo_id=photo_id)
        await self.q.add_favorite_photo(user_id=user_id, photo_id=photo_id)

    async def remove_favorite(self, user_id: uuid.UUID, photo_id: uuid.UUID) -> None:
        await self.q.remove_favorite_photo(user_id=user_id, photo_id=photo_id)

    async def list_favorites(
        self, user_id: uuid.UUID, *, limit: int, offset: int
    ) -> tuple[list[Any], int]:
        rows = [r async for r in self.q.list_favorite_photos(user_id=user_id, limit=limit, offset=offset)]
        total = await self.q.count_favorite_photos(user_id=user_id) or 0
        return rows, total

    async def favorite_ids(self, user_id: uuid.UUID, photo_ids: list[uuid.UUID]) -> set[uuid.UUID]:
        if not photo_ids:
            return set()
        return {pid async for pid in self.q.favorite_photo_ids_among(user_id=user_id, photo_ids=photo_ids)}

    # --- Albums ---

    async def create_album(self, user_id: uuid.UUID, name: str) -> UserAlbum:
        album = await self.q.create_album(user_id=user_id, name=name.strip())
        if album is None:
            raise AppException.internal_error("Failed to create the album")
        return album

    async def list_albums(self, user_id: uuid.UUID) -> list[Any]:
        return [a async for a in self.q.list_albums(user_id=user_id)]

    async def _own_album(self, user_id: uuid.UUID, album_id: uuid.UUID) -> UserAlbum:
        album = await self.q.get_album(id=album_id, user_id=user_id)
        if album is None:
            raise AppException.not_found("Album not found")
        return album

    async def rename_album(self, user_id: uuid.UUID, album_id: uuid.UUID, name: str) -> UserAlbum:
        album = await self.q.rename_album(id=album_id, user_id=user_id, name=name.strip())
        if album is None:
            raise AppException.not_found("Album not found")
        return album

    async def delete_album(self, user_id: uuid.UUID, album_id: uuid.UUID) -> None:
        await self._own_album(user_id, album_id)
        await self.q.delete_album(id=album_id, user_id=user_id)

    async def add_photos(self, user_id: uuid.UUID, album_id: uuid.UUID, photo_ids: list[uuid.UUID]) -> None:
        await self._own_album(user_id, album_id)
        for pid in dict.fromkeys(photo_ids):
            await self.photos.get_viewable_photo(user_id=user_id, photo_id=pid)
            await self.q.add_album_photo(album_id=album_id, photo_id=pid)

    async def remove_photos(self, user_id: uuid.UUID, album_id: uuid.UUID, photo_ids: list[uuid.UUID]) -> None:
        await self._own_album(user_id, album_id)
        for pid in dict.fromkeys(photo_ids):
            await self.q.remove_album_photo(album_id=album_id, photo_id=pid)

    async def list_album_photos(
        self, user_id: uuid.UUID, album_id: uuid.UUID, *, limit: int, offset: int
    ) -> list[Any]:
        await self._own_album(user_id, album_id)
        return [r async for r in self.q.list_album_photos(album_id=album_id, limit=limit, offset=offset)]
