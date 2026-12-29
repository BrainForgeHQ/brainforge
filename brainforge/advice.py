"""Experimental, deterministic decision support from curated, versioned notes."""

import tomllib

from typing import TYPE_CHECKING

from brainforge.concepts import conflicts, load_graph
from brainforge.references import _references
from brainforge.text import _tokens

if TYPE_CHECKING:
    from brainforge.boards import Catalog


def ask(catalog: "Catalog", expert_id: str, question: str, *, signed_only=False):
    terms = _tokens(question)
    if not terms or expert_id not in catalog.experts:
        raise ValueError("A valid expert and a question are required")
    directory = (catalog.root / "analysis").resolve()
    if not directory.is_relative_to(catalog.root):
        raise ValueError("Invalid analysis directory")
    config = directory / f"{expert_id}.toml"
    with config.open("rb") as stream:
        cases = tomllib.load(stream)["cases"]
    notes = _references(catalog, catalog.experts[expert_id], directory)
    if signed_only:
        notes = {u: n for u, n in notes.items() if n["kind"] == "signed_article"}
    graph = load_graph(directory, expert_id, notes, cases)
    analyses = []
    flagged = []
    gaps = []
    for case in cases:
        matched = terms & _tokens(case["terms"])
        if not matched:
            continue
        sources = case["sources"]
        if not sources or len(set(sources)) != len(sources):
            raise ValueError("Each case needs distinct evidence references")
        evidence = [notes[s] for s in sources if s in notes]
        if graph is not None:
            issues = conflicts(graph, sources)
            if issues or case["id"] not in graph["models"]:
                flagged.extend(issue for issue in issues if issue not in flagged)
                gaps.append(case["id"])
                continue
        # Never apply a recommendation if any of its premises are missing.
        if len(evidence) != len(sources):
            gaps.append(case["id"])
            continue
        analyses.append({
            "case": case["id"], "matched": sorted(matched),
            "application": case["action"], "evaluation": case["check"],
            "evidence": evidence,
        })
        if graph is not None:
            analyses[-1]["mental_model"] = graph["models"][case["id"]]
            analyses[-1]["relations"] = [e for e in graph["edges"] if e["source"] in sources]
    analyses.sort(key=lambda item: -len(item["matched"]))
    status = "insufficient_evidence" if gaps else "no_match"
    if analyses:
        status = "partial" if gaps else "supported"
    return {
        "expert": expert_id, "question": question, "status": status,
        "origin": "BrainForge editorial guidance", "analyses": analyses,
        "withheld": gaps, "conflicts": flagged,
    }
