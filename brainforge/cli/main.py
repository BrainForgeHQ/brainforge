"""Command line access to the local expert catalog."""

import argparse
import json
from pathlib import Path

from brainforge.boards import Catalog


def main(argv=None):
    parser = argparse.ArgumentParser(prog="brainforge")
    parser.add_argument("--catalog", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("experts")
    board = commands.add_parser("board")
    board.add_argument("objective")
    group = board.add_mutually_exclusive_group()
    group.add_argument("--size", type=int, default=3)
    group.add_argument("--member", action="append", default=[])
    args = parser.parse_args(argv)
    try:
        catalog = Catalog(args.catalog)
        if args.command == "experts":
            result = [{"id": e.id, "name": e.name, "topics": sorted(e.topics)}
                      for e in catalog.experts.values()]
        else:
            result = catalog.board(args.objective, size=args.size, members=tuple(args.member))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
