"""Command line access to the local expert catalog."""

import argparse
import json
import re
from pathlib import Path

from brainforge.boards import Catalog
from brainforge.research import research
from brainforge.importers.youtube_importer import YouTubeImporter
from brainforge.pipelines.youtube import forge_asset


def _forge(args):
    if not re.fullmatch(r"[a-z0-9_-]+", args.brain):
        raise ValueError("Invalid brain name")
    root = Path("brains") / args.brain / "assets" / "imports"
    path = YouTubeImporter().import_transcript(
        args.source, root=root, language=args.language, automatic=args.auto_captions)
    brain = forge_asset(path, args.brain)
    return {
        "brain": brain.name, "transcript": str(path),
        "index": str(path.with_name("evidence.json")),
        "caption_type": "automatic" if args.auto_captions else "manual",
        "speaker_verified": False,
        "evidence": sum(len(u.evidence) for u in brain.knowledge_units),
        "knowledge_units": len(brain.knowledge_units),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(prog="brainforge")
    parser.add_argument("--catalog", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    forge = commands.add_parser("forge")
    forge.add_argument("--brain", required=True)
    forge.add_argument("--source", required=True)
    forge.add_argument("--language", default="en")
    forge.add_argument("--auto-captions", action="store_true")
    search = commands.add_parser("research")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=3)
    mode = search.add_mutually_exclusive_group(required=True)
    mode.add_argument("--expert")
    mode.add_argument("--transcripts", action="store_true")
    commands.add_parser("experts")
    board = commands.add_parser("board")
    board.add_argument("objective")
    group = board.add_mutually_exclusive_group()
    group.add_argument("--size", type=int, default=3)
    group.add_argument("--member", action="append", default=[])
    args = parser.parse_args(argv)
    try:
        if args.command == "forge":
            print(json.dumps(_forge(args), ensure_ascii=False, indent=2))
            return
        if not args.catalog:
            parser.error("--catalog is required for experts, research and board")
        catalog = Catalog(args.catalog)
        if args.command == "research":
            result = research(catalog, args.query, expert_id=args.expert,
                              limit=args.limit, transcripts=args.transcripts)
        elif args.command == "experts":
            result = [{"id": e.id, "name": e.name, "topics": sorted(e.topics)}
                      for e in catalog.experts.values()]
        else:
            result = catalog.board(args.objective, size=args.size, members=tuple(args.member))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
