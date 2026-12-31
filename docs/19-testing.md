# 19. Testing strategy

```bash
python -m unittest discover -s tests -t . -v
```

| Scenario | Proves |
|---|---|
| Same event twice | one effect |
| Twelve threads, one event | one winner |
| Handler raises mid-write | full rollback |
| Expired lease | takeover |
| Old token commits | rejected |
| Repeated crashes | ends in dead letter |
| Late older update | state not regressed |
| Publish failure | outbox re-sends |

Tests use an injected clock, so lease expiry needs no sleeping.

Not covered: multi-process stress, power loss, real Orbistats traffic. For crash testing, kill a worker process with `SIGKILL` inside a slow handler and restart it.
