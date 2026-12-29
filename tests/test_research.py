import json
import re
from pathlib import Path

from brainforge.boards import Catalog
from brainforge.cli.main import main
from brainforge.research import research
from examples.import_jensen_corpus import rebuild


JENSEN = Path(__file__).resolve().parents[1] / "brains/jensen"


def test_curated_search_and_board():
    catalog = Catalog(JENSEN)
    notes = research(catalog, "Costo de inferencia y razonamiento", expert_id="jensen")
    assert [r["url"] for r in notes["results"]] == [
        "https://youtu.be/Hrbq66XqtCo?t=2079",
        "https://youtu.be/k-xtmISBCNE?t=128",
    ]
    result = catalog.board("¿Cómo enseñar liderazgo y toma de decisiones?")
    assert "Jodi Shelton" in result["members"][0]["evidence"]["quote"]
    assert research(catalog, "astronomía", expert_id="jensen")["status"] == "no_match"


def test_source_coverage():
    root = JENSEN / "assets/research"
    urls = (root / "urls.txt").read_text().splitlines()
    cited = re.findall(r"youtu\.be/([\w-]+)\?t=\d+", (root / "conversaciones.md").read_text())
    assert len(set(cited)) == 14
    assert set(cited) | {"tsQB0n0YV3k"} == {u[-11:] for u in urls}


def test_cli_transcripts(tmp_path, capsys):
    (tmp_path / "test.json").write_text(json.dumps({
        "name": "demo", "topics": ["power"], "sources": ["notes.md"], "question": "?"
    }))
    folder = tmp_path / "assets/imports/demo"
    folder.mkdir(parents=True)
    rows = [{"title": "demo", "channel": "demo", "source": f"https://youtu.be/12345678901?t={i}",
             "caption_type": "automatic", "statement": text}
            for i, text in enumerate(["power", "tokens and power"])]
    (folder / "evidence.json").write_text(json.dumps(rows))
    main(["--catalog", str(tmp_path), "research", "--transcripts", "power tokens"])
    results = json.loads(capsys.readouterr().out)["results"]
    assert len(results) == 1
    assert results[0]["url"].endswith("?t=1")
    assert results[0]["speaker"] == "unverified"


def test_rebuild_deduplicates_unavailable_urls(tmp_path, monkeypatch):
    folder = tmp_path / "assets/research"
    folder.mkdir(parents=True)
    (folder / "urls.txt").write_text("https://youtu.be/12345678901\n" * 2)

    def unavailable(*args, **kwargs):
        raise ValueError("Private video")

    monkeypatch.setattr("examples.import_jensen_corpus.YouTubeImporter.import_transcript", unavailable)
    report = rebuild(tmp_path)
    assert len(report["unavailable"]) == 1
    assert not report["sources"]
