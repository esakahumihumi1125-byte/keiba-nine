-- Owner-only research archive. Provision separately, never against a public DB.
-- The application role should have SELECT and INSERT only.
-- No provider raw rows, official results, purchases or credentials.
CREATE TABLE IF NOT EXISTS owner_research79_receipts (
    race_day date NOT NULL,
    track text NOT NULL CHECK (
        track IN ('札幌','函館','福島','新潟','東京',
                  '中山','中京','京都','阪神','小倉')
    ),
    race_no smallint NOT NULL CHECK (race_no BETWEEN 1 AND 12),
    receipt_json jsonb NOT NULL CHECK (jsonb_typeof(receipt_json) = 'object'),
    inserted_at_utc timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (race_day, track, race_no)
);
REVOKE ALL ON owner_research79_receipts FROM PUBLIC;
COMMENT ON TABLE owner_research79_receipts IS
    'Private first-write research79 signed prestart snapshots, not purchases or official results.';
-- Grant SELECT, INSERT to the private application role locally.
-- Enable only after explicit provisioning and recovery review.
