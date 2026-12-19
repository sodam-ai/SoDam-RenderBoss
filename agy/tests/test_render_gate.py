"""Tests of scripts/render_gate.py (the same file runs in the Claude, Codex and Antigravity editions).

Only pictures drawn here are used (seeded noise, flat colours, gradients). Nothing is generated, sent or installed.
The output of the program is checked for what it must never contain: a path, a file name or anything typed.
"""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

HERE = Path(__file__).resolve().parents[1]
SCRIPT_DIR = HERE / "scripts" if (HERE / "scripts" / "render_gate.py").is_file() else \
    HERE / "plugins" / "sodam-renderboss" / "scripts"
SCRIPT = SCRIPT_DIR / "render_gate.py"
sys.path.insert(0, str(SCRIPT_DIR))
_spec = importlib.util.spec_from_file_location("render_gate_under_test", SCRIPT)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

SECRET = "SECRETNAME"
COPIED = ("Refusal", "SafeParser", "refuse_exit", "_link_like", "_same_file", "_ident", "_stat_or_none",
          "_handle_location", "require_inside", "_pin_windows", "Folder", "_open_directory", "_lstat_in", "_open_in",
          "_has_entries", "Budget", "Spot", "Guard", "split_relative", "read_inside", "Picture", "decode",
          "load_picture")


def noise(size: tuple[int, int], seed: int = 1) -> Image.Image:
    generator = random.Random(seed)
    return Image.frombytes("RGB", size, bytes(generator.randrange(256) for _ in range(size[0] * size[1] * 3)))


def tiled(size: tuple[int, int], period: int = 32, seed: int = 1) -> Image.Image:
    """One noise tile repeated over the whole picture: the typical 'copied block' look."""
    tile, picture = noise((period, period), seed), Image.new("RGB", size)
    for x in range(0, size[0], period):
        for y in range(0, size[1], period):
            picture.paste(tile, (x, y))
    return picture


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
            done = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True,
                                  check=False)
            return done.returncode == 0
        os.symlink(target, link, target_is_directory=True)
        return True
    except OSError:
        return False


class Base(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.parent = Path(holder.name).resolve()
        self.root = self.parent / "work"
        self.root.mkdir()

    def save(self, name: str, picture: Image.Image, **options) -> str:
        (self.root / name).parent.mkdir(parents=True, exist_ok=True)
        picture.save(self.root / name, **options)
        return name

    def requests(self, items: list[dict] | str, name: str = "requests.json") -> str:
        text = items if isinstance(items, str) else json.dumps({"version": 1, "items": items})
        (self.root / name).write_text(text, encoding="utf-8")
        return name

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), *args], capture_output=True,
                              text=True, encoding="utf-8", check=False)

    def check(self, items: list[dict] | str, *more: str) -> subprocess.CompletedProcess:
        return self.run_cli("check", "--root", str(self.root), "--requests", self.requests(items), *more)

    def answer(self, items: list[dict], *more: str) -> dict:
        done = self.check(items, *more)
        self.assertIn(done.returncode, (0, 1), done.stderr)
        return json.loads(done.stdout)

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
        self.assertTrue(done.stderr.startswith("render_gate.py: error: "))
        if code is not None:
            self.assertIn(mod.SENTENCES[code], done.stderr)

    def open_guard(self) -> mod.Guard:
        guard = mod.Guard()
        self.addCleanup(guard.close)
        guard.open_root(str(self.root))
        return guard


class HintTests(Base):
    def test_a_repeated_block_picture_scores_high_and_plain_noise_low(self) -> None:
        self.save("grid.png", tiled((320, 240)))
        self.save("free.png", noise((320, 240)))
        answer = self.answer([{"id": "g", "original": "grid.png"}, {"id": "f", "original": "free.png"}])
        grid, free = (item["original"] for item in answer["items"])
        self.assertGreaterEqual(grid["grid_score_permille"], 900)
        self.assertLess(free["grid_score_permille"], 100)
        self.assertEqual(answer["items"][0]["findings"], ["original_grid_repeat"])
        self.assertEqual(answer["items"][1]["findings"], [])

    def test_a_repeat_in_one_direction_only_is_not_a_grid(self) -> None:
        stripes = Image.new("RGB", (320, 240))
        strip = noise((32, 240))
        for x in range(0, 320, 32):
            stripes.paste(strip, (x, 0))  # every column block repeats across, but no row repeats down
        self.save("stripes.png", stripes)
        original = self.answer([{"id": "s", "original": "stripes.png"}])["items"][0]
        self.assertLess(original["original"]["grid_score_permille"], 100)
        self.assertNotIn("original_grid_repeat", original["findings"])

    def test_a_smooth_gradient_has_no_grid_hint(self) -> None:
        ramp = Image.linear_gradient("L").resize((320, 240)).convert("RGB")
        self.save("ramp.png", ramp)
        item = self.answer([{"id": "r", "original": "ramp.png"}])["items"][0]
        self.assertIsNone(item["original"]["grid_score_permille"])  # too smooth to say anything
        self.assertEqual(item["original"]["grid_reason"], "flat")
        self.assertNotIn("original_grid_repeat", item["findings"])

    def test_not_computable_is_null_with_a_reason_never_zero(self) -> None:
        self.save("tiny.png", noise((64, 48)))
        original = self.answer([{"id": "t", "original": "tiny.png"}])["items"][0]["original"]
        self.assertIsNone(original["grid_score_permille"])
        self.assertEqual(original["grid_reason"], "too_small")
        self.assertIsInstance(original["empty_permille"], int)

    def test_an_empty_picture_is_flagged_and_a_busy_one_is_not(self) -> None:
        self.save("blank.png", Image.new("RGB", (320, 240), (240, 240, 240)))
        half = noise((320, 240))
        half.paste((240, 240, 240), (0, 0, 320, 160))
        self.save("half.png", half)
        self.save("busy.png", noise((320, 240)))
        items = self.answer([{"id": "a", "original": "blank.png"}, {"id": "b", "original": "half.png"},
                             {"id": "c", "original": "busy.png"}])["items"]
        self.assertIn("original_mostly_empty", items[0]["findings"])
        self.assertGreaterEqual(items[0]["original"]["empty_permille"], 700)
        self.assertNotIn("original_mostly_empty", items[1]["findings"])
        self.assertTrue(500 <= items[1]["original"]["empty_permille"] < 700, items[1]["original"])
        self.assertEqual(items[2]["original"]["empty_permille"], 0)

    def test_one_detail_pixel_is_not_an_empty_cell(self) -> None:
        picture = Image.new("L", (64, 64), 128)
        full = mod.empty_share(picture)[0]
        picture.putpixel((20, 20), 0)
        share, reason = mod.empty_share(picture)
        self.assertIsNone(reason)
        self.assertLess(share, full)

    def test_same_bytes_give_the_same_numbers(self) -> None:
        self.save("a.png", tiled((300, 200)))
        self.save("b.png", tiled((300, 200)))
        first = self.answer([{"id": "a", "original": "a.png"}])["items"][0]["original"]
        second = self.answer([{"id": "a", "original": "b.png"}])["items"][0]["original"]
        self.assertEqual(first, second)

    def test_a_person_is_never_detected(self) -> None:
        self.save("a.png", noise((200, 200)))
        answer = self.answer([{"id": "a", "original": "a.png", "result": "a.png"}])
        self.assertEqual(answer["items"][0]["person"], "unknown")
        self.assertIn("always unknown", answer["notice"])


