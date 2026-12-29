import json

import pytest

from brainforge import discovery as d
from brainforge.importers.youtube_importer import YouTubeImporter
from brainforge.pipelines.youtube import forge_asset


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    def download(key, folder, track, automatic):
        raw = folder / "track.json3"
        raw.write_text(json.dumps({"events": [
            {"tStartMs": 56000, "segs": [{"utf8": f"Check the resource constraint on site {key}."}]}
        ]}))
        return {"id": key, "title": "Demo", "channel": f"channel-{key}"}, raw

    monkeypatch.setattr("brainforge.importers.youtube_importer._download", download)
    for key in ["abcdefghijk", "12345678901", "09876543210"]:
        path = YouTubeImporter().import_transcript(
            f"https://youtu.be/{key}", root=tmp_path / "assets/imports", automatic=True)
        forge_asset(path, "demo")
    return tmp_path


def fake(model, prompt, data, fields):
    if prompt == d.EXTRACT:
        return {"patterns": [{"id": data[0]["id"], "principle": "Resource constraint"}]}
    if prompt == d.GROUP:
        return {"groups": [{"name": "Constraint", "ids": [0, 1, 2]}]}
    if prompt == d.SYNTHESIZE:
        return dict(name="Constraint", principle="Check the bottleneck.",
                    boundary="Assumes limited resources.", test="Measure again.", ids=[0, 1, 2])
    if prompt == d.CHECK:
        return {"supports": [0, 1], "opposes": [2]}
    if "falsifier" in fields:
        return {"test": "Measure.", "boundary": "No bottleneck.", "falsifier": "No gain."}
    raise AssertionError(prompt)


def test_end_to_end_cache_and_conflict(workspace):
    report = d.discover(workspace, chat=fake)
    item, = report["candidates"]
    assert item["status"] == "conflict_review"
    assert len(item["evidence"]) == 2 and len(item["opposing"]) == 1
    assert all(e["url"].endswith("?t=56") and e["speaker"] == "unverified" for e in item["evidence"])
    assert report["windows"] == report["batches"] == report["proposals"] == 3
    assert not (workspace / "analysis").exists()
    assert report == d.discover(workspace, chat=lambda *args: pytest.fail("cache miss"))
    assert json.loads((workspace / "assets/imports/discovery/report.json").read_text()) == report


def test_reject_tampering_before_inference(workspace):
    index = next(workspace.glob("assets/imports/*/evidence.json"))
    rows = json.loads(index.read_text())
    rows[0]["source"] = "untrusted"
    index.write_text(json.dumps(rows))
    with pytest.raises(ValueError, match="Inconsistent"):
        d.discover(workspace, chat=fake)


