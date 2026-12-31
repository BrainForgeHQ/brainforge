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
