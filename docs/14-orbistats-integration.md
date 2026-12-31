# 14. Orbistats feed integration

Checked on 2026-12-31 against [Events](https://docs.orbistats.com/api-reference/events.html), [Quickstart](https://docs.orbistats.com/getting-started/quickstart.html) and [API reference](https://docs.orbistats.com/api-reference/). This is an integration example, not an official SDK.

## Documented contract used

| Item | Documented value |
|---|---|
| Endpoint | `GET /api/customer/provider-data` |
| Auth | `X-Customer-Key` header |
| Parameters | `limit` (1-1000, default 50), `since` (default 0), `sourceName` |
| Response | `ok`, `total`, `cursor`, `messages` |
| Message | `id` (integer feed record id), `createdAt`, `data` |
| Event join key | `data.orbistatsId` |
| Guidance | save `cursor` after durable processing; make processing idempotent |

## Design choices made here (not provider guarantees)

| Choice | Reason |
|---|---|
| Key = stream + message `id` | `id` identifies the record, not the match |
| Fingerprint = `data` only | envelope time should not create conflicts |
| Version = `data.lastUpdate`, then `id` | no ordering guarantee is stated |
| State per `orbistatsId` + `dataType` | odds and score rows must not overwrite each other |

## Verify in your sandbox

1. Is `id` unchanged when a record is delivered again?
2. Can a record be revised under the same `id`? If yes, those appear as conflicts here.
3. Is `lastUpdate` in one consistent time zone?
4. How do `cursor` and `id` relate?

## Run it

```bash
export ORBISTATS_BASE_URL="https://<host issued to you>"
export ORBISTATS_KEY="<your key>"
python examples/orbistats_poll.py
```

Get access from [Orbistats](https://orbistats.com/request-access.html) and try the [sandbox](https://sandbox.orbistats.com/) first.

## Not covered

The docs also list [WebSocket](https://orbistats.com/api/websocket-api.html) and SSE delivery. This package does not implement them. You can feed their frames into `IdempotentProcessor` after verifying frame shapes. The [webhooks page](https://orbistats.com/api/webhooks-api.html) says signing and retry behaviour are not in current developer docs, so no Orbistats webhook handler is provided.
