# 17. Observability

`processor.metrics.render()` returns Prometheus-style text. Serve it from your own app.

| Signal | Meaning | Look for |
|---|---|---|
| `applied_total` | real work | drop to zero while the feed is active |
| `duplicate_total` | repeats caught | sudden spike: reconnect or cursor problem |
| `conflict_total` | changed content | any rise needs review |
| `retry_total` | transient failure | sustained rise |
| `dead_total` | dead outcomes, including redeliveries | any new row |
| `handler_seconds` | time spent | approaching the lease |
| `outbox_pending` (CLI stats) | unsent | steady growth |

A duplicate rate above zero is healthy. It shows the guard is working.

Log consumer, key, attempt and outcome. Keys from this package are hashes; do not log payloads. Handler exception text is stored in the database, so keep secrets out of exception messages.
