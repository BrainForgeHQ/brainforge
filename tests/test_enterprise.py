import json
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from threading import Thread

import pytest

from brainforge.enterprise import store
from brainforge.enterprise.api import Handler
from brainforge.enterprise.refresh import refresh

NOTE = dict(authorized=True, locator="manual §3", terms="inventario", summary="Inicial")


@pytest.fixture
def users(monkeypatch, tmp_path):
    monkeypatch.setattr(store, "HOME", tmp_path.resolve() / "orgs")
    owner = store.create("one", "boss")
    with store.session(owner) as org:
        org.add("ops", "Operaciones")
        org.add("private", "Reservado")
        editor = org.member("ed", "editor")
        reader = org.member("api", "reader")
        for name in ("ed", "api"):
            org.grant(name, "ops")
    return owner, editor, reader


def review(org, approve=True):
    item, = org.queue()
    org.decide(item["id"], item["revision"], approve)


def test_review_and_isolation(users):
    owner, editor, reader = users
    with store.session(editor) as org:
        org.stage("ops", "manual", NOTE)
    with store.session(reader) as org:
        assert [r["id"] for r in org.experts()] == ["ops"]
        assert not org.query("ops", "inventario")["notes"]
        with pytest.raises(PermissionError):
            org.stage("ops", "manual", NOTE)
        with pytest.raises(PermissionError):
            org.query("private", "inventario")
    with store.session(owner) as org:
        item, = org.queue()
        with pytest.raises(ValueError):
            org.decide(item["id"], "stale", True)
        review(org)
        assert org.usage()[0]["requests"] == 1
    with store.session(reader) as org:
        assert org.query("ops", "inventario")["notes"][0]["summary"] == "Inicial"
        assert not org.query("ops", "inventario", True)["notes"]
    with store.session(store.create("two", "boss")) as org:
        org.add("ops", "Otra empresa")
        assert not org.query("ops", "inventario")["notes"]
        org.stage("ops", "manual", NOTE)
        with pytest.raises(ValueError):
            org.decide(item["id"], item["revision"], True)
        with pytest.raises(PermissionError):
            review(org)
    with store.session(owner) as org:
        org.revoke("api")
    with pytest.raises(PermissionError), store.session(reader):
        pass


def test_periodic_review(users):
    owner, editor, reader = users
    path = store.inbox_path("one", "ops", "manual")
    with store.session(editor) as org:
        org.watch("ops", "manual")
    path.write_text(json.dumps(NOTE))
    assert refresh()["pending"] == 1
    assert refresh()["unchanged"] == 1
    path.write_text(json.dumps(dict(NOTE, summary="Actualizada")))
    with store.session(owner) as org:
        with pytest.raises(ValueError):
            review(org)
    assert refresh()["pending"] == 1
    with store.session(owner) as org:
        review(org)
    path.write_text(json.dumps(dict(NOTE, summary="Otra")))
    assert refresh()["pending"] == 1
    with store.session(owner) as org:
        review(org, False)
        assert org.query("ops", "inventario")["notes"][0]["summary"] == "Actualizada"
    assert refresh()["unchanged"] == 1
    path.write_text(json.dumps(NOTE))
    assert refresh()["pending"] == 1
    with store.session(owner) as org:
        org.grant("ed", "ops", False)
    assert refresh()["invalid"] == 1
    with store.session(owner) as org:
        with pytest.raises(PermissionError):
            review(org)
        org.retire("ops", "manual")
    with store.session(reader) as org:
        assert not org.query("ops", "inventario")["notes"]
    assert refresh()["pending"] == 0


def test_invalid_feed_and_rollback(users, tmp_path):
    owner, editor, _ = users
    with pytest.raises(ValueError), store.session(editor) as org:
        org.stage("ops", "one", NOTE)
        org.stage("ops", "two", dict(NOTE, authorized=False))
    with store.session(owner) as org:
        assert not org.queue()
        with pytest.raises(ValueError):
            org.watch("ops", "../bad")
        org.watch("ops", "bad")
    path = store.inbox_path("one", "ops", "bad")
    path.write_text("{")
    assert refresh()["invalid"] == 1
    path.unlink()
    path.symlink_to(tmp_path)
    assert refresh()["invalid"] == 1
    with store.session(owner) as org:
        org.retire("ops", "bad")


