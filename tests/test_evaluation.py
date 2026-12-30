import json
import shutil
from pathlib import Path

import pytest

from brainforge.boards import Catalog
from brainforge.cli.main import main
from brainforge.evaluation import evaluate


@pytest.fixture
def catalog(tmp_path):
    root = Path(__file__).resolve().parents[1] / "brains/jensen"
    shutil.copy(root / "jensen.json", tmp_path)
    for name in ("analysis", "evaluation", "assets/research"):
        shutil.copytree(root / name, tmp_path / name)
    return Catalog(tmp_path)


def test_regression_recovery_and_no_baseline_drift(catalog):
    first = evaluate(catalog, "jensen")
    assert first["passed"] == first["total"] == 13
    assert evaluate(catalog, "jensen") == first
    path = catalog.root / "analysis/jensen.graph.json"
    original = path.read_text()
    graph = json.loads(original)
    for edge in graph["edges"]:
        if edge.get("polarity") is False:
            edge["conditions"] = {"electricidad": "limitada"}
    path.write_text(json.dumps(graph))
    failed = evaluate(catalog, "jensen")
    assert "possible_contradiction" in failed["failed"]["_graph"]
    assert set(failed["vs_previous"]["regressions"]) == {"_graph", "inference"}
    repeated = evaluate(catalog, "jensen")
    assert not repeated["vs_previous"]["regressions"]
    assert repeated["vs_baseline"] == failed["vs_previous"]
    path.write_text(original)
    restored = evaluate(catalog, "jensen")
    assert restored["report"] == first["report"]
    assert restored["vs_previous"]["improvements"] == failed["vs_previous"]["regressions"]
    assert len(list(Path(first["report"]).parent.glob("*.json"))) == 2


def test_semantic_filter_and_isolated_history(catalog, monkeypatch):
    def fake(*args, **kwargs):
        assert kwargs["signed_only"]
        return {"status": "generated", "evidence": [{"kind": "commentary", "url": "x"}]}
    monkeypatch.setattr("brainforge.evaluation.reason", fake)
    result = evaluate(catalog, "jensen", semantic=True)
    assert set(result["failed"]["energy"]) == {"missing_sources", "unsigned"}
    assert "unexpected_evidence" in result["failed"]["unrelated"]
    assert not evaluate(catalog, "jensen")["vs_previous"]["improvements"]


def test_consolidate_cli_checks_even_when_unchanged(catalog, monkeypatch, capsys):
    monkeypatch.setattr("brainforge.cli.main.consolidate", lambda *a, **kw: {"status": "unchanged"})
    args = ["--catalog", str(catalog.root), "consolidate", "--expert", "jensen"]
    main(args)
    assert json.loads(capsys.readouterr().out)["evaluation"]["passed"] == 13
    (catalog.root / "analysis/jensen.graph.json").unlink()
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 1
    assert "lost_context" in json.loads(capsys.readouterr().out)["evaluation"]["failed"]["_graph"]


def test_suite_version_and_duplicate_ids(catalog):
    first = evaluate(catalog, "jensen")
    path = catalog.root / "evaluation/jensen.json"
    data = json.loads(path.read_text())
    data["editorial"][0]["question"] = "¿Qué son los agentes?"
    path.write_text(json.dumps(data))
    second = evaluate(catalog, "jensen")
    assert Path(first["report"]).parent != Path(second["report"]).parent
    assert not second["vs_baseline"]["changed"]
    data["editorial"].append(data["editorial"][0])
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="duplicate"):
        evaluate(catalog, "jensen")
