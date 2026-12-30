import json
import shutil
from pathlib import Path

import pytest

from brainforge.boards import Catalog
from brainforge.strategy import FIELDS, strategy


ROOT = Path(__file__).resolve().parents[1] / "brains/jensen"
CAT = Catalog(ROOT)
QUESTION = "¿Cómo reducir la latencia de agentes y el costo de inferencia?"


def draft():
    return {"aportes": [{"modelo": "agents", "aplicacion": "Aislar tiempos de espera."},
                        {"modelo": "inference", "aplicacion": "Comparar costo por tarea."}],
            **dict.fromkeys(FIELDS, "Texto de prueba")}


def test_compose_only_from_reviewed_models():
    def chat(model, prompt, data, fields):
        if "approved" in fields:
            assert set(data["modelos"]) == {"agents", "inference"}
            return {"approved": True}
        assert set(data["modelos"]) == {"agents", "inference"}
        answer = draft()
        answer["aportes"] = {p["modelo"]: p["aplicacion"] for p in answer["aportes"]}
        return answer
    result = strategy(CAT, "jensen", QUESTION, chat=chat)
    assert result["status"] == "generated"
    assert set(result["strategy"]) == set(FIELDS)
    agents, inference = result["analyses"]
    assert agents["case"] == "agents" and len(agents["evidence"]) == 3
    assert inference["case"] == "inference" and len(inference["evidence"]) == 4
    assert all(a["boundary"] and a["principle"] for a in result["analyses"])


@pytest.mark.parametrize("change", [
    lambda d: d["aportes"].pop(),
    lambda d: d["aportes"][1].update(modelo="agents"),
    lambda d: d["aportes"][1].update(modelo="candidate-x"),
    lambda d: d.update(riesgo="https://invented.example"),
    lambda d: d.update(experimento=" "),
])
def test_invalid_strategy_is_not_exposed(change):
    answer = draft()
    change(answer)
    result = strategy(CAT, "jensen", QUESTION, chat=lambda *a: answer)
    assert result["status"] == "review_failed"
    assert not result["analyses"] and "strategy" not in result


def test_review_veto_and_abstention():
    replies = iter([draft(), {"approved": False}])
    result = strategy(CAT, "jensen", QUESTION, chat=lambda *a: next(replies))
    assert result["status"] == "review_failed" and "strategy" not in result
    assert strategy(CAT, "jensen", "Marte", chat=lambda *a: {"aportes": []})[
        "status"] == "insufficient_evidence"


def test_signed_evidence_and_conflicts_stop_before_generation(tmp_path):
    def offline(*a):
        pytest.fail("Unexpected generation")
    signed = strategy(CAT, "jensen", QUESTION, signed_only=True, chat=offline)
    assert signed["status"] == "insufficient_evidence"
    assert set(signed["withheld"]) == {"agents", "inference"}
    shutil.copy(ROOT / "jensen.json", tmp_path)
    for name in ("analysis", "assets/research"):
        shutil.copytree(ROOT / name, tmp_path / name)
    path = tmp_path / "analysis/jensen.graph.json"
    data = json.loads(path.read_text())
    for edge in data["edges"]:
        if edge.get("polarity") is False:
            edge["conditions"] = {"electricidad": "limitada"}
    path.write_text(json.dumps(data))
    result = strategy(Catalog(tmp_path), "jensen", QUESTION, chat=offline)
    assert result["status"] == "conflict_review"
    assert result["withheld"] == ["inference"] and result["conflicts"]


def test_missing_required_model_and_invented_threshold():
    result = strategy(CAT, "jensen", QUESTION + " ¿Comprar GPU?", chat=lambda *a: draft())
    assert result["status"] == "review_failed"
    answer = dict(draft(), criterio_de_cambio="Comprar si mejora 10%")
    assert strategy(CAT, "jensen", QUESTION, chat=lambda *a: answer)["status"] == "review_failed"


def test_strategy_evaluation_isolated(tmp_path, monkeypatch):
    from brainforge.evaluation import evaluate

    shutil.copy(ROOT / "jensen.json", tmp_path)
    for name in ("analysis", "assets/research", "evaluation"):
        shutil.copytree(ROOT / name, tmp_path / name)

    def respond(catalog, expert, question, **kwargs):
        def chat(model, prompt, data, fields):
            if "approved" in fields:
                return {"approved": True}
            if "Marte" in question:
                return {"aportes": []}
            assert data["restricciones_editoriales_obligatorias"]
            answer = draft()
            answer["aportes"].append({"modelo": "capacity", "aplicacion": "Medir saturación."})
            return answer
        return strategy(catalog, expert, question, chat=chat, **kwargs)

    monkeypatch.setattr("brainforge.evaluation.strategy", respond)
    check = evaluate(Catalog(tmp_path), "jensen", strategic=True)
    assert check["mode"] == "strategy" and check["passed"] == check["total"] == 4


def test_pending_challenge_blocks_required_model(monkeypatch):
    generation = {"state": {"models": {"agents": {"review": "conflict_review"}}}}
    monkeypatch.setattr("brainforge.strategy.current", lambda path: generation)
    result = strategy(CAT, "jensen", QUESTION, chat=lambda *a: pytest.fail("unexpected call"))
    assert result["status"] == "conflict_review" and result["withheld"] == ["agents"]


def test_changed_generation_invalidates_review(monkeypatch):
    generations = iter([{"revision": "one"}, {"revision": "two"}])
    monkeypatch.setattr("brainforge.strategy.current", lambda path: next(generations))
    replies = iter([draft(), {"approved": True}])
    with pytest.raises(ValueError, match="Evidence changed"):
        strategy(CAT, "jensen", QUESTION, chat=lambda *a: next(replies))


def test_semantic_selection_without_keyword_match():
    replies = iter([{"relevant": True}, draft(), {"approved": True}])
    answer = strategy(CAT, "jensen", "¿Cómo reducir la espera por petición sin pagar más?",
                      chat=lambda *a: next(replies))
    assert answer["status"] == "generated"
    assert len(answer["analyses"]) == 2
