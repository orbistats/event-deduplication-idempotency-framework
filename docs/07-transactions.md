# 7. Transactions and exactly-once effects

The central rule: **the business write and the "I processed it" mark commit together or not at all.**

| Separate commits | Crash between them |
|---|---|
| Write, then mark | Redelivery writes again |
| Mark, then write | The write is lost forever |

A `Transaction` object is passed to your handler:

```python
def handler(tx, event):
    tx.execute("INSERT INTO ledger VALUES (?, ?)", (event.event_key, 5))
    tx.enqueue("ledger.changed", event.event_key, {"amount": 5})
    return {"ok": True}
```

The wrapper refuses `BEGIN`, `COMMIT` and `ROLLBACK` as a guard against mistakes. It is not a security sandbox.

## Result caching

The returned value is stored as JSON and handed back on duplicates, so a retried caller receives the same answer. Return only JSON types.

## Exceptions

Any exception rolls back every write made through `tx`. `PermanentError` goes straight to dead letters; everything else is retried until the attempt budget ends.
