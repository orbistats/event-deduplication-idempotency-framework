# 1. Why duplicates happen

Duplicates are not a bug in one component. They are the normal result of building reliable systems over unreliable links.

## The uncertainty problem

A consumer receives an event, updates a database, then sends an acknowledgement. The connection drops before the sender sees it. The sender cannot distinguish "never processed" from "processed, acknowledgement lost". The only safe choice is to send again.

```mermaid
sequenceDiagram
  participant S as Source
  participant C as Consumer
  participant D as Database
  S->>C: event E
  C->>D: apply E
  C--xS: ack lost
  S->>C: event E again
  C->>D: must not apply twice
```

## Where they come from

| Origin | Example |
|---|---|
| Client retry | Timeout on a request that actually succeeded |
| Cursor re-read | Crash after processing but before saving the checkpoint |
| Reconnect | Stream resumes from an earlier position, or sends a snapshot |
| Broker redelivery | Consumer rebalance or unacknowledged message |
| Operator replay | A dead letter or a backfill is run again |
| Producer retry | The same business fact is published twice with new transport IDs |

The last row is the hardest: transport identifiers differ, so only business identity catches it.

## What goes wrong

Counters drift (two goals recorded for one), users get repeated notifications, money is moved twice, and downstream services amplify the error. Because it only happens under failure, it usually passes a happy-path test.

Next: [delivery semantics](02-delivery-semantics.md).
