ALTER TABLE photos
    ADD COLUMN low_confidence_faces boolean NOT NULL DEFAULT false,
    ADD COLUMN low_confidence_reviewed_at timestamptz;

CREATE INDEX idx_photos_low_confidence_review
    ON photos (event_id, created_at DESC)
    WHERE low_confidence_faces AND low_confidence_reviewed_at IS NULL;
