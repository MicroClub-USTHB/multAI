# 008 - Direct upload confirmation could be bypassed by replaying the PUT

## Problem

[Issue #175](https://github.com/MicroClub-USTHB/multAI/issues/175) describes how a
presigned PUT remains usable after confirmation. Previously confirmation checked
only the uploader's Content-Type metadata. Replaying the PUT could replace a
confirmed file before staff preview or promotion. The background reconciler could
also confirm files without checking their type.

## Fix

- `app/infra/minio.py:153` bounds the bytes read from storage, including when an
  object changes between stat and download, and closes the response on errors.
- `app/service/staged_upload_storage.py:142` checks the stored metadata and actual
  file signature, then writes those exact bytes with their detected MIME type to
  a fresh `staging/confirmed-upload-requests/` key. That key has no presigned PUT.
- `app/service/upload_requests.py:962` and
  `app/worker/upload_reconciler/main.py:23` use the same validation operation.
- `db/queries/upload_request_photos.sql:71` saves the accepted key, MIME and size
  together in the conditional confirmation update. Competing attempts use
  different keys; the losing attempt deletes only its own unused snapshot.
- Repeated confirmation reuses the accepted photo. Staff preview and promotion
  follow the saved key, so an outstanding PUT can no longer replace its bytes.

The existing 20 MiB staff photo limit and JPEG, PNG, WebP, HEIC/HEIF formats are
preserved. File signatures are checked without adding the enrollment flow's
dimension restrictions or decoding large event photos on the API process.

## Temporary object retention

New PUT destinations use `staging/direct-upload-sources/`. MinIO initialization
adds an enabled, one-day expiration rule for that prefix, preserving existing
rules. Expiration runs asynchronously through MinIO's lifecycle scheduler. Resume
persists the reissued source key, including for pending uploads created before
this change.

The source is retained until lifecycle expiration so a rolled-back confirmation
can be retried. A new accepted upload therefore temporarily has a second copy,
up to 20 MiB. Confirmed snapshots and Drive staging have different prefixes.
Legacy source objects under `staging/upload-requests/`, and snapshots orphaned by
a later transaction rollback, need separate cleanup; applying a blanket expiry
to that shared prefix could delete live Drive imports. Existing uploaded records
are not rewritten by this change; their old PUT URLs expire normally.

## Regression coverage

- `tests/unit/test_staged_upload_storage.py`: replay the raw PUT after validation
  and verify preview and promotion retain the original bytes; reject disguised
  HTML, unsupported types and oversized downloads; cover stat/read races and
  real JPEG, PNG, WebP and HEIF files.
- `tests/unit/test_direct_uploads.py`: persist trusted metadata/key, retain
  accepted snapshots on repeat confirmation, isolate competing attempts, clean
  failed updates and preserve retries on transient storage errors.
- `tests/unit/test_upload_reconciler.py`: enforce the same validation in the
  background worker, continue past invalid files and handle update races.
- `tests/unit/test_minio.py`: bound actual downloads, close failed responses and
  preserve unrelated lifecycle rules when configuring temporary source expiry.

Run from `backend/`:

```sh
uv run pytest tests/unit/test_direct_uploads.py tests/unit/test_staged_upload_storage.py tests/unit/test_minio.py tests/unit/test_upload_reconciler.py
uv run ruff check .
```
