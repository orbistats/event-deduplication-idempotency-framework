# 21. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Everything is `duplicate` | key too coarse (match ID) | add sequence or record id |
| Nothing is `duplicate` | random or time-based key | use source identity |
| Unexpected `conflict` | volatile field in payload | move it to metadata |
| Stuck `in_flight` | lease too long after crash | wait or lower lease |
| HTTP 401 | missing or wrong key | check `X-Customer-Key` |
| HTTP 403 | `sourceName` not allowed | check your account |
| Cursor never moves | a batch item keeps retrying | read the logs for that key |
| `ImportError` in tests | run without `-t .` | use the documented command |
