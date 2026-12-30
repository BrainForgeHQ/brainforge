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

        def call(token=reader, headers=None, **extra):
            conn = HTTPConnection(*server.server_address, timeout=5)
            try:
                head = {"Content-Type": "application/json", **(headers or {})}
                if token:
                    head["Authorization"] = "Bearer " + token
                data = dict(expert="ops", question="inventario")
                conn.request("POST", "/v1/ask", json.dumps({**data, **extra}), head)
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
            with store.session(owner) as org:
                org.revoke("api")
            assert call()[0] == 403
        finally:
            server.shutdown()
            thread.join()
