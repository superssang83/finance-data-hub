"""Local SKY-like server for ingestion tests. Never talks to Blackbaud."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse


class FakeSkyState:
    def __init__(self) -> None:
        self.accounts: list[dict] = []
        self.batches: list[dict] = []
        self.lines_by_batch: dict[int, list[dict]] = {}
        self.page_size = 500
        self.requests: list[str] = []
        self.fail_after: int | None = None
        self.empty_accounts_before_count = False
        self.marker = "default"

    def reset_requests(self) -> None:
        self.requests = []


def _page(rows: list[dict], offset: int, limit: int, count: int) -> dict:
    return {"count": count, "value": rows[offset : offset + limit]}


def make_handler(state: FakeSkyState):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            state.requests.append(self.path)
            if state.fail_after is not None and len(state.requests) > state.fail_after:
                self.send_error(500, "simulated interrupt")
                return

            query = parse_qs(parsed.query)
            offset = int(query.get("offset", ["0"])[0])
            requested_limit = int(query.get("limit", [str(state.page_size)])[0])
            limit = min(requested_limit, state.page_size)

            if parsed.path == "/accounts":
                if state.empty_accounts_before_count and offset > 0:
                    payload = {"count": len(state.accounts), "value": []}
                else:
                    payload = _page(state.accounts, offset, limit, len(state.accounts))
            elif parsed.path == "/journalentrybatches":
                payload = _page(state.batches, offset, limit, len(state.batches))
            elif parsed.path.startswith("/journalentrybatches/") and parsed.path.endswith(
                "/journalentries"
            ):
                batch_id = int(parsed.path.split("/")[2])
                rows = state.lines_by_batch.get(batch_id, [])
                payload = _page(rows, offset, limit, len(rows))
            else:
                self.send_error(404, "not found")
                return

            body = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args) -> None:
            return

    return Handler


class FakeSkyServer:
    def __init__(self, state: FakeSkyState) -> None:
        self.state = state
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
        self.thread = None

    @property
    def base_url(self) -> str:
        host, port = self.httpd.server_address
        return f"http://{host}:{port}"

    def start(self) -> None:
        import threading

        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        if self.thread is not None:
            self.thread.join(timeout=5)
