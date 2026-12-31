"""Serve Studio from the repository root without exposing arbitrary files."""

import argparse
import json
import mimetypes
import re
import sqlite3
import threading
import uuid
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from brainforge.enterprise.store import session
from brainforge import decisions
from brainforge.studio import chair, council, practice
from brainforge.concepts import inspect_graph
from brainforge.discovery import save
from brainforge.orchestration import _catalogs, orchestrate

STATIC = Path(__file__).parent / "static"
DRAFTS = Path(".brainforge/drafts")
LOCK = threading.Lock()
ASSETS = {"council.js", "chair.js", "index.html", "favicon.svg", "app.js", "studio.css", "manrope.woff2", "jensen.jpg", "bezos.jpg"}
FIELDS = ("name", "team", "scope", "audience", "owner", "source", "example")


def workspace():
    profiles = []
    for key, catalog, _ in _catalogs(Path("brains")):
        graph = inspect_graph(catalog, key)
        profiles.append({"id": key, "name": catalog.experts[key].name.split(" · ")[0],
                         "topic": catalog.experts[key].name.partition(" · ")[2].removesuffix(" (perfil documental)"),
                         "question": catalog.experts[key].question, "models": graph["models"],
                         "evidence": graph["evidence"]})
    records = decisions.summary()["decisions"]
    for item in records:
        state = decisions.load(item["id"])
        item.update(recorded=state["recorded"], members=list(state["board"]["positions"]))
    drafts = []
    skipped = 0
    if DRAFTS.resolve() == DRAFTS.absolute():
        for path in sorted(DRAFTS.glob("*.json")):
            if not path.is_symlink() and re.fullmatch("[a-f0-9]{32}", path.stem):
                try:
                    record = read_draft(path.stem)
                except (ValueError, KeyError, TypeError, OSError):
                    skipped += 1
                    continue
                drafts.append({k: record[k] for k in ("id", "name", "team")})
    return {"council": council.available(), "strategy": chair.available(), "practice": practice.available(), "experts": profiles, "decisions": sorted(records, key=lambda r: r["recorded"], reverse=True),
            "drafts": drafts, "skipped": skipped, "user": Path.home().name.capitalize()}


def read_draft(key):
    if not re.fullmatch("[a-f0-9]{32}", key):
        raise ValueError("Identificador inválido.")
    path = DRAFTS / (key + ".json")
    if path.resolve() != path.absolute():
        raise ValueError("Ruta de borrador inválida.")
    record = json.loads(path.read_text(encoding="utf-8"))
    if record["id"] != key or record["status"] != "draft":
        raise ValueError("Borrador inválido.")
    if record.get("authorized") is not True or not all(isinstance(record[k], str) for k in FIELDS):
        raise ValueError("Borrador incompleto.")
    return {k: record[k] for k in ("id", "status", *FIELDS)}


def draft(data):
    if DRAFTS.resolve() != DRAFTS.absolute():
        raise ValueError("Directorio de borradores inválido.")
    if data.get("authorized") is not True:
        raise ValueError("Falta confirmar el consentimiento y el permiso sobre el material.")
    if not all(isinstance(data.get(k), str) and 0 < len(data[k].strip()) <= 2000 for k in FIELDS):
        raise ValueError("Completa todos los campos del borrador.")
    record = {k: data[k].strip() for k in FIELDS}
    record.update(id=uuid.uuid4().hex, status="draft", authorized=True,
                  recorded=datetime.now(timezone.utc).isoformat())
    DRAFTS.mkdir(parents=True, exist_ok=True, mode=0o700)
    save(DRAFTS / (record["id"] + ".json"), record)
    return record


def dispatch(route, data):
    if route in ("/api/reviews", "/api/review"):
        token = data.get("credential")
        if not isinstance(token, str) or len(token) > 160:
            raise ValueError("Credencial inválida.")
        try:
            with session(token) as org:
                org.owner()
                if route == "/api/review":
                    if type(data["approve"]) is not bool or type(data["id"]) is not int:
                        raise ValueError("Decisión inválida.")
                    org.decide(data["id"], data["revision"], data["approve"])
                return {"org": org.org, "items": org.queue(), "meter": org.meter()}
        except PermissionError:
            raise ValueError("Revisa la credencial y los permisos de autor y revisor.") from None
        except sqlite3.Error:
            raise ValueError("No se pudo abrir la organización.") from None
    if route in ("/api/council/state", "/api/council/detail", "/api/council/meeting",
                 "/api/council/commitment", "/api/council/forecast", "/api/council/outcome"):
        try:
            return council.dispatch(route.rsplit("/", 1)[1], data)
        except sqlite3.Error:
            raise ValueError("No se pudo abrir el historial local.") from None
    if route == "/api/chair":
        board = chair.prepare(data)
        if board.get("scenario") and council.available():
            try:
                state = council.dispatch("state", {})
                lessons = state["review"]["learning"]["lessons"]
                return council.institution.brief(council.learning.adapt(board, lessons), state)
            except sqlite3.Error:
                raise ValueError("No se pudo verificar la memoria del consejo.") from None
        return board
    if route == "/api/practice":
        return practice.practice()
    if route == "/api/practice-run":
        if type(data.get("index")) is not int:
            raise ValueError("Selecciona una mesa.")
        if not LOCK.acquire(blocking=False):
            raise ValueError("Ya hay una consulta en curso.")
        try:
            return practice.practice(data["index"])
        finally:
            LOCK.release()
    if route == "/api/workspace":
        return workspace()
    if route == "/api/decision":
        return decisions.load(data["id"])
    if route == "/api/detail":
        return read_draft(data["id"])
    if route == "/api/draft":
        return draft(data)
    if route not in {"/api/plan", "/api/run"}:
        raise ValueError("Operación desconocida.")
    objective = data["objective"]
    category = data.get("category", "")
    if not isinstance(objective, str) or not isinstance(category, str) or len(category) > 80:
        raise ValueError("Revisa el objetivo y la categoría.")
    if not LOCK.acquire(blocking=False):
        raise ValueError("Ya hay una consulta en curso. Espera a que termine.")
    try:
        return orchestrate(Path("brains"), objective, plan=route == "/api/plan",
                           signed_only=data.get("signed") is True, category=category.strip() or None,
                           semantic=data.get("semantic") is True,
                           remember=route == "/api/run" and data.get("remember") is True)
    finally:
        LOCK.release()


class Handler(BaseHTTPRequestHandler):
    def _send(self, data, status=200, mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(data)

    def _local(self):
        host = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") != host:
            return False
        if self.command == "GET":
            return True
        return (self.headers.get("Origin") == "http://" + host and
                self.headers.get("Sec-Fetch-Site") in (None, "same-origin"))

    def do_GET(self):
        if not self._local():
            return self._send({}, 403)
        name = "index.html" if self.path == "/" else self.path[1:]
        if name not in ASSETS or (STATIC / name).is_symlink():
            return self._send({}, 404)
        mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
        self._send((STATIC / name).read_bytes(), mime=mime)

    def do_POST(self):
        if not self._local() or self.headers.get_content_type() != "application/json":
            return self._send({}, 403)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 65536:
                return self._send({}, 413)
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Solicitud inválida.")
            self._send(dispatch(self.path, data))
        except (ValueError, TypeError, KeyError) as exc:
            self._send({"error": str(exc)}, 400)
        except OSError:
            self._send({"error": "Revisa el catálogo local y la conexión con Ollama."}, 503)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    if not Path("brains").is_dir():
        parser.error("Run Studio from the BrainForge repository root")
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(url, flush=True)
        if args.open:
            webbrowser.open(url)
        server.serve_forever()
