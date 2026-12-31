# 10. Retries, backoff and dead letters

## Classify first

| Class | Examples | Action |
|---|---|---|
| Transient | timeout, 500, lock | retry with backoff |
| Permanent | schema error, missing ID | dead letter now |
| Unknown | unexpected exception | retry, bounded |

## Backoff with full jitter

Delay is random between zero and `min(max_delay, base * 2^(n-1))`. Without randomness, clients that failed together retry together.

## Two different retry layers

`RetryPolicy` retries a **call** (fetching a page) inside one process. The inbox `max_attempts` limits **deliveries** of one event and survives restarts.

## Poison messages

A message that always fails must not block the stream. After the budget it becomes `DEAD`, is `safe_to_ack`, and the stream moves on.

## Replaying

```bash
python -m event_dedup --db inbox.db dlq billing
```

Fix the cause, then call `processor.replay(event_key)`. The CLI `requeue` only resets the row; if your cursor already passed the event, nothing redelivers it, so use `replay`.
