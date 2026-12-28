"""Event zips and backups: layout, manifest, and photos that can't be read."""

import json
import os
import uuid
import zipfile
from datetime import datetime

import pytest
from fastapi import HTTPException

from app.service import photo_archive
from app.service.photo_archive import ArchivePhoto, safe_name, write_zip

GOOD, BAD = uuid.uuid4(), uuid.uuid4()
WHEN = datetime(2026, 12, 5, 10, 0)


async def read(photo_id: uuid.UUID) -> tuple[bytes, str, str]:
    if photo_id == BAD:
        raise RuntimeError("gone")
    return b"jpeg-bytes", "x.jpg", "image/jpeg"


def test_safe_name_keeps_letters() -> None:
    assert safe_name("Micro/Club: Hack@thon 2026!") == "MicroClub Hackthon 2026"
    assert safe_name("///") == "Event"


async def test_zip_has_one_folder_per_event_and_the_manifest() -> None:
    photos = [ArchivePhoto(GOOD, "Hackathon", WHEN), ArchivePhoto(BAD, "Hackathon", WHEN)]
    path, written = await write_zip(photos, read, manifest={"app": "multai", "version": 1})
    try:
        assert written == 1
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            assert f"Hackathon/multai-2026-12-05-{str(GOOD)[:8]}.jpg" in names
            manifest = json.loads(z.read("backup.json"))
            assert manifest["missing_photo_ids"] == [str(BAD)]
    finally:
        os.unlink(path)


async def test_too_many_photos_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(photo_archive, "MAX_PHOTOS", 1)
    with pytest.raises(HTTPException):
        await write_zip([ArchivePhoto(GOOD, "E", WHEN)] * 2, read)
