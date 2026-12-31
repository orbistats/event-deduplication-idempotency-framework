# 12. In-memory filters: windows and Bloom

## SlidingWindow

Exact within its TTL and size limit, gone on restart, private to one process. Good for trimming reconnect bursts before they reach the database.

Do not mark a key in the window before the work is durable if you then drop repeats on its word: a failed first attempt would suppress its own retry. Record it after success, or use it for metrics only.

## BloomFilter

| Answer | Meaning |
|---|---|
| not present | definitely never added to this instance |
| present | maybe added |

False positives are expected, so dropping events on "present" loses data. It is safe only to skip a lookup on "not present", and only if the filter was built from the same data. It cannot delete entries and fills up past its capacity.

Neither structure replaces the inbox.
