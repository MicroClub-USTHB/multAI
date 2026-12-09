import io
import uuid
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from PIL import Image

from app.infra.minio import ObjectStat
from app.service.staged_upload_storage import StagedUploadStorageService


MAX_DIRECT_UPLOAD_SIZE = 20 * 1024 * 1024
RAW_KEY = "staging/upload-requests/request/photo.jpg"


def image_bytes(format="JPEG", size=(64, 64)):
    output = io.BytesIO()
    Image.new("RGB", size, "red").save(output, format=format)
    return output.getvalue()


class MemoryBucket:
    def __init__(self, data, content_type="image/jpeg"):
        self.objects = {RAW_KEY: (data, "photo.jpg", content_type)}
        self.stat_override = None
        self.before_read = None
        self.read_limits = []
        self.writes = []

    async def stat(self, key):
        if self.stat_override is not None:
            return self.stat_override
        stored = self.objects.get(key)
        if stored is None:
            return None
        return ObjectStat(size=len(stored[0]), content_type=stored[2])

    async def get(self, key, *, max_size=None):
        self.read_limits.append(max_size)
        if self.before_read is not None:
            self.before_read()
            self.before_read = None
        value = self.objects[key]
        if max_size is not None and len(value[0]) > max_size:
            raise HTTPException(
                status_code=400, detail="File exceeds maximum allowed size"
            )
        return value

    async def put_bytes(self, *, data, object_name, content_type, filename=None):
        self.writes.append(object_name)
        self.objects[object_name] = (data, filename or object_name, content_type)
        return object_name

    async def copy(self, *, source_object_name, target_object_name):
        self.objects[target_object_name] = self.objects[source_object_name]
        return target_object_name


def storage_with(bucket):
    service = StagedUploadStorageService()
    service.bucket = bucket
    return service


@pytest.mark.asyncio
async def test_presigned_uploads_use_only_the_expiring_raw_source_prefix():
    bucket = MemoryBucket(image_bytes())
    bucket.presigned_put_url = AsyncMock(return_value="https://minio.local/signed")
    service = storage_with(bucket)

    storage_key, url = await service.create_presigned_staging_upload(
        upload_request_id=uuid.uuid4(),
        photo_id=uuid.uuid4(),
        file_name="photo.jpg",
        expires_seconds=1800,
    )

    assert storage_key.startswith("staging/direct-upload-sources/")
    assert url == "https://minio.local/signed"
    bucket.presigned_put_url.assert_awaited_once_with(storage_key, expires_seconds=1800)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("format", "expected_type"),
    [("JPEG", "image/jpeg"), ("PNG", "image/png"), ("WEBP", "image/webp")],
)
async def test_confirmation_stores_the_detected_type_and_exact_bytes(
    format, expected_type
):
    data = image_bytes(format)
    bucket = MemoryBucket(data, content_type="IMAGE/PNG; charset=binary")
    service = storage_with(bucket)

    result = await service.validate_and_freeze_direct_upload(
        staging_storage_key=RAW_KEY, file_name="photo.jpg"
    )

    assert result.storage_key != RAW_KEY
    assert result.content_type == expected_type
    assert result.size_bytes == len(data)
    assert bucket.objects[result.storage_key] == (data, "photo.jpg", expected_type)
    assert bucket.read_limits == [MAX_DIRECT_UPLOAD_SIZE]


@pytest.mark.asyncio
async def test_replaying_original_put_cannot_change_preview_or_promoted_photo():
    original = image_bytes()
    bucket = MemoryBucket(original)
    service = storage_with(bucket)
    confirmed = await service.validate_and_freeze_direct_upload(
        staging_storage_key=RAW_KEY, file_name="photo.jpg"
    )

    # An unexpired presigned PUT can still replace the original upload target.
    bucket.objects[RAW_KEY] = (b"<html>replacement</html>", "photo.jpg", "text/html")

    preview = await service.get_preview(confirmed.storage_key)
    final_key = await service.promote_to_final(
        event_id=uuid.uuid4(),
        photo_id=uuid.uuid4(),
        file_name="photo.jpg",
        staging_storage_key=confirmed.storage_key,
    )

    assert preview.data == original
    assert preview.content_type == "image/jpeg"
    assert bucket.objects[final_key] == (original, "photo.jpg", "image/jpeg")


@pytest.mark.asyncio
async def test_html_declared_as_jpeg_is_rejected():
    bucket = MemoryBucket(b"<!doctype html><script>alert(1)</script>")

    with pytest.raises(HTTPException) as raised:
        await storage_with(bucket).validate_and_freeze_direct_upload(
            staging_storage_key=RAW_KEY, file_name="photo.jpg"
        )

    assert raised.value.status_code == 400
    assert bucket.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "content_type", ["text/html", "image/svg+xml", "application/octet-stream", ""]
)
async def test_confirmation_rejects_unsupported_stored_metadata(content_type):
    bucket = MemoryBucket(image_bytes(), content_type=content_type)

    with pytest.raises(HTTPException) as raised:
        await storage_with(bucket).validate_and_freeze_direct_upload(
            staging_storage_key=RAW_KEY, file_name="photo.jpg"
        )

    assert raised.value.status_code == 400
    assert bucket.writes == []


