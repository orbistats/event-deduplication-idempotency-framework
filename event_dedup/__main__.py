"""Operator CLI: python -m event_dedup --db inbox.db stats"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .store import SQLiteStore


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="event_dedup")
    parser.add_argument("--db", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("stats")
    dlq = sub.add_parser("dlq")
    dlq.add_argument("consumer")
    requeue = sub.add_parser("requeue")
    requeue.add_argument("consumer")
    requeue.add_argument("event_key")
    purge = sub.add_parser("purge")
    purge.add_argument("--days", type=float, required=True)
    args = parser.parse_args(argv)

    if not os.path.exists(args.db):
        print(f"database not found: {args.db}", file=sys.stderr)
        return 2
    store = SQLiteStore(args.db)
    if args.command == "stats":
        print(json.dumps(store.stats(), indent=2))
    elif args.command == "dlq":
        for item in store.dead_letters(args.consumer):
            print(json.dumps({"event_key": item["event_key"], "error": item["error"]}))
    elif args.command == "requeue":
        store.requeue_dead(args.consumer, args.event_key)
        print("requeued; it runs on the next delivery of this event")
    else:
        total = 0
        while (deleted := store.purge(args.days * 86400)):
            total += deleted
        print(f"purged {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
