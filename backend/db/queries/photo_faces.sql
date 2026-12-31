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
-- Stores the face and, when one of the members who joined the event of the
-- photo looks like it, asks them to approve the photo.
WITH insert_face AS (
    INSERT INTO photo_faces (photo_id, face_index, embedding, bbox)
    VALUES ($1, $2, $3::vector, $5)
    ON CONFLICT (photo_id, face_index)
    DO UPDATE SET embedding = EXCLUDED.embedding,
                  bbox = EXCLUDED.bbox
    RETURNING id, photo_id, face_index
),
matched_user AS (
    SELECT u.id AS user_id
    FROM insert_face f
    JOIN photos p ON p.id = f.photo_id
    JOIN event_participants ep ON ep.event_id = p.event_id
    JOIN users u ON u.id = ep.user_id
    WHERE u.face_embedding IS NOT NULL
      AND u.deleted_at IS NULL
      AND u.face_embedding <=> $3::vector <= $4
      -- Never a member who said the photo is not them.
      AND NOT EXISTS (
          SELECT 1 FROM photo_not_me_reports r
          WHERE r.photo_id = f.photo_id AND r.user_id = u.id
      )
    ORDER BY u.face_embedding <=> $3::vector ASC
    LIMIT 1
),
matched AS (
    SELECT insert_face.photo_id, matched_user.user_id
    FROM insert_face, matched_user
    WHERE matched_user.user_id IS NOT NULL
)
INSERT INTO photo_approvals (photo_id, user_id, decision)
SELECT photo_id, user_id, $6
FROM matched
WHERE true
ON CONFLICT (photo_id, user_id) DO NOTHING
RETURNING *;

-- name: WidenFaceSearch :exec
-- For the rest of the transaction, let the HNSW index scan past ef_search so
-- FindPastFacesForUser gets as many neighbours as its LIMIT asks for
-- (pgvector 0.8+). Without it the index returns at most ef_search rows.
SELECT set_config('hnsw.iterative_scan', 'relaxed_order', true),
       set_config('hnsw.ef_search', '200', true);

