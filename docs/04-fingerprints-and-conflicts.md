# 4. Fingerprints and conflicts

A key says two deliveries are the same event. A SHA-256 fingerprint of type, schema version and payload says whether their content agrees.

| Key | Fingerprint | Result |
|---|---|---|
| new | any | `applied` |
| seen | same | `duplicate` |
| seen | different | `conflict` |

A silent "duplicate" for changed content would hide a correction. A silent overwrite would let a bad message destroy good data. So the framework stores the second version in `conflicts` and changes nothing.

## Handling conflicts

```sql
SELECT consumer, event_key, envelope FROM conflicts ORDER BY seen_at;
```

Typical causes: the source reuses IDs, the key omits a version field, or your mapper includes a volatile field. If a source *intentionally* updates a record under the same ID, add its revision field to the key.

## Schema changes

The fingerprint includes `schema_version`. Changing your mapper so that the same source message yields a different payload will report conflicts for old keys. Roll mapper changes with care, or use a new consumer name and rebuild.
