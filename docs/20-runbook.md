# 20. Operations runbook

## Dead letters rising
1. `python -m event_dedup --db inbox.db dlq <consumer>`
2. Group by error text.
3. Fix mapper or dependency.
4. Replay a few with `processor.replay`, then the rest.

## Duplicate spike
Check whether the cursor is advancing: `SELECT * FROM checkpoints;`. A held batch means one event keeps returning `retry`.

## Conflicts appearing
Compare the stored envelope with applied state. Decide whether the source revises records; if so, extend the key.

## `database is locked`
A handler holds the write lock too long, or too many workers share one file. Shorten handlers, reduce workers, or move to a server database.

## Rebuilding state
Stop workers, back up the file, delete the consumer's inbox rows and projection rows, reset the checkpoint, and re-read. Outbox consumers will see messages with IDs already sent and, since sent rows block re-queueing, decide deliberately whether to clear them.

## Backups
Use SQLite's backup API or `.backup`; copying a live WAL database file alone can miss data.
