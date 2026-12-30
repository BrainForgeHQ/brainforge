"""Scan registered feeds under their owner's current permissions."""

import sqlite3

from brainforge.discovery import digest
from . import store


def scan(org):
    if not (store.folder(org) / "workspace.sqlite").is_file():
        raise ValueError("Unknown organization")
    counts = {"pending": 0, "unchanged": 0, "invalid": 0}
    db = store._connect(org)
    try:
        with db:
            rows = db.execute("SELECT w.*,m.role,m.active FROM watches w "
                              "JOIN members m ON m.name=w.author").fetchall()
            for row in rows:
                expert, source = row["expert"], row["source"]
                try:
                    if not row["active"]:
                        raise PermissionError("Revoked author")
                    worker = store.Workspace(db, org, row["author"], row["role"])
                    worker.require(expert)
                    note = store.read_note(store.inbox_path(org, expert, source))
                    fingerprint = digest(note)
                    if row["last_digest"] == fingerprint:
                        counts["unchanged"] += 1
                        continue
                    result = worker.stage(expert, source, note, channel="watch")
                    counts[result["status"]] += 1
                    db.execute("UPDATE watches SET last_digest=? WHERE expert=? AND source=?",
                               (fingerprint, expert, source))
                except (ValueError, OSError, RecursionError):
                    counts["invalid"] += 1
                    worker_name = row["author"]
                    db.execute("INSERT INTO events(actor,operation,expert,detail) VALUES (?,?,?,?)",
                               (worker_name, "invalid_feed", expert, source))
    finally:
        db.close()
    return counts


def refresh():
    totals = {"organizations": 0, "pending": 0, "unchanged": 0, "invalid": 0}
    for path in sorted(store.HOME.glob("*/workspace.sqlite")):
        try:
            counts = scan(path.parent.name)
            totals["organizations"] += 1
            for key, number in counts.items():
                totals[key] += number
        except (ValueError, OSError, sqlite3.Error):
            totals["invalid"] += 1
    return totals
