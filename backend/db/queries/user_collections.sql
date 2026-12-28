-- Issue #144: a member's favourite photos and their own albums.

-- name: AddFavoritePhoto :exec
INSERT INTO user_photo_favorites (user_id, photo_id)
VALUES ($1, $2)
ON CONFLICT DO NOTHING;

-- name: RemoveFavoritePhoto :exec
DELETE FROM user_photo_favorites WHERE user_id = $1 AND photo_id = $2;

-- name: ListFavoritePhotos :many
SELECT p.*,
  (SELECT COUNT(*) FROM photo_faces pf2 WHERE pf2.photo_id = p.id)::int AS face_count
FROM user_photo_favorites f
JOIN photos p ON p.id = f.photo_id
WHERE f.user_id = $1 AND p.status = 'approved'
ORDER BY f.created_at DESC
LIMIT $2 OFFSET $3;

-- name: CountFavoritePhotos :one
SELECT COUNT(*)::bigint
FROM user_photo_favorites f
JOIN photos p ON p.id = f.photo_id
WHERE f.user_id = $1 AND p.status = 'approved';

-- name: FavoritePhotoIdsAmong :many
SELECT photo_id FROM user_photo_favorites
WHERE user_id = $1 AND photo_id = ANY(sqlc.arg('photo_ids')::uuid[]);

-- name: CreateAlbum :one
INSERT INTO user_albums (user_id, name) VALUES ($1, $2) RETURNING *;

-- name: ListAlbums :many
SELECT a.id, a.name, a.created_at, a.updated_at,
  (SELECT COUNT(*) FROM user_album_photos ap JOIN photos p ON p.id = ap.photo_id
     WHERE ap.album_id = a.id AND p.status = 'approved')::bigint AS photo_count,
  COALESCE((SELECT array_agg(x.photo_id) FROM (
     SELECT ap.photo_id FROM user_album_photos ap JOIN photos p ON p.id = ap.photo_id
     WHERE ap.album_id = a.id AND p.status = 'approved'
     ORDER BY ap.added_at DESC LIMIT 2) x), '{}')::uuid[] AS cover_photo_ids
FROM user_albums a
WHERE a.user_id = $1
ORDER BY a.created_at DESC;

-- name: GetAlbum :one
SELECT * FROM user_albums WHERE id = $1 AND user_id = $2;

-- name: RenameAlbum :one
UPDATE user_albums SET name = $3, updated_at = NOW()
WHERE id = $1 AND user_id = $2
RETURNING *;

-- name: DeleteAlbum :exec
DELETE FROM user_albums WHERE id = $1 AND user_id = $2;

-- name: AddAlbumPhoto :exec
INSERT INTO user_album_photos (album_id, photo_id)
VALUES ($1, $2)
ON CONFLICT DO NOTHING;

-- name: RemoveAlbumPhoto :exec
DELETE FROM user_album_photos WHERE album_id = $1 AND photo_id = $2;

-- name: ListAlbumPhotos :many
SELECT p.*,
  (SELECT COUNT(*) FROM photo_faces pf2 WHERE pf2.photo_id = p.id)::int AS face_count
FROM user_album_photos ap
JOIN photos p ON p.id = ap.photo_id
WHERE ap.album_id = $1 AND p.status = 'approved'
ORDER BY ap.added_at DESC
LIMIT $2 OFFSET $3;
