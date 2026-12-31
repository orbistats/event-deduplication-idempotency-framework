# 8. Transactional outbox

Writing to a database and publishing to a broker are two systems. Doing both directly is a **dual write**: one can succeed while the other fails.

The outbox stores the message as a row in the same transaction. A relay sends it later.

```mermaid
flowchart LR
  H[Handler] -->|one transaction| DB[(state + outbox)]
  DB --> R[OutboxRelay]
  R --> B[Broker or webhook]
  B --> C[Consumer dedupes on message_id]
```

## Guarantees

- Nothing is published for a rolled-back change.
- Committed messages are sent **at least once**.
- A crash after sending and before marking causes a re-send, so receivers must deduplicate.

## Ordering

Rows are leased in insert order, but a failed row is retried later while newer rows continue. If order matters per entity, include a version in the payload and let the receiver apply only newer versions.

## Operations

Watch `outbox_pending`. `attempts` shows stuck rows. Sent rows are kept; delete old ones on your own schedule.
