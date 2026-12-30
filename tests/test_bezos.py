import json
import shutil
from pathlib import Path

from brainforge.advice import ask
from brainforge.boards import Catalog
from brainforge.cli.main import main
from brainforge.concepts import inspect_graph
from brainforge.deliberation import deliberate
from brainforge.evaluation import evaluate

ROOT = Path(__file__).resolve().parents[1] / "brains"
BEZOS = Catalog(ROOT / "bezos")
JENSEN = Catalog(ROOT / "jensen")


def test_signed_corpus_and_decision_conditions():
    graph = inspect_graph(BEZOS, "bezos", signed_only=True)
    assert len(graph["models"]) == 8
    assert len(graph["evidence"]) == 16
    assert len({url.split("#")[0] for url in graph["evidence"]}) == 6
    assert all(item["kind"] == "signed_article" for item in graph["evidence"].values())
    comparison, = graph["comparisons"]
    assert comparison["status"] == "different_context"
    assert comparison["left"]["subject"] == "decisión"
    assert comparison["left"]["conditions"] != comparison["right"]["conditions"]


def test_suite_and_tampered_source(tmp_path):
    root = tmp_path / "bezos"
    shutil.copytree(BEZOS.root, root, ignore=shutil.ignore_patterns("imports"))
    catalog = Catalog(root)
    result = evaluate(catalog, "bezos")
    assert result["total"] == result["passed"] == 11
    source = root / "assets/research/cartas.md"
    source.write_text(source.read_text().replace("Las decisiones reversibles", "Las decisiones"))
    answer = ask(catalog, "bezos", "Piloto para clientes", signed_only=True)
    assert answer["status"] == "partial" and answer["withheld"] == ["reversibility"]
    assert [a["case"] for a in answer["analyses"]] == ["customer"]
    assert set(evaluate(catalog, "bezos")["vs_baseline"]["regressions"]) == {
        "_graph", "reversibility", "pilot"}


def test_signed_board_rejects_unverified_source_before_inference(capsys):
    main(["--catalog", str(JENSEN.root), "deliberate", "Latencia para clientes",
          "--include-catalog", str(BEZOS.root), "--signed-only"])
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "insufficient_evidence"
    assert result["withheld"] == {"jensen": "requires_signed_sources"}
    assert "synthesis" not in result


def test_dual_documentary_board_preserves_distinct_cases_and_sources():
    def chat(model, prompt, data, fields):
        if "proposal" in fields:
            return {"proposal": "Comparar tareas.", "assumption": "¿Mejora el resultado?"}
        if "stance" in fields:
            return {"stance": "condition", "reason": "Medir ambas variables."}
        if "recommendation" in fields:
            return {"recommendation": "Probar primero.", "experiment": "Comparar con el flujo actual."}
        return {"approved": True, "failure": "none"} if "failure" in fields else {
            k: k == "approved" for k in fields}

    result = deliberate(JENSEN, "Infraestructura y experiencia del cliente",
                        additional=[BEZOS], signed_only=True, chat=chat)
    assert result["status"] == "reviewed"
    assert len(result["open_issues"]) == 2
    for member, case in [("jensen", "capacity"), ("bezos", "customer")]:
        row = result["positions"][member]
        assert row["cases"] == [case]
        expected = ask(Catalog(ROOT / member), member, result["objective"], signed_only=True)
        assert row["evidence"] == expected["analyses"][0]["evidence"]


def test_unsigned_fallback_cannot_join_a_signed_board():
    demo = Catalog(ROOT.parent / "examples/board")
    result = deliberate(BEZOS, "Clientes", members=("bezos", "ventas"), additional=[demo],
                        signed_only=True)
    assert result["eligible"] == ["bezos"]
    assert result["withheld"] == {"ventas": "requires_signed_sources"}
    assert result["status"] == "insufficient_evidence"
