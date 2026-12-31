"""Deterministic, evidence-limited facilitation for documentary boards."""

from pathlib import Path

from brainforge.boards import Catalog
from brainforge.deliberation import _collect
from brainforge.orchestration import _catalogs, _select
from brainforge.text import _tokens


def select(chairman, question, allowed, signed_only=False, size=5):
    if (type(size) is not int or not 2 <= size <= 8 or type(signed_only) is not bool
            or not isinstance(question, str) or not _tokens(question) or len(question) > 1200):
        raise ValueError("Revisa el objetivo, el filtro y el número de participantes.")
    if not isinstance(chairman, str) or chairman not in allowed:
        raise PermissionError("Chair unavailable")
    index = {k: (cat, cases) for k, cat, cases in _catalogs(Path("brains")) if k in allowed}
    if chairman not in index:
        raise ValueError("Se requiere una presidencia documental.")
    _, cases = index.pop(chairman)
    covered = set().union(*(terms for _, terms in cases))
    # Prefer new coverage beyond the chair. Fall back to a second perspective
    # on the same subject only when no other topic has support.
    topics = _tokens(question) - covered
    focused = {k: (cat, [(check, terms & topics) for check, terms in rows])
               for k, (cat, rows) in index.items()}
    chosen, _, _ = _select(focused, question, size - 1, signed_only)
    if not chosen:
        chosen, _, _ = _select(index, question, size - 1, signed_only)
    if not chosen:
        raise ValueError("Añade un segundo tema con respaldo para convocar al board.")
    return [chairman, *chosen]


def facilitate(positions, chairman):
    """Require a supported chair and distinct owners of tests. Never invent votes."""
    seats = {p["expert"]: p["guidance"][0] for p in positions
             if p["status"] == "supported" and p["guidance"]}
    missing = [p["expert"] for p in positions if p["expert"] not in seats]
    result = dict(chairman=chairman, missing=missing, status="collect_evidence",
                  agenda=[], actions=[], origin="BrainForge")
    if chairman not in seats or len(seats) < 2:
        return result
    lead = seats[chairman]
    result["opening"] = lead["test"]
    for key, row in seats.items():
        if key != chairman:
            result["agenda"].append(dict(expert=key, case=row["case"],
                proposal=row["application"], check=row["test"],
                countercheck=lead["test"], sources=row["sources"]))
    if missing:
        return result
    result["status"] = "ready_for_review"
    result["actions"] = [
        dict(expert=k, case=v["case"], task=v["application"], indicator=v["test"],
             owner="Dirección" if k == chairman else "Por asignar", due=30 if k == chairman else 60)
        for k, v in seats.items()]
    result["actions"].append(dict(expert=chairman, case=lead["case"], owner="Dirección", due=90,
        task="Revisar los resultados y decidir si ampliar, corregir o detener.",
        indicator="¿Se cumplieron los criterios con evidencia y sin objeciones pendientes?"))
    result["rule"] = ("Si los resultados discrepan, repetir la prueba en condiciones comparables. "
                      "Sin evidencia completa, mantener abierta la decisión. La aprobación es humana.")
    return result


def studio_board(question, chairman, allowed, members=None, signed_only=False, size=5):
    if not members:
        members = select(chairman, question, allowed, signed_only, size)
    if (not isinstance(members, list) or not 2 <= len(members) <= 8
            or any(not isinstance(k, str) or k not in allowed for k in members)
            or len(set(members)) != len(members) or chairman not in members
            or type(signed_only) is not bool or not isinstance(question, str)
            or not _tokens(question) or len(question) > 1200):
        raise ValueError("Selecciona de dos a ocho perfiles, incluida la presidencia.")
    positions = []
    for key in members:
        rows, _ = _collect((Catalog(Path("brains") / key),), question, 1, (key,), signed_only)
        row = rows.get(key)
        guidance = []
        if row and row["cases"]:
            guidance.append(dict(case=row["cases"][0], application=row["tests"][0],
                                 test=row["checks"][0], sources=row["evidence"]))
        positions.append(dict(expert=key, guidance=guidance,
                              status="supported" if guidance else "insufficient_evidence"))
    return dict(positions=positions, session=facilitate(positions, chairman))
