import json
import shutil

import pytest

from brainforge import consolidation as c
from brainforge.boards import Catalog
from brainforge.discovery import EXTRACT
from brainforge.importers.youtube_importer import YouTubeImporter
from brainforge.pipelines.youtube import forge_asset


@pytest.fixture
def sample(monkeypatch, tmp_path):
    (tmp_path / "demo.json").write_text(json.dumps(
        dict(name="Demo", topics=["capacity"], sources=["readme.md"], question="Why?")))
    catalog = Catalog(tmp_path)
    monkeypatch.setattr(c, "inventory", lambda *args: {
        "capacity": {"name": "Capacity", "principle": "Measure first", "origin": "editorial",
                     "sources": ["https://youtu.be/33333333333?t=20"]}})
    return catalog


def add(sample, video, text=None):
    def download(key, folder, track, automatic):
        raw = folder / "source.json3"
        raw.write_text(json.dumps({"events": [
            {"tStartMs": 31000, "segs": [{"utf8": text or f"Check resource capacity at this particular site {video}"}]}]}))
        return {"id": key, "title": "Demo", "channel": key}, raw

    root = sample.root / "assets/imports"
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("brainforge.importers.youtube_importer._download", download)
        transcript = YouTubeImporter().import_transcript(
            f"https://youtu.be/{video}", root=root, automatic=True)
        forge_asset(transcript, "sample")
        return transcript.parent


def chat(model, prompt, data, fields):
    if prompt == EXTRACT:
        return {"patterns": [{"id": 0, "principle": "Check capacity."}]}
    if prompt == c.CLASSIFY:
        text = data["passages"][0]["text"]
        relation = "challenges" if "opposite" in text else "supports"
        return {"links": [{"i": 0, "rule": "capacity", "relation": relation}]}
    if prompt == c.VERIFY:
        return {"accepted": [0]}
    if prompt == c.BLIND:
        return {k: {"anchor": pair["text"], "verdict": "challenges" if "opposite" in pair["text"]
                    else "supports"} for k, pair in data.items()}
    pytest.fail("unexpected inference")


def test_add_correct_remove_and_restore(sample):
    add(sample, "33333333333")
    result = c.consolidate(sample, "demo", chat=chat)
    directory = sample.root / "assets/imports/consolidation/demo"
    assert result["model_calls"] == 4 and result["sources"] == 1
    original = c.current(directory)
    assert original["state"]["models"]["capacity"]["additional_support_videos"] == []
    assert c.consolidate(sample, "demo", chat=None)["status"] == "unchanged"
    earlier = add(sample, "11111111111")
    inserted = c.consolidate(sample, "demo", chat=chat)
    assert inserted["changes"]["added"] == ["11111111111"]
    assert inserted["reused"] == 1 and inserted["model_calls"] == 4
    assert c.current(directory)["state"]["models"]["capacity"]["additional_support_videos"] == ["11111111111"]
    shutil.rmtree(earlier)
    add(sample, "11111111111", "An opposite result in precisely the same conditions")
    updated = c.consolidate(sample, "demo", chat=chat)
    assert updated["changes"]["changed"] == ["11111111111"]
    assert updated["reused"] == 1
    rule = c.current(directory)["state"]["models"]["capacity"]
    assert rule["review"] == "conflict_review" and len(rule["matches"]) == 2
    shutil.rmtree(earlier)
    removed = c.consolidate(sample, "demo", chat=None)
    assert removed["changes"]["removed"] == ["11111111111"]
    assert c.current(directory)["state"]["models"] == original["state"]["models"]
    assert c.current(directory)["state"]["parent"] == updated["revision"]
    assert c.read(directory / "history" / (result["revision"] + ".json")) == original
    assert len(list((directory / "history").glob("*.json"))) == 4


def test_no_commit_after_inference_failure(sample):
    add(sample, "22222222222")
    result = c.consolidate(sample, "demo", chat=chat)
    add(sample, "33333333333")

    def interrupted(*args):
        if args[1] == c.VERIFY:
            raise TimeoutError()
        return chat(*args)

    with pytest.raises(TimeoutError):
        c.consolidate(sample, "demo", chat=interrupted)
    assert c.current(sample.root / "assets/imports/consolidation/demo")["revision"] == result["revision"]
    assert c.consolidate(sample, "demo", chat=chat)["model_calls"] == 2


def test_empty_after_removal_and_tamper(sample):
    folder = add(sample, "00000000000")
    c.consolidate(sample, "demo", chat=chat)
    shutil.rmtree(folder)
    result = c.consolidate(sample, "demo", chat=None)
    assert result["links"] == result["windows"] == 0
    path = sample.root / "assets/imports/consolidation/demo/current.json"
    state = c.read(path)
    state["state"]["models"] = {}
    c.save(path, state)
    with pytest.raises(ValueError, match="integrity"):
        c.consolidate(sample, "demo", chat=None)


def test_lock_is_exclusive(sample):
    with c._writer(sample.root / "assets/imports/consolidation/demo"):
        with pytest.raises(ValueError, match="active"):
            c.consolidate(sample, "demo", chat=None)


def test_review_can_veto_or_reject_invalid_citation():
    def review(stage, prompt, data, fields):
        if stage == "check":
            return {"accepted": []}
        return {"links": [{"i": 0, "rule": "capacity", "relation": "qualifies"}]}
    args = ([{"text": "sample"}], [0], {"capacity": "example"})
    assert c.classify(*args, review) == []
    with pytest.raises(ValueError):
        c.classify(*args, lambda *a: {"links": [{"i": -1, "rule": "capacity", "relation": "supports"}]})


def test_blind_review_must_agree_and_locate_an_exact_anchor():
    text = "This is a passage about observing demand before scaling up"
    edge = {"position": 0, "rule": "demand", "relation": "supports"}

    def check(anchor, verdict):
        def call(stage, prompt, data, fields):
            assert "relation" not in data["0"]
            return {"0": {"anchor": anchor, "verdict": verdict}}
        return c.crosscheck([{"text": text}], [edge], {"demand": "Test demand"}, call)

    assert not check(text, "unrelated")
    assert not check(text + " extra", "supports")
    assert not check("observing demand", "supports")
    found, = check(text, "supports")
    assert text[found["anchor_start"]:found["anchor_end"]] == text


def test_edited_or_missing_candidate_source():
    candidate = {"anchors": [{"url": "old", "text_sha256": "abc"}],
                 "sources": ["old"], "origin": "candidate"}
    item = c.summarize({"demo": candidate}, {}, [])["demo"]
    assert item["missing_anchors"] == ["old"]
    assert item["review"] == "source_changed"


def test_if_source_changes_during_inference_no_publication(sample):
    folder = add(sample, "44444444444")

    def interrupted(*args):
        if args[1] == c.BLIND:
            shutil.rmtree(folder)
        return chat(*args)

    with pytest.raises(ValueError, match="changed during"):
        c.consolidate(sample, "demo", chat=interrupted)
    assert not (sample.root / "assets/imports/consolidation/demo/current.json").exists()


def test_partial_bundle_is_not_misread_as_a_removal(sample):
    folder = add(sample, "77777777777")
    original = c.consolidate(sample, "demo", chat=chat)
    (folder / "evidence.json").unlink()
    with pytest.raises(ValueError, match="Incomplete import"):
        c.consolidate(sample, "demo", chat=None)
    assert c.current(sample.root / "assets/imports/consolidation/demo")["revision"] == original["revision"]
