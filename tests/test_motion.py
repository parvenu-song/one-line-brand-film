"""Review-page contract. Construct only tiny silent video fixtures."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "one-line-brand-film" / "scripts"))
import motion


def clip(path, fps=24, frames=12, size="80x48"):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-nostdin", "-f", "lavfi",
                    "-i", f"color=c=gray:s={size}:r={fps}", "-an", "-frames:v", str(frames),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


class Motion(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.src = clip(self.root / "声 #1.mp4")
        self.page = self.root / "review" / "动作.html"

    def test_one_default(self):
        d = motion.build(self.src, self.page)
        self.assertEqual(d["scenes"], [dict(name="全片", start=0, end=12, beats=[])])
        self.assertIsNone(d["prior"])
        self.assertEqual(d["current"], "../%E5%A3%B0%20%231.mp4")
        self.assertEqual(d["fps"], 24)
        with self.assertRaises(FileExistsError):
            motion.build(self.src, self.page)

    def test_two_and_safe_json(self):
        old = clip(self.root / "old.mp4")
        d = motion.build(self.src, self.page, before=old, scenes=[
            ("近景", 0, 8, "7,4,4"), ("后景", 8, 12, "-")], title="</script><img>")
        self.assertEqual(d["prior"], "../old.mp4")
        self.assertEqual(d["scenes"][0]["beats"], [4, 7])
        html = self.page.read_text(encoding="utf-8")
        self.assertNotIn("</script><img>", html)
        self.assertNotIn("/*PROJECT*/null", html)
        self.assertEqual(json.loads(re.search(r"const cfg=(.+);", html).group(1)), d)

    def test_mismatched_video(self):
        for i, settings in enumerate([{"fps": 25}, {"frames": 11}, {"size": "64x36"}]):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                motion.build(self.src, self.page, before=clip(self.root / f"{i}.mp4", **settings))
        self.assertFalse(self.page.exists())

    def test_invalid_windows(self):
        for row in [("a", 0, 6, "6"), ("b", -1, 0, "-"), ("c", 3, 3, "-"),
                    ("d", 8, 14, "-"), (" ", 7, 11, "10"), ("a", 2, 6, "x")]:
            with self.subTest(scene=row), self.assertRaises(ValueError):
                motion.windows([row], 12)

    def test_output_type(self):
        with self.assertRaises(ValueError):
            motion.build(self.src, self.root / "unexpected.mp4")


if __name__ == "__main__":
    unittest.main()
