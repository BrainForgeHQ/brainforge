import json

import pytest

from brainforge.candidates import candidates
from brainforge.importers.youtube_importer import YouTubeImporter


def test_local_review_only(tmp_path, monkeypatch):
    quote = "The cost of inference depends on the number of tokens generated."
    text = "start of a window. How does inference work? " + quote + " Incomplete inference"

    def download(key, folder, track, automatic):
        raw = folder / "sample.json3"
        raw.write_text(json.dumps({"events": [{"tStartMs": 32500, "segs": [{"utf8": text}]}]}))
        return {"id": key, "title": "Demo"}, raw

    monkeypatch.setattr("brainforge.importers.youtube_importer._download", download)
    YouTubeImporter().import_transcript("https://youtu.be/12345678901",
                                       root=tmp_path / "assets/imports", automatic=True)
    row, = candidates(tmp_path, "inference tokens")
    assert row["candidate"] == quote
    assert row["speaker"] == "unverified"
    assert row["status"] == "needs_review"
    assert row["context"][row["offset"]:].startswith(quote)
    assert row["source"].endswith("?t=32")
    assert not candidates(tmp_path, "incomplete")
    with pytest.raises(ValueError):
        candidates(tmp_path, "")