def test_loopback_api(users):
    owner, editor, reader = users
    with store.session(editor) as org:
        org.stage("ops", "manual", NOTE)
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()

        def call(token=reader, headers=None, path="/v1/ask", **extra):
            conn = HTTPConnection(*server.server_address, timeout=5)
            try:
                head = {"Content-Type": "application/json", **(headers or {})}
                if token:
                    head["Authorization"] = "Bearer " + token
                data = dict(expert="ops", question="inventario")
                if path == "/v1/board":
                    del data["expert"]
                conn.request("POST", path, json.dumps({**data, **extra}), head)
                reply = conn.getresponse()
                return reply.status, json.load(reply)
            finally:
                conn.close()

        try:
            assert call(None)[0] == 401
            assert call(headers={"Origin": "https://example.org"})[0] == 403
            assert call(org="two")[0] == 400
            assert call(expert="private")[0] == 403
            assert call()[1]["notes"] == []
            with store.session(owner) as org:
                review(org)
            assert call()[1]["notes"][0]["summary"] == "Inicial"
            board = dict(path="/v1/board", experts=["ops", "private"])
            assert call(**board)[0] == 403
            with store.session(owner) as org:
                org.grant("api", "private")
                org.configure(org.meter()["used"] + 2, 200)
            status, response = call(**board)
            assert status == 200 and response["status"] == "partial"
            assert call(**board)[0] == 429
            with store.session(owner) as org:
                org.revoke("api")
            assert call()[0] == 403
        finally:
            server.shutdown()
            thread.join()


def test_board_quota_and_price_history(users):
    owner, _, reader = users
    with store.session(reader) as org:
        with pytest.raises(PermissionError):
            org.board(["ops", "private"], "inventario")
        with pytest.raises(ValueError):
            org.board(["ops", "ops"], "inventario")
        with pytest.raises(PermissionError):
            org.configure(100, 1)
    with store.session(owner) as org:
        org.grant("api", "private")
        assert org.configure(1, 250)["used"] == 0
    with store.session(reader) as org:
        with pytest.raises(store.QuotaExceeded):
            org.board(["ops", "private"], "inventario")
    with store.session(owner) as org:
        assert org.configure(2, 250)["used"] == 0
    with store.session(reader) as org:
        answer = org.board(["ops", "private"], "inventario")
        assert len(answer["positions"]) == 2 and answer["status"] == "insufficient_evidence"
        with pytest.raises(store.QuotaExceeded):
            org.query("ops", "inventario")
    with store.session(owner) as org:
        counts = org.configure(None, 500)
        assert counts["microusd"] == 500 and counts["used"] == 2
        assert {r["actor"] for r in counts["clients"]} == {"api"}


