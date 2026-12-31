# 15. Moving to PostgreSQL and scaling

SQLite gives real durability on **one host**. For several hosts, port the store. This section is design guidance; no PostgreSQL code is shipped or tested.

| SQLite here | PostgreSQL equivalent |
|---|---|
| `BEGIN IMMEDIATE` | row locks via `INSERT ... ON CONFLICT` then `SELECT ... FOR UPDATE` |
| `INSERT OR IGNORE` | `ON CONFLICT DO NOTHING` |
| outbox lease query | `FOR UPDATE SKIP LOCKED` |
| `REAL` epoch times | `timestamptz` with `now()` |
| `TEXT` JSON | `jsonb` |

## Scaling notes

- Partition work by entity so one entity is handled by one worker at a time.
- Partition the inbox by time to make purging cheap, keeping in mind that unique constraints on partitioned tables must include the partition key.
- Shared cache locks alone are not a substitute: a cache write is not in your business transaction.
- Run the same scenario tests against your new store before trusting it.
