"""One local database per organization. All service access is credential scoped."""

from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import secrets
import sqlite3

from brainforge.advice import ask
from brainforge.boards import Catalog
from brainforge.consolidation import current
from brainforge.discovery import digest
from brainforge.text import _tokens

HOME = Path(".brainforge/organizations")
SCHEMA = """
CREATE TABLE members(
 name TEXT PRIMARY KEY, role TEXT NOT NULL CHECK(role IN ('owner','editor','reader')),
 credential TEXT UNIQUE NOT NULL, active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE experts(id TEXT PRIMARY KEY, title TEXT NOT NULL, catalog TEXT);
CREATE TABLE grants(
 member TEXT REFERENCES members(name), expert TEXT REFERENCES experts(id),
 PRIMARY KEY(member,expert)
);
CREATE TABLE watches(
 expert TEXT REFERENCES experts(id), source TEXT, author TEXT REFERENCES members(name),
 last_digest TEXT, PRIMARY KEY(expert,source)
);
CREATE TABLE versions(
 id INTEGER PRIMARY KEY, expert TEXT NOT NULL REFERENCES experts(id), source TEXT NOT NULL,
 revision TEXT NOT NULL, payload TEXT NOT NULL, author TEXT NOT NULL,
 channel TEXT NOT NULL, submitted TEXT DEFAULT CURRENT_TIMESTAMP, reviewer TEXT, reviewed TEXT,
 state TEXT NOT NULL CHECK(state IN ('pending','approved','rejected','superseded','retired'))
);
CREATE UNIQUE INDEX live ON versions(expert,source) WHERE state='approved';
CREATE UNIQUE INDEX queue ON versions(expert,source) WHERE state='pending';
CREATE TABLE events(
 at TEXT DEFAULT CURRENT_TIMESTAMP, actor TEXT NOT NULL, operation TEXT NOT NULL,
 expert TEXT, detail TEXT
);
"""


def slug(value):
    if not isinstance(value, str) or not re.fullmatch("[a-z0-9][a-z0-9_-]{0,63}", value):
        raise ValueError("Use a short lowercase identifier")
    return value


def safe(path):
    if path.resolve() != path.absolute():
        raise ValueError("Linked data paths are not supported")
    return path


def folder(org):
    return safe(HOME / slug(org))


