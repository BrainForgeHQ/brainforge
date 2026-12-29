"""Experimental, local, evidence-backed review boards."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from brainforge.advice import ask
from brainforge.text import _tokens
from brainforge.builders.knowledge_builder import KnowledgeBuilder
from brainforge.domain.evidence import Evidence


@dataclass(frozen=True)
class Expert:
    id: str
    name: str
    topics: frozenset[str]
    question: str
    sources: tuple[str, ...]


def _profile(path: Path) -> Expert:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not re.fullmatch(r"[a-z0-9_-]+", path.stem):
        raise ValueError(f"Invalid profile: {path}")
    for key in ("name", "question"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f"{path}: invalid {key}")
    for key in ("topics", "sources"):
        items = data.get(key)
        if not isinstance(items, list) or not items or not all(
            isinstance(item, str) and item.strip() for item in items
        ):
            raise ValueError(f"{path}: invalid {key}")
    topics = _tokens(" ".join(data["topics"]))
    if not topics:
        raise ValueError(f"{path}: no searchable topics")
    return Expert(path.stem, data["name"], frozenset(topics), data["question"],
                  tuple(dict.fromkeys(data["sources"])))


class Catalog:
    def __init__(self, directory: Path):
        self.root = directory.resolve()
        self.experts = {p.stem: _profile(p) for p in sorted(self.root.glob("*.json"))}
        if not self.experts:
            raise ValueError(f"No expert profiles in {directory}")

    def _select(self, terms, size, members):
        if members:
            if len(set(members)) != len(members):
                raise ValueError("Duplicate board member")
            unknown = set(members) - self.experts.keys()
            if unknown:
                raise ValueError(f"Unknown experts: {sorted(unknown)}")
            return [self.experts[key] for key in members]

        # Prefer new topic coverage. Sorted profile IDs break ties.
        remaining = terms.copy()
        selected = []
        for _ in range(size):
            best = max(self.experts.values(), key=lambda e: len(e.topics & remaining))
            if not best.topics & remaining:
                break
            selected.append(best)
            remaining.difference_update(best.topics)
        return selected

    def passages(self, expert: Expert, matches: set[str] | None):
        for source in expert.sources:
            path = (self.root / source).resolve()
            if not path.is_relative_to(self.root) or path.suffix.lower() not in {".md", ".txt"}:
                raise ValueError(f"{expert.id}: invalid source {source}")
            text = path.read_text(encoding="utf-8")
            for i, paragraph in enumerate(re.split(r"\n\s*\n", text.strip()), 1):
                if matches is None or _tokens(paragraph) & matches:
                    yield Evidence(source_type="local_document", source_title=source,
                                   content=paragraph.strip(), metadata={"paragraph": str(i)})

    def _evidence(self, expert: Expert, matches: set[str]):
        return max(self.passages(expert, matches),
                   key=lambda item: len(_tokens(item.content) & matches), default=None)

    def board(self, objective: str, *, size: int = 3, members: tuple[str, ...] = (),
              with_advice: bool = False) -> dict:
        """Return an extractive review. Explicit membership overrides automatic sizing."""
        terms = _tokens(objective)
        if not terms or size < 1:
            raise ValueError("Supply a meaningful objective and a positive size")
        results = []
        for expert in self._select(terms, size, members):
            matches = terms & expert.topics
            evidence = self._evidence(expert, matches)
            citation = None
            if evidence:
                unit = KnowledgeBuilder().build(evidence)
                citation = {
                    "quote": unit.statement,
                    "source": evidence.source_title,
                    "paragraph": int(evidence.metadata["paragraph"]),
                }
            results.append({
                "id": expert.id, "name": expert.name, "matched_topics": sorted(matches),
                "question": expert.question, "evidence": citation,
            })
            if with_advice:
                configured = (self.root / "analysis" / f"{expert.id}.toml").is_file()
                results[-1]["advice"] = (
                    ask(self, expert.id, objective) if configured else {"status": "not_configured"}
                )
        supported = sum(row["evidence"] is not None for row in results)
        status = "no_match" if not results else "insufficient_evidence"
        if supported:
            status = "complete" if supported == len(results) else "partial"
        return {"objective": objective, "status": status, "members": results}
