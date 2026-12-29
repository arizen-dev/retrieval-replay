"""Use actual source bytes and a separate tenant with overlapping local IDs."""

import sqlite3
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]

# Isolated wheel tests need the archived benchmarks, never the source package.
with patch.object(sys, "path", [str(ROOT), *sys.path]):
    from benchmarks import drift


class Drift(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute(
            "CREATE VIRTUAL TABLE guides USING fts5(tenant UNINDEXED, source UNINDEXED, headings, body UNINDEXED)"
        )
        body = (ROOT / "docs/search.md").read_bytes()
        self.docs = {"search": body}
        for tenant in drift.TENANTS:
            drift.index(self.db, tenant, self.docs)
        self.hit = drift.lookup(self.db, "east", "fusion decision")
        self.assertIsNotNone(self.hit)

    def test_equal_length_edit_needs_rebuild(self):
        live = {"search": self.docs["search"].replace(b"zero.", b"none.", 1)}
        self.assertEqual(len(live["search"]), len(self.docs["search"]))
        self.assertEqual(drift.deliver("east", self.hit, live), ("stale", []))
        drift.index(self.db, "east", live)
        updated = drift.lookup(self.db, "east", "fusion decision")
        self.assertEqual(self.hit[:2], updated[:2])
        self.assertEqual(drift.deliver("east", updated, live), ("current", ["search"]))
        self.assertEqual(
            drift.lookup(self.db, "west", "fusion decision")[2], self.docs["search"]
        )

    def test_cache_scope_even_for_identical_payloads(self):
        shared, cheap = drift.snapshot(self.db, shared=True)
        scoped, full = drift.snapshot(self.db)
        self.assertEqual((cheap, full), (20, 40))
        key = "west", 16
        self.assertEqual(shared[key][1:], scoped[key][1:])
        self.assertEqual(
            drift.deliver("west", shared[key], self.docs), ("wrong_tenant", [])
        )
        self.assertEqual(
            drift.deliver("west", scoped[key], self.docs), ("current", ["search"])
        )

    def test_authority_absent_vs_withdrawn(self):
        self.assertEqual(drift.deliver("east", self.hit, None), ("unknown", []))
        self.assertEqual(drift.deliver("east", self.hit, {}), ("withdrawn", []))
        self.assertEqual(drift.deliver("east", None, self.docs), ("empty", []))

    def test_tenant_mismatch_survives_authority_outage(self):
        self.assertEqual(drift.deliver("west", self.hit, None), ("wrong_tenant", []))
