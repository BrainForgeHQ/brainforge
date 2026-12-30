"""Repeatable expert checks against versioned questions and local evidence."""

from brainforge.advice import ask
from brainforge.concepts import inspect_graph
from brainforge.consolidation import _writer, current, read
from brainforge.discovery import DEFAULT_MODEL, digest, save
from brainforge.semantic import reason
from brainforge.strategy import strategy


def _check(catalog, expert, test, model, mode):
    signed = test.get("signed_only", False)
    args = catalog, expert, test["question"]
    if mode == "editorial":
        answer = ask(*args, signed_only=signed)
    else:
        respond = strategy if mode == "strategy" else reason
        answer = respond(*args, signed_only=signed, model=model)
    analyses = answer.get("analyses", [])
    evidence = answer.get("evidence", []) + [
        note for item in analyses for note in item["evidence"]]
    actual = {
        "status": answer["status"],
        "cases": sorted(item["case"] for item in analyses),
        "withheld": sorted(answer.get("withheld", [])),
        "sources": sorted({note["url"] for note in evidence}),
    }
    errors = [key for key in ("cases", "withheld")
              if actual[key] != sorted(test.get(key, []))]
    if actual["status"] != test["status"]:
        errors.append("status")
    if not set(test.get("sources", [])).issubset(actual["sources"]):
        errors.append("missing_sources")
    if signed and any(note["kind"] != "signed_article" for note in evidence):
        errors.append("unsigned")
    if test["status"] in {"insufficient_evidence", "no_match"} and evidence:
        errors.append("unexpected_evidence")
    if answer.get("conflicts"):
        errors.append("conflict")
    if mode == "strategy":
        actual["response"] = answer.get("strategy")
        actual["applications"] = {a["case"]: a["application"] for a in analyses}
    elif model:
        actual["response"] = {k: answer[k] for k in ("basis", "application", "limitation")
                              if k in answer}
    return {"expected": test, "actual": actual, "errors": errors,
            "answer_hash": digest(answer)}


def _delta(before, after):
    changes = {"regressions": [], "improvements": [], "changed": []}
    for key, row in after.items():
        if key not in before or row == before[key]:
            continue
        old, new = before[key]["errors"], row["errors"]
        if new and not old:
            changes["regressions"].append(key)
        elif old and not new:
            changes["improvements"].append(key)
        else:
            changes["changed"].append(key)
    return changes


def evaluate(catalog, expert, *, semantic=False, strategic=False, model=DEFAULT_MODEL):
    if semantic and strategic:
        raise ValueError("Choose one evaluation mode")
    if expert not in catalog.experts or ((semantic or strategic) and not model):
        raise ValueError("Unknown expert or missing model")
    mode = "strategy" if strategic else "semantic" if semantic else "editorial"
    config = read(catalog.root / "evaluation" / f"{expert}.json")
    suite = config.get(mode)
    contexts = config.get("different_context", [])
    if not isinstance(contexts, list) or any(
            not isinstance(pair, list) or len(pair) != 2
            or not all(isinstance(url, str) for url in pair) for pair in contexts):
        raise ValueError("Expected pairs of sources for context checks")
    if not isinstance(suite, list) or not suite:
        raise ValueError(f"Missing {mode} questions")
    ids = set()
    for test in suite:
        if (not isinstance(test, dict) or not all(isinstance(test.get(k), str)
                and test[k].strip() for k in ("id", "question", "status"))
                or test["id"] in ids or test["id"] == "_graph"
                or not isinstance(test.get("signed_only", False), bool)
                or any(not isinstance(test.get(k, []), list)
                       or not all(isinstance(v, str) for v in test[k])
                       for k in ("cases", "withheld", "sources") if k in test)):
            raise ValueError("Invalid or duplicate evaluation question")
        ids.add(test["id"])
    model = model if semantic or strategic else None
    series = digest([mode, model, suite, contexts])
    imports = catalog.root / "assets/imports"
    folder = imports / "evaluations" / expert / series
    if not folder.resolve().is_relative_to(catalog.root):
        raise ValueError("Invalid evaluation directory")
    with _writer(folder):
        snapshot = imports / "consolidation" / expert
        generation = current(snapshot)
        revision = generation.get("revision")
        models = generation.get("state", {}).get("models", {})
        review = {key: item["review"] for key, item in models.items()
                  if item["review"] in {"conflict_review", "source_changed"}}
        previous = current(folder)
        rows = {t["id"]: _check(catalog, expert, t, model, mode) for t in suite}
        has_graph = (catalog.root / "analysis" / f"{expert}.graph.json").is_file()
        if contexts or has_graph:
            graph = (inspect_graph(catalog, expert)
                     if has_graph
                     else {"comparisons": []})
            issues = sorted({p["status"] for p in graph["comparisons"]
                             if p["status"] != "different_context"})
            distinct = {frozenset((p["left"]["source"], p["right"]["source"]))
                        for p in graph["comparisons"] if p["status"] == "different_context"}
            if any(frozenset(pair) not in distinct for pair in contexts):
                issues.append("lost_context")
            rows["_graph"] = {"errors": issues, "comparisons": graph["comparisons"]}
        if current(snapshot).get("revision") != revision:
            raise ValueError("Consolidation changed during evaluation, retry")
        state = {"expert": expert, "mode": mode, "model": model, "series": series,
                 "consolidation": revision, "checks": rows, "pending_review": review}
        run = digest(state)
        path = folder / "history" / f"{run}.json"
        failed = {key: row["errors"] for key, row in rows.items() if row["errors"]}
        summary = {"mode": mode, "passed": len(rows) - len(failed), "total": len(rows),
                   "failed": failed, "pending_review": review, "report": str(path), "consolidation": revision}
        baseline = folder / "baseline"
        first = current(baseline)
        summary["vs_baseline"] = _delta(first.get("state", {}).get("checks", {}), rows)
        summary["vs_previous"] = _delta(previous.get("state", {}).get("checks", {}), rows)
        result = {"state": state, "revision": run}
        if not path.exists():
            save(path, result)
        if not first:
            save(baseline / "current.json", result)
        if run != previous.get("revision"):
            save(folder / "current.json", result)
        return summary