def test_every_window_once_and_no_video_crossing():
    rows = [{"video": str(i // 43), "text": "a" * (i + 1)} for i in range(151)]
    batches = list(d.batches(rows))
    assert [r["id"] for b in batches for r in b] == list(range(len(rows)))
    assert all(len({rows[r["id"]]["video"] for r in b}) == 1 for b in batches)
    assert all(len(b) <= 36 for b in batches)


def test_repeats_do_not_count_as_corroboration(workspace):
    rows = d.corpus(workspace)
    rows[1]["channel"] = rows[0]["channel"].upper()
    rows[2]["text"] = rows[0]["text"].upper()
    assert list(d.distinct_sources(range(3), rows)) == [0]
    assert d.evaluate({"windows": range(3)}, rows, None) is None


@pytest.mark.parametrize("ids", [[-1], [1, 3], [True], ["0"], None])
def test_invalid_model_citations_never_become_references(ids):
    with pytest.raises(ValueError):
        d.valid_indices(ids, range(3))


def test_second_pass_must_support_two_sources(workspace):
    def call(stage, prompt, data, fields):
        if prompt == d.CHECK:
            return {"supports": [0, 0], "opposes": []}
        return fake("demo", prompt, data, fields)
    assert d.evaluate({"windows": range(3), "name": "test"}, d.corpus(workspace), call) is None


def test_recovery_after_interruption(workspace):
    attempts = []

    def interrupted(model, prompt, data, fields):
        attempts.append(prompt)
        if len(attempts) == 2:
            raise TimeoutError()
        return fake(model, prompt, data, fields)

    with pytest.raises(TimeoutError):
        d.discover(workspace, chat=interrupted)
    assert not (workspace / "assets/imports/discovery/report.json").exists()
    d.discover(workspace, chat=interrupted)
    assert attempts.count(d.EXTRACT) == 4


def test_out_of_batch_ids_are_rejected(workspace):
    def wrong(model, prompt, data, fields):
        return {"patterns": [{"id": 5000, "principle": "Invalid link"}]}
    result = d.discover(workspace, chat=wrong)
    assert result["proposals"] == 0 and not result["candidates"]


def test_review_report_is_inert_and_not_a_profile(workspace):
    def attack(model, prompt, data, fields):
        reply = fake(model, prompt, data, fields)
        if prompt == d.SYNTHESIZE:
            reply["principle"] = "</script><script>alert(0)</script>"
        return reply

    d.discover(workspace, chat=attack)
    page = (workspace / "assets/imports/discovery/report.html").read_text()
    assert page.count("<script>") == 1 and "<script>alert" not in page
    assert "Check the resource" in page
    assert not list(workspace.glob("*.json"))


def test_related_models_require_known_key_and_valid_index():
    items = [{"principle": "Check demand."}, {"principle": "Compare throughput."}]
    models = {"market": {"name": "Demand", "principle": "Test the market."}}

    def call(*args):
        return {"matches": [{"i": 0, "key": "market"}, {"i": 1, "key": "missing"},
                            {"i": -1, "key": "market"}]}

    d.compare_catalog(items, models, call)
    assert items[0]["related"] == "Demand"
    assert "related" not in items[1]


def test_merge_preserves_unassigned_windows_and_order(workspace):
    rows = d.corpus(workspace)
    proposals = [{"id": i, "principle": "example"} for i in range(3)]

    def group(stage, prompt, data, fields):
        if stage == "groups":
            return {"groups": [{"name": "first", "ids": [0, 1]},
                               {"name": "second", "ids": [2, 1]},
                               {"name": "third", "ids": [0, 2]}]}
        return {"clusters": [[0, 1], [1]]}

    assert d.families(proposals, rows, group) == [
        {"name": "first", "windows": [0, 1, 2]}, {"name": "third", "windows": [0, 2]}]


def test_mixed_videos_in_partition_and_no_dropped_proposals():
    rows = [{"video": v} for v in ("a", "b", "c") for _ in range(50)]
    proposals = [{"id": i, "principle": str(i)} for i in range(150)]
    pages = list(d.partition(proposals, rows))
    assert sorted(p["id"] for page in pages for p in page) == list(range(150))
    assert all(len({rows[p["id"]]["video"] for p in page}) == 3 for page in pages)


def test_cache_key_changes_on_new_model_or_content(tmp_path):
    calls = []

    def record(model, prompt, data, fields):
        calls.append((model, data))
        return {"patterns": []}

    rows = [{"video": "A", "text": "first"}]
    d.extract(rows, tmp_path, model="one", chat=record)
    d.extract(rows, tmp_path, model="two", chat=record)
    rows[0]["text"] = "second"
    d.extract(rows, tmp_path, model="two", chat=record)
    assert len(calls) == 3


def test_invalid_index_retries_only_with_original_ids(tmp_path):
    rows = [{"text": "example", "video": "demo"}]
    attempts = []

    def retry(model, prompt, data, fields):
        allowed = fields["patterns"]["items"]["properties"]["id"].get("enum")
        attempts.append(allowed)
        return {"patterns": [{"id": 44 if not allowed else 0, "principle": "Check."}]}

    assert d.extract(rows, tmp_path, chat=retry) == [{"id": 0, "principle": "Check."}]
    assert attempts == [None, [0]]
