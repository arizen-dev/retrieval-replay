import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

from support import CliCase

from retrieval_replay.demo import fixture


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append((self.path, payload))
        status, response = self.server.replies.pop(0)
        self.send_response(status)
        self.send_header("Location", self.server.url)
        self.end_headers()
        self.wfile.write(json.dumps(response).encode())

    def log_message(self, *args):
        pass


class Http(CliCase):
    def start(self):
        server = HTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        server.url = f"http://127.0.0.1:{server.server_port}/query"
        server.requests = []
        server.replies = []
        thread = Thread(target=server.serve_forever, args=(0.03,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        return server

    def setUp(self):
        super().setUp()
        self.before, self.after = self.start(), self.start()
        self.plan = Path(__file__).resolve().parents[1] / "examples/plan.json"
        self.assertEqual(json.loads(self.plan.read_text()), fixture("broken")["plan"])

    def compare(self, code, reason, endpoint=None):
        output = self.run_cli(
            code,
            reason,
            "compare",
            self.plan,
            "--before",
            self.before.url,
            "--after",
            endpoint or self.after.url,
            "--export",
            self.path,
            HTTP_PROXY="http://127.0.0.1:1",
            http_proxy="http://127.0.0.1:1",
            NO_PROXY="",
            no_proxy="",
        )
        self.assertNotIn("DO_NOT_PRINT", output)
        return output

    def test_http_and_offline_roundtrip(self):
        pair = fixture("broken")
        for side, server in (("before", self.before), ("after", self.after)):
            for row in pair[side].values():
                server.replies.append((200, dict(row, extra="DO_NOT_PRINT")))
        result = self.compare(1, "HOLD | badge")
        self.assertNotIn("DO_NOT_PRINT", self.path.read_text())
        for server in (self.before, self.after):
            self.assertEqual(
                server.requests,
                [
                    ("/query", {"text": q["text"], "k": 2, "trace": True})
                    for q in pair["plan"]["questions"]
                ],
            )
        self.assertEqual(result, self.run_cli(1, "HOLD | badge", "replay", self.path))
        self.assertEqual(len(self.before.requests) + len(self.after.requests), 4)

    def test_packed_ids_survive_capture_and_replay(self):
        pair = json.loads((self.plan.parent / "context.json").read_text())
        self.plan = self.root / "plan.json"
        self.plan.write_text(json.dumps(pair["plan"]))
        for side, server in (("before", self.before), ("after", self.after)):
            server.replies.append(
                (200, dict(pair[side]["returns"], prompt="DO_NOT_PRINT"))
            )
        self.compare(1, "context missing: exception")
        self.assertNotIn("DO_NOT_PRINT", self.path.read_text())
        self.run_cli(1, "context missing: exception", "replay", self.path, "--plain")

    def test_existing_export_stops_before_requests(self):
        pair = fixture("broken")
        for side, server in (("before", self.before), ("after", self.after)):
            server.replies.extend((200, row) for row in pair[side].values())
        self.path.write_bytes(b"prior capture")
        self.compare(2, "choose a new export file")
        self.assertEqual(self.path.read_bytes(), b"prior capture")
        self.assertEqual(self.before.requests + self.after.requests, [])

    def test_invalid_second_endpoint_sends_nothing(self):
        for url in [
            "http://example.invalid:8000/query",
            "http://127.0.0.1:80@other/query",
            "http://127.0.0.1:80/query?token=DO_NOT_PRINT",
            "https://127.0.0.1:80/query",
        ]:
            self.compare(2, "INCONCLUSIVE | expected http://127.0.0.1", url)
        self.assertEqual(self.before.requests, [])

    def test_redirect_is_never_followed(self):
        self.before.replies.append((307, {"detail": "DO_NOT_PRINT"}))
        self.compare(2, "expected HTTP 200")
        self.assertEqual(len(self.before.requests), 1)
        self.assertFalse(self.path.exists())

    def test_denied_stage_stops_capture_without_export(self):
        self.before.replies.append(
            (200, {"hits": [], "stages": {"index": [["DO_NOT_PRINT", 3]]}})
        )
        self.compare(1, "HOLD | before/badge: source outside allowlist")
        self.assertEqual(len(self.before.requests), 1)
        self.assertFalse(self.path.exists())
