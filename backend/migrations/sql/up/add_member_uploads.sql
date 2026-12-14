-- Issue #147: photos a member sends from an event, reviewed by staff.
CREATE TABLE IF NOT EXISTS member_uploads (
    id uuid PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    event_id uuid NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    storage_key text NOT NULL,
    filename text NOT NULL,
    content_type varchar(64) NOT NULL,
    status varchar(16) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected')),
    reviewed_by uuid REFERENCES staff_users(id) ON DELETE SET NULL,
    reviewed_at timestamptz,
    rejection_reason text,
    photo_id uuid REFERENCES photos(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_member_uploads_user ON member_uploads(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_member_uploads_pending ON member_uploads(status, created_at) WHERE status = 'pending';
