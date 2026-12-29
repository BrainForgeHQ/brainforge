"""Rebuild the Jensen workspace from available automatic English captions."""

import json
from pathlib import Path

from brainforge.importers.youtube_importer import YouTubeImporter, load_asset, video_id
from brainforge.pipelines.youtube import forge_asset


def rebuild(workspace: Path):
    root = workspace / "assets/imports"
    urls = (workspace / "assets/research/urls.txt").read_text().splitlines()
    keys = dict.fromkeys(video_id(u.strip()) for u in urls if u.strip())
    importer = YouTubeImporter()
    report = {"sources": [], "unavailable": [], "fragments": 0, "seconds": 0}
    for key in keys:
        url = f"https://youtu.be/{key}"
        try:
            path = importer.import_transcript(url, root=root, automatic=True)
            brain = forge_asset(path, workspace.name)
            info = load_asset(path.parent)
        except (ValueError, OSError) as exc:
            report["unavailable"].append({"url": url, "reason": str(exc)})
            continue
        count = len(brain.knowledge_units)
        report["sources"].append({"url": url, "title": info["title"], "fragments": count})
        report["fragments"] += count
        report["seconds"] += info.get("duration") or 0
    return report


if __name__ == "__main__":
    result = rebuild(Path("brains/jensen"))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["unavailable"]:
        raise SystemExit(1)
