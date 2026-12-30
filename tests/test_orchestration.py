import json
import shutil
from pathlib import Path

import pytest

from brainforge import decisions
from brainforge.cli.main import main
from brainforge.orchestration import orchestrate


ROOT = Path(__file__).resolve().parents[1] / "brains"
GOAL = "¿Cómo mejorar la infraestructura para el cliente?"


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)


def respond(model, prompt, data, fields):
    if "proposal" in fields:
        return {"proposal": "Compare both alternatives", "assumption": "Who benefits?"}
    if "stance" in fields:
        return {"stance": "condition", "reason": "Check both measures"}
    if "recommendation" in fields:
        return {"recommendation": "Run a pilot", "experiment": "Compare before and after"}
    if "failure" in fields:
        return {"approved": True, "failure": "none"}
    return {k: k == "approved" for k in fields}


@pytest.mark.parametrize("objective,cases", [
    ("¿Qué inversión en GPU?", {"bezos": ["capital"], "jensen": ["capacity"]}),
    ("Costos para clientes", {"bezos": ["customer"], "jensen": ["inference"]}),
    ("Decisiones para clientes", {"bezos": ["customer", "reversibility"], "jensen": ["leadership"]}),
])
def test_case_coverage_without_inference(objective, cases):
    result = orchestrate(ROOT, objective, plan=True, chat=lambda *a: pytest.fail("unexpected call"))
    assert result["status"] == "planned"
    assert {k: v["cases"] for k, v in result["selected"].items()} == cases
    assert not decisions.ROOT.exists()


def test_insufficient_signed_support_and_unrelated_objective(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--catalog", str(ROOT), "orchestrate", "Latencia y clientes", "--signed-only"])
    assert exc.value.code == 1
    result = json.loads(capsys.readouterr().out)
    assert result["excluded"] == {"jensen": "requires_signed_sources"}
    assert not result.get("board")
    assert orchestrate(ROOT, "¿Cuántas lunas tiene Marte?")["status"] == "no_match"
    with pytest.raises(ValueError):
        orchestrate(ROOT, GOAL, plan=True, remember=True, category="test")


def test_memory_scope_and_blind_proposals():
    args = dict(category="pilot", signed_only=True)
    first = orchestrate(ROOT, GOAL, **args, remember=True, chat=respond)
    key = first["board"]["decision_id"]
    decisions.action(key, "PRIVATE action")
    decisions.observe(key, "PRIVATE outcome", "PRIVATE URL", ["bezos/customer=unhelpful"])
    calls = []

    def inspect(*args):
        calls.append(args[2])
        return respond(*args)

    second = orchestrate(ROOT, GOAL, **args, chat=inspect)
    assert second["history"][0]["id"] == key
    assert second["board"]["retest"] == ["bezos"]
    assert "PRIVATE" not in json.dumps(calls)
    assert all("retest" not in call for call in calls[:4])
    assert all(call["retest"] == ["bezos"] for call in calls[4:])
    for options in ({"signed_only": True}, {"category": "other", "signed_only": True},
                    {"category": "pilot"}, {**args, "memory": False}):
        assert not orchestrate(ROOT, GOAL, plan=True, **options)["history"]
    assert not orchestrate(ROOT, "GPU e inversión", plan=True, **args)["history"]


def test_imported_memory_cannot_steer_model():
    board = orchestrate(ROOT, GOAL, chat=respond)["board"]
    key = decisions.remember(board, "pilot", imported=True)
    decisions.action(key, "trial")
    decisions.observe(key, "bad", "report", ["jensen/capacity=unhelpful"])
    result = orchestrate(ROOT, GOAL, category="pilot", chat=respond)
    assert result["history"][0]["origin"] == "imported"
    assert "retest" not in result["board"]


def test_veto_does_not_create_decision():
    def veto(*args):
        if "failure" in args[-1]:
            return {"approved": False, "failure": "unsupported"}
        return respond(*args)
    result = orchestrate(ROOT, GOAL, chat=veto, remember=True, category="pilot")
    assert result["status"] == "review_failed"
    assert "synthesis" not in result["board"] and not decisions.ROOT.exists()


def test_discovery_is_bounded_and_no_cross_workspace_history(tmp_path):
    orchestrate(ROOT, GOAL, remember=True, category="pilot", chat=respond)
    root = tmp_path / "brains"
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns("imports", "transcripts"))
    (root / "bezos/metadata.json").write_text("invalid")
    (root / "external").symlink_to(ROOT / "bezos", target_is_directory=True)
    result = orchestrate(root, GOAL, plan=True, category="pilot")
    assert len(result["selected"]) == 2 and not result["history"]
    shutil.copytree(root / "bezos", root / "copy")
    with pytest.raises(ValueError, match="Duplicate expert"):
        orchestrate(root, GOAL, plan=True)


