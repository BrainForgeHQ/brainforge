"""Experimental, deterministic decision support from curated, versioned notes."""

import hashlib
import json
import tomllib

from typing import TYPE_CHECKING

from brainforge.text import _tokens

if TYPE_CHECKING:
    from brainforge.boards import Catalog


def _references(catalog, expert, directory):
    manifest = json.loads((directory / "notes.json").read_text(encoding="utf-8"))
    passages = {
        hashlib.sha256(p.content.encode()).hexdigest(): p
        for p in catalog.passages(expert, None)
    }
    result = {}
    for url, note in manifest.items():
        passage = passages.get(note["sha256"])
        if not passage:
            continue
        if (not note["summary"] or note["summary"] not in passage.content
                or f"]({url})" not in passage.content
                or note["kind"] not in {"signed_article", "unverified_speaker", "commentary"}):
            raise ValueError(f"Invalid evidence record: {url}")
        result[url] = {
            "summary": note["summary"], "kind": note["kind"], "url": url,
            "file": passage.source_title, "paragraph": int(passage.metadata["paragraph"]),
        }
    return result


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
    analyses = []
    gaps = []
    for case in cases:
        matched = terms & _tokens(case["terms"])
        if not matched:
            continue
        sources = case["sources"]
        if not sources or len(set(sources)) != len(sources):
            raise ValueError("Each case needs distinct evidence references")
        evidence = [notes[s] for s in sources if s in notes and
                    (not signed_only or notes[s]["kind"] == "signed_article")]
        # Never apply a recommendation if any of its premises are missing.
        if len(evidence) != len(sources):
            gaps.append(case["id"])
            continue
        analyses.append({
            "case": case["id"], "matched": sorted(matched),
            "application": case["action"], "evaluation": case["check"],
            "evidence": evidence,
        })
    analyses.sort(key=lambda item: -len(item["matched"]))
    status = "insufficient_evidence" if gaps else "no_match"
    if analyses:
        status = "partial" if gaps else "supported"
    return {
        "expert": expert_id, "question": question, "status": status,
        "origin": "BrainForge editorial guidance", "analyses": analyses,
        "withheld": gaps,
    }
