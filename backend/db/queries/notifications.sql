-- name: CreateNotification :one
INSERT INTO notifications (
    user_id,
    type,
    payload
) VALUES (
    $1, $2, $3
)
RETURNING id, user_id, type, payload, read_at, created_at;

-- name: ListNotificationsByUserId :many
SELECT id, user_id, type, payload, read_at, created_at
FROM notifications
WHERE user_id = $1
ORDER BY created_at DESC;

-- name: MarkNotificationAsRead :one
UPDATE notifications
SET read_at = NOW()
WHERE id = $1
  AND user_id = $2
  AND read_at IS NULL
RETURNING id, user_id, type, payload, read_at, created_at;

-- name: MarkAllNotificationsRead :execrows
UPDATE notifications
SET read_at = NOW()
WHERE user_id = $1
  AND read_at IS NULL;

-- Once the member has decided a photo, its "photo approval" notification is
-- done: nothing is left to approve from it.
-- name: MarkPhotoApprovalNotificationsRead :execrows
UPDATE notifications
SET read_at = NOW()
WHERE user_id = $1
  AND type = 'photo_approval'
  AND payload->>'photo_id' = sqlc.arg(photo_id)::text
  AND read_at IS NULL;

-- The summary "you appear in N group photos" sent when a member joins an
-- event carries no photo_id: it is done once nothing waits for them anymore.
-- name: MarkApprovalSummaryNotificationsRead :execrows
UPDATE notifications n
SET read_at = NOW()
WHERE n.user_id = $1
  AND n.type = 'photo_approval'
  AND NOT (n.payload ? 'photo_id')
  AND n.read_at IS NULL
  AND NOT EXISTS (
    SELECT 1
    FROM photo_approvals a
    WHERE a.user_id = n.user_id
      AND a.decision = 'pending'
  );
