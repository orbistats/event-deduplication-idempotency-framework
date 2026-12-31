[![Event Deduplication & Idempotency Framework by Orbistats](assets/banner.png)](https://orbistats.com)

# Event Deduplication & Idempotency Framework

**Deliver many times. Apply once.** A dependency-free Python framework for processing sports-data events safely under retries, reconnects, crashes and replays.

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-00D97E) ![License MIT](https://img.shields.io/badge/license-MIT-blue) ![Dependencies none](https://img.shields.io/badge/runtime%20deps-none-0B1F17)

> Educational integration framework. It is not an official Orbistats SDK. All sample data is synthetic.

## Contents

- [The problem](#the-problem)
- [What this repository gives you](#what-this-repository-gives-you)
- [About Orbistats](#about-orbistats)
- [Architecture](#architecture)
- [Quickstart](#quickstart)
- [Usage](#usage)
- [Connect to the Orbistats feed](#connect-to-the-orbistats-feed)
- [Guarantees and limits](#guarantees-and-limits)
- [Documentation](#documentation)
- [Repository map](#repository-map)
- [Testing](#testing)

## The problem

A live match feed is read over unreliable networks. A request times out after the server already answered. A worker crashes after saving data but before saving its position. A stream reconnects and sends old records again. An operator replays yesterday's failures.

Each one produces the **same event twice**. Without protection you get a goal counted twice, a second push notification, a duplicated database row, or an older odds row replacing a newer one.

**Deduplication** recognises that an event has been seen. **Idempotency** makes sure that processing it again changes nothing. You need both, plus ordering protection, because "new to me" does not mean "newer than what I have".

## What this repository gives you

| Capability | Module |
|---|---|
| Canonical JSON identity and content fingerprints | `identity.py` |
| Durable inbox with atomic claim, leases and fencing tokens | `store.py` |
| Business writes and completion mark in one transaction | `processor.py` |
| Conflict quarantine for changed content under one key | `store.py` |
| Dead letters and replay | `processor.py` |
| Transactional outbox and relay | `outbox.py` |
| Stale-update protection | `Transaction.apply_if_newer` |
| Idempotency-Key handling for your own API | `idempotency_key.py` |
| Retry with full jitter, sliding window, Bloom filter | `retry.py`, `window.py`, `bloom.py` |
| Orbistats feed client and cursor consumer | `orbistats/` |
| Metrics and operator CLI | `metrics.py`, `__main__.py` |

## About Orbistats

[Orbistats](https://orbistats.com/) is a sports data provider for teams that build sportsbooks, fantasy games, live score apps, media products and analytics.

**Products**

| Product | What it is for |
|---|---|
| [Sports Data API](https://orbistats.com/api/sports-data-api.html) | Fixtures, results, teams and standings |
| [Live Scores API](https://orbistats.com/api/live-scores-api.html) | In-progress match state |
| [Sports Statistics API](https://orbistats.com/api/sports-statistics-api.html) | Statistical data for analysis |
| [Odds API](https://orbistats.com/api/odds-api.html) | Pre-match and live odds |
| [Historical Sports Data API](https://orbistats.com/api/historical-sports-data-api.html) | Archives for research and backtesting |
| [WebSocket API](https://orbistats.com/api/websocket-api.html) | Streaming delivery |

**Coverage.** The website lists 13 sports, including [football](https://orbistats.com/sports/football.html), [cricket](https://orbistats.com/sports/cricket.html), [basketball](https://orbistats.com/sports/basketball.html) and [tennis](https://orbistats.com/sports/tennis.html). Availability varies by sport, competition, data type and account.

**Who builds with it.** See the use cases for [live score apps](https://orbistats.com/use-cases/live-score-apps/), [fantasy](https://orbistats.com/use-cases/fantasy/), [betting odds](https://orbistats.com/use-cases/betting-odds/) and [backtesting](https://orbistats.com/use-cases/backtesting/).

**Developers.** Start at the [documentation](https://docs.orbistats.com/), follow the [quickstart](https://docs.orbistats.com/getting-started/quickstart.html), experiment in the [sandbox](https://sandbox.orbistats.com/), [request access](https://orbistats.com/request-access.html), and check [pricing](https://orbistats.com/pricing.html).

## Architecture

```mermaid
flowchart LR
  F[Feed: REST cursor] --> M[Map to envelope]
  M --> C{Claim in inbox}
  C -->|duplicate| A[Ack]
  C -->|conflict| Q[(conflicts)]
  C -->|claimed| H[Handler]
  H -->|one commit| S[(state + inbox DONE + outbox)]
  H -->|permanent or budget| D[(dead letters)]
  S --> A
  S --> R[Outbox relay] --> X[Your consumers]
```

The cursor moves only when every event in the batch is durably recorded.

## Quickstart

Requirements: Python 3.10 or newer. Nothing to install.

```bash
git clone https://github.com/orbistats/event-deduplication-idempotency-framework.git
cd event-deduplication-idempotency-framework
python -m unittest discover -s tests -t . -v
python examples/local_demo.py
```

Expected demo output:

```text
poll 1: {'applied': 3}
poll 2: {'duplicate': 3}
final score: {'away': 0, 'home': 2}
```

The synthetic page delivers its updates out of order, and the newer 2-0 state survives.

## Usage

```python
from event_dedup import EventEnvelope, IdempotentProcessor, SQLiteStore, composite_key

store = SQLiteStore("inbox.db")

def handler(tx, event):
    tx.apply_if_newer(event.payload["match"], event.payload["seq"], event.payload)
    tx.enqueue("score.changed", event.event_key, event.payload)
    return {"ok": True}

processor = IdempotentProcessor(store, "scoreboard", handler, lease_seconds=30)

payload = {"match": "SYN-1", "seq": 7, "home": 1}
event = EventEnvelope("my-source", composite_key("SYN-1", 7), payload)

processor.process(event).outcome   # applied
processor.process(event).outcome   # duplicate
```

| Outcome | Meaning | Acknowledge? |
|---|---|---|
| `applied` | handler committed | yes |
| `duplicate` | already done, stored result returned | yes |
| `conflict` | same key, different content; recorded | yes |
| `dead` | parked for a human | yes |
| `retry` | failed, try again | no |
| `in_flight` | another worker owns it | no |

More examples: `crash_recovery_demo.py`, `api_idempotency_demo.py`, `outbox_demo.py`, `benchmark.py`.

## Connect to the Orbistats feed

The [events reference](https://docs.orbistats.com/api-reference/events.html) documents a cursor-based pull, `GET /api/customer/provider-data`, authenticated with `X-Customer-Key`, and asks integrators to keep processing idempotent. This package implements that loop.

```bash
export ORBISTATS_BASE_URL="https://<host issued to you>"
export ORBISTATS_KEY="<your key>"
python examples/orbistats_poll.py
```

It has been tested against synthetic data only, not against a live Orbistats account. Read [the integration notes](docs/14-orbistats-integration.md) for the four behaviours to confirm in your sandbox.

## Guarantees and limits

| You get | You do not get |
|---|---|
| One effect per key for writes made through `tx` | Exactly-once calls to external systems |
| Safe takeover after a crashed worker | Multi-host operation (SQLite is single host) |
| At-least-once outbox publishing | Exactly-once publishing |
| Protection from older snapshot updates | Reassembly of missing deltas |
| Protection while keys are retained | Protection after purge |

SQLite holds a write lock while a handler runs, so keep handlers short.

## Documentation

| # | Page |
|---|---|
| 1 | [Why duplicates happen](docs/01-why-duplicates-happen.md) |
| 2 | [Delivery semantics](docs/02-delivery-semantics.md) |
| 3 | [Identity design](docs/03-identity-design.md) |
| 4 | [Fingerprints and conflicts](docs/04-fingerprints-and-conflicts.md) |
| 5 | [Inbox pattern and state machine](docs/05-inbox-state-machine.md) |
| 6 | [Leases and fencing tokens](docs/06-leases-and-fencing.md) |
| 7 | [Transactions and exactly-once effects](docs/07-transactions.md) |
| 8 | [Transactional outbox](docs/08-outbox-pattern.md) |
| 9 | [Ordering and versions](docs/09-ordering-and-versions.md) |
| 10 | [Retries, backoff and dead letters](docs/10-retries-and-dead-letters.md) |
| 11 | [Retention and dedup windows](docs/11-retention.md) |
| 12 | [In-memory filters: windows and Bloom](docs/12-memory-filters.md) |
| 13 | [Idempotency keys for your own API](docs/13-api-idempotency-keys.md) |
| 14 | [Orbistats feed integration](docs/14-orbistats-integration.md) |
| 15 | [Moving to PostgreSQL and scaling](docs/15-postgresql-and-scaling.md) |
| 16 | [Using a message broker](docs/16-brokers.md) |
| 17 | [Observability](docs/17-observability.md) |
| 18 | [Security and data handling](docs/18-security.md) |
| 19 | [Testing strategy](docs/19-testing.md) |
| 20 | [Operations runbook](docs/20-runbook.md) |
| 21 | [Troubleshooting](docs/21-troubleshooting.md) |
| 22 | [Glossary](docs/22-glossary.md) |

Also: [design decisions](docs/adr), [backlink plan](docs/backlink-plan.md), [image prompts](docs/image-prompts.md), [publication checklist](docs/publication-checklist.md).

## Repository map

```text
event_dedup/          framework
  orbistats/          feed client, mapping, consumer
examples/             runnable demos
tests/                unittest suite
samples/              synthetic data
sql/schema.sql        inbox, outbox, dead letters, projection
docs/                 guides and decision records
assets/               banner and social preview
.github/              CI and templates
```

## Testing

```bash
python -m unittest discover -s tests -t . -v
```

35 tests cover duplicates, concurrent threads, rollback, lease takeover, stale tokens, dead letters, outbox retry, request shape and error classification. They never call a live service.

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) and [SUPPORT.md](SUPPORT.md).

## License

MIT for the code. Orbistats names and marks belong to their owner.

---

Built around [Orbistats sports data](https://orbistats.com/).
