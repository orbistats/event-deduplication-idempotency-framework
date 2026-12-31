# 22. Glossary

- **Idempotent**: repeating it has the same effect as doing it once.
- **Deduplication**: recognising and skipping repeats.
- **Inbox**: table of events a consumer has handled.
- **Outbox**: table of messages waiting to be published.
- **Lease**: time-limited ownership.
- **Fencing token**: increasing number that rejects stale owners.
- **Fingerprint**: hash of content.
- **Dead letter**: event parked for a human.
- **Checkpoint / cursor**: resume position in a stream.
- **Poison message**: one that always fails.
- **Projection**: current state derived from events.

More terms: [Orbistats glossary](https://orbistats.com/resources/glossary.html).
