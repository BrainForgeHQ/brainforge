import hashlib
import json
from datetime import datetime

import pytest

from brainforge.studio import chair, council, institution


@pytest.fixture
def records(tmp_path, monkeypatch):
    root = tmp_path / "private"
    monkeypatch.setattr(council, "ROOT", root)
    monkeypatch.setattr(institution, "HOME", tmp_path)
    original = tmp_path / "Documents" / "note.md"
    original.parent.mkdir()
    original.write_text("original schedule")
    directory = root / "company"
    directory.mkdir(parents=True)
    path = directory / "library.json"
    ref = dict(source="a", locator="section 2", excerpt="original schedule")
    cards = [dict(id=k, title="Proyección de inventario", summary="Previsión privada", kind=k,
                  question="¿Qué falta?", tags="existencias", citations=[ref])
             for k in ("historical", "synthetic", "superseded", "tension")]
    path.write_text(json.dumps(dict(council="company", records=cards, sources={
        "a":dict(path="Documents/note.md", sha256=hashlib.sha256(original.read_bytes()).hexdigest())})))
    plan = tmp_path / "strategy.json"
    plan.write_text(json.dumps(dict(chairman="one", members=["one","two"], metrics=["monthly"],
        actions=[], objective="test", council=dict(id="company", name="Private", timezone="UTC",
        topics=[], rules=[], briefs={"two":"existencias"}))))
    monkeypatch.setattr(chair, "SCENARIO", plan)
    return original, path


def test_scoped_sources_and_exclusions(records):
    library = council.dispatch("state", {})["library"]
    assert len(library["cards"]) == 4
    assert "Documents/" not in json.dumps(library)
    hits = institution.retrieve(library, "proyeccion")
    assert {c["kind"] for c in hits} == {"historical", "tension"}
    assert not institution.retrieve(library, "una la")
    assert institution.load(council.ROOT, "other") is None
    result = institution.brief(dict(scenario=council.config(), session=dict(
        agenda=[dict(expert="two",countercheck="Initial")])), council.dispatch("state", {}))
    seat, = result["session"]["agenda"]
    assert seat["countercheck"].endswith("¿Qué falta?")
    assert len(seat["institution"]) == 2
    assert "excerpt" not in seat["institution"][0]["citations"][0]
    assert institution.brief({}, {"library":library}) == {}


def test_freezes_historical_context_but_withholds_changed_sources(records):
    original, _ = records
    now = datetime(2027, 1, 4)
    data = dict(revision=0, title="Debate", decision="Verificar inventario", focus="Proyección",
                day="2027-01-04", dissent="", participants="Manager", notes="Local", metrics=[None])
    state = council.dispatch("meeting", data, now=now)
    assert len(state["last"]["institution"]) == 2
    archived = council.dispatch("review", {}, now=now)
    assert archived["report"]["institution"]
    original.write_text("revised")
    changed = council.dispatch("state", {}, now=now)
    assert changed["library"]["withheld"] == 4
    assert not changed["review"]["institution"]
    assert changed["review"]["warnings"]
    assert council.dispatch("review", {}, now=now) == archived
    assert council.dispatch("detail", {"revision":1})["institution"] == state["last"]["institution"]
    original.unlink()
    assert council.dispatch("state", {})["library"]["sources"][0]["status"] == "missing"


@pytest.mark.parametrize("change", ["tenant", "outside", "duplicate", "unsafe", "broken", "schema"])
def test_reject_untrusted_manifest(records, change):
    original, path = records
    current = json.loads(path.read_text())
    if change == "tenant":
        current["council"] = "other"
    elif change == "schema":
        current["sources"] = []
    elif change == "outside":
        current["sources"]["a"]["path"] = "Documents/../other.txt"
    elif change == "duplicate":
        current["sources"]["b"] = current["sources"]["a"]
    elif change == "unsafe":
        current["records"][0]["kind"] = "approved"
    path.write_text("{" if change == "broken" else json.dumps(current))
    state = council.dispatch("state", {})
    assert state["library"]["error"] and not state["library"]["cards"]
    assert "Previsión privada" not in json.dumps(state,ensure_ascii=False)


def test_numeric_limits_and_forecast_provenance(records):
    plan = council.config()
    plan["council"]["bounds"] = {"monthly":[0,100,True]}
    assert council.readings(plan, [None]) == {"monthly":None}
    assert council.readings(plan, [0]) == {"monthly":0}
    for value in (-1, 101, 1.5):
        with pytest.raises(ValueError):
            council.readings(plan, [value])
    plan["actions"] = [["one",7,"Owner","Inventario","Count"]]
    chair.SCENARIO.write_text(json.dumps(plan))
    trial = dict(revision=0, item="plan-0", metric="monthly", context="Existencias",
                 baseline=5, baseline_source="Report", target=10, direction="min", due="2027-01-15")
    council.dispatch("forecast", trial, now=datetime(2027,1,4))
    entry = council.dispatch("detail", {"revision":1})
    assert {r["kind"] for r in entry["institution"]} == {"historical","tension"}
