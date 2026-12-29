from pathlib import Path

import pytest

from brainforge.boards import Catalog
from brainforge.semantic import reason, local_chat

CATALOG = Catalog(Path(__file__).resolve().parents[1] / "brains/jensen")


def answer(ids):
    return dict(basis="Evidencia", application="Experimento", limitation="Limitación", ids=ids)


def test_semantic_signed_filter():
    def fake(model, prompt, data, fields):
        assert all(c["kind"] == "signed_article" for c in data["cards"])
        if "answer" in data:
            assert len(data["cards"]) == 1
            return {"approved": True}
        return answer([0])

    result = reason(CATALOG, "jensen", "consumo eléctrico", signed_only=True, model="test", chat=fake)
    assert result["status"] == "generated"
    assert result["evidence"][0]["url"].startswith("https://blogs.nvidia.com/")


@pytest.mark.parametrize("ids", [[], [True], [-1], [900], [0, 0], ["0"]])
def test_no_unsupported_references(ids):
    result = reason(CATALOG, "jensen", "demo", signed_only=True,
                    model="test", chat=lambda *args: answer(ids))
    assert result["status"] == "insufficient_evidence"
    assert "basis" not in result


def test_failed_review_withholds_answer():
    replies = iter([answer([0]), {"approved": False}])
    result = reason(CATALOG, "jensen", "demo", signed_only=True,
                    model="test", chat=lambda *args: next(replies))
    assert result["status"] == "review_failed" and not result["evidence"]


def test_speaker_filter(monkeypatch):
    rows = [{"speaker": speaker, "text": "A synthetic example with many CUDA libraries for developers.",
             "kind": "publisher_aligned", "url": speaker} for speaker in ("Lex Fridman", "Jensen Huang")]
    monkeypatch.setattr("brainforge.semantic.attributed", lambda root: rows)
    replies = iter([{"keywords": "CUDA"}, answer([0]), {"approved": True}])
    result = reason(CATALOG, "jensen", "programación", speaker_only=True,
                    model="test", chat=lambda *args: next(replies))
    assert [r["speaker"] for r in result["evidence"]] == ["Jensen Huang"]


def test_no_cloud_model():
    with pytest.raises(ValueError):
        local_chat("example:cloud", "", {}, {})


@pytest.mark.parametrize("marker,expected", [("[0, 1]", "generated"), ("(ids: 0, 3)", "insufficient_evidence")])
def test_inline_citations(marker, expected):
    replies = iter([{**answer([0, 1]), "basis": marker + " Prueba."}, {"approved": True}])
    result = reason(CATALOG, "jensen", "prueba", signed_only=True,
                    model="test", chat=lambda *args: next(replies))
    assert result["status"] == expected
    if expected == "generated":
        assert result["basis"] == "Prueba."
        assert [e["id"] for e in result["evidence"]] == [0, 1]


def test_singular_plural_retrieval_and_no_fallback(monkeypatch):
    record = {"speaker": "Jensen Huang", "url": "sample", "kind": "publisher_aligned",
              "text": "A synthetic sample about developers working on different systems."}
    monkeypatch.setattr("brainforge.semantic.attributed", lambda root: [record])
    replies = iter([{"keywords": "developer"}, answer([0]), {"approved": True}])
    result = reason(CATALOG, "jensen", "prueba", speaker_only=True, model="test",
                    chat=lambda *args: next(replies))
    assert result["status"] == "generated"
    result = reason(CATALOG, "jensen", "prueba", speaker_only=True, model="test",
                    chat=lambda *args: {"keywords": "astronomy"})
    assert result["status"] == "insufficient_evidence"


def test_mixed_search_omits_single_word_matches(monkeypatch):
    rows = [{"speaker": "Jensen Huang", "kind": "publisher_aligned", "url": word,
             "text": f"Here is a long synthetic example of a database {word}."}
            for word in ("architecture", "bottleneck")]
    monkeypatch.setattr("brainforge.semantic.attributed", lambda root: rows)

    def fake(model, prompt, data, fields):
        if "keywords" in fields:
            return {"keywords": "database bottleneck"}
        aligned = [c for c in data["cards"] if c["kind"] == "publisher_aligned"]
        assert len(aligned) == 1 and "bottleneck" in aligned[0]["content"]
        return answer([])

    reason(CATALOG, "jensen", "demora", model="test", chat=fake)
