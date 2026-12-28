import runpy
import unittest
from pathlib import Path


class ChunkBoundary(unittest.TestCase):
    def test_candidate_loss_vs_packing(self):
        path = Path(__file__).resolve().parents[1] / "examples/chunks.py"
        source = runpy.run_path(str(path))
        trace = source["trace"]
        section = [[0], [1, 2], [3]]
        self.assertEqual(len("\n".join(source["ROWS"][1:3]).encode()), 45)
        self.assertEqual(trace([[0, 1], [2, 3]], 45), ([0, 1], [0, 1]))
        self.assertEqual(trace(section, 45), ([1, 2], [1, 2]))
        self.assertEqual(trace(section, 44), ([1, 2], [1]))
        self.assertEqual(trace(section, 0), ([1, 2], []))
