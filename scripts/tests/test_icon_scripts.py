"""The icon scripts' review findings, one test each (python3 -m unittest discover -s tests).

Each test was written to fail on the scripts as they were, and passes once its fix is in.
"""
from __future__ import annotations

import io
import re
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from PIL import Image

ICONS = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ICONS), str(ICONS / "_agy-test")]

import iconkit  # noqa: E402

SCRIPTS = [
    p
    for p in ICONS.rglob("*.py")
    if "__pycache__" not in p.parts and "tests" not in p.parts
]


def png(size=(64, 64), color=(255, 0, 255, 255)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", size, color).save(buf, "PNG")
    return buf.getvalue()


class Folders(unittest.TestCase):
    """Finding 5: the scripts named folders that moved, so they failed or found nothing."""

    def test_no_script_names_a_moved_folder(self):
        stale = re.compile(r"/home/[^/]+/Projects/CC-Icons|cut-craft-main-build")
        named = [str(p.relative_to(ICONS)) for p in SCRIPTS if stale.search(p.read_text())]
        self.assertEqual(named, [])

    def test_the_folders_they_use_are_there(self):
        self.assertTrue((iconkit.ICONS / "wood-3d").is_dir())
        self.assertTrue(iconkit.APP_ICONS.is_dir(), iconkit.APP_ICONS)

    def test_the_scripts_import_from_where_they_are(self):
        import gen_3d  # noqa: F401
        import gen_vertex  # noqa: F401
        import fixes

        self.assertTrue(fixes.APP.is_dir() and fixes.STY.is_dir())

    def test_clean_sets_on_an_empty_folder_says_so(self):
        import clean_sets

        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "wood-3d").mkdir()
            report = clean_sets.clean(Path(t), ["wood-3d"])
        self.assertEqual(report, {"wood-3d": 0})


class Twins(unittest.TestCase):
    """Finding 6: icons that must be identical were each generated on their own."""

    def setUp(self):
        import generate_wood3d_icons as w

        self.w = w

    def items(self, *paths):
        return [{"save_as": p} for p in paths]

    def test_both_missing_generates_one_and_copies_it(self):
        todo = self.items("wood-3d/common/open.png", "wood-3d/file/open.png")
        generate, copies = self.w.plan_twins(todo, valid=lambda p: False)
        self.assertEqual([it["save_as"] for it in generate], ["wood-3d/common/open.png"])
        self.assertEqual(copies, [("wood-3d/file/open.png", "wood-3d/common/open.png")])

    def test_one_there_is_copied_to_the_other(self):
        todo = self.items("wood-3d/file/save.png")
        generate, copies = self.w.plan_twins(todo, valid=lambda p: p == "wood-3d/common/save.png")
        self.assertEqual(generate, [])
        self.assertEqual(copies, [("wood-3d/file/save.png", "wood-3d/common/save.png")])

    def test_every_twin_pair_goes_both_ways(self):
        for group in self.w.TWIN_GROUPS:
            for member in group:
                generate, copies = self.w.plan_twins(self.items(*group), valid=lambda p: False)
                self.assertEqual(len(generate), 1)
                self.assertEqual({d for d, _ in copies} | {generate[0]["save_as"]}, set(group))


class Margins(unittest.TestCase):
    """Finding 7: a square image already at the target size kept the model's own margin."""

    def test_a_full_bleed_square_icon_is_fitted_like_any_other(self):
        import generate_missing_icons as g

        im = Image.new("RGBA", (1024, 1024), (255, 0, 255, 255))
        im.paste((40, 90, 200, 255), (10, 10, 1014, 1014))
        buf = io.BytesIO()
        im.convert("RGB").save(buf, "PNG")
        with tempfile.TemporaryDirectory() as t:
            dst = Path(t) / "i.png"
            g.key_out_magenta(buf.getvalue(), dst, target_size=(1024, 1024))
            x0, y0, x1, y1 = Image.open(dst).getbbox()
        margin = 0.08 * 1024
        self.assertGreaterEqual(x0, margin - 2)
        self.assertLessEqual(x1, 1024 - margin + 2)
        self.assertGreaterEqual(y0, margin - 2)


