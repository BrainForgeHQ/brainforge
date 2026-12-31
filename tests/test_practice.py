import json
import shutil
from pathlib import Path

import pytest

from brainforge.boards import Catalog
from brainforge.evaluation import evaluate
from brainforge.studio import practice, server


@pytest.mark.parametrize("key", "duke goldratt lencioni andreessen ng torres cialdini munger drucker edmondson".split())
def test_new_profiles(tmp_path, key):
    target = tmp_path / key
    shutil.copytree(Path("brains") / key, target, ignore=shutil.ignore_patterns("imports"))
    result = evaluate(Catalog(target), key)
    assert result["passed"] == result["total"] >= 5


def test_practice_is_opt_in_and_local(tmp_path, monkeypatch):
    path = tmp_path / "practice.json"
    monkeypatch.setattr(practice, "CASE", path)
    assert not server.workspace()["practice"]
    with pytest.raises(ValueError):
        server.dispatch("/api/practice", {})
    case = dict(decision="¿Qué comprobar?", facts=["Ejemplo privado"],
                groups=[dict(objective="Incertidumbre y restricción", seats={
                    k: dict(proposal="Ensayo", check="¿Funciona?") for k in ("duke", "goldratt")})])
    path.write_text(json.dumps(case))
    assert "Ejemplo privado" not in json.dumps(server.workspace())
    group, = server.dispatch("/api/practice", {})["groups"]
    assert len(group["challenges"]) == 2
    assert all(s["evidence"] for s in group["seats"].values())
    for idx in (None, -1, 1, True):
        with pytest.raises(ValueError):
            server.dispatch("/api/practice-run", dict(index=idx))
    case["groups"][0]["objective"] = "Incertidumbre"
    path.write_text(json.dumps(case))
    assert not practice.practice()["groups"][0]["challenges"]
    with pytest.raises(ValueError):
        practice.practice(0)
    original = path.rename(tmp_path / "elsewhere")
    path.symlink_to(original)
    assert not practice.available()
