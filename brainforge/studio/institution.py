"""Curated, council-scoped documentary context. Never execute or prompt from files."""

import hashlib
import json
from pathlib import Path
import re

from brainforge.text import _tokens

KINDS = {"tension", "proposal", "historical", "open", "synthetic", "superseded"}
EXCLUDED = {"synthetic", "superseded"}
HOME = Path.home()
STOP = set("de del la el con un al los las por para en una que como se y o a es the to for".split())


def source_status(info):
    rel = Path(info["path"])
    if not rel.parts or rel.parts[0] not in ("Downloads", "Documents") or ".." in rel.parts:
        raise ValueError("Origen fuera del ámbito local.")
    path = HOME / rel
    try:
        if path.resolve() != path.absolute() or not path.is_file() or path.stat().st_size > 16_000_000:
            return "missing"
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        return "verified" if digest == info["sha256"] else "changed"
    except (RuntimeError, OSError):
        return "missing"


def load(root, council_id):
    if not re.fullmatch("[a-z0-9_-]{1,64}", council_id):
        raise ValueError("Consejo inválido.")
    path = root / council_id / "library.json"
    if not path.exists() and not path.is_symlink():
        return None
    try:
        if path.resolve() != path.absolute() or not path.is_file() or path.stat().st_size > 2_000_000:
            raise ValueError()
        raw = json.loads(path.read_text(encoding="utf-8"))
        if (raw["council"] != council_id or not isinstance(raw["sources"], dict)
                or not isinstance(raw["records"], list)):
            raise ValueError()
        statuses, sources, digests = {}, {}, set()
        for key, info in raw["sources"].items():
            digest = info["sha256"]
            if not re.fullmatch("[a-f0-9]{64}", digest) or digest in digests:
                raise ValueError()
            digests.add(digest)
            statuses[key] = source_status(info)
            sources[key] = dict(name=Path(info["path"]).name, status=statuses[key], sha256=digest)
        cards, ids = [], set()
        for row in raw["records"]:
            fields = ("id", "title", "summary", "question", "tags", "kind")
            if not all(isinstance(row[k], str) and row[k].strip() for k in fields):
                raise ValueError()
            if (row["kind"] not in KINDS or row["id"] in ids
                    or not isinstance(row["citations"], list) or not row["citations"]):
                raise ValueError()
            ids.add(row["id"])
            citations = []
            for ref in row["citations"]:
                if not all(isinstance(ref[k], str) and ref[k].strip() for k in ("locator","excerpt")):
                    raise ValueError()
                citations.append(dict(**sources[ref["source"]], locator=ref["locator"], excerpt=ref["excerpt"]))
            if all(c["status"] == "verified" for c in citations):
                cards.append(dict({k:row[k] for k in fields}, citations=citations))
        return dict(cards=cards, sources=list(sources.values()), withheld=len(ids)-len(cards))
    except (KeyError, TypeError, ValueError, RuntimeError, OSError):
        return dict(cards=[], sources=[], withheld=0, error=True)


def retrieve(library, query, limit=5):
    if not library:
        return []
    terms = _tokens(query) - STOP
    ranked = []
    for card in library["cards"]:
        if card["kind"] in EXCLUDED:
            continue
        score = sum(weight * len(terms & _tokens(card[key]))
                    for key, weight in (("title", 4), ("tags", 3), ("summary", 1)))
        if score:
            ranked.append((score, card))
    ranked.sort(key=lambda pair: -pair[0])
    return [c for _, c in ranked[:limit]]


def snapshot(card):
    return {k:card[k] for k in ("id","kind","title","summary","question")} | {
        "citations": [{k:c[k] for k in ("name","locator","sha256")} for c in card["citations"]]}


def enrich(report, library):
    if library is None:
        return report
    if library.get("error"):
        report["warnings"].append("La biblioteca privada requiere revisión. Se omitió su contenido.")
        return report
    if library["withheld"]:
        report["warnings"].append(f"Hay {library['withheld']} fichas retenidas por cambios o fuentes ausentes.")
    query = " ".join(report[k] or "" for k in ("decision","focus","dissent"))
    relevant = retrieve(library, query, 3)
    # Documentary disagreements remain visible even if a recent decision is silent on them.
    for card in library["cards"]:
        if card["kind"] == "tension" and card not in relevant:
            relevant.append(card)
    report["institution"] = [snapshot(c) for c in relevant]
    report["agenda"].extend(c["question"] for c in relevant)
    return report


def brief(board, state):
    library = state.get("library")
    if not library or not board.get("scenario"):
        return board
    plan = board["scenario"]
    topics = plan.get("council", {}).get("briefs", {})
    board["institution"] = state["review"].get("institution", [])
    for row in board["session"]["agenda"]:
        key = row["expert"]
        terms = topics.get(key, plan.get("questions", {}).get(key, ""))
        refs = retrieve(library, terms, 2)
        if refs:
            row["institution"] = [snapshot(c) for c in refs]
            row["countercheck"] += " " + refs[0]["question"]
    return board
