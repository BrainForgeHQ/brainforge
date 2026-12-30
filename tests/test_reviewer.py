import pytest

from brainforge.discovery import digest
from brainforge.enterprise import learning, reviewer, store


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "HOME", tmp_path.resolve() / "orgs")
    catalog = {"quality": "Comprueba la calidad."}
    monkeypatch.setattr(learning, "rules", lambda expert: dict(catalog))
    owner = store.create("org", "owner")
    with store.session(owner) as org:
        editor = org.member("scout", "editor")
        reader = org.member("client", "reader")
        org.add("bezos", "Bezos", documentary=True)
        org.grant("scout", "bezos")
        org.grant("client", "bezos")
    url = "https://www.aboutamazon.com/news/company-news/test"
    note = dict(locator=url, authorized=False, terms="inventario", summary="Referencia")
    page = '<div class="ArticlePage-articleBody"><p>' + "Example warehouse inventory. " * 6 + "</p></div>"
    with store.session(editor) as org:
        parent = org.stage("bezos", "web-" + digest(url)[:24], note, channel="discovery")["id"]
        org.stage("bezos", "manual", dict(note, authorized=True, locator="local", summary="PRIVATE"))

    def extract(model, prompt, data, fields):
        if "passage" in fields:
            return dict(passage=1, summary="Comprueba el inventario.", terms="inventario", test="¿Coincide?")
        return dict(grounded=True, category="decision_rule", relation="supports:quality", reason="Mismo criterio.")

    learning.learn(editor, "bezos", "Test", page, note, parent, extract)
    return owner, editor, reader, {url: (note, learning.passages("bezos", "Test", url, page))}, catalog


def chat(model, prompt, inputs, fields):
    assert "PRIVATE" not in str(inputs)
    if "unsupported" in fields:
        return {"unsupported": ""}
    return dict(reason="Respaldo directo.", fidelity="faithful", quality="clear", novelty="overlap:quality",
                application="actionable", evidence="sufficient")


def test_private_advisory_cache_and_rotation(workspace):
    owner, editor, reader, docs, catalog = workspace
    assert reviewer.review(editor, "bezos", docs, chat)["checked"] == 3
    never = lambda *args: pytest.fail("Unexpected inference")
    assert reviewer.review(editor, "bezos", docs, never)["cached"] == 3
    assert reviewer.review(editor, "bezos", {}, never, attempted=set())["deferred"] == 2
    assert reviewer.review(editor, "bezos", docs, never)["cached"] == 3
    with store.session(owner) as org:
        ref, internal, rule = org.queue()
        assert [i["assessment"]["priority"] for i in (ref, internal, rule)] == ["reference", "local", "standard"]
        assert rule["blocked"]
        assert all(i["state"] == "pending" for i in org.queue())
    with store.session(reader) as org:
        with pytest.raises(PermissionError):
            reviewer.assessments(org)
        assert not org.query("bezos", "inventario")["patterns"]
    with pytest.raises(PermissionError):
        reviewer.review(reader, "bezos", docs, never)
    catalog["quality"] = "Nueva regla."
    with store.session(owner) as org:
        assert org.queue()[-1]["assessment"]["priority"] == "attention"
        org.decide(ref["id"], ref["revision"], True)
        with pytest.raises(ValueError):
            org.decide(rule["id"], rule["revision"], True)


def test_objection_and_inference_failure(workspace):
    owner, editor, _, docs, _ = workspace

    def failure(*args):
        raise TimeoutError()

    assert reviewer.review(editor, "bezos", docs, failure)["failed"] == 1
    with store.session(owner) as org:
        assert org.queue()[-1]["assessment"]["priority"] == "attention"

    def objection(model, prompt, data, fields):
        if "unsupported" in fields:
            return {"unsupported": "el inventario"}
        return chat(model, prompt, data, fields)

    assert reviewer.review(editor, "bezos", docs, objection)["cached"] == 2
    with store.session(owner) as org:
        report = org.queue()[-1]["assessment"]
        assert report["priority"] == "attention" and report["objection"] == "el inventario"
    assert reviewer.review(editor, "bezos", {}, failure, attempted=set(docs))["checked"] == 2
    with store.session(owner) as org:
        assert "model" not in org.queue()[-1]["assessment"]


@pytest.mark.parametrize("change", ["catalog", "reject", "revoke"])
def test_review_rechecks_during_inference(workspace, change):
    owner, editor, _, docs, catalog = workspace

    def mutate(model, prompt, data, fields):
        if "unsupported" in fields:
            with store.session(owner) as org:
                if change == "catalog":
                    catalog.clear()
                elif change == "reject":
                    ref = org.queue()[0]
                    org.decide(ref["id"], ref["revision"], False)
                else:
                    org.revoke("scout")
        return chat(model, prompt, data, fields)

    if change == "revoke":
        with pytest.raises(PermissionError):
            reviewer.review(editor, "bezos", docs, mutate)
    else:
        assert reviewer.review(editor, "bezos", docs, mutate)["obsolete"] == 1
    with store.session(owner) as org:
        assert all("assessment" not in r for r in org.queue() if r["channel"] == "extraction")


@pytest.mark.parametrize("relation,related,novelty,expected", [
    ("new", "", "new", "novel"),
    ("supports", "quality", "overlap:quality", "standard"),
    ("new", "", "overlap:quality", "attention"),
    ("possible_contradiction", "quality", "conflict:quality", "attention"),
    ("missing_context", "", "uncertain", "attention"),
])
def test_advisory_priorities(relation, related, novelty, expected):
    def compare(model, prompt, inputs, fields):
        result = chat(model, prompt, inputs, fields)
        if "novelty" in result:
            result["novelty"] = novelty
        return result

    rule = dict(summary="Revisar calidad.", test="¿Cambió?", relation=relation, related=related)
    result = reviewer.assess(rule, "Review quality.", {"quality": "Calidad"}, compare)
    assert result["priority"] == expected


def test_unsupported_fragment_must_be_in_proposal():
    def compare(model, prompt, inputs, fields):
        if "unsupported" in fields:
            return {"unsupported": "Fragmento inventado"}
        return chat(model, prompt, inputs, fields)

    data = dict(summary="Revisar calidad.", test="¿Cambió?", relation="supports", related="quality")
    outcome = reviewer.assess(data, "Review quality.", {"quality": "Calidad"}, compare)
    assert outcome["priority"] == "attention" and "objection" not in outcome
