-- Group photos someone in them refused, decided by the team.

-- name: OpenPhotoReview :one
-- No row when the photo already has an open request.
INSERT INTO photo_reviews (photo_id, requested_by)
VALUES ($1, $2)
ON CONFLICT (photo_id) WHERE status = 'pending' DO NOTHING
RETURNING *;

-- name: WithdrawPhotoReview :exec
-- Nobody refuses the photo any more, so there is nothing to decide. Not when
-- the requester is gone (see HoldReviewsRefusedByMember): only the team can
-- answer that one.
DELETE FROM photo_reviews
WHERE photo_id = $1 AND status = 'pending' AND requested_by IS NOT NULL;

-- name: HasOpenPhotoReview :one
SELECT EXISTS (
  SELECT 1 FROM photo_reviews WHERE photo_id = $1 AND status = 'pending'
)::boolean;

-- name: HoldReviewsRefusedByMember :exec
-- The member deletes their account: their refusals disappear with it, but the
-- photos they refused must not go out because of that. A request without a
-- requester stays open until the team decides.
UPDATE photo_reviews r
SET requested_by = NULL
FROM photo_approvals pa
WHERE pa.photo_id = r.photo_id
  AND r.status = 'pending'
  AND pa.decision = 'rejected'
  AND pa.user_id = sqlc.arg('user_id')::uuid;

-- name: SaveRemovalRequest :exec
-- On the open review of the photo. Asking again replaces the reason.
INSERT INTO photo_removal_requests (review_id, user_id, reason, note)
SELECT r.id, sqlc.arg('user_id')::uuid, sqlc.narg('reason')::varchar, sqlc.narg('note')::text
FROM photo_reviews r
WHERE r.photo_id = sqlc.arg('photo_id') AND r.status = 'pending'
ON CONFLICT (review_id, user_id) DO UPDATE
SET reason = EXCLUDED.reason, note = EXCLUDED.note;

-- name: DeleteRemovalRequest :exec
-- The member changed their mind before the team decided.
DELETE FROM photo_removal_requests q
USING photo_reviews r
WHERE r.id = q.review_id AND r.photo_id = sqlc.arg('photo_id')
  AND r.status = 'pending' AND q.user_id = sqlc.arg('user_id');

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
  s.email AS reviewed_by_email,
  COALESCE((
    SELECT jsonb_agg(
      jsonb_build_object(
        'name', u.display_name, 'email', u.email, 'reason', q.reason, 'note', q.note
      ) ORDER BY q.created_at, q.user_id
    )
    FROM photo_removal_requests q
    JOIN users u ON u.id = q.user_id
    WHERE q.review_id = r.id
  ), '[]'::jsonb)::jsonb AS requests,
  (SELECT COUNT(*) FROM photo_approvals pa WHERE pa.photo_id = r.photo_id)::int AS people,
  (SELECT COUNT(*) FROM photo_approvals pa
   WHERE pa.photo_id = r.photo_id AND pa.decision = 'approved')::int AS accepted,
  (SELECT COUNT(*) FROM photo_approvals pa
   WHERE pa.photo_id = r.photo_id AND pa.decision = 'rejected')::int AS refused
FROM photo_reviews r
JOIN photos p ON p.id = r.photo_id
JOIN events e ON e.id = p.event_id
LEFT JOIN staff_users s ON s.id = r.reviewed_by
WHERE r.status = sqlc.arg('status')
ORDER BY r.reviewed_at DESC NULLS LAST, r.created_at ASC, r.id
LIMIT sqlc.arg('limit_count') OFFSET sqlc.arg('offset_count');
