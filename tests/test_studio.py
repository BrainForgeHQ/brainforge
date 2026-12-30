import json
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from threading import Thread

import pytest

from brainforge.studio import server


def test_documentary_workspace_and_planning():
    data = server.workspace()
    assert {"bezos", "jensen"} <= {e["id"] for e in data["experts"]}
    result = server.dispatch("/api/plan", {"objective": "Clientes e infraestructura", "signed": True})
    assert set(result["selected"]) == {"bezos", "jensen"}
    assert result["status"] == "planned" and "board" not in result


def test_consent_and_draft_isolation(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "DRAFTS", tmp_path / "drafts")
    data = dict.fromkeys(server.FIELDS, "Ficticio")
    with pytest.raises(ValueError):
        server.draft(data)
    assert not server.DRAFTS.exists()
    draft = server.draft(dict(data, authorized=True, status="approved", id="../../x"))
    assert draft["status"] == "draft" and draft["id"].isalnum()
    assert json.loads(next(server.DRAFTS.glob("*.json")).read_text()) == draft
    (server.DRAFTS / ("a" * 32 + ".json")).write_text("{")
    state = server.workspace()
    assert draft["id"] not in {p["id"] for p in state["experts"]}
    assert state["skipped"] == 1
    assert state["drafts"] == [{"id": draft["id"], "name": "Ficticio", "team": "Ficticio"}]
    assert server.dispatch("/api/detail", {"id": draft["id"]})["scope"] == "Ficticio"
    with pytest.raises(ValueError):
        server.read_draft("../outside")


def test_server_is_local_and_only_supplies_explicit_assets():
    with ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as http:
        worker = Thread(target=http.serve_forever, daemon=True)
        worker.start()

        def request(path, method="GET", **headers):
            client = HTTPConnection("127.0.0.1", http.server_port, timeout=5)
            try:
                client.request(method, path, "{}", {"Content-Type": "application/json", **headers})
                response = client.getresponse()
                response.read()
                return response.status
            finally:
                client.close()

        try:
            assert request("/") == 200
            assert request("/", Host="foreign.example") == 403
            assert request("/../.brainforge/decisions") == 404
            assert request("/api/workspace", "POST", Origin="https://foreign.example") == 403
            assert request("/api/workspace", "POST") == 403
            assert request("/api/workspace", "POST", Origin=f"http://127.0.0.1:{http.server_port}") == 200
        finally:
            http.shutdown()
            worker.join()
