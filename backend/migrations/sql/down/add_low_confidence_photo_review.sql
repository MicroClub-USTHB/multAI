DROP INDEX IF EXISTS idx_photos_low_confidence_review;

ALTER TABLE photos
    DROP COLUMN IF EXISTS low_confidence_reviewed_at,
    DROP COLUMN IF EXISTS low_confidence_faces;
