"""Local decision records. Only explicit human observations enter the scorecard."""

import json
import re
from collections import Counter
from datetime import datetime, timezone
from itertools import permutations
from pathlib import Path

from brainforge.consolidation import _writer
from brainforge.discovery import DEFAULT_MODEL, STRING, digest, save
from brainforge.semantic import local_chat

ROOT = Path(".brainforge/decisions")
RATINGS = ("helpful", "unhelpful", "inconclusive")
PROMPT = """Revisa esta decisión como auditor independiente. Responde en español.
Separa la propuesta de la acción registrada y de los resultados observados.
Usa las preguntas abiertas como hipótesis pendientes, nunca como hechos.
Propón una medición comparando la misma tarea con y sin el cambio.
Distingue la métrica técnica del efecto para el usuario. No atribuyas
opiniones a personas ni infieras causalidad a partir de una correlación.
Si hay observaciones, identifica límites de atribución. Sin observaciones,
no afirmes ningún resultado. No inventes cifras, enlaces ni opiniones.
Cada campo debe ser una frase concreta de hasta cuarenta palabras."""


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _validate(board):
    try:
        positions = board["positions"]
        reviews = board["reviews"]
        if (board["status"] not in ("reviewed", "partial") or not _text(board["objective"])
                or board["origin"] != "BrainForge simulation" or not _text(board["model"])
                or type(board.get("signed_only", False)) is not bool
                or not isinstance(board["withheld"], dict)
                or bool(board["withheld"]) != (board["status"] == "partial")
                or not isinstance(positions, dict) or not 2 <= len(positions) <= 5
                or set(positions).intersection(board["withheld"])
                or not all(_text(board["synthesis"][k]) for k in ("recommendation", "experiment"))
                or len(reviews) != len(positions) * (len(positions) - 1)
                or {(r["author"], r["target"]) for r in reviews} != set(permutations(positions, 2))
                or any(r["stance"] not in ("agree", "condition", "disagree", "uncertain")
                       or not _text(r["reason"]) for r in reviews)
                or board["open_issues"] != [r for r in reviews if r["stance"] != "agree"]):
            raise ValueError("Expected a complete reviewed deliberation")
        for key, row in positions.items():
            cases = row.get("cases", [])
            if (not isinstance(cases, list) or len(set(cases)) != len(cases)
                    or not all(re.fullmatch(r"[a-z0-9_-]+", k) for k in [key, *cases])
                    or not _text(row["proposal"]) or not _text(row["assumption"])
                    or not isinstance(row["evidence"], list) or not row["evidence"]):
                raise ValueError("Invalid participant")
            for item in row["evidence"]:
                if (not isinstance(item, dict) or not _text(item.get("summary") or item.get("quote"))
                        or not _text(item.get("url") or item.get("source"))
                        or (board.get("signed_only") and item.get("kind") != "signed_article")):
                    raise ValueError("Missing board evidence")
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("Malformed deliberation") from exc


def _path(key):
    if not re.fullmatch("[a-f0-9]{64}", key):
        raise ValueError("Invalid decision ID")
    path = ROOT / (key + ".json")
    if path.resolve() != path.absolute() or (ROOT / ".lock").is_symlink():
        raise ValueError("Invalid decision path")
    return path


def _now():
    return datetime.now(timezone.utc).isoformat()


def _store(path, state):
    save(path, {"revision": digest(state), "state": state})


def load(key):
    record = json.loads(_path(key).read_text(encoding="utf-8"))
    try:
        state = record["state"]
        if digest(state) != record["revision"] or digest(state["board"]) != key:
            raise ValueError("Decision integrity check failed")
    except (KeyError, TypeError) as exc:
        raise ValueError("Invalid decision record") from exc
    return state


