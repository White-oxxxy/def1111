ALTER TABLE inbox ADD COLUMN IF NOT EXISTS subscription STRING;

UPDATE inbox
SET subscription = CASE
    WHEN source_context = 'Analytics'
         AND aggregate_type IN ('Message', 'MessageReactions', 'MemberVoicePresence', 'StageInstance')
    THEN 'projection'
    ELSE 'command'
END
WHERE subscription IS NULL;

ALTER TABLE inbox ALTER COLUMN subscription SET NOT NULL;
ALTER TABLE inbox ADD CONSTRAINT IF NOT EXISTS ck_inbox_subscription
    CHECK (subscription IN ('command', 'projection'));

CREATE UNIQUE INDEX IF NOT EXISTS uq_inbox_subscription_event
    ON inbox (subscription, event_id);

CREATE INDEX IF NOT EXISTS ix_inbox_subscription_queue
    ON inbox (subscription, event_created_at, id, source_context, aggregate_type, aggregate_id)
    WHERE status IN ('PENDING', 'PROCESSING');

DROP INDEX IF EXISTS inbox@inbox_event_id_key CASCADE;
DROP INDEX IF EXISTS inbox@ix_inbox_active_queue;
DROP INDEX IF EXISTS inbox@ix_inbox_event_id_processing;
