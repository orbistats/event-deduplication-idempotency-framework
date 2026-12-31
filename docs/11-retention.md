# 11. Retention and dedup windows

The inbox grows with every event. Purging saves space and shrinks your protection: **after a key is purged, a redelivery runs again.**

Set retention longer than the longest possible redelivery:

- broker retention
- backfill or replay depth
- how long dead letters may wait
- client retry horizon for API keys

```bash
python -m event_dedup --db inbox.db purge --days 30
```

30 is an example, not a recommendation for your source. Only `DONE` rows are removed.

For very old replays, add a second line of defence: a unique constraint on the business table, or version checks ([ordering](09-ordering-and-versions.md)).

## Sizing

Estimate `events per day × retention days × bytes per row`, then measure with your own data.
