import shutil
from itertools import permutations
from pathlib import Path

import pytest

from brainforge.boards import Catalog
from brainforge.enterprise import store
from brainforge.evaluation import evaluate
from brainforge.orchestration import orchestrate

ROOT = Path(__file__).resolve().parents[1] / "brains"
MEMBERS = ["hormozi", "dunford", "damodaran"]
GOAL = "¿Cómo posicionar nuestra oferta y evaluar la reinversión necesaria?"


@pytest.mark.parametrize("key", MEMBERS)
def test_documentary_cases(tmp_path, key):
    target = tmp_path / key
    shutil.copytree(ROOT / key, target, ignore=shutil.ignore_patterns("imports"))
    report = evaluate(Catalog(target), key)
    assert report["passed"] == report["total"] >= 6


def test_challenges_use_supported_cases_only(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "HOME", tmp_path / "orgs")
    with store.session(store.create("team", "owner")) as org:
        for key in MEMBERS:
            org.add(key, key, documentary=True)
        board = org.board(MEMBERS, GOAL)
        cases = {p["expert"]: p["guidance"][0] for p in board["positions"]}
        assert len(board["challenges"]) == 6
        for row in board["challenges"]:
            assert row["author"] != row["target"]
            assert row["question"] == cases[row["author"]]["test"]
            assert row["proposal"] == cases[row["target"]]["application"]
            assert row["target_check"] == cases[row["target"]]["test"]
        assert not org.board(MEMBERS, GOAL, signed_only=True)["challenges"]
        partial = org.board(MEMBERS, "¿Cómo posicionar la oferta?")
        assert partial["plan"]["incomplete"] == ["damodaran"]
        assert len(partial["challenges"]) == 2
        assert all("damodaran" not in (r["author"], r["target"]) for r in partial["challenges"])


def test_review_applies_questions_even_in_agreement():
    def chat(model, prompt, data, fields):
        if "proposal" in fields:
            return dict(proposal=data["perspective"]["suggested_tests"][0], assumption="¿Hay demanda?")
        if "stance" in fields:
            assert data["own"]["critical_question"].startswith("¿")
            return dict(stance="agree", reason="Es compatible con una prueba.")
        if "recommendation" in fields:
            assert len(data["challenges"]) == 6
            return dict(recommendation="Hacer una prueba.", experiment="Comparar resultados.")
        if "failure" in fields:
            return dict(approved=True, failure="none")
        return {key: key == "approved" for key in fields}

    board = orchestrate(ROOT, GOAL, chat=chat)["board"]
    assert board["status"] == "reviewed"
    assert not board["open_issues"]
    trials = board["synthesis"]["experiment"].splitlines()
    assert trials[:-1] == [v["tests"][0] for v in board["positions"].values()]
    assert trials[-1] == "Comparar resultados."
    assert {(r["author"], r["target"]) for r in board["challenges"]} == set(permutations(MEMBERS, 2))
    for row in board["challenges"]:
        assert row["proposal"] == board["positions"][row["target"]]["proposal"]


def test_failed_audit_only_exposes_editorial_preview():
    def chat(model, prompt, data, fields):
        if "proposal" in fields:
            return dict(proposal="Propuesta sin auditar", assumption="¿Funciona?")
        if "stance" in fields:
            return dict(stance="condition", reason="¿Es viable?")
        if "recommendation" in fields:
            return dict(recommendation="Recomendación sin auditar", experiment="Medir.")
        return dict(approved=False, failure="unsupported")

    plan = orchestrate(ROOT, GOAL, plan=True)
    result = orchestrate(ROOT, GOAL, chat=chat)
    assert result["status"] == "review_failed"
    assert result["preview_challenges"] == plan["preview_challenges"]
    assert len(plan["preview_challenges"]) == 6
    assert "sin auditar" not in str(result)
    assert "challenges" not in result["board"]
