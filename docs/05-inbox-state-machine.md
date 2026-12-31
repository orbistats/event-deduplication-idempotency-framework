# 5. Inbox pattern and state machine

The inbox table has one row per `(consumer, event_key)`. The primary key is the real guard: it holds even if your code has a race.

```mermaid
stateDiagram-v2
  [*] --> PROCESSING: claim
  PROCESSING --> DONE: handler commits
  PROCESSING --> FAILED: transient error
  PROCESSING --> DEAD: permanent error or budget used
  PROCESSING --> PROCESSING: lease expired, reclaimed
  FAILED --> PROCESSING: redelivery
  DEAD --> FAILED: operator requeue
```

## Three transactions

1. **Claim** inserts or takes over the row and commits. Other workers now see it.
2. **Execute** checks the token, runs the handler and marks `DONE`, all atomically.
3. **Fail** (only on error) records the reason after the rollback.

## Why not one transaction?

The claim must be visible before the work starts, and the attempt count must survive a crash. Otherwise a message that kills the process would be retried forever.

## Why check-then-insert is wrong

`SELECT` followed by `INSERT` without a write lock lets two workers both see "not found". Here `BEGIN IMMEDIATE` serialises writers, and the primary key backs it up.
