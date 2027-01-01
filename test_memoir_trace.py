"""在仓库根目录运行 python -B learning/test_memoir_trace.py。"""
from pathlib import Path
import sys
import unittest

skill = Path(__file__).resolve().parent / "family-memoir"
sys.path.insert(0, str(skill / "scripts"))
from memoir_trace import inspect, load_plan, unique


class Lookup(unittest.TestCase):
    def setUp(self):
        self.data = load_plan(skill / "assets/example.json")

    def test_hits(self):
        for key, expected in {"F01": ["S01", "S03"], "F02": ["S02", "S03"],
                              "P01": ["S01", "S02"], "P01/青年": ["S01"]}.items():
            with self.subTest(key=key):
                self.assertEqual([e["镜头"] for e in inspect(self.data, key)["命中"]], expected)

    def test_shared_shot(self):
        for key, part in [("F01", "字幕"), ("F02", "旁白")]:
            with self.subTest(key=key):
                hits = inspect(self.data, key)["命中"]
                shot = next(item for item in hits if item["镜头"] == "S03")
                self.assertEqual(shot["复核"], {key: [part]})
                self.assertEqual(shot["出镜"], [])

    def test_bad_links(self):
        for field, value in [("id", "S02"), ("cast", ["P01/童年"]), ("uses", {"F99": ["字幕"]})]:
            self.setUp()
            self.data["shots"][0][field] = value
            with self.assertRaises(ValueError):
                inspect(self.data)

    def test_source(self):
        fact = self.data["facts"]["F01"]
        del fact["source"]
        self.assertIn("F01 缺来源或参考", inspect(self.data)["全表提醒"])
        fact["status"] = "已确认"
        with self.assertRaises(ValueError):
            inspect(self.data)

    def test_duplicates(self):
        with self.assertRaises(ValueError):
            unique([("F01", {}), ("F01", {})])

    def test_unknown(self):
        with self.assertRaises(ValueError):
            inspect(self.data, "F99")


if __name__ == "__main__":
    unittest.main()
