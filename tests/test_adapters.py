"""Offline checks with synthetic records in exported field layouts."""

import json
import shutil
import subprocess
import sys
import unittest

from support import CliCase


def response(key, hits):
    call = {"type": "file_search_call", "status": "completed"}
    if hits is not None:
        call["results"] = [{"file_id": x, "text": "PRIVATE"} for x in hits]
    return {
        "id": "resp_unique",
        "object": "response",
        "status": "completed",
        "metadata": {"question_id": key},
        "output": [call, {"type": "message", "content": []}],
    }


def run(key, hits):
    return {
        "run_type": "retriever",
        "status": None,
        "end_time": "1970-01-01T00:00:02Z",
        "extra": {"metadata": {"question_id": key}},
        "outputs": {"documents": [{"id": x, "page_content": "PRIVATE"} for x in hits]},
    }


def event(key, hits):
    return {
        "class_name": "RetrievalEndEvent",
        "tags": {"question_id": key},
        "str_or_query_bundle": "<script>PRIVATE</script>",
        "nodes": [
            {"node": {"id_": x, "text": "PRIVATE"}, "score": i}
            for i, x in enumerate(hits)
        ],
    }


def trace(key, hits):
    values = {
        "openinference.span.kind": "RETRIEVER",
        "metadata": json.dumps({"question_id": key}),
        "retrieval.documents.0.document.content": "PRIVATE",
    }
    for i, hit in reversed(list(enumerate(hits))):
        values[f"retrieval.documents.{i}.document.id"] = hit
    span = {
        "attributes": [
            {"key": k, "value": {"stringValue": v}} for k, v in values.items()
        ]
    }
    return {"resourceSpans": [{"scopeSpans": [{"spans": [span]}]}]}


class Adapters(CliCase):
    def compare(self, code, reason, fmt, before, after, *args):
        keys = ["q", "r"][: len(before)]
        plan = {
            "k": 2,
            "allowed": {s: ["a", "b"] for s in ("before", "after")},
            "questions": [
                {"id": key, "text": key, "valid": {"before": ["a"], "after": ["a"]}}
                for key in keys
            ],
        }
        self.path.write_text(json.dumps(plan))
        paths = [self.root / side for side in ("before", "after")]
        for path, rows in zip(paths, [before, after]):
            path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        out = self.run_cli(
            code, reason, "diff", *paths, "--plan", self.path, "--format", fmt, *args
        )
        self.assertNotIn("PRIVATE", out)
        return out

    def test_order_and_projection(self):
        for fmt, make in [
            ("llamaindex", event),
            ("otlp", trace),
            ("langsmith", run),
            ("openai", response),
        ]:
            with self.subTest(fmt=fmt):
                target = self.root / fmt
                self.compare(
                    1,
                    "lost top-1",
                    fmt,
                    [make("q", ["a", "b"])],
                    [make("q", ["b", "a"])],
                    "--export",
                    target,
                )
                data = target.read_text()
                self.assertNotIn("PRIVATE", data)
                self.assertEqual(
                    json.loads(data)["after"]["q"], {"hits": ["b", "a"], "stages": None}
                )
                self.run_cli(1, "HOLD", "replay", target, "--plain")

    def test_ambiguous_evidence(self):
        multiple = response("q", ["a"])
        multiple["output"].append(multiple["output"][0])
        for fmt, good, bad in [
            ("openai", response("q", ["a"]), multiple),
            ("openai", response("q", ["a"]), response("q", ["a"]) | run("q", ["b"])),
            ("otlp", trace("q", ["a"]), trace("q", [])),  # content without an ID
            ("langsmith", run("q", ["a"]), run("q", ["a", "a"])),
            ("langsmith", run("q", ["a"]), dict(run("q", ["a"]), end_time=None)),
        ]:
            with self.subTest(fmt=fmt):
                self.compare(2, "INCONCLUSIVE", fmt, [good], [bad])

    def test_omitted_results_vs_empty(self):
        good = response("q", ["a"])
        self.compare(2, "missing ranks", "openai", [good], [response("q", None)])
        self.compare(1, "new false refusal", "openai", [good], [response("q", [])])

    def test_denial_overrides_unobserved(self):
        self.compare(
            1,
            "source outside allowlist",
            "openai",
            [response("q", ["a"]), response("r", ["a"])],
            [response("q", None), response("r", ["a", "PRIVATE"])],
        )

    @unittest.skipUnless(shutil.which("prlimit"), "requires prlimit")
    def test_interrupted_report(self):
        rows = [run("q", ["a"])]
        self.compare(0, "PASS", "langsmith", rows, rows)
        page = self.root / "report.html"
        result = subprocess.run(
            [
                "prlimit",
                "--fsize=512",
                "--",
                sys.executable,
                "-B",
                "-m",
                "retrieval_replay",
                "diff",
                self.root / "before",
                self.root / "after",
                "--format",
                "langsmith",
                "--plan",
                self.path,
                "--html",
                page,
            ],
            check=False,
            text=True,
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 2, result)
        self.assertIn("HTML write failed", result.stdout)
        self.assertFalse(page.exists())

    def test_single_file_report(self):
        for fmt, make in (("llamaindex", event), ("otlp", trace), ("langsmith", run)):
            for code, verdict, hits in ((0, "PASS", ["a"]), (1, "HOLD", ["b"])):
                path = self.root / f"{fmt}-{code}.html"
                self.compare(
                    code,
                    verdict,
                    fmt,
                    [make("q", ["a"])],
                    [make("q", hits)],
                    "--html",
                    path,
                )
                page = path.read_text()
                self.assertIn(verdict, page)
                self.assertIn("Content-Security-Policy", page)
                self.assertNotIn("PRIVATE", page)
                self.assertNotIn("<script", page)
                self.assertEqual(path.stat().st_mode & 0o077, 0)
                out = self.compare(
                    code or 2,
                    "HTML write failed",
                    fmt,
                    [make("q", ["a"])],
                    [make("q", hits)],
                    "--html",
                    path,
                )
                self.assertIn("lost top-1" if code else "INCONCLUSIVE", out)
                self.assertEqual(page, path.read_text())

    def test_event_identity_and_missing_nodes(self):
        good = event("q", ["a"])
        for bad in (
            dict(good, class_name="RetrievalStartEvent"),
            dict(good, tags={}),
            dict(good, nodes=[{"node": {"id": "a"}}]),
            dict(good, nodes=None),
        ):
            self.compare(2, "INCONCLUSIVE", "llamaindex", [good], [bad])
        self.compare(1, "new false refusal", "llamaindex", [good], [event("q", [])])

    def test_otlp_batch_preserves_questions_and_checks_tail(self):
        before = [trace("q", ["a"]), trace("r", ["a"])]
        batch = trace("r", ["a"])
        batch["resourceSpans"].extend(before[0]["resourceSpans"])
        self.compare(0, "PASS", "otlp", before, [batch])
        batch["resourceSpans"].append(batch["resourceSpans"][0])
        self.compare(2, "duplicate question", "otlp", before, [batch])
