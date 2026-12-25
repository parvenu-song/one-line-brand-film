"""Black-box cut and numeric regression tests. Only disposable, synthetic inputs."""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import numpy as np
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "one-line-brand-film" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import demo
import film
from alignment import Pen, measure, normals
from design import curve, delta, load_json, local, save_json, validate
from media import encoder, preflight, probe, reader
from render import ink_layer


class Timing(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="one-line-plan-"))
        self.data = demo.plan(640, 360)

    def tearDown(self):
        self.root.rmdir()

    def test_two_nibs_and_no_nib(self):
        d = self.data
        s = d["shots"][0]
        another = deepcopy(s["ink"][0])
        another["id"] = "second"
        another["span"] = [5, 55]
        s["ink"].append(another)
        self.assertEqual(validate(d, self.root)["shots"][2]["ink"], [])

    def test_gaps_overlaps_and_repeated_ids(self):
        for key, value in [
            ("start", 74),
            ("start", 76),
            ("end", 145),
            ("id", "setting"),
            ("end", 75),
        ]:
            d = deepcopy(self.data)
            d["shots"][1][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                validate(d, self.root)
        d = self.data
        d["shots"][1]["ink"][0]["span"] = [75, 144]
        with self.assertRaises(ValueError):
            validate(d, self.root)

    def test_source_and_copy(self):
        for key in ("source", "copy_source", "caption"):
            d = deepcopy(self.data)
            del d["mark"][key]
            with self.assertRaises(ValueError):
                validate(d, self.root)

    def test_relative_local_inputs(self):
        for name in (
            "../x",
            "\\\\host\\file",
            "https://example.invalid/movie",
            "/other/file",
            "a/../../b",
            "C:/outside/file",
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                local(self.root, name)

    def test_positions(self):
        p = curve({"arc": [320, 180, 70, 70, 180, 180]})
        np.testing.assert_allclose([p[0], p[-1]], [[250, 180], [390, 180]])
        self.assertAlmostEqual(min(q[1] for q in p), 110)
        p = curve({"cubic": [[1, 9], [1, 7], [8, 9], [11, 20], [18, 22], [14, 6], [24, 6]]})
        np.testing.assert_allclose([p[0], p[-1]], [[1, 9], [24, 6]])
        self.assertEqual(delta({"offset": [[10, 0, 0], [20, 8, -4]]}, 15), (4.0, -2.0))
        d = self.data
        d["shots"][1]["ink"][0]["offset"] = [[80, 0.0, 0.0], [79, 1.0, 2.0]]
        with self.assertRaises(ValueError):
            validate(d, self.root)


class Registration(unittest.TestCase):
    def test_shifted_edge_fits_without_overwriting_geometry(self):
        d = dict(
            id="blade", span=[1, 10], path=[[33, 150], [276, 150]], mode="rising", snap=8, window=8
        )
        pen = Pen(d)
        img = np.zeros((300, 320, 3), "uint8")
        img[:147] = 212
        self.assertEqual(measure(img, pen.ideal, d)["status"], "review")
        self.assertEqual(measure(img, pen.path(6, img), d)["status"], "within")
        self.assertTrue(np.all(pen.ideal[:, 1] == 150))
        self.assertEqual(measure(img * 0, pen.ideal, d)["measured"], 0)

    def test_tinted_boundary_same_luminance(self):
        d = dict(id="amber", span=[0, 5], path=[[12, 127.5], [242, 127.5]], mode="warm")
        a = np.full((256, 256, 3), 150, "uint8")
        a[128:] = [201, 144, 60]
        pen = Pen(d)
        self.assertEqual(measure(a, pen.ideal, d)["status"], "within")
        self.assertEqual(measure(a, pen.ideal, {**d, "mode": "gradient"})["status"], "review")
        self.assertEqual(measure(a, pen.ideal, {**d, "mode": "reflection"})["status"], "visual")

    def test_double_band_and_mask(self):
        a = np.full((256, 256, 3), 24, "uint8")
        a[122:134] = 200
        a[126:130] = 156
        d = dict(id="rail", span=[0, 10], path=[[25, 127.5], [230, 127.5]], mode="ridge", window=10)
        p = Pen(d).ideal
        self.assertEqual(measure(a, p, d)["status"], "within")
        self.assertEqual(measure(a, p + 3 * normals(p), d)["status"], "review")
        mask = np.zeros((256, 256), "uint8")
        mask[:, 100:145] = 255
        layer = np.asarray(ink_layer((256, 256), [(p, 1.0)], [], mask))
        self.assertEqual(layer[:, 110:130, 3].max(), 0)
        self.assertGreater(layer[:, 48:60, 3].max(), 90)


class Export(unittest.TestCase):
    def invoke(self, args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return film.main(list(map(str, args)))

    def test_new_uses_an_empty_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "两 个 字"
            self.assertEqual(
                self.invoke(
                    ["new", "纸船", "--out", root, "--size", "720x1280", "--seconds", "15"]
                ),
                0,
            )
            d = load_json(root / "plan.json")
            self.assertEqual((d["brand"], d["frames"], d["height"]), ("纸船", 450, 1280))
            self.assertEqual(self.invoke(["new", "重写", "--out", root]), 2)
            self.assertEqual(load_json(root / "plan.json"), d)
            self.assertEqual(self.invoke(["check", root / "plan.json"]), 2)

    def test_render_reopen_three_tracks_and_reject_bad_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "中文 试片"
            root.mkdir()
            planfile = root / "plan.json"
            d = {
                "brand": "试片",
                "title": "灯 </script> & 门",
                "story": "两束光沿门框向下，门开了。",
                "distribution": "internal",
                "version": 1,
                "width": 192,
                "height": 320,
                "fps": 24,
                "frames": 48,
                "reveal": 31,
                "cover_frame": 13,
                "audio": None,
                "mark": {
                    "file": "mark.png",
                    "background": "#0a111e",
                    "source": "synthetic",
                    "scale": 0.55,
                },
                "shots": [
                    {
                        "id": "rails",
                        "plate": "rails.mp4",
                        "source": "test",
                        "start": 0,
                        "end": 24,
                        "beat": "左右两道光",
                        "mask": "mask.png",
                        "ink": [
                            {
                                "id": str(i),
                                "path": [[v, 60], [v, 250]],
                                "edge": "framed",
                                "span": [i + 2, i + 20],
                                "mode": "bright",
                                "window": 5,
                            }
                            for i, v in enumerate([52, 140])
                        ],
                    },
                    {
                        "id": "hold",
                        "plate": "rest.mp4",
                        "source": "test",
                        "start": 24,
                        "end": 31,
                        "beat": "门开",
                        "ink": [],
                    },
                ],
            }
            save_json(planfile, d)
            Image.new("L", (192, 320), 0).save(root / "mask.png")
            art = np.zeros((320, 192, 4), np.uint8)
            art[60:251, 48:57] = [218, 101, 57, 255]
            art[60:251, 136:145] = [92, 146, 162, 255]
            Image.fromarray(art).save(root / "mark.png")
            for n, filename in [(24, "rails.mp4"), (7, "rest.mp4")]:
                with encoder(root / filename, d) as write:
                    for f in range(n):
                        plate = np.zeros((320, 192, 3), "uint8")
                        plate[:, [52, 140], :] = 230
                        plate[5 + f : 11 + f] = 24
                        write(plate.tobytes())
            out = root / "cut"
            self.assertEqual(self.invoke(["render", planfile, "--out", out]), 0)
            self.assertEqual(self.invoke(["render", planfile, "--out", out]), 2)
            report = load_json(out / "report.json")
            self.assertFalse(report["attention"])
            self.assertEqual(report["tip_tests"], 36)
            self.assertEqual(len(report["measurements"]), 6)
            self.assertNotIn("灯 </script>", (out / "review.html").read_text(encoding="utf-8"))
            for name, n in [("film.mp4", 48), ("ink.mov", 31), ("clean.mp4", 48)]:
                self.assertEqual(int(probe(out / name)[0]["nb_read_frames"]), n)
            with reader(out / "ink.mov", d, 31, "rgba", select=[0, 16]) as frames:
                self.assertEqual(next(frames)[:, :, 3].max(), 0)
                self.assertGreater(next(frames)[:, :, 3].max(), 130)
            bad = deepcopy(d)
            bad["shots"][0]["plate"] = "rest.mp4"
            with self.assertRaisesRegex(ValueError, "expected 24 frames"):
                preflight(bad, root)
            self.assertEqual(self.invoke(["guides", planfile, "--out", root / "maps"]), 0)
            self.assertEqual(len(list((root / "maps").glob("*.svg"))), 2)
            glass = (root / "maps" / "monitor" / "01_rails.svg").read_text(encoding="utf-8")
            self.assertNotIn("<rect", glass)
            self.assertIn("<polyline", glass)
            self.assertIn("HOLD", (root / "maps" / "02_hold.svg").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
