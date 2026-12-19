-- Issue #147: photos members send from an event, reviewed by staff.

-- name: CreateMemberUpload :one
INSERT INTO member_uploads (id, user_id, event_id, storage_key, filename, content_type)
VALUES ($1, $2, $3, $4, $5, $6)
RETURNING *;

-- name: ListMemberUploadsByUser :many
SELECT mu.*, e.name AS event_name
FROM member_uploads mu
JOIN events e ON e.id = mu.event_id
WHERE mu.user_id = $1
ORDER BY mu.created_at DESC
LIMIT $2 OFFSET $3;

-- name: ListMemberUploadsForReview :many
SELECT mu.*, e.name AS event_name, u.email AS user_email, u.display_name AS user_name
FROM member_uploads mu
JOIN events e ON e.id = mu.event_id
JOIN users u ON u.id = mu.user_id
WHERE mu.status = sqlc.arg('status')
ORDER BY mu.created_at ASC
LIMIT sqlc.arg('limit_count') OFFSET sqlc.arg('offset_count');

-- name: GetMemberUpload :one
SELECT * FROM member_uploads WHERE id = $1;

-- name: ListPendingMemberUploadKeys :many
-- The files still in staging that only this member's uploads point to.
SELECT storage_key FROM member_uploads
WHERE user_id = $1 AND status = 'pending';

-- name: ReviewMemberUpload :one
-- Only a pending upload can be reviewed, once.
UPDATE member_uploads
SET status = sqlc.arg('status'),
    reviewed_by = sqlc.arg('reviewed_by'),
    reviewed_at = NOW(),
    rejection_reason = sqlc.narg('rejection_reason'),
    photo_id = sqlc.narg('photo_id')
WHERE id = sqlc.arg('id') AND status = 'pending'
RETURNING *;

-- name: CountRecentMemberUploads :one
SELECT COUNT(*)::bigint FROM member_uploads
WHERE user_id = $1 AND created_at > NOW() - INTERVAL '1 hour';
