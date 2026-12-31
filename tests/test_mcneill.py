import shutil
from pathlib import Path

from brainforge.advice import ask
from brainforge.boards import Catalog
from brainforge.evaluation import evaluate
from brainforge.orchestration import orchestrate

ROOT = Path(__file__).resolve().parents[1] / "brains"


def test_mcneill_documentary_cases(tmp_path):
    target = tmp_path / "mcneill"
    shutil.copytree(ROOT / "mcneill", target, ignore=shutil.ignore_patterns("imports"))
    report = evaluate(Catalog(target), "mcneill")
    assert report["passed"] == report["total"] >= 11


def test_interview_is_editorial_and_withheld_for_signed_only():
    catalog = Catalog(ROOT / "mcneill")
    question = "¿Qué conviene automatizar?"
    result = ask(catalog, "mcneill", question)
    evidence = result["analyses"][0]["evidence"]
    assert any(e.get("source_type") == "interview" and e["kind"] == "commentary"
               for e in evidence)
    signed = ask(catalog, "mcneill", question, signed_only=True)
    assert signed["withheld"] == ["automate"]
    assert not signed["analyses"]


def test_operations_board():
    objective = "¿Qué pasos podemos eliminar antes de automatizar con infraestructura de IA sin perjudicar al cliente?"
    result = orchestrate(ROOT, objective, plan=True)
    assert set(result["selected"]) == {"mcneill", "jensen", "bezos"}
    assert "delete" in result["selected"]["mcneill"]["cases"]
