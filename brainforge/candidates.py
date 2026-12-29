"""Extract local review candidates, never publish them as verified statements."""

import json
import re
from pathlib import Path

from brainforge.text import _tokens
from brainforge.speakers import attributed
from brainforge.importers.youtube_importer import fragments, load_asset


def candidates(root: Path, query: str, *, limit=5):
    """Find complete English sentence spans inside caption windows, with context."""
    terms = _tokens(query)
    if not terms or limit < 1:
        raise ValueError("Provide search terms and a positive limit")
    matches = []
    for folder in sorted((root / "assets/imports").glob("*-en-*")):
        if not folder.resolve().is_relative_to(root.resolve()):
            raise ValueError("Invalid import directory")
        info = load_asset(folder)
        track = json.loads((folder / "captions.json3").read_text(encoding="utf-8"))
        rows = fragments(track)
        best = None
        for index, row in enumerate(rows):
            text = row["text"]
            # Drop the first span: a time window can start mid-sentence.
            for span in re.finditer(r"(?<=[.?!])\s+([A-Z][^.!?>]{30,300}\.)", text):
                sentence = span[1]
                words = _tokens(sentence)
                common = terms & words
                if not common or len(words) < 7:
                    continue
                if best and len(common) <= len(best["matched"]):
                    continue
                best = {
                    "candidate": sentence, "matched": sorted(common),
                    "status": "needs_review", "speaker": "unverified",
                    "source": f"{info['url']}?t={row['start_ms'] // 1000}",
                    "title": info["title"], "channel": info.get("channel"),
                    "caption_type": info["caption_type"], "paragraph": index + 1,
                    "offset": span.start(1), "context": text,
                }
        if best:
            matches.append(best)
    matches.sort(key=lambda row: -len(row["matched"]))
    selected = matches[:limit]
    if selected:
        for span in attributed(root):
            for item in selected:
                start = item["offset"]
                if (item["source"] == span["url"] and span["start"] <= start
                        and start + len(item["candidate"].rstrip(".")) <= span["end"]):
                    item.update(speaker=span["speaker"], publisher=span["publisher"],
                                attribution="publisher_aligned")
    return selected
