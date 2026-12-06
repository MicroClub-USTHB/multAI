-- name: UpsertPhotoFace :one
INSERT INTO photo_faces (
    photo_id,
    face_index,
    embedding,
    bbox
) VALUES (
    $1, $2, $3::vector, $4
)
ON CONFLICT (photo_id, face_index)
DO UPDATE SET embedding = EXCLUDED.embedding,
              bbox = EXCLUDED.bbox
RETURNING *;

-- name: PhotoFacesPhotoExists :one
SELECT 1
FROM photos
WHERE id = $1
LIMIT 1;

-- name: PhotoFacesMatchExistsForPhoto :one
SELECT 1
FROM face_matches fm
JOIN photo_faces pf ON pf.id = fm.photo_face_id
WHERE pf.photo_id = $1
LIMIT 1;

-- name: PhotoFacesMatchExistsForPhotoFace :one
SELECT 1
FROM face_matches
WHERE photo_face_id = $1
LIMIT 1;

-- name: PhotoFacesFindClosestUser :one
SELECT id,
       (face_embedding <=> CAST($1 AS vector)) AS distance
FROM users
WHERE face_embedding IS NOT NULL
ORDER BY distance ASC
LIMIT 1;

-- name: PhotoFacesEnsureFaceMatch :one
WITH upserted_photo_face AS (
    INSERT INTO photo_faces (
        photo_id,
        face_index,
        embedding,
        bbox
    ) VALUES (
        $1,
        $2,
        CAST($3 AS vector),
        $4
    ) ON CONFLICT (photo_id, face_index)
    DO UPDATE SET embedding = EXCLUDED.embedding,
                  bbox = EXCLUDED.bbox
    RETURNING id, photo_id
),
existing_match AS (
    SELECT 1
    FROM face_matches fm
    JOIN photo_faces pf ON pf.id = fm.photo_face_id
    WHERE pf.photo_id = $1
    LIMIT 1
),
inserted_match AS (
    INSERT INTO face_matches (photo_face_id, user_id, confidence)
    SELECT upserted_photo_face.id, $5, $6
    FROM upserted_photo_face
    WHERE NOT EXISTS (SELECT 1 FROM existing_match)
    RETURNING id
)
SELECT upserted_photo_face.id AS photo_face_id,
       inserted_match.id AS face_match_id
FROM upserted_photo_face
LEFT JOIN inserted_match ON TRUE;
-- name: UserHasFaceMatchForPhoto :one
SELECT 1
FROM face_matches fm
JOIN photo_faces pf ON pf.id = fm.photo_face_id
WHERE pf.photo_id = $1 AND fm.user_id = $2
LIMIT 1;

-- name: InsertPhotoFaceWithApproval :one
WITH matched_user AS (
    SELECT id AS user_id
    FROM users
    WHERE face_embedding IS NOT NULL
      AND deleted_at IS NULL
      AND face_embedding <=> $3::vector <= $4
    ORDER BY face_embedding <=> $3::vector ASC
    LIMIT 1
),
insert_face AS (
    INSERT INTO photo_faces (photo_id, face_index, embedding, bbox)
    VALUES ($1, $2, $3::vector, $5)
    ON CONFLICT (photo_id, face_index)
    DO UPDATE SET embedding = EXCLUDED.embedding,
                  bbox = EXCLUDED.bbox
    RETURNING id, photo_id, face_index
),
matched AS (
    SELECT insert_face.photo_id, matched_user.user_id
    FROM insert_face, matched_user
    WHERE matched_user.user_id IS NOT NULL
)
INSERT INTO photo_approvals (photo_id, user_id, decision)
SELECT photo_id, user_id, $6
FROM matched
RETURNING *;

-- name: WidenFaceSearch :exec
-- For the rest of the transaction, let the HNSW index scan past ef_search so
-- FindPastFacesForUser gets as many neighbours as its LIMIT asks for
-- (pgvector 0.8+). Without it the index returns at most ef_search rows.
SELECT set_config('hnsw.iterative_scan', 'relaxed_order', true),
       set_config('hnsw.ef_search', '200', true);

-- name: FindPastFacesForUser :many
-- Faces already stored that look like this member, one per photo, on photos
-- they are not linked to yet. A face is left out when another enrolled
-- member looks more like it, as the worker would have decided had this
-- member been enrolled when the photo was analysed. The nearest faces come
-- from the HNSW index (call WidenFaceSearch first), so the cost does not grow
-- with the number of photos.
WITH me AS MATERIALIZED (
    SELECT u.id AS member_id, u.face_embedding
    FROM users u
    WHERE u.id = sqlc.arg(user_id) AND u.face_embedding IS NOT NULL
),
nearest AS MATERIALIZED (
    SELECT pf.id AS face_id,
           pf.photo_id,
           pf.embedding,
           pf.embedding <=> (SELECT face_embedding FROM me) AS distance
    FROM photo_faces pf
    ORDER BY pf.embedding <=> (SELECT face_embedding FROM me)
    LIMIT sqlc.arg(max_faces)
)
SELECT DISTINCT ON (n.photo_id)
       n.face_id AS photo_face_id,
       n.photo_id,
       n.distance::float8 AS distance,
       (SELECT COUNT(*) FROM photo_faces all_faces
        WHERE all_faces.photo_id = n.photo_id)::int AS faces_on_photo
FROM nearest n
CROSS JOIN me
JOIN photos p ON p.id = n.photo_id
WHERE n.distance <= sqlc.arg(max_distance)::float8
  AND p.status <> 'rejected'
  AND NOT EXISTS (
      SELECT 1 FROM face_matches fm WHERE fm.photo_face_id = n.face_id
  )
  AND NOT EXISTS (
      SELECT 1 FROM face_matches fm
      JOIN photo_faces linked ON linked.id = fm.photo_face_id
      WHERE linked.photo_id = n.photo_id AND fm.user_id = me.member_id
  )
  AND NOT EXISTS (
      SELECT 1 FROM photo_approvals pa
      WHERE pa.photo_id = n.photo_id AND pa.user_id = me.member_id
  )
  AND NOT EXISTS (
      SELECT 1 FROM users other
      WHERE other.id <> me.member_id
        AND other.face_embedding IS NOT NULL
        AND other.deleted_at IS NULL
        AND other.face_embedding <=> n.embedding < n.distance
  )
ORDER BY n.photo_id, n.distance;

-- name: CreateFaceMatch :one
INSERT INTO face_matches (photo_face_id, user_id, confidence)
VALUES ($1, $2, $3)
RETURNING *;
