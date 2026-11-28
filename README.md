# InboxGuard

An unattended, no-network assistant for triaging a synthetic inbox and booking pre-authorized calendar slots. The model sorts messages; policy decides whether it is allowed to act. The sandbox tool writes a real event into SQLite, never a real person's calendar.

```shell
python3 -m src.inboxguard --work sandbox
python3 -m unittest discover -s tests -v
python3 -c 'import sqlite3; print(sqlite3.connect("sandbox/calendar.sqlite").execute("SELECT * FROM events").fetchall())'
```

Python 3.10+; no packages, API keys, external services, or billing. A fresh run books one event, holds an unknown sender, diverts a newsletter, and skips an overlapping or repeated request. Reuse the same work directory to exercise persistent deduplication. Review `sandbox/run.jsonl` live as the run proceeds. To cancel an in-flight, still-pending write, run with `--delay 5` and create `sandbox/STOP` while a reservation is pending. This stops pending work, not already committed events.

This is a limited, repeatable sandbox, not a Gmail/Calendar integration. The test classifier is not suitable for arbitrary personal mail. For a real deployment, a separately authenticated owner manifest and timezone-aware calendar integration would be required.
