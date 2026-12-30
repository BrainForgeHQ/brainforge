"""Discover public, attributed references. Never send organization data to publishers."""
from html.parser import HTMLParser
import re
from pathlib import Path
from urllib.request import build_opener, HTTPRedirectHandler, Request
from urllib.error import HTTPError
from http.client import HTTPException

from brainforge.discovery import digest
from . import store, learning

INDEX = {
    "jensen": "https://blogs.nvidia.com/blog/author/jen-hsun-huang/",
    "bezos": "https://www.aboutamazon.com/sitemap.xml",
}
NAMES = {"jensen": "Jensen Huang", "bezos": "Jeff Bezos"}
TOPICS = {
    "infrastructure": "infraestructura", "compute": "cómputo", "ai": "IA",
    "factory": "fábricas", "energy": "energía", "invest": "inversión",
    "supply": "suministro", "customer": "clientes", "employee": "empleados",
    "shareholder": "accionistas", "safety": "seguridad", "model": "modelos",
    "data": "datos", "developer": "desarrollo", "accelerat": "aceleración",
    "research": "investigación", "covid": "pandemia", "simulation": "simulación",
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url):
    request = Request(url, headers={"User-Agent": "BrainForge/0.1 (public source discovery)"})
    with build_opener(NoRedirect).open(request, timeout=12) as response:
        raw = response.read(4_000_001)
        if len(raw) > 4_000_000:
            raise ValueError("Oversized document")
        return raw.decode("utf-8")


class Metadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = {}

    def handle_starttag(self, tag, attrs):
        if tag == "link" and dict(attrs).get("rel") == "canonical":
            self.fields["canonical"] = dict(attrs).get("href") or ""
        if tag == "meta":
            a = dict(attrs)
            key = a.get("property") or a.get("name")
            if key in ("author", "og:title", "og:description", "og:url", "article:published_time"):
                self.fields[key] = " ".join((a.get("content") or "").split())


def links(expert, page):
    if expert == "jensen":
        urls = re.findall(r'href=["\x27](https://blogs\.nvidia\.com/blog/[a-z0-9-]+/)["\x27]', page)
    else:
        urls = re.findall(r'<loc>(https://www\.aboutamazon\.com/news/[a-z0-9-]+/'
                          r'(?:[a-z0-9-]*jeff-bezos[a-z0-9-]*|20(?:0\d|1\d|20)-letter-to-shareholders))</loc>', page)
    if not urls:
        raise ValueError("Unrecognized publisher index")
    catalog = Path("brains") / expert / "assets/research"
    known = "\n".join(p.read_text() for p in catalog.glob("*") if p.suffix in (".md", ".txt"))
    known_urls = {s.rstrip("/") for s in re.findall(r"https://[a-z0-9./_-]+", known)}
    return [url for url in dict.fromkeys(urls) if url.rstrip("/") not in known_urls]


def reference(expert, url, page):
    parser = Metadata()
    parser.feed(page)
    fields = parser.fields
    if url == learning.INTERVIEWS[expert]:
        if fields.get("canonical") != url or not learning.passages(expert, NAMES[expert], url, page):
            return None
        return dict(locator=url, terms="entrevista podcast " + NAMES[expert],
                    summary="Entrevista de Lex Fridman · " + NAMES[expert], authorized=False)
    if fields.get("author") != NAMES[expert] or (fields.get("canonical") or fields.get("og:url", "")).rstrip("/") != url.rstrip("/"):
        return None
    title = fields.get("og:title", "")
    if not title:
        return None
    description = fields.get("og:description", "")
    words = (title + " " + description).lower()
    topics = [label for k, label in TOPICS.items() if re.search(r"\b" + k + (r"\b" if k == "ai" else ""), words)]
    summary = "Referencia · " + title
    if topics:
        summary += " — " + ", ".join(topics)
    date = fields.get("article:published_time", "")[:10]
    if re.fullmatch(r"\d{4}-\d\d-\d\d", date):
        summary += " (" + date + ")"
    return dict(locator=url, terms=" ".join([title, *topics]), summary=summary, authorized=False)


