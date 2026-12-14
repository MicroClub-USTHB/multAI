"""Issue #144: favourites and albums only hold photos the member may see,
and only the owner touches an album."""

import uuid
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import HTTPException

from app.core.exceptions import AppException
from app.service.user_collections import UserCollectionsService

ME, OTHER = uuid.uuid4(), uuid.uuid4()
VISIBLE, HIDDEN = uuid.uuid4(), uuid.uuid4()


class Photos:
    async def get_viewable_photo(self, *, user_id: uuid.UUID, photo_id: uuid.UUID) -> Any:
        if photo_id != VISIBLE:
            raise AppException.forbidden("You don't have access to this photo")
        return SimpleNamespace(id=photo_id)


class Store:
    def __init__(self) -> None:
        self.favorites: set[tuple[uuid.UUID, uuid.UUID]] = set()
        self.album = SimpleNamespace(id=uuid.uuid4(), user_id=ME)
        self.album_photos: list[uuid.UUID] = []

    async def add_favorite_photo(self, *, user_id: uuid.UUID, photo_id: uuid.UUID) -> None:
        self.favorites.add((user_id, photo_id))

    async def get_album(self, *, id: uuid.UUID, user_id: uuid.UUID) -> Any:
        return self.album if id == self.album.id and user_id == self.album.user_id else None

    async def add_album_photo(self, *, album_id: uuid.UUID, photo_id: uuid.UUID) -> None:
        self.album_photos.append(photo_id)


def make() -> tuple[UserCollectionsService, Store]:
    store = Store()
    return UserCollectionsService(store, Photos()), store  # type: ignore[arg-type]


async def test_favorite_needs_access() -> None:
    svc, store = make()
    await svc.add_favorite(ME, VISIBLE)
    with pytest.raises(HTTPException):
        await svc.add_favorite(ME, HIDDEN)
    assert store.favorites == {(ME, VISIBLE)}


async def test_only_the_owner_fills_an_album() -> None:
    svc, store = make()
    await svc.add_photos(ME, store.album.id, [VISIBLE, VISIBLE])
    assert store.album_photos == [VISIBLE]
    with pytest.raises(HTTPException):
        await svc.add_photos(OTHER, store.album.id, [VISIBLE])
    with pytest.raises(HTTPException):
        await svc.add_photos(ME, store.album.id, [HIDDEN])
