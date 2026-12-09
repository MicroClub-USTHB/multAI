ALTER TABLE events
    DROP COLUMN IF EXISTS event_type,
    DROP COLUMN IF EXISTS cover_photo_id,
    DROP COLUMN IF EXISTS description,
    DROP COLUMN IF EXISTS logo_color,
    DROP COLUMN IF EXISTS logo_key;
