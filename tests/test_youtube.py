import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from brainforge.boards import Catalog
from brainforge.cli.main import main
from brainforge.importers import youtube_importer as yt
from brainforge.pipelines.youtube import forge_asset

KEY = "PY6TSu3U1Rg"
URL = "https://youtu.be/" + KEY


@pytest.fixture
def calls(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    commands = []

    def download(command, cwd, **kwargs):
        commands.append(command)
        track = command[command.index("--sub-langs") + 1]
        events = [{"tStartMs": ms, "segs": [{"utf8": text}]}
                  for ms, text in [(100, "Alpha"), (2300, "Beta"), (31200, "Gamma")]]
        (cwd / f"video.{track}.json3").write_text(json.dumps({"events": events}))
        return SimpleNamespace(stdout=json.dumps({"id": KEY, "title": "Example"}))

    monkeypatch.setattr(yt.subprocess, "run", download)
    return commands


def test_cli_import_and_replay(calls, capsys):
    args = ["forge", "--brain", "sample", "--source", URL + "?si=example", "--auto-captions"]
    main(args)
    result = json.loads(capsys.readouterr().out)
    assert result["knowledge_units"] == result["evidence"] == 2
    assert "--write-auto-subs" in calls[0] and "--skip-download" in calls[0]
    assert calls[0][-1] == URL
    index = Path(result["index"])
    original = index.read_bytes()
    assert json.loads(original)[1]["source"] == URL + "?t=31"
    main(args)
    assert len(calls) == 1
    assert original == index.read_bytes()


def test_manual_track_and_tampering(calls, tmp_path):
    importer = yt.YouTubeImporter()
    path = importer.import_transcript("https://www.youtube.com/watch?v=" + KEY, root=tmp_path)
    assert "--write-subs" in calls[0] and "--write-auto-subs" not in calls[0]
    brain = forge_asset(path, "sample")
    first = brain.knowledge_units[0].evidence[0]
    assert first.content == "Alpha Beta"
    assert first.metadata["speaker"] == "unverified"
    assert first.metadata["start_ms"] == "100"
    path.write_text("changed")
    with pytest.raises(ValueError, match="Inconsistent"):
        importer.import_transcript(URL, root=tmp_path)


@pytest.mark.parametrize("url", ["file:///etc/passwd", "https://youtu.be.evil/" + KEY,
                                 "https://youtu.be/invalid", "https://youtube.com/watch"])
def test_reject_other_inputs(url):
    with pytest.raises(ValueError):
        yt.video_id(url)


def test_empty_track_is_not_published(tmp_path, monkeypatch):
    def empty(key, folder, track, automatic):
        raw = folder / "empty.json3"
        raw.write_text('{"events":[]}')
        return {"id": KEY, "title": "Test"}, raw

    monkeypatch.setattr(yt, "_download", empty)
    with pytest.raises(ValueError, match="No usable captions"):
        yt.YouTubeImporter().import_transcript(URL, root=tmp_path)
    assert not list(tmp_path.iterdir())


def test_jensen_sources_are_distinguishable():
    catalog = Catalog(Path(__file__).resolve().parents[1] / "brains" / "jensen")
    for objective, source in [("energía", "blogs.nvidia.com"), ("agentes", URL + "?t=385")]:
        member = catalog.board(objective)["members"][0]
        assert member["id"] == "jensen"
        assert source in member["evidence"]["quote"]
    assert catalog.board("astronomía")["status"] == "no_match"