class ScaleTests(Base):
    def pair(self, original: tuple[int, int], result: tuple[int, int], *more: str) -> dict:
        self.save("o.png", noise(original))
        self.save("r.png", noise(result, seed=2))
        return self.answer([{"id": "a", "original": "o.png", "result": "r.png"}], *more)["items"][0]

    def test_the_boundary_is_strictly_above_the_limit(self) -> None:
        exact = self.pair((200, 160), (250, 200))
        self.assertEqual((exact["result"]["scale_x1000"], exact["result"]["enlarged"]), (1250, False))
        self.assertNotIn("enlarged", exact["findings"])
        over = self.pair((200, 160), (251, 201))
        self.assertEqual(over["result"]["scale_x1000"], 1256)
        self.assertTrue(over["result"]["enlarged"])
        self.assertIn("enlarged", over["findings"])
        self.assertFalse(self.pair((200, 160), (249, 199))["result"]["enlarged"])

    def test_the_limit_can_be_moved_and_must_be_a_whole_number_in_range(self) -> None:
        self.assertTrue(self.pair((200, 160), (250, 200), "--enlarge-limit", "1100")["result"]["enlarged"])
        self.assertFalse(self.pair((200, 160), (250, 200), "--enlarge-limit", "1250")["result"]["enlarged"])
        for bad in ("999", "10001", "1.5", "-1250", "abc", "0x4e2"):
            with self.subTest(value=bad):
                done = self.run_cli("check", "--root", str(self.root), "--requests", "r.json", "--enlarge-limit", bad)
                self.assertEqual(done.returncode, 2)
                self.assertEqual(done.stdout, "")
                self.assertNotIn(bad, done.stderr.replace("--enlarge-limit", ""))

    def test_a_smaller_result_is_not_enlarged(self) -> None:
        item = self.pair((200, 160), (100, 80))
        self.assertEqual((item["result"]["scale_x1000"], item["result"]["enlarged"]), (500, False))

    def test_a_changed_shape_has_no_scale_and_says_so(self) -> None:
        item = self.pair((200, 160), (400, 160))
        self.assertTrue(item["result"]["aspect_changed"])
        self.assertIsNone(item["result"]["scale_x1000"])
        self.assertIsNone(item["result"]["enlarged"])
        self.assertIn("aspect_changed", item["findings"])
        self.assertNotIn("enlarged", item["findings"])

    def test_a_shape_within_two_percent_still_has_a_scale(self) -> None:
        item = self.pair((200, 160), (401, 320))
        self.assertFalse(item["result"]["aspect_changed"])
        self.assertEqual(item["result"]["scale_x1000"], 2005)
        self.assertTrue(item["result"]["enlarged"])
        self.assertTrue(self.pair((200, 160), (410, 320))["result"]["aspect_changed"])  # 2.5 % wider: over it

    def test_the_exif_turn_is_applied_before_the_scale_is_taken(self) -> None:
        exif = Image.Exif()
        exif[0x0112] = 6  # shown turned by 90 degrees: 200 wide, 160 high
        self.save("o.jpg", Image.new("RGB", (160, 200), (90, 90, 90)), exif=exif)
        self.save("r.png", noise((400, 320)))
        item = self.answer([{"id": "a", "original": "o.jpg", "result": "r.png"}])["items"][0]
        self.assertEqual((item["original"]["width"], item["original"]["height"]), (200, 160))
        self.assertEqual(item["result"]["scale_x1000"], 2000)
        self.assertFalse(item["result"]["aspect_changed"])

    def test_the_result_that_is_the_original_is_noted(self) -> None:
        self.save("o.png", noise((200, 160)))
        item = self.answer([{"id": "a", "original": "o.png", "result": "o.png"}])["items"][0]
        self.assertIn("result_is_original", item["findings"])

    def test_pairing_is_by_item_not_by_position(self) -> None:
        self.save("o1.png", noise((200, 160)))
        self.save("o2.png", noise((100, 80), seed=3))
        self.save("r1.png", noise((400, 320), seed=4))
        self.save("r2.png", noise((100, 80), seed=5))
        items = self.answer([{"id": "one", "original": "o1.png", "result": "r1.png"},
                             {"id": "two", "original": "o2.png", "result": "r2.png"}])["items"]
        self.assertEqual([item["id"] for item in items], [1, 2])  # the tool's numbers, not the typed ids
        self.assertEqual([item["result"]["scale_x1000"] for item in items], [2000, 1000])

    def test_a_result_without_its_original_gets_no_scale(self) -> None:
        self.save("r.png", noise((300, 240)))
        item = self.answer([{"id": "a", "original": "missing.png", "result": "r.png"}])["items"][0]
        self.assertIsNone(item["result"]["scale_x1000"])
        self.assertEqual(item["problems"], ["original_not_file"])

    def test_a_result_is_optional(self) -> None:
        self.save("o.png", noise((200, 160)))
        self.assertIsNone(self.answer([{"id": "a", "original": "o.png"}])["items"][0]["result"])


