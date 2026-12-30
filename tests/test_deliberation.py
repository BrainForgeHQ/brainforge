import json
import shutil
from itertools import permutations
from pathlib import Path

import pytest

from brainforge.boards import Catalog
from brainforge.cli.main import main
from brainforge.deliberation import deliberate

ROOT = Path(__file__).resolve().parents[1]
DEMO = Catalog(ROOT / "examples/board")
JENSEN = Catalog(ROOT / "brains/jensen")
GOAL = "Captar clientes sin exceder presupuesto ni saturar operaciones"


def simulate(model, prompt, data, fields):
    if "proposal" in fields:
        assert set(data) == {"objective", "perspective"}
        return {"proposal": "Realizar un piloto.", "assumption": "Hay demanda."}
    if "stance" in fields:
        assert set(data) == {"objective", "own", "other"}
        return {"stance": "disagree", "reason": "El plazo podría ser insuficiente."}
    if "recommendation" in fields:
        return {"recommendation": "Verificar el plazo.", "experiment": "Medir la duración."}
    assert "synthesis" in data and "reviews" in data
    if "assumed_causal_link" in fields:
        return {k: k == "approved" for k in fields}
    return {"failure": "none", "approved": True}


def test_isolated_proposals_all_pairs_and_preserved_dissent():
    phases = []

    def chat(*args):
        phases.append(next(iter(args[-1])))
        return simulate(*args)

    result = deliberate(DEMO, GOAL, chat=chat)
    assert phases == ["proposal"] * 3 + ["stance"] * 6 + ["recommendation", "failure"]
    assert result["status"] == "reviewed"
    assert result["open_issues"] == result["reviews"]
    assert [(r["author"], r["target"]) for r in result["reviews"]] == list(
        permutations(result["positions"], 2))
    for member in result["positions"].values():
        evidence, = member["evidence"]
        paragraphs = (DEMO.root / evidence["source"]).read_text().strip().split("\n\n")
        assert evidence["quote"] == paragraphs[evidence["paragraph"] - 1]


def test_explicit_cross_catalog_and_missing_evidence():
    result = deliberate(JENSEN, "Costo de inferencia y presupuesto", additional=[DEMO],
                        members=("jensen", "finanzas", "ventas"), chat=simulate)
    assert result["status"] == "partial"
    assert result["withheld"] == {"ventas": "insufficient_evidence"}
    assert len(result["reviews"]) == 2
    assert all(e["url"] for e in result["positions"]["jensen"]["evidence"])
    assert "quote" in result["positions"]["finanzas"]["evidence"][0]
    with pytest.raises(ValueError, match="Duplicate expert"):
        deliberate(DEMO, GOAL, additional=[DEMO], chat=simulate)


def test_no_quorum_or_unrelated_no_calls(capsys):
    main(["--catalog", str(JENSEN.root), "deliberate", "Costo de inferencia"])
    assert json.loads(capsys.readouterr().out)["status"] == "insufficient_evidence"
    assert deliberate(DEMO, "Astronomía")["status"] == "no_match"


@pytest.mark.parametrize("phase", ["stance", "approved", "recommendation"])
def test_invalid_review_or_veto_withholds_result(phase):
    def chat(*args):
        if phase in args[-1]:
            return {"stance": {"stance": "invalid", "reason": "x"},
                    "approved": {"approved": "true"},
                    "recommendation": {"recommendation": "https://fake.example", "experiment": "x"}}[phase]
        return simulate(*args)
    result = deliberate(DEMO, GOAL, chat=chat)
    assert result["status"] == "review_failed"
    assert "synthesis" not in result and not result["positions"]


def test_changed_source_rejects_synthesis(tmp_path):
    shutil.copytree(DEMO.root, tmp_path / "board")
    catalog = Catalog(tmp_path / "board")

    def chat(*args):
        if "approved" in args[-1]:
            (catalog.root / "sources/piloto.md").write_text("Datos retirados")
        return simulate(*args)
    with pytest.raises(ValueError, match="evidence changed"):
        deliberate(catalog, GOAL, chat=chat)


def test_abstention_reduces_quorum():
    def chat(*args):
        if "proposal" in args[-1]:
            return {"proposal": "", "assumption": ""}
        pytest.fail("No reviews without proposals")
    result = deliberate(DEMO, GOAL, chat=chat)
    assert result["status"] == "insufficient_evidence" and len(result["withheld"]) == 3


def test_mixed_catalog_audit_can_veto_even_after_general_approval():
    def chat(*args):
        if "assumed_causal_link" in args[-1]:
            return {k: k in {"approved", "assumed_causal_link"} for k in args[-1]}
        return simulate(*args)
    result = deliberate(JENSEN, "Costo de inferencia y presupuesto", additional=[DEMO], chat=chat)
    assert result["status"] == "review_failed"
    assert result["flags"] == ["assumed_causal_link"]
    assert result["failure"] == "cross_catalog" and "synthesis" not in result


def test_conflict_withholds_expert_instead_of_using_unchecked_paragraph(monkeypatch):
    generation = {"state": {"models": {"inference": {"review": "conflict_review"}}}}
    monkeypatch.setattr("brainforge.deliberation.current", lambda path: generation)
    result = deliberate(JENSEN, "Costo de inferencia y presupuesto", additional=[DEMO],
                        chat=lambda *a: pytest.fail("No quorum"))
    assert result["withheld"] == {"jensen": "conflict_review"}
    assert result["status"] == "insufficient_evidence"
