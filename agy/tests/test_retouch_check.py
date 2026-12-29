"""Tests of scripts/retouch_check.py (the same file runs in the Claude, Codex and Antigravity editions).

Only pictures drawn here are used. Nothing is generated, sent or installed. The output of the program is checked
for what it must never contain: a path, a file name or anything typed.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest import mock

from PIL import Image, ImageChops, ImageDraw, ImageEnhance

HERE = Path(__file__).resolve().parents[1]
SCRIPT_DIR = HERE / "scripts" if (HERE / "scripts" / "retouch_check.py").is_file() else \
    HERE / "plugins" / "sodam-renderboss" / "scripts"
SCRIPT = SCRIPT_DIR / "retouch_check.py"
sys.path.insert(0, str(SCRIPT_DIR))


def _own(name: str):
    """This edition's script <name>, by path, under the name the scripts use for each other."""
    path = SCRIPT_DIR / f"{name}.py"
    module = sys.modules.get(name)
    if module is None or Path(getattr(module, "__file__", None) or "").resolve() != path:
        spec = importlib.util.spec_from_file_location(name, path)
        module = sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


_spec = importlib.util.spec_from_file_location("retouch_check_under_test", SCRIPT)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
builtin_guard = _own("builtin_guard")  # the script imports its sibling by this name

SECRET = "SECRETNAME"


def scene(shift: int = 0, dot: bool = False, dark: int = 0, size=(320, 180)) -> Image.Image:
    picture = Image.new("RGB", size, (255 - dark, 255 - dark, 255 - dark))
    pen = ImageDraw.Draw(picture)
    pen.rectangle((40 + shift, 40, 200 + shift, 140), outline=(0, 0, 0), width=4)
    if dot:
        pen.rectangle((250, 20, 252, 22), fill=(0, 0, 0))
    return picture


