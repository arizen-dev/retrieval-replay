import runpy
import unittest
from pathlib import Path


class BulletinPaths(unittest.TestCase):
    def test_same_destination_different_vehicles(self):
        path = Path(__file__).resolve().parents[1] / "examples/paths.py"
        paths = runpy.run_path(str(path))["paths"]
        first, second = ("M", "v1", "N"), ("M", "v2", "N")
        self.assertEqual(paths("east", 7), [first])
        self.assertEqual(paths("east", 8), [first, second])
        self.assertEqual(paths("east", 10), [second])
        self.assertEqual(paths("west", 8), [("M", "v3", "Z")])
        self.assertEqual(paths("east", 15), [])
