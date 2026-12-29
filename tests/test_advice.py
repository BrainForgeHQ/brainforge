import json
import shutil
import tomllib
from pathlib import Path

import pytest

from brainforge.advice import ask
from brainforge.boards import Catalog
from brainforge.cli.main import main


ROOT = Path(__file__).resolve().parents[1] / "brains/jensen"


def test_all_cases_have_matching_notes():
    catalog = Catalog(ROOT)
    cases = tomllib.loads((ROOT / "analysis/jensen.toml").read_text())["cases"]
    covered = set()
    for case in cases:
        response = ask(catalog, "jensen", case["terms"])
        assert response["status"] == "supported"
        answer = response["analyses"][0]
        assert answer["case"] == case["id"]
        assert answer["application"] and answer["evaluation"]
        for item in answer["evidence"]:
            paragraph = (ROOT / item["file"]).read_text().split("\n\n")[item["paragraph"] - 1]
            assert item["summary"] in paragraph and item["url"] in paragraph
            assert (item["kind"] == "signed_article") == item["url"].startswith("https://blogs.nvidia.com/")
            covered.add(item["url"])
    assert len(covered) == 22


def test_attribution_and_abstention():
    catalog = Catalog(ROOT)
    result = ask(catalog, "jensen", "liderazgo y cultura")
    assert {e["kind"] for e in result["analyses"][0]["evidence"]} == {
        "commentary", "unverified_speaker"}
    assert not ask(catalog, "jensen", "liderazgo", signed_only=True)["analyses"]
    assert ask(catalog, "jensen", "astronomía")["status"] == "no_match"
    with pytest.raises(ValueError):
        ask(catalog, "unknown", "liderazgo")


def test_signed_only_cli(capsys):
    main(["--catalog", str(ROOT), "ask", "--expert", "jensen", "--signed-only",
          "¿Cómo reducir la latencia de agentes antes de comprar GPU?"])
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "partial"
    assert result["withheld"] == ["agents"]
    assert [a["case"] for a in result["analyses"]] == ["capacity"]


def test_changed_source_disables_affected_case(tmp_path):
    shutil.copy(ROOT / "jensen.json", tmp_path)
    shutil.copytree(ROOT / "analysis", tmp_path / "analysis")
    folder = tmp_path / "assets/research"
    shutil.copytree(ROOT / "assets/research", folder)
    path = folder / "conversaciones.md"
    path.write_text(path.read_text().replace("memoria persistente", "otra memoria"))
    result = ask(Catalog(tmp_path), "jensen", "agentes")
    assert result["status"] == "insufficient_evidence"
    assert result["analyses"] == []


def test_board_advice_is_optional():
    catalog = Catalog(ROOT)
    assert "advice" not in catalog.board("agentes")["members"][0]
    result = catalog.board("latencia de agentes y GPU", with_advice=True)
    advice = result["members"][0]["advice"]
    assert [a["case"] for a in advice["analyses"]] == ["agents", "capacity"]
    demo = Catalog(ROOT.parents[1] / "examples/board")
    assert demo.board("clientes", with_advice=True)["members"][0]["advice"]["status"] == "not_configured"
