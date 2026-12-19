-- name: CreatePhoto :one
INSERT INTO photos (
    event_id,
    storage_key,
    taken_at,
    day_number,
    visibility,
    source
) VALUES (
    $1, $2, $3, $4, $5, $6
)
RETURNING *;

-- name: GetPhotoById :one
SELECT * FROM photos WHERE id = $1;

-- name: LockPhotos :exec
-- Before reading the answers of a group photo to decide its status: two
-- members answering or leaving at once would each see the other as still
-- waiting, and the photo would wait for ever. Always in the same order, so
-- that two of them never block each other.
SELECT id FROM photos
WHERE id = ANY(sqlc.arg(photo_ids)::uuid[])
ORDER BY id
FOR NO KEY UPDATE;

-- name: UpdatePhotoStatus :one
UPDATE photos
SET status = $2
WHERE id = $1
RETURNING *;

-- name: UpdatePhotoVisibility :one
UPDATE photos
SET visibility = $2
WHERE id = $1
RETURNING *;

-- name: ListUserPhotos :many
SELECT p.*,
  (SELECT COUNT(*) FROM photo_faces pf2 WHERE pf2.photo_id = p.id)::int AS face_count
FROM photos p
WHERE p.status = 'approved'
-- Members see their own photos and low-confidence photos that staff reviewed
-- and published to an event they joined.
AND (
  (
    p.visibility = 'public'
    AND p.low_confidence_faces
    AND p.low_confidence_reviewed_at IS NOT NULL
    AND EXISTS (
      SELECT 1 FROM event_participants ep
      WHERE ep.event_id = p.event_id AND ep.user_id = $1
    )
  )
  OR EXISTS (
    SELECT 1 FROM photo_faces pf
    JOIN face_matches fm ON fm.photo_face_id = pf.id
    WHERE pf.photo_id = p.id AND fm.user_id = $1
  )
  OR EXISTS (
    SELECT 1 FROM photo_approvals pa
    WHERE pa.photo_id = p.id AND pa.user_id = $1
  )
)
AND ($2::uuid IS NULL OR p.event_id = $2)
ORDER BY
  CASE WHEN $3 = 'asc' THEN p.created_at END ASC,
  CASE WHEN $3 != 'asc' THEN p.created_at END DESC
LIMIT $4 OFFSET $5;

-- name: ListEventPhotosForUser :many
SELECT p.*,
  (SELECT COUNT(*) FROM photo_faces pf2 WHERE pf2.photo_id = p.id)::int AS face_count
FROM photos p
WHERE p.event_id = $2
AND p.status = 'approved'
-- Members see their own photos, photos with nobody on them, and low-confidence
-- photos a staff member explicitly reviewed and published to the event.
AND (
  (
    p.visibility = 'public'
    AND p.low_confidence_faces
    AND p.low_confidence_reviewed_at IS NOT NULL
    AND EXISTS (
      SELECT 1 FROM event_participants ep
      WHERE ep.event_id = p.event_id AND ep.user_id = $1
    )
  )
  OR (
    NOT EXISTS (SELECT 1 FROM photo_faces nf WHERE nf.photo_id = p.id)
    AND EXISTS (
      SELECT 1 FROM event_participants ep
      WHERE ep.event_id = p.event_id AND ep.user_id = $1
    )
  )
  OR EXISTS (
    SELECT 1 FROM photo_faces pf
    JOIN face_matches fm ON fm.photo_face_id = pf.id
    WHERE pf.photo_id = p.id AND fm.user_id = $1
  )
  OR EXISTS (
    SELECT 1 FROM photo_approvals pa
    WHERE pa.photo_id = p.id AND pa.user_id = $1
  )
)
ORDER BY
  CASE WHEN $3 = 'asc' THEN p.created_at END ASC,
  CASE WHEN $3 != 'asc' THEN p.created_at END DESC
LIMIT $4 OFFSET $5;

-- name: CountEventPhotosForUser :one
SELECT COUNT(DISTINCT p.id)
FROM photos p
LEFT JOIN photo_faces pf ON pf.photo_id = p.id
LEFT JOIN face_matches fm ON fm.photo_face_id = pf.id AND fm.user_id = $1
LEFT JOIN photo_approvals pa ON pa.photo_id = p.id AND pa.user_id = $1
WHERE p.event_id = $2
  AND p.status = 'approved'
  AND (
    fm.user_id = $1
    OR pa.user_id = $1
    OR (
      p.visibility = 'public'
      AND p.low_confidence_faces
      AND p.low_confidence_reviewed_at IS NOT NULL
      AND EXISTS (
        SELECT 1 FROM event_participants ep
        WHERE ep.event_id = p.event_id AND ep.user_id = $1
      )
    )
    OR (
      NOT EXISTS (SELECT 1 FROM photo_faces nf WHERE nf.photo_id = p.id)
      AND EXISTS (
        SELECT 1 FROM event_participants ep
        WHERE ep.event_id = p.event_id AND ep.user_id = $1
      )
    )
  );

-- name: GetDriveFileIdForPhoto :one
SELECT urp.drive_file_id
FROM upload_request_photos urp
WHERE urp.final_storage_key = $1
LIMIT 1;

-- name: MarkPhotoDriveSynced :one
UPDATE photos
SET drive_file_id = $2,
    drive_synced_at = NOW()
