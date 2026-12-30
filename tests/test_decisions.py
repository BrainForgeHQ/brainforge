import json
from itertools import permutations

import pytest

from brainforge import decisions as db
from brainforge.cli.main import main


@pytest.fixture
def board(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    positions = {
        k: {"cases": [case], "proposal": "Compare", "assumption": "Will it help?",
            "evidence": [{"summary": "Original note", "url": "https://example.org/" + k,
                          "kind": "signed_article"}]}
        for k, case in [("jensen", "agents"), ("bezos", "customer")]}
    reviews = [{"author": a, "target": b, "stance": "condition", "reason": "Measure"}
               for a, b in permutations(positions, 2)]
    return {"status": "partial", "objective": "Latency", "origin": "BrainForge simulation",
            "model": "local", "positions": positions, "withheld": {"other": "no_match"},
            "reviews": reviews, "open_issues": reviews, "signed_only": True,
            "synthesis": {"recommendation": "Pilot", "experiment": "Compare"}}


@pytest.mark.parametrize("change", [
    {"status": "review_failed"}, {"withheld": {}}, {"signed_only": "false"},
    {"open_issues": []}, {"reviews": []}, {"origin": "other"},
    {"withheld": {"bezos": "unverified"}}, {"decision_id": "wrong"},
])
def test_invalid_reports_leave_no_memory(board, change):
    with pytest.raises(ValueError):
        db.remember({**board, **change}, "pilot")
    assert not db.ROOT.exists()


def test_snapshot_and_integrity(board):
    key = db.remember(board, "pilot")
    assert db.remember(dict(board, decision_id=key), "pilot", imported=True) == key
    assert len(db.summary()["decisions"]) == 1
    board["positions"]["bezos"]["evidence"].clear()
    assert db.load(key)["board"]["positions"]["bezos"]["evidence"]
    with pytest.raises(ValueError):
        db.load("../" + key)
    path = db.ROOT / (key + ".json")
    path.write_text(path.read_text().replace("Original note", "Changed note"))
    with pytest.raises(ValueError, match="integrity"):
        db.load(key)


def test_explicit_feedback_latest_per_case(board):
    key = db.remember(board, "pilot")
    with pytest.raises(ValueError):
        db.observe(key, "Observed", "log")
    db.action(key, "Ran pilot")
    db.action(key, "Ran pilot")
    with pytest.raises(ValueError):
        db.action(key, "Other action")
    for bad in ("jensen/customer=helpful", "other/customer=helpful", "bezos/customer=yes"):
        with pytest.raises(ValueError):
            db.observe(key, "Observed", "log", [bad])
    for rating in ("helpful", "helpful", "unhelpful", "helpful"):
        db.observe(key, "Observed", "log", ["bezos/customer=" + rating])
    result = db.summary()
    assert result["decisions"][0]["observations"] == 3
    assert result["latest_human_ratings"] == {"pilot": {"bezos/customer": {"helpful": 1}}}


def test_agent_cache_veto_and_stale_review(board):
    key = db.remember(board, "pilot")
    reply = {"measurement": "Measure time", "limitation": "Unknown"}
    with pytest.raises(ValueError):
        db.review(key, chat=lambda *args: dict(reply, ratings={"jensen": "helpful"}))
    assert db.load(key)["events"] == []
    before = db.review(key, chat=lambda *args: reply)
    assert before["advisory"] and before["observations"] == 0
    assert db.review(key, chat=lambda *args: pytest.fail("duplicate inference")) == before
    assert not db.summary()["decisions"][0]["review_pending"]
    db.action(key, "Tested")
    assert db.summary()["decisions"][0]["review_pending"]

    def interleaved(*args):
        db.observe(key, "Unclear", "report")
        return reply
    with pytest.raises(ValueError, match="changed"):
        db.review(key, chat=interleaved)
    assert db.review(key, chat=lambda *args: reply)["observations"] == 1
    assert not db.summary()["latest_human_ratings"]


def test_cli_import_and_lock(board, tmp_path, capsys):
    report = tmp_path / "board.json"
    report.write_text(json.dumps(board))
    main(["memory", "record", str(report), "--category", "pilot"])
    key = json.loads(capsys.readouterr().out)["id"]
    assert db.load(key)["origin"] == "imported"
    with db._writer(db.ROOT), pytest.raises(ValueError):
        db.action(key, "Test")
    assert not db.load(key)["events"]


def test_review_queue_tracks_model_and_cli_does_not_store_veto(board, monkeypatch, capsys):
    from pathlib import Path
    demo = Path(__file__).resolve().parents[1] / "examples/board"
    args = ["--catalog", str(demo), "deliberate", "clientes", "--remember", "trial"]
    monkeypatch.setattr("brainforge.cli.main.deliberate", lambda *a, **kw: {"status": "review_failed"})
    main(args)
    assert not db.ROOT.exists()
    capsys.readouterr()
    monkeypatch.setattr("brainforge.cli.main.deliberate", lambda *a, **kw: dict(board))
    main(args)
    key = json.loads(capsys.readouterr().out)["decision_id"]
    db.review(key, chat=lambda *a: {"measurement": "Test", "limitation": "Sample"})
    assert db.summary(model="other")["decisions"][0]["review_pending"]
    main(["memory", "review", "--pending"])
    assert json.loads(capsys.readouterr().out) == {}