def test_discovery_and_studio(users, tmp_path):
    from brainforge.enterprise.sources import INDEX, discover
    from brainforge.studio.server import dispatch
    owner, editor, reader = users
    with store.session(owner) as org:
        for expert in INDEX:
            org.add(expert, expert, documentary=True)
            for name in ("ed", "api"):
                org.grant(name, expert)
    key = tmp_path / "source.editor"
    key.write_text(editor)
    amazon = "https://www.aboutamazon.com/news/company-news/message-from-jeff-bezos"
    nvidia = "https://blogs.nvidia.com/blog/new-architecture/"
    pages = {
        INDEX["bezos"]: f"<loc>{amazon}</loc><loc>https://www.aboutamazon.com.evil/news/from-jeff-bezos</loc>",
        INDEX["jensen"]: f'<a href="{nvidia}"></a>' * 2,
        amazon: f'<link rel="canonical" href="{amazon}"><meta name="author" content="Someone Else">'
                '<meta property="og:title" content="Jeff Bezos">',
        nvidia: f'<meta property="og:url" content="{nvidia}"><meta name="author" content="Jensen Huang">'
                '<meta property="og:title" content="Zebracomputing">',
    }
    report = discover(key, pages.__getitem__)
    assert report["jensen"]["pending"] == report["bezos"]["skipped"] == 1
    assert discover(key, pages.__getitem__)["jensen"]["unchanged"] == 1
    with pytest.raises(ValueError):
        dispatch("/api/reviews", dict(credential=reader))
    item, = dispatch("/api/reviews", dict(credential=owner))["items"]
    with store.session(reader) as org:
        assert not org.query("jensen", "zebracomputing")["references"]
    with store.session(editor) as org:
        with pytest.raises(ValueError):
            org.stage("jensen", item["source"], NOTE)
    decision = dict(credential=owner, id=item["id"], revision=item["revision"], approve=True)
    assert not dispatch("/api/review", decision)["items"]
    with pytest.raises(ValueError):
        dispatch("/api/review", decision)
    with store.session(reader) as org:
        result = org.query("jensen", "zebracomputing")
        assert result["references"][0]["locator"] == nvidia
        assert result["status"] == "insufficient_evidence" and not result["notes"]
        assert not org.query("jensen", "zebracomputing", True)["references"]
    with store.session(owner) as org:
        org.db.execute("UPDATE versions SET channel='manual'")
        with pytest.raises(ValueError):
            org.query("jensen", "zebracomputing")


def test_discovery_progress_and_failure(users, tmp_path):
    from brainforge.enterprise.sources import INDEX, discover
    owner, editor, _ = users
    with store.session(owner) as org:
        org.add("jensen", "Huang", documentary=True)
        org.grant("ed", "jensen")
    key = tmp_path / "source.editor"
    key.write_text(editor)
    seen = set()

    def read(url):
        if url == INDEX["jensen"]:
            return "".join(f'<a href="https://blogs.nvidia.com/blog/test-{i}/">' for i in range(22))
        seen.add(url)
        if url.endswith("test-0/"):
            raise TimeoutError()
        return ""

    assert discover(key, read)["jensen"]["failed"] == 1
    assert len(seen) == 20
    discover(key, read)
    assert len(seen) == 22


def test_learning_review_and_invalidation(users, monkeypatch):
    from brainforge.enterprise import learning
    from brainforge.discovery import digest

    owner, editor, reader = users
    monkeypatch.setattr(learning, "rules", lambda expert: {"quality": "Compara la calidad."})
    url = "https://www.aboutamazon.com/news/company-news/sample"
    source = "web-" + digest(url)[:24]
    note = dict(locator=url, authorized=False, terms="almacenes", summary="Manual")
    page = '<div class="ArticlePage-articleBody"><p>' + "Sample warehouse inventory. " * 6 + "</p></div>"
    with store.session(owner) as org:
        org.add("bezos", "Bezos", documentary=True)
        org.grant("ed", "bezos")
        org.grant("api", "bezos")
    with store.session(editor) as org:
        parent = org.stage("bezos", source, note, channel="discovery")["id"]

    def chat(model, prompt, data, fields):
        if "passage" in fields:
            return dict(passage=1, summary="Verifica el conteo.", terms="inventario", test="¿Coincide?")
        return dict(grounded=True, category="decision_rule", relation="supports:quality", reason="Mismo criterio.")

    def scan(content):
        return learning.learn(editor, "bezos", "Test", content, note, parent, chat)

    assert scan(page) == "proposed"
    assert scan(page) == "cached"
    with store.session(owner) as org:
        ref, rule = org.queue()
        assert "blocked" in rule
        with pytest.raises(ValueError):
            org.decide(rule["id"], rule["revision"], True)
        org.decide(ref["id"], ref["revision"], True)
        assert "blocked" not in org.queue()[0]
        review(org)
    with store.session(reader) as org:
        assert org.query("bezos", "inventario")["patterns"][0]["related"] == "quality"
        assert not org.query("bezos", "inventario", True)["patterns"]
    assert scan(page.replace("Sample", "Changed")) == "proposed"
    with store.session(reader) as org:
        assert org.query("bezos", "inventario")["status"] == "insufficient_evidence"
    with store.session(owner) as org:
        review(org)
        org.retire("bezos", source)
        assert not org.query("bezos", "inventario")["patterns"]
    assert scan(page) == "obsolete"