-- name: FindPastFacesForUser :many
-- Faces already stored that look like this member, one per photo, on photos
-- they are not linked to yet, in the events they joined (only the given one
-- when event_id is set). A face is left out when another participant of that
-- event looks more like it, as the worker would have decided had this member
-- been enrolled when the photo was analysed. The nearest faces come from the
-- HNSW index (call WidenFaceSearch first), so the cost does not grow with the
-- number of photos.
WITH me AS MATERIALIZED (
    SELECT u.id AS member_id, u.face_embedding
    FROM users u
    WHERE u.id = sqlc.arg(user_id) AND u.face_embedding IS NOT NULL
),
nearest AS MATERIALIZED (
    SELECT pf.id AS face_id,
           pf.photo_id,
           ph.event_id,
           pf.embedding,
           pf.embedding <=> (SELECT face_embedding FROM me) AS distance
    FROM photo_faces pf
    JOIN photos ph ON ph.id = pf.photo_id
    WHERE ph.event_id IN (
        SELECT ep.event_id FROM event_participants ep
        WHERE ep.user_id = sqlc.arg(user_id)
    )
      AND (sqlc.narg(event_id)::uuid IS NULL OR ph.event_id = sqlc.narg(event_id))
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
  -- The member said this photo is not them.
  AND NOT EXISTS (
      SELECT 1 FROM photo_not_me_reports r
      WHERE r.photo_id = n.photo_id AND r.user_id = me.member_id
  )
  -- Someone who said the photo is not them does not count as looking more
  -- like the face.
  AND NOT EXISTS (
      SELECT 1 FROM users other
      JOIN event_participants oep
        ON oep.user_id = other.id AND oep.event_id = n.event_id
      WHERE other.id <> me.member_id
        AND other.face_embedding IS NOT NULL
        AND other.deleted_at IS NULL
        AND other.face_embedding <=> n.embedding < n.distance
        AND NOT EXISTS (
            SELECT 1 FROM photo_not_me_reports r
            WHERE r.photo_id = n.photo_id AND r.user_id = other.id
        )
  )
ORDER BY n.photo_id, n.distance;

-- name: CreateFaceMatch :one
INSERT INTO face_matches (photo_face_id, user_id, confidence)
VALUES ($1, $2, $3)
RETURNING *;

-- name: DeleteFaceMatchesForUser :many
-- A member retakes their face: forget the photos of them alone that the old
-- face was matched to, so the new face decides again.
DELETE FROM face_matches WHERE user_id = $1
RETURNING photo_face_id;

-- name: ListFaceBoxesForPhotos :many
-- Where the faces are on each of these photos.
SELECT photo_id, bbox
FROM photo_faces
WHERE photo_id = ANY(sqlc.arg(photo_ids)::uuid[])
ORDER BY photo_id, face_index;

-- name: ListFaceBoxesForMember :many
-- The same, with what tells which face is the member's. Only call it with
-- photos the member may already see.
SELECT pf.photo_id,
       pf.bbox,
       EXISTS (
           SELECT 1 FROM face_matches fm
           WHERE fm.photo_face_id = pf.id AND fm.user_id = sqlc.arg(user_id)
       ) AS is_linked,
       EXISTS (
           SELECT 1 FROM photo_approvals pa
           WHERE pa.photo_id = pf.photo_id AND pa.user_id = sqlc.arg(user_id)
       ) AS was_asked,
       -- 2 is the largest cosine distance: a member with no face matches none.
       COALESCE(
           pf.embedding <=> (
               SELECT u.face_embedding FROM users u WHERE u.id = sqlc.arg(user_id)
           ),
           2
       )::float8 AS distance
FROM photo_faces pf
WHERE pf.photo_id = ANY(sqlc.arg(photo_ids)::uuid[])
ORDER BY pf.photo_id, pf.face_index;

-- name: ListPhotosMissingFaceImageSize :many
SELECT DISTINCT photo_id
FROM photo_faces
WHERE bbox IS NOT NULL AND bbox::jsonb -> 'image_width' IS NULL;

-- name: SetFaceImageSize :exec
UPDATE photo_faces
SET bbox = (
    bbox::jsonb || jsonb_build_object(
        'image_width', sqlc.arg(image_width)::int,
        'image_height', sqlc.arg(image_height)::int
    )
)::text
WHERE photo_id = sqlc.arg(photo_id) AND bbox IS NOT NULL;

-- name: DeletePhotoFacesByPhotoId :exec
-- A rejected photo keeps no face data: its face_matches go with it (cascade).
DELETE FROM photo_faces
WHERE photo_id = sqlc.arg(photo_id);

-- name: InsertPhotoFaceFindMember :one
-- Stores a face of a group photo and returns the member who joined the event
-- of the photo and looks most like it within max_distance (none if nobody),
-- leaving out the members who said the photo is not them. The caller decides
-- whether the photo goes to them or asks them to approve it.
WITH insert_face AS (
    INSERT INTO photo_faces (photo_id, face_index, embedding, bbox)
    VALUES (sqlc.arg(photo_id), sqlc.arg(face_index), sqlc.arg(embedding)::vector, sqlc.arg(bbox))
    ON CONFLICT (photo_id, face_index)
    DO UPDATE SET embedding = EXCLUDED.embedding,
                  bbox = EXCLUDED.bbox
    RETURNING id, photo_id
),
matched_user AS (
    SELECT u.id AS user_id,
           (u.face_embedding <=> sqlc.arg(embedding)::vector)::float8 AS distance
    FROM insert_face f
    JOIN photos p ON p.id = f.photo_id
    JOIN event_participants ep ON ep.event_id = p.event_id
    JOIN users u ON u.id = ep.user_id
    WHERE u.face_embedding IS NOT NULL
      AND u.deleted_at IS NULL
      AND u.face_embedding <=> sqlc.arg(embedding)::vector <= sqlc.arg(max_distance)::float8
      AND NOT EXISTS (
          SELECT 1 FROM photo_not_me_reports r
          WHERE r.photo_id = f.photo_id AND r.user_id = u.id
      )
    ORDER BY u.face_embedding <=> sqlc.arg(embedding)::vector ASC
    LIMIT 1
)
SELECT insert_face.id AS photo_face_id,
       matched_user.user_id::uuid AS user_id,
       matched_user.distance::float8 AS distance
FROM insert_face
LEFT JOIN matched_user ON TRUE;

-- name: ListMembersOnPhoto :many
-- Members already on a photo: matched to one of its faces or asked to
-- approve it.
SELECT pa.user_id FROM photo_approvals pa WHERE pa.photo_id = sqlc.arg(photo_id)
UNION
SELECT fm.user_id
FROM face_matches fm
JOIN photo_faces pf ON pf.id = fm.photo_face_id
WHERE pf.photo_id = sqlc.arg(photo_id);

-- name: ListPhotoFaceBoxes :many
SELECT id, bbox FROM photo_faces WHERE photo_id = sqlc.arg(photo_id);
