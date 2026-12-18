ALTER TABLE media_files
    ADD COLUMN IF NOT EXISTS capture_id UUID,
    ADD COLUMN IF NOT EXISTS message_id STRING,
    ADD COLUMN IF NOT EXISTS source STRING,
    ADD COLUMN IF NOT EXISTS media_id STRING,
    ADD COLUMN IF NOT EXISTS attempts INT8 NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS next_attempt_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS lease_until TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS lease_token UUID,
    ADD COLUMN IF NOT EXISTS last_error_code STRING;

CREATE UNIQUE INDEX IF NOT EXISTS uq_media_files_capture_id
    ON media_files (capture_id);

CREATE INDEX IF NOT EXISTS ix_media_files_pending
    ON media_files (status, next_attempt_at, file_id);

CREATE INDEX IF NOT EXISTS ix_media_files_processing
    ON media_files (status, lease_until, file_id);
