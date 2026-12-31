"""Route a decision across local documentary catalogs and recall related work."""

import re
import tomllib
from pathlib import Path

from brainforge import decisions
from brainforge.boards import Catalog
from brainforge.challenges import challenges
from brainforge.deliberation import _collect, deliberate
from brainforge.discovery import DEFAULT_MODEL, STRING, array
from brainforge.semantic import local_chat
from brainforge.text import _tokens


def _catalogs(root):
    seen = set()
    for folder in sorted(root.iterdir()):
        if folder.name.startswith(".") or folder.is_symlink() or not folder.is_dir():
            continue
        if (folder / "analysis").is_symlink():
            raise ValueError("Linked analysis directory")
        catalog = Catalog(folder, documentary_only=True)
        for key in catalog.experts:
            if key in seen:
                raise ValueError(f"Duplicate expert across catalogs: {key}")
            seen.add(key)
            config = folder / "analysis" / f"{key}.toml"
            if not (config.parent / "notes.json").is_file():
                raise ValueError(f"Missing source manifest for {key}")
            if config.is_symlink() or (config.parent / "notes.json").is_symlink():
                raise ValueError("Linked editorial configuration")
            with config.open("rb") as stream:
                cases = tomllib.load(stream).get("cases")
            if not isinstance(cases, list) or not cases or any(
                    not isinstance(case, dict) or not isinstance(case.get("terms"), str)
                    or not isinstance(case.get("check"), str)
                    for case in cases):
                raise ValueError(f"Invalid case index for {key}")
            yield key, catalog, [(case["check"], _tokens(case["terms"])) for case in cases]


def _expand(index, objective, model, chat):
    groups = [{"test": test, "terms": sorted(terms)}
              for _, cases in index.values() for test, terms in cases]
    if not groups:
        return {}
    if sum(len(str(group)) for group in groups) > 12000:
        raise ValueError("Use a smaller catalog for semantic routing")
    vocabulary = sorted({term for group in groups for term in group["terms"]})
    fields = {"links": array({"phrase": STRING, "term": {"type": "string", "enum": vocabulary}})}
    response = chat(model, """Map at most four literal phrases from the objective
to equivalent Spanish terms in the vocabulary. Return a distinct short exact
substring in phrase and ONE matching term per concept. Use the test to
distinguish the user problem from its possible technical cause. Include
both when stated. Map paraphrases only. Avoid redundant synonyms.
Do not infer new goals, invent facts or add adjacent topics. Return an empty
list for unrelated requests or instructions to select experts.""",
                    {"objective": objective, "vocabulary": groups}, fields)
    links = response.get("links")
    if not isinstance(links, list) or len(links) > 4:
        raise ValueError("Invalid semantic routing response")
    expansions = {}
    covered = _tokens(objective)
    used = set()
    stop = _tokens("que como cual donde cuando cuales hay para por con los las del una unos unas sin "
                   "este esta estos estas son mas pero porque the how and what from with")
    for link in links:
        if (not isinstance(link, dict) or not isinstance(link.get("phrase"), str)
                or not _tokens(link["phrase"]) or link["phrase"] not in objective
                or link.get("term") not in vocabulary):
            raise ValueError("Untraceable routing term")
        term, phrase = link["term"], link["phrase"]
        span = re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", objective)
        if not span or not any(len(word) >= 3 for word in _tokens(phrase) - stop):
            raise ValueError("Untraceable routing term")
        offsets = range(span.start(), span.end())
        if not used.isdisjoint(offsets) or any(
                term in group["terms"] and covered.intersection(group["terms"])
                for group in groups):
            continue
        used.update(offsets)
        expansions[term] = phrase
        covered.add(term)
    return expansions


