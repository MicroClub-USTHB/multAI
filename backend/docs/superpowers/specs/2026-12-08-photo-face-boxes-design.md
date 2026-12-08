# Return photos with their face boxes (issue #40)

## Intent

Issue #40: "return every photo with their bounding boxes". Clients need to know
where the faces are on a photo, and a member needs to know which one is theirs.

## Goals

- Every photo list response carries a `faces` list:
  `GET /user/photos`, `GET /user/photos/event/{event_id}`,
  `GET /user/photos/approvals`, `GET /staff/events/{event_id}/photos`.
- A box fits any copy of the photo (thumb, medium, original).
- Member responses flag the member's own face (`is_me`).

## Non-goals and anti-goals

- No UI changes in `pwa/`, `mobile/` or `frontend/`.
- No database migration, no new endpoint.
- Never return face embeddings, user ids or names with a box: a member learns
  nothing about who else is on a photo.
- Matching, approval and visibility rules do not change.

## Response shape

```json
"faces": [{"x1": 0.12, "y1": 0.2, "x2": 0.24, "y2": 0.41, "is_me": true}]
```

`x1, y1` is the top-left corner and `x2, y2` the bottom-right one, as fractions
(0 to 1) of the photo turned upright. Staff boxes have no `is_me`. A photo with
no faces has `[]`. A face whose image size was never recorded is left out, so
`faces` can be shorter than `face_count` until the backfill has run.

## Approaches

Delivering the boxes:

1. **Inline in the existing list responses (chosen).** One extra query per page,
   additive for current clients.
2. A `GET .../photos/{id}/faces` endpoint. One more request per photo shown.

Knowing the image size (boxes are stored in pixels of the original, whose size
is recorded nowhere):

1. **Store `image_width` and `image_height` in the `photo_faces.bbox` JSON
   (chosen).** No migration; old rows stay valid.
2. Columns on `photos`. Tidier, but needs a migration for the same result.
3. Read the image when listing. Far too slow.

## Which face is the member's

- A face linked to them (`face_matches`) is theirs.
- Group photos keep no such link, only an approval. There, it is the face on the
  photo closest to their enrolled face, if within the worker's threshold.
- Otherwise no box is flagged.

Known limit: with two near-identical faces on one group photo, the flag can land
on the other one. Recording the face on the approval would need a migration.

## Photos already analysed

A one-off task, `python -m app.tasks.backfill_face_image_sizes`, reads each such
original (storage, then the Drive copy), decodes it the way the worker does and
adds the size. It is safe to run again. It lives under `app/` because the Docker
image has no `scripts/`.
