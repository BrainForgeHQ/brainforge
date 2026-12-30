"""Workstation operator CLI. Credentials are read from files, never CLI values."""

import argparse
import json
import os
from pathlib import Path
import sqlite3

from . import store
from .api import serve
from .refresh import refresh


def execute(args):
    if args.command == "serve":
        return serve(args.port)
    if args.command == "refresh":
        if args.learn and not args.discover_credential:
            raise ValueError("--learn requires --discover-credential")
        result = refresh()
        if args.discover_credential:
            from .sources import discover
            result["discovery"] = discover(args.discover_credential, extract=args.learn)
            result["invalid"] += sum(v["failed"] + v.get("unreadable", 0) for v in result["discovery"].values())
        return result
    if args.command in {"create", "member"}:
        # Reserve the output path before mutating the database.
        with open(args.out, "x", opener=lambda p, f: os.open(p, f, 0o600)) as output:
            if args.command == "create":
                store.create(args.org, args.name, output)
            else:
                with store.session(args.credential.read_text().strip()) as org:
                    output.write(org.member(args.name, args.role))
                    output.flush()
        return {"credential_file": str(args.out)}
    with store.session(args.credential.read_text().strip()) as org:
        match args.command:
            case "expert":
                org.add(args.expert, args.title, documentary=args.documentary)
            case "grant" | "remove":
                org.grant(args.name, args.expert, args.command == "grant")
            case "revoke":
                org.revoke(args.name)
            case "pending":
                return org.queue()
            case "approve" | "reject":
                org.decide(args.id, args.revision, args.command == "approve")
            case "retire":
                org.retire(args.expert, args.source)
            case "watch":
                return org.watch(args.expert, args.source)
            case "stage":
                return org.stage(args.expert, args.source, store.read_note(args.file))
            case "meter":
                return org.meter()
            case "budget":
                return org.configure(args.limit, args.microusd)
            case "usage":
                return org.usage()
            case "list":
                return org.experts()
            case "ask":
                return org.query(args.expert, args.question, args.signed_only)
        return {"status": "ok"}


def main():
    parser = argparse.ArgumentParser(prog="python -m brainforge.enterprise")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve").add_argument("--port", type=int, default=8766)
    refresh_parser = commands.add_parser("refresh")
    refresh_parser.add_argument("--discover-credential", type=Path)
    refresh_parser.add_argument("--learn", action="store_true")
    for name, fields in {
        "create": "org name", "member": "name role", "expert": "expert title",
        "grant": "name expert", "remove": "name expert", "revoke": "name",
        "watch": "expert source", "stage": "expert source file", "retire": "expert source", "pending": "",
        "approve": "id revision", "reject": "id revision", "usage": "", "list": "", "meter": "", "budget": "",
        "ask": "expert question",
    }.items():
        sub = commands.add_parser(name)
        for field in fields.split():
            sub.add_argument(field, type={"file": Path, "id": int}.get(field, str))
        if name != "create":
            sub.add_argument("--credential", type=Path, required=True)
        if name in {"create", "member"}:
            sub.add_argument("--out", type=Path, required=True)
        if name == "budget":
            sub.add_argument("--limit", type=int)
            sub.add_argument("--microusd", type=int)
        if name == "expert":
            sub.add_argument("--documentary", action="store_true")
        if name == "ask":
            sub.add_argument("--signed-only", action="store_true")
    try:
        result = execute(parser.parse_args())
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.error(str(exc))
    if result is not None:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if isinstance(result, dict) and result.get("invalid"):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
