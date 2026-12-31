"""Executable copy of sql/schema.sql (kept identical by a test)."""

SCHEMA = """\
CREATE TABLE IF NOT EXISTS inbox (
  consumer      TEXT    NOT NULL,
  event_key     TEXT    NOT NULL,
  fingerprint   TEXT    NOT NULL,
  status        TEXT    NOT NULL CHECK (status IN ('PROCESSING','DONE','FAILED','DEAD')),
  attempts      INTEGER NOT NULL DEFAULT 0,
  lease_owner   TEXT,
  lease_until   REAL,
  token         INTEGER NOT NULL DEFAULT 0,
  result        TEXT,
  last_error    TEXT,
  first_seen    REAL    NOT NULL,
  updated_at    REAL    NOT NULL,
  PRIMARY KEY (consumer, event_key)
);
CREATE INDEX IF NOT EXISTS inbox_purge ON inbox (status, updated_at);

CREATE TABLE IF NOT EXISTS conflicts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  consumer TEXT NOT NULL, event_key TEXT NOT NULL,
  fingerprint TEXT NOT NULL, envelope TEXT NOT NULL, seen_at REAL NOT NULL,
  UNIQUE (consumer, event_key, fingerprint)
);

CREATE TABLE IF NOT EXISTS dead_letters (
  consumer TEXT NOT NULL, event_key TEXT NOT NULL,
  envelope TEXT NOT NULL, error TEXT NOT NULL, failed_at REAL NOT NULL,
  PRIMARY KEY (consumer, event_key)
);

CREATE TABLE IF NOT EXISTS outbox (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  message_id TEXT NOT NULL UNIQUE,
  topic TEXT NOT NULL, payload TEXT NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0,
  lease_until REAL NOT NULL DEFAULT 0,
  sent_at REAL, created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS projection (
  entity_id TEXT PRIMARY KEY,
  version INTEGER NOT NULL,
  tiebreak INTEGER NOT NULL DEFAULT 0,
  state TEXT NOT NULL,
  updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS checkpoints (
  stream TEXT PRIMARY KEY,
  cursor INTEGER NOT NULL,
  updated_at REAL NOT NULL
);
"""
