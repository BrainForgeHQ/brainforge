"""Local decision history and independent advisory reviews."""

import json
from pathlib import Path

from brainforge import decisions
from brainforge.discovery import DEFAULT_MODEL


def configure(commands):
    memory = commands.add_parser("memory")
    actions = memory.add_subparsers(dest="operation", required=True)
    actions.add_parser("summary")
    record = actions.add_parser("record")
    record.add_argument("report", type=Path)
    record.add_argument("--category", required=True)
    actions.add_parser("show").add_argument("id")
    action = actions.add_parser("action")
    action.add_argument("id")
    action.add_argument("description")
    observe = actions.add_parser("observe")
    observe.add_argument("id")
    observe.add_argument("result")
    observe.add_argument("--evidence", required=True)
    observe.add_argument("--assess", action="append", default=[])
    review = actions.add_parser("review")
    target = review.add_mutually_exclusive_group(required=True)
    target.add_argument("--id")
    target.add_argument("--pending", action="store_true")
    review.add_argument("--model", default=DEFAULT_MODEL)


def run(args):
    if args.operation == "summary":
        return decisions.summary()
    if args.operation == "record":
        board = json.loads(args.report.read_text(encoding="utf-8"))
        return {"id": decisions.remember(board, args.category, imported=True)}
    if args.operation == "show":
        return decisions.load(args.id)
    if args.operation == "action":
        return decisions.action(args.id, args.description)
    if args.operation == "observe":
        return decisions.observe(args.id, args.result, args.evidence, args.assess)
    keys = [args.id] if args.id else [d["id"] for d in decisions.summary(model=args.model)["decisions"]
                                     if d["review_pending"]]
    return {key: decisions.review(key, model=args.model) for key in keys}
