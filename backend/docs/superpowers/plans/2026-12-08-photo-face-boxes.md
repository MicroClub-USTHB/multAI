# Photo Face Boxes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Member and staff photo lists return where the faces are on each photo (issue #40).

**Architecture:** The photo worker records the decoded image's size next to each box in `photo_faces.bbox`. A `FaceBoxService` turns stored pixel boxes into 0-to-1 fractions with one query per page and, for members, flags their own face. A one-off task adds the size to photos analysed before.

**Tech Stack:** Python 3.12, FastAPI, sqlc 1.31.1 (asyncpg), PostgreSQL + pgvector, OpenCV, pytest.

**Spec:** `backend/docs/superpowers/specs/2026-12-08-photo-face-boxes-design.md`

## Global Constraints

- All paths below are relative to `backend/`; run commands from there.
- No database migration, no new endpoint, no UI change.
- Never return embeddings, user ids or names with a box.
- `db/generated/` is only ever written by sqlc.
- Done means `uv run ruff check .`, `uv run mypy .` and `uv run pytest tests/` are clean.

## Review Focus

- A sideways phone photo (EXIF orientation): the box must sit on the face as displayed. (Task 1)
- A face at the edge, where the detector returns coordinates outside the image: values stay in 0..1. (Task 2)
- An empty gallery page: no query, no error. (Task 2)
- A group-photo approval whose face is no longer within the threshold (member retook their face): nobody is flagged. (Task 2)
- An original that is gone from both storage and Drive during the backfill: skipped and counted, the run continues. (Task 4)

---

### Task 1: The worker records the image size with each box

**Files:**
- Modify: `app/service/face_embedding.py`, `app/schema/internal/single_face_match.py`, `app/service/face_match.py`, `app/worker/photo_worker/main.py`
- Test: `tests/unit/test_face_box_recording.py`

**Interfaces:**
- Produces: `decode_image(payload: FaceImagePayload) -> np.ndarray` (module level in `face_embedding.py`; `FaceEmbeddingService._decode_image` calls it).
- Produces: `DetectedFace.image_width: int | None = None`, `DetectedFace.image_height: int | None = None`.
- Produces: `BBoxPayload.image_width / image_height: int | None = None`; stored JSON keys `x1, y1, x2, y2, image_width, image_height`, the last two omitted when unknown.

- [ ] **Step 1: Write the failing tests**: a 300x200 JPEG with EXIF orientation 6 decodes to shape `(300, 200)`; `detect_faces` on a 300x200 image gives `image_width == 300, image_height == 200`; both `_handle_single_face` and `_handle_group_photo` store JSON equal to `{"x1": 1.0, "y1": 2.0, "x2": 30.0, "y2": 40.0, "image_width": 300, "image_height": 200}`.
- [ ] **Step 2:** `uv run pytest tests/unit/test_face_box_recording.py` fails.
- [ ] **Step 3:** Implement. Both worker paths build the box with one helper, `_bbox_of(face: DetectedFace) -> BBoxPayload`, and serialise with `model_dump_json(exclude_none=True)`.
- [ ] **Step 4:** `uv run pytest tests/unit` passes, including the untouched `test_face_match_service.py`.
- [ ] **Step 5:** Commit `feat(photo-worker): record the image size with each face box`.

### Task 2: Queries and `FaceBoxService`

**Files:**
- Modify: `db/queries/photo_faces.sql`, `db/generated/photo_faces.py` (sqlc), `app/container.py`
- Create: `app/schema/response/face_box.py`, `app/service/face_boxes.py`
- Test: `tests/unit/test_face_boxes.py`, `tests/integration/test_face_box_queries.py`

**Interfaces:**
- Produces: `FaceBox(x1, y1, x2, y2: float)`, `MemberFaceBox(FaceBox)` with `is_me: bool`.
- Produces: `normalise_box(raw: str | None) -> FaceBox | None`, rounded to 5 decimals, clamped to 0..1.
- Produces: `FaceBoxService(photo_face_querier=...)` with `for_staff(photo_ids: Sequence[UUID]) -> dict[UUID, list[FaceBox]]` and `for_member(*, user_id: UUID, photo_ids: Sequence[UUID]) -> dict[UUID, list[MemberFaceBox]]`; `Container.face_box_service`.
- Produces (queries): `list_face_boxes_for_photos(photo_ids)`, `list_face_boxes_for_member(user_id, photo_ids)`, `list_photos_missing_face_image_size()`, `set_face_image_size(photo_id, image_width, image_height)`.

- [ ] **Step 1: Write the failing unit tests**
  - `{"x1":30,"y1":40,"x2":60,"y2":80,"image_width":300,"image_height":200}` gives `FaceBox(x1=0.1, y1=0.2, x2=0.2, y2=0.4)`.
  - `x1=-12.5, x2=330` on that image clamps to `0.0` and `1.0`.
  - `None`, `""`, `"not json"`, `"[1,2]"`, a box without size, `image_width: 0` each give `None`.
  - Empty `photo_ids`: `{}` and the querier is not called.
  - A linked face is `is_me` and the others are not, whatever the distances.
  - Approval without link: distances `0.45, 0.2` give `[False, True]`; distances `0.9, 0.7` give `[False, False]`.
  - No link, no approval: distance `0.1` gives `[False]`.
  - Closest face has no size: it is dropped and the other face is not flagged.
