import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

skill = Path(__file__).resolve().parent / "family-memoir"
sys.path.insert(0, str(skill / "scripts"))
import project
import review
from cut import page, render
from demo import demo
from interview import brief
from memoir_trace import load_plan


class Release(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=skill.parent)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        project.init(self.root)

    def test_other_titles(self):
        folder = self.root / project.EDIT
        film = folder / "院灯_v2.mp4"
        for path in [film, folder/"院灯_v1.mp4", folder/"院落_v1.mp4"]:
            path.write_bytes(b"test")
        with patch.object(project, "check", return_value={}):
            groups = project.audit(film)["groups"]
        self.assertEqual(groups["较早版本待核"]["examples"], ["院灯_v1.mp4"])
        self.assertEqual(groups["保留或待核"]["examples"], ["院落_v1.mp4"])

    def test_preserve_notes(self):
        for name in ('接力记录.md', '人物与场景.md', '复盘.md', '访谈记录.json'):
            note = self.root / project.DOC / name
            self.assertTrue(note.is_file())
            note.write_bytes(b'keep')
            project.init(self.root)
            self.assertEqual(note.read_bytes(), b'keep')

    def test_screening_cues(self):
        movie = self.root / 'demo.mp4'
        movie.with_suffix('.srt').write_text('1\n00:00:00,000 --> 00:00:00,200\n回家了', encoding='utf8')
        with patch.object(review, 'check', return_value={'seconds': 5}), patch.object(review.subprocess, 'Popen') as popen:
            proc = popen.return_value.__enter__.return_value
            proc.stderr = ['[Parsed_blackdetect_0] black_start:1 black_end:2',
                           '[silencedetect] silence_start: 0', '[freezedetect] lavfi.freezedetect.freeze_start: 2']
            proc.wait.return_value = 0
            cues = review.screen(movie)['review_cues']
            self.assertEqual([(x['start_s'], x['end_s']) for x in cues], [(0, .2), (0, 5), (1, 2), (2, 5)])
            proc.wait.return_value = 1
            with self.assertRaises(RuntimeError):
                review.screen(movie)

    def test_same_name(self):
        existing = self.root / project.EDIT / "电影_v1.mp4"
        existing.write_bytes(b"keep")
        with self.assertRaisesRegex(ValueError, "换版本号"):
            render(self.root, {"name":"电影_v1","shots":[{}]})
        self.assertEqual(existing.read_bytes(), b"keep")

    def test_no_demo_overwrite(self):
        with self.assertRaisesRegex(ValueError, "新目录"):
            demo(self.root)

    def test_player(self):
        markup = page(Path("a b.mp4"),"A & B",[(6000,"<回家>")])
        for phrase in ["a%20b.mp4","&lt;回家&gt;",'data-t="6.0"',"视频暂时无法播放","A &amp; B"]:
            self.assertIn(phrase, markup)

    def test_missing_name(self):
        with self.assertRaisesRegex(ValueError, "name"):
            render(self.root, {})

    def test_old_empty_session(self):
        plan = load_plan(skill / "assets/review-demo.json")
        with self.assertRaisesRegex(ValueError, "版本"):
            brief({"状态":"进行中","轮次":[],"版本":"旧稿"}, plan)

    def test_outside_project(self):
        with self.assertRaises(ValueError):
            project.local(self.root, "../other")

    def test_declared_files(self):
        for path in ("SKILL.md","agents/openai.yaml","references/interview.md","scripts/demo.py"):
            self.assertTrue((skill/path).is_file())


if __name__ == "__main__":
    unittest.main()
