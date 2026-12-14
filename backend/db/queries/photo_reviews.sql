-- Group photos someone in them refused, decided by the team.

-- name: OpenPhotoReview :one
-- No row when the photo already has an open request.
INSERT INTO photo_reviews (photo_id, requested_by)
VALUES ($1, $2)
ON CONFLICT (photo_id) WHERE status = 'pending' DO NOTHING
RETURNING *;

-- name: WithdrawPhotoReview :exec
-- Nobody refuses the photo any more, so there is nothing to decide.
DELETE FROM photo_reviews WHERE photo_id = $1 AND status = 'pending';

-- name: GetPhotoReview :one
SELECT * FROM photo_reviews WHERE id = $1;

-- name: DecidePhotoReview :one
-- Only an open request can be decided, once.
UPDATE photo_reviews
SET status = sqlc.arg('status'),
    reviewed_by = sqlc.arg('reviewed_by'),
    reviewed_at = NOW()
WHERE id = sqlc.arg('id') AND status = 'pending'
RETURNING *;

-- name: CountPhotoReviews :one
SELECT COUNT(*)::int FROM photo_reviews WHERE status = sqlc.arg('status');

-- name: ListPhotoReviews :many
-- Open requests oldest first, decided ones latest first. The counts are of
-- the members asked about the photo.
SELECT r.*,
  p.event_id,
  e.name AS event_name,
  u.display_name AS requested_by_name,
  u.email AS requested_by_email,
  s.email AS reviewed_by_email,
  (SELECT COUNT(*) FROM photo_approvals pa WHERE pa.photo_id = r.photo_id)::int AS people,
  (SELECT COUNT(*) FROM photo_approvals pa
   WHERE pa.photo_id = r.photo_id AND pa.decision = 'approved')::int AS accepted,
  (SELECT COUNT(*) FROM photo_approvals pa
   WHERE pa.photo_id = r.photo_id AND pa.decision = 'rejected')::int AS refused
FROM photo_reviews r
JOIN photos p ON p.id = r.photo_id
JOIN events e ON e.id = p.event_id
LEFT JOIN users u ON u.id = r.requested_by
LEFT JOIN staff_users s ON s.id = r.reviewed_by
WHERE r.status = sqlc.arg('status')
ORDER BY r.reviewed_at DESC NULLS LAST, r.created_at ASC, r.id
LIMIT sqlc.arg('limit_count') OFFSET sqlc.arg('offset_count');
