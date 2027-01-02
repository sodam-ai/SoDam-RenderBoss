"""Tests of scripts/video_motion.py (the same file runs in the Claude, Codex and Antigravity editions).

Only pictures drawn here are used, and Arial of Windows stands in for a font (it has no Korean letters, which the
missing-letter tests use). ffmpeg is played by a FAKE program that records what it was given. The tests with a real
ffmpeg run only when RENDERBOSS_FFMPEG names one (skipped otherwise: counted).
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path
from typing import ClassVar
from unittest import mock

from PIL import Image, ImageChops, ImageStat

HERE = Path(__file__).resolve().parents[1]
SCRIPT_DIR = HERE / "scripts" if (HERE / "scripts" / "video_motion.py").is_file() else \
    HERE / "plugins" / "sodam-renderboss" / "scripts"
_spec = importlib.util.spec_from_file_location("video_motion_under_test", SCRIPT_DIR / "video_motion.py")
mod = importlib.util.module_from_spec(_spec)
_keep = sys.dont_write_bytecode
sys.dont_write_bytecode = True
try:
    _spec.loader.exec_module(mod)
finally:
    sys.dont_write_bytecode = _keep

EXE = mod.av.FFMPEG_FILE_NAME
MP4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2" + b"\x00" * 64
FONTS = Path(os.environ.get("WINDIR") or "no-windows") / "Fonts"
ARIAL = FONTS / "arial.ttf"
WORDS = "Winter garden house\nLiving room to yard"

FAKE = r'''
import json, os, sys
program, *args = sys.argv[1:]
config = json.load(open(%r, encoding="utf-8"))
with open(config["log"], "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"program": program, "args": args}) + "\n")
if args == ["-version"]:
    print("ffmpeg version 7.0-fake")
    sys.exit(0)
inputs = [args[i + 1][5:] for i, word in enumerate(args) if word == "-i"]
if "framecrc" in args:
    width, height, frames, *shape = config["probe"][os.path.basename(inputs[0])]
    print("#tb 0: 1/24\n#dimensions 0: %%dx%%d\n#sar 0: %%s" %% (width, height, shape[0] if shape else "1/1"))
    stamps = shape[1] if len(shape) > 1 else [(number, 1) for number in range(frames)]
    for number, (pts, duration) in enumerate(stamps[:int(args[args.index("-frames:v") + 1])]):
        print("0, %%d, %%d, %%d, 8, 0x00000000" %% (number, pts, duration))
    sys.exit(0)
made = args[-1][5:]
if made.endswith(".png"):  # written by hand: the small environment of the program may not reach Pillow
    import struct, zlib
    number = int(args[args.index("-vf") + 1].split(",")[1].rstrip(")"))
    video = os.path.basename(inputs[0])
    shade = 10 if video in config.get("still", []) else (10 + number * 2) %% 256
    wide, high = config["probe"][video][:2]
    chunk = lambda name, data: struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
    rows = (b"\x00" + bytes((shade, 60, 90)) * wide) * high
    with open(made, "wb") as handle:
        handle.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", wide, high, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
    sys.exit(0)
with open(made, "wb") as handle:
    handle.write(b"made by the fake program")
sys.exit(config["fail"].get(os.path.basename(made), 0))
'''

REAL_POPEN = subprocess.Popen


@unittest.skipUnless(ARIAL.is_file(), "Arial of Windows stands in for a font here")
class Base(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="vmotion-")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()
        for name in ("in", "out", "bin"):
            (self.root / name).mkdir()
        self.inputs, self.out = self.root / "in", self.root / "out"
        self.exe = self.root / "bin" / EXE
        self.exe.write_bytes(b"")
        self.font = self.inputs / "font.ttf"
        shutil.copyfile(ARIAL, self.font)
        self.photo = self.picture("photo.png", (320, 240))
        self.clip = self.inputs / "clip.mp4"
        self.clip.write_bytes(MP4)
        self.text = self.words(WORDS)

    def words(self, text: str, name: str = "title.txt", encoding: str = "utf-8") -> Path:
        path = self.inputs / name
        path.write_bytes(text.encode(encoding))
        return path

    def picture(self, name: str, size: tuple[int, int], color: tuple[int, int, int] = (120, 160, 200)) -> Path:
        path = self.inputs / name
        Image.new("RGB", size, color).save(path)
        return path

    def run_words(self, *words: object) -> tuple[int, dict]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = mod.main([str(word) for word in words])
        self.assertEqual(err.getvalue(), "")
        text = out.getvalue()
        self.assertNotIn(str(self.root), text)
        self.assertNotIn(self.root.name, text)
        return code, json.loads(text)

    def left_in_out(self) -> list[str]:
        return sorted(path.name for path in self.out.iterdir())


class FakeProgram(Base):
    def fake(self, probe: dict | None = None, fail: dict | None = None, still: list | None = None) -> None:
        config = self.root / "fake.json"
        self.log = self.root / "fake.log"
        config.write_text(json.dumps({"log": str(self.log), "probe": probe or {}, "fail": fail or {},
                                      "still": still or []}), encoding="utf-8")
        code = FAKE % str(config)
        self.log.unlink(missing_ok=True)

        def start(command, **options):
            self.assertIs(options["shell"], False)
            return REAL_POPEN([sys.executable, "-c", code, *command], **options)

        patcher = mock.patch.object(mod.av.subprocess, "Popen", side_effect=start)
        patcher.start()
        self.addCleanup(patcher.stop)

    def logged(self) -> list[dict]:
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def encodes(self) -> list[list[str]]:
        return [call["args"] for call in self.logged() if "libx264" in call["args"]]


class WordsTests(Base):
    def test_the_lines_are_taken_as_written(self) -> None:
        path = self.words("\n\n  first line  \r\n\r\nlast\n\n", encoding="utf-8-sig")
        self.assertEqual(mod.read_lines(str(path)), ["  first line", "", "last"])

    def test_korean_typed_as_separate_letters_is_put_together(self) -> None:
        composed = "겨울 정원"
        path = self.words(unicodedata.normalize("NFD", composed))
        self.assertEqual(mod.read_lines(str(path)), [composed])

    def test_what_cannot_be_drawn_is_refused(self) -> None:
        for text, cause in (("", "text_empty"), (" \n \n", "text_empty"), ("a\tb", "text_control_characters"),
                            ("a\x00b", "text_control_characters"), ("a\u2028b", "text_control_characters"),
                            ("a\u202eb", "text_control_characters"), ("1\n2\n3\n4", "text_too_long"),
                            ("x" * 201, "text_too_long")):
            with self.subTest(text=text[:8]), self.assertRaises(mod.Refusal) as caught:
                mod.read_lines(str(self.words(text)))
            self.assertEqual(caught.exception.cause, cause)
        with self.assertRaises(mod.Refusal) as caught:
            mod.read_lines(str(self.words("겨울", encoding="cp949")))
        self.assertEqual(caught.exception.cause, "text_encoding_unknown")


class LayoutTests(Base):
    def lay(self, lines: list[str], size: tuple[int, int], place: str) -> dict:
        return mod.lay_out(lines, self.font.read_bytes(), *size, place)

    def test_the_band_takes_nothing_from_the_picture(self) -> None:
        layout = self.lay(["House", "Yard"], (1280, 720), "strip")
        wide, high = layout["picture"]
        self.assertEqual((layout["at"], layout["plate"]), ((0, high), (1280, 720 - high)))
        self.assertLess(high, 720)
        self.assertLess(abs(wide / high - 1280 / 720), 0.01)  # the same shape: nothing is stretched or cut
        self.assertEqual((wide % 2, high % 2, layout["offset"] % 2), (0, 0, 0))
        self.assertIsNone(layout["report"]["covers"])

    def test_a_place_on_the_picture_says_what_it_covers(self) -> None:
        for place in ("top", "bottom"):
            with self.subTest(place=place):
                layout = self.lay(["House"], (1280, 720), place)
                covers = layout["report"]["covers"]
                self.assertEqual(layout["picture"], (1280, 720))
                self.assertLessEqual(covers["x"] + covers["width"], 1280)
                self.assertLessEqual(covers["y"] + covers["height"], 720)
                self.assertEqual(covers["y"] < 360, place == "top")
                self.assertGreater(covers["percent_of_picture"], 0)

    def test_the_letters_follow_the_shorter_side(self) -> None:
        self.assertEqual(self.lay(["a"], (1080, 1920), "bottom")["font"].size,
                         self.lay(["a"], (1920, 1080), "bottom")["font"].size)

    def test_a_line_that_is_too_wide_is_refused_not_broken(self) -> None:
        with self.assertRaises(mod.Refusal) as caught:
            self.lay(["ok", "W" * 60], (1280, 720), "strip")
        self.assertEqual((caught.exception.cause, caught.exception.detail["line"]), ("text_too_wide", 2))
        self.assertGreater(caught.exception.detail["percent_of_room"], 100)

    def test_a_title_that_would_take_most_of_the_picture_is_refused(self) -> None:
        for size, fitting in (((96, 64), 0), ((160, 120), 2)):
            for place in mod.PLACES:
                with self.subTest(size=size, place=place):
                    with self.assertRaises(mod.Refusal) as caught:
                        self.lay(["A", "B", "C"], size, place)
                    detail = caught.exception.detail
                    self.assertEqual((caught.exception.cause, detail["lines_that_fit"], detail["most_percent"]),
                                     ("title_too_tall", fitting, 40))
                    self.assertGreater(detail["percent_of_height"], 40)

    def test_a_band_that_would_leave_a_tiny_picture_is_refused(self) -> None:
        with self.assertRaises(mod.Refusal) as caught:
            self.lay(["A"], (96, 80), "strip")
        self.assertEqual((caught.exception.cause, caught.exception.detail["picture_size"],
                          caught.exception.detail["places_that_fit"]),
                         ("picture_too_small_for_band", "62x52", ["top", "bottom"]))
        for place in ("top", "bottom"):
            self.assertEqual(self.lay(["A"], (96, 80), place)["picture"], (96, 80))

    def test_whatever_is_accepted_keeps_its_shape_and_the_words_stay_inside(self) -> None:
        sizes = ((64, 64), (66, 64), (96, 64), (96, 80), (64, 96), (160, 120), (130, 2000), (320, 240), (640, 160),
                 (1000, 66), (1080, 1920), (1366, 768), (1920, 1080), (3840, 64), (3840, 2160))
        accepted = 0
        for width, height in sizes:
            for count in (1, 2, 3):
                for place in mod.PLACES:
                    with self.subTest(size=(width, height), lines=count, place=place):
                        try:
                            layout = self.lay(["A"] * count, (width, height), place)
                        except mod.Refusal as refusal:
                            self.assertIn(refusal.cause, ("title_too_tall", "picture_too_small_for_band"))
                            continue
                        accepted += 1
                        wide, high = layout["picture"]
                        left, top = layout["at"]
                        self.assertGreaterEqual(min(wide, high), 64)
                        self.assertLessEqual(abs(wide * height - high * width), max(width, height))  # one pixel
                        self.assertTrue(0 <= left and left + layout["plate"][0] <= width)
                        self.assertTrue(0 <= top and top + layout["plate"][1] <= height)
                        self.assertGreaterEqual(layout["plate"][1], layout["spacing"] * count)
                        if place == "strip":
                            self.assertGreaterEqual(high, height * 0.59)
        self.assertGreater(accepted, 60)

    def test_letters_the_font_lacks_are_named(self) -> None:
        with self.assertRaises(mod.Refusal) as caught:
            self.lay(["House 집 \U0001F3E0"], (1280, 720), "strip")
        self.assertEqual((caught.exception.cause, caught.exception.detail["code_points"]),
                         ("letters_missing_in_font", ["U+C9D1", "U+1F3E0"]))


class FontTests(Base):
    def windows(self, *names: str) -> dict:
        fonts = self.root / "windows" / "Fonts"
        fonts.mkdir(parents=True, exist_ok=True)
        for old in fonts.iterdir():
            old.unlink()
        for name in names:
            shutil.copyfile(ARIAL, fonts / name)
        return {"WINDIR": str(fonts.parent)}

    def test_noto_first_then_malgun_then_it_stops(self) -> None:
        for names, wanted in ((("NotoSansKR-Regular.ttf", "malgun.ttf"), "NotoSansKR-Regular.ttf"),
                              (("malgun.ttf",), "malgun.ttf")):
            with self.subTest(names=names), mock.patch.dict(os.environ, self.windows(*names)):
                self.assertEqual(mod.find_font(None)[1]["file"], wanted)
        with mock.patch.dict(os.environ, self.windows()), self.assertRaises(mod.Refusal) as caught:
            mod.find_font(None)
        self.assertEqual(caught.exception.cause, "font_not_found")

    def test_a_font_of_the_user_is_said_to_be_unchecked(self) -> None:
        data, found = mod.find_font(str(self.font))
        self.assertEqual((found["file"], found["license_note"]), ("font.ttf", mod.GIVEN_FONT_NOTE))
        self.assertEqual(data, self.font.read_bytes())

    def test_a_broken_font_is_refused(self) -> None:
        with self.assertRaises(mod.Refusal) as caught:
            mod.lay_out(["a"], b"not a font", 640, 360, "strip")
        self.assertEqual(caught.exception.cause, "font_unreadable")


class TitleOnVideoTests(FakeProgram):
    PROBE: ClassVar[dict] = {"clip.mp4": [640, 360, 240], "title.mp4": [640, 360, 240],
                             "title-aac.mp4": [640, 360, 240]}  # ten seconds at 24 frames

    def title(self, *extra: object) -> tuple[int, dict]:
        return self.run_words("title", "--video", self.clip, "--text-file", self.text, "--out", self.out / "a.mp4",
                              "--ffmpeg", self.exe, "--font", self.font, *extra)

    def graph(self) -> str:
        encode = self.encodes()[-1]
        return encode[encode.index("-filter_complex") + 1]

    def test_the_sound_is_copied_and_the_file_is_read_back_before_it_is_named(self) -> None:
        self.fake(self.PROBE)
        before = self.clip.read_bytes()
        code, answer = self.title()
        self.assertEqual(code, 0, answer)
        self.assertEqual((answer["frames"], answer["place"], answer["sound"], answer["size"]),
                         (240, "strip", "copied_as_it_is", "640x360"))
        self.assertEqual((answer["title_from_second"], answer["title_to_second"]), (0, 10.0))
        self.assertIs(answer["human_review_required"], True)
        self.assertEqual(self.left_in_out(), ["a.mp4"])
        self.assertEqual(self.clip.read_bytes(), before)
        encode = self.encodes()
        self.assertEqual(len(encode), 1)
        self.assertEqual(encode[0][encode[0].index("-c:a") + 1], "copy")
        self.assertIn("0:a?", encode[0])
        self.assertIn("-n", encode[0])
        self.assertNotIn("-y", encode[0])
        self.assertIn("pad=640:360:", self.graph())  # the band: the picture is made smaller, not covered
        self.assertIn("gte(t,0.000)", self.graph())  # it stays to the end
        self.assertNotIn("fade=t=out", self.graph())

    def test_a_plate_on_the_picture_leaves_after_four_seconds(self) -> None:
        self.fake(self.PROBE)
        code, answer = self.title("--place", "bottom")
        self.assertEqual((code, answer["title_to_second"]), (0, 4.0), answer)
        self.assertIn("fade=t=out:st=3.500", self.graph())
        self.assertIn("between(t,0.000,4.000)", self.graph())
        self.assertNotIn("pad=", self.graph())
        self.assertIsNotNone(answer["covers"])

    def test_the_words_can_slide_in(self) -> None:
        self.fake(self.PROBE)
        code, answer = self.title("--motion", "slide", "--start", 2, "--seconds", 3)
        self.assertEqual((code, answer["title_from_second"], answer["title_to_second"]), (0, 2, 5.0), answer)
        self.assertIn("if(lt(t,2.500),-w+", self.graph())
        self.assertNotIn("fade=t=in", self.graph())

    def test_a_sound_that_cannot_be_copied_is_encoded_again_and_said(self) -> None:
        self.fake(self.PROBE, fail={"title.mp4": 1})
        code, answer = self.title()
        self.assertEqual((code, answer["sound"]), (0, "encoded_again_as_aac"), answer)
        self.assertEqual(self.encodes()[-1][self.encodes()[-1].index("-c:a") + 1], "aac")
        self.assertEqual(self.left_in_out(), ["a.mp4"])

    def test_two_failed_encodings_leave_nothing(self) -> None:
        self.fake(self.PROBE, fail={"title.mp4": 1, "title-aac.mp4": 1})
        code, answer = self.title()
        self.assertEqual((code, answer["cause"], answer["output_written"]), (3, "encode_failed", False))
        self.assertEqual(self.left_in_out(), [])

    def test_a_result_with_too_few_frames_is_not_put_out(self) -> None:
        self.fake({"clip.mp4": [640, 360, 240], "title.mp4": [640, 360, 239]})
        code, answer = self.title()
        self.assertEqual((code, answer["cause"]), (3, "result_incomplete"))
        self.assertEqual(self.left_in_out(), [])

    def test_an_existing_file_is_never_replaced(self) -> None:
        self.fake(self.PROBE)
        (self.out / "a.mp4").write_bytes(b"keep me")
        code, answer = self.title()
        self.assertEqual((code, answer["cause"]), (2, "output_exists"))
        self.assertEqual((self.out / "a.mp4").read_bytes(), b"keep me")
        self.assertEqual(self.logged(), [])

    def test_videos_that_do_not_fit_are_refused_before_encoding(self) -> None:
        for probe, extra, cause in (([640, 360, 240], ("--start", 10), "start_after_end"),
                                    ([641, 360, 240], (), "odd_frame_size"),
                                    ([7680, 4320, 24], (), "frame_size_not_supported"),
                                    ([640, 360, 240, "63/64"], (), "non_square_pixels")):
            with self.subTest(cause=cause):
                self.fake({"clip.mp4": probe})
                code, answer = self.title(*extra)
                self.assertEqual((code, answer["cause"]), (2, cause), answer)
                self.assertEqual(self.encodes(), [])
                self.assertEqual(self.left_in_out(), [])
                if cause != "start_after_end":  # what one picture shows is refused without reading the whole video
                    self.assertEqual(self.frames_read(), ["1"])
        with mock.patch.object(mod, "MAX_TITLE_FRAMES", 100):
            self.fake(self.PROBE)
            self.assertEqual(self.title()[1]["cause"], "video_too_long")

    def frames_read(self) -> list[str]:
        return [call["args"][call["args"].index("-frames:v") + 1] for call in self.logged()
                if "framecrc" in call["args"]]

    def test_words_that_do_not_fit_are_refused_without_reading_the_whole_video(self) -> None:
        self.fake(self.PROBE)
        self.text = self.words("wide " * 30)
        code, answer = self.title()
        self.assertEqual((code, answer["cause"]), (2, "text_too_wide"), answer)
        self.assertEqual(self.frames_read(), ["1"])

    def test_a_video_that_takes_too_long_to_read_is_not_called_unreadable(self) -> None:
        self.fake(self.PROBE)
        real = mod.av.run_limited

        def slow(command, *rest, **named):
            if "framecrc" in command:
                return {"state": "timeout", "code": None, "out": b"", "err": b""}
            return real(command, *rest, **named)

        with mock.patch.object(mod.av, "run_limited", side_effect=slow):
            code, answer = self.title()
        self.assertEqual((code, answer["cause"]), (3, "video_read_timed_out"), answer)
        self.assertEqual(self.left_in_out(), [])

    def test_the_check_makes_nothing_and_looks_at_one_picture(self) -> None:
        self.fake(self.PROBE)
        code, answer = self.run_words("title", "--video", self.clip, "--text-file", self.text, "--ffmpeg", self.exe,
                                      "--font", self.font, "--check")
        self.assertEqual((code, answer["ready"], answer["size"]), (0, True, "640x360"), answer)
        self.assertEqual(self.encodes(), [])
        probe = next(call["args"] for call in self.logged() if "framecrc" in call["args"])
        self.assertEqual(probe[probe.index("-frames:v") + 1], "1")
        self.assertEqual(self.left_in_out(), [])

    def test_refused_words_start_no_program(self) -> None:
        self.fake(self.PROBE)
        good = {"--video": self.clip, "--text-file": self.text, "--out": self.out / "a.mp4", "--ffmpeg": self.exe,
                "--font": self.font}
        for name, value in (("--video", "clip.mp4"), ("--video", self.photo), ("--text-file", "title.txt"),
                            ("--text-file", self.font), ("--text-file", self.inputs / "none.txt"),
                            ("--out", self.out / "a.mov"), ("--font", self.photo), ("--place", "middle"),
                            ("--motion", "spin"), ("--seconds", "0"), ("--out", None)):
            with self.subTest(name=name, value=str(value)[-12:]):
                words = dict(good, **{name: value})
                code, answer = self.run_words("title", *[part for pair in words.items() if pair[1] is not None
                                                          for part in pair])
                self.assertEqual((code, answer["error"]), (2, "input_rejected"), answer)
        self.assertEqual(self.logged(), [])
        code, answer = self.run_words("title", "--video", self.clip, "--photo", self.photo, "--text-file", self.text,
                                      "--check")
        self.assertEqual((code, answer["cause"]), (2, "usage"))


class TitleOnPhotoTests(FakeProgram):
    def title(self, *extra: object, photo: Path | None = None) -> tuple[int, dict]:
        return self.run_words("title", "--photo", photo or self.photo, "--text-file", self.words("House"),
                              "--out", self.out / "a.mp4", "--ffmpeg", self.exe, "--font", self.font, *extra)

    def test_the_video_keeps_the_shape_of_the_photo(self) -> None:
        self.fake({"title.mp4": [320, 240, 96]})
        before = self.photo.read_bytes()
        code, answer = self.title()
        self.assertEqual(code, 0, answer)
        self.assertEqual((answer["size"], answer["frames"], answer["sound"]), ("320x240", 96, "none"))
        self.assertEqual(answer["notes"], [])
        self.assertEqual(self.left_in_out(), ["a.mp4"])
        self.assertEqual(self.photo.read_bytes(), before)
        encode = self.encodes()[0]
        self.assertIn("-an", encode)
        self.assertEqual(encode[encode.index("-frames:v") + 1], "96")

    def test_the_title_can_come_later(self) -> None:
        self.fake({"title.mp4": [320, 240, 144]})
        code, answer = self.title("--start", 2)
        self.assertEqual((code, answer["frames"], answer["title_to_second"]), (0, 144, 6), answer)

    def test_a_large_photo_is_made_smaller_in_its_own_shape(self) -> None:
        self.assertEqual(mod.fitted_size(4000, 3000), (1440, 1080))
        self.assertEqual(mod.fitted_size(3000, 4000), (1080, 1440))
        self.assertEqual(mod.fitted_size(3840, 2160), (1920, 1080))
        self.assertEqual(mod.fitted_size(801, 601), (800, 600))
        with self.assertRaises(mod.Refusal):
            mod.fitted_size(60, 400)

    def test_a_turned_photo_is_measured_as_it_is_looked_at(self) -> None:
        path = self.inputs / "turned.jpg"
        exif = Image.Exif()
        exif[0x0112] = 6
        Image.new("RGB", (320, 240)).save(path, exif=exif)
        self.assertEqual(mod.upright_size(str(path)), (240, 320))

    def test_a_clip_longer_than_a_minute_is_refused(self) -> None:
        self.fake()
        code, answer = self.title("--start", 57)
        self.assertEqual((code, answer["cause"]), (2, "video_too_long"))
        self.assertEqual(self.logged(), [])

    def test_the_check_needs_no_ffmpeg(self) -> None:
        self.fake()
        with mock.patch.dict(os.environ, {"RENDERBOSS_FFMPEG": ""}):
            code, answer = self.run_words("title", "--photo", self.photo, "--text-file", self.text, "--font",
                                          self.font, "--check")
        self.assertEqual((code, answer["ready"], answer["size"]), (0, True, "320x240"), answer)
        self.assertEqual(self.logged(), [])

    def test_a_backslash_in_malgun_is_said(self) -> None:
        self.fake()
        self.font = self.inputs / "malgun.ttf"
        shutil.copyfile(ARIAL, self.font)
        code, answer = self.run_words("title", "--photo", self.photo, "--text-file", self.words("A\\B"), "--font",
                                      self.font, "--check")
        self.assertEqual((code, answer["notes"]), (0, ["this_font_shows_a_backslash_as_a_won_sign"]), answer)


class WholePictureTests(FakeProgram):
    def setUp(self) -> None:
        super().setUp()
        # a pattern of thin lines: any cut, however thin, shows in the numbers of the made picture
        pattern = Image.new("RGB", (401, 301))
        pattern.putdata([((x * 53) % 256, (y * 91) % 256, ((x + y) * 29) % 256)
                         for y in range(301) for x in range(401)])
        self.pattern = self.inputs / "pattern.png"
        pattern.save(self.pattern)
        self.whole = pattern

    def given_to_ffmpeg(self, *words: object) -> dict[str, Image.Image]:
        """The pictures the encoder is handed, by file name."""
        seen: dict[str, Image.Image] = {}
        real = mod.vs.run_step

        def look(command, *rest, **named):
            for word in command:
                if word.startswith("file:") and word.endswith(".png"):
                    with Image.open(word[5:]) as picture:
                        seen[Path(word[5:]).name] = picture.convert("RGB")
            return real(command, *rest, **named)

        with mock.patch.object(mod.vs, "run_step", side_effect=look):
            code, answer = self.run_words(*words, "--ffmpeg", self.exe)
        self.assertEqual((code, answer["notes"]), (0, []), answer)
        return seen

    def same(self, first: Image.Image, second: Image.Image) -> None:
        self.assertEqual(first.size, second.size)
        self.assertIsNone(ImageChops.difference(first, second).getbbox())

    def test_no_part_of_the_photo_is_cut_for_a_title(self) -> None:
        for place in mod.PLACES:
            with self.subTest(place=place):
                self.fake({"title.mp4": [400, 300, 96]})
                out = self.out / f"{place}.mp4"
                seen = self.given_to_ffmpeg("title", "--photo", self.pattern, "--text-file", self.words("House"),
                                            "--out", out, "--font", self.font, "--place", place)["picture.png"]
                layout = mod.lay_out(["House"], self.font.read_bytes(), 400, 300, place)
                wide, high = layout["picture"]
                shown = seen.crop((layout["offset"], 0, layout["offset"] + wide, high))
                self.same(shown, self.whole.resize((wide, high), Image.Resampling.LANCZOS))

    def test_no_part_of_a_compared_picture_is_cut_unless_a_size_is_asked_for(self) -> None:
        self.fake({"compare.mp4": [400, 300, 144]})
        seen = self.given_to_ffmpeg("compare", "--before", self.pattern, "--after", self.pattern, "--out",
                                    self.out / "a.mp4")
        for name in ("before.png", "after.png"):
            self.same(seen[name], self.whole.resize((400, 300), Image.Resampling.LANCZOS))

    def test_a_small_photo_with_three_lines_is_refused_by_the_check_too(self) -> None:
        self.fake()
        small = self.picture("small.png", (96, 64))
        words = ("title", "--photo", small, "--text-file", self.words("A\nB\nC"), "--font", self.font)
        for extra in (("--check",), ("--out", self.out / "a.mp4", "--ffmpeg", self.exe)):
            with self.subTest(extra=extra[0]):
                code, answer = self.run_words(*words, *extra)
                self.assertEqual((code, answer["cause"]), (2, "title_too_tall"), answer)
        self.assertEqual((self.encodes(), self.left_in_out()), ([], []))


class LeftBehindTests(FakeProgram):
    def test_a_work_folder_that_stays_is_said_whatever_stopped_the_run(self) -> None:
        self.fake({"clip.mp4": [640, 360, 240]})
        shared = ("--text-file", self.words("House"), "--font", self.font, "--ffmpeg", self.exe)
        commands = {"title on a video": ("title", "--video", self.clip, *shared),
                    "title on a photo": ("title", "--photo", self.photo, *shared),
                    "compare": ("compare", "--before", self.photo, "--after", self.photo, "--ffmpeg", self.exe)}
        for name, words in commands.items():
            for stopped, cause in ((OSError("disk full"), "internal"), (KeyboardInterrupt(), "interrupted")):
                with self.subTest(command=name, cause=cause):
                    out = self.inputs / f"{len(list(self.inputs.iterdir()))}"
                    out.mkdir()
                    with (mock.patch.object(mod.vs.shutil, "rmtree"),
                          mock.patch.object(mod.vs, "run_step", side_effect=stopped)):
                        code, answer = self.run_words(*words, "--out", out / "a.mp4")
                    self.assertEqual((code, answer["cause"]), (3, cause), answer)
                    self.assertEqual([answer.get("leftover_work_folder")], [path.name for path in out.iterdir()])

    def test_an_interrupt_while_the_work_folder_is_removed_still_names_it(self) -> None:
        self.fake({"compare.mp4": [320, 240, 144]})
        with mock.patch.object(mod.vs.shutil, "rmtree", side_effect=KeyboardInterrupt):
            code, answer = self.run_words("compare", "--before", self.photo, "--after", self.photo, "--out",
                                          self.out / "a.mp4", "--ffmpeg", self.exe)
        self.assertEqual((code, answer["cause"]), (3, "interrupted"), answer)
        self.assertEqual(sorted([answer.get("leftover_work_folder"), "a.mp4"]), self.left_in_out())


class CompareTests(FakeProgram):
    def compare(self, *extra: object, probe: list | None = None) -> tuple[int, dict]:
        self.after = self.picture("after.png", (320, 240), (60, 90, 40))
        self.fake({"compare.mp4": probe or [320, 240, 144]})
        return self.run_words("compare", "--before", self.photo, "--after", self.after, "--out", self.out / "a.mp4",
                              "--ffmpeg", self.exe, *extra)

    def test_both_pictures_stand_still_and_a_line_moves_between_them(self) -> None:
        before = self.photo.read_bytes()
        code, answer = self.compare()
        self.assertEqual(code, 0, answer)
        self.assertEqual((answer["frames"], answer["size"], answer["transition"]), (144, "320x240", "wipe"))
        self.assertIs(answer["human_review_required"], True)
        self.assertEqual(self.left_in_out(), ["a.mp4"])
        self.assertEqual(self.photo.read_bytes(), before)
        encode = self.encodes()[0]
        self.assertIn("xfade=transition=wipeleft:duration=2:offset=2", encode[encode.index("-filter_complex") + 1])
        self.assertIn("-an", encode)
        self.assertNotIn("-y", encode)

    def test_the_other_changes_and_lengths(self) -> None:
        for name, filter_name in (("push", "slideleft"), ("cross", "fade")):
            with self.subTest(name=name):
                (self.out / "a.mp4").unlink(missing_ok=True)
                code, answer = self.compare("--transition", name, "--hold", 1, "--seconds", 3, "--fps", 10,
                                            probe=[320, 240, 50])
                self.assertEqual((code, answer["frames"]), (0, 50), answer)
                encode = self.encodes()[0]
                self.assertIn(f"xfade=transition={filter_name}:duration=3:offset=1",
                              encode[encode.index("-filter_complex") + 1])
        self.assertNotIn("dissolve", json.dumps(mod.TRANSITIONS))

    def test_pictures_of_two_sizes_are_refused(self) -> None:
        other = self.picture("other.png", (320, 242))
        self.fake()
        code, answer = self.run_words("compare", "--before", self.photo, "--after", other, "--out", self.out / "a.mp4",
                                      "--ffmpeg", self.exe)
        self.assertEqual((code, answer["cause"], answer["before_size"], answer["after_size"]),
                         (2, "picture_sizes_differ", "320x240", "320x242"))
        self.assertEqual(self.encodes(), [])
        self.assertEqual(self.left_in_out(), [])

    def test_another_shape_cuts_both_alike_and_says_so(self) -> None:
        code, answer = self.compare("--size", "320x180", probe=[320, 180, 144])
        self.assertEqual((code, answer["notes"]), (0, ["cropped_to_shape_of_video"]), answer)


class FrameTests(FakeProgram):
    def frames(self, *extra: object, probe: list | None = None, still: bool = False) -> tuple[int, dict]:
        self.fake({"clip.mp4": probe or [320, 240, 49]}, still=["clip.mp4"] if still else None)
        return self.run_words("frames", "--video", self.clip, "--out-dir", self.out, "--name", "walk",
                              "--ffmpeg", self.exe, "--font", self.font, *extra)

    def setUp(self) -> None:
        super().setUp()
        patcher = mock.patch.object(mod, "missing_letters", return_value=[])  # Arial has no Korean letters
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_first_middle_and_last_with_the_video_and_time_under_each(self) -> None:
        before = self.clip.read_bytes()
        code, answer = self.frames()
        self.assertEqual(code, 0, answer)
        names = ["walk-1-start.png", "walk-2-middle.png", "walk-3-end.png"]
        self.assertEqual(self.left_in_out(), names)
        self.assertEqual([(f["file"], f["frame"], f["second"]) for f in answer["frames"]],
                         [(names[0], 0, 0.0), (names[1], 24, 1.0), (names[2], 48, 2.0)])
        self.assertIn("between them was not looked at", answer["limits"][0])
        self.assertTrue(answer["human_review_required"])
        self.assertEqual(self.clip.read_bytes(), before)
        with Image.open(self.out / names[1]) as page:
            self.assertGreater(page.height, 240)  # the line is under the picture, not on it
            self.assertEqual(page.getpixel((0, 0)), (58, 60, 90))
            self.assertEqual(page.getpixel((319, 239)), (58, 60, 90))
            self.assertGreater(max(page.crop((0, 240, 320, page.height)).convert("L").getextrema()), 200)

    def test_a_still_or_too_short_video_is_too_few_samples(self) -> None:
        for extra in ({"still": True}, {"probe": [320, 240, 2]}):
            with self.subTest(**extra):
                code, answer = self.frames(**extra)
                self.assertEqual((code, answer["cause"]), (2, "not_enough_different_frames"), answer)
                self.assertIn("비교 표본 부족", answer["say"])
                self.assertEqual(self.left_in_out(), [])

    def test_variable_timing_uses_relative_pts_for_the_selection_and_labels(self) -> None:
        for ticks, expected in (
            ([(0, 24), (24, 192), (216, 24)], [(0, 0.0), (1, 1.0), (2, 9.0)]),
            ([(240, 24), (264, 24), (288, 120), (408, 48), (456, 24)],
             [(0, 0.0), (3, 7.0), (4, 9.0)]),
        ):
            with self.subTest(ticks=ticks):
                with mock.patch.object(mod, "labelled", wraps=mod.labelled) as labelled:
                    code, answer = self.frames(probe=[320, 240, len(ticks), "1/1", ticks])
                self.assertEqual(code, 0, answer)
                self.assertEqual([(frame["frame"], frame["second"]) for frame in answer["frames"]], expected)
                self.assertEqual([call.args[1].split(" · ")[1].split("초")[0] for call in labelled.call_args_list],
                                 [f"{second:.2f}" for _, second in expected])
                for frame in answer["frames"]:
                    with Image.open(self.out / frame["file"]) as page:
                        self.assertEqual(page.getpixel((0, 0)), (10 + frame["frame"] * 2, 60, 90))
                    (self.out / frame["file"]).unlink()

    def test_a_file_that_is_there_is_not_replaced(self) -> None:
        (self.out / "walk-3-end.png").write_bytes(b"mine")
        code, answer = self.frames()
        self.assertEqual((code, answer["cause"]), (2, "output_exists"), answer)
        self.assertEqual(self.left_in_out(), ["walk-3-end.png"])
        self.assertEqual((self.out / "walk-3-end.png").read_bytes(), b"mine")

    def test_a_name_that_is_no_file_name_is_refused(self) -> None:
        for name in ("../up", ".hidden", "a:b", "x" * 61, "two\nlines"):
            with self.subTest(name=name):
                code, answer = self.frames("--name", name)
                self.assertEqual((code, answer["cause"]), (2, "name_not_usable"), answer)


@unittest.skipUnless(os.environ.get("RENDERBOSS_FFMPEG"), "RENDERBOSS_FFMPEG does not name a real ffmpeg")
class RealFfmpegTests(Base):
    def setUp(self) -> None:
        super().setUp()
        self.ffmpeg = os.environ["RENDERBOSS_FFMPEG"]

    def run_ffmpeg(self, *words: str) -> bytes:
        return subprocess.run([self.ffmpeg, "-v", "error", *words], capture_output=True, check=True).stdout

    def frame(self, video: Path, number: int, size: tuple[int, int], matrix: str = "bt709") -> Image.Image:
        raw = self.run_ffmpeg("-i", str(video), "-vf", f"select=eq(n\\,{number}),scale=in_color_matrix={matrix}",
                              "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-")
        return Image.frombytes("RGB", size, raw)

    def far(self, first: Image.Image, second: Image.Image) -> float:
        return max(ImageStat.Stat(ImageChops.difference(first, second)).mean)

    def test_the_title_leaves_the_sound_as_it_was_and_the_frames_as_many(self) -> None:
        clip = self.inputs / "real.mp4"
        self.run_ffmpeg("-f", "lavfi", "-i", "color=c=0x7090b0:s=320x180:d=3:r=24", "-f", "lavfi", "-i",
                        "sine=duration=3", "-pix_fmt", "yuv420p", "-c:a", "aac", str(clip))
        for place in ("strip", "bottom"):
            with self.subTest(place=place):
                out = self.out / f"{place}.mp4"
                code, answer = self.run_words("title", "--video", clip, "--text-file", self.text, "--out", out,
                                              "--font", self.font, "--place", place, "--seconds", 2)
                self.assertEqual((code, answer["frames"], answer["sound"]), (0, 72, "copied_as_it_is"), answer)
                sound = [self.run_ffmpeg("-i", str(path), "-map", "0:a", "-c", "copy", "-f", "md5", "-")
                         for path in (clip, out)]
                self.assertEqual(sound[0], sound[1])
                # the source says no colour matrix, so it is read the way it was written (bt601)
                shown, gone = [self.frame(out, number, (320, 180), "bt601") for number in (30, 60)]
                self.assertGreater(self.far(shown, gone), 0.5)  # the words were there and left
                if place == "strip":
                    middle = shown.crop((150, 20, 170, 40))
                    self.assertLess(self.far(middle, Image.new("RGB", middle.size, (0x70, 0x90, 0xb0))), 4)

    def test_the_first_and_last_pictures_of_a_comparison_are_the_two_given(self) -> None:
        after = self.picture("after.png", (320, 240), (60, 90, 40))
        out = self.out / "c.mp4"
        code, answer = self.run_words("compare", "--before", self.photo, "--after", after, "--out", out,
                                      "--hold", 1, "--seconds", 1, "--fps", 12)
        self.assertEqual((code, answer["frames"]), (0, 36), answer)
        for number, path in ((0, self.photo), (35, after)):
            with self.subTest(number=number), Image.open(path) as wanted:
                self.assertLess(self.far(self.frame(out, number, (320, 240)), wanted), 4)
        middle = self.frame(out, 18, (320, 240))  # half way: one picture on each side of the line
        self.assertGreater(self.far(middle.crop((0, 0, 100, 240)), middle.crop((220, 0, 320, 240))), 20)

    def test_three_moments_of_a_real_comparison_video(self) -> None:
        after = self.picture("after.png", (320, 240), (60, 90, 40))
        video = self.out / "c.mp4"
        code, answer = self.run_words("compare", "--before", self.photo, "--after", after, "--out", video,
                                      "--hold", 1, "--seconds", 1, "--fps", 12)
        self.assertEqual(code, 0, answer)
        with mock.patch.object(mod, "missing_letters", return_value=[]):
            code, answer = self.run_words("frames", "--video", video, "--out-dir", self.out, "--name", "c",
                                          "--font", self.font)
        self.assertEqual((code, [f["frame"] for f in answer["frames"]]), (0, [0, 18, 35]), answer)
        for moment, path in zip((answer["frames"][0], answer["frames"][2]), (self.photo, after)):
            with Image.open(self.out / moment["file"]) as taken, Image.open(path) as wanted:
                self.assertLess(self.far(taken.convert("RGB").crop((0, 0, 320, 240)), wanted), 4)

    def test_a_real_variable_rate_cut_keeps_its_presentation_times(self) -> None:
        video = self.inputs / "variable.mp4"
        self.run_ffmpeg("-f", "lavfi", "-i", "testsrc2=size=320x240:rate=1:duration=10", "-vf",
                        r"select=eq(n\,0)+eq(n\,1)+eq(n\,9)", "-fps_mode", "passthrough", "-c:v", "libx264",
                        "-bf", "0", str(video))
        with mock.patch.object(mod, "missing_letters", return_value=[]):
            code, answer = self.run_words("frames", "--video", video, "--out-dir", self.out, "--name", "vfr",
                                          "--font", self.font)
        self.assertEqual(code, 0, answer)
        self.assertEqual([(frame["frame"], frame["second"]) for frame in answer["frames"]],
                         [(0, 0.0), (1, 1.0), (2, 9.0)])


class SkillTests(unittest.TestCase):
    """The motion skill of each edition names both commands and the check, and its script path leads to the file."""

    def test_the_skill_of_each_edition(self) -> None:
        skills = [path for pattern in ("skills/renderboss-motion/SKILL.md", "claude/plugins/*/skills/renderboss-motion/SKILL.md",
                                       "plugins/*/skills/renderboss-motion/SKILL.md") for path in HERE.glob(pattern)]
        self.assertTrue(skills)
        for path in skills:
            with self.subTest(skill=path):
                text = path.read_text(encoding="utf-8")
                self.assertTrue(text.startswith("---\nname: renderboss-motion\ndescription: "))
                for word in ("video_motion.py", "--check", "--ffmpeg", "--text-file", "strip", *mod.COMMANDS):
                    self.assertIn(word, text)
                said = "<plugin root>/scripts/video_motion.py" if "<plugin root>" in text else "../../scripts/video_motion.py"
                self.assertIn(said, text)
                self.assertTrue((path.parents[2] / "scripts" / "video_motion.py").is_file())
                # TEAM-RULES 2-2: Claude Code writes the instructions and checks; making is for Codex or Antigravity
                claude = (path.parents[2] / ".claude-plugin").is_dir()
                self.assertEqual("영상을 만드는 `title`·`compare` 는 직접 실행하지 않습니다" in text, claude)
                if claude:
                    for word in ("Codex", "Antigravity", "지시서"):
                        self.assertIn(word, text)

    def test_the_video_skills_make_no_picture_with_an_ai(self) -> None:
        """The picture tests (test_photo_style, test_send_copy) leave these two skills out: this holds why."""
        documents = [path for pattern in ("skills/renderboss-{}/*.md", "claude/plugins/*/skills/renderboss-{}/*.md",
                                          "plugins/*/skills/renderboss-{}/*.md")
                     for name in ("video", "motion") for path in HERE.glob(pattern.format(name))]
        self.assertTrue(documents)
        for path in documents:
            with self.subTest(document=path):
                text = path.read_text(encoding="utf-8")
                for word in ("image_gen", "generate_image", "--photo-style", "--send-copy", "--prepare"):
                    self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
