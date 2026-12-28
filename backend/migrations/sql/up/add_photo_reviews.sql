-- A group photo someone in it refused: the team decides whether it is
-- published anyway or removed. Until then the photo stays hidden (pending).
CREATE TABLE IF NOT EXISTS photo_reviews (
    id uuid PRIMARY KEY DEFAULT uuid_generate_v4(),
    photo_id uuid NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    -- The first member who refused it.
    requested_by uuid REFERENCES users(id) ON DELETE SET NULL,
    status varchar(16) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected')),
    reviewed_by uuid REFERENCES staff_users(id) ON DELETE SET NULL,
    reviewed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);
-- One open request per photo, however many people refuse it.
CREATE UNIQUE INDEX IF NOT EXISTS uq_photo_reviews_open ON photo_reviews(photo_id) WHERE status = 'pending';
CREATE INDEX IF NOT EXISTS idx_photo_reviews_status ON photo_reviews(status, created_at);