class DerivedTests(Base):
    def one(self, derived: list[dict]) -> dict:
        self.save("o.png", noise((200, 160)))
        return self.answer([{"id": "a", "original": "o.png", "derived": derived}])["items"][0]

    def test_ok_mismatch_missing_and_unchecked(self) -> None:
        self.save("t.png", noise((80, 60)))
        (self.root / "broken.png").write_bytes(b"not a picture")
        item = self.one([{"kind": "thumbnail", "path": "t.png", "size": [80, 60]},
                         {"kind": "before_after", "path": "t.png", "size": [160, 60]},
                         {"kind": "vertical_crop", "path": "gone.png", "size": [9, 16]},
                         {"kind": "thumbnail", "path": "broken.png", "size": [80, 60]}])
        self.assertEqual([entry["status"] for entry in item["derived"]], ["ok", "mismatch", "missing", "unchecked"])
        self.assertEqual(item["derived"][1]["actual"], [80, 60])
        self.assertEqual(item["derived"][1]["declared"], [160, 60])
        self.assertEqual(item["derived"][3]["code"], "unreadable")
        self.assertEqual(item["findings"], ["derived_mismatch", "derived_missing", "derived_unchecked"])
        self.assertEqual(item["problems"], ["derived_missing", "derived_unreadable"])

    def test_a_derived_picture_is_never_ok_when_the_size_differs_by_one(self) -> None:
        self.save("t.png", noise((80, 60)))
        for size, status in (([80, 60], "ok"), ([81, 60], "mismatch"), ([80, 59], "mismatch"), ([60, 80], "mismatch")):
            with self.subTest(size=size):
                derived = self.one([{"kind": "thumbnail", "path": "t.png", "size": size}])["derived"][0]
                self.assertEqual(derived["status"], status)

    def test_sizes_must_be_real_integers(self) -> None:
        self.save("t.png", noise((80, 60)))
        for size in ([True, 60], [80.0, 60], [0, 60], [80, 65536], [80], [80, 60, 1], "80x60", [-1, 5], ["80", 60]):
            with self.subTest(size=size):
                done = self.check([{"id": "a", "original": "t.png",
                                    "derived": [{"kind": "thumbnail", "path": "t.png", "size": size}]}])
                self.assert_fixed_refusal(done, "requests")

    def test_kind_and_keys_are_closed(self) -> None:
        self.save("t.png", noise((80, 60)))
        for entry in ({"kind": "poster", "path": "t.png", "size": [80, 60]},
                      {"kind": "thumbnail", "path": "t.png", "size": [80, 60], "extra": 1},
                      {"kind": "thumbnail", "size": [80, 60]}):
            with self.subTest(entry=entry):
                self.assert_fixed_refusal(self.check([{"id": "a", "original": "t.png", "derived": [entry]}]),
                                          "requests")

    def test_nine_derived_pictures_are_refused(self) -> None:
        self.save("t.png", noise((80, 60)))
        entry = {"kind": "thumbnail", "path": "t.png", "size": [80, 60]}
        self.assertEqual(self.check([{"id": "a", "original": "t.png", "derived": [entry] * 8}]).returncode, 0)
        self.assert_fixed_refusal(self.check([{"id": "a", "original": "t.png", "derived": [entry] * 9}]), "requests")

    def test_a_derived_path_below_a_link_is_not_followed(self) -> None:
        outside = self.parent / "elsewhere"
        outside.mkdir()
        noise((80, 60)).save(outside / "t.png")
        if not make_link(self.root / "linked", outside):
            self.skipTest("this system cannot make a directory link")
        self.save("o.png", noise((200, 160)))
        done = self.check([{"id": "a", "original": "o.png",
                            "derived": [{"kind": "thumbnail", "path": "linked/t.png", "size": [80, 60]}]}])
        self.assertEqual(done.returncode, 1, done.stderr)
        entry = json.loads(done.stdout)["items"][0]["derived"][0]
        self.assertEqual((entry["status"], entry["code"]), ("unchecked", "link"))


class LimitTests(Base):
    def test_budget_boundary_plus_minus_one(self) -> None:
        self.save("a.png", noise((120, 90)))
        name = self.requests([{"id": "a", "original": "a.png"}])
        total = (self.root / "a.png").stat().st_size + (self.root / name).stat().st_size
        for extra, expected in ((0, 0), (-1, 2)):
            with self.subTest(extra=extra), mock.patch.object(mod, "MAX_BATCH_BYTES", total + extra):
                code, out, err = self.call(["check", "--root", str(self.root), "--requests", name])
                self.assertEqual(code, expected, out + err)
        self.assertIn(mod.SENTENCES["batch_too_large"], err)

    def test_the_budget_is_one_for_the_whole_command_not_one_per_item(self) -> None:
        for name in "abc":
            self.save(f"{name}.png", noise((120, 90), seed=ord(name)))
        size = (self.root / "a.png").stat().st_size
        name = self.requests([{"id": "a", "original": "a.png", "result": "b.png"}, {"id": "b", "original": "c.png"}])
        decoded = []
        real = mod.decode
        with mock.patch.object(mod, "MAX_BATCH_BYTES", size * 2 + 400), \
                mock.patch.object(mod, "decode", lambda data: decoded.append(1) or real(data)):
            code, _out, err = self.call(["check", "--root", str(self.root), "--requests", name])
        self.assertEqual(code, 2)
        self.assertIn(mod.SENTENCES["batch_too_large"], err)
        self.assertEqual(len(decoded), 2)  # the third picture was neither read nor decoded

    def test_many_small_files_stop_at_the_file_count(self) -> None:
        self.save("t.png", noise((16, 16)))
        entry = {"kind": "thumbnail", "path": "t.png", "size": [16, 16]}
        items = [{"id": f"i{number}", "original": "t.png", "derived": [entry] * 8} for number in range(50)]
        self.assert_fixed_refusal(self.check(items), "files_limit")  # 1 + 50 * 9 files are declared
        with mock.patch.object(mod, "MAX_FILES", 4):
            code, _out, err = self.call(["check", "--root", str(self.root), "--requests", self.requests(
                [{"id": "a", "original": "t.png", "derived": [entry] * 5}])])
        self.assertEqual(code, 2)
        self.assertIn(mod.SENTENCES["files_limit"], err)

    def test_the_file_count_stops_the_reading_not_only_the_request(self) -> None:
        self.save("t.png", noise((16, 16)))
        reads = []
        real = mod.decode
        guard = self.open_guard()
        items = [{"id": "a", "original": "t.png", "result": "t.png"}]  # two reads asked, one allowed
        with mock.patch.object(mod, "MAX_FILES", 2), \
                mock.patch.object(mod, "decode", lambda data: reads.append(1) or real(data)), \
                self.assertRaises(mod.Refusal) as caught:
            mod.check(guard, items, 1250)
        self.assertEqual((caught.exception.code, len(reads)), ("files_limit", 1))

    def test_only_one_decoded_picture_is_alive_at_a_time(self) -> None:
        alive, peak = [0], [0]
        real = mod.hints

        def watched(rgb):
            alive[0] += 1
            peak[0] = max(peak[0], alive[0])
            try:
                return real(rgb)
            finally:
                alive[0] -= 1

        for name in "abc":
            self.save(f"{name}.png", noise((64, 64), seed=ord(name)))
        name = self.requests([{"id": "a", "original": "a.png", "result": "b.png"}, {"id": "b", "original": "c.png"}])
        with mock.patch.object(mod, "hints", watched):
            self.assertEqual(self.call(["check", "--root", str(self.root), "--requests", name])[0], 0)
        self.assertEqual(peak[0], 1)

    def test_pictures_that_are_animated_broken_or_too_wide_are_problems_not_crashes(self) -> None:
        frames = [Image.new("RGB", (40, 40), (index * 40, 0, 0)) for index in range(3)]
        frames[0].save(self.root / "anim.gif", save_all=True, append_images=frames[1:])
        frames[0].save(self.root / "anim.webp", save_all=True, append_images=frames[1:])
        (self.root / "broken.png").write_bytes(b"\x89PNG\r\n")
        self.save("wide.png", Image.new("RGB", (9000, 8)))
        self.save("ok.png", noise((64, 64)))
        items = self.answer([{"id": "a", "original": "anim.gif"}, {"id": "b", "original": "anim.webp"},
                             {"id": "c", "original": "broken.png"}, {"id": "d", "original": "wide.png"},
                             {"id": "e", "original": "ok.png"}])["items"]
        problems = [item["problems"] for item in items]
        self.assertEqual(problems[4], [])
        for one in problems[:4]:
            self.assertEqual(len(one), 1)
            self.assertTrue(one[0].startswith("original_"), one)
        self.assertEqual(problems[3], ["original_image_size"])

    def test_output_is_capped(self) -> None:
        self.save("o.png", noise((16, 16)))
        with mock.patch.object(mod, "MAX_OUTPUT_BYTES", 200):
            code, out, err = self.call(["check", "--root", str(self.root), "--requests", self.requests(
                [{"id": "a", "original": "o.png"}])])
        self.assertEqual((code, out), (2, ""))
        self.assertIn(mod.SENTENCES["output_too_large"], err)


