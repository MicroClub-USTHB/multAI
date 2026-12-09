-- name: GetUserPreferences :one
-- Issue #145. No row means every default.
SELECT * FROM user_preferences WHERE user_id = $1;

-- name: UpsertUserPreferences :one
INSERT INTO user_preferences (
    user_id,
    auto_approve_group_photos,
    notify_all,
    notify_new_pictures,
    notify_fully_approved,
    notify_needs_approval
)
VALUES ($1, $2, $3, $4, $5, $6)
ON CONFLICT (user_id) DO UPDATE SET
    auto_approve_group_photos = EXCLUDED.auto_approve_group_photos,
    notify_all = EXCLUDED.notify_all,
    notify_new_pictures = EXCLUDED.notify_new_pictures,
    notify_fully_approved = EXCLUDED.notify_fully_approved,
    notify_needs_approval = EXCLUDED.notify_needs_approval,
    updated_at = NOW()
RETURNING *;
