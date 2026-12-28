-- A member said "this is not me" about a photo they were linked to. The photo
-- leaves their gallery and is never linked to them again, whatever the
-- matching decides later (a new selfie, a second look, a member joining the
-- event). Each row is also a measured matching mistake, kept to tune the
-- match threshold (issue #111).
CREATE TABLE IF NOT EXISTS photo_not_me_reports (
    photo_id UUID NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    -- Cosine distance between the member's face and the closest face of the
    -- photo when they reported it. NULL when the photo had no face left.
    distance DOUBLE PRECISION,
    -- How the photo reached them: 'own' (a photo of them alone) or 'group'.
    kind VARCHAR(8) NOT NULL CHECK (kind IN ('own', 'group')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (photo_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_photo_not_me_reports_created
    ON photo_not_me_reports(created_at DESC);
