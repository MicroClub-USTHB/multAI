-- name: UpsertOpenPhotoDlq :one
INSERT INTO photo_processing_dlq (photo_id, event_id, payload, error, attempts)
VALUES ($1, $2, $3, $4, $5)
ON CONFLICT (photo_id) WHERE status = 'open'
DO UPDATE SET payload = EXCLUDED.payload,
              error = EXCLUDED.error,
              attempts = photo_processing_dlq.attempts + EXCLUDED.attempts,
              created_at = NOW()
RETURNING *;

-- name: ListOpenPhotoDlq :many
SELECT d.id, d.photo_id, d.event_id, e.name AS event_name, d.error,
       d.attempts, d.created_at
FROM photo_processing_dlq d
JOIN events e ON e.id = d.event_id
WHERE d.status = 'open'
ORDER BY d.created_at DESC
LIMIT $1 OFFSET $2;

-- name: CountOpenPhotoDlq :one
SELECT COUNT(*)::int AS total FROM photo_processing_dlq WHERE status = 'open';

-- name: ResolvePhotoDlq :one
UPDATE photo_processing_dlq
SET status = $2, resolved_by = $3, resolved_at = NOW()
WHERE id = $1 AND status = 'open'
RETURNING *;

-- name: GetPhotoDlq :one
SELECT * FROM photo_processing_dlq WHERE id = $1;
