"""Offline extraction of provisional decision patterns. No automatic promotion."""

import hashlib
import json
import os
import tempfile
from collections import Counter
from pathlib import Path

from brainforge.discovery_report import render
from brainforge.importers.youtube_importer import load_asset
from brainforge.semantic import local_chat

DEFAULT_MODEL = "qwen3.6:35b-a3b"
EXTRACT = """Find up to THREE distinct transferable mental models in these numbered English
caption windows. A model is a decision rule or causal mechanism, not a topic, forecast,
anecdote, personal trait or a question. Return a short Spanish principle (max 26 words)
stating when and why the rule works. Pick ONE integer window id where that principle is
clearly supported per item. Do not name or infer speakers. Skip ads, interviewer prompts
and unsupported claims. Empty list if none. Responde en español."""
STRING = {"type": "string"}
INTEGER = {"type": "integer"}


def array(fields):
    return {"type": "array", "items": {"type": "object", "properties": fields,
            "required": list(fields), "additionalProperties": False}}


def digest(value):
    data = json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        file = Path(tmp) / "result.json"
        file.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(file, path)


def cached(cache, stage, model, instruction, data, fields, chat):
    key = digest([model, instruction, data, fields])
    path = cache / stage / f"{key}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    response = chat(model, instruction, data, fields)
    save(path, response)
    return response


def corpus(root, *, allow_empty=False):
    rows = []
    for path in sorted((root / "assets/imports").glob("*-en-automatic/evidence.json")):
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError("Evidence outside workspace")
        info = load_asset(path.parent)
        text = path.with_name("transcript.md").read_text(encoding="utf-8").strip()
        index = json.loads(path.read_text(encoding="utf-8"))
        for i, (record, paragraph, ms) in enumerate(zip(
                index, text.split("\n\n"), info["starts_ms"], strict=True), 1):
            url = f"{info['url']}?t={ms // 1000}"
            if (record["statement"] != paragraph or record["source"] != url
                    or record["start_ms"] != str(ms)):
                raise ValueError(f"Inconsistent index in {path.parent.name}, paragraph {i}")
            rows.append(dict(video=info["id"], channel=info["channel"], url=url,
                             paragraph=i, text=paragraph, start_ms=ms))
    if not rows and not allow_empty:
        raise ValueError("No indexed automatic English captions")
    return rows


def batches(rows):
    batch = []
    size = 0
    for i, row in enumerate(rows):
        length = len(row["text"].encode())
        if length > 14000:
            raise ValueError("Caption window too large for model context")
        if batch and (row["video"] != rows[i-1]["video"] or size + length > 14000 or len(batch) >= 36):
            yield batch
            batch, size = [], 0
        batch.append({"id": i, "text": row["text"]})
        size += length
    if batch:
        yield batch


def extract(rows, cache, model=DEFAULT_MODEL, chat=local_chat, progress=None):
    groups = list(batches(rows))
    proposals = []
    for n, group in enumerate(groups, 1):
        fields = {"patterns": array({"id": INTEGER, "principle": STRING})}
        response = cached(cache, "windows", model, EXTRACT, group, fields, chat)
        allowed = {c["id"] for c in group}
        if any(type(p["id"]) is not int or p["id"] not in allowed for p in response["patterns"]):
            # A model may return relative ordinals. Never guess the intended window.
            fields = {"patterns": array({"id": {"type": "integer", "enum": sorted(allowed)},
                                          "principle": STRING})}
            response = cached(cache, "retry", model, EXTRACT, group, fields, chat)
        for item in response["patterns"]:
            if (type(item["id"]) is int and item["id"] in allowed
                    and isinstance(item["principle"], str) and item["principle"].strip()):
                proposals.append(item)
        if progress:
            progress(n, len(groups), len(proposals))
    return proposals


