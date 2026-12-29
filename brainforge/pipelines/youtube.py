"""Turn one local caption bundle into an in-memory Brain and a reusable evidence index."""

import json
import tempfile
from pathlib import Path

from brainforge.builders.knowledge_builder import KnowledgeBuilder
from brainforge.domain.brain import Brain
from brainforge.importers.youtube_importer import load_asset
from brainforge.pipelines.transcript_pipeline import TranscriptForge


def forge_asset(transcript: Path, name: str) -> Brain:
    folder = transcript.parent
    info = load_asset(folder)
    if transcript.name != "transcript.md":
        raise ValueError("Expected the imported transcript")
    evidence = TranscriptForge().forge(str(transcript))
    brain = Brain(name=name)
    builder = KnowledgeBuilder()
    records = []
    for item, start in zip(evidence, info["starts_ms"], strict=True):
        item.source_title = info["title"]
        item.source_url = f"{info['url']}?t={start // 1000}"
        item.published_at = info.get("upload_date") or ""
        item.metadata = {
            "channel": info.get("channel") or "", "start_ms": str(start),
            "caption_type": info["caption_type"], "language": info["language"],
            "speaker": "unverified",
        }
        unit = builder.build(item)
        brain.add_knowledge_unit(unit)
        records.append({
            "statement": unit.statement, "source": item.source_url,
            "title": item.source_title, **item.metadata,
        })
    # Local export only. Do not persist random runtime UUIDs as source identities.
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        index = Path(tmp) / "evidence.json"
        index.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")
        index.replace(folder / index.name)
    return brain
