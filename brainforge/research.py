"""Search reviewed paragraphs or local transcript indexes, keeping the two separate."""

import json
import re
from pathlib import Path

from brainforge.boards import Catalog
from brainforge.text import _tokens


def _notes(catalog, expert, terms):
    for item in catalog.passages(expert, terms & expert.topics):
        links = re.findall(r"\]\((https?://[^)]+)\)", item.content)
        yield {
            "text": item.content, "file": item.source_title,
            "paragraph": int(item.metadata["paragraph"]),
            "url": links[-1] if links else None,
            "topics": sorted(_tokens(item.content) & terms & expert.topics),
        }


def _transcripts(root: Path, terms):
    for index in sorted((root / "assets/imports").glob("*/evidence.json")):
        if not index.resolve().is_relative_to(root):
            raise ValueError("Invalid evidence path")
        for row in json.loads(index.read_text(encoding="utf-8")):
            matches = terms & _tokens(row["statement"])
            if matches:
                yield {
                    "text": row["statement"], "url": row["source"],
                    "channel": row["channel"], "title": row["title"],
                    "caption_type": row["caption_type"], "speaker": "unverified",
                    "topics": sorted(matches),
                }


def research(catalog: Catalog, query: str, *, expert_id=None, limit=3, transcripts=False):
    """Rank by topic overlap and prefer complementary, independently linked passages."""
    if limit < 1 or not _tokens(query):
        raise ValueError("Supply a query and a positive limit")
    terms = _tokens(query)
    if transcripts:
        if expert_id:
            raise ValueError("Transcripts belong to the workspace, not a specific speaker")
        candidates = list(_transcripts(catalog.root, terms))
    else:
        if expert_id not in catalog.experts:
            raise ValueError("Choose an expert with --expert")
        candidates = list(_notes(catalog, catalog.experts[expert_id], terms))

    remaining = terms.copy()
    results = []
    while candidates and len(results) < limit:
        def rank(row):
            topics = set(row["topics"])
            return len(remaining & topics), len(topics)

        best = max(candidates, key=rank)
        results.append(best)
        remaining.difference_update(best["topics"])
        # A video can have many matching windows. Return only its strongest one.
        def source(row):
            return (row["url"] or f"{row['file']}#{row['paragraph']}").split("?t=")[0]

        candidates = [r for r in candidates if source(r) != source(best)]
    return {
        "query": query, "mode": "transcripts" if transcripts else "notes",
        "status": "matches" if results else "no_match", "results": results,
    }
