-- Dilate temporal ledger schema.
--
-- Domain memory that survives across runs and TrueForge sessions.
-- Re-runs join on (repo_url, seam fingerprint = kind+path+line+symbol) to
-- report defused / regressed / new bombs.

CREATE TABLE IF NOT EXISTS runs (
  id              TEXT PRIMARY KEY,          -- 'RUN-20260824-091500'
  repo_url        TEXT NOT NULL,
  repo_sha        TEXT,
  started_at      TEXT NOT NULL,
  finished_at     TEXT,
  verdict_summary TEXT
);

CREATE TABLE IF NOT EXISTS seams (
  id               TEXT PRIMARY KEY,         -- 'SEAM-py-0007'
  run_id           TEXT REFERENCES runs(id),
  kind             TEXT NOT NULL CHECK (kind IN
                     ('expiry','dst_arith','tz_naive','calendar_math','sched_drift')),
  lang             TEXT NOT NULL,
  path             TEXT NOT NULL,
  line             INTEGER,
  symbol           TEXT,
  evidence_snippet TEXT,
  status           TEXT NOT NULL DEFAULT 'open'
                   CHECK (status IN ('open','defused','regressed','wontfix'))
);

CREATE TABLE IF NOT EXISTS hypotheses (
  id               TEXT PRIMARY KEY,         -- 'HYP-0012'
  seam_ids         TEXT NOT NULL,            -- JSON array of seam ids
  claim            TEXT NOT NULL,
  boundary_instant TEXT,
  priority         REAL DEFAULT 0.5,
  status           TEXT NOT NULL DEFAULT 'pending'
                   CHECK (status IN ('pending','missioned','confirmed','refuted'))
);

CREATE TABLE IF NOT EXISTS missions (
  id            TEXT PRIMARY KEY,            -- 'M-0031'
  hypothesis_id TEXT REFERENCES hypotheses(id),
  manifest_path TEXT,
  container_id  TEXT,
  status        TEXT NOT NULL DEFAULT 'created'
                CHECK (status IN ('created','running','done','failed','invalid_clock')),
  cost_tokens   INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS findings (
  id                     TEXT PRIMARY KEY,  -- 'F-0004'
  run_id                 TEXT REFERENCES runs(id),
  seam_ids               TEXT,
  klass                  TEXT NOT NULL,
  title                  TEXT NOT NULL,
  t_baseline             TEXT NOT NULL,     -- ISO instant of baseline run
  t_warped               TEXT NOT NULL,     -- ISO instant of divergent run
  divergence             TEXT NOT NULL,     -- precise description of behavior delta
  repro_cmd              TEXT,
  severity               TEXT CHECK (severity IN ('low','medium','high','critical')),
  confidence             REAL,
  reducer_evidence_path  TEXT,
  human_status           TEXT NOT NULL DEFAULT 'unreviewed'
                         CHECK (human_status IN ('unreviewed','approved','rejected'))
);

CREATE TABLE IF NOT EXISTS approvals (
  id         TEXT PRIMARY KEY,
  finding_id TEXT REFERENCES findings(id),
  action     TEXT NOT NULL CHECK (action IN ('open_pr','comment','notify')),
  decided_by TEXT NOT NULL,
  decided_at TEXT NOT NULL,
  decision   TEXT NOT NULL CHECK (decision IN ('approved','rejected'))
);

-- Task 22: approval-gate queue. A gated action first creates a pending row;
-- the human decision flips its status AND, when approved, appends the
-- permanent `approvals` audit row. Rejections stay visible here forever.
CREATE TABLE IF NOT EXISTS pending_approvals (
  id           TEXT PRIMARY KEY,         -- 'APR-1a2b3c4d'
  finding_id   TEXT REFERENCES findings(id),
  action       TEXT NOT NULL CHECK (action IN ('open_pr','comment','notify')),
  requested_at TEXT NOT NULL,
  status       TEXT NOT NULL DEFAULT 'pending'
               CHECK (status IN ('pending','approved','rejected')),
  decided_by   TEXT,
  decided_at   TEXT
);

-- Ledger schema migration v1 verified

-- Ledger schema migration v1 verified

-- Ledger schema migration v1 verified
