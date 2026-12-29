import json
import shutil
from pathlib import Path

import pytest

from brainforge.advice import ask
from brainforge.boards import Catalog
from brainforge.concepts import audit, compare_edges, inspect_graph
from brainforge.semantic import reason


ROOT = Path(__file__).resolve().parents[1] / "brains/jensen"
CAT = Catalog(ROOT)


def test_graph_evidence_and_context():
    graph = inspect_graph(CAT, "jensen")
    assert len(graph["models"]) == 9
    assert len(graph["concepts"]) == 37
    assert len(graph["edges"]) == 27
    assert len({e["source"] for e in graph["edges"]}) == 22
    assert all(e["source"] in graph["evidence"] for e in graph["edges"])
    pair, = graph["comparisons"]
    assert pair["status"] == "different_context"
    assert pair["left"]["conditions"] != pair["right"]["conditions"]
    assert ask(CAT, "jensen", "inferencia")["status"] == "supported"


def test_depth_filter_and_signed_mode():
    direct = inspect_graph(CAT, "jensen", concept="agentes")
    expanded = inspect_graph(CAT, "jensen", concept="agentes", depth=2)
    assert "latencia" not in direct["concepts"]
    assert "latencia" in expanded["concepts"]
    assert not inspect_graph(CAT, "jensen", concept="astronomía")["models"]
    signed = inspect_graph(CAT, "jensen", signed_only=True)
    assert set(signed["models"]) == {"capacity"}
    assert all(n["kind"] == "signed_article" for n in signed["evidence"].values())
    with pytest.raises(ValueError):
        inspect_graph(CAT, "jensen", depth=5)


def test_opposition_needs_matching_scope_and_direction():
    a = dict(subject="A", relation="increases", object="B", conditions={"year": "2025"})
    b = dict(a, polarity=False)
    assert compare_edges(a, b) == "possible_contradiction"
    assert compare_edges(a, dict(b, conditions={"year": "2026"})) == "different_context"
    assert compare_edges(a, dict(b, conditions={})) == "missing_context"
    assert compare_edges(a, dict(b, subject="B", object="A")) == "unrelated"
    assert compare_edges(a, a) == "same_direction"


def test_conflict_withholds_advice_and_model_answer(tmp_path):
    shutil.copy(ROOT / "jensen.json", tmp_path)
    shutil.copytree(ROOT / "analysis", tmp_path / "analysis")
    shutil.copytree(ROOT / "assets/research", tmp_path / "assets/research")
    path = tmp_path / "analysis/jensen.graph.json"
    data = json.loads(path.read_text())
    for edge in data["edges"]:
        if edge.get("polarity") is False:
            edge["conditions"] = {"electricidad": "limitada"}
    path.write_text(json.dumps(data))
    catalog = Catalog(tmp_path)
    response = ask(catalog, "jensen", "inferencia")
    assert not response["analyses"]
    assert response["conflicts"][0]["status"] == "possible_contradiction"
    assert ask(catalog, "jensen", "liderazgo")["status"] == "supported"

    def fake(model, prompt, payload, fields):
        if "keywords" in fields:
            return {"keywords": "electricity"}
        i = next(row["id"] for row in payload["cards"] if "abundante" in row["content"])
        return {"ids": [i]}

    result = reason(catalog, "jensen", "inferencia", model="test", chat=fake)
    assert result["status"] == "conflict_review"
    assert "application" not in result


def test_semantic_review_keeps_both_sources_and_deduplicates_pairs():
    def mock(*args):
        return dict(status="possible_contradiction", explanation="Revisar las condiciones.")

    graph = inspect_graph(CAT, "jensen")
    result = audit(graph, "fake", mock)
    pairs = {tuple(f["sources"]) for f in result["review_required"]}
    assert len(pairs) == result["pairs_checked"] == 22
    assert all(a != b and a in graph["evidence"] and b in graph["evidence"] for a, b in pairs)
