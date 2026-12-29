"""Reconcile source-local proposals with existing principles without promoting them."""

from collections import defaultdict
from contextlib import contextmanager
from hashlib import sha256
import json

from brainforge.concepts import inspect_graph
from brainforge.discovery import DEFAULT_MODEL, EXTRACT, array, cached, corpus, digest, extract, save
from brainforge.semantic import local_chat


VERSION = 2


CLASSIFY = """Compara cada pasaje en inglés con las reglas editoriales y experimentales.
Usa solo lo dicho en el pasaje, sin atribuirlo a una persona. Devuelve como máximo
una relación por pasaje, la más directa. supports exige evidencia del mecanismo;
qualifies exige una condición concreta que acota la regla; challenges exige una
afirmación incompatible bajo las MISMAS condiciones. Omite coincidencias de tema,
preguntas, publicidad, ambigüedades y casos sin evidencia directa. No es obligatorio
encontrar relaciones. Devuelve el índice i del pasaje y la clave exacta de la regla."""
VERIFY = """Verifica cada par de regla y pasaje. El pasaje debe respaldar directamente
la relación propuesta. Rechaza coincidencias de tema, comparaciones sin contexto,
preguntas o inferencias que van más allá del texto. supports indica respaldo del
mecanismo, qualifies un límite concreto, challenges solo oposición en condiciones
equivalentes. Devuelve solo los índices i de los pares válidos."""
RELATIONS = ["supports", "qualifies", "challenges"]


def _enum(values):
    return {"type": "string", "enum": list(values)}


def _indices(n):
    return {"type": "integer", "enum": list(range(n))}


def classify(rows, positions, rules, call):
    """Use two separate model calls. Neither can supply a URL or change the rule."""
    if not rules:
        return []
    links = []
    for start in range(0, len(positions), 12):
        chunk = positions[start:start + 12]
        cards = [{"i": i, "text": rows[p]["text"]} for i, p in enumerate(chunk)]
        fields = {"i": _indices(len(cards)), "rule": _enum(rules), "relation": _enum(RELATIONS)}
        reply = call("links", CLASSIFY, {"rules": rules, "passages": cards},
                     {"links": {**array(fields), "maxItems": len(cards)}})
        pairs = []
        for link in reply["links"]:
            i, key, relation = link["i"], link["rule"], link["relation"]
            if (type(i) is not int or not 0 <= i < len(cards)
                    or key not in rules or relation not in RELATIONS):
                raise ValueError("Invalid proposed evidence link")
            if (i, key, relation) not in pairs:
                pairs.append((i, key, relation))
        if not pairs:
            continue
        check = [{"i": j, "passage": cards[i]["text"], "rule": rules[k], "relation": rel}
                 for j, (i, k, rel) in enumerate(pairs)]
        reply = call("check", VERIFY, check,
                     {"accepted": {"type": "array", "items": _indices(len(pairs)),
                                   "maxItems": len(pairs)}})
        for j in reply["accepted"]:
            if type(j) is not int or not 0 <= j < len(pairs):
                raise ValueError("Invalid review index")
            i, key, relation = pairs[j]
            edge = {"position": chunk[i], "rule": key, "relation": relation}
            if edge not in links:
                links.append(edge)
    return links


BLIND = """Actúa como revisor escéptico. Clasifica cada pasaje de forma independiente
contra la REGLA EXACTA indicada. Lee solo la evidencia explícita del pasaje en inglés.
Escoge unrelated si comparten palabras, tema o industria pero NO el mecanismo exacto.
Por defecto usa unrelated. Una anécdota sin vínculo explícito con la regla no basta.
supports requiere que el pasaje describa claramente el mismo mecanismo y su efecto;
qualifies exige una condición que limita su aplicabilidad. challenges exige el efecto
opuesto bajo las mismas condiciones, no solo una excepción ni una advertencia.
Para justificar tu decisión devuelve un fragmento textual continuo en inglés
de 6 a 18 palabras exactas que la sustente, o vacío si es unrelated.
IMPORTANT: 'anchor' MUST be a verbatim CONTIGUOUS English substring copied
from the text field, not a classification label. Keep original punctuation.
Example text: We measure power consumption before we buy extra servers.
Example output: {"verdict":"supports","anchor":"measure power consumption before we buy extra servers"}
For unrelated use {"verdict":"unrelated","anchor":""}."""