def lecture(url, page, read):
    parser = Metadata()
    parser.feed(page)
    title = parser.fields.get("og:title")
    people = set(re.findall(r'href="(/people/[^"]+)"', page))
    link = re.search(r'href="(/node/[0-9]+/printable/print)"[^>]*>Read Transcript</a>', page)
    if (parser.fields.get("canonical") != url or not title or not link
            or people != {"/people/jensen-huang"}):
        return None, ""
    transcript = read(learning.STANFORD + link[1])
    if not learning.passages("jensen", NAMES["jensen"], url, transcript):
        return None, ""
    return dict(locator=url, terms="Stanford conferencia " + title, authorized=False,
                summary="Stanford · " + title), transcript


def discover(credential, read=fetch, *, extract=False):
    token = credential.read_text().strip()
    with store.session(token) as org:
        if org.role != "editor":
            raise PermissionError("Use a dedicated editor")
        experts = [row["id"] for row in org.experts() if row["catalog"] in INDEX]
    report = {}
    for expert in experts:
        counts = report[expert] = dict(pending=0, unchanged=0, skipped=0, failed=0)
        try:
            urls = links(expert, read(INDEX[expert]))
        except (OSError, ValueError, HTTPException):
            counts["failed"] += 1
            urls = []
        with store.session(token) as org:
            org.require(expert)
            org.db.execute("CREATE TABLE IF NOT EXISTS crawl (expert TEXT PRIMARY KEY, cursor INTEGER)")
            cursor = org.db.execute("SELECT cursor FROM crawl WHERE expert=?", (expert,)).fetchone()
            offset = cursor[0] % len(urls) if cursor and urls else 0
            org.db.execute("INSERT OR REPLACE INTO crawl VALUES (?,?)",
                           (expert, offset + 20 if len(urls) > 20 else 0))
        selected = (urls[offset:] + urls[:offset])[:20]
        if extract:
            selected.insert(0, learning.INTERVIEWS[expert])
            if expert == "jensen":
                try:
                    profile = read(learning.STANFORD + "/people/jensen-huang")
                    clips = re.findall(r'href="(/av/[a-z0-9-]+)"', profile)
                    if not clips:
                        raise ValueError("Unknown Stanford layout")
                    selected.extend(learning.STANFORD + clip for clip in list(dict.fromkeys(clips))[:4])
                except (OSError, ValueError, HTTPException):
                    counts["failed"] += 1
        documents = {}
        attempted = set()
        limited = set()
        for url in selected:
            host = url.split("/")[2]
            if host in limited:
                continue
            attempted.add(url)
            try:
                page = read(url)
                if url.startswith(learning.STANFORD + "/av/"):
                    note, page = lecture(url, page, read)
                else:
                    note = reference(expert, url, page)
                if not note:
                    if extract:
                        with store.session(token) as org:
                            org.require(expert)
                            code = digest(url)[:24]
                            if org.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='readings'").fetchone():
                                org.db.execute("DELETE FROM readings WHERE expert=? AND source=?", (expert, "rule-" + code))
                                org._withdraw_rules(expert, "web-" + code)
                    counts["skipped"] += 1
                    continue
                with store.session(token) as org:
                    source = "web-" + digest(url)[:24]
                    result = org.stage(expert, source, note, channel="discovery")
                    counts[result["status"]] += 1
                if extract:
                    documents[url] = (note, learning.passages(expert, NAMES[expert], url, page))
                    with store.session(token) as org:
                        parent = org.db.execute("SELECT state FROM versions WHERE id=?", (result["id"],)).fetchone()
                    if parent["state"] in ("approved", "pending"):
                        outcome = learning.learn(token, expert, NAMES[expert], page, note, result["id"])
                        counts[outcome] = counts.get(outcome, 0) + 1
            except HTTPError as error:
                counts["failed"] += 1
                if error.code in (403, 429):
                    limited.add(host)
            except (OSError, ValueError, HTTPException):
                counts["failed"] += 1
        if extract:
            from .reviewer import review
            counts["review"] = review(token, expert, documents, attempted=attempted)
            from .correction import correct
            counts["correction"] = correct(token, expert, documents)
            from .evidence import supplement
            counts["supplement"] = supplement(token, expert, documents, read)
            counts["failed"] += sum(counts[step]["failed"] for step in ("review", "correction", "supplement"))
    return report