GROUP = """Agrupa propuestas por mecanismo de decisión compartido, no por tema.
Propón hasta cinco grupos distintos con evidencia convergente en al menos dos
videos. Prefiere tres o más. Cada grupo contiene un nombre breve y entre dos
y cinco índices i de propuestas de videos diferentes. No reutilices índices.
No inventes relaciones. Si no hay convergencia, devuelve grupos vacíos."""
MERGE = """Consolida las familias que expresan el mismo mecanismo, aunque cambie
el nombre. Conserva diferencias de contexto si cambian la decisión. Devuelve
listas de índices de familias, incluyendo las familias únicas como listas de un
elemento. Usa cada índice una sola vez. No generes texto."""
SYNTHESIZE = """Toma el tema solo como hipótesis y verifica los extractos de
transcripciones automáticas. Deduce en español una regla de decisión transferible:
qué hacer, bajo qué condición y por qué. Evita atribuirla a personas. Devuelve
un nombre concreto, principio, límite de aplicación y prueba medible que podría
refutarla. Límite y prueba son hipótesis de evaluación, no hechos. Máximo 35
palabras por campo. Usa únicamente los índices i de los extractos que respaldan
directamente el mismo principio. Excluye preguntas sin respuesta, anuncios,
coincidencias temáticas e inferencias débiles. Si hay menos de dos fuentes
válidas, devuelve una lista vacía. No incluyas citas textuales ni enlaces."""
CHECK = """Revisa la regla propuesta contra cada pasaje original. No asumas la
identidad del hablante. Conserva solo los índices i que respaldan el mecanismo
central de la regla, no los que simplemente mencionan el tema. Descarta exageraciones,
anuncios y preguntas. Si el contexto es insuficiente, omite el pasaje. Indica
por separado cualquier índice con evidencia que contradiga el principio bajo
las mismas condiciones. No exijas que la prueba editorial esté en la fuente."""


def valid_indices(values, allowed):
    if not isinstance(values, list) or any(type(v) is not int or v not in allowed for v in values):
        raise ValueError("Invalid evidence index returned by model")
    return list(dict.fromkeys(values))


def partition(proposals, rows):
    """Interleave videos so neighboring batches rarely dominate one comparison."""
    buckets = {}
    for proposal in proposals:
        row = rows[proposal["id"]]
        buckets.setdefault(row["video"], []).append(proposal)
    batch, size = [], 0
    for rank in range(max(map(len, buckets.values()), default=0)):
        for bucket in buckets.values():
            if rank >= len(bucket):
                continue
            proposal = bucket[rank]
            length = len(proposal["principle"].encode()) + 65
            if batch and (size + length > 13500 or len(batch) >= 65):
                yield batch
                batch, size = [], 0
            batch.append(proposal)
            size += length
    if batch:
        yield batch


def indices(size):
    return {"type": "array", "items": {"type": "integer", "enum": list(range(size))},
            "maxItems": size}