def crosscheck(rows, links, rules, call):
    kept = []
    for offset in range(0, len(links), 8):
        group = links[offset:offset + 8]
        data, fields = {}, {}
        for i, edge in enumerate(group):
            key = str(i)
            data[key] = {"rule": rules[edge["rule"]], "text": rows[edge["position"]]["text"]}
            fields[key] = {"type": "object", "properties": {
                "verdict": _enum(["unrelated", *RELATIONS]), "anchor": {"type": "string"}},
                "required": ["verdict", "anchor"], "additionalProperties": False}
        answers = call("blind", BLIND, data, fields)
        for i, edge in enumerate(group):
            answer = answers[str(i)]
            anchor = answer["anchor"].strip()
            text = data[str(i)]["text"]
            if (answer["verdict"] == edge["relation"] and 6 <= len(anchor.split()) <= 18
                    and text.count(anchor) == 1):
                start = text.index(anchor)
                kept.append({**edge, "anchor_start": start, "anchor_end": start + len(anchor)})
    return kept


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def inventory(catalog, expert, discovery):
    models = inspect_graph(catalog, expert)["models"]
    rules = {key: {"name": m["name"], "principle": m["principle"],
                   "origin": "editorial", "sources": m["sources"]} for key, m in models.items()}
    report = discovery / "report.json"
    if report.exists():
        for candidate in read(report)["candidates"]:
            key = "candidate-" + digest(candidate["principle"])[:12]
            rules[key] = {"name": candidate["name"], "principle": candidate["principle"],
                          "origin": "candidate", "sources": [e["url"] for e in candidate["evidence"]],
                          "anchors": candidate["evidence"], "status": candidate["status"]}
    return rules


def initial_proposals(discovery, rows, model):
    """Only reuse legacy global IDs if the exact first-pass corpus still matches."""
    report = discovery / "report.json"
    if not report.exists():
        return {}
    previous = read(report)
    if previous["corpus_sha256"] != digest(rows) or previous["model"] != model:
        return {}
    def offline(*args):
        raise FileNotFoundError("Legacy cache incomplete")
    try:
        items = extract(rows, discovery, model, offline)
    except FileNotFoundError:
        return {}
    if len(items) != previous["proposals"]:
        return {}
    by_video = {row["video"]: [] for row in rows}
    for p in items:
        r = rows[p["id"]]
        by_video[r["video"]].append({"id": r["paragraph"] - 1, "principle": p["principle"]})
    return by_video


def _reference(row):
    return {"url": row["url"], "channel": row["channel"], "paragraph": row["paragraph"],
            "speaker": "unverified", "start_ms": row["start_ms"],
            "text_sha256": sha256(row["text"].encode()).hexdigest()}


def summarize(rules, videos, rows):
    refs = {row["url"]: _reference(row) for row in rows}
    result = {}
    for key, rule in rules.items():
        missing = [a["url"] for a in rule.get("anchors", [])
                   if refs.get(a["url"], {}).get("text_sha256") != a["text_sha256"]]
        result[key] = {**rule, "missing_anchors": missing, "matches": [],
                       "review": "source_changed" if missing else "pending"}
    for video, state in videos.items():
        for link in state["links"]:
            item = result[link["rule"]]
            ref = refs[state["urls"][link["position"]]]
            item["matches"].append({**ref, "video": video, "relation": link["relation"],
                                    "anchor_start": link["anchor_start"], "anchor_end": link["anchor_end"],
                                    "original_reference": ref["url"] in item["sources"]})
    for item in result.values():
        if any(m["relation"] == "challenges" for m in item["matches"]):
            item["review"] = "conflict_review"
        # Multiple windows from a single video cannot count as new corroborating videos.
        origins = {url.split("?t=")[0] for url in item["sources"]}
        item["additional_support_videos"] = sorted({
            m["video"] for m in item["matches"] if m["relation"] == "supports"
            and m["url"].split("?t=")[0] not in origins
        })
    return result


