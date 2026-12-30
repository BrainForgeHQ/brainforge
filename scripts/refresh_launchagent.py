"""Install a daily, local, user-scoped BrainForge inbox check on macOS."""

import argparse
import os
from pathlib import Path
import plistlib
import subprocess
import sys

LABEL = "local.brainforge.refresh"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["install", "remove"])
    parser.add_argument("--discover-credential", type=Path)
    parser.add_argument("--learn", action="store_true")
    args = parser.parse_args()
    if args.learn and not args.discover_credential:
        parser.error("--learn requires --discover-credential")
    root = Path(__file__).resolve().parents[1]
    path = Path.home() / "Library/LaunchAgents" / (LABEL + ".plist")
    domain = f"gui/{os.getuid()}"
    if args.operation == "remove":
        if plistlib.loads(path.read_bytes()).get("WorkingDirectory") != str(root):
            parser.error("Different checkout")
        subprocess.run(["launchctl", "bootout", domain, str(path)], check=True)
        path.unlink()
        return
    log = root / ".brainforge" / "refresh.log"
    log.parent.mkdir(exist_ok=True, mode=0o700)
    path.parent.mkdir(exist_ok=True, parents=True)
    config = {"Label": LABEL, "ProgramArguments": [sys.executable, "-m", "brainforge.enterprise", "refresh"],
              "WorkingDirectory": str(root), "StartCalendarInterval": {"Hour": 7, "Minute": 30},
              "StandardOutPath": str(log), "StandardErrorPath": str(log), "Umask": 0o077}
    if args.discover_credential:
        credential = args.discover_credential.resolve(strict=True)
        config["ProgramArguments"].extend(["--discover-credential", str(credential)])
    if args.learn:
        config["ProgramArguments"].append("--learn")
    with path.open("xb") as stream:
        plistlib.dump(config, stream)
    subprocess.run(["launchctl", "bootstrap", domain, str(path)], check=True)
    subprocess.run(["launchctl", "kickstart", domain + "/" + LABEL], check=True)


if __name__ == "__main__":
    main()
