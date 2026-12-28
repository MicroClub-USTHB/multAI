-- "Photo approval" notifications with nothing left to approve: until now
-- deciding a photo left them unread, so the bell kept counting them and
-- offered "Approve" on photos already decided.

-- One per photo: done once the member decided that photo.
UPDATE notifications n
SET read_at = NOW()
WHERE n.type = 'photo_approval'
  AND n.read_at IS NULL
  AND n.payload ? 'photo_id'
  AND NOT EXISTS (
    SELECT 1
    FROM photo_approvals a
    WHERE a.user_id = n.user_id
      AND a.photo_id::text = n.payload->>'photo_id'
      AND a.decision = 'pending'
  );

-- The summary sent when a member joins an event ("you appear in N group
-- photos"), with no photo_id: done once nothing waits for the member.
UPDATE notifications n
SET read_at = NOW()
WHERE n.type = 'photo_approval'
  AND n.read_at IS NULL
  AND NOT (n.payload ? 'photo_id')
  AND NOT EXISTS (
    SELECT 1
    FROM photo_approvals a
    WHERE a.user_id = n.user_id
      AND a.decision = 'pending'
  );
