-- The options a Drive folder import was started with (visibility, day, whether
-- subfolders count, auto approval, API key or the requester's Drive), so a
-- stopped import can be resumed the same way. NULL for direct uploads and for
-- imports started before this column existed: those cannot be resumed.
ALTER TABLE upload_request_groups ADD COLUMN import_options jsonb;