def remember(board, category, *, imported=False):
    _validate(board)
    if not _text(category):
        raise ValueError("Decision category required")
    board = dict(board)
    supplied = board.pop("decision_id", None)
    key = digest(board)
    if supplied is not None and supplied != key:
        raise ValueError("Decision ID does not match board")
    path = _path(key)
    with _writer(ROOT):
        if path.exists():
            if load(key)["category"] != category:
                raise ValueError("Board already recorded under another category")
        else:
            _store(path, {"category": category, "board": board, "recorded": _now(),
                          "origin": "imported" if imported else "local_run", "events": []})
    return key


def _events(state, kind):
    return [e["data"] for e in state["events"] if e["kind"] == kind]


def _append(key, kind, data, revision=None):
    path = _path(key)
    with _writer(ROOT):
        state = load(key)
        prior = _events(state, kind)
        if prior and prior[-1] == data:
            return data
        if revision and revision != digest(state):
            raise ValueError("Decision changed during review, retry")
        if kind == "action" and _events(state, kind):
            raise ValueError("Action already recorded")
        if kind == "observation" and not _events(state, "action"):
            raise ValueError("Record the human action first")
        state["events"].append({"kind": kind, "at": _now(), "data": data})
        _store(path, state)
    return data


def action(key, description):
    if not _text(description):
        raise ValueError("Human action required")
    return _append(key, "action", {"description": description})


def observe(key, result, evidence, assessments=()):
    if not _text(result) or not _text(evidence):
        raise ValueError("Observation and evidence reference required")
    positions = load(key)["board"]["positions"]
    ratings = {}
    for item in assessments:
        ref, _, rating = item.partition("=")
        expert, _, case = ref.partition("/")
        if (rating not in RATINGS or ref in ratings or expert not in positions
                or case not in positions[expert].get("cases", [])):
            raise ValueError("Expected a participating expert/case=helpful|unhelpful|inconclusive")
        ratings[ref] = rating
    return _append(key, "observation", {"result": result, "evidence": evidence, "ratings": ratings})


def _review_input(state, model):
    board = state["board"]
    payload = {k: board[k] for k in ("objective", "synthesis", "open_issues")}
    payload["participants"] = {
        k: {"proposal": v["proposal"], "assumption": v["assumption"],
            "cases": v.get("cases", []),
            "evidence": [e.get("summary") or e["quote"] for e in v["evidence"]]}
        for k, v in board["positions"].items()
    }
    payload["actions"] = _events(state, "action")
    payload["observations"] = _events(state, "observation")
    return payload, digest([model, PROMPT, payload])


def review(key, *, model=DEFAULT_MODEL, chat=local_chat):
    state = load(key)
    board = state["board"]
    payload, fingerprint = _review_input(state, model)
    for prior in _events(state, "review"):
        if prior["input"] == fingerprint:
            return prior
    fields = {"measurement": STRING, "limitation": STRING}
    response = chat(model, PROMPT, payload, fields)
    if (not isinstance(response, dict) or set(response) != set(fields)
            or any(not _text(v) or len(v) > 500 or re.search(r"https?://|www\.", v, re.I)
                   for v in response.values())):
        raise ValueError("Invalid reviewer response")
    questions = {k: row["assumption"] for k, row in board["positions"].items()}
    return _append(key, "review", {"model": model, "input": fingerprint,
                                    "questions": questions, "advisory": True,
                                    "observations": len(payload["observations"]), **response},
                   digest(state))


def summary(*, model=DEFAULT_MODEL):
    decisions, ratings = [], {}
    for path in sorted(ROOT.glob("*.json")):
        state = load(path.stem)
        observations = _events(state, "observation")
        latest = {}
        for observation in observations:
            latest.update(observation["ratings"])
        category = state["category"]
        for ref, rating in latest.items():
            ratings.setdefault(category, {}).setdefault(ref, Counter())[rating] += 1
        _, fingerprint = _review_input(state, model)
        pending = not any(r["input"] == fingerprint for r in _events(state, "review"))
        decisions.append({"id": path.stem, "origin": state["origin"], "category": category,
                          "objective": state["board"]["objective"],
                          "action_recorded": bool(_events(state, "action")),
                          "observations": len(observations),
                          "review_pending": pending})
    return {"decisions": decisions, "latest_human_ratings": ratings}
