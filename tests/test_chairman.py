import json
import shutil
from pathlib import Path

import pytest

from brainforge.chairman import studio_board
from brainforge.boards import Catalog
from brainforge.evaluation import evaluate
from brainforge.enterprise import store
from brainforge.enterprise.synthesis import consult
from brainforge.studio import chair

GOAL = "¿Cómo escalar la oferta sin agotar la caja y medir la rentabilidad?"
KEYS = ["harnish", "hormozi", "damodaran"]


def test_profile(tmp_path):
    target = tmp_path / "harnish"
    shutil.copytree("brains/harnish", target, ignore=shutil.ignore_patterns("imports"))
    report = evaluate(Catalog(target), "harnish")
    assert report["passed"] == report["total"] >= 9


def test_chair_changes_questions_and_retains_evidence():
    for key in KEYS:
        result = studio_board(GOAL, key, KEYS, KEYS)
        session = result["session"]
        assert session["status"] == "ready_for_review"
        assert len(session["agenda"]) == 2
        assert all(a["expert"] != key and a["sources"] and a["countercheck"] == session["opening"]
                   for a in session["agenda"])
        assert {a["due"] for a in session["actions"]} == {30, 60, 90}
    signed = studio_board(GOAL, "harnish", KEYS, KEYS, True)
    assert not signed["session"]["actions"]
    assert "harnish" in signed["session"]["missing"]


@pytest.mark.parametrize("members", [["harnish"], ["harnish", "harnish"],
                                      ["hormozi", "damodaran"], ["harnish", "../abc"]])
def test_reject_invalid_panels(members):
    with pytest.raises(ValueError):
        studio_board(GOAL, "harnish", KEYS, members)


def test_grants_auto_selection_and_partial_guard(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "HOME", tmp_path / "orgs")
    owner = store.create("demo", "owner")
    with store.session(owner) as org:
        reader = org.member("client", "reader")
        for key in KEYS:
            org.add(key, key, documentary=True)
            if key != "damodaran":
                org.grant("client", key)
    board = consult(reader, [], GOAL, chairman="harnish")
    assert [p["expert"] for p in board["positions"]] == KEYS[:2]
    assert board["session"]["status"] == "ready_for_review"
    with pytest.raises(PermissionError):
        consult(reader, [], GOAL, chairman="damodaran")
    with pytest.raises(ValueError):
        consult(reader, ["hormozi"], GOAL, chairman="harnish")
    missing = consult(reader, KEYS[:2], "¿Cómo escalar?", chairman="harnish",
                      synthesize_board=True, chat=lambda *a: pytest.fail("unsupported"))
    assert missing["session"]["missing"] == ["hormozi"]
    assert not missing["session"]["actions"]
    assert "synthesis" not in missing
    assert "session" not in consult(reader, KEYS[:2], GOAL)


def test_private_file_never_in_regular_session(tmp_path, monkeypatch):
    path = tmp_path / "strategy.json"
    monkeypatch.setattr(chair, "SCENARIO", path)
    with pytest.raises(ValueError):
        chair.prepare({"scenario": True})
    args = dict(objective=GOAL, chairman="harnish", members=KEYS)
    path.write_text(json.dumps(dict(**args, title="Private")))
    assert "scenario" not in chair.prepare(args)
    assert chair.prepare({"scenario": True})["scenario"]["title"] == "Private"
    original = path.rename(tmp_path / "copy")
    path.symlink_to(original)
    assert not chair.available()
