import sys
import tempfile
import unittest
from pathlib import Path

skill = Path(__file__).resolve().parent / "family-memoir"
sys.path.insert(0, str(skill / "scripts"))
from interview import brief, load_plan
from project import init, DOC


class Interview(unittest.TestCase):
    def setUp(self):
        self.log, self.plan, self.review = [
            load_plan(skill / "assets" / name) for name in
            ("interview-demo.json", "review-demo.json", "review-demo.answer.json")]

    def run_demo(self):
        return brief(self.log, self.plan, self.review)

    def test_new_project(self):
        with tempfile.TemporaryDirectory(dir=skill.parent) as tmp:
            root = Path(tmp).resolve()
            init(root)
            path = root / DOC / "访谈记录.json"
            self.assertIn("开场", brief(load_plan(path))["下一步"])
            path.write_text("已有笔记", encoding="utf8")
            init(root)
            self.assertEqual(path.read_text(encoding="utf8"), "已有笔记")

    def test_priority(self):
        self.log["轮次"] = []
        report = self.run_demo()
        self.assertEqual(report["尚未询问"], ["F01", "S04/字幕/1"])
        self.assertIn("说法冲突", report["下一步"])
        self.assertTrue(any("S02" in item for item in report["编辑先处理"]))

    def test_resume(self):
        for state in ["暂停", "结束"]:
            self.log["状态"] = state
            self.assertEqual(self.run_demo()["下一步"], "停止提问")
        self.log["状态"] = "进行中"
        self.assertEqual(self.run_demo()["下一步"], self.log["轮次"][-1]["问题"])

    def test_pending(self):
        report = self.run_demo()
        self.assertEqual(report["已问仍待核"], ["F01"])
        self.assertEqual(report["尚未询问"], [])
        self.assertEqual(report["候选事实"][0]["复核线索"], ["S01","S02","S03"])
        self.assertEqual(self.plan["facts"]["F01"]["status"], "待核")

    def test_skip(self):
        self.log["轮次"] = [{"主题":"F01", "处理":"记不清"}]
        self.assertNotIn("F01", self.run_demo()["尚未询问"])
        self.log["轮次"].append({"主题":"F01", "处理":"待答", "问题":"再问一次"})
        with self.assertRaises(ValueError):
            self.run_demo()

    def test_no_notes_on_skip(self):
        self.log["轮次"][1]["原话"] = "不应保存"
        with self.assertRaises(ValueError):
            self.run_demo()

    def test_version(self):
        self.plan["facts"]["F01"]["text"] = "已改"
        with self.assertRaises(ValueError):
            self.run_demo()

    def test_free(self):
        result = brief({"状态":"进行中","轮次":[{"主题":"故事/01","处理":"待答","问题":"后来呢？"}]})
        self.assertEqual(result["下一步"], "后来呢？")


if __name__ == "__main__":
    unittest.main()