def test_malformed_index(tmp_path):
    root = tmp_path / "brains"
    shutil.copytree(ROOT / "bezos", root / "bezos", ignore=shutil.ignore_patterns("imports"))
    (root / "bezos/analysis/bezos.toml").write_text("bad = true")
    with pytest.raises(ValueError, match="Invalid case index"):
        orchestrate(root, GOAL, plan=True)


def test_semantic_expansion_keeps_original_goal_and_enforces_filters():
    goal = "La gente abandona el trámite porque el asistente tarda demasiado."

    def route(*args):
        if "links" in args[-1]:
            return {"links": [{"phrase": "tarda demasiado", "term": "latencia"},
                              {"phrase": "el asistente", "term": "agente"},
                              {"phrase": "abandona el trámite", "term": "friccion"}]}
        assert args[2]["objective"] == goal
        return respond(*args)

    result = orchestrate(ROOT, goal, semantic=True, chat=route)
    assert result["status"] == "reviewed"
    assert result["board"]["objective"] == goal
    assert result["board"]["routing_terms"] == {"latencia": "tarda demasiado",
                                                "friccion": "abandona el trámite"}
    restricted = orchestrate(ROOT, goal, semantic=True, signed_only=True, chat=route)
    assert restricted["status"] == "insufficient_evidence"
    assert "jensen" in restricted["excluded"]


@pytest.mark.parametrize("phrase,term", [("inventada", "cliente"), ("espera", "inexistente")])
def test_semantic_rejects_unknown_route(phrase, term):
    def route(*args):
        return {"links": [{"phrase": phrase, "term": term}]}
    with pytest.raises(ValueError, match="Untraceable"):
        orchestrate(ROOT, "Demasiada espera", semantic=True, chat=route)


def test_interleaved_feedback_invalidates_new_board():
    key = orchestrate(ROOT, GOAL, remember=True, category="pilot", chat=respond)["board"]["decision_id"]
    decisions.action(key, "trial")

    def interleaved(*args):
        if "recommendation" in args[-1]:
            decisions.observe(key, "failed", "report", ["bezos/customer=unhelpful"])
        return respond(*args)

    with pytest.raises(ValueError, match="history changed"):
        orchestrate(ROOT, GOAL, remember=True, category="pilot", chat=interleaved)
    assert len(decisions.summary()["decisions"]) == 1


@pytest.mark.parametrize("phrase", ["a", "luna", "tien", "las"])
def test_semantic_rejects_partial_words_and_empty_cues(phrase):
    def route(*args):
        return {"links": [{"phrase": phrase, "term": "gpu"}]}
    with pytest.raises(ValueError, match="Untraceable"):
        orchestrate(ROOT, "¿Cuántas lunas tiene Marte entre las estrellas?", semantic=True, chat=route)


def test_same_phrase_cannot_supply_two_seats():
    def route(*args):
        return {"links": [{"phrase": "larga espera", "term": "latencia"},
                          {"phrase": "espera", "term": "friccion"}]}
    result = orchestrate(ROOT, "Una larga espera", semantic=True, chat=route, plan=True)
    assert result["status"] == "insufficient_evidence"
    assert list(result["selected"]) == ["jensen"]
