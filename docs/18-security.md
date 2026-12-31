# 18. Security and data handling

- Keep the Orbistats key server side, in environment variables or a secret manager.
- The client requires HTTPS (HTTP only for localhost) and does not follow redirects, so the key is not forwarded.
- Do not put keys in URLs; they reach logs. Use the header.
- The database stores payloads in `conflicts` and `dead_letters`. Protect the file and set a retention rule.
- Purge does not remove dead letters, conflicts or sent outbox rows.
- SQL values are bound as parameters. Never build SQL from event content.
- Do not commit real feed data. Check your [data licence](https://orbistats.com/data-licensing.html).
