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


def test_correction_preserves_original_and_cache(workspace):
    from brainforge.enterprise import correction
    owner, editor, reader, docs, _ = workspace

    def flag(model, prompt, inputs, fields):
        if "unsupported" in fields:
            return {"unsupported": "Comprueba"}
        return chat(model, prompt, inputs, fields)

    def revise(model, prompt, inputs, fields):
        assert "PRIVATE" not in str(inputs)
        if "summary" in fields:
            return dict(summary="Contrasta el conteo físico.", test="¿Qué diferencias aparecen?")
        return chat(model, prompt, inputs, fields)

    reviewer.review(editor, "bezos", docs, flag)
    with store.session(owner) as org:
        before = org.queue()[-1]
    assert correction.correct(editor, "bezos", docs, chat=revise)["draft"] == 1
    assert correction.correct(editor, "bezos", docs, chat=lambda *a: pytest.fail())["cached"] == 1
    with store.session(owner) as org:
        after = org.queue()[-1]
        assert after["payload"] == before["payload"] and after["revision"] == before["revision"]
        assert after["assessment"]["correction"]["summary"] == "Contrasta el conteo físico."
        assert after["state"] == "pending"
    with store.session(reader) as org:
        assert not org.query("bezos", "inventario")["patterns"]
    with pytest.raises(PermissionError):
        correction.correct(reader, "bezos", docs, chat=revise)


def test_correction_rechecks_evidence_and_permissions(workspace):
    from brainforge.enterprise import correction
    owner, editor, _, docs, _ = workspace

    def challenge(model, prompt, inputs, fields):
        if "summary" in fields:
            return dict(summary="Siempre cuenta el inventario.", test="¿Qué medir?")
        if "unsupported" in fields:
            return {"unsupported": "Siempre"}
        return chat(model, prompt, inputs, fields)

    reviewer.review(editor, "bezos", docs, challenge)
    assert correction.correct(editor, "bezos", docs, chat=challenge)["withheld"] == 1
    with store.session(owner) as org:
        report = org.queue()[-1]["assessment"]["correction"]
        assert "summary" not in report and "test" not in report
    with store.session(editor) as org:
        org.db.execute("DELETE FROM assessments")
    reviewer.review(editor, "bezos", docs, challenge)

    def reject(*args):
        with store.session(owner) as org:
            for row in org.queue():
                if row["channel"] == "extraction":
                    org.decide(row["id"], row["revision"], False)
        return dict(summary="", test="")

    assert correction.correct(editor, "bezos", docs, chat=reject)["obsolete"] == 1


def test_revision_uses_feedback_and_stops_after_two_attempts():
    from brainforge.enterprise import correction
    calls = []

    def retry(model, prompt, inputs, fields):
        if "summary" in fields:
            calls.append(prompt)
            if len(calls) == 1:
                return dict(summary="Siempre cuenta.", test="¿Qué medir?")
            assert inputs["feedback"] == "El pasaje no dice siempre."
            return dict(summary="Compara el conteo.", test="¿Qué cambia?")
        result = chat(model, prompt, inputs, fields)
        if "reason" in result and len(calls) == 1:
            result.update(reason="El pasaje no dice siempre.", evidence="insufficient")
        return result

    original = dict(summary="Contar.", test="¿Cómo?", relation="supports", related="quality")
    result = correction.propose(original, {"reason": "Falta alcance."}, "Example.", {"quality": "Calidad"}, retry)
    assert calls == [correction.PROMPT, correction.RETRY]
    assert result["status"] == "draft" and result["summary"] == "Compara el conteo."


def test_complementary_evidence_is_versioned_private_and_advisory(workspace, tmp_path, monkeypatch):
    import json
    from brainforge.enterprise import correction, evidence
    owner, editor, reader, docs, _ = workspace

    def challenged(model, prompt, data, fields):
        if "summary" in fields:
            return dict(summary="Siempre cuenta.", test="¿Qué medir?")
        if "unsupported" in fields:
            return {"unsupported": "Siempre"}
        return chat(model, prompt, data, fields)

    reviewer.review(editor, "bezos", docs, challenged)
    correction.correct(editor, "bezos", docs, chat=challenged)
    with store.session(owner) as org:
        before = org.queue()[-1]
    data = before["payload"]
    url = data["locator"]
    position, origin = docs[url][1][0]
    extra = "The second document adds context."
    case = dict(expert="bezos", url=url, position=position, origin_hash=digest(origin),
                proposal_hash=evidence.proposal_hash(data), scope="Alcance", limit="Límite",
                sources=[dict(url=evidence.LETTER, title="Carta", hash=digest(extra), finding="Contexto")])
    manifest = tmp_path / "evidence.json"
    monkeypatch.setattr(evidence, "FILE", manifest)
    manifest.write_text(json.dumps([case]))
    assert evidence.lookup(evidence.case_index(), "bezos", dict(data, test="¿Otra pregunta?")) is None
    assert evidence.lookup(evidence.case_index(), "jensen", data) is None

    def read(target):
        assert target == evidence.LETTER
        return (f'<link rel="canonical" href="{target}"><div class="ArticlePage-articleBody">'
                f'<p>{extra}</p><p>Jeffrey P. Bezos</p><p>Unsigned material</p></div>')

    assert evidence.external_rows("bezos", read) == [("§1", extra)]
    with pytest.raises(PermissionError):
        evidence.supplement(reader, "bezos", docs, read)
    assert evidence.supplement(editor, "bezos", docs, read)["matched"] == 1
    with store.session(owner) as org:
        after = org.queue()[-1]
        assert after["revision"] == before["revision"] and after["state"] == "pending"
        assert after["assessment"]["supplement"]["links"][0]["same_source"] is False
        assert after["assessment"]["correction"]["status"] == "withheld"
        assert after["blocked"]
        manifest.write_text(json.dumps([dict(case, limit="Different")]))
        assert "supplement" not in org.queue()[-1]["assessment"]
        manifest.write_text("[]")
        assert "supplement" not in org.queue()[-1]["assessment"]
        manifest.write_text(json.dumps([case]))
    with store.session(reader) as org:
        assert "supplement" not in str(org.query("bezos", "inventario"))
    changed = lambda target: read(target).replace(extra, "Changed")
    assert evidence.supplement(editor, "bezos", docs, changed)["unverified"] == 1
    with store.session(owner) as org:
        assert "scope" not in org.queue()[-1]["assessment"]["supplement"]

    def offline(target):
        raise TimeoutError()

    result = evidence.supplement(editor, "bezos", docs, offline)
    assert result["unverified"] == result["failed"] == 1

    def revoke(target):
        with store.session(owner) as org:
            org.revoke("scout")
        return read(target)

    with pytest.raises(PermissionError):
        evidence.supplement(editor, "bezos", docs, revoke)


def test_complementary_match_requires_distinct_publication_and_unique_passage():
    from brainforge.enterprise import evidence
    first, other = "https://example.com/a", "https://example.com/b"
    ref = dict(url=first, title="Local", hash=digest("Nearby"), finding="Contexto")
    case = dict(url=first, position="§1", scope="Alcance", limit="Límite", sources=[ref])
    pool = {first: [("§2", "Nearby")], other: [("§1", "Other")]}
    assert evidence.match(case, pool)["status"] == "unverified"
    case["sources"].append(dict(ref, url=other, hash=digest("Other")))
    assert evidence.match(case, pool)["status"] == "matched"
    pool[other].append(("§2", "Other"))
    assert evidence.match(case, pool)["status"] == "unverified"
    pool[other].pop()
    case["position"] = "§2"
    assert evidence.match(case, pool)["status"] == "unverified"
