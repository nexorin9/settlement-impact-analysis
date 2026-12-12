-- SQLite 持久化 schema：批次 / 差异 / 锚点 / 迁移 / 审计 / 模型调用
-- 状态与审计同事务写入：任一方失败则两者都不落（由 dao 的事务保证）。
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS batches (
    batch_id        TEXT PRIMARY KEY,
    period          TEXT NOT NULL,
    granularity     TEXT NOT NULL,
    region          TEXT,
    source_path     TEXT,
    fingerprint     TEXT NOT NULL UNIQUE,
    grouping_version TEXT,
    created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS differences (
    diff_id         TEXT PRIMARY KEY,
    batch_id        TEXT NOT NULL REFERENCES batches(batch_id),
    list_no         TEXT NOT NULL,
    dept_name       TEXT NOT NULL,
    drg_code        TEXT,
    diff_type       TEXT,
    state           TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    amount_diff     TEXT,
    created_at      TEXT NOT NULL,
    UNIQUE(batch_id, idempotency_key)
);

CREATE TABLE IF NOT EXISTS anchors (
    anchor_id       TEXT PRIMARY KEY,
    diff_id         TEXT NOT NULL REFERENCES differences(diff_id),
    kind            TEXT NOT NULL,
    label           TEXT NOT NULL,
    source_ref      TEXT,
    locator         TEXT,
    excerpt         TEXT
);

CREATE TABLE IF NOT EXISTS transitions (
    trx_id          TEXT PRIMARY KEY,
    diff_id         TEXT NOT NULL REFERENCES differences(diff_id),
    from_state      TEXT NOT NULL,
    to_state        TEXT NOT NULL,
    operator        TEXT NOT NULL,
    basis_refs      TEXT,
    at              TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
    audit_id        TEXT PRIMARY KEY,
    diff_id         TEXT NOT NULL REFERENCES differences(diff_id),
    who             TEXT NOT NULL,
    when_at         TEXT NOT NULL,
    from_state      TEXT,
    to_state        TEXT,
    basis_refs      TEXT,
    model_meta      TEXT,
    note            TEXT
);

CREATE TABLE IF NOT EXISTS model_calls (
    call_id         TEXT PRIMARY KEY,
    diff_id         TEXT,
    model           TEXT,
    base_url        TEXT,
    request_id      TEXT,
    latency_ms      INTEGER,
    tokens          INTEGER,
    retries         INTEGER,
    degrade_tier    TEXT,
    at              TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_diff_batch ON differences(batch_id);
CREATE INDEX IF NOT EXISTS idx_diff_period ON differences(batch_id, list_no);
CREATE INDEX IF NOT EXISTS idx_anchor_diff ON anchors(diff_id);
CREATE INDEX IF NOT EXISTS idx_audit_diff ON audit_log(diff_id);
