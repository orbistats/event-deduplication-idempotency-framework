# 13. Idempotency keys for your own API

This is a pattern for endpoints **you** expose. It is not an Orbistats request header.

A client generates one key per logical operation and reuses it on every retry.

| Situation | Status |
|---|---|
| First success | 201 |
| Same key, same body | 201, replayed |
| Same key, different body | 422 |
| Still running | 409 |
| Temporary failure | 503, retry with the same key |
| Permanent failure | 500 |

## Rules

- Scope keys by authenticated tenant, never by a tenant ID taken from the body.
- Validate the body before calling the service.
- Store the response in the same transaction as the effect.
- Publish how long keys are remembered.

See `examples/api_idempotency_demo.py`.