@pytest.mark.parametrize("relation", ["possible_contradiction:quality", "missing_context"])
def test_blocked_patterns(users, monkeypatch, relation):
    from brainforge.enterprise import learning
    from brainforge.discovery import digest

    owner, editor, _ = users
    monkeypatch.setattr(learning, "rules", lambda expert: {"quality": "Regla vigente"})
    url = learning.INTERVIEWS["jensen"]
    note = dict(locator=url, authorized=False, terms="inventario", summary="Referencia")
    with store.session(editor) as org:
        org.stage("ops", "manual", NOTE)
    with store.session(owner) as org:
        review(org)
        org.add("jensen", "Huang", documentary=True)
        org.grant("ed", "jensen")
    with store.session(editor) as org:
        parent = org.stage("jensen", "web-" + digest(url)[:24], note, channel="discovery")["id"]
    with store.session(owner) as org:
        review(org)

    def chat(model, prompt, data, fields):
        if "passage" in fields:
            return dict(passage=1, summary="Regla incierta.", terms="ventas", test="¿Cómo medir?")
        return dict(grounded=True, category="decision_rule", relation=relation, reason="Duda.")

    def segment(name):
        return (f'<div class="ts-segment"><span class="ts-name">{name}</span>(00:04:05)'
                f'<span class="ts-text">{name} ' + "Test " * 30 + "</span></div>")

    page = segment("Lex Fridman") + segment("") + segment("Jensen Huang")
    rows = learning.passages("jensen", "Jensen Huang", url, page)
    assert len(rows) == 1 and rows[0][1].startswith("Jensen Huang")
    assert learning.learn(editor, "jensen", "Jensen Huang", page, note, parent, chat) == "blocked"
    with store.session(owner) as org:
        with pytest.raises(ValueError):
            review(org)
        assert org.query("ops", "inventario")["notes"]
        review(org, False)


def test_lecture_requires_single_speaker_and_source():
    from brainforge.enterprise.sources import lecture
    url = "https://stvp.stanford.edu/av/sample"
    page = (f'<link rel="canonical" href="{url}"><meta property="og:title" content="Lecture">'
            '<a href="/people/jensen-huang">Huang</a><a href="/node/12/printable/print">Read Transcript</a>')
    transcript = '<div class="su-media-transcript"><p>' + 'Speech ' * 20 + f'</p></div><i>{url}</i>'
    assert lecture(url, page, lambda path: transcript)[0]["locator"] == url
    assert lecture(url, page + '<a href="/people/guest">', lambda path: transcript)[0] is None
    assert lecture(url, page, lambda path: transcript.replace(url, "wrong"))[0] is None


def test_board_synthesis_audit_and_live_permissions(users):
    from brainforge.enterprise.synthesis import consult
    owner, _, reader = users
    with store.session(owner) as org:
        for key in ("jensen", "bezos"):
            org.add(key, key, documentary=True)
            org.grant("api", key)
    args = (reader, ["jensen", "bezos"], "Infraestructura y clientes", False, True)

    def chat(model, prompt, data, fields):
        if "tension" in fields:
            assert len(data["checks"]) >= 2
            return dict(tension="¿Divergen?")
        return dict(approved=True, reason="Todas las pruebas son independientes.", failure="none")

    assert consult(*args, chat=chat)["synthesis"]["status"] == "reviewed"

    def fail(*params):
        result = chat(*params)
        if "approved" in result:
            result["failure"] = "assumed_causal_link"
        return result

    assert consult(*args, chat=fail)["synthesis"] == {"status": "withheld"}

    def revoke(*params):
        with store.session(owner) as org:
            org.grant("api", "jensen", False)
        return chat(*params)

    with pytest.raises(PermissionError):
        consult(*args, chat=revoke)
