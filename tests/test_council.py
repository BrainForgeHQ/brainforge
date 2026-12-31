from datetime import datetime, timedelta
import json

import pytest

from brainforge.studio import chair, council, server

NOW = datetime(2027, 1, 8, 9)


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    plan = dict(title="Local", members=["duke", "harnish"], chairman="harnish", objective="Goal",
                metrics=["cash", "errors"], actions=[["duke", 7, "Manager", "Measure", "Signed"]],
                council=dict(id="private", name="Private", topics=["What changed?"],
                             timezone="America/Mexico_City",
                             rules=[[0, "under", 0, "Liquidity", "Recheck"],
                                    [1, "over", 0, "Errors", "Stop"]]))
    path = tmp_path / "strategy.json"
    path.write_text(json.dumps(plan))
    monkeypatch.setattr(chair, "SCENARIO", path)
    monkeypatch.setattr(council, "ROOT", tmp_path / "councils")

    def call(action="state", data=None, days=0):
        return council.dispatch(action, data or {}, now=NOW + timedelta(days=days))
    return call


def minutes(revision=0, day="2027-01-08", metrics=(0, None)):
    return dict(revision=revision, title="Meeting", decision="Wait", focus="Test",
                notes="Private finding", participants="Human", dissent="", day=day, metrics=list(metrics))


def task(revision=0, **kwargs):
    return dict(revision=revision, task="Test", test="Report", owner="Team",
                due="2027-01-10", evidence="", status="open") | kwargs


def test_local_initialization_and_history_isolation(ledger):
    r = ledger()
    assert not r["history"] and r["review"]["proposed"] == 1
    assert not r["review"]["active"] and r["next"] == "2027-01-15"
    recorded = ledger("meeting", minutes() | {"followup": task()})
    assert recorded["revision"] == 1 and len(recorded["items"]) == 2
    key = recorded["items"][-1]["id"]
    assert ledger(days=3)["review"]["overdue"][0]["id"] == key
    with pytest.raises(ValueError):
        ledger("commitment", task(1, id=key, status="done"))
    ledger("commitment", task(1, id=key, status="done", evidence="File"))
    assert ledger()["review"]["active"] == 0
    assert ledger("detail", {"revision": 1})["items"][-1]["status"] == "open"
    assert "Private finding" not in json.dumps(server.workspace())
    assert "Private finding" in json.dumps(server.dispatch("/api/council/state", {}))


def test_commitment_cannot_clobber_concurrent_revision(ledger):
    ledger("commitment", task(id="plan-0", status="blocked", evidence="Awaiting"))
    with pytest.raises(ValueError):
        ledger("meeting", minutes())
    assert ledger()["review"]["blocked"][0]["owner"] == "Team"
    with pytest.raises(ValueError):
        ledger("commitment", task(1, id="unknown"))
    assert ledger()["revision"] == 1


def test_weekly_snapshot_and_baselines(ledger):
    ledger("meeting", minutes(day="2027-01-01", metrics=(10, 0)))
    ledger("meeting", minutes(1, "2027-01-07", (5, 0)))
    ledger("meeting", minutes(2, metrics=(-3, 1)) | {"dissent": "Review"})
    snapshot = ledger("review")
    assert snapshot == ledger("review", days=1)
    report = snapshot["report"]
    assert [m["delta"] for m in report["metrics"]] == [-13, 1]
    assert len(report["warnings"]) == 3
    assert ledger()["revision"] == 4
    ledger("meeting", minutes(4, "2027-01-15", (0, None)), days=7)
    assert ledger("review", days=7)["report"]["metrics"][1]["delta"] is None
    assert ledger("detail", {"revision": 4}) == snapshot


@pytest.mark.parametrize("invalid", [{"day":"2027-01-09"}, {"metrics":[float("nan"),1]},
                                      {"metrics":[True,1]}, {"metrics":[]}, {"followup":task(owner="")}])
def test_invalid_minutes_do_not_partially_save(ledger, invalid):
    with pytest.raises(ValueError):
        ledger("meeting", minutes() | invalid)
    assert ledger()["revision"] == 0


def test_no_fabricated_meeting_or_data(ledger):
    first = ledger("review")
    assert first["report"]["last"] is None
    assert all(m["value"] is None for m in first["report"]["metrics"])
    assert not ledger()["last"]
    assert ledger("review", days=98)["report"]["as_of"] == "2027-04-16"


def test_council_link_refused(ledger):
    ledger()
    path = council.ROOT / "private.sqlite"
    original = path.rename(path.with_suffix(".bak"))
    path.symlink_to(original)
    with pytest.raises(ValueError):
        ledger()


def forecast(**kwargs):
    return dict(revision=0, item="plan-0", metric="errors", baseline=2, baseline_source="Audit",
                direction="max", target=0, confidence=80, due="2027-01-15", context="First") | kwargs


