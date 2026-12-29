"""Editorial models over source-backed edges. No mutations to the domain model."""

import json
import tomllib
from collections import defaultdict
from itertools import chain, combinations

from brainforge.references import _references
from brainforge.text import _tokens


def _key(text):
    return " ".join(text.casefold().split())


def compare_edges(left, right):
    """Compare explicit polarities only for the very same directed proposition."""
    if any(_key(left[k]) != _key(right[k]) for k in ("subject", "relation", "object")):
        return "unrelated"
    if left.get("polarity", True) == right.get("polarity", True):
        return "same_direction"
    a, b = left.get("conditions", {}), right.get("conditions", {})
    if not a or not b or a.keys() != b.keys():
        return "missing_context"
    if any(_key(a[k]) != _key(b[k]) for k in a):
        return "different_context"
    return "possible_contradiction"


def load_graph(directory, expert_id, notes, cases=None):
    path = directory / f"{expert_id}.graph.json"
    if not path.is_file():
        return None
    if not path.resolve().is_relative_to(directory):
        raise ValueError("Invalid graph path")
    data = json.loads(path.read_text(encoding="utf-8"))
    if cases is None:
        with (directory / f"{expert_id}.toml").open("rb") as stream:
            cases = tomllib.load(stream)["cases"]
    by_id = {case["id"]: case for case in cases}
    if set(data["models"]) != set(by_id) or len(by_id) != len(cases):
        raise ValueError("Model and case IDs must agree")
    edges = []
    for edge in data["edges"]:
        conditions = edge.get("conditions", {})
        if (not isinstance(conditions, dict) or type(edge.get("polarity", True)) is not bool
                or not all(isinstance(v, str) and v.strip() for v in
                           [edge.get(k) for k in ("subject", "relation", "object", "source")]
                           + list(conditions.keys()) + list(conditions.values()))):
            raise ValueError("Invalid concept relationship")
        if edge["source"] in notes:
            edges.append(edge)
    active = {edge["source"] for edge in edges}
    models = {}
    for key, model in data["models"].items():
        case = by_id[key]
        if case["sources"] and set(case["sources"]) <= active:
            models[key] = {**model, "sources": case["sources"], "terms": case["terms"],
                           "test": case["check"]}
    issues = []
    groups = defaultdict(list)
    for edge in edges:
        groups[tuple(_key(edge[k]) for k in ("subject", "relation", "object"))].append(edge)
    for a, b in chain.from_iterable(combinations(group, 2) for group in groups.values()):
        status = compare_edges(a, b)
        if status not in {"same_direction", "unrelated"}:
            issues.append({"status": status, "left": a, "right": b})
    return {"edges": edges, "models": models, "comparisons": issues,
            "unavailable": sorted(set(by_id) - set(models))}


def conflicts(graph, urls):
    return [pair for pair in graph["comparisons"]
            if pair["status"] in {"possible_contradiction", "missing_context"}
            and any(pair[side]["source"] in urls for side in ("left", "right"))]


def inspect_graph(catalog, expert_id, *, concept=None, depth=1, signed_only=False):
    directory = (catalog.root / "analysis").resolve()
    if expert_id not in catalog.experts or not directory.is_relative_to(catalog.root):
        raise ValueError("Unknown expert or invalid analysis directory")
    if not 1 <= depth <= 4:
        raise ValueError("Depth must be between 1 and 4")
    notes = _references(catalog, catalog.experts[expert_id], directory)
    if signed_only:
        notes = {k: v for k, v in notes.items() if v["kind"] == "signed_article"}
    graph = load_graph(directory, expert_id, notes)
    if graph is None:
        raise ValueError("No concept graph configured")
    edges = graph["edges"]
    nodes = {e[k] for e in edges for k in ("subject", "object")}
    if concept is not None:
        query = _tokens(concept)
        reached = {n for n in nodes if query and query <= _tokens(n)}
        selected = []
        for _ in range(depth):
            selected = [e for e in edges if {e["subject"], e["object"]} & reached]
            reached.update(e[k] for e in selected for k in ("subject", "object"))
        edges = selected
        nodes = reached
    urls = {edge["source"] for edge in edges}
    models = {k: v for k, v in graph["models"].items() if urls.intersection(v["sources"])}
    refs = urls.union(*(m["sources"] for m in models.values()))
    return {"expert": expert_id, "origin": "BrainForge editorial analysis",
            "concepts": sorted(nodes), "edges": edges, "models": models,
            "unavailable": graph["unavailable"],
            "comparisons": [p for p in graph["comparisons"] if p["left"] in edges],
            "evidence": {url: notes[url] for url in sorted(refs)}}


def audit(graph, model, chat):
    """Compare pairs sharing a model or concept. No automatic truth selection."""
    groups = [m["sources"] for m in graph["models"].values()]
    groups.extend([e["source"] for e in graph["edges"] if node in (e["subject"], e["object"])]
                  for node in graph["concepts"])
    pairs = sorted({p for group in groups for p in combinations(sorted(set(group)), 2)})
    findings = []
    options = ["compatible", "different_context", "missing_context", "possible_contradiction"]
    for a, b in pairs:
        data = {side: graph["evidence"][url]["summary"] for side, url in zip(("A", "B"), (a, b))}
        reply = chat(model, """Compara las dos síntesis. Usa possible_contradiction solo si afirman
cosas incompatibles sobre la misma variable, periodo, población y condiciones.
Distingue diferentes restricciones o periodos (different_context) y oposición sin alcance
claro (missing_context). Si pueden coexistir sin oposición, usa compatible.
Explica en español en una oración, sin añadir hechos ni elegir un ganador.""",
                     data, {"status": {"type": "string", "enum": options},
                            "explanation": {"type": "string"}})
        if (reply["status"] not in options or not isinstance(reply["explanation"], str)
                or not reply["explanation"].strip()):
            raise ValueError("Invalid comparison response")
        findings.append({**reply, "sources": [a, b]})
    return {"model": model, "pairs_checked": len(pairs), "findings": findings,
            "review_required": [f for f in findings if f["status"] in
                                {"possible_contradiction", "missing_context"}],
            "structured": graph["comparisons"], "unavailable": graph["unavailable"]}
