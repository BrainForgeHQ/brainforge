"""Recheck editorial findings against attributed passages, without promoting rules."""
from datetime import datetime, timezone
from http.client import HTTPException
import json
from pathlib import Path
from urllib.parse import quote

from brainforge.discovery import digest
from brainforge.speakers import publisher_turns
from . import learning, reviewer, store

LETTER = "https://www.aboutamazon.com/news/company-news/2016-letter-to-shareholders"
PATEL = "https://www.dwarkesh.com/p/jensen-huang"
EXTERNAL = {"bezos": LETTER, "jensen": PATEL}
FILE = Path(__file__).with_name("evidence.json")


def proposal_hash(data):
    return digest({k: data[k] for k in ("summary", "test", "relation", "related", "terms")})


def case_index():
    cases = json.loads(FILE.read_text(encoding="utf-8"))
    return {(c["expert"], c["url"], c["position"], c["proposal_hash"]): c for c in cases}


def lookup(index, expert, data):
    return index.get((expert, data["locator"], data["position"], proposal_hash(data)))


def external_rows(expert, read):
    from .sources import Metadata
    url = EXTERNAL[expert]
    page = read(url)
    meta = Metadata()
    meta.feed(page)
    if meta.fields.get("canonical") != url:
        raise ValueError("Unexpected publication")
    if expert == "bezos":
        # Amazon Staff publishes the page. Attribute only the signed letter.
        body = learning.Body(expert)
        body.feed(page)
        end = next((i for i, p in enumerate(body.rows) if p.startswith("Jeffrey P. Bezos")), None)
        if end is None:
            raise ValueError("Missing letter signature")
        return [(f"§{i}", p) for i, p in enumerate(body.rows[:end], 1)]
    turns = publisher_turns(page, "Hrbq66XqtCo", "dwarkesh")
    return [(f"¶{i}", p) for i, (speaker, p) in enumerate(turns, 1) if speaker == "Jensen Huang"]


def match(case, documents):
    """A change to any supporting passage invalidates the combined interpretation."""
    links = []
    for ref in case["sources"]:
        rows = documents.get(ref["url"], ())
        matches = [(pos, text) for pos, text in rows if digest(text) == ref["hash"]]
        if len(matches) != 1:
            return {"status": "unverified"}
        pos, text = matches[0]
        if ref["url"] == case["url"] and pos == case["position"]:
            return {"status": "unverified"}
        anchor = quote(" ".join(text.split()[:6]), safe="")
        links.append({"url": ref.get("transcript", ref["url"]) + "#:~:text=" + anchor, "position": pos,
                      "same_source": ref["url"] == case["url"], "title": ref["title"],
                      "finding": ref["finding"], "hash": ref["hash"]})
    if not links or all(link["same_source"] for link in links):
        return {"status": "unverified"}
    return {"status": "matched", "links": links, "scope": case["scope"], "limit": case["limit"]}


def supplement(token, expert, documents, read):
    index = case_index()
    query = """SELECT v.*,a.signature,a.result FROM versions v JOIN assessments a
               ON v.id=a.version AND v.revision=a.revision
               WHERE v.state='pending' AND v.channel='extraction' AND v.expert=?"""
    with store.session(token) as org:
        if org.role != "editor" or not org.require(expert)["catalog"]:
            raise PermissionError("Documentary editor required")
        pending = org.db.execute(query, (expert,)).fetchall()
    counts = dict(matched=0, unverified=0, obsolete=0, failed=0)
    if not pending:
        return counts
    pool = {url: rows for url, (_, rows) in documents.items()}
    catalog = learning.rules(expert)
    for row in pending:
        data, result = json.loads(row["payload"]), json.loads(row["result"])
        case = lookup(index, expert, data)
        if not case or result.get("correction", {}).get("status") != "withheld":
            continue
        if data["locator"] not in documents:
            continue
        with store.session(token) as org:
            org.require(expert)
            kind, _, _ = reviewer._prepare(org, row, documents, catalog)
        origin = [text for pos, text in pool[data["locator"]] if pos == data["position"]]
        if kind != "model" or len(origin) != 1 or digest(origin[0]) != case["origin_hash"]:
            finding = {"status": "unverified"}
        else:
            url = EXTERNAL[expert]
            if url not in pool:
                try:
                    pool[url] = external_rows(expert, read)
                except (OSError, HTTPException, ValueError):
                    pool[url] = []
                    counts["failed"] += 1
            finding = match(case, pool)
        with store.session(token) as org:
            org.require(expert)
            current = org.db.execute(query + " AND v.id=?", (expert, row["id"])).fetchone()
            if not current or dict(current) != dict(row) or learning.rules(expert) != catalog:
                counts["obsolete"] += 1
                continue
            result["supplement"] = dict(finding, case_hash=digest(case), checked=datetime.now(timezone.utc).isoformat(timespec="seconds"))
            org.db.execute("UPDATE assessments SET result=? WHERE version=? AND revision=?",
                           (json.dumps(result, ensure_ascii=False), row["id"], row["revision"]))
            counts[finding["status"]] += 1
    return counts
