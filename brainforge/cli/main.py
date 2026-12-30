"""Command line access to the local expert catalog."""

import argparse
from collections import Counter
import json
import re
import sys
from pathlib import Path

from brainforge.advice import ask
from brainforge.cli import memory
from brainforge.decisions import remember
from brainforge.orchestration import orchestrate
from brainforge.strategy import strategy
from brainforge.boards import Catalog
from brainforge.deliberation import deliberate
from brainforge.candidates import candidates
from brainforge.discovery import DEFAULT_MODEL, discover
from brainforge.research import research
from brainforge.semantic import reason, local_chat
from brainforge.concepts import inspect_graph, audit
from brainforge.consolidation import consolidate
from brainforge.evaluation import evaluate
from brainforge.speakers import attributed
from brainforge.importers.youtube_importer import YouTubeImporter
from brainforge.pipelines.youtube import forge_asset


def _sync(catalog, expert, *, model):
    result = consolidate(catalog, expert, model=model)
    if (catalog.root / "evaluation" / f"{expert}.json").is_file():
        result["evaluation"] = evaluate(catalog, expert)
    return result


def _forge(args):
    if not re.fullmatch(r"[a-z0-9_-]+", args.brain):
        raise ValueError("Invalid brain name")
    workspace = Path("brains") / args.brain
    if args.consolidate:
        if not args.auto_captions or args.language != "en":
            raise ValueError("Consolidation requires automatic English captions")
        catalog = Catalog(workspace)
        if args.consolidate not in catalog.experts:
            raise ValueError("Unknown consolidation expert")
    root = workspace / "assets" / "imports"
    path = YouTubeImporter().import_transcript(
        args.source, root=root, language=args.language, automatic=args.auto_captions)
    brain = forge_asset(path, args.brain)
    result = {
        "brain": brain.name, "transcript": str(path),
        "index": str(path.with_name("evidence.json")),
        "caption_type": "automatic" if args.auto_captions else "manual",
        "speaker_verified": False,
        "evidence": sum(len(u.evidence) for u in brain.knowledge_units),
        "knowledge_units": len(brain.knowledge_units),
    }
    if args.consolidate:
        result["consolidation"] = _sync(catalog, args.consolidate, model=args.model)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(prog="brainforge")
    parser.add_argument("--catalog", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    forge = commands.add_parser("forge")
    forge.add_argument("--brain", required=True)
    forge.add_argument("--source", required=True)
    forge.add_argument("--language", default="en")
    forge.add_argument("--auto-captions", action="store_true")
    forge.add_argument("--consolidate", metavar="EXPERT")
    forge.add_argument("--model", default=DEFAULT_MODEL)
    for name in ("concepts", "audit"):
        graph = commands.add_parser(name)
        graph.add_argument("--expert", required=True)
        graph.add_argument("--concept")
        graph.add_argument("--depth", type=int, default=1)
        graph.add_argument("--signed-only", action="store_true")
        if name == "audit":
            graph.add_argument("--model", default=DEFAULT_MODEL)
    check = commands.add_parser("evaluate")
    check.add_argument("--expert", required=True)
    modes = check.add_mutually_exclusive_group()
    modes.add_argument("--semantic", action="store_true")
    modes.add_argument("--strategy", action="store_true")
    check.add_argument("--model", default=DEFAULT_MODEL)
    sync = commands.add_parser("consolidate")
    sync.add_argument("--expert", required=True)
    sync.add_argument("--model", default=DEFAULT_MODEL)
    discovery = commands.add_parser("discover")
    discovery.add_argument("--model", default=DEFAULT_MODEL)
    discovery.add_argument("--compare", metavar="EXPERT")
    commands.add_parser("speakers")
    semantic = commands.add_parser("reason")
    semantic.add_argument("question")
    semantic.add_argument("--expert", required=True)
    semantic.add_argument("--model", default=DEFAULT_MODEL)
    sources = semantic.add_mutually_exclusive_group()
    sources.add_argument("--signed-only", action="store_true")
    sources.add_argument("--speaker-only", action="store_true")
    review = commands.add_parser("candidates")
    review.add_argument("query")
    review.add_argument("--limit", type=int, default=5)
    decision = commands.add_parser("strategy")
    decision.add_argument("question")
    decision.add_argument("--expert", required=True)
    decision.add_argument("--model", default=DEFAULT_MODEL)
    decision.add_argument("--signed-only", action="store_true")
    advice = commands.add_parser("ask")
    advice.add_argument("question")
    advice.add_argument("--expert", required=True)
    advice.add_argument("--signed-only", action="store_true")
    search = commands.add_parser("research")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=3)
    mode = search.add_mutually_exclusive_group(required=True)
    mode.add_argument("--expert")
    mode.add_argument("--transcripts", action="store_true")
    commands.add_parser("experts")
    route = commands.add_parser("orchestrate")
    route.add_argument("objective")
    route.add_argument("--size", type=int, default=3)
    route.add_argument("--category")
    route.add_argument("--signed-only", action="store_true")
    route.add_argument("--semantic", action="store_true")
    route.add_argument("--no-memory", action="store_true")
    route.add_argument("--model", default=DEFAULT_MODEL)
    mode = route.add_mutually_exclusive_group()
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--remember", action="store_true")
    memory.configure(commands)
    debate = commands.add_parser("deliberate")
    debate.add_argument("objective")
    debate.add_argument("--include-catalog", action="append", type=Path, default=[])
    debate.add_argument("--signed-only", action="store_true")
    debate.add_argument("--remember", metavar="CATEGORY")
    debate.add_argument("--model", default=DEFAULT_MODEL)
    roster = debate.add_mutually_exclusive_group()
    roster.add_argument("--size", type=int, default=3)
    roster.add_argument("--member", action="append", default=[])
    board = commands.add_parser("board")
    board.add_argument("objective")
    board.add_argument("--with-advice", action="store_true")
    group = board.add_mutually_exclusive_group()
    group.add_argument("--size", type=int, default=3)
    group.add_argument("--member", action="append", default=[])
    args = parser.parse_args(argv)
    try:
        if args.command == "forge":
            result = _forge(args)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            if result.get("consolidation", {}).get("evaluation", {}).get("failed"):
                raise SystemExit(1)
            return
        if args.command == "orchestrate":
            result = orchestrate(args.catalog or Path("brains"), args.objective, size=args.size,
                                 signed_only=args.signed_only, category=args.category,
                                 plan=args.plan, memory=not args.no_memory, remember=args.remember,
                                 semantic=args.semantic,
                                 model=args.model)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            if result["status"] not in {"planned", "reviewed", "partial"}:
                raise SystemExit(1)
            return
        if args.command == "memory":
            print(json.dumps(memory.run(args), ensure_ascii=False, indent=2))
            return
        if not args.catalog:
            parser.error("--catalog is required except for forge, orchestrate and memory")
        catalog = Catalog(args.catalog)
        if args.command == "consolidate":
            result = _sync(catalog, args.expert, model=args.model)
        elif args.command == "evaluate":
            result = evaluate(catalog, args.expert, semantic=args.semantic,
                              strategic=args.strategy, model=args.model)
        elif args.command == "discover":
            def progress(done, total, count):
                if done == total or done % 10 == 0:
                    print(f"{done}/{total} batches, {count} proposals", file=sys.stderr)
            models = inspect_graph(catalog, args.compare)["models"] if args.compare else None
            result = discover(catalog.root, model=args.model, progress=progress, models=models)
        elif args.command in {"concepts", "audit"}:
            result = inspect_graph(catalog, args.expert, concept=args.concept,
                                   depth=args.depth, signed_only=args.signed_only)
            if args.command == "audit":
                result = audit(result, args.model, local_chat)
        elif args.command == "reason":
            result = reason(catalog, args.expert, args.question, model=args.model,
                            signed_only=args.signed_only, speaker_only=args.speaker_only)
        elif args.command == "speakers":
            segments = list(attributed(catalog.root))
            result = {"matched_spans": Counter(s["speaker"] for s in segments),
                      "windows_with_matches": len({s["url"] for s in segments}),
                      "publishers": sorted({s["publisher"] for s in segments})}
        elif args.command == "candidates":
            result = candidates(catalog.root, args.query, limit=args.limit)
        elif args.command == "strategy":
            result = strategy(catalog, args.expert, args.question, model=args.model,
                              signed_only=args.signed_only)
        elif args.command == "ask":
            result = ask(catalog, args.expert, args.question, signed_only=args.signed_only)
        elif args.command == "research":
            result = research(catalog, args.query, expert_id=args.expert,
                              limit=args.limit, transcripts=args.transcripts)
        elif args.command == "deliberate":
            result = deliberate(catalog, args.objective, size=args.size, members=args.member,
                                additional=[Catalog(p) for p in args.include_catalog],
                                signed_only=args.signed_only, model=args.model)
            if args.remember is not None and result["status"] in {"reviewed", "partial"}:
                result["decision_id"] = remember(result, args.remember)
        elif args.command == "experts":
            result = [{"id": e.id, "name": e.name, "topics": sorted(e.topics)}
                      for e in catalog.experts.values()]
        else:
            result = catalog.board(args.objective, size=args.size, members=tuple(args.member),
                                   with_advice=args.with_advice)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.command in {"evaluate", "consolidate"} and result.get("evaluation", result).get("failed"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