def outcome(**kwargs):
    return dict(revision=2, forecast=1, mode="applied", evidence="Document", lesson="Check the manifest",
                reviewer="Operations", source="minutes", meeting=2, concern=False) | kwargs


def test_prospective_test_retrieves_first_measurement_and_learns(ledger):
    trial = ledger("forecast", forecast())
    assert trial["review"]["learning"]["pending"][0]["due_now"] is False
    ledger("meeting", minutes(1, "2027-01-10", (8, 0)), days=2)
    ledger("meeting", minutes(2, "2027-01-15", (5, None)), days=7)
    ledger("meeting", minutes(3, "2027-01-16", (4, 2)), days=8)
    preview = ledger("meeting", minutes(4, "2027-01-17", (3, 0)), days=9)
    assert preview["review"]["learning"]["total"] == 0
    candidate = preview["trials"][0]["candidate"]
    assert candidate["revision"] == 4 and not candidate["hit"]
    with pytest.raises(ValueError):
        ledger("outcome", outcome(revision=5, meeting=5), days=9)
    state = ledger("outcome", outcome(revision=5, meeting=4), days=9)
    learning = state["review"]["learning"]
    assert (learning["hits"], learning["misses"], learning["brier"]) == (0, 1, .64)
    assert state["items"] == trial["items"]
    assert len(state["review"]["agenda"]) == 2
    assert learning["lessons"][0]["reviewer"] == "Operations"
    assert ledger("review", days=9)["report"]["learning"] == learning


def test_zero_and_corrections_keep_original_record(ledger):
    ledger("forecast", forecast())
    ledger("meeting", minutes(1, "2027-01-15", (5, 0)), days=7)
    first = ledger("outcome", outcome(), days=7)["review"]["learning"]
    assert first["brier"] == .04 and first["hits"] == 1
    assert first["lessons"][0]["delta"] == -2 and first["lessons"][0]["gap"] == 0
    archived = ledger("review", days=7)
    change = outcome(revision=4, source="manual", observed="2027-01-15", actual=3, reason="Correction")
    with pytest.raises(ValueError):
        ledger("outcome", change, days=7)
    corrected = ledger("outcome", change | {"difference":"Audit adjustment"}, days=7)
    stats = corrected["review"]["learning"]
    assert stats["total"] == stats["misses"] == 1 and stats["lessons"][0]["replaces"] == 3
    assert ledger("detail", {"revision":3})["assessment"]["actual"] == 0
    assert ledger("review", days=7) == archived


@pytest.mark.parametrize("mode", ["unused","uncertain"])
def test_no_execution_or_comparison_not_a_failure(ledger, mode):
    ledger("forecast", forecast())
    stats = ledger("outcome", outcome(revision=1, mode=mode))["review"]["learning"]
    assert stats["excluded"] == 1 and stats["brier"] is None and stats["total"] == 0
    assert "actual" not in stats["lessons"][0]


@pytest.mark.parametrize("bad", [dict(confidence=101), dict(confidence=True), dict(target=float("nan")),
                                  dict(metric="unknown"), dict(due="2027-01-08"), dict(direction="foo"),
                                  dict(item="unknown"), dict(baseline_source="")])
def test_invalid_predictions_are_atomic(ledger, bad):
    with pytest.raises(ValueError):
        ledger("forecast", forecast(**bad))
    assert not ledger()["trials"]


def test_manual_window_and_duplicate_lock(ledger):
    ledger("forecast", forecast(metric="cash", direction="min", target=5, confidence=None))
    with pytest.raises(ValueError):
        ledger("forecast", forecast(revision=1, metric="cash"))
    for day in ("2027-01-14", "2027-01-22", "2027-01-16"):
        with pytest.raises(ValueError):
            ledger("outcome", outcome(revision=1, source="manual", actual=5, observed=day), days=7)
    result = ledger("outcome", outcome(revision=1, source="manual", observed="2027-01-15",
                                       actual=5, concern=True), days=7)
    stats = result["review"]["learning"]
    assert stats["hits"] == stats["adverse"] == 1 and stats["brier"] is None
    assert stats["lessons"][0]["concern"] is True


def test_private_learning_changes_agenda_only_for_matching_task(ledger):
    from brainforge.studio.learning import adapt
    ledger("forecast", forecast())
    stats = ledger("outcome", outcome(revision=1, source="manual", observed="2027-01-15",
                                      actual=3), days=7)["review"]["learning"]
    session = dict(chairman="harnish", agenda=[dict(expert=k, countercheck="Check")
                                             for k in ("bezos","duke")])
    board = dict(session=session)
    assert "memory" not in adapt(board, stats["lessons"])
    board["scenario"] = dict(actions=[["duke", 7, "Manager", "Other", "Signed"]])
    assert "memory" not in adapt(board, stats["lessons"])
    board["scenario"]["actions"][0][3] = "Measure"
    changed = adapt(board, stats["lessons"])
    assert changed["session"]["agenda"][0]["expert"] == "duke"
    assert changed["memory"]["Measure"]["concerns"] == 1