class KeyKeepsTheFixes(unittest.TestCase):
    """Finding 8: running gen_3d.py key again put the rejected pictures back over the fixes."""

    def test_key_rebuilds_the_shipped_3d_icons(self):
        import gen_3d

        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            gen_3d.key(out)
            shipped = ICONS / "3d-icons"
            differ = [
                str(p.relative_to(shipped))
                for p in shipped.rglob("*.png")
                if not (out / p.relative_to(shipped)).is_file()
                or Image.open(out / p.relative_to(shipped)).convert("RGBA").tobytes()
                != Image.open(p).convert("RGBA").tobytes()
            ]
        self.assertEqual(differ, [])


class StoppedRuns(unittest.TestCase):
    """Finding 9: a run stopped mid-write left a broken PNG that later runs took as done."""

    def test_a_cut_off_png_is_not_done(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a.png"
            p.write_bytes(png((256, 256))[:-40])
            self.assertFalse(iconkit.is_done(p))
            p.write_bytes(png())
            self.assertTrue(iconkit.is_done(p))

    def test_a_write_stopped_part_way_leaves_nothing(self):
        class Stop(Exception):
            pass

        with tempfile.TemporaryDirectory() as t:
            dst = Path(t) / "a.png"
            with mock.patch("os.fsync", side_effect=Stop):
                with self.assertRaises(Stop):
                    iconkit.write_atomic(dst, png())
            self.assertEqual(list(Path(t).iterdir()), [])

    def test_gen_3d_makes_a_broken_raw_again(self):
        import gen_3d

        with tempfile.TemporaryDirectory() as t:
            raw = Path(t)
            rel = Path("view/pace_walk.png")
            (raw / rel).parent.mkdir(parents=True)
            (raw / rel).write_bytes(png((256, 256))[:-40])
            with mock.patch.object(gen_3d, "RAW", raw), mock.patch.object(
                gen_3d, "job", return_value=([], "1:1")
            ), mock.patch.object(gen_3d.g, "call_gemini_image", return_value=png()):
                _, status = gen_3d.run(rel, None, 1)
            self.assertEqual(status, "ok")
            self.assertTrue(iconkit.is_done(raw / rel))

    def test_no_script_writes_an_image_in_place(self):
        in_place = re.compile(r"\.write_bytes\(raw\)")
        named = [str(p.relative_to(ICONS)) for p in SCRIPTS if in_place.search(p.read_text())]
        self.assertEqual(named, [])


class ApiKey(unittest.TestCase):
    """Finding 10: the Gemini API key went in the URL, where logs and proxies keep it."""

    def test_the_key_goes_in_a_header(self):
        url, headers = iconkit.endpoint("m", "SECRET")
        self.assertNotIn("SECRET", url)
        self.assertEqual(headers["x-goog-api-key"], "SECRET")

    def test_both_generators_send_it_that_way(self):
        import generate_missing_icons as g
        import generate_wood3d_icons as w

        class Sent(Exception):
            pass

        for call in (
            lambda: g.call_gemini_image("SECRET", "m", {"aspect_ratio": "1:1", "save_as": "x"}, [], max_retries=1),
            lambda: w.call_gemini_image(
                api_key="SECRET", model="m",
                item={"aspect_ratio": "1:1", "save_as": "x", "draw_this": "x", "at24": ""},
                ref_parts=[], max_retries=1,
            ),
        ):
            seen = []

            def urlopen(req, timeout=None):
                seen.append(req)
                raise Sent

            with mock.patch.object(urllib.request, "urlopen", urlopen):
                with self.assertRaises(Exception):
                    call()
            self.assertTrue(seen)
            self.assertNotIn("SECRET", seen[0].full_url)
            self.assertEqual(seen[0].get_header("X-goog-api-key"), "SECRET")


if __name__ == "__main__":
    unittest.main()