def families(proposals, rows, call):
    groups = []
    pages = list(partition(proposals, rows))
    if len(pages) > 1 and len(pages[-1]) < 15:
        tail = pages[-2] + pages[-1]
        pages[-2:] = [tail[:len(tail)//2], tail[len(tail)//2:]]
    for batch in pages:
        data = [{"i": i, "video": rows[p["id"]]["video"], "rule": p["principle"]}
                for i, p in enumerate(batch)]
        schema = array({"name": STRING, "ids": indices(len(batch))})
        result = call("groups", GROUP, data, {"groups": {**schema, "maxItems": 5}})
        for group in result["groups"]:
            ids = valid_indices(group["ids"], range(len(batch)))
            windows = list(dict.fromkeys(batch[i]["id"] for i in ids))
            if len({rows[i]["video"] for i in windows}) >= 2:
                groups.append({"name": group["name"], "windows": windows})
    if len(groups) < 2:
        return groups
    data = [{"i": i, "name": group["name"]} for i, group in enumerate(groups)]
    result = call("merge", MERGE, data,
                  {"clusters": {"type": "array", "items": indices(len(groups))}})
    seen, merged = set(), []
    for cluster in result["clusters"] + [[i] for i in range(len(groups))]:
        ids = [i for i in valid_indices(cluster, range(len(groups))) if i not in seen]
        if ids:
            seen.update(ids)
            windows = dict.fromkeys(w for i in ids for w in groups[i]["windows"])
            merged.append({"name": groups[ids[0]]["name"], "windows": list(windows)})
    return merged


def distinct_sources(windows, rows):
    """Do not count exact repeats, multiple uploads from one channel or adjacent windows twice."""
    channels, videos, texts = set(), set(), set()
    for w in windows:
        row = rows[w]
        channel = (row["channel"] or "").strip().casefold()
        signature = "".join(c for c in row["text"].casefold() if c.isalnum())
        if not channel or channel in channels or row["video"] in videos or signature in texts:
            continue
        channels.add(channel)
        videos.add(row["video"])
        texts.add(signature)
        yield w


def evaluate(family, rows, call):
    windows = list(distinct_sources(family["windows"], rows))[:10]
    if len(windows) < 2:
        return None
    samples = [{"i": i, "text": rows[w]["text"]} for i, w in enumerate(windows)]
    fields = {"name": STRING, "principle": STRING, "boundary": STRING, "test": STRING}
    hypothesis = call("synthesis", SYNTHESIZE, {"topic": family["name"], "passages": samples},
                      {**fields, "ids": indices(len(windows))})
    ids = valid_indices(hypothesis["ids"], range(len(windows)))
    if len(ids) < 2 or any(not isinstance(hypothesis[k], str) or not hypothesis[k].strip()
                           for k in fields):
        return None
    review = call("review", CHECK, {"rule": hypothesis["principle"], "passages": samples},
                  {"supports": indices(len(windows)), "opposes": indices(len(windows))})
    support = valid_indices(review["supports"], range(len(windows)))
    opposed = valid_indices(review["opposes"], range(len(windows)))
    kept = [i for i in ids if i in support and i not in opposed]
    if len(kept) < 2:
        return None

    def reference(i):
        row = rows[windows[i]]
        return {**{k: row[k] for k in ("url", "paragraph", "channel", "start_ms")},
                "speaker": "unverified", "text_sha256": hashlib.sha256(row["text"].encode()).hexdigest()}

    return {**{k: hypothesis[k].strip() for k in fields},
            "status": "conflict_review" if opposed else "needs_review",
            "evidence": [reference(i) for i in kept],
            "opposing": [reference(i) for i in opposed]}


def design_test(candidate, rows_by_url, call):
    """Keep the application experiment separate from historical evidence."""
    prompt = """Diseña en español un ensayo comparativo concreto para la hipótesis. Usa
el contexto de los pasajes sin atribuir el diseño a sus hablantes. Elige una sola
métrica observable, mantén constantes recursos y duración. En test indica qué
comparar y qué medir. En falsifier describe el resultado que DEBILITA el principio:
la intervención propuesta no supera al control, o empeora el resultado. Comprueba
la dirección de la métrica. En boundary indica una circunstancia concreta donde
la regla puede fallar. No inventes datos. Máximo 35 palabras por campo."""
    data = {"hypothesis": candidate["principle"],
            "context": [rows_by_url[e["url"]]["text"] for e in candidate["evidence"]]}
    fields = {k: STRING for k in ("boundary", "test", "falsifier")}
    result = call("experiment", prompt, data, fields)
    if any(not isinstance(result[k], str) or not result[k].strip() for k in fields):
        raise ValueError("Incomplete experiment design")
    candidate.update({k: result[k].strip() for k in fields})


def compare_catalog(candidates, models, call):
    """Suggest editorial neighbors without assuming that related means equivalent."""
    if not models:
        return
    prompt = """Compara mecanismos de decisión, no vocabulario. Para cada propuesta que
comparte un mecanismo con un modelo editorial, devuelve su índice i y la clave exacta
del modelo más cercano. Omite las propuestas sin correspondencia clara."""
    for start in range(0, len(candidates), 15):
        page = candidates[start:start + 15]
        data = {"models": {k: v["principle"] for k, v in models.items()},
                "proposals": [{"i": i, "rule": c["principle"]} for i, c in enumerate(page)]}
        response = call("comparison", prompt, data, {"matches": array({"i": INTEGER, "key": STRING})})
        for match in response["matches"]:
            i, key = match["i"], match["key"]
            if type(i) is int and 0 <= i < len(page) and key in models:
                page[i].setdefault("related", models[key]["name"])


def discover(root, model=DEFAULT_MODEL, chat=local_chat, progress=None, models=None):
    root = root.resolve()
    cache = root / "assets/imports/discovery"
    if not cache.resolve().is_relative_to(root):
        raise ValueError("Discovery output must stay inside the workspace")
    rows = corpus(root)
    proposals = extract(rows, cache, model, chat, progress)

    def call(stage, prompt, data, fields):
        return cached(cache, stage, model, prompt, data, fields, chat)

    groups = families(proposals, rows, call)
    candidates = []
    for group in groups:
        result = evaluate(group, rows, call)
        if result:
            candidates.append(result)
    candidates.sort(key=lambda c: -len(c["evidence"]))
    rows_by_url = {r["url"]: r for r in rows}
    for item in candidates:
        design_test(item, rows_by_url, call)
    compare_catalog(candidates, models, call)
    counts = Counter(row["video"] for row in rows)
    report = {"model": model, "windows_per_video": dict(counts),
              "corpus_sha256": digest(rows), "windows": len(rows),
              "videos": len({r["video"] for r in rows}), "batches": len(list(batches(rows))),
              "proposals": len(proposals), "families": len(groups), "candidates": candidates}
    save(cache / "proposals.json", [
        {"principle": p["principle"], "url": rows[p["id"]]["url"],
         "paragraph": rows[p["id"]]["paragraph"]} for p in proposals
    ])
    render(cache / "report.html", report, rows)
    save(cache / "report.json", report)
    return report
