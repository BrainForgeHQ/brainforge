"""Loopback read API. Mutation commands stay outside the HTTP surface."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import sqlite3

from .store import session, QuotaExceeded


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def handle_api(self):
        if (self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}"
                or self.headers.get("Origin")):
            return self._send(403, {"error": "local_clients_only"})
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer ") or len(auth) > 160:
            return self._send(401, {"error": "credential_required"})
        try:
            if self.command == "POST" and self.path in ("/v1/ask", "/v1/board"):
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 16384 or self.headers.get_content_type() != "application/json":
                    return self._send(400, {"error": "invalid_request"})
                data = json.loads(self.rfile.read(length))
                key = "experts" if self.path == "/v1/board" else "expert"
                if not isinstance(data, dict) or set(data) - {key, "question", "signed_only"}:
                    raise ValueError("Invalid request")
            elif self.command != "GET" or self.path != "/v1/experts":
                return self._send(404, {"error": "not_found"})
            with session(auth[7:]) as org:
                if self.command == "GET":
                    result = {"experts": org.experts()}
                else:
                    method = org.board if key == "experts" else org.query
                    result = method(data[key], data["question"], data.get("signed_only", False))
        except QuotaExceeded:
            return self._send(429, {"error": "monthly_quota_exceeded"})
        except PermissionError:
            return self._send(403, {"error": "access_denied"})
        except (ValueError, KeyError, TypeError, RecursionError):
            return self._send(400, {"error": "invalid_request"})
        except (OSError, sqlite3.Error):
            return self._send(503, {"error": "temporarily_unavailable"})
        self._send(200, result)

    do_GET = do_POST = handle_api


def serve(port=8766):
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        server.serve_forever()
