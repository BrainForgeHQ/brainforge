"""Studio adapter. Never expose private scenario data via enterprise endpoints."""

import json
from pathlib import Path

from brainforge.chairman import studio_board
from brainforge.enterprise.store import DOCUMENTARY

SCENARIO = Path(".brainforge/strategy.json")


def available():
    return (SCENARIO.is_file() and SCENARIO.resolve() == SCENARIO.absolute()
            and SCENARIO.stat().st_size <= 100_000)


def prepare(data):
    private = data.get("scenario") is True
    if private:
        if not available():
            raise ValueError("Ejercicio estratégico no disponible.")
        data = json.loads(SCENARIO.read_text(encoding="utf-8"))
    if data.get("chairman") not in DOCUMENTARY:
        raise ValueError("Presidencia desconocida.")
    board = studio_board(data["objective"], data["chairman"], DOCUMENTARY,
                         data.get("members"), data.get("signed", False), data.get("size", 5))
    board["objective"] = data["objective"]
    if private and board["session"]["status"] == "ready_for_review":
        board["scenario"] = data
    return board