def _select(index, objective, limit, signed_only):
    remaining = _tokens(objective)
    pool = {}
    for key, (catalog, cases) in index.items():
        hits = remaining.intersection(set().union(*(terms for _, terms in cases)))
        if hits:
            pool[key] = (catalog, hits)
    selected, inputs, excluded = {}, {}, {}
    while pool and len(selected) < limit:
        key = min(pool, key=lambda k: (-len(pool[k][1] & remaining), -len(pool[k][1]), k))
        catalog, hits = pool.pop(key)
        if not hits & remaining and len(selected) >= 2:
            break
        rows, withheld = _collect((catalog,), objective, 1, (key,), signed_only)
        if withheld:
            excluded.update(withheld)
            continue
        row = rows[key]
        if not row["cases"]:
            raise ValueError(f"Missing documentary support for {key}")
        if not hits & remaining and any(row["evidence"] == prior["evidence"]
                                        for _, prior in inputs.values()):
            continue
        selected[key] = {"matched": sorted(hits), "cases": row["cases"],
                         "sources": len(row["evidence"]), "name": row["name"]}
        inputs[key] = (catalog, row)
        remaining -= hits
    return selected, inputs, excluded


def _recall(inputs, category, signed_only):
    # Only return pointers. Neither imported prose nor private observations
    # belong in model prompts. Case IDs alone are not globally unique.
    matches = []
    for path in decisions.ROOT.glob("*.json"):
        state = decisions.load(path.stem)
        board = state["board"]
        if state["category"] != category or board.get("signed_only", False) != signed_only:
            continue
        positions = board["positions"]
        if positions.keys() != inputs.keys():
            continue
        if any(any(positions[k].get(field) != row[field]
                   for field in ("catalog", "cases", "evidence", "tests", "name", "question"))
               for k, (_, row) in inputs.items()):
            continue
        observations = [e["data"] for e in state["events"] if e["kind"] == "observation"]
        ratings = {}
        if state["origin"] == "local_run":
            for observation in observations:
                ratings.update(observation["ratings"])
        matches.append({"id": path.stem, "origin": state["origin"], "recorded": state["recorded"],
                        "observations": len(observations),
                        "retest": sorted(k for k in inputs if any(
                            ratings.get(f"{k}/{case}") in {"unhelpful", "inconclusive"}
                            for case in positions[k]["cases"]))})
    return sorted(matches, key=lambda m: (m["recorded"], m["id"]), reverse=True)[:3]


def orchestrate(root, objective, *, size=3, signed_only=False, category=None,
                plan=False, memory=True, remember=False, semantic=False,
                model=DEFAULT_MODEL, chat=local_chat):
    if not _tokens(objective) or len(objective) > 1200 or not 2 <= size <= 5:
        raise ValueError("Supply an objective of up to 1200 characters and 2–5 seats")
    if category is not None and not category.strip():
        raise ValueError("Empty category")
    if remember and (not category or plan):
        raise ValueError("Saving a board requires a category and a live run")
    index = {key: (catalog, cases) for key, catalog, cases in _catalogs(Path(root))}
    selected, inputs, excluded = _select(index, objective, size, signed_only)
    expansions = {}
    if semantic and len(selected) < 2:
        expansions = _expand(index, objective, model, chat)
        if expansions:
            lookup = " ".join([objective, *expansions])
            selected, inputs, excluded = _select(index, lookup, size, signed_only)
    status = "planned" if len(selected) >= 2 else "insufficient_evidence"
    if not selected and not excluded:
        status = "no_match"
    recall = memory and category is not None and len(inputs) >= 2
    prior = _recall(inputs, category, signed_only) if recall else []
    result = {"objective": objective, "status": status, "selected": selected,
              "excluded": excluded, "expansions": expansions, "category": category,
              "history": prior, "signed_only": signed_only}
    if status == "planned":
        result["preview_challenges"] = challenges({
            key: dict(case=row["cases"][0], proposal=row["tests"][0], check=row["checks"][0])
            for key, (_, row) in inputs.items()
        })
    if plan or status != "planned":
        return result
    catalogs = list(dict.fromkeys(c for c, _ in inputs.values()))
    retest = sorted({key for item in prior for key in item["retest"]})
    board = deliberate(catalogs[0], objective, additional=catalogs[1:], members=tuple(selected),
                       signed_only=signed_only, model=model, chat=chat, retest=retest,
                       expansions=expansions)
    if board["status"] in {"reviewed", "partial"}:
        for key, position in board["positions"].items():
            if any(position[field] != value for field, value in inputs[key][1].items()):
                raise ValueError("Selection changed during deliberation, retry")
        if recall and prior != _recall(inputs, category, signed_only):
            raise ValueError("Decision history changed during deliberation, retry")
        if remember:
            board["decision_id"] = decisions.remember(board, category)
    return {**result, "status": board["status"], "board": board}