def _connect(org):
    db = sqlite3.connect(safe(folder(org) / "workspace.sqlite"), timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("BEGIN IMMEDIATE")
    return db


def _token(org):
    token = org + "." + secrets.token_urlsafe(32)
    return token, sha256(token.encode()).hexdigest()


def create(org, owner, output=None):
    slug(owner)
    path = folder(org)
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    (path / "inbox").mkdir(mode=0o700)
    token, fingerprint = _token(org)
    db = _connect(org)
    try:
        with db:
            db.executescript(SCHEMA)
            db.execute("INSERT INTO members VALUES (?, 'owner', ?, 1)", (owner, fingerprint))
            db.execute("INSERT INTO events(actor,operation) VALUES (?, 'create')", (owner,))
            if output is not None:
                output.write(token)
                output.flush()
    finally:
        db.close()
    return token


@contextmanager
def session(token):
    org = token.partition(".")[0]
    try:
        path = folder(org)
    except ValueError:
        raise PermissionError("Access denied") from None
    if not (path / "workspace.sqlite").is_file():
        raise PermissionError("Access denied")
    db = _connect(org)
    try:
        with db:
            identity = db.execute("SELECT name,role FROM members WHERE credential=? AND active=1",
                                  (sha256(token.encode()).hexdigest(),)).fetchone()
            if not identity:
                raise PermissionError("Access denied")
            yield Workspace(db, org, *identity)
    finally:
        db.close()


class Workspace:
    def __init__(self, db, org, user, role):
        self.db, self.org, self.user, self.role = db, org, user, role

    def log(self, operation, expert=None, detail=None):
        self.db.execute("INSERT INTO events(actor,operation,expert,detail) VALUES (?,?,?,?)",
                        (self.user, operation, expert, detail))

    def owner(self):
        if self.role != "owner":
            raise PermissionError("Access denied")

    def member(self, name, role):
        self.owner()
        if role not in {"editor", "reader", "owner"}:
            raise ValueError("Invalid role")
        token, fingerprint = _token(self.org)
        self.db.execute("INSERT INTO members VALUES (?,?,?,1)", (slug(name), role, fingerprint))
        self.log("member", detail=name)
        return token

    def revoke(self, name):
        self.owner()
        if name == self.user:
            raise ValueError("Cannot revoke yourself")
        if not self.db.execute("UPDATE members SET active=0 WHERE name=? AND active=1", (name,)).rowcount:
            raise ValueError("Unknown member")
        self.log("revoke", detail=name)

    def add(self, expert, title, *, documentary=False):
        self.owner()
        slug(expert)
        if not title.strip() or len(title) > 150:
            raise ValueError("Missing or oversized expert title")
        if documentary and expert not in {"bezos", "jensen"}:
            raise ValueError("Only reviewed documentary catalogs can be linked")
        self.db.execute("INSERT INTO experts VALUES (?,?,?)",
                        (expert, title, expert if documentary else None))
        self.log("expert", expert)

    def grant(self, member, expert, enabled=True):
        self.owner()
        query = ("INSERT OR IGNORE INTO grants VALUES (?,?)" if enabled else
                 "DELETE FROM grants WHERE member=? AND expert=?")
        self.db.execute(query, (member, expert))
        self.log("grant" if enabled else "remove", expert, member)

    def experts(self):
        return [dict(row) for row in self.db.execute(
            "SELECT * FROM experts WHERE ?='owner' OR id IN "
            "(SELECT expert FROM grants WHERE member=?) ORDER BY id", (self.role, self.user))]

    def require(self, expert):
        for row in self.experts():
            if row["id"] == expert:
                return row
        raise PermissionError("Access denied")

    def watch(self, expert, source):
        if self.role not in {"owner", "editor"}:
            raise PermissionError("Access denied")
        self.require(expert)
        slug(source)
        path = inbox_path(self.org, expert, source)
        path.parent.mkdir(mode=0o700, exist_ok=True)
        self.db.execute("INSERT INTO watches(expert,source,author) VALUES (?,?,?)",
                        (expert, source, self.user))
        self.log("watch", expert, source)
        return {"file": str(path)}

    def stage(self, expert, source, data, *, channel="manual"):
        if self.role not in {"owner", "editor"}:
            raise PermissionError("Access denied")
        self.require(expert)
        slug(source)
        validate(data)
        revision = digest([self.org, expert, source, data])
        last = self.db.execute("SELECT id,revision,state FROM versions WHERE expert=? AND source=? "
                               "ORDER BY id DESC LIMIT 1", (expert, source)).fetchone()
        if last and last["revision"] == revision:
            return {"id": last["id"], "status": "unchanged"}
        self.db.execute("UPDATE versions SET state='superseded' WHERE expert=? AND source=? "
                        "AND state='pending'", (expert, source))
        item = self.db.execute("INSERT INTO versions(expert,source,revision,payload,author,channel,state) "
                               "VALUES (?,?,?,?,?,?,'pending')",
                               (expert, source, revision, json.dumps(data, ensure_ascii=False), self.user, channel))
        self.log("submit", expert, str(item.lastrowid))
        return {"id": item.lastrowid, "status": "pending"}

    def queue(self):
        self.owner()
        return [{**dict(row), "payload": json.loads(row["payload"])} for row in
                self.db.execute("SELECT * FROM versions WHERE state='pending' ORDER BY id")]

    def decide(self, item, revision, approve):
        self.owner()
        row = self.db.execute("SELECT * FROM versions WHERE id=? AND revision=? AND state='pending'",
                              (item, revision)).fetchone()
        if not row or digest([self.org, row["expert"], row["source"], json.loads(row["payload"])]) != revision:
            raise ValueError("Review the current pending version")
        if row["author"] == self.user:
            raise PermissionError("A different owner must review this submission")
        if approve:
            author = self.db.execute("SELECT role FROM members WHERE name=? AND active=1",
                                     (row["author"],)).fetchone()
            if not author:
                raise PermissionError("Inactive author")
            Workspace(self.db, self.org, row["author"], author["role"]).require(row["expert"])
            if row["channel"] == "watch":
                content = read_note(inbox_path(self.org, row["expert"], row["source"]))
                if digest([self.org, row["expert"], row["source"], content]) != revision:
                    raise ValueError("Source changed since scan")
            self.db.execute("UPDATE versions SET state='superseded' WHERE expert=? AND source=? "
                            "AND state='approved'", (row["expert"], row["source"]))
        status = "approved" if approve else "rejected"
        self.db.execute("UPDATE versions SET state=?,reviewer=?,reviewed=CURRENT_TIMESTAMP WHERE id=?",
                        (status, self.user, item))
        self.log(status, row["expert"], str(item))

    def retire(self, expert, source):
        self.owner()
        self.require(expert)
        watched = self.db.execute("DELETE FROM watches WHERE expert=? AND source=?", (expert, source)).rowcount
        if not self.db.execute("UPDATE versions SET state='retired' WHERE expert=? AND source=? "
                               "AND state IN ('approved','pending')", (expert, source)).rowcount and not watched:
            raise ValueError("No active source")
        self.log("retire", expert, source)

    def query(self, expert, question, signed_only=False):
        profile = self.require(expert)
        if (not isinstance(question, str) or not _tokens(question) or len(question) > 1200
                or type(signed_only) is not bool):
            raise ValueError("Invalid question or filter")
        result = {"expert": expert, "guidance": [], "notes": [], "withheld": []}
        if profile["catalog"]:
            catalog = Catalog(Path("brains") / expert)
            answer = ask(catalog, expert, question, signed_only=signed_only)
            result["withheld"] = list(answer["withheld"])
            ledger = current(catalog.root / "assets/imports/consolidation" / expert)
            models = ledger.get("state", {}).get("models", {})
            for case in answer["analyses"]:
                if models.get(case["case"], {}).get("review") in {"source_changed", "conflict_review"}:
                    result["withheld"].append(case["case"])
                    continue
                citations = [{k: note[k] for k in ("url", "kind", "summary")} for note in case["evidence"]]
                result["guidance"].append({"case": case["case"], "application": case["application"],
                                           "test": case["evaluation"], "sources": citations})
        if not signed_only and not result["withheld"]:
            matches = []
            for row in self.db.execute("SELECT * FROM versions WHERE expert=? AND state='approved'",
                                       (expert,)):
                data = json.loads(row["payload"])
                if digest([self.org, expert, row["source"], data]) != row["revision"]:
                    raise ValueError("Invalid source revision")
                score = len(_tokens(data["terms"]) & _tokens(question))
                if score:
                    matches.append((score, row["id"], {"source": row["source"], "version": row["id"],
                                    "revision": row["revision"], "locator": data["locator"],
                                    "summary": data["summary"], "kind": "organization_note"}))
            result["notes"] = [note for _, _, note in sorted(matches, reverse=True)[:5]]
        supported = result["guidance"] or result["notes"]
        result["status"] = ("partial" if result["withheld"] else "supported") if supported else "insufficient_evidence"
        self.log("ask", expert, result["status"])
        return result

    def usage(self):
        self.owner()
        return [dict(row) for row in self.db.execute(
            "SELECT expert,detail AS status,count(*) AS requests FROM events "
            "WHERE operation='ask' GROUP BY expert,detail ORDER BY expert,detail")]


def validate(data):
    required = {"locator", "terms", "summary", "authorized"}
    if (not isinstance(data, dict) or set(data) != required or data["authorized"] is not True
            or not all(isinstance(data[k], str) and 0 < len(data[k].strip()) <= 2000
                       for k in required - {"authorized"}) or not _tokens(data["terms"])):
        raise ValueError("Expected an authorized note with locator, terms and summary")


def inbox_path(org, expert, source):
    return safe(folder(org) / "inbox" / slug(expert) / (slug(source) + ".json"))


def read_note(path):
    if not path.is_file() or path.stat().st_size > 65536:
        raise ValueError("Missing or oversized note")
    note = json.loads(path.read_text(encoding="utf-8"))
    validate(note)
    return note
