-- name: GetActiveEventsCount :one
SELECT COUNT(*) FROM events WHERE status = 'scheduled';

-- name: GetTotalPhotosUploaded :one
SELECT COUNT(*) FROM photos;

-- name: GetProcessingJobMetrics :one
SELECT 
    COUNT(*) FILTER (WHERE status = 'completed')::int AS completed_count,
    COUNT(*) FILTER (WHERE status = 'running')::int AS running_count,
    COUNT(*) FILTER (WHERE status = 'pending')::int AS pending_count
FROM processing_jobs;

-- name: GetTotalStorageBytes :one
SELECT COALESCE(SUM(size_bytes), 0)::bigint FROM upload_request_photos;

-- name: GetRecentStaffAlerts :many
SELECT * FROM staff_notifications 
WHERE staff_user_id = $1 
ORDER BY created_at DESC LIMIT 10;

-- name: GetUnreadStaffAlertsCount :one
SELECT COUNT(*) FROM staff_notifications 
WHERE staff_user_id = $1 AND read_at IS NULL;

-- name: GetEventProcessingProgress :many
-- Per event with photos or an import in progress: how many photos were
-- imported, and where they are in the face analysis. A photo counts as
-- analysed once one of its jobs completed, even if an earlier one failed.
WITH jobs AS (
    SELECT photo_id,
           BOOL_OR(status = 'completed') AS analysed,
           BOOL_OR(status = 'running') AS running,
           BOOL_OR(status = 'failed') AS failed,
           MAX(completed_at) FILTER (WHERE status = 'completed') AS analysed_at
    FROM processing_jobs
    GROUP BY photo_id
),
faces AS (
    SELECT p.event_id, COUNT(*) AS faces
    FROM photo_faces pf
    JOIN photos p ON p.id = pf.photo_id
    GROUP BY p.event_id
),
photo_state AS (
    SELECT p.event_id,
           p.status = 'rejected' AS rejected,
           COALESCE(j.analysed, FALSE) AS analysed,
           COALESCE(j.running, FALSE) AS running,
           COALESCE(j.failed, FALSE) AS failed,
           j.analysed_at
    FROM photos p
    LEFT JOIN jobs j ON j.photo_id = p.id
),
per_event AS (
    SELECT event_id,
           COUNT(*) AS imported,
           COUNT(*) FILTER (WHERE rejected) AS rejected,
           COUNT(*) FILTER (WHERE NOT rejected AND analysed) AS analysed,
           COUNT(*) FILTER (WHERE NOT rejected AND NOT analysed AND running) AS running,
           COUNT(*) FILTER (
               WHERE NOT rejected AND NOT analysed AND NOT running AND failed
           ) AS failed,
           COUNT(*) FILTER (
               WHERE analysed_at > NOW() - INTERVAL '10 minutes'
           ) AS analysed_last_10_min,
           MAX(analysed_at) AS last_analysed_at
    FROM photo_state
    GROUP BY event_id
),
importing AS (
    SELECT event_id,
           SUM(GREATEST(
               total_photo_count - processed_photo_count - failed_photo_count, 0
           )) AS to_import
    FROM upload_request_groups
    WHERE status = 'approved' AND processing_status IN ('pending', 'running')
    GROUP BY event_id
)
SELECT e.id AS event_id,
       e.name,
       COALESCE(pe.imported, 0)::int AS imported,
       COALESCE(pe.rejected, 0)::int AS rejected,
       COALESCE(pe.analysed, 0)::int AS analysed,
       COALESCE(pe.running, 0)::int AS running,
       COALESCE(pe.failed, 0)::int AS failed,
       COALESCE(f.faces, 0)::int AS faces,
       COALESCE(pe.analysed_last_10_min, 0)::int AS analysed_last_10_min,
       pe.last_analysed_at::timestamptz AS last_analysed_at,
       COALESCE(i.to_import, 0)::int AS to_import
FROM events e
LEFT JOIN per_event pe ON pe.event_id = e.id
LEFT JOIN importing i ON i.event_id = e.id
LEFT JOIN faces f ON f.event_id = e.id
WHERE pe.event_id IS NOT NULL OR i.event_id IS NOT NULL
ORDER BY e.event_date DESC, e.name;

-- name: CountImportRequestsAwaitingReview :one
SELECT COUNT(*)::int FROM upload_request_groups WHERE status = 'pending';
