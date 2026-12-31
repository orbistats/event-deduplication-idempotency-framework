# 3. Identity design

Deduplication is only as good as the key. Choose it before writing code.

## Order of preference

1. **Source-issued event ID** that is documented as stable across redelivery.
2. **Composite business key**: entity + event kind + source sequence.
3. **Content hash** of the fields that define the fact.

## Properties of a good key

- Same value on every redelivery.
- Different value for every distinct fact.
- Scoped by source or tenant, so two providers cannot collide.
- Free of receive time, retry count, trace ID or connection ID.

## Traps

| Trap | Effect |
|---|---|
| `uuid4()` assigned on receipt | Nothing is ever a duplicate |
| Match ID used as event ID | All later updates are dropped |
| `"ab" + "c"` string joining | Different parts collide; use `composite_key` |
| Hashing raw bytes | Key order or whitespace changes the hash; use canonical JSON |
| Content hash for repeatable facts | A real second occurrence is swallowed |

## In code

```python
composite_key("provider-a", match_id, "goal", source_sequence)
content_key(payload, ["match_id", "minute", "player"])
```

A value inside `composite_key` keeps its type: `1` and `"1"` are different keys. Convert types in your mapper first.