def link_changes(before, after):
    def index(models):
        return {(key, m["url"], m["relation"], m["text_sha256"]): {"rule": key, **m}
                for key, rule in models.items() for m in rule["matches"]}
    old, new = index(before), index(after)
    return {"added": [new[k] for k in sorted(new.keys() - old.keys())],
            "retired": [old[k] for k in sorted(old.keys() - new.keys())]}


def _changes(before, after):
    return {"added": sorted(after.keys() - before.keys()),
            "removed": sorted(before.keys() - after.keys()),
            "changed": sorted(k for k in before.keys() & after.keys() if before[k] != after[k])}


@contextmanager
def _writer(directory):
    import fcntl

    directory.mkdir(parents=True, exist_ok=True)
    with (directory / ".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("Another consolidation is active") from exc
        yield


def current(directory):
    path = directory / "current.json"
    if not path.is_file():
        return {}
    snapshot = read(path)
    if digest(snapshot["state"]) != snapshot["revision"]:
        raise ValueError("Consolidation snapshot integrity check failed")
    return snapshot


def consolidate(catalog, expert, *, model=DEFAULT_MODEL, chat=local_chat):
    """Publish only complete generations, preserving the last good snapshot on failure."""
    if expert not in catalog.experts:
        raise ValueError("Unknown expert")
    imports = catalog.root / "assets/imports"
    base = imports / "consolidation"
    directory = base / expert
    for folder in (base / "cache", directory, imports / "discovery"):
        if not folder.resolve().is_relative_to(catalog.root):
            raise ValueError("Invalid consolidation directory")
    with _writer(directory):
        previous = current(directory)
        prior = previous.get("state", {})
        for bundle in imports.glob("*-en-automatic"):
            if bundle.is_dir() and not (bundle / "evidence.json").is_file():
                raise ValueError(f"Incomplete import bundle: {bundle.name}")
        rows = corpus(catalog.root, allow_empty=bool(previous))
        discovery = imports / "discovery"
        models = inventory(catalog, expert, discovery)
        rules = {k: v["principle"] for k, v in models.items()}
        sources = defaultdict(list)
        for row in rows:
            sources[row["video"]].append(row)
        fingerprints = {v: digest(group) for v, group in sources.items()}
        changes = _changes(prior.get("fingerprints", {}), fingerprints)
        seeds = {}
        if changes["added"] or changes["changed"]:
            matching = initial_proposals(discovery, rows, model)
            seeds = {k: matching[k] for k in changes["added"] + changes["changed"] if k in matching}
        cache = base / "cache"
        calls = 0

        def counted(*args):
            nonlocal calls
            calls += 1
            return chat(*args)

        def call(stage, prompt, data, fields):
            return cached(cache, stage, model, prompt, data, fields, counted)

        extractor = digest([model, EXTRACT])
        settings = digest([extractor, rules, CLASSIFY, VERIFY, BLIND, VERSION])
        videos = {}
        reused = []
        for video, group in sources.items():
            old = prior.get("videos", {}).get(video)
            same = old and fingerprints[video] == prior["fingerprints"][video]
            if same and prior["settings"] == settings:
                videos[video] = old
                reused.append(video)
                continue
            if same and prior.get("extractor") == extractor:
                proposals = old["proposals"]
            elif video in seeds:
                proposals = seeds[video]
            else:
                proposals = extract(group, cache, model, counted)
            positions = sorted({p["id"] for p in proposals})
            links = classify(group, positions, rules, call)
            screened = crosscheck(group, links, rules, call)
            videos[video] = {"urls": [r["url"] for r in group],
                             "proposals": proposals, "links": screened, "excluded": len(links) - len(screened)}

        models_now = summarize(models, videos, rows)
        changes_models = _changes(prior.get("models", {}), models_now)
        delta = link_changes(prior.get("models", {}), models_now)
        unchanged = (prior.get("settings") == settings and not any(changes.values())
                     and not any(changes_models.values()))
        if unchanged:
            revision = previous["revision"]
        else:
            if (digest(corpus(catalog.root, allow_empty=True)) != digest(rows)
                    or inventory(catalog, expert, discovery) != models):
                raise ValueError("Source data changed during consolidation. Run again.")
            state = {"parent": previous.get("revision"), "expert": expert, "model": model,
                     "settings": settings, "extractor": extractor, "fingerprints": fingerprints,
                     "videos": videos, "link_changes": delta,
                     "models": models_now, "source_changes": changes, "model_changes": changes_models}
            revision = digest(state)
            snapshot = {"revision": revision, "state": state}
            save(directory / "history" / f"{revision}.json", snapshot)
            report = directory / "history" / f"{revision}.md"
            report.write_text(review_document(state, revision), encoding="utf-8")
            save(directory / "current.json", snapshot)
        return {"revision": revision, "status": "unchanged" if unchanged else "updated",
                "sources": len(sources), "windows": len(rows), "changes": changes,
                "reused": len(reused), "seeded": len(seeds), "model_calls": calls,
                "proposals": sum(len(v["proposals"]) for v in videos.values()),
                "links": sum(len(v["links"]) for v in videos.values()),
                "excluded_by_crosscheck": sum(v["excluded"] for v in videos.values()),
                "models": changes_models,
                "link_changes": {key: len(values) for key, values in delta.items()},
                "report": str(directory / "history" / f"{revision}.md"),
                "snapshot": str(directory / "current.json")}


def review_document(state, revision):
    """Human-readable companion to this exact revision, without transcript text."""
    import re

    def plain(value):
        return re.sub(r"[^\w .,¿?¡!áéíóú-]", "", value).strip()

    names = {"supports": "Respaldo posible", "qualifies": "Matiz", "challenges": "Posible conflicto"}
    videos = state["videos"].values()
    lines = ["# Consolidación de conocimiento", "",
             f"Revisión `{revision[:12]}` · {len(videos)} videos · "
             f"{sum(len(v['urls']) for v in videos)} fragmentos", "",
             "Las relaciones son sugerencias del modelo local pendientes de revisión. "
             "No se ha confirmado la identidad de los hablantes. Las ventanas de un mismo "
             "video pueden solaparse y varios canales pueden publicar la misma conversación.", "",
             "| Modelo | Origen | Respaldos | Matices | Conflictos |",
             "|---|---|---:|---:|---:|"]
    details = []
    for rule in state["models"].values():
        title = plain(rule["name"])
        counts = [sum(m["relation"] == rel for m in rule["matches"]) for rel in RELATIONS]
        origin = "Editorial" if rule["origin"] == "editorial" else "Candidato"
        lines.append(f"| {title} | {origin} | {counts[0]} | {counts[1]} | {counts[2]} |")
        details.extend(["", f"## {title}", "", plain(rule["principle"]), ""])
        if rule["missing_anchors"]:
            details.append("**Revisar la fuente original. El pasaje cambió o ya no está disponible.**")
        if not rule["matches"]:
            details.append("Sin coincidencias en esta revisión.")
        for match in sorted(rule["matches"], key=lambda m: m["relation"]):
            seconds = match["start_ms"] // 1000
            label = f"{plain(match['channel'])} · {seconds//60}:{seconds%60:02d}"
            suffix = " · Referencia original" if match["original_reference"] else ""
            details.append(f"- {names[match['relation']]} · [{label}]({match['url']}){suffix}")
    return "\n".join(lines + details) + "\n"
