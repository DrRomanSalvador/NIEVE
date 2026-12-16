-- Durable source snapshots for the realtime MVP surface.
CREATE TABLE IF NOT EXISTS continuous_feed_snapshots (
    source TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    fetched_at TIMESTAMPTZ NOT NULL,
    source_url TEXT,
    extra_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    payload_json JSONB,
    last_success_at TIMESTAMPTZ,
    last_success_payload_json JSONB,
    last_success_status TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS continuous_feed_snapshots_updated_at_idx
    ON continuous_feed_snapshots (updated_at DESC);