class RequestFileTests(Base):
    def test_schema_is_closed(self) -> None:
        self.save("o.png", noise((32, 32)))
        bad = ['{"version": 2, "items": [{"id": "a", "original": "o.png"}]}',
               '{"version": true, "items": [{"id": "a", "original": "o.png"}]}',
               '{"version": 1, "items": []}',
               '{"version": 1, "items": [{"id": "a"}]}',
               '{"version": 1, "items": [{"id": "A b", "original": "o.png"}]}',
               '{"version": 1, "items": [{"id": "a", "original": "o.png", "x": 1}]}',
               '{"version": 1, "items": [{"id": "a", "original": "o.png"}, {"id": "a", "original": "o.png"}]}',
               '{"version": 1, "version": 1, "items": [{"id": "a", "original": "o.png"}]}',
               '{"version": 1, "items": [{"id": "a", "original": 5}]}',
               '{"version": 1, "items": [{"id": "a", "original": "o.png"}], "extra": 0}',
               '{"version": 1, "items": [{"id": "a", "original": "o.png", "result": null}]}',
               '{"version": NaN, "items": []}', '{"version": 1.0, "items": []}', "[1]", "", "{",
               '{"version": 1, "items": [{"id": "a", "original": "o.png"}]} trailing',
               '{"version": 1, "items": ' + "[" * 2000 + "]" * 2000 + "}",
               '{"version": 1234567, "items": []}']
        for text in bad:
            with self.subTest(text=text[:60]):
                self.assert_fixed_refusal(self.check(text), "requests")

    def test_fifty_items_are_accepted_and_fifty_one_are_not(self) -> None:
        self.save("o.png", noise((32, 32)))
        many = [{"id": f"i{number}", "original": "o.png"} for number in range(51)]
        self.assertEqual(self.check(many[:50]).returncode, 0)
        self.assert_fixed_refusal(self.check(many), "requests")

    def test_the_request_file_is_read_inside_the_root_like_a_picture(self) -> None:
        self.save("o.png", noise((32, 32)))
        self.requests([{"id": "a", "original": "o.png"}])
        for bad in ("../requests.json", "C:/requests.json", "//server/share/requests.json", "missing.json"):
            with self.subTest(path=bad):
                done = self.run_cli("check", "--root", str(self.root), "--requests", bad)
                self.assertEqual(done.returncode, 2)
                self.assertEqual(done.stdout, "")
        (self.root / "big.json").write_text(" " * (mod.MAX_REQUEST_BYTES + 1), encoding="utf-8")
        self.assert_fixed_refusal(self.run_cli("check", "--root", str(self.root), "--requests", "big.json"))

    def test_the_request_file_counts_in_the_budget(self) -> None:
        self.save("o.png", noise((32, 32)))
        name = self.requests([{"id": "a", "original": "o.png"}])
        with mock.patch.object(mod, "MAX_BATCH_BYTES", (self.root / name).stat().st_size - 1):
            code, _out, err = self.call(["check", "--root", str(self.root), "--requests", name])
        self.assertEqual(code, 2)
        self.assertIn(mod.SENTENCES["batch_too_large"], err)


class SilenceTests(Base):
    def test_typed_values_never_come_back_in_any_output(self) -> None:
        self.save("o.png", noise((32, 32)))
        self.requests([{"id": "a", "original": "o.png"}], "r.json")
        cases = [
            ["--root", str(self.root / SECRET), "--requests", "r.json"],
            ["--root", str(self.root), "--requests", f"{SECRET}.json"],
            ["--root", str(self.root), "--requests", "r.json", "--enlarge-limit", SECRET],
            ["--root", str(self.root), "--requests", "r.json", f"--{SECRET}"],
        ]
        for tail in cases:
            with self.subTest(tail=tail[-1]):
                done = self.run_cli("check", *tail)
                self.assertEqual(done.returncode, 2)
                self.assertNotIn(SECRET, done.stdout + done.stderr)
        for name in (f"{SECRET}.png", f"{SECRET}/o.png"):
            item = {"id": "a", "original": name, "derived": [{"kind": "thumbnail", "path": name, "size": [3, 3]}]}
            done = self.check([item])
            self.assertNotIn(SECRET, done.stdout + done.stderr)
        self.assertNotIn(SECRET, self.run_cli(SECRET).stderr)
        self.assertNotIn(SECRET, self.check(f'{{"version": 1, "items": [{{"id": "{SECRET}"}}]}}').stderr)

    def test_the_answer_has_no_path_or_file_name(self) -> None:
        self.save("sub/o.png", noise((32, 32)))
        done = self.check([{"id": "a", "original": "sub/o.png"}])
        for text in (str(self.parent), "sub", "o.png", "requests.json"):
            self.assertNotIn(text, done.stdout + done.stderr)

    def test_run_findings_and_problems_are_separate(self) -> None:
        self.save("o.png", Image.new("RGB", (320, 240), (240, 240, 240)))
        done = self.check([{"id": "a", "original": "o.png"}])
        answer = json.loads(done.stdout)
        self.assertEqual((done.returncode, answer["run"]), (0, "ok"))  # a finding does not change the exit code
        self.assertEqual((answer["findings_total"], answer["problems_total"]), (1, 0))
        broken = self.check([{"id": "a", "original": "nothing.png"}])
        self.assertEqual(broken.returncode, 1)
        self.assertEqual(json.loads(broken.stdout)["problems_total"], 1)


