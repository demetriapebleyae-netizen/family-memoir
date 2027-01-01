import sys
import unittest
from pathlib import Path

skill = Path(__file__).resolve().parent / "family-memoir"
sys.path.insert(0, str(skill / "scripts"))
from fact_review import prepare, verify, load_plan


class Review(unittest.TestCase):
    def setUp(self):
        self.plan = load_plan(skill / "assets/review-demo.json")
        self.packet = prepare(self.plan)
        self.answer = load_plan(skill / "assets/review-demo.answer.json")

    def test_replay(self):
        report = verify(self.packet, self.answer)
        self.assertEqual(len(report["文本审查"]), 5)
        self.assertEqual(report["未覆盖"], ["S04 缺旁白文本，未检查"])
        self.assertEqual(report["文本审查"][0]["关联待核"], ["F01"])
        self.assertNotIn("虚构访谈", str(self.packet))

    def test_parts(self):
        rows = self.packet["逐句"]
        self.assertEqual(rows["S03/字幕/1"]["关联"], ["F01"])
        self.assertEqual(rows["S03/旁白/1"]["关联"], ["F02"])

    def test_stale(self):
        self.plan["shots"][1]["captions"][0][2] = "换了稿"
        with self.assertRaises(ValueError):
            verify(prepare(self.plan), self.answer)

    def test_missing(self):
        del self.answer["逐句"]["S03/旁白/1"]
        with self.assertRaises(ValueError):
            verify(self.packet, self.answer)

    def test_fake_id(self):
        self.answer["逐句"]["S02/字幕/1"]["候选"] = "F99"
        with self.assertRaises(ValueError):
            verify(self.packet, self.answer)

    def test_no_evidence(self):
        self.plan["shots"][0]["uses"] = {}
        packet = prepare(self.plan)
        self.answer["版本"] = packet["版本"]
        with self.assertRaises(ValueError):
            verify(packet, self.answer)


if __name__ == "__main__":
    unittest.main()