def room(sofa=(120, 80, 60), move: int = 0, add: int = 0) -> Image.Image:
    """A small furnished room: a lit wall, a graded floor, a window, a sofa, a picture (and one extra object)."""
    picture = Image.new("RGB", (320, 180), (225, 220, 210))
    pen = ImageDraw.Draw(picture)
    for y in range(110, 180):
        pen.line((0, y, 320, y), fill=(150 + (y - 110) // 3, 120 + (y - 110) // 3, 90))
    pen.rectangle((200, 20, 290, 90), fill=(180, 210, 240), outline=(60, 60, 60), width=3)
    pen.rectangle((40 + move, 70, 150 + move, 130), fill=sofa, outline=(30, 20, 20), width=3)
    pen.rectangle((60, 40, 80, 60), fill=(90, 140, 90))
    if add:  # one dark object; `add` is its width (its height is three quarters of it)
        pen.rectangle((160, 110, 160 + add, 110 + add * 3 // 4), fill=(20, 20, 20))
    return picture


def light_ramp(picture: Image.Image, lowest: float) -> Image.Image:
    """Multiply the picture by a light that falls off from right (full) to left (lowest) like a window light."""
    width, height = picture.size
    row = Image.new("L", (width, 1))
    row.putdata([int(255 * (lowest + (1 - lowest) * x / (width - 1))) for x in range(width)])
    ramp = row.resize((width, height))
    return ImageChops.multiply(picture, Image.merge("RGB", (ramp, ramp, ramp)))


def reencode(picture: Image.Image, quality: int) -> Image.Image:
    buffer = io.BytesIO()
    picture.save(buffer, "JPEG", quality=quality)
    return Image.open(io.BytesIO(buffer.getvalue())).convert("RGB")


def snapshot(folder: Path) -> list:
    found = []
    for base, folders, files in os.walk(folder):
        for name in sorted(folders + files):
            path = Path(base) / name
            found.append((path.relative_to(folder).as_posix(), path.stat().st_size if path.is_file() else -1))
    return sorted(found)


def make_link(link: Path, target: Path) -> bool:
    try:
        if os.name == "nt":
            done = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                                  capture_output=True, check=False)
            return done.returncode == 0
        os.symlink(target, link, target_is_directory=True)
        return True
    except OSError:
        return False


def _small(status: os.stat_result) -> os.stat_result:
    """The same status, but claiming that the file is empty (to test a file that grows after it was looked at)."""
    values = list(status)
    values[6] = 0
    return os.stat_result(values)


class Base(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.parent = Path(holder.name).resolve()
        self.root = self.parent / "work"
        self.root.mkdir()
        (self.root / "in").mkdir()

    def save(self, name: str, picture: Image.Image, **options) -> str:
        picture.save(self.root / name, **options)
        return name

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), *args], capture_output=True,
                              text=True, encoding="utf-8", check=False)

    def compare(self, original: str, result: str, *more: str) -> subprocess.CompletedProcess:
        return self.run_cli("compare", "--root", str(self.root), "--original", original, "--result", result, *more)

    def call(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = mod.main(argv)
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def assert_fixed_refusal(self, done: subprocess.CompletedProcess, code: str | None = None) -> None:
        self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
        self.assertEqual(done.stdout, "")
        for text in (SECRET, str(self.parent), self.parent.name, "Traceback"):
            self.assertNotIn(text, done.stderr)
        self.assertTrue(done.stderr.startswith("retouch_check.py: error: "))
        if code is not None:
            self.assertIn(mod.SENTENCES[code], done.stderr)

    def requests(self, items: list[dict] | str, name: str = "requests.json") -> str:
        text = items if isinstance(items, str) else json.dumps({"version": 1, "requests": items})
        (self.root / name).write_text(text, encoding="utf-8")
        return name

    def good_batch(self) -> list[dict]:
        self.save("in/a.png", scene())
        self.save("in/b.png", scene(shift=10))
        return [{"name": "a", "input": "in/a.png", "ratio": "16:9", "out_dir": "out/a"},
                {"name": "b", "input": "in/b.png", "ratio": "16:9", "out_dir": "out/b"}]

    def batch(self, command: str, name: str) -> subprocess.CompletedProcess:
        return self.run_cli(command, "--root", str(self.root), "--requests", name)


class CompareVerdictTests(Base):
    def test_same_picture_in_two_files_is_fine(self) -> None:
        self.save("a.png", scene())
        self.save("b.png", scene())
        done = self.compare("a.png", "b.png")
        self.assertEqual(done.returncode, 0, done.stderr)
        answer = json.loads(done.stdout)
        self.assertEqual(answer["verdict"], "no_shape_change_found")
        self.assertTrue(answer["same_bytes"])
        self.assertEqual(answer["metrics"]["edge_changed"], 0)

    def test_lighting_change_alone_is_not_a_shape_change(self) -> None:
        self.save("a.png", scene())
        self.save("b.png", scene(dark=70))
        done = self.compare("a.png", "b.png")
        self.assertEqual(done.returncode, 0, done.stdout)
        metrics = json.loads(done.stdout)["metrics"]
        self.assertTrue(metrics["area_over_limit"])
        self.assertFalse(metrics["edge_over_limit"])

    def verdict(self, first: Image.Image, second: Image.Image) -> tuple[int, dict]:
        self.save("a.png", first)
        self.save("b.png", second)
        done = self.compare("a.png", "b.png")
        return done.returncode, json.loads(done.stdout)

    def test_lighting_and_material_changes_are_not_a_shape_change(self) -> None:
        base = room()
        cases = {
            "brighter": ImageEnhance.Brightness(base).enhance(1.3),
            "darker": ImageEnhance.Brightness(base).enhance(0.6),
            "less contrast": ImageEnhance.Contrast(base).enhance(0.5),
            "much less contrast": ImageEnhance.Contrast(base).enhance(0.3),
            "light falls off to one side": light_ramp(base, 0.5),
            "strong fall off": light_ramp(base, 0.3),
            "sofa in another colour": room(sofa=(60, 100, 140)),
            "sofa in grey": room(sofa=(150, 150, 150)),
            "jpeg re-saved at 75": reencode(base, 75),
            "jpeg re-saved at 60": reencode(base, 60),
        }
        for label, changed in cases.items():
            with self.subTest(case=label):
                code, answer = self.verdict(base, changed)
                self.assertEqual((code, answer["verdict"]), (0, "no_shape_change_found"), answer["metrics"])

    def test_real_changes_in_a_furnished_room_are_suspected(self) -> None:
        base = room()
        for label, changed in {"sofa moved": room(move=40), "sofa nudged": room(move=15),
                               "big object added": room(add=140)}.items():
            with self.subTest(case=label):
                code, answer = self.verdict(base, changed)
                self.assertEqual((code, answer["verdict"]), (1, "shape_change_suspected"), answer["metrics"])

    def test_an_object_that_takes_the_colour_of_the_wall_is_a_real_change(self) -> None:
        base = room()
        gone = base.copy()
        ImageDraw.Draw(gone).rectangle((35, 65, 160, 135), fill=(225, 220, 210))  # the sofa is painted over
        self.assertEqual(self.verdict(base, gone)[0], 1)

    def test_known_misses_stay_pinned(self) -> None:
        """Limits that the docs state. If one of these starts to be caught, the docs must change with it."""
        base = room()
        small = base.copy()
        ImageDraw.Draw(small).rectangle((300, 150, 306, 156), fill=(20, 20, 20))  # a small object
        self.assertEqual(self.verdict(base, small)[0], 0)
        # a moderate object: its outline is under 15 percent of all the edge lines of the room ...
        self.assertEqual(self.verdict(base, room(add=80))[0], 0)
        # ... and a lower edge limit catches it
        self.save("a.png", base)
        self.save("b.png", room(add=80))
        self.assertEqual(self.compare("a.png", "b.png", "--edge-limit", "50").returncode, 1)

    def test_known_false_positives_stay_pinned(self) -> None:
        self.assertEqual(self.verdict(room(), reencode(room(), 30))[0], 1)  # a very hard JPEG squeeze
        faint = Image.new("RGB", (320, 180), (255, 255, 255))
        ImageDraw.Draw(faint).rectangle((100, 50, 220, 130), outline=(246, 246, 246), width=3)
        clipped = ImageEnhance.Brightness(faint).enhance(1.2)  # a faint line is lost in clipped white
        self.assertEqual(self.verdict(faint, clipped)[0], 1)

    def test_edge_level_follows_the_picture_itself(self) -> None:
        flat = [0] * 256
        flat[0] = 1000
        self.assertEqual(mod.edge_level(flat), mod.EDGE_FLOOR)
        strong = [0] * 256
        strong[0], strong[200] = 9000, 1000
        self.assertEqual(mod.edge_level(strong), 50)
        weak = [0] * 256
        weak[0], weak[100] = 9000, 1000
        self.assertEqual(mod.edge_level(weak), 25)

    def test_moved_lines_are_suspected(self) -> None:
        self.save("a.png", scene())
        self.save("b.png", scene(shift=60))
        done = self.compare("a.png", "b.png")
        self.assertEqual(done.returncode, 1, done.stdout)
        answer = json.loads(done.stdout)
        self.assertEqual(answer["verdict"], "shape_change_suspected")
        self.assertTrue(answer["metrics"]["edge_over_limit"])

    def test_added_object_on_a_plain_wall_is_suspected(self) -> None:
        self.save("a.png", Image.new("RGB", (320, 180), "white"))
        added = Image.new("RGB", (320, 180), "white")
        ImageDraw.Draw(added).rectangle((100, 50, 220, 130), fill=(10, 10, 10))
        self.save("b.png", added)
        self.assertEqual(self.compare("a.png", "b.png").returncode, 1)

    def test_a_tiny_change_stays_under_the_limit(self) -> None:
        self.save("a.png", scene())
        self.save("b.png", scene(dot=True))
        done = self.compare("a.png", "b.png")
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertGreater(json.loads(done.stdout)["metrics"]["edge_changed"], 0)

    def test_limits_zero_and_thousand(self) -> None:
        self.save("a.png", scene())
        self.save("b.png", scene(dot=True))
        self.assertEqual(self.compare("a.png", "b.png", "--edge-limit", "0").returncode, 1)
        self.save("c.png", scene(shift=60))
        self.assertEqual(self.compare("a.png", "c.png", "--edge-limit", "1000", "--area-limit", "1000").returncode, 0)

    def test_limit_boundary_equal_passes_and_one_more_exceeds(self) -> None:
        for limit, whole in ((0, 5), (1, 1000), (150, 1000), (150, 2000), (999, 1000), (1000, 7)):
            at = limit * whole // 1000
            if at * 1000 != limit * whole:
                continue
            with self.subTest(limit=limit, whole=whole):
                self.assertFalse(mod.exceeds(at, whole, limit))
                self.assertTrue(mod.exceeds(at + 1, whole, limit))
        self.assertFalse(mod.exceeds(150, 1000, 150))
        self.assertTrue(mod.exceeds(151, 1000, 150))
        self.assertFalse(mod.exceeds(0, 0, 0))

    def test_decision_table(self) -> None:
        self.assertEqual(mod.decide(0, 0, 0, 100, 150, 100), (False, False, False))
        self.assertEqual(mod.decide(151, 1000, 0, 1000, 150, 100), (True, False, True))
        self.assertEqual(mod.decide(150, 1000, 0, 1000, 150, 100), (False, False, False))
        self.assertEqual(mod.decide(0, 1000, 999, 1000, 150, 100), (False, True, False))  # lighting only
        self.assertEqual(mod.decide(76, 1000, 999, 1000, 150, 100), (False, True, True))  # area + over half the edges
        self.assertEqual(mod.decide(75, 1000, 999, 1000, 150, 100), (False, True, False))  # exactly half is not over
        self.assertEqual(mod.decide(5, 0, 999, 1000, 150, 100), (False, True, False))  # no edges at all

    def test_whole_difference_is_the_whole_picture(self) -> None:
        self.save("a.png", Image.new("RGB", (64, 64), "black"))
        self.save("b.png", Image.new("RGB", (64, 64), "white"))
        done = self.compare("a.png", "b.png")
        self.assertEqual(json.loads(done.stdout)["metrics"]["area_change_per_mille"], 1000)

    def test_limits_must_be_whole_numbers_up_to_1000(self) -> None:
        self.save("a.png", scene())
        self.save("b.png", scene())
        for bad in ("-1", "1001", "1.5", "nan", "inf", "1e3", "", " 5", "٣", "99999999999999999999"):
            with self.subTest(value=bad):
                done = self.compare("a.png", "b.png", "--edge-limit", bad)
                self.assertEqual(done.returncode, 2)
                self.assertNotIn(bad.strip() or "x", done.stderr.replace("--edge-limit", "").replace("options", ""))


class NoOutlineTests(Base):
    def test_different_pictures_without_any_outline_say_so_and_still_exit_zero(self) -> None:
        self.save("a.png", Image.new("RGB", (320, 180), (200, 200, 200)))
        self.save("b.png", Image.new("RGB", (320, 180), (230, 200, 200)))
        done = self.compare("a.png", "b.png")
        answer = json.loads(done.stdout)
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(answer["metrics"]["edge_union"], 0)
        self.assertEqual(answer["verdict"], "no_shape_change_found")
        self.assertIn("no_edges_to_judge", answer["notes"])

    def test_the_note_is_not_there_when_there_are_outlines_or_the_bytes_are_equal(self) -> None:
        self.save("a.png", scene())
        self.save("b.png", scene(dark=10))
        self.save("flat.png", Image.new("RGB", (320, 180), (200, 200, 200)))
        self.save("same.png", Image.new("RGB", (320, 180), (200, 200, 200)))
        for first, second in (("a.png", "b.png"), ("flat.png", "same.png")):
            with self.subTest(first=first):
                answer = json.loads(self.compare(first, second).stdout)
                self.assertNotIn("no_edges_to_judge", answer["notes"])


class CompareSizeAndKindTests(Base):
    def test_different_size_is_not_compared(self) -> None:
        self.save("a.png", scene())
        self.save("b.png", scene(size=(320, 200)))
        done = self.compare("a.png", "b.png")
        self.assertEqual(done.returncode, 3)
        answer = json.loads(done.stdout)
        self.assertEqual((answer["verdict"], answer["reason"], answer["metrics"]), ("not_compared", "ratio_differs", None))

    def test_same_ratio_other_size_says_size_differs(self) -> None:
        self.save("a.png", scene())
        self.save("b.png", scene(size=(640, 360)))
        done = self.compare("a.png", "b.png")
        self.assertEqual(done.returncode, 3)
        self.assertEqual(json.loads(done.stdout)["reason"], "size_differs")

    def test_exif_rotation_is_applied_before_the_size_is_compared(self) -> None:
        exif = Image.Exif()
        exif[0x0112] = 6
        self.save("a.jpg", scene(size=(40, 20)), exif=exif, quality=95)
        self.save("b.png", Image.new("RGB", (20, 40), "white"))
        done = self.compare("a.jpg", "b.png")
        self.assertIn(done.returncode, (0, 1), done.stderr)
        self.assertEqual(json.loads(done.stdout)["original"]["width"], 20)

    def test_alpha_and_icc_are_noted(self) -> None:
        translucent = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        self.save("a.png", translucent, icc_profile=b"x" * 128)
        self.save("b.png", Image.new("RGB", (64, 64), "white"))
        done = self.compare("a.png", "b.png")
        self.assertEqual(done.returncode, 0, done.stderr)
        answer = json.loads(done.stdout)
        self.assertEqual(sorted(answer["notes"]), ["alpha_differs", "icc_differs", "no_edges_to_judge"])  # flat pictures
        self.assertEqual(answer["metrics"]["area_changed"], 0)  # a clear picture is laid over white

    def test_refused_kinds_have_fixed_sentences(self) -> None:
        self.save("good.png", scene())
        cases = {
            "format": lambda: Image.new("P", (64, 64)).save(self.root / "k.gif"),
            "frames": lambda: Image.new("RGB", (64, 64), "red").save(
                self.root / "k.png", save_all=True, append_images=[Image.new("RGB", (64, 64), "blue")]),
            "depth": lambda: Image.new("I;16", (64, 64)).save(self.root / "k.png"),
            "color": lambda: Image.new("CMYK", (64, 64)).save(self.root / "k.jpg"),
            "image_size": lambda: Image.new("RGB", (4, 4)).save(self.root / "k.png"),
        }
        names = {"format": "k.gif", "frames": "k.png", "depth": "k.png", "color": "k.jpg", "image_size": "k.png"}
        for code, make in cases.items():
            with self.subTest(code=code):
                make()
                self.assert_fixed_refusal(self.compare(names[code], "good.png"), code)
                self.assert_fixed_refusal(self.compare("good.png", names[code]), code)

    def test_too_many_pixels_and_too_wide_pictures_are_refused(self) -> None:
        Image.new("1", (4000, 4000)).save(self.root / "big.png")  # a tiny file with 16 million pixels
        Image.new("1", (9000, 8)).save(self.root / "wide.png")
        self.save("good.png", scene())
        self.assert_fixed_refusal(self.compare("big.png", "good.png"), "image_size")
        self.assert_fixed_refusal(self.compare("wide.png", "good.png"), "image_size")

    def test_damaged_pictures_are_refused(self) -> None:
        noisy = Image.frombytes("RGB", (200, 200), os.urandom(200 * 200 * 3))
        self.save("noisy.png", noisy)
        data = (self.root / "noisy.png").read_bytes()
        (self.root / "cut.png").write_bytes(data[: len(data) // 2])
        (self.root / "empty.png").write_bytes(b"")
        (self.root / "text.png").write_bytes(b"not a picture " + SECRET.encode())
        self.save("good.png", scene())
        for name in ("cut.png", "empty.png", "text.png"):
            with self.subTest(name=name):
                self.assert_fixed_refusal(self.compare(name, "good.png"), "unreadable")

    def test_a_file_over_the_size_limit_is_refused(self) -> None:
        self.save("a.png", scene())
        self.save("b.png", scene())
        with mock.patch.object(mod, "MAX_IMAGE_BYTES", 100):
            code, out, err = self.call(["compare", "--root", str(self.root), "--original", "a.png", "--result", "b.png"])
        self.assertEqual((code, out), (2, ""))
        self.assertIn(mod.SENTENCES["too_large"], err)

    def test_a_pillow_warning_or_failure_is_one_fixed_refusal(self) -> None:
        self.save("a.png", scene())
        self.save("b.png", scene())

        def warns(*_args, **_kwargs):
            warnings.warn(f"{SECRET} in a warning")
            raise AssertionError("not reached")

        with mock.patch.object(mod.Image, "open", warns):
            code, out, err = self.call(["compare", "--root", str(self.root), "--original", "a.png", "--result", "b.png"])
        self.assertEqual((code, out), (2, ""))
        self.assertNotIn(SECRET, err)
        self.assertIn(mod.SENTENCES["unreadable"], err)

    def test_only_one_file_name_is_not_compared_with_itself(self) -> None:
        self.save("a.png", scene())
        self.assert_fixed_refusal(self.compare("a.png", "a.png"), "same_file")


class BoundaryTests(Base):
    def test_unsafe_paths_are_refused_without_echo(self) -> None:
        self.save("a.png", scene())
        outside = self.parent / f"{SECRET}.png"
        scene().save(outside)
        absolute = str(outside)
        for bad in (f"..\\{SECRET}.png", f"../{SECRET}.png", absolute, f"/{SECRET}.png", f"C:{SECRET}.png",
                    f"{SECRET}.png ", f"{SECRET}.", "CON.png", f"{SECRET}:stream", f"{SECRET}\x01", "", ".", f"a/../{SECRET}.png",
                    f"sub//{SECRET}.png", "x" * 300):
            with self.subTest(path=bad):
                self.assert_fixed_refusal(self.compare(bad, "a.png"))

    def test_missing_folder_and_special_inputs_are_refused(self) -> None:
        self.save("a.png", scene())
        (self.root / "folder.png").mkdir()
        self.assert_fixed_refusal(self.compare(f"{SECRET}.png", "a.png"), "not_file")
        self.assert_fixed_refusal(self.compare("folder.png", "a.png"), "not_file")
        self.assert_fixed_refusal(self.compare("a.png/more.png", "a.png"), "not_file")

    def test_a_second_name_for_the_same_file_is_refused(self) -> None:
        self.save("a.png", scene())
        os.link(self.root / "a.png", self.root / "b.png")
        self.assert_fixed_refusal(self.compare("a.png", "b.png"), "not_file")

    def test_links_and_junctions_are_never_followed(self) -> None:
        outside = self.parent / "elsewhere"
        outside.mkdir()
        scene().save(outside / "a.png")
        if not make_link(self.root / "linked", outside):
            self.skipTest("this system cannot make a directory link")
        self.save("good.png", scene())
        self.assert_fixed_refusal(self.compare("linked/a.png", "good.png"), "link")
        self.assert_fixed_refusal(self.compare("good.png", "linked/a.png"), "link")

    def test_a_linked_work_folder_or_parent_is_refused(self) -> None:
        real = self.parent / "real"
        (real / "sub").mkdir(parents=True)
        scene().save(real / "sub" / "a.png")
        scene().save(real / "sub" / "b.png")
        link = self.parent / "alias"
        if not make_link(link, real):
            self.skipTest("this system cannot make a directory link")
        for root in (link, link / "sub"):
            with self.subTest(root=root.name):
                done = self.run_cli("compare", "--root", str(root), "--original", "a.png", "--result", "b.png")
                self.assert_fixed_refusal(done, "root")
        done = self.run_cli("compare", "--root", str(real / "sub"), "--original", "a.png", "--result", "b.png")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assert_fixed_refusal(self.run_cli("compare", "--root", str(real / "missing"), "--original", "a.png",
                                               "--result", "b.png"), "root")

    def open_guard(self) -> mod.Guard:
        guard = mod.Guard()
        self.addCleanup(guard.close)
        guard.open_root(str(self.root))
        return guard

    def test_a_path_swapped_while_it_is_read_is_caught(self) -> None:
        self.save("a.png", scene())
        outside = self.parent / "outside.png"
        scene(shift=5).save(outside)
        guard = self.open_guard()
        real_open = os.open

        def swap_then_open(path, flags, *more, **named):
            descriptor = real_open(path, flags, *more, **named)
            if str(path).endswith("a.png") and not (flags & os.O_WRONLY):
                os.close(descriptor)  # the file under the name is replaced by another one before the check
                descriptor = real_open(outside, flags, *more)
            return descriptor

        with mock.patch.object(mod.os, "open", swap_then_open), self.assertRaises(mod.Refusal) as caught:
            mod.read_inside(guard, "a.png", 1_000_000)
        self.assertIn(caught.exception.code, ("changed", "outside"))

    def test_the_boundary_is_checked_again_after_reading(self) -> None:
        self.save("a.png", scene())
        guard = self.open_guard()
        real = mod.require_inside
        calls = []

        def second_time_fails(descriptor, opened, root_status):
            calls.append(1)
            if len(calls) == 2:
                raise mod.Refusal("outside")
            return real(descriptor, opened, root_status)

        with mock.patch.object(mod, "require_inside", second_time_fails), self.assertRaises(mod.Refusal) as caught:
            mod.read_inside(guard, "a.png", 1_000_000)
        self.assertEqual((len(calls), caught.exception.code), (2, "outside"))

    def test_held_folders_cannot_be_moved_on_windows(self) -> None:
        """The work folder, every folder above it and every folder walked below it are held open. Windows then
        refuses to rename them, so a checked path cannot be pointed somewhere else afterwards."""
        if os.name != "nt":
            self.skipTest("the rename block is a Windows property; other systems work by descriptor")
        self.save("in/a.png", scene())
        (self.root / "out" / "x").mkdir(parents=True)
        guard = self.open_guard()
        guard.locate(["in", "a.png"])
        guard.has_entries(guard.locate(["out", "x"]))
        for label, folder in (("work folder", self.root), ("above it", self.parent), ("walked", self.root / "in"),
                              ("output", self.root / "out" / "x"), ("above output", self.root / "out")):
            with self.subTest(folder=label), self.assertRaises(OSError):
                os.rename(folder, folder.with_name(folder.name + "-moved"))
        guard.close()
        os.rename(self.root / "in", self.root / "in2")  # held no more: free again

    def test_the_root_is_opened_before_the_folders_above_it_are_judged(self) -> None:
        order = []
        real_open, real_lstat = mod._open_directory, os.lstat

        def open_first(*args):
            order.append("open")
            return real_open(*args)

        def count(path, *more, **named):
            order.append("lstat")
            return real_lstat(path, *more, **named)

        with mock.patch.object(mod, "_open_directory", open_first), mock.patch.object(mod.os, "lstat", count):
            self.open_guard()
        self.assertEqual(order[0], "open")
        self.assertIn("lstat", order)

    def test_too_many_folders_are_refused(self) -> None:
        for number in range(5):
            (self.root / f"d{number}").mkdir()
        guard = self.open_guard()
        with mock.patch.object(mod, "MAX_FOLDERS", 3), self.assertRaises(mod.Refusal) as caught:
            for number in range(5):
                guard.locate([f"d{number}", "x"])
        self.assertEqual(caught.exception.code, "limits")

    def test_a_system_without_held_folders_is_refused(self) -> None:
        with mock.patch.object(mod, "_NT", False), mock.patch.object(mod, "_DIR_FD", False):
            code, out, err = self.call(["compare", "--root", str(self.root), "--original", "a.png", "--result", "b.png"])
        self.assertEqual((code, out), (2, ""))
        self.assertIn(mod.SENTENCES["platform"], err)


class WritesNothingTests(Base):
    """There is no report file option: the answer goes to the screen only, and the program never writes."""

    def setUp(self) -> None:
        super().setUp()
        self.save("a.png", scene())
        self.save("b.png", scene(shift=60))

    def test_the_report_option_is_gone(self) -> None:
        before = snapshot(self.parent)
        for command in (["compare", "--original", "a.png", "--result", "b.png"],
                        ["preflight", "--requests", "r.json"], ["run", "--requests", "r.json"]):
            with self.subTest(command=command[0]):
                done = self.run_cli(*command, "--root", str(self.root), "--report", "check.json")
                self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
                self.assertEqual(done.stdout, "")
                self.assertIn(mod.USAGE_SENTENCE, done.stderr)
                self.assertNotIn("check.json", done.stderr)
        self.assertEqual(snapshot(self.parent), before)

    def test_no_text_of_the_program_offers_a_report_file(self) -> None:
        helps = [self.run_cli(*command, "--help").stdout for command in ([], ["compare"], ["preflight"], ["run"])]
        for text in helps + [mod.__doc__] + list(mod.SENTENCES.values()):
            self.assertNotIn("--report", text)
            self.assertFalse(any(word in text.lower() for word in ("report file", "report path", "a new file")), text)
        self.assertFalse(any(name.startswith("report_") for name in mod.SENTENCES))
        self.assertFalse(hasattr(mod, "publish_report"))

    def test_nothing_is_created_changed_or_removed_by_any_command(self) -> None:
        """Writing, creating, renaming and removing are all made to fail: the three commands still answer."""
        name = self.requests(self.good_batch())
        real_open = os.open

        def reading_only(path, flags, *more, **named):
            self.assertEqual(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND), 0, flags)
            return real_open(path, flags, *more, **named)

        def forbidden(*_args, **_named):
            raise AssertionError("the program wrote")

        names = ("link", "unlink", "remove", "rename", "replace", "mkdir", "makedirs", "rmdir", "symlink", "truncate")
        patches = [mock.patch.object(mod.os, "open", reading_only)] + [
            mock.patch.object(mod.os, item, forbidden) for item in names if hasattr(mod.os, item)]
        before = snapshot(self.parent)
        with contextlib.ExitStack() as stack:
            for patched in patches:
                stack.enter_context(patched)
            for argv in (["compare", "--original", "a.png", "--result", "b.png"],
                         ["preflight", "--requests", name], ["run", "--requests", name]):
                code, out, err = self.call([*argv, "--root", str(self.root)])
                self.assertIn(code, (0, 1), err)
                self.assertTrue(json.loads(out))
        self.assertEqual(snapshot(self.parent), before)

    def test_the_documented_call_leaves_no_new_file_anywhere_not_even_compiled_python(self) -> None:
        """Run it the way the docs do (`python scripts/retouch_check.py ...`, no -B) from a clean copy of the script
        folder, in a separate process that watches every write, create, rename and delete from before the first
        import. Neither the script folder nor the work folder may get a new file or a __pycache__ folder."""
        copy = self.parent / "scripts"
        copy.mkdir()
        for source in SCRIPT_DIR.glob("*.py"):
            (copy / source.name).write_bytes(source.read_bytes())
        watcher = (
            "import json, os, runpy, sys\n"
            "seen = []\n"
            "def hook(event, args):\n"
            "    if event == 'open' and isinstance(args[2], int) and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT"
            " | os.O_TRUNC | os.O_APPEND):\n"
            "        seen.append(event)\n"
            "    elif event in ('os.mkdir', 'os.rename', 'os.remove', 'os.rmdir', 'os.link', 'os.symlink', 'os.truncate'):\n"
            "        seen.append(event)\n"
            "sys.addaudithook(hook)\n"
            "script = sys.argv[1]\n"
            "sys.path.insert(0, os.path.dirname(script))\n"
            "sys.argv = sys.argv[1:]\n"
            "try:\n"
            "    runpy.run_path(script, run_name='__main__')\n"
            "except SystemExit as stop:\n"
            "    code = stop.code\n"
            "else:\n"
            "    code = 0\n"
            "sys.stderr.write('WRITES ' + json.dumps(seen) + '\\n')\n"
            "raise SystemExit(code)\n")
        environment = {key: value for key, value in os.environ.items() if key != "PYTHONDONTWRITEBYTECODE"}
        self.save("a.png", scene())
        self.save("b.png", scene(shift=60))
        cases = (["compare", "--original", "a.png", "--result", "b.png"],)
        name = self.requests(self.good_batch())
        before = snapshot(self.parent)
        cases += (["preflight", "--requests", name], ["run", "--requests", name])
        for argv in cases:
            with self.subTest(command=argv[0]):
                done = subprocess.run([sys.executable, "-X", "utf8", "-c", watcher, str(copy / "retouch_check.py"),
                                       *argv, "--root", str(self.root)], capture_output=True, text=True,
                                      encoding="utf-8", check=False, env=environment, cwd=str(self.parent))
                self.assertIn(done.returncode, (0, 1), done.stderr)
                self.assertIn("WRITES []", done.stderr)
                self.assertEqual(snapshot(self.parent), before)
                self.assertFalse(list(self.parent.rglob("__pycache__")))
                self.assertFalse(list(self.parent.rglob("*.pyc")))

    def test_the_script_turns_bytecode_writing_off_before_its_imports(self) -> None:
        source = SCRIPT.read_text(encoding="utf-8")
        marker = "sys.dont_write_bytecode = True"
        self.assertIn(marker, source)
        for first_import in ("import argparse", "from PIL import", "import builtin_guard"):
            self.assertLess(source.index(marker), source.index(first_import))

    def test_the_help_does_not_teach_overwriting_a_file_and_names_the_windows_limit(self) -> None:
        text = self.run_cli("--help").stdout
        self.assertNotIn(">", text.split("positional arguments")[0].replace("-->", ""))
        self.assertNotIn("check.json", text.replace("--edge-limit", ""))
        self.assertIn("generation service", text)
        self.assertIn("On Windows", text)
        self.assertIn("a move is not prevented", text)
        self.assertNotIn("sent anywhere", text)

    def test_root_may_be_any_folder_but_the_paths_below_it_stay_short_and_relative(self) -> None:
        done = self.compare("a.png", "b.png")
        self.assertEqual(done.returncode, 1, done.stderr)
        for bad in ("//server/share/a.png", "\\\\server\\share\\a.png", "C:/a.png", "../a.png"):
            with self.subTest(path=bad):
                self.assert_fixed_refusal(self.compare(bad, "b.png"))
        for command in ([], ["compare"]):
            text = self.run_cli(*command, "--help").stdout
            self.assertIn("network folder", text)
            self.assertIn("short relative", text)
            self.assertNotIn("no network", text.lower())


class PreflightTests(Base):
    def test_a_good_batch_is_ready_and_writes_nothing(self) -> None:
        name = self.requests(self.good_batch())
        before = snapshot(self.parent)
        done = self.batch("preflight", name)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        answer = json.loads(done.stdout)
        self.assertEqual((answer["ready"], answer["problems"], answer["requests"]), (True, [], 2))
        self.assertEqual(snapshot(self.parent), before)
        for text in (str(self.parent), "in/a.png", "out/a"):
            self.assertNotIn(text, done.stdout)

    def test_one_bad_request_stops_the_whole_batch_and_lists_every_problem(self) -> None:
        batch = self.good_batch()
        (self.root / "out" / "b").mkdir(parents=True)
        (self.root / "out" / "b" / "old.png").write_bytes(b"x")
        batch.append({"name": "c", "input": "in/none.png", "ratio": "16:9", "out_dir": "out/c"})
        batch.append({"name": "d", "input": "in/a.png", "ratio": "1:1", "out_dir": "out/d"})
        name = self.requests(batch)
        before = snapshot(self.parent)
        done = self.batch("preflight", name)
        self.assertEqual(done.returncode, 1)
        answer = json.loads(done.stdout)
        self.assertFalse(answer["ready"])
        found = {item["request"]: item["codes"] for item in answer["problems"]}
        self.assertEqual(found[2], ["out_not_empty"])
        self.assertEqual(found[3], ["not_file"])
        self.assertEqual(found[4], ["duplicate_input", "ratio_mismatch"])
        self.assertNotIn(1, found)
        self.assertEqual(snapshot(self.parent), before)

    def test_output_folder_rules(self) -> None:
        batch = self.good_batch()[:1]
        (self.root / "out").mkdir()
        for label, prepare, code in (
            ("file", lambda: (self.root / "out" / "a").write_bytes(b"x"), "out_not_directory"),
            ("hidden file", lambda: ((self.root / "out" / "a").mkdir(), (self.root / "out" / "a" / ".hidden").write_bytes(b"")),
             "out_not_empty"),
        ):
            with self.subTest(case=label):
                prepare()
                done = self.batch("preflight", self.requests(batch))
                self.assertEqual(json.loads(done.stdout)["problems"][0]["codes"], [code])
                if (self.root / "out" / "a").is_dir():
                    for item in (self.root / "out" / "a").iterdir():
                        item.unlink()
                    (self.root / "out" / "a").rmdir()
                else:
                    (self.root / "out" / "a").unlink()
        (self.root / "out" / "a").mkdir()
        self.assertEqual(self.batch("preflight", self.requests(batch)).returncode, 0)  # empty folder is fine

    def test_overlapping_aliased_and_inside_outputs(self) -> None:
        base = self.good_batch()
        cases = {
            "same": [base[0], {**base[1], "out_dir": "out/a"}],
            "case": [base[0], {**base[1], "out_dir": "OUT/A"}],
            "nested": [base[0], {**base[1], "out_dir": "out/a/inner"}],
            "backslash": [base[0], {**base[1], "out_dir": "out\\a\\inner"}],
            "holds input": [base[0], {**base[1], "out_dir": "in"}],
            "twice": [base[0], {**base[0], "name": "again", "out_dir": "out/z"}],
        }
        wanted = {"same": "duplicate_output", "case": "duplicate_output", "nested": "outputs_overlap",
                  "backslash": "outputs_overlap", "holds input": "input_inside_output", "twice": "duplicate_input"}
        for label, batch in cases.items():
            with self.subTest(case=label):
                done = self.batch("preflight", self.requests(batch))
                self.assertEqual(done.returncode, 1, done.stdout)
                codes = {code for item in json.loads(done.stdout)["problems"] for code in item["codes"]}
                self.assertIn(wanted[label], codes)

    def test_the_same_output_folder_through_two_names_is_found_by_identity(self) -> None:
        batch = self.good_batch()
        (self.root / "out" / "a").mkdir(parents=True)
        batch[1]["out_dir"] = "out/a"
        codes = {c for item in json.loads(self.batch("preflight", self.requests(batch)).stdout)["problems"]
                 for c in item["codes"]}
        self.assertIn("duplicate_output", codes)

    def codes_of(self, batch: list[dict]) -> dict[int, list[str]]:
        done = self.batch("preflight", self.requests(batch))
        return {item["request"]: item["codes"] for item in json.loads(done.stdout)["problems"]}

    def test_missing_outputs_are_compared_by_the_folder_they_will_be_in(self) -> None:
        """Names of folders that do not exist yet are compared below the identity of the folder that exists."""
        base = self.good_batch()
        (self.root / "out").mkdir()
        cases = {
            "other case of a missing name": ("out/New", "out/new", "duplicate_output"),
            "other case of the existing parent": ("OUT/new", "out/new", "duplicate_output"),
            "parent spelled with a backslash": ("out\\new", "out/new", "duplicate_output"),
            "missing inside missing": ("out/new", "OUT/NEW/inner", "outputs_overlap"),
            "missing inside missing, deeper": ("out/new/a", "out/NEW/a/b/c", "outputs_overlap"),
            "existing inside existing": ("out", "out/new", "outputs_overlap"),
        }
        for label, (first, second, wanted) in cases.items():
            with self.subTest(case=label):
                found = self.codes_of([{**base[0], "out_dir": first}, {**base[1], "out_dir": second}])
                self.assertIn(wanted, {code for codes in found.values() for code in codes}, found)
        found = self.codes_of([{**base[0], "out_dir": "out/one"}, {**base[1], "out_dir": "out/two"}])
        self.assertEqual(found, {})  # beside each other is fine

    def test_an_input_inside_its_own_output_folder_is_a_problem(self) -> None:
        batch = self.good_batch()[:1]
        batch[0]["out_dir"] = "in"
        self.assertEqual(self.codes_of(batch), {1: ["input_inside_output", "out_not_empty"]})

    def test_the_same_input_through_another_spelling_is_a_duplicate(self) -> None:
        batch = self.good_batch()
        batch[1]["input"] = "IN\\A.PNG"
        self.assertIn("duplicate_input", self.codes_of(batch)[2])

    def test_pictures_are_read_within_the_budget_and_not_after_it(self) -> None:
        batch = self.good_batch() + [{"name": "c", "input": "in/c.png", "ratio": "16:9", "out_dir": "out/c"}]
        self.save("in/c.png", scene(shift=20))
        size = (self.root / "in" / "a.png").stat().st_size
        decoded = []
        real = mod.decode
        with mock.patch.object(mod, "MAX_BATCH_BYTES", size + 5), \
                mock.patch.object(mod, "decode", lambda data: decoded.append(1) or real(data)):
            code, out, _err = self.call(["preflight", "--root", str(self.root), "--requests", self.requests(batch)])
        answer = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(len(decoded), 1)  # the second and third pictures were never read or decoded
        self.assertEqual({item["request"]: item["codes"] for item in answer["problems"]},
                         {2: ["batch_too_large"], 3: ["batch_too_large"]})
        self.assertEqual(answer["batch"], ["batch_too_large"])

    def test_a_file_bigger_than_what_is_left_is_not_read_at_all(self) -> None:
        batch = self.good_batch()
        for name in ("in/a.png", "in/b.png"):
            self.save(name, Image.frombytes("RGB", (160, 90), os.urandom(160 * 90 * 3)))  # about 43 000 bytes each
        reads = []
        real = os.fdopen
        with mock.patch.object(mod, "MAX_BATCH_BYTES", 10_000), \
                mock.patch.object(mod.os, "fdopen", lambda *args, **named: reads.append(1) or real(*args, **named)):
            code, out, _err = self.call(["preflight", "--root", str(self.root), "--requests", self.requests(batch)])
        self.assertEqual(code, 1, out)
        # only the request file itself was opened for reading, before the budget of the pictures exists
        self.assertEqual(len(reads), 1)
        self.assertEqual({tuple(item["codes"]) for item in json.loads(out)["problems"]}, {("batch_too_large",)})

    def test_what_was_really_read_is_taken_off_at_once(self) -> None:
        self.save("a.png", scene())
        guard = mod.Guard()
        self.addCleanup(guard.close)
        guard.open_root(str(self.root))
        size = (self.root / "a.png").stat().st_size
        guard.budget = mod.Budget(size * 2)
        mod.read_inside(guard, "a.png", 1_000_000)
        self.assertEqual(guard.budget.left, size)
        mod.read_inside(guard, "a.png", 1_000_000)
        self.assertEqual(guard.budget.left, 0)
        with self.assertRaises(mod.Refusal) as caught:
            mod.read_inside(guard, "a.png", 1_000_000)
        self.assertEqual(caught.exception.code, "batch_too_large")

    def test_a_file_that_grows_while_it_is_read_cannot_pass_the_budget(self) -> None:
        self.save("a.png", scene())
        guard = mod.Guard()
        self.addCleanup(guard.close)
        guard.open_root(str(self.root))
        size = (self.root / "a.png").stat().st_size
        guard.budget = mod.Budget(size - 1)
        real = os.fstat
        with mock.patch.object(mod.os, "fstat", lambda fd: _small(real(fd))), self.assertRaises(mod.Refusal) as caught:
            mod.read_inside(guard, "a.png", 1_000_000)  # fstat said "small", the file is bigger than what is left
        self.assertEqual(caught.exception.code, "batch_too_large")
        self.assertEqual(guard.budget.left, 0)

    def test_input_and_output_below_a_link_are_problems(self) -> None:
        outside = self.parent / "elsewhere"
        outside.mkdir()
        if not make_link(self.root / "linked", outside):
            self.skipTest("this system cannot make a directory link")
        batch = self.good_batch()[:1]
        batch[0]["out_dir"] = "linked/out"
        done = self.batch("preflight", self.requests(batch))
        self.assertEqual(json.loads(done.stdout)["problems"][0]["codes"], ["out_link"])
        self.assertEqual(list(outside.iterdir()), [])

    def test_ratio_list_comes_from_the_edition(self) -> None:
        expected = getattr(builtin_guard, "AGY_SUPPORTED_RATIOS", builtin_guard.RATIOS)
        self.assertEqual(mod.RATIOS, tuple(expected))
        self.save("in/a.png", scene())
        for ratio in mod.RATIOS:
            with self.subTest(ratio=ratio):
                code, _out, _err = self.call(["preflight", "--root", str(self.root), "--requests", self.requests(
                    [{"name": "a", "input": "in/a.png", "ratio": ratio, "out_dir": "out/a"}])])
                self.assertIn(code, (0, 1))  # accepted by the list (the picture itself may not fit the ratio)
        for ratio in ("7:5", "16:9 ", "16/9", "auto", ""):
            with self.subTest(ratio=ratio):
                self.assert_fixed_refusal(self.batch("preflight", self.requests(
                    [{"name": "a", "input": "in/a.png", "ratio": ratio, "out_dir": "out/a"}])), "requests")

    def test_ratio_tolerance_is_in_integers(self) -> None:
        self.assertTrue(mod.ratio_fits((1600, 900), "16:9"))
        self.assertTrue(mod.ratio_fits((1632, 900), "16:9"))  # exactly 2 percent wider
        self.assertFalse(mod.ratio_fits((1633, 900), "16:9"))
        self.assertFalse(mod.ratio_fits((900, 1600), "16:9"))


class RequestFileTests(Base):
    def refused(self, text: str) -> None:
        self.save("in/a.png", scene())
        self.assert_fixed_refusal(self.batch("preflight", self.requests(text)), "requests")

    def good(self, **change) -> dict:
        return {"name": "a", "input": "in/a.png", "ratio": "16:9", "out_dir": "out/a", **change}

    def doc(self, requests, version=1, **extra) -> str:
        return json.dumps({"version": version, "requests": requests, **extra})

    def test_schema_is_closed(self) -> None:
        good = self.good()
        for label, text in {
            "empty list": self.doc([]),
            "version 2": self.doc([good], version=2),
            "version true": self.doc([good], version=True),
            "version text": self.doc([good], version="1"),
            "unknown top key": self.doc([good], extra=1),
            "unknown request key": self.doc([{**good, "extra": "x"}]),
            "missing key": self.doc([{k: v for k, v in good.items() if k != "ratio"}]),
            "number value": self.doc([{**good, "ratio": 1}]),
            "duplicate name": self.doc([good, self.good(name="a", out_dir="out/b")]),
            "bad name": self.doc([self.good(name="Bad Name")]),
            "name starts with dash": self.doc([self.good(name="-a")]),
            "too many": self.doc([self.good(name=f"r{n}", out_dir=f"o/{n}") for n in range(51)]),
            "long path": self.doc([self.good(input="a/" * 200)]),
            "not an object": "[1]",
            "not json": "{" + SECRET,
            "nan": '{"version": NaN, "requests": []}',
            "float": '{"version": 1.0, "requests": []}',
            "big number": '{"version": 1' + "0" * 400 + ', "requests": []}',
            "duplicate key": '{"version": 1, "version": 1, "requests": []}',
            "deep": "[" * 5000 + "]" * 5000,
            "bad utf8": None,
        }.items():
            with self.subTest(case=label):
                if text is None:
                    self.save("in/a.png", scene())
                    (self.root / "requests.json").write_bytes(b'{"version": 1, "requests": \xff\xfe}')
                    self.assert_fixed_refusal(self.batch("preflight", "requests.json"), "requests")
                else:
                    self.refused(text)

    def test_oversized_request_file_is_refused_by_the_read_limit(self) -> None:
        text = self.doc([self.good()]) + " " * (mod.MAX_REQUEST_BYTES + 10)
        self.save("in/a.png", scene())
        self.assert_fixed_refusal(self.batch("preflight", self.requests(text)), "too_large")

    def test_request_file_is_read_inside_the_root_like_a_picture(self) -> None:
        (self.parent / "outside.json").write_text(self.doc([self.good()]), encoding="utf-8")
        self.assert_fixed_refusal(self.batch("preflight", "../outside.json"), "path")
        self.assert_fixed_refusal(self.batch("preflight", "missing.json"), "not_file")

    def test_fifty_requests_are_accepted(self) -> None:
        many = []
        for number in range(50):
            self.save(f"in/p{number}.png", scene(shift=number))
            many.append(self.good(name=f"r{number}", input=f"in/p{number}.png", out_dir=f"out/{number}"))
        done = self.batch("preflight", self.requests(many))
        self.assertEqual(done.returncode, 0, done.stdout)


class RunTests(Base):
    def test_a_good_batch_is_walked_in_order_without_writing(self) -> None:
        name = self.requests(self.good_batch())
        before = snapshot(self.parent)
        done = self.batch("run", name)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        answer = json.loads(done.stdout)
        self.assertEqual([step["request"] for step in answer["steps"]], [1, 2])
        self.assertEqual({step["state"] for step in answer["steps"]}, {"checked"})
        self.assertIsNone(answer["stopped_at"])
        self.assertIn("nothing was generated", answer["note"])
        self.assertNotIn("success", done.stdout.lower())
        self.assertNotIn("reserved", done.stdout.lower())
        self.assertEqual(snapshot(self.parent), before)

    def test_a_bad_batch_never_starts(self) -> None:
        batch = self.good_batch()
        batch[1]["input"] = "in/none.png"
        done = self.batch("run", self.requests(batch))
        self.assertEqual(done.returncode, 1)
        answer = json.loads(done.stdout)
        self.assertEqual((answer["steps"], answer["stopped_at"], answer["codes"]), ([], 0, ["not_file"]))

    def test_each_step_is_checked_again_and_the_first_problem_stops_without_retry(self) -> None:
        name = self.requests(self.good_batch())
        real = mod.look
        calls = []

        def changing(guard, request):
            calls.append(request["name"])
            facts = real(guard, request)
            if len(calls) == 6:  # the second request, looked at again right before its own step
                facts.codes.add("not_empty_now")
            return facts

        with mock.patch.object(mod, "look", changing):
            code, out, _err = self.call(["run", "--root", str(self.root), "--requests", name])
        answer = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual((answer["stopped_at"], answer["codes"], [s["request"] for s in answer["steps"]]),
                         (2, ["not_empty_now"], [1]))
        # two for the batch gate, then the WHOLE batch before every step: no retry after the stop
        self.assertEqual(calls, ["a", "b", "a", "b", "a", "b"])

    def test_a_folder_that_fills_up_before_its_step_stops_the_walk(self) -> None:
        name = self.requests(self.good_batch())
        real = mod.look
        seen = []

        def fill_second_folder(guard, request):
            seen.append(request["name"])
            if len(seen) == 3:  # request 1, looked at again right before its step: request 2's folder fills up
                (self.root / "out" / "b").mkdir(parents=True)
                (self.root / "out" / "b" / "late.png").write_bytes(b"x")
            return real(guard, request)

        with mock.patch.object(mod, "look", fill_second_folder):
            code, out, _err = self.call(["run", "--root", str(self.root), "--requests", name])
        answer = json.loads(out)
        self.assertEqual((code, answer["stopped_at"], answer["codes"]), (1, 2, ["out_not_empty"]))

    def test_the_cross_checks_are_made_again_before_every_step(self) -> None:
        name = self.requests(self.good_batch())
        real = mod.cross
        calls = []

        def late_overlap(all_facts):
            found = real(all_facts)
            calls.append(len(all_facts))
            if len(calls) == 3:  # before step 2 something now overlaps request 2
                found[1].add("outputs_overlap")
            return found

        with mock.patch.object(mod, "cross", late_overlap):
            code, out, _err = self.call(["run", "--root", str(self.root), "--requests", name])
        answer = json.loads(out)
        self.assertEqual((code, answer["stopped_at"], answer["codes"]), (1, 2, ["outputs_overlap"]))
        self.assertEqual(calls, [2, 2, 2])  # the gate and each step see the whole set

    def test_a_rule_broken_for_a_later_request_stops_before_the_step_is_recorded(self) -> None:
        """The cross-check is made for ALL requests before each step: a duplicate or overlap that appears after the
        gate stops the walk at the step being checked, so no earlier step is recorded as checked."""
        name = self.requests(self.good_batch())
        real = mod.cross
        calls = []

        def late_duplicate(all_facts):
            found = real(all_facts)
            calls.append(1)
            if len(calls) == 2:  # right before step 1 the batch rule breaks for request 2 only
                found[1].add("duplicate_output")
            return found

        with mock.patch.object(mod, "cross", late_duplicate):
            code, out, _err = self.call(["run", "--root", str(self.root), "--requests", name])
        answer = json.loads(out)
        self.assertEqual((code, answer["stopped_at"], answer["codes"], answer["steps"], answer["ok"]),
                         (1, 1, ["duplicate_output"], [], False))

    def test_step_checks_have_a_size_budget_of_their_own(self) -> None:
        name = self.requests(self.good_batch())
        made = []
        real = mod.Budget

        class Counting(real):
            def __init__(self, total):
                super().__init__(total)
                made.append(self)

        with mock.patch.object(mod, "Budget", Counting):
            code, _out, _err = self.call(["run", "--root", str(self.root), "--requests", name])
        self.assertEqual(code, 0)
        self.assertEqual(len(made), 3)  # the request file, the gate, the steps
        sizes = sum((self.root / "in" / f"{n}.png").stat().st_size for n in "ab")
        self.assertEqual(made[1].left, mod.MAX_BATCH_BYTES - sizes)
        self.assertEqual(made[2].left, mod.MAX_BATCH_BYTES - sizes)  # each step read its own picture once

    def test_the_step_budget_stops_the_walk(self) -> None:
        batch = self.good_batch()
        name = self.requests(batch)
        size = (self.root / "in" / "a.png").stat().st_size
        real = mod.Budget
        made = []

        def budgets(total):
            made.append(1)
            return real(total if len(made) < 3 else size + 5)  # the step phase can read about one picture

        with mock.patch.object(mod, "Budget", budgets):
            code, out, _err = self.call(["run", "--root", str(self.root), "--requests", name])
        answer = json.loads(out)
        self.assertEqual((code, answer["stopped_at"], answer["codes"]), (1, 2, ["batch_too_large"]))


class FixedExitTests(Base):
    def test_usage_errors_never_repeat_what_was_typed(self) -> None:
        for args in (["--" + SECRET], ["compare", "--" + SECRET, "x"], ["compare", SECRET], [SECRET],
                     ["compare", "--original"], ["compare", "--root", SECRET], ["preflight"], [],
                     ["compare", "--edge-limit", SECRET, "--original", "a", "--result", "b"],
                     ["compare", "--orig", "a", "--result", "b"]):
            with self.subTest(args=args):
                done = self.run_cli(*args)
                self.assertEqual(done.returncode, 2)
                self.assertNotIn(SECRET, done.stdout + done.stderr)
                self.assertIn(mod.USAGE_SENTENCE, done.stderr)
                self.assertNotIn("Traceback", done.stderr)

    def test_help_lists_examples_and_exit_codes_for_every_command(self) -> None:
        for args in ([], ["compare"], ["preflight"], ["run"]):
            done = self.run_cli(*args, "--help")
            self.assertEqual(done.returncode, 0)
            self.assertIn("usage: retouch_check.py", done.stdout)
        top = self.run_cli("--help").stdout
        for text in ("compare", "preflight", "run", "Exit code:", "examples:", "requests.json"):
            self.assertIn(text, top)

    def test_every_other_exit_is_the_same_one(self) -> None:
        self.save("a.png", scene())
        self.save("b.png", scene())
        for label, patched in (("interrupt", mock.patch.object(mod, "execute", side_effect=KeyboardInterrupt)),
                               ("failure", mock.patch.object(mod, "execute", side_effect=RuntimeError(SECRET))),
                               ("memory", mock.patch.object(mod, "compare", side_effect=MemoryError(SECRET))),
                               ("recursion", mock.patch.object(mod, "compare", side_effect=RecursionError(SECRET)))):
            with self.subTest(case=label), patched:
                code, out, err = self.call(["compare", "--root", str(self.root), "--original", "a.png", "--result", "b.png"])
            self.assertEqual((code, out), (2, ""))
            self.assertNotIn(SECRET, err)
            self.assertTrue(err.startswith("retouch_check.py: error: "))
            self.assertEqual(err.count("\n"), 1)

    def test_a_missing_pillow_is_one_fixed_sentence(self) -> None:
        folder = self.parent / "bare"
        folder.mkdir()
        (folder / "retouch_check.py").write_bytes(SCRIPT.read_bytes())
        (folder / "builtin_guard.py").write_text("raise ImportError('x')\n", encoding="utf-8")
        done = subprocess.run([sys.executable, "-B", "-I", str(folder / "retouch_check.py"), "--help"],
                              capture_output=True, text=True, encoding="utf-8", check=False)
        self.assertEqual(done.returncode, 2)
        self.assertNotIn("Traceback", done.stderr)

    def test_main_leaves_the_global_warning_filters_alone(self) -> None:
        before = list(warnings.filters)
        self.save("a.png", scene())
        self.save("b.png", scene(shift=60))
        self.call(["compare", "--root", str(self.root), "--original", "a.png", "--result", "b.png"])
        self.assertEqual(warnings.filters, before)


if __name__ == "__main__":
    unittest.main()
