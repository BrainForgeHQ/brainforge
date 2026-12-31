"""Optional private case, local to the Studio workspace."""

import json
from pathlib import Path

from brainforge.boards import Catalog
from brainforge.challenges import challenges
from brainforge.deliberation import _collect, deliberate
from brainforge.enterprise.store import DOCUMENTARY

CASE = Path(".brainforge/practice.json")


def available():
    return CASE.is_file() and CASE.absolute() == CASE.resolve() and CASE.stat().st_size <= 100_000


def practice(run=None):
    if not available():
        raise ValueError("No hay un ejercicio local.")
    data = json.loads(CASE.read_text(encoding="utf-8"))
    groups = data["groups"]
    if run is not None and (type(run) is not int or not 0 <= run < len(groups)):
        raise ValueError("Mesa desconocida.")
    for index, group in enumerate(groups):
        if run is not None and index != run:
            continue
        seats = group["seats"]
        keys = tuple(seats)
        if not 2 <= len(keys) <= 5 or not set(keys) <= DOCUMENTARY:
            raise ValueError("Participantes inválidos.")
        catalogs = [Catalog(Path("brains") / key) for key in keys]
        goal = group["objective"] + " " + data["decision"] + " " + " ".join(data["facts"])
        rows, withheld = _collect(catalogs, goal, len(keys), keys, False)
        group["withheld"] = withheld
        if run is not None:
            if withheld:
                raise ValueError("Falta respaldo documental para la mesa.")
            return deliberate(catalogs[0], goal, additional=catalogs[1:], members=keys, size=len(keys))
        group["seats"] = {
            key: {**seats[key], "case": row["cases"][0], "evidence": row["evidence"],
                  "test": row["checks"][0]}
            for key, row in rows.items() if row["cases"]
        }
        group["challenges"] = challenges(group["seats"])
    return data
