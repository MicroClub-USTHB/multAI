-- name: CreatePhotoApproval :one
INSERT INTO photo_approvals (
    photo_id,
    user_id,
    decision
) VALUES (
    $1, $2, $3
)
ON CONFLICT (photo_id, user_id) DO NOTHING
RETURNING *;

-- name: UpdatePhotoApprovalDecision :one
-- An answer the team overruled is settled and no longer changes.
UPDATE photo_approvals
SET decision = $2, decided_at = now()
WHERE photo_id = $1 AND user_id = $3 AND decision <> 'overruled'
RETURNING *;

-- name: GetPhotoApprovalsByPhotoId :many
SELECT * FROM photo_approvals WHERE photo_id = $1;

-- name: ExpireStaleApprovals :many
-- Never a photo someone refused: that one waits for the team.
-- Never a photo without a stored face (analysis queued, failed or not
-- finished): approved, it would be open to the whole event.
WITH stale_photos AS (
SELECT id FROM photos
WHERE status = 'pending'
AND created_at < now() - make_interval(days => sqlc.arg('timeout_days')::int)
AND EXISTS (SELECT 1 FROM photo_faces f WHERE f.photo_id = photos.id)
AND NOT EXISTS (
  SELECT 1 FROM photo_reviews r WHERE r.photo_id = photos.id AND r.status = 'pending'
)
),
_update_approvals AS (
UPDATE photo_approvals
SET decision = 'approved', decided_at = now()
WHERE photo_id IN (SELECT id FROM stale_photos)
AND decision = 'pending'
)
UPDATE photos
SET status = 'approved'
WHERE id IN (SELECT id FROM stale_photos)
RETURNING id;

-- name: ListApprovalsByUserAndStatus :many
SELECT pa.id, pa.photo_id, pa.user_id, pa.decision, pa.decided_at
FROM photo_approvals pa
JOIN photos p ON p.id = pa.photo_id
WHERE pa.user_id = $1
  AND p.status <> 'rejected'
  AND pa.decision <> 'overruled'
  AND (sqlc.narg('status')::varchar IS NULL OR pa.decision = sqlc.narg('status'))
ORDER BY pa.decided_at DESC
LIMIT $2 OFFSET $3;

-- name: DeletePhotoApprovalsByPhotoId :exec
DELETE FROM photo_approvals WHERE photo_id = $1;

-- name: DeletePendingApprovalsForUser :many
-- A member retakes or removes their face, or deletes their account: drop the
-- group photos still waiting for their OK. Decisions already made are kept.
DELETE FROM photo_approvals
WHERE user_id = $1 AND decision = 'pending'
RETURNING photo_id;

-- name: ListPendingApprovalPhotoIdsForUser :many
-- Issue #146: the photos waiting for this member, optionally in one event
-- ("Approve all" in the PWA).
SELECT pa.photo_id
FROM photo_approvals pa
JOIN photos p ON p.id = pa.photo_id
WHERE pa.user_id = sqlc.arg('user_id')
  AND pa.decision = 'pending'
  AND (sqlc.narg('event_id')::uuid IS NULL OR p.event_id = sqlc.narg('event_id'))
ORDER BY p.created_at ASC;

-- name: OverruleApprovals :exec
-- The team published the photo: settle the answers of the members who refused
-- it or never answered, without recording a yes they did not give.
UPDATE photo_approvals
SET decision = 'overruled'
WHERE photo_id = $1 AND decision <> 'approved';

-- name: ListSingleMemberPendingPhotos :many
-- Group photos waiting for the OK of a single member, with nobody else on
-- them (asked or matched) and no request to remove them: those the
-- single-member rule may give straight to that member. With the face of the
-- photo that looks most like the member, and how close it is.
SELECT pa.photo_id,
       pa.user_id,
       closest.id AS photo_face_id,
       closest.distance::float8 AS distance
FROM photo_approvals pa
JOIN photos p ON p.id = pa.photo_id
JOIN users u ON u.id = pa.user_id
CROSS JOIN LATERAL (
    SELECT pf.id, (pf.embedding <=> u.face_embedding) AS distance
    FROM photo_faces pf
    WHERE pf.photo_id = pa.photo_id
    ORDER BY pf.embedding <=> u.face_embedding
    LIMIT 1
) closest
WHERE pa.decision = 'pending'
  AND p.status = 'pending'
  AND u.face_embedding IS NOT NULL
  AND u.deleted_at IS NULL
  AND NOT EXISTS (
      SELECT 1 FROM photo_approvals other
      WHERE other.photo_id = pa.photo_id AND other.user_id <> pa.user_id
  )
  AND NOT EXISTS (
      SELECT 1 FROM face_matches fm
      JOIN photo_faces linked ON linked.id = fm.photo_face_id
      WHERE linked.photo_id = pa.photo_id
  )
  AND NOT EXISTS (
      SELECT 1 FROM photo_reviews r
      WHERE r.photo_id = pa.photo_id AND r.status = 'pending'
  )
ORDER BY pa.user_id, pa.photo_id;
