# 2. Delivery semantics

| Guarantee | Behaviour | Cost |
|---|---|---|
| At most once | Ack first, then process | Events can be lost |
| At least once | Process, then ack | Events can repeat |
| Effectively once | At least once plus idempotent processing | Needs durable state |

## "Exactly once" in plain words

No network can promise a message arrives exactly once between independent systems. What you can build is **exactly-once effects**: many deliveries, one visible change. This framework does that for writes made inside the same database transaction as the inbox row.

## Where the guarantee stops

An HTTP call, an email or a payment made inside a handler is outside the transaction. If the process dies after the call and before commit, the call happens again. Two fixes:

1. Queue the action with `tx.enqueue` ([outbox](08-outbox-pattern.md)) and let the receiver deduplicate by `message_id`.
2. Pass a stable idempotency key to the external service, if it supports one.

## Acknowledge only what is durable

`Result.safe_to_ack` is true for `applied`, `duplicate`, `conflict` and `dead` because each is recorded in the database. It is false for `retry` and `in_flight`: keep the message.
