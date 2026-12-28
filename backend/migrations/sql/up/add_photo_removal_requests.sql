-- Who asked the team to remove a group photo, and why. Kept after the
-- decision, when the approvals of a removed photo are gone.
CREATE TABLE IF NOT EXISTS photo_removal_requests (
    review_id uuid NOT NULL REFERENCES photo_reviews(id) ON DELETE CASCADE,
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    -- NULL: the app that sent it does not ask for a reason.
    reason varchar(16) CHECK (reason IN ('looks', 'privacy', 'not_me', 'other')),
    note text,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (review_id, user_id)
);

-- The requests made before reasons existed.
INSERT INTO photo_removal_requests (review_id, user_id, created_at)
SELECT id, requested_by, created_at FROM photo_reviews WHERE requested_by IS NOT NULL
ON CONFLICT DO NOTHING;
INSERT INTO photo_removal_requests (review_id, user_id, created_at)
SELECT r.id, pa.user_id, COALESCE(pa.decided_at, r.created_at)
FROM photo_reviews r
JOIN photo_approvals pa ON pa.photo_id = r.photo_id AND pa.decision = 'rejected'
WHERE r.status = 'pending'
ON CONFLICT DO NOTHING;
