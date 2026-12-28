-- Issue #143: logo, its main colour, description, cover and type per event.
ALTER TABLE events
    ADD COLUMN logo_key text,
    ADD COLUMN logo_color varchar(7) CHECK (logo_color ~ '^#[0-9A-Fa-f]{6}$'),
    ADD COLUMN description text,
    ADD COLUMN cover_photo_id uuid REFERENCES photos(id) ON DELETE SET NULL,
    ADD COLUMN event_type varchar(16) NOT NULL DEFAULT 'internal'
        CHECK (event_type IN ('internal', 'external'));