- [ ] **Step 2: Write the integration test**: against real Postgres in a rolled-back transaction (fixtures as in `test_match_event_participants.py`): the member query reports link, approval and distance per face in `face_index` order; a photo with an unsized box is listed by `list_photos_missing_face_image_size` and not after `set_face_image_size`, which keeps `x1..y2`.
- [ ] **Step 3: Add the queries**

```sql
-- name: ListFaceBoxesForPhotos :many
SELECT photo_id, bbox
FROM photo_faces
WHERE photo_id = ANY(sqlc.arg(photo_ids)::uuid[])
ORDER BY photo_id, face_index;

-- name: ListFaceBoxesForMember :many
-- Only for photos the member may already see.
SELECT pf.photo_id,
       pf.bbox,
       EXISTS (
           SELECT 1 FROM face_matches fm
           WHERE fm.photo_face_id = pf.id AND fm.user_id = sqlc.arg(user_id)
       ) AS is_linked,
       EXISTS (
           SELECT 1 FROM photo_approvals pa
           WHERE pa.photo_id = pf.photo_id AND pa.user_id = sqlc.arg(user_id)
       ) AS was_asked,
       COALESCE(
           pf.embedding <=> (SELECT face_embedding FROM users WHERE users.id = sqlc.arg(user_id)),
           2
       )::float8 AS distance
FROM photo_faces pf
WHERE pf.photo_id = ANY(sqlc.arg(photo_ids)::uuid[])
ORDER BY pf.photo_id, pf.face_index;

-- name: ListPhotosMissingFaceImageSize :many
SELECT DISTINCT photo_id
FROM photo_faces
WHERE bbox IS NOT NULL AND bbox::jsonb -> 'image_width' IS NULL;

-- name: SetFaceImageSize :exec
UPDATE photo_faces
SET bbox = (bbox::jsonb || jsonb_build_object(
        'image_width', sqlc.arg(image_width)::int,
        'image_height', sqlc.arg(image_height)::int
    ))::text
WHERE photo_id = sqlc.arg(photo_id) AND bbox IS NOT NULL;
```

- [ ] **Step 4:** Dump the schema from a migrated throwaway Postgres to `db/schema.sql` (as `make m-up` does), run `sqlc generate --file db/sqlc.yaml`, and check `git diff db/generated` holds only the four additions.
- [ ] **Step 5:** Implement the schemas and service. Own-face rule: linked faces; else, if asked, the face with the smallest distance when it is `<= worker settings.similarity_threshold`. Decide on all faces before dropping those `normalise_box` rejects.
- [ ] **Step 6:** Unit and integration tests pass. Commit `feat(photos): read face boxes as fractions of the image`.

### Task 3: The four endpoints return `faces`

**Files:**
- Modify: `app/router/mobile/photos.py`, `app/router/mobile/photo_approval.py`, `app/router/staff/event_photos.py`, `tests/unit/test_staff_event_photos.py`
- Test: `tests/unit/test_face_box_endpoints.py`

**Interfaces:**
- Consumes: `container.face_box_service.for_member / for_staff` from Task 2.

- [ ] **Step 1: Write the failing tests**: each of `list_my_photos`, member `list_event_photos`, `list_my_approvals` returns `faces == [{"x1": 0.1, "y1": 0.2, "x2": 0.2, "y2": 0.4, "is_me": True}]` for a photo with a face and `[]` for one without, and calls `for_member` once with the caller's `user_id` and the page's photo ids; staff `list_event_photos` returns boxes without `is_me`.
- [ ] **Step 2:** Run them, expect failures.
- [ ] **Step 3:** Implement; `EventPhotoItem.faces: list[FaceBox]`.
- [ ] **Step 4:** `uv run pytest tests/unit` passes. Commit `feat(photos): return face boxes with member and staff photo lists`.

### Task 4: Backfill for photos already analysed

**Files:**
- Create: `app/tasks/__init__.py`, `app/tasks/backfill_face_image_sizes.py`
- Modify: `../deploy/README.md`
- Test: `tests/unit/test_backfill_face_image_sizes.py`

**Interfaces:**
- Consumes: `decode_image` (Task 1), the two backfill queries (Task 2), `UserPhotoService.read_photo`.
- Produces: `BackfillResult(updated: int, failed: int)`; `backfill(photo_ids, *, read: Callable[[UUID], Awaitable[bytes]], save: Callable[[UUID, int, int], Awaitable[None]]) -> BackfillResult`; `python -m app.tasks.backfill_face_image_sizes`.

- [ ] **Step 1: Write the failing test**: three ids where one reads a 300x200 orientation-6 JPEG, one raises on read, one reads `b"junk"`: result is `BackfillResult(updated=1, failed=2)` and `save` was awaited once with `(good_id, 200, 300)`.
- [ ] **Step 2:** Run it, expect failure.
- [ ] **Step 3:** Implement. One short transaction per photo, none held across a download.
- [ ] **Step 4:** Run the task against the throwaway Postgres and MinIO with one stored photo; the box gains the size, and a second run updates 0.
- [ ] **Step 5:** Document the one-off command in `deploy/README.md`: run it with the `api` service, which can reach Drive.
- [ ] **Step 6:** Full check from Global Constraints. Commit `feat(photos): backfill the image size of existing face boxes`.
