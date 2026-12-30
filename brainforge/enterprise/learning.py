"""Local, provisional decision rules from attributed passages. No raw article archive."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re

from brainforge.concepts import inspect_graph
from brainforge.discovery import DEFAULT_MODEL, STRING, INTEGER, digest
from brainforge.semantic import local_chat
from brainforge.speakers import _clean
from brainforge.text import _tokens
from . import store

STANFORD = "https://stvp.stanford.edu"
INTERVIEWS = {
    "bezos": "https://lexfridman.com/jeff-bezos-transcript/",
    "jensen": "https://lexfridman.com/jensen-huang-transcript/",
}
RELATIONS = ("new", "supports", "different_context", "possible_contradiction", "missing_context")
BLOCKED = RELATIONS[-2:]
EXTRACT = """Extrae una regla de decisión transferible respaldada por UN pasaje.
Devuelve su número en passage, una paráfrasis condicional en español con mecanismo y límite
en summary (máximo 40 palabras), seis términos distintivos en español separados por espacios
en terms y una pregunta para comprobar la regla en test. No inventes cifras, causas o citas.
Selecciona solo razonamiento general sobre estrategia, gestión, inversión o diseño tecnológico.
Omite medicina, predicciones, marketing, citas de terceros, anuncios y condiciones de acuerdos específicos.
No conviertas una posibilidad en certeza. Si no hay sustento usa passage=0 y cadenas vacías."""
CHECK = """Comprueba la paráfrasis solo contra el pasaje, sin usar conocimientos externos.
Marca grounded=false si no se desprende de él, añade causas o atribuye a otro hablante.
Clasifica el pasaje como decision_rule si enseña un método de gestión, estrategia o diseño
reutilizable con criterios concretos. Usa health para salud, announcement para acuerdos o
anuncios, product para descripciones de productos y other para generalizaciones sin criterio.
Compara con las reglas del catálogo. Usa new si no hay relación clara,
supports si coincide, different_context si hay condiciones distintas, possible_contradiction
si recomendaciones opuestas se aplican a la misma situación o missing_context si hay dudas.
Para una relación usa el formato tipo:clave de la lista permitida. No fuerces una coincidencia. Explica el contraste y los límites
en español en reason (máximo 35 palabras). No deduzcas cambios de opinión de una fecha."""


class Body(HTMLParser):
    def __init__(self, expert):
        super().__init__()
        self.container = "entry-content" if expert == "jensen" else "ArticlePage-articleBody"
        self.depth = 0
        self.capture = False
        self.parts = []
        self.rows = []

    def handle_starttag(self, tag, attrs):
        classes = (dict(attrs).get("class") or "").split()
        if tag == "div":
            if self.depth or self.container in classes:
                self.depth += 1
        if self.depth and not self.capture and (
                tag == "p" or (tag == "div" and "contentItem-role-text" in classes)):
            self.capture = (tag, self.depth)
            self.parts = []

    def handle_data(self, data):
        if self.capture and not self.cdata_elem:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if self.capture == (tag, self.depth):
            self.rows.append(" ".join("".join(self.parts).split()))
            self.capture = False
        if tag == "div" and self.depth:
            self.depth -= 1


def passages(expert, name, url, page):
    if url.startswith(STANFORD + "/av/"):
        body = re.search(r'class="[^"]*su-media-transcript[^"]*">(.*?)</div>', page, re.S)
        if not body or f"<i>{url}</i>" not in page:
            return []
        turns = [_clean(p) for p in re.findall(r"<p>(.*?)</p>", body[1], re.S)]
        rows = [(f"§{i+1}", " ".join(turns[i:i+4])) for i in range(0, len(turns), 4)]
    elif url == INTERVIEWS[expert]:
        rows = []
        for block in page.split('<div class="ts-segment">')[1:]:
            speaker = re.search(r'class="ts-name">([^<]*)</span>', block)
            content = re.search(r'class="ts-text">(.*?)</span>', block, re.S)
            stamp = re.search(r'\((\d\d:\d\d:\d\d)\)', block)
            if speaker and speaker[1].strip() == name and content and stamp:
                rows.append((stamp[1], _clean(content[1])))
    else:
        parser = Body(expert)
        parser.feed(page)
        rows = [(f"§{i}", row) for i, row in enumerate(parser.rows, 1)]
    return [(label, text) for label, text in rows if len(text) >= 90]


def rules(expert):
    graph = inspect_graph(store.Catalog(Path("brains") / expert), expert)
    return {key: model["principle"] for key, model in graph["models"].items()}


def propose(rows, catalog, chat):
    # Bound context and sample across the whole document, preserving source offsets.
    count = min(16, len(rows))
    sample = [rows[i * (len(rows) - 1) // max(1, count - 1)] for i in range(count)]
    texts = {i: row[1][:750] for i, row in enumerate(sample, 1)}
    item = chat(DEFAULT_MODEL, EXTRACT, texts, dict(passage=INTEGER, summary=STRING, terms=STRING, test=STRING))
    index = item.pop("passage")
    if type(index) is not int or not 0 <= index <= count:
        raise ValueError("Invalid passage")
    if not index:
        return None
    text = texts[index]
    choices = ["new", "missing_context"] + [
        f"{relation}:{key}" for relation in RELATIONS[1:-1] for key in catalog]
    check = chat(DEFAULT_MODEL, CHECK, dict(passage=text, proposal=item, catalog=catalog), {
        "grounded": {"type": "boolean"}, "category": {"type": "string", "enum": ["decision_rule", "health", "announcement", "product", "other"]},
        "relation": {"type": "string", "enum": choices}, "reason": STRING})
    if check.pop("grounded") is not True or check.pop("category") != "decision_rule":
        return None
    if check["relation"] not in choices:
        raise ValueError("Invalid relation")
    check["relation"], _, check["related"] = check["relation"].partition(":")
    return {**item, **check, "position": sample[index - 1][0], "anchor": " ".join(text.split()[:9]),
            "baseline": catalog.get(check["related"], "")}


def reading_digest(parent, rows, catalog):
    return digest([parent, rows, catalog, DEFAULT_MODEL, EXTRACT, CHECK])


def learn(token, expert, name, page, note, parent, chat=local_chat):
    url = note["locator"]
    rows = passages(expert, name, url, page)
    catalog = rules(expert)
    source = "rule-" + digest(url)[:24]
    fingerprint = reading_digest(parent, rows, catalog)
    def current_parent(org):
        return org.db.execute("SELECT 1 FROM versions WHERE id=? AND expert=? AND channel='discovery' "
                              "AND state IN ('approved','pending') AND revision=?",
                              (parent, expert, digest([org.org, expert, "web-" + digest(url)[:24], note]))).fetchone()

    with store.session(token) as org:
        org.require(expert)
        if not current_parent(org):
            return "obsolete"
        org.db.execute("CREATE TABLE IF NOT EXISTS readings (expert TEXT, source TEXT, fingerprint TEXT, "
                       "done INTEGER, PRIMARY KEY(expert,source))")
        org.db.execute("CREATE TABLE IF NOT EXISTS reading_catalogs (fingerprint TEXT PRIMARY KEY, catalog_hash TEXT)")
        org.db.execute("INSERT OR IGNORE INTO reading_catalogs VALUES (?,?)", (fingerprint, digest(catalog)))
        last = org.db.execute("SELECT * FROM readings WHERE expert=? AND source=?", (expert, source)).fetchone()
        if last and last["fingerprint"] == fingerprint and last["done"]:
            return "cached"
        org.db.execute("INSERT OR REPLACE INTO readings VALUES (?,?,?,0)", (expert, source, fingerprint))
        org.db.execute("UPDATE versions SET state='superseded' WHERE expert=? AND source=? "
                       "AND state IN ('pending','approved')", (expert, source))
        if not rows:
            return "unreadable"
    proposal = propose(rows, catalog, chat)
    with store.session(token) as org:
        org.require(expert)
        if not current_parent(org):
            return "obsolete"
        if not org.db.execute("UPDATE readings SET done=1 WHERE expert=? AND source=? AND fingerprint=? "
                              "AND done=0", (expert, source, fingerprint)).rowcount:
            return "cached"
        if not proposal:
            return "empty"
        data = dict(proposal, authorized=False, locator=url, parent=parent, fingerprint=fingerprint,
                    parent_revision=digest([org.org, expert, "web-" + digest(url)[:24], note]))
        org.stage(expert, source, data, channel="extraction")
        return "blocked" if data["relation"] in BLOCKED else "proposed"


def validate(source, data):
    fields = {"locator", "terms", "summary", "test", "reason", "anchor", "position",
              "parent_revision", "fingerprint", "relation"}
    if (not isinstance(data, dict) or set(data) != fields | {"parent", "authorized", "related", "baseline"}
            or type(data["parent"]) is not int or data["authorized"] is not False
            or any(not isinstance(data[k], str) or not 0 < len(data[k].strip()) <= 1000 for k in fields)
            or not all(isinstance(data[k], str) for k in ("related", "baseline"))
            or data["relation"] not in RELATIONS or not _tokens(data["terms"])
            or source != "rule-" + digest(data["locator"])[:24]):
        raise ValueError("Invalid extraction")


def catalog_current(org, expert, data):
    if not org.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='reading_catalogs'").fetchone():
        return False
    row = org.db.execute("SELECT catalog_hash FROM reading_catalogs WHERE fingerprint=?",
                         (data["fingerprint"],)).fetchone()
    return bool(row and row["catalog_hash"] == digest(rules(expert)))


def eligible(org, expert, source, data):
    if data["relation"] in BLOCKED or not catalog_current(org, expert, data):
        return False
    parent = org.db.execute("SELECT * FROM versions WHERE id=? AND expert=? AND revision=? "
                            "AND channel='discovery' AND state='approved'",
                            (data["parent"], expert, data["parent_revision"])).fetchone()
    if not parent:
        return False
    note = json.loads(parent["payload"])
    return (note["locator"] == data["locator"]
            and digest([org.org, expert, parent["source"], note]) == parent["revision"]
            and org.db.execute("SELECT 1 FROM readings WHERE expert=? AND source=? AND fingerprint=? AND done=1",
                               (expert, source, data["fingerprint"])).fetchone() is not None)
