-- Issue #145: member settings. No row = every default below.
CREATE TABLE IF NOT EXISTS user_preferences (
    user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    auto_approve_group_photos boolean NOT NULL DEFAULT false,
    notify_all boolean NOT NULL DEFAULT true,
    notify_new_pictures boolean NOT NULL DEFAULT true,
    notify_fully_approved boolean NOT NULL DEFAULT true,
    notify_needs_approval boolean NOT NULL DEFAULT true,
    updated_at timestamptz NOT NULL DEFAULT now()
);