class BoundaryTests(Base):
    def test_unsafe_paths_are_refused_without_echo(self) -> None:
        self.save("o.png", noise((32, 32)))
        for bad in ("../o.png", "//server/share/o.png", "\\\\server\\share\\o.png", "C:/o.png", "/o.png", "a/../o.png",
                    "CON", "o.png:stream", "", "x" * 300, "o\x00.png"):
            with self.subTest(path=repr(bad)[:30]):
                done = self.check([{"id": "a", "original": bad}])
                self.assertIn(done.returncode, (1, 2))
                self.assertNotIn("server", done.stdout + done.stderr)
                if done.returncode == 1:
                    self.assertTrue(json.loads(done.stdout)["items"][0]["problems"][0].startswith("original_"))

    def test_links_and_junctions_are_never_followed(self) -> None:
        outside = self.parent / "elsewhere"
        outside.mkdir()
        noise((32, 32)).save(outside / "a.png")
        if not make_link(self.root / "linked", outside):
            self.skipTest("this system cannot make a directory link")
        done = self.check([{"id": "a", "original": "linked/a.png"}])
        self.assertEqual(json.loads(done.stdout)["items"][0]["problems"], ["original_link"])

    def test_a_linked_work_folder_or_parent_is_refused_and_a_missing_one_too(self) -> None:
        real = self.parent / "real"
        real.mkdir()
        noise((32, 32)).save(real / "a.png")
        (real / "r.json").write_text('{"version": 1, "items": [{"id": "a", "original": "a.png"}]}', encoding="utf-8")
        link = self.parent / "alias"
        if not make_link(link, real):
            self.skipTest("this system cannot make a directory link")
        self.assert_fixed_refusal(self.run_cli("check", "--root", str(link), "--requests", "r.json"), "root")
        self.assert_fixed_refusal(self.run_cli("check", "--root", str(real / "missing"), "--requests", "r.json"),
                                  "root")
        self.assertEqual(self.run_cli("check", "--root", str(real), "--requests", "r.json").returncode, 0)

    def test_hardlinks_and_folders_are_refused(self) -> None:
        self.save("a.png", noise((32, 32)))
        try:
            os.link(self.root / "a.png", self.root / "b.png")
        except OSError:
            self.skipTest("this system cannot make a hard link")
        done = self.check([{"id": "a", "original": "b.png", "derived": [{"kind": "thumbnail", "path": "a.png",
                                                                          "size": [32, 32]}]}])
        item = json.loads(done.stdout)["items"][0]
        self.assertEqual(item["problems"], ["original_not_file", "derived_not_file"])
        (self.root / "folder.png").mkdir()
        done = self.check([{"id": "a", "original": "folder.png"}])
        self.assertEqual(json.loads(done.stdout)["items"][0]["problems"], ["original_not_file"])

    def test_a_path_swapped_while_it_is_read_is_caught(self) -> None:
        self.save("a.png", noise((32, 32)))
        outside = self.parent / "outside.png"
        noise((32, 32), seed=9).save(outside)
        guard = self.open_guard()
        real_open = os.open

        def swap_then_open(path, flags, *more, **named):
            descriptor = real_open(path, flags, *more, **named)
            if str(path).endswith("a.png") and not (flags & os.O_WRONLY):
                os.close(descriptor)
                descriptor = real_open(outside, flags, *more)
            return descriptor

        with mock.patch.object(mod.os, "open", swap_then_open), self.assertRaises(mod.Refusal) as caught:
            mod.read_inside(guard, "a.png", 1_000_000)
        self.assertIn(caught.exception.code, ("changed", "outside"))

    def test_a_file_changed_during_the_read_is_caught(self) -> None:
        self.save("a.png", noise((32, 32)))
        guard = self.open_guard()
        real = mod.require_inside
        calls = []

        def second_time_fails(descriptor, opened, root_status):
            calls.append(1)
            if len(calls) == 2:
                raise mod.Refusal("changed")
            return real(descriptor, opened, root_status)

        with mock.patch.object(mod, "require_inside", second_time_fails), self.assertRaises(mod.Refusal) as caught:
            mod.read_inside(guard, "a.png", 1_000_000)
        self.assertEqual((len(calls), caught.exception.code), (2, "changed"))

    def test_held_folders_cannot_be_moved_on_windows(self) -> None:
        if os.name != "nt":
            self.skipTest("the rename block is a Windows property; other systems work by descriptor")
        self.save("in/a.png", noise((32, 32)))
        guard = self.open_guard()
        guard.locate(["in", "a.png"])
        for label, folder in (("work folder", self.root), ("above it", self.parent), ("walked", self.root / "in")):
            with self.subTest(folder=label), self.assertRaises(OSError):
                os.rename(folder, folder.with_name(folder.name + "-moved"))
        guard.close()
        os.rename(self.root / "in", self.root / "in2")

    def test_a_system_without_held_folders_is_refused(self) -> None:
        self.requests([{"id": "a", "original": "o.png"}], "r.json")
        with mock.patch.object(mod, "_NT", False), mock.patch.object(mod, "_DIR_FD", False):
            code, out, err = self.call(["check", "--root", str(self.root), "--requests", "r.json"])
        self.assertEqual((code, out), (2, ""))
        self.assertIn(mod.SENTENCES["platform"], err)


class WritesNothingTests(Base):
    def copy_scripts(self) -> Path:
        copy = self.parent / "scripts"
        copy.mkdir()
        for source in SCRIPT_DIR.glob("*.py"):
            (copy / source.name).write_bytes(source.read_bytes())
        return copy

    def test_the_documented_call_leaves_no_new_file_anywhere_not_even_compiled_python(self) -> None:
        """Run it the way the docs do (no -B) from a clean copy of the script folder, in a separate process that
        watches every write, create, rename and delete from before the first import. Neither the script folder nor
        the work folder may get a new file or a __pycache__ folder."""
        copy = self.copy_scripts()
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
        self.save("o.png", tiled((200, 160)))
        self.save("r.png", tiled((300, 240)))
        self.save("t.png", noise((50, 40)))
        name = self.requests([{"id": "a", "original": "o.png", "result": "r.png",
                               "derived": [{"kind": "thumbnail", "path": "t.png", "size": [50, 40]}]}])
        before = snapshot(self.parent)
        done = subprocess.run([sys.executable, "-X", "utf8", "-c", watcher, str(copy / "render_gate.py"), "check",
                               "--root", str(self.root), "--requests", name], capture_output=True, text=True,
                              encoding="utf-8", check=False, env=environment, cwd=str(self.parent))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("WRITES []", done.stderr)
        self.assertEqual(snapshot(self.parent), before)
        self.assertFalse(list(self.parent.rglob("__pycache__")))
        self.assertFalse(list(self.parent.rglob("*.pyc")))

    def test_a_real_call_without_dash_b_leaves_the_script_and_work_folders_as_they_were(self) -> None:
        copy = self.copy_scripts()
        self.save("o.png", noise((64, 64)))
        name = self.requests([{"id": "a", "original": "o.png"}])
        before = snapshot(self.parent)
        environment = {key: value for key, value in os.environ.items() if key != "PYTHONDONTWRITEBYTECODE"}
        done = subprocess.run([sys.executable, "-X", "utf8", str(copy / "render_gate.py"), "check", "--root",
                               str(self.root), "--requests", name], capture_output=True, text=True, encoding="utf-8",
                              check=False, env=environment, cwd=str(self.parent))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(snapshot(self.parent), before)

    def test_the_script_turns_bytecode_writing_off_before_its_imports(self) -> None:
        source = SCRIPT.read_text(encoding="utf-8")
        marker = "sys.dont_write_bytecode = True"
        self.assertIn(marker, source)
        for first_import in ("import argparse", "from PIL import"):
            self.assertLess(source.index(marker), source.index(first_import))

    def test_the_help_claims_only_what_is_true(self) -> None:
        text = self.run_cli("--help").stdout + self.run_cli("check", "--help").stdout
        for word in ("--report", "--out", "--output", "--write", "--send", "--upload"):
            self.assertNotIn(word, text)
        for claim in ("network folder", "short relative", "On Windows", "a move is not prevented", "writes no",
                      "never a verdict", 'always "unknown"', "1250 = 1.25 times"):
            self.assertIn(claim, text)
        self.assertNotIn(">", text.replace("-->", "").replace("->", ""))

    def test_the_root_may_be_a_network_style_path_only_for_the_root(self) -> None:
        self.requests([{"id": "a", "original": "o.png"}], "r.json")
        done = self.run_cli("check", "--root", "//no-such-server-xyz/share", "--requests", "r.json")
        self.assert_fixed_refusal(done, "root")