WHERE id = $1
RETURNING *;

-- name: ListPhotosDueForStorageCleanup :many
-- Only photos that can still be read from Drive: imported from it, or synced to
-- it. For any other (direct and member uploads) MinIO holds the only copy.
SELECT p.*
FROM photos p
JOIN events e ON e.id = p.event_id
WHERE p.status = 'approved'
  AND p.storage_cleaned_at IS NULL
  AND e.end_date IS NOT NULL
  AND e.end_date <= NOW() - ($1 || ' days')::interval
  AND (p.source = 'drive' OR p.drive_synced_at IS NOT NULL)
ORDER BY e.end_date ASC
LIMIT 500;

-- name: MarkPhotoStorageCleaned :one
UPDATE photos
SET storage_cleaned_at = NOW()
WHERE id = $1
RETURNING *;

-- name: ListEventPhotosForStaff :many
-- checks: how many times face detection has looked at the photo (0, 1 or 2).
SELECT p.*,
  (SELECT COUNT(*) FROM photo_faces pf2 WHERE pf2.photo_id = p.id)::int AS face_count,
  COALESCE((
    SELECT CASE
        WHEN j.job_type = 'face_recheck' AND j.status = 'completed' THEN 2
        WHEN j.job_type = 'face_recheck' OR j.status = 'completed' THEN 1
        ELSE 0
      END
    FROM processing_jobs j
    WHERE j.photo_id = p.id
    ORDER BY j.created_at DESC
    LIMIT 1
  ), 0)::int AS checks
FROM photos p
WHERE p.event_id = $1
ORDER BY p.created_at DESC, p.id
LIMIT $2 OFFSET $3;

-- name: CountEventPhotosForStaff :one
SELECT COUNT(*)
FROM photos p
WHERE p.event_id = $1;

-- name: ListEventPhotosNeedingReview :many
SELECT p.*,
  (SELECT COUNT(*) FROM photo_faces pf2 WHERE pf2.photo_id = p.id)::int AS face_count,
  COALESCE((
    SELECT CASE
        WHEN j.job_type = 'face_recheck' AND j.status = 'completed' THEN 2
        WHEN j.job_type = 'face_recheck' OR j.status = 'completed' THEN 1
        ELSE 0
      END
    FROM processing_jobs j
    WHERE j.photo_id = p.id
    ORDER BY j.created_at DESC
    LIMIT 1
  ), 0)::int AS checks
FROM photos p
WHERE p.event_id = $1
  AND p.low_confidence_faces
  AND p.low_confidence_reviewed_at IS NULL
ORDER BY p.created_at DESC, p.id
LIMIT $2 OFFSET $3;

-- name: CountEventPhotosNeedingReview :one
SELECT COUNT(*)
FROM photos p
WHERE p.event_id = $1
  AND p.low_confidence_faces
  AND p.low_confidence_reviewed_at IS NULL;

-- name: MarkPhotoLowConfidencePrivate :exec
-- Only while no member is linked to the photo and staff has not decided: the
-- worker may process the same photo twice.
UPDATE photos p
SET low_confidence_faces = true,
    status = 'approved',
    visibility = 'private'
WHERE p.id = $1
  AND p.low_confidence_reviewed_at IS NULL
  AND NOT EXISTS (SELECT 1 FROM photo_approvals pa WHERE pa.photo_id = p.id)
  AND NOT EXISTS (
    SELECT 1 FROM photo_faces pf
    JOIN face_matches fm ON fm.photo_face_id = pf.id
    WHERE pf.photo_id = p.id
  );

-- name: ClearPhotoLowConfidence :exec
-- A member was recognised on the photo, so it is theirs: it leaves the staff
-- review and is no longer shown to the whole event, even if that member is
-- unlinked later.
UPDATE photos
SET low_confidence_faces = false,
    visibility = 'private'
WHERE id = $1 AND low_confidence_faces;

-- name: ResolveLowConfidencePhotoReview :one
UPDATE photos p
SET visibility = sqlc.arg('visibility'),
    low_confidence_reviewed_at = NOW()
WHERE p.id = sqlc.arg('photo_id')
  AND p.event_id = sqlc.arg('event_id')
  AND p.low_confidence_faces
  AND p.low_confidence_reviewed_at IS NULL
  AND NOT EXISTS (SELECT 1 FROM photo_approvals pa WHERE pa.photo_id = p.id)
  AND NOT EXISTS (
    SELECT 1 FROM photo_faces pf
    JOIN face_matches fm ON fm.photo_face_id = pf.id
    WHERE pf.photo_id = p.id
  )
RETURNING p.id;

-- name: IsEventPhotoForMember :one
-- Photos with nobody on them and low-confidence photos staff explicitly
-- published are visible to event participants. Others require a match/approval.
SELECT EXISTS (
    SELECT 1
    FROM photos p
    JOIN event_participants ep
      ON ep.event_id = p.event_id AND ep.user_id = sqlc.arg(user_id)
    WHERE p.id = sqlc.arg(photo_id)
      AND p.status = 'approved'
      AND (
        NOT EXISTS (SELECT 1 FROM photo_faces pf WHERE pf.photo_id = p.id)
        OR (
          p.visibility = 'public'
          AND p.low_confidence_faces
          AND p.low_confidence_reviewed_at IS NOT NULL
        )
      )
);
