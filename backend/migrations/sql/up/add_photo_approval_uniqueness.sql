-- Two faces in one photo can match the same member, and a redelivered
-- message can run the same insert twice, so photo_approvals could hold
-- duplicates for one (photo, user). Keep a single row per pair - a decided
-- row over a pending one, then the latest - and forbid duplicates.
-- The lock keeps a still-running old deployment from inserting a duplicate
-- between the delete and the index build (which would abort the migration).
LOCK TABLE photo_approvals IN SHARE ROW EXCLUSIVE MODE;

WITH ranked AS (
    SELECT id,
           row_number() OVER (
               PARTITION BY photo_id, user_id
               ORDER BY (decision = 'pending'), decided_at DESC, id DESC
           ) AS rn
    FROM photo_approvals
)
DELETE FROM photo_approvals
WHERE id IN (SELECT id FROM ranked WHERE rn > 1);

CREATE UNIQUE INDEX IF NOT EXISTS idx_photo_approvals_photo_user
    ON photo_approvals(photo_id, user_id);
