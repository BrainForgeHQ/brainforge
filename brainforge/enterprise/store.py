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
from brainforge.challenges import enterprise_challenges
from brainforge.consolidation import current
from brainforge.discovery import digest
from brainforge.text import _tokens

DOCUMENTARY = frozenset({
    "bezos", "jensen", "mcneill", "dunford", "hormozi", "damodaran",
    "duke", "goldratt", "lencioni", "andreessen", "ng", "torres",
    "cialdini", "munger", "drucker", "edmondson", "harnish",
})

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


class QuotaExceeded(ValueError):
    pass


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
        if documentary and expert not in DOCUMENTARY:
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
        if source.startswith(("web-", "rule-")):
            raise ValueError("Reserved source")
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
        validate_channel(source, channel, data)
        revision = digest([self.org, expert, source, data])
        last = self.db.execute("SELECT id,revision,state FROM versions WHERE expert=? AND source=? "
                               "ORDER BY id DESC LIMIT 1", (expert, source)).fetchone()
        if last and last["revision"] == revision and last["state"] != "superseded":
            return {"id": last["id"], "status": "unchanged"}
        self.db.execute("UPDATE versions SET state='superseded' WHERE expert=? AND source=? "
                        "AND state='pending'", (expert, source))
        if channel == "discovery":
            self._withdraw_rules(expert, source)
        item = self.db.execute("INSERT INTO versions(expert,source,revision,payload,author,channel,state) "
                               "VALUES (?,?,?,?,?,?,'pending')",
                               (expert, source, revision, json.dumps(data, ensure_ascii=False), self.user, channel))
        self.log("submit", expert, str(item.lastrowid))
        return {"id": item.lastrowid, "status": "pending"}

    def queue(self):
        self.owner()
        from .learning import eligible, BLOCKED, catalog_current
        from .reviewer import assessments
        reports = assessments(self)
        items = []
        for row in self.db.execute("SELECT * FROM versions WHERE state='pending' ORDER BY id"):
            data = json.loads(row["payload"])
            item = {**dict(row), "payload": data}
            if report := reports.get((row["id"], row["revision"])):
                item["assessment"] = report
            if row["channel"] == "extraction":
                validate_channel(row["source"], row["channel"], data)
                if data["relation"] in BLOCKED:
                    item["blocked"] = "La comparación requiere más evidencia. No se puede publicar."
                elif not catalog_current(self, row["expert"], data):
                    item["blocked"] = "El catálogo requiere una nueva revisión de esta propuesta."
                elif not eligible(self, row["expert"], row["source"], data):
                    item["blocked"] = "Primero revisa y aprueba la referencia v" + str(data["parent"]) + "."
            items.append(item)
        return items

    def decide(self, item, revision, approve):
        self.owner()
        row = self.db.execute("SELECT * FROM versions WHERE id=? AND revision=? AND state='pending'",
                              (item, revision)).fetchone()
        if not row or digest([self.org, row["expert"], row["source"], json.loads(row["payload"])]) != revision:
            raise ValueError("Review the current pending version")
        if row["author"] == self.user:
            raise PermissionError("A different owner must review this submission")
        if approve:
            validate_channel(row["source"], row["channel"], json.loads(row["payload"]))
            author = self.db.execute("SELECT role FROM members WHERE name=? AND active=1",
                                     (row["author"],)).fetchone()
            if not author:
                raise PermissionError("Inactive author")
            Workspace(self.db, self.org, row["author"], author["role"]).require(row["expert"])
            if row["channel"] == "extraction":
                from .learning import eligible
                if not eligible(self, row["expert"], row["source"], json.loads(row["payload"])):
                    raise ValueError("Falta aprobar la referencia vigente o resolver el conflicto.")
            if row["channel"] == "watch":
                content = read_note(inbox_path(self.org, row["expert"], row["source"]))
                if digest([self.org, row["expert"], row["source"], content]) != revision:
                    raise ValueError("Source changed since scan")
            self.db.execute("UPDATE versions SET state='superseded' WHERE expert=? AND source=? "
                            "AND state='approved'", (row["expert"], row["source"]))
        status = "approved" if approve else "rejected"
        self.db.execute("UPDATE versions SET state=?,reviewer=?,reviewed=CURRENT_TIMESTAMP WHERE id=?",
                        (status, self.user, item))
        if not approve and row["channel"] == "discovery":
            self._withdraw_rules(row["expert"], row["source"])
        self.log(status, row["expert"], str(item))

    def _withdraw_rules(self, expert, source):
        if source.startswith("web-"):
            self.db.execute("UPDATE versions SET state='superseded' WHERE expert=? AND source=? "
                            "AND state IN ('pending','approved')", (expert, "rule-" + source[4:]))

    def retire(self, expert, source):
        self.owner()
        self.require(expert)
        watched = self.db.execute("DELETE FROM watches WHERE expert=? AND source=?", (expert, source)).rowcount
        if not self.db.execute("UPDATE versions SET state='retired' WHERE expert=? AND source=? "
                               "AND state IN ('approved','pending')", (expert, source)).rowcount and not watched:
            raise ValueError("No active source")
        self._withdraw_rules(expert, source)
        self.log("retire", expert, source)

    def query(self, expert, question, signed_only=False):
        self.require(expert)
        if (not isinstance(question, str) or not _tokens(question) or len(question) > 1200
                or type(signed_only) is not bool):
            raise ValueError("Invalid question or filter")
        budget = self._meter()
        if budget["limit"] is not None and budget["used"] >= budget["limit"]:
            raise QuotaExceeded("Monthly expert quota reached")
        result = self._evidence(expert, question, signed_only)
        self.log("ask", expert, result["status"])
        self.db.execute("INSERT INTO charges(actor,expert,microusd) VALUES (?,?,?)",
                        (self.user, expert, budget["rate"]))
        return result

    def _evidence(self, expert, question, signed_only):
        profile = self.require(expert)
        result = {"patterns": [], "references": [], "expert": expert, "guidance": [], "notes": [], "withheld": []}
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
                validate_channel(row["source"], row["channel"], data)
                if digest([self.org, expert, row["source"], data]) != row["revision"]:
                    raise ValueError("Invalid source revision")
                score = len(_tokens(data["terms"]) & _tokens(question))
                if score and row["channel"] == "extraction":
                    from .learning import eligible
                    if eligible(self, expert, row["source"], data):
                        matches.append((score, row["id"], {
                            "kind": "reviewed_pattern", "version": row["id"], "revision": row["revision"],
                            **{k: data[k] for k in ("summary", "locator", "test", "position", "relation", "related")}
                        }))
                elif score:
                    matches.append((score, row["id"], {"source": row["source"], "version": row["id"],
                                    "revision": row["revision"], "locator": data["locator"],
                                    "summary": data["summary"], "kind": "reference" if row["channel"] == "discovery" else "organization_note"}))
            for _, _, note in sorted(matches, reverse=True):
                bucket = result[{"reference": "references", "reviewed_pattern": "patterns",
                                 "organization_note": "notes"}[note["kind"]]]
                if len(bucket) < 5:
                    bucket.append(note)
        supported = result["guidance"] or result["notes"] or result["patterns"]
        result["status"] = ("partial" if result["withheld"] else "supported") if supported else "insufficient_evidence"
        return result

    def board(self, experts, question, signed_only=False):
        if (not isinstance(experts, list) or not 2 <= len(experts) <= 8
                or any(not isinstance(e, str) for e in experts) or len(set(experts)) != len(experts)):
            raise ValueError("Select 2–8 distinct experts")
        for expert in experts:
            self.require(expert)
        budget = self._meter()
        if budget["limit"] is not None and budget["used"] + len(experts) > budget["limit"]:
            raise QuotaExceeded("Monthly expert quota reached")
        positions = [self.query(e, question, signed_only) for e in experts]
        tests = [{"expert": pos["expert"], "case": case["case"], "test": case["test"]}
                 for pos in positions for case in pos["guidance"]]
        tests.extend({"expert": pos["expert"], "case": "pattern-" + str(pattern["version"]),
                      "test": pattern["test"]} for pos in positions for pattern in pos["patterns"])
        statuses = {p["status"] for p in positions}
        missing = [p["expert"] for p in positions if p["status"] != "supported"]
        coverage = {t["expert"] for t in tests}
        # Interleave one check per expert before adding secondary checks.
        groups = [[i for i, test in enumerate(tests) if test["expert"] == e] for e in experts]
        order = [g[i] for i in range(max(map(len, groups))) for g in groups if i < len(g)]
        plan = {"check_order": order, "incomplete": missing,
                "without_tests": [e for e in experts if e not in coverage],
                "action": "collect_evidence" if missing or len(coverage) < len(experts) else "compare_checks"}
        self.log("board", detail=str(len(positions)))
        plan["decision_rule"] = (
            "Completa la evidencia pendiente antes de recomendar una acción."
            if plan["action"] == "collect_evidence" else
            "Define un criterio de éxito por comprobación. Compara el mismo caso antes y después "
            "del piloto. Si los resultados divergen, investiga la diferencia antes de ampliar.")
        return {"challenges": enterprise_challenges(positions),
                "positions": positions, "checks": tests, "plan": plan,
                "status": next(iter(statuses)) if len(statuses) == 1 else "partial"}

    def _meter(self):
        self.db.execute("CREATE TABLE IF NOT EXISTS budget (id INTEGER PRIMARY KEY, cap INTEGER, rate INTEGER)")
        self.db.execute("CREATE TABLE IF NOT EXISTS charges (at TEXT DEFAULT CURRENT_TIMESTAMP, "
                        "actor TEXT, expert TEXT, microusd INTEGER)")
        config = self.db.execute("SELECT cap,rate FROM budget WHERE id=1").fetchone()
        cap, rate = config or (None, None)
        row = self.db.execute("SELECT strftime('%Y-%m','now'),count(*),count(microusd),sum(microusd) "
                              "FROM charges WHERE at >= date('now','start of month')").fetchone()
        return dict(month=row[0], used=row[1], priced=row[2], microusd=row[3], limit=cap, rate=rate)

    def meter(self):
        self.owner()
        result = self._meter()
        result["clients"] = [dict(row) for row in self.db.execute(
            "SELECT actor,expert,count(*) AS units,sum(microusd) AS microusd FROM charges "
            "WHERE at >= date('now','start of month') GROUP BY actor,expert ORDER BY actor,expert")]
        return result

    def configure(self, cap, rate):
        self.owner()
        for value in (cap, rate):
            if value is not None and (type(value) is not int or not 0 <= value <= 10**9):
                raise ValueError("Invalid monthly cap or unit cost")
        self._meter()
        self.db.execute("INSERT OR REPLACE INTO budget VALUES (1,?,?)", (cap, rate))
        self.log("budget", detail=json.dumps([cap, rate]))
        return self.meter()

    def usage(self):
        self.owner()
        return [dict(row) for row in self.db.execute(
            "SELECT expert,detail AS status,count(*) AS requests FROM events "
            "WHERE operation='ask' GROUP BY expert,detail ORDER BY expert,detail")]


def validate_channel(source, channel, data):
    if channel == "extraction":
        from .learning import validate as validate_extraction
        return validate_extraction(source, data)
    if source.startswith("rule-"):
        raise ValueError("Reserved source")
    discovery = channel == "discovery"
    if channel not in {"discovery", "watch", "manual"} or discovery != source.startswith("web-"):
        raise ValueError("Invalid source channel")
    validate(data, discovery=discovery)
    if discovery and source != "web-" + digest(data["locator"])[:24]:
        raise ValueError("Invalid web identifier")


def validate(data, *, discovery=False):
    required = {"locator", "terms", "summary", "authorized"}
    if (not isinstance(data, dict) or set(data) != required or data["authorized"] is not (False if discovery else True)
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
