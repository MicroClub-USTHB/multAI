-- name: CreateNotMeReport :one
-- No row when the member already reported this photo.
INSERT INTO photo_not_me_reports (photo_id, user_id, distance, kind)
VALUES (sqlc.arg(photo_id), sqlc.arg(user_id), sqlc.narg(distance), sqlc.arg(kind))
ON CONFLICT (photo_id, user_id) DO NOTHING
RETURNING *;

-- name: ClosestFaceDistanceForMember :one
-- How close the member's face is to the face of the photo most like it.
SELECT MIN(pf.embedding <=> u.face_embedding)::float8 AS distance
FROM photo_faces pf
JOIN users u ON u.id = sqlc.arg(user_id)
WHERE pf.photo_id = sqlc.arg(photo_id) AND u.face_embedding IS NOT NULL;

-- name: DeleteMemberFaceMatchesOnPhoto :many
-- Unlink the member from the faces of this photo they were matched to.
DELETE FROM face_matches fm
USING photo_faces pf
WHERE pf.id = fm.photo_face_id
  AND pf.photo_id = sqlc.arg(photo_id)
  AND fm.user_id = sqlc.arg(user_id)
RETURNING fm.photo_face_id;

-- name: DeleteMemberApprovalOnPhoto :one
-- Withdraw the request asking the member to approve this group photo.
DELETE FROM photo_approvals
WHERE photo_id = sqlc.arg(photo_id) AND user_id = sqlc.arg(user_id)
RETURNING *;

-- name: FindRematchCandidates :many
-- For each face of the photo not matched to anyone, the participant of the
-- event who looks most like it within max_distance, as the photo worker
-- decides, leaving out the members who said the photo is not them.
-- already_linked: that member is on the photo already (matched or asked), so
-- the face gives nobody new. The caller keeps one face per member.
SELECT DISTINCT ON (pf.id)
       pf.id AS photo_face_id,
       u.id AS user_id,
       (u.face_embedding <=> pf.embedding)::float8 AS distance,
       (
           EXISTS (
               SELECT 1 FROM photo_approvals pa
               WHERE pa.photo_id = pf.photo_id AND pa.user_id = u.id
           )
           OR EXISTS (
               SELECT 1 FROM face_matches fm
               JOIN photo_faces linked ON linked.id = fm.photo_face_id
               WHERE linked.photo_id = pf.photo_id AND fm.user_id = u.id
           )
       )::boolean AS already_linked
FROM photo_faces pf
JOIN photos p ON p.id = pf.photo_id
JOIN event_participants ep ON ep.event_id = p.event_id
JOIN users u ON u.id = ep.user_id
WHERE pf.photo_id = sqlc.arg(photo_id)
  AND u.face_embedding IS NOT NULL
  AND u.deleted_at IS NULL
  AND u.face_embedding <=> pf.embedding <= sqlc.arg(max_distance)::float8
  AND NOT EXISTS (
      SELECT 1 FROM face_matches fm WHERE fm.photo_face_id = pf.id
  )
  AND NOT EXISTS (
      SELECT 1 FROM photo_not_me_reports r
      WHERE r.photo_id = pf.photo_id AND r.user_id = u.id
  )
ORDER BY pf.id, distance ASC;

-- name: CountFacesOnPhoto :one
SELECT COUNT(*)::int FROM photo_faces WHERE photo_id = sqlc.arg(photo_id);

-- name: RemoveFavoriteOfReportedPhoto :exec
DELETE FROM user_photo_favorites
WHERE user_id = sqlc.arg(user_id) AND photo_id = sqlc.arg(photo_id);

-- name: RemoveReportedPhotoFromAlbums :exec
-- Out of every album of this member; other members' albums keep it.
DELETE FROM user_album_photos ap
USING user_albums a
WHERE a.id = ap.album_id
  AND a.user_id = sqlc.arg(user_id)
  AND ap.photo_id = sqlc.arg(photo_id);

-- name: ListPhotosLinkedToMember :many
-- Which of these photos reached the member through the matching: a photo of
-- them alone or a group photo they were asked about. Only those can be
-- reported as not them.
SELECT p.id
FROM photos p
WHERE p.id = ANY(sqlc.arg(photo_ids)::uuid[])
  AND (
    EXISTS (
        SELECT 1 FROM photo_faces pf
        JOIN face_matches fm ON fm.photo_face_id = pf.id
        WHERE pf.photo_id = p.id AND fm.user_id = sqlc.arg(user_id)
    )
    OR EXISTS (
        SELECT 1 FROM photo_approvals pa
        WHERE pa.photo_id = p.id AND pa.user_id = sqlc.arg(user_id)
    )
  );

-- name: CountNotMeReports :one
SELECT COUNT(*)::int FROM photo_not_me_reports;

-- name: ListNotMeReports :many
-- Newest first, for the team: which photos were matched to the wrong member,
-- and how close the match was.
SELECT r.photo_id,
       r.user_id,
       r.distance,
       r.kind,
       r.created_at,
       p.event_id,
       e.name AS event_name,
       u.display_name AS member_name
FROM photo_not_me_reports r
JOIN photos p ON p.id = r.photo_id
JOIN events e ON e.id = p.event_id
JOIN users u ON u.id = r.user_id
ORDER BY r.created_at DESC
LIMIT sqlc.arg(limit_count) OFFSET sqlc.arg(offset_count);
