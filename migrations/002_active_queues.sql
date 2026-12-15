CREATE INDEX IF NOT EXISTS ix_inbox_active_queue
    ON inbox (event_created_at, id, source_context, aggregate_type, aggregate_id)
    WHERE status IN ('PENDING', 'PROCESSING');

CREATE INDEX IF NOT EXISTS ix_outbox_active_queue
    ON outbox (event_created_at, id, source_context, aggregate_type, aggregate_id)
    WHERE status IN ('PENDING', 'PROCESSING');