@pytest.mark.asyncio
async def test_replacing_raw_object_between_stat_and_read_cannot_bypass_validation():
    bucket = MemoryBucket(image_bytes())

    def replace_raw():
        bucket.objects[RAW_KEY] = (
            b"<html>not a photo</html>",
            "photo.jpg",
            "image/jpeg",
        )

    bucket.before_read = replace_raw

    with pytest.raises(HTTPException) as raised:
        await storage_with(bucket).validate_and_freeze_direct_upload(
            staging_storage_key=RAW_KEY, file_name="photo.jpg"
        )

    assert raised.value.status_code == 400
    assert bucket.writes == []


@pytest.mark.asyncio
async def test_oversized_actual_body_is_rejected_even_if_stat_was_small():
    bucket = MemoryBucket(b"x" * (MAX_DIRECT_UPLOAD_SIZE + 1))
    bucket.stat_override = ObjectStat(size=1, content_type="image/jpeg")

    with pytest.raises(HTTPException) as raised:
        await storage_with(bucket).validate_and_freeze_direct_upload(
            staging_storage_key=RAW_KEY, file_name="photo.jpg"
        )

    assert raised.value.status_code == 400
    assert bucket.read_limits == [MAX_DIRECT_UPLOAD_SIZE]
    assert bucket.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("size", [0, MAX_DIRECT_UPLOAD_SIZE + 1])
async def test_invalid_size_metadata_is_rejected_before_download(size):
    bucket = MemoryBucket(image_bytes())
    bucket.stat_override = ObjectStat(size=size, content_type="image/jpeg")

    with pytest.raises(HTTPException) as raised:
        await storage_with(bucket).validate_and_freeze_direct_upload(
            staging_storage_key=RAW_KEY, file_name="photo.jpg"
        )

    assert raised.value.status_code == 400
    assert bucket.read_limits == []
    assert bucket.writes == []


@pytest.mark.asyncio
async def test_missing_upload_does_not_create_a_snapshot():
    bucket = MemoryBucket(image_bytes())
    bucket.objects.clear()

    with pytest.raises(HTTPException) as raised:
        await storage_with(bucket).validate_and_freeze_direct_upload(
            staging_storage_key=RAW_KEY, file_name="photo.jpg"
        )

    assert raised.value.status_code == 400
    assert bucket.writes == []


@pytest.mark.asyncio
async def test_upload_disappearing_after_stat_is_a_validation_failure():
    bucket = MemoryBucket(image_bytes())
    bucket.get = AsyncMock(
        side_effect=HTTPException(status_code=404, detail="File not found")
    )

    with pytest.raises(HTTPException) as raised:
        await storage_with(bucket).validate_and_freeze_direct_upload(
            staging_storage_key=RAW_KEY, file_name="photo.jpg"
        )

    assert raised.value.status_code == 400
    assert bucket.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("content_type", ["image/heic", "image/heif"])
async def test_real_heif_image_retains_supported_format(content_type):
    from pillow_heif import from_pillow

    output = io.BytesIO()
    from_pillow(Image.new("RGB", (64, 64), "red")).save(output)
    data = output.getvalue()
    bucket = MemoryBucket(data, content_type)

    confirmed = await storage_with(bucket).validate_and_freeze_direct_upload(
        staging_storage_key=RAW_KEY, file_name="photo.heic"
    )

    assert confirmed.content_type in {"image/heic", "image/heif"}
    assert bucket.objects[confirmed.storage_key][0] == data


@pytest.mark.asyncio
async def test_each_confirmation_attempt_has_a_separate_destination():
    bucket = MemoryBucket(image_bytes())
    service = storage_with(bucket)

    first = await service.validate_and_freeze_direct_upload(
        staging_storage_key=RAW_KEY, file_name="photo.jpg"
    )
    second = await service.validate_and_freeze_direct_upload(
        staging_storage_key=RAW_KEY, file_name="photo.jpg"
    )

    assert first.storage_key != second.storage_key
    assert first.storage_key != RAW_KEY
    assert second.storage_key != RAW_KEY


@pytest.mark.asyncio
async def test_staff_photos_do_not_gain_enrollment_dimension_limits():
    bucket = MemoryBucket(image_bytes("PNG", size=(8192, 1)), "image/png")

    confirmed = await storage_with(bucket).validate_and_freeze_direct_upload(
        staging_storage_key=RAW_KEY, file_name="panorama.png"
    )

    assert confirmed.content_type == "image/png"
