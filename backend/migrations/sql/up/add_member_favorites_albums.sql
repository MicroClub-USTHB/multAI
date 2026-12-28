-- Issue #144: a member's favourite photos and their own albums.
CREATE TABLE IF NOT EXISTS user_photo_favorites (
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    photo_id uuid NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, photo_id)
);
CREATE INDEX IF NOT EXISTS idx_user_photo_favorites_user ON user_photo_favorites(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS user_albums (
    id uuid PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name varchar(100) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_user_albums_user ON user_albums(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS user_album_photos (
    album_id uuid NOT NULL REFERENCES user_albums(id) ON DELETE CASCADE,
    photo_id uuid NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    added_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (album_id, photo_id)
);
