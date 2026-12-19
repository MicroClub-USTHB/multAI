-- name: CreateUser :one
INSERT INTO users (email, hashed_password, discord_id)
VALUES ($1, $2, $3)
RETURNING *;

-- name: GetUserById :one
SELECT *
FROM users
WHERE id = $1;

-- name: GetUserByIdForUpdate :one
SELECT *
FROM users
WHERE id = $1
FOR UPDATE;

-- name: GetUserByEmail :one
SELECT *
FROM users
WHERE email = $1;

-- name: GetUserByDiscordId :one
SELECT *
FROM users
WHERE discord_id = $1;

-- name: UpdateUserDiscordId :one
UPDATE users
SET discord_id = $1,
    updated_at = NOW()
WHERE id = $2
RETURNING *;

-- name: UpdateUserPassword :one
UPDATE users
SET hashed_password = $1,
    updated_at = NOW()
WHERE id = $2
RETURNING *;

-- name: UpdateUserAvatar :one
UPDATE users
SET avatar_key = $1,
    updated_at = NOW()
WHERE id = $2
RETURNING *;

-- name: UpdateUser :one
UPDATE users
SET email = COALESCE($1, email),
    display_name = COALESCE($2, display_name),
    blocked = COALESCE($3, blocked),
    updated_at = NOW()
WHERE id = $4
RETURNING *;

-- name: SetUserBlocked :one
UPDATE users
SET blocked = $1,
    updated_at = NOW()
WHERE id = $2
RETURNING *;

-- name: LockDeletions :exec
-- Members leave one at a time (released at the end of the transaction): each
-- touches the photos and the notifications of the others.
SELECT pg_advisory_xact_lock(hashtext('member_deletion')::bigint);

-- name: DeleteUser :exec
DELETE FROM users
WHERE id = $1;

-- name: ListUsers :many
SELECT *
FROM users
ORDER BY created_at DESC
LIMIT $1 OFFSET $2;

-- name: SetUserEmbedding :one
UPDATE users
SET face_embedding = $1::vector,
    updated_at = NOW()
WHERE id = $2
RETURNING *;

-- name: ClearUserEmbedding :exec
-- The member removed their face: they are not recognised any more.
UPDATE users
SET face_embedding = NULL,
    updated_at = NOW()
WHERE id = $1;

-- name: FindClosestParticipantByEmbedding :one
-- The enrolled member who looks most like this face, among those who joined
-- the event of the photo: a member is only recognised in events they joined.
-- A member who said the photo is not them is never matched to it again.
SELECT u.id,
       (u.face_embedding <=> sqlc.arg(embedding)::vector) AS distance
FROM users u
JOIN event_participants ep ON ep.user_id = u.id
JOIN photos p ON p.event_id = ep.event_id
WHERE p.id = sqlc.arg(photo_id)
  AND u.face_embedding IS NOT NULL
  AND u.deleted_at IS NULL
  AND NOT EXISTS (
      SELECT 1 FROM photo_not_me_reports r
      WHERE r.photo_id = p.id AND r.user_id = u.id
  )
ORDER BY distance ASC
LIMIT 1;
-- name: ListUsersWithEmbedding :many
SELECT id, face_embedding
FROM users
WHERE face_embedding IS NOT NULL
AND deleted_at IS NULL;
