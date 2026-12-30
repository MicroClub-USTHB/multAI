-- name: CreateUploadRequestGroup :one
INSERT INTO upload_request_groups (
    event_id,
    folder_id,
    requested_by,
    total_photo_count,
    batch_count,
    source,
    processing_status,
    import_options
) VALUES (
    $1, $2, $3, $4, $5, $6, $7, $8
)
RETURNING *;

-- name: IncrementUploadRequestGroupCounts :one
UPDATE upload_request_groups
SET total_photo_count = total_photo_count + $2,
    batch_count = batch_count + 1
WHERE id = $1
RETURNING *;

-- name: GetUploadRequestGroupById :one
SELECT *
FROM upload_request_groups
WHERE id = $1;

-- name: LockUploadRequestGroup :one
-- Held to the commit, so that confirmations of one group decide one at a time.
-- NO KEY: adding a batch to the group does not wait on its foreign key.
SELECT *
FROM upload_request_groups
WHERE id = $1
FOR NO KEY UPDATE;

-- name: ListUploadRequestGroups :many
SELECT *
FROM upload_request_groups
ORDER BY created_at DESC;

-- name: ListUploadRequestGroupsByStatus :many
SELECT *
FROM upload_request_groups
WHERE status = $1
ORDER BY created_at DESC;

-- name: ListUploadRequestGroupsByRequester :many
SELECT *
FROM upload_request_groups
WHERE requested_by = $1
ORDER BY created_at DESC;

-- name: ListUploadRequestGroupsByRequesterAndStatus :many
SELECT *
FROM upload_request_groups
WHERE requested_by = $1
  AND status = $2
ORDER BY created_at DESC;

-- name: StartUploadRequestGroupProcessing :one
-- 'running' and 'failed' too: the import commits batch by batch and keeps them
-- when it stops, so sending the import message again for a group left running
-- (a worker that stopped) or failed (Drive or storage down) resumes it after
-- the saved batches. One import worker handles messages one at a time, so two
-- runs never overlap.
UPDATE upload_request_groups
SET processing_status = 'running',
    error_message = NULL
WHERE id = $1
  AND processing_status IN ('pending', 'running', 'failed')
RETURNING *;

-- name: QueueUploadRequestGroupResume :one
-- Staff resume a stopped Drive import. Only one click wins: the group must
-- still be failed, not yet approved or rejected, and have its options.
UPDATE upload_request_groups
SET processing_status = 'pending',
    error_message = NULL
WHERE id = $1
  AND processing_status = 'failed'
  AND status = 'pending'
  AND import_options IS NOT NULL
RETURNING *;

-- name: UpdateUploadRequestGroupImportProgress :one
UPDATE upload_request_groups
SET total_photo_count = $2,
    batch_count = $3,
    processed_photo_count = $4,
    failed_photo_count = $5
WHERE id = $1
RETURNING *;

-- name: CompleteUploadRequestGroupProcessing :one
-- error_message lists the files that were skipped, when there were any.
UPDATE upload_request_groups
SET processing_status = 'completed',
    total_photo_count = $2,
    batch_count = $3,
    processed_photo_count = $4,
    failed_photo_count = $5,
    error_message = $6
WHERE id = $1
RETURNING *;

-- name: FailUploadRequestGroupProcessing :one
UPDATE upload_request_groups
SET processing_status = 'failed',
    total_photo_count = $2,
    batch_count = $3,
    processed_photo_count = $4,
    failed_photo_count = $5,
    error_message = $6
WHERE id = $1
RETURNING *;

-- name: ApproveUploadRequestGroup :one
UPDATE upload_request_groups
SET status = 'approved',
    approved_by = $2,
    approved_at = NOW(),
    rejection_reason = NULL
WHERE id = $1
  AND status = 'pending'
RETURNING *;

-- name: RejectUploadRequestGroup :one
UPDATE upload_request_groups
SET status = 'rejected',
    approved_by = $2,
    approved_at = NOW(),
    rejection_reason = $3
WHERE id = $1
  AND status = 'pending'
RETURNING *;

-- name: DeleteUploadRequestGroup :exec
DELETE FROM upload_request_groups
WHERE id = $1;