class ReviewTests(Base):
    """Stage 3: the 'other eyes' flag on `check`, and the review record frame / checker of `review`."""

    def records(self, reviews: list[dict] | str, name: str = "reviews.json") -> str:
        text = reviews if isinstance(reviews, str) else json.dumps({"version": 1, "reviews": reviews})
        (self.root / name).write_text(text, encoding="utf-8")
        return name

    def review(self, reviews: list[dict] | str) -> subprocess.CompletedProcess:
        return self.run_cli("review", "--root", str(self.root), "--record", self.records(reviews))

    def good(self, **change) -> dict:
        record = {"item": 1, "state": "review_recorded", "model": "codex", "verdict": "needs_eyes"}
        record.update(change)
        return record

    def test_the_flag_is_raised_by_findings_and_problems_only(self) -> None:
        self.save("plain.png", noise((320, 240)))
        self.save("blank.png", Image.new("RGB", (320, 240), (240, 240, 240)))
        answer = self.answer([{"id": "a", "original": "plain.png"}, {"id": "b", "original": "blank.png"},
                              {"id": "c", "original": "gone.png"}])
        first, second, third = answer["items"]
        self.assertEqual((first["needs_other_eyes"], first["review"]),
                         (False, {"state": None, "model": None, "verdict": None}))
        self.assertEqual((second["needs_other_eyes"], second["review"]["state"]), (True, "review_requested"))
        self.assertTrue(third["needs_other_eyes"])  # a picture that could not be read also needs a look
        self.assertTrue(answer["needs_other_eyes"])
        self.assertFalse(self.answer([{"id": "a", "original": "plain.png"}])["needs_other_eyes"])

    def test_the_check_never_fills_in_a_model_or_a_verdict(self) -> None:
        self.save("blank.png", Image.new("RGB", (320, 240), (240, 240, 240)))
        review = self.answer([{"id": "b", "original": "blank.png"}])["items"][0]["review"]
        self.assertEqual((review["model"], review["verdict"]), (None, None))

    def test_the_template_is_an_empty_frame_with_numbers_from_the_tool(self) -> None:
        done = self.run_cli("review", "--template", "2")
        self.assertEqual(done.returncode, 0, done.stderr)
        answer = json.loads(done.stdout)
        self.assertEqual(answer["reviews"], [
            {"review_id": 1, "item": 1, "state": "review_requested", "model": None, "verdict": None, "unseen": []},
            {"review_id": 2, "item": 2, "state": "review_requested", "model": None, "verdict": None, "unseen": []}])
        self.assertIsNone(answer["input_sha256"])
        self.assertEqual(len(json.loads(self.run_cli("review", "--template", "50").stdout)["reviews"]), 50)
        for bad in ("", "0", "51", "007", "a,b", "-1", "1.5", "view-a", "1,2"):
            with self.subTest(template=bad):
                self.assertEqual(self.run_cli("review", "--template", bad).returncode, 2)

    def test_a_good_record_list_is_numbered_by_the_tool_and_hashed(self) -> None:
        reviews = [self.good(), {"item": 1, "state": "human_confirmed", "model": None, "verdict": "pass"},
                   {"item": 2, "state": "review_requested", "model": None, "verdict": None}]
        name = self.records(reviews)
        done = self.run_cli("review", "--root", str(self.root), "--record", name)
        self.assertEqual(done.returncode, 0, done.stderr)
        answer = json.loads(done.stdout)
        self.assertEqual([record["review_id"] for record in answer["reviews"]], [1, 2, 3])
        self.assertEqual([record["state"] for record in answer["reviews"]],
                         ["review_recorded", "human_confirmed", "review_requested"])
        import hashlib
        self.assertEqual(answer["input_sha256"], hashlib.sha256((self.root / name).read_bytes()).hexdigest())
        self.assertIn("only what was typed", answer["notice"])
        self.assertEqual(answer["models"], list(mod.MODELS))

    def test_a_review_id_in_the_input_is_never_accepted(self) -> None:
        self.assert_fixed_refusal(self.review([{**self.good(), "review_id": 7}]), "review_records")

    def test_the_three_states_have_their_own_rules(self) -> None:
        bad = [self.good(state="review_requested"),  # requested has no model and no verdict yet
               {"item": 1, "state": "review_requested", "model": "codex", "verdict": None},
               {"item": 1, "state": "review_requested", "model": None, "verdict": "pass"},
               self.good(verdict=None), self.good(model=None),  # recorded needs both
               {"item": 1, "state": "human_confirmed", "model": "codex", "verdict": "pass"},  # a person is no model
               {"item": 1, "state": "human_confirmed", "model": None, "verdict": None},
               self.good(state="done"), self.good(state=None), self.good(state=True)]
        for record in bad:
            with self.subTest(record=record):
                self.assert_fixed_refusal(self.review([record]), "review_records")

    def test_model_and_verdict_come_from_fixed_lists(self) -> None:
        for model in ("CODEX", "codex ", "gpt-5", "", 1, True, ["codex"], SECRET):
            with self.subTest(model=model):
                self.assert_fixed_refusal(self.review([self.good(model=model)]), "review_records")
        for verdict in ("PASS", "ok", "maybe", "", 0, False, ["pass"], SECRET):
            with self.subTest(verdict=verdict):
                self.assert_fixed_refusal(self.review([self.good(verdict=verdict)]), "review_records")
        for model in mod.MODELS:
            self.assertEqual(self.review([self.good(model=model)]).returncode, 0)
        for verdict in mod.VERDICTS:
            self.assertEqual(self.review([self.good(verdict=verdict)]).returncode, 0)

    def test_the_record_file_is_strict_json_with_closed_keys_and_limits(self) -> None:
        good = '{"version": 1, "reviews": [{"item": 1, "state": "review_requested", "model": null, "verdict": null}]}'
        self.assertEqual(self.review(good).returncode, 0)
        bad = [good.replace('"version": 1', '"version": 2'), good.replace('"version": 1', '"version": true'),
               good.replace('"version": 1', '"version": NaN'), good.replace('"version": 1', '"version": 1.0'),
               good.replace('"version": 1,', '"version": 1, "version": 1,'),
               good.replace('"item": 1,', '"item": 1, "item": 2,'),
               good.replace('"verdict": null', '"verdict": null, "extra": 1'),
               good.replace('"verdict": null', '"x": null'), good[:-1], good + " x", "[]", "", "{",
               '{"version": 1, "reviews": []}', good.replace('"item": 1', '"item": "a"'), good.replace('"item": 1', '"item": 0'),
               good.replace('"item": 1', '"item": 51'), good.replace('"item": 1', '"item": true'),
               good.replace('"item": 1', '"item": 1.0'), good.replace('"item": 1', '"item": -1'),
               '{"version": 1, "reviews": ' + "[" * 3000 + "]" * 3000 + "}",
               '{"version": 1, "reviews": [' + ", ".join(
                   f'{{"item": {n % 50 + 1}, "state": "review_requested", "model": null, "verdict": null}}'
                   for n in range(mod.MAX_REVIEWS + 1)) + "]}"]
        for text in bad:
            with self.subTest(text=text[:70]):
                self.assert_fixed_refusal(self.review(text), "review_records")
        (self.root / "big.json").write_text(" " * (mod.MAX_REQUEST_BYTES + 1), encoding="utf-8")
        self.assert_fixed_refusal(self.run_cli("review", "--root", str(self.root), "--record", "big.json"))

    def test_the_same_record_twice_is_refused_but_other_models_are_fine(self) -> None:
        self.assert_fixed_refusal(self.review([self.good(), self.good()]), "review_records")
        self.assertEqual(self.review([self.good(), self.good(model="gpt")]).returncode, 0)
        self.assertEqual(self.review([self.good(), self.good(verdict="pass", state="human_confirmed", model=None)]
                                     ).returncode, 0)

    def test_the_record_file_is_read_inside_the_root_and_nothing_typed_comes_back(self) -> None:
        for bad in ("../r.json", "C:/r.json", "//server/share/r.json", "missing.json"):
            with self.subTest(path=bad):
                done = self.run_cli("review", "--root", str(self.root), "--record", bad)
                self.assertEqual((done.returncode, done.stdout), (2, ""))
        done = self.review([self.good(item=SECRET.lower(), model=SECRET)])
        self.assertNotIn(SECRET, done.stdout + done.stderr)
        # contract change (R-057 rework 1): item ids are the tool's numbers, a typed value is never printed back
        done = self.review([self.good(item=SECRET.lower())])
        self.assert_fixed_refusal(done, "review_records")
        self.assertNotIn(str(self.parent), done.stdout + done.stderr)
        self.assert_fixed_refusal(self.run_cli("review", "--root", str(self.root / SECRET), "--record", "r.json"),
                                  "root")

    def test_a_valid_typed_marker_is_printed_by_none_of_check_template_and_record(self) -> None:
        marker = "private-marker"
        self.save("o.png", noise((320, 240)))
        self.save("r.png", noise((320, 240)))
        text = json.dumps({"version": 1, "items": [{"id": marker, "original": "o.png", "result": "r.png"}]})
        self.requests(text)
        out = []
        for argv in (["check", "--root", str(self.root), "--requests", "requests.json"], ["review", "--template", "1"]):
            code, stdout, stderr = self.call(argv)
            self.assertIn(code, (0, 1))
            out.append(stdout + stderr)
        code, stdout, stderr = self.call(["review", "--root", str(self.root), "--record",
                                          self.records([self.good(item=1)])])
        out.append(stdout + stderr)
        # the same marker as a typed review item is refused, and the refusal does not repeat it either
        code, stdout, stderr = self.call(["review", "--root", str(self.root), "--record",
                                          self.records([self.good(item=marker)])])
        self.assertEqual(code, 2)
        out.append(stdout + stderr)
        for text in out:
            self.assertNotIn(marker, text)
        self.assertEqual(json.loads(self.call(["check", "--root", str(self.root), "--requests",
                                               "requests.json"])[1])["items"][0]["id"], 1)

    def test_the_hint_limits_are_at_or_above_for_hints(self) -> None:
        def flags(grid, empty):
            return mod.hint_findings("original", {"grid_score_permille": grid, "empty_permille": empty})
        self.assertEqual(flags(499, 699), [])
        self.assertEqual(flags(500, 700), ["original_grid_repeat", "original_mostly_empty"])
        self.assertEqual(flags(501, 701), ["original_grid_repeat", "original_mostly_empty"])
        self.assertEqual(flags(None, None), [])
        self.assertEqual(flags(500, 699), ["original_grid_repeat"])
        self.assertEqual(flags(499, 700), ["original_mostly_empty"])
        self.assertIn("AT its level or\nabove", self.run_cli("--help").stdout)

    def test_a_16_bit_rgb_png_is_reduced_to_8_bits_and_other_16_bit_modes_are_refused(self) -> None:
        import struct
        import zlib

        def png(width, height, color_type, channels) -> bytes:
            def chunk(kind: bytes, data: bytes) -> bytes:
                return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
            rows = b"".join(b"\x00" + bytes((x * 7 + y * 3 + c * 11) % 256 for x in range(width)
                                            for c in range(channels * 2)) for y in range(height))
            return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 16, color_type, 0, 0, 0))
                    + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
        (self.root / "rgb16.png").write_bytes(png(64, 48, 2, 3))
        (self.root / "grey16.png").write_bytes(png(64, 48, 0, 1))
        item = self.answer([{"id": "a", "original": "rgb16.png"}, {"id": "b", "original": "grey16.png"}])["items"]
        self.assertEqual(item[0]["problems"], [])
        self.assertEqual(item[0]["original"]["width"], 64)
        self.assertEqual(item[1]["problems"], ["original_depth"])
        self.assertIn("16-bit", self.run_cli("--help").stdout)

    def test_the_16_bit_png_policy_is_by_pillow_mode_one_table(self) -> None:
        import struct
        import zlib

        def png(color_type: int, channels: int, width: int = 64, height: int = 48) -> bytes:
            def chunk(kind: bytes, data: bytes) -> bytes:
                return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
            rows = b"".join(b"\x00" + bytes((x * 7 + y * 3 + c * 11) % 256 for x in range(width)
                                            for c in range(channels * 2)) for y in range(height))
            return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 16, color_type, 0, 0, 0))
                    + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
        # PNG header type -> (channels, problems): grey (0) opens as Pillow mode I;16 and is refused as "depth";
        # RGB (2), grey+alpha (4) and RGBA (6) are reduced to 8 bits by Pillow and accepted. No PNG header is read.
        table = {0: (1, ["original_depth"]), 2: (3, []), 4: (2, []), 6: (4, [])}
        for color_type, (channels, problems) in table.items():
            with self.subTest(png_color_type=color_type):
                (self.root / "p.png").write_bytes(png(color_type, channels))
                item = self.answer([{"id": "a", "original": "p.png"}])["items"][0]
                self.assertEqual(item["problems"], problems)
                self.assertEqual(item["original"] is None, bool(problems))

    def test_the_two_fixed_help_sentences_are_in_the_top_and_check_help_whole(self) -> None:
        sixteen = ("Of 16-bit PNG files, only gray without alpha (PNG type 0) is rejected; RGB, gray with alpha and "
                   "RGBA (types 2, 4 and 6) are reduced to 8-bit and accepted.")
        remote = "Reading a shared (UNC) or remote folder is done by the operating system and has not been tried on this PC."
        top = " ".join(self.run_cli("--help").stdout.split())
        check = " ".join(self.run_cli("check", "--help").stdout.split())
        self.assertIn(sixteen, top)
        self.assertIn(remote, check)
        self.assertNotIn("16-bit grey, integer and float pictures are refused", top)

    def test_the_help_does_not_claim_more_about_the_network_than_is_true(self) -> None:
        text = self.run_cli("--help").stdout
        self.assertIn("uses no network module", text)
        self.assertIn("not been tried on this PC", text)
        self.assertNotIn("to any other place", text)
        source = SCRIPT.read_text(encoding="utf-8")
        for name in ("socket", "urllib", "http", "ssl", "requests", "ftplib", "smtplib"):
            self.assertIsNone(re.search(rf"^\s*(import|from)\s+{name}\b", source, re.MULTILINE), name)

    def test_a_missing_derived_picture_is_a_finding_and_a_problem_with_exit_1(self) -> None:
        self.save("o.png", noise((320, 240)))
        done = self.check([{"id": "a", "original": "o.png",
                            "derived": [{"kind": "thumbnail", "path": "gone.png", "size": [80, 60]}]}])
        self.assertEqual(done.returncode, 1, done.stderr)
        item = json.loads(done.stdout)["items"][0]
        self.assertEqual(item["findings"], ["derived_missing"])
        self.assertEqual(item["problems"], ["derived_missing"])
        self.assertTrue(item["needs_other_eyes"])

    def test_review_errors_say_review_and_check_errors_do_not(self) -> None:
        done = self.review([self.good(model=None)])  # review_recorded without a model
        self.assert_fixed_refusal(done, "review_records")
        self.assertTrue(done.stderr.startswith("render_gate.py: error: review: "), done.stderr)
        for text in ("four keys item, state, model and verdict", "model and verdict must be null"):
            self.assertIn(text, done.stderr)
        # a missing key in a review_requested record is refused; null is accepted
        short = json.dumps({"version": 1, "reviews": [{"item": 1, "state": "review_requested"}]})
        self.assert_fixed_refusal(self.review(short), "review_records")
        ok = self.review([{"item": 1, "state": "review_requested", "model": None, "verdict": None}])
        self.assertEqual(ok.returncode, 0, ok.stderr)
        # the other review refusals (work folder, template) are labelled too
        for argv in (["review", "--root", str(self.root / "no-such"), "--record", "r.json"], ["review", "--template", "0"]):
            code, _out, err = self.call(argv)
            self.assertEqual(code, 2)
            self.assertTrue(err.startswith("render_gate.py: error: review: "), err)
        # check keeps its own wording, without the label
        self.requests("{}")
        bad = self.run_cli("check", "--root", str(self.root), "--requests", "requests.json")
        self.assertTrue(bad.stderr.startswith("render_gate.py: error: the request list"), bad.stderr)
        self.assertNotIn("review", bad.stderr)
        self.assertIn("also review_requested", self.run_cli("--help").stdout)

    def test_every_argument_error_of_review_says_review_and_check_does_not(self) -> None:
        for argv in (["review"], ["review", "--template"], ["review", "--record"], ["review", "--bogus"],
                     ["review", "--template", "2", "--bogus"],
                     ["review", "--template", "2", "--record", "r.json"], ["review", "--root"], ["review", "x"]):
            with self.subTest(argv=argv):
                done = self.run_cli(*argv)
                self.assertEqual(done.returncode, 2, done.stderr)
                self.assertEqual(done.stdout, "")
                self.assertTrue(done.stderr.startswith("render_gate.py: error: review: "), done.stderr)
                self.assertIn(mod.USAGE_SENTENCE, done.stderr)
                self.assertNotIn("bogus", done.stderr.replace("options:", ""))
        for argv in (["check"], ["check", "--bogus"], ["check", "--requests"], [], ["--bogus"]):
            with self.subTest(argv=argv):
                done = self.run_cli(*argv)
                self.assertEqual(done.returncode, 2, done.stderr)
                self.assertTrue(done.stderr.startswith("render_gate.py: error: the command line"), done.stderr)
                self.assertNotIn("review:", done.stderr.split("options:")[0])

    def test_the_label_follows_the_command_argparse_chose_in_every_combination(self) -> None:
        # command x prefix x bad part. The expected label is not read from the first word: it is "review" exactly
        # when argparse reaches the review command with that prefix (`--root X` belongs behind the command, so in
        # front of it the command is never chosen).
        bad_parts = {
            "review": [["--zzbogus"], ["--root"], ["--template"], ["--template", "2", "--record", "zzr.json"],
                       ["zzstranger"], ["--template", "2", "--zzbogus"], ["--root", "zzx", "--zzbogus"],
                       ["--template", "2", "zzstranger"]],
            "check": [["--zzbogus"], ["--root"], ["--requests"], ["zzstranger"],
                      ["--requests", "zzr.json", "--zzbogus"], ["--requests", "zzr.json", "--enlarge-limit"]],
            None: [["--zzbogus"], ["zzstranger"], []],
        }
        prefixes = {"none": [], "dashes": ["--"], "root": ["--root", "zzx"]}
        count = 0
        for command, parts in bad_parts.items():
            for prefix in prefixes.values():
                for part in parts:
                    argv = [*prefix, *([command] if command else []), *part]
                    with self.subTest(argv=argv):
                        code, out, err = self.call(argv)
                        count += 1
                        self.assertEqual((code, out), (2, ""), err)
                        # the oracle is argparse itself: the same prefix with a good review part must run
                        # (Python 3.10 does not take a leading `--` before a command, later versions do)
                        reachable = command == "review" and self.call([*prefix, "review", "--template", "1"])[0] == 0
                        head = "render_gate.py: error: " + ("review: " if reachable else "")
                        self.assertTrue(err.startswith(head + "the command line is not valid"), err)
                        if not reachable:  # unchanged wording: no "review:" anywhere before the options line
                            self.assertNotIn("review:", err.split("options:")[0])
                        self.assertNotIn("zz", err)  # nothing typed is repeated
        self.assertGreaterEqual(count, 3 * 3 * 3)

    def test_the_review_command_writes_nothing(self) -> None:
        name = self.records([self.good()])
        before = snapshot(self.parent)
        self.assertEqual(self.run_cli("review", "--root", str(self.root), "--record", name).returncode, 0)
        self.assertEqual(self.run_cli("review", "--template", "3").returncode, 0)
        self.assertEqual(snapshot(self.parent), before)

    def test_the_help_says_what_the_empty_hint_really_means(self) -> None:
        text = self.run_cli("--help").stdout
        self.assertIn("886", text)
        self.assertIn("not 1000", text)
        self.assertIn("700", text)
        self.assertIn("human_confirmed", text)
        blank = Image.new("RGB", (320, 240), (240, 240, 240))
        self.save("blank.png", blank)
        # the stated value is the real one: a completely blank picture is NOT 1000 per mille because of the border
        value = self.answer([{"id": "a", "original": "blank.png"}])["items"][0]["original"]["empty_permille"]
        self.assertTrue(850 <= value <= 920, value)
        self.assertGreaterEqual(value, mod.EMPTY_LIMIT)


def copied_sources(path: Path) -> dict[str, str]:
    source = path.read_text(encoding="utf-8")
    found = {}
    for node in ast.parse(source).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in COPIED:
            found[node.name] = ast.get_source_segment(source, node)
        elif isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("_NT", "_DIR_FD"):
            found[node.targets[0].id] = ast.get_source_segment(source, node)
    return found


class SameSafetyCodeTests(unittest.TestCase):
    """R-057 copies the safety code of R-056's retouch_check.py (decision: copy, not import, so that every
    edition's script folder stays self-contained). A change on one side only must fail here."""

    def test_the_copied_functions_are_the_same_source_as_retouch_check(self) -> None:
        other = SCRIPT_DIR / "retouch_check.py"
        self.assertTrue(other.is_file())
        mine, theirs = copied_sources(SCRIPT), copied_sources(other)
        self.assertEqual(sorted(mine), sorted(COPIED + ("_NT", "_DIR_FD")))
        self.assertEqual(mine, theirs)


if __name__ == "__main__":
    unittest.main()
