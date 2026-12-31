# 9. Ordering and versions

Deduplication does not solve ordering. An older update that was never seen before is *new*, and would overwrite newer state.

`apply_if_newer(entity, version, state, tiebreak=n)` writes only if `(version, tiebreak)` is strictly greater than what is stored.

| Arrival | Version | Stored state |
|---|---|---|
| 1st | 12:00 | 0-0 |
| 2nd | 12:02 | 2-0 |
| 3rd (late) | 12:01 | stays 2-0 |

## Picking a version

Prefer a source sequence number. Timestamps are weaker: low precision, unknown time zone, clock corrections.

## Snapshots versus deltas

This technique is correct for **full-state snapshots**. For deltas ("add one goal"), skipping a late message loses information. Deltas need a sequence check: buffer until the gap fills, or reload a snapshot if the source documents one.

## Deletions

Represent a cancellation as a new version with a status, not as a row delete. A deleted row lets an old message recreate it.
