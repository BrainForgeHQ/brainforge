"""Check editorial references against their local source paragraphs."""

import hashlib
import json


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
        if note["kind"] == "commentary" and note.get("source_type") == "interview":
            result[url]["source_type"] = "interview"
    return result
