-- Dead-letter queue for photos that failed every face-matching retry.
-- A row stays 'open' until a team lead retries or removes the photo, so a
-- failed photo can always be found again.
CREATE TYPE photo_dlq_status AS ENUM ('open', 'retried', 'removed');

CREATE TABLE IF NOT EXISTS photo_processing_dlq (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    photo_id UUID NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    event_id UUID NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    payload JSONB NOT NULL,
    error TEXT NOT NULL,
    attempts INT NOT NULL,
    status photo_dlq_status NOT NULL DEFAULT 'open',
    resolved_by UUID REFERENCES staff_users(id) ON DELETE SET NULL,
    resolved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- One open entry per photo: a photo that fails again updates it.
CREATE UNIQUE INDEX IF NOT EXISTS uq_photo_processing_dlq_open_photo
    ON photo_processing_dlq(photo_id) WHERE status = 'open';
CREATE INDEX IF NOT EXISTS idx_photo_processing_dlq_status_created
    ON photo_processing_dlq(status, created_at DESC);
