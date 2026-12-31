# 6. Leases and fencing tokens

A worker can die while owning an event. A permanent lock would strand it, so ownership is a **lease** with an expiry.

## The slow-worker problem

```mermaid
sequenceDiagram
  participant A
  participant DB
  participant B
  A->>DB: claim (token 1)
  Note over A: long pause
  B->>DB: claim after expiry (token 2)
  A->>DB: execute with token 1
  DB-->>A: LeaseLostError
  B->>DB: execute with token 2
```

Expiry alone is not enough: worker A does not know it was replaced. The **fencing token** increases on every claim, and commit requires the current one.

## Choosing `lease_seconds`

Longer than the slowest normal handler, short enough that recovery is acceptable. Too short causes wasted rework; too long delays recovery. Fencing keeps either case correct for database writes.

## Clock note

Leases use wall-clock time. On one host this is adequate. Across hosts, use the database server's time, and keep NTP healthy.

## SQLite note

The write lock is held while the handler runs, so keep handlers short. A slow handler makes other writers wait, and after `busy_timeout` they get `sqlite3.OperationalError`. Nothing is lost, but the caller must retry.
