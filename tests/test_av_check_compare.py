"""Tests of scripts/av_check.py, command `compare` (two reference pictures against the first and last moments of a video;
the same file runs in all three editions).

The command gives numbers only and writes nothing. ffmpeg is a FAKE program (a Python program started in place of the real
one) that hands over flat pictures and the two `showinfo` lines; the real ffmpeg is used only when RENDERBOSS_FFMPEG names
one (otherwise those tests are skipped and the skips are counted). Every video and picture is made here.
"""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import time
import types
import unittest
import zlib
from pathlib import Path
from unittest import mock

from PIL import Image


def _sibling(name: str):
    """The helper test file of the same edition, by path: `tests.<name>` or `<name>` can be another edition's."""
    path = Path(__file__).resolve().with_name(f"{name}.py")
    key = f"own_{name}_{abs(hash(path))}"
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, path)
        sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


_av = _sibling("test_av_check")
FORBIDDEN_WORDS, SCRIPT, mod, words_of = _av.FORBIDDEN_WORDS, _av.SCRIPT, _av.mod, _av.words_of
_ffmpeg = _sibling("test_av_check_ffmpeg")
HEADER, Fake = _ffmpeg.HEADER, _ffmpeg.Fake

TEN_SECONDS = HEADER.replace("00:01:40.50", "00:00:10.00")
AUDIO_ONLY = TEN_SECONDS.replace("  Stream #0:0[0x1](und): Video: h264 (High), yuv420p, 1920x1080, 900 kb/s\n", "")
RED, BLUE, BLACK = (255, 0, 0), (0, 0, 255), (0, 0, 0)
FRAME_BYTES = 256 * 144 * 3
TAG = "[Parsed_showinfo_0 @ 000002287DE40FC0] "
BASE_LINE = TAG + "config in time_base: 1/10240, frame_rate: 10/1"


def frame_line(sar: str = "1/1", size: str = "1920x1080", pts: int = 0) -> str:
    return (TAG + f"n:   0 pts: {pts:6d} pts_time:invalid param duration:   1024 duration_time:0.1     fmt:yuv420p cl:left "
                  f"sar:{sar} s:{size} i:P iskey:1 type:I checksum:0")


def showinfo(sar: str = "1/1", size: str = "1920x1080", pts: int = 0, before: str = "") -> str:
    return before + BASE_LINE + "\n" + frame_line(sar, size, pts) + "\n"


CHILD = r'''
CFG = json.loads(@CFG@)
calls = sum(1 for line in open(@LOG@, encoding="utf-8") if json.loads(line)["args"] != ["-version"])
media = CFG.get("media")
if CFG.get("change_call") == calls:
    if CFG["change"] == "grow":
        open(media, "ab").write(b"x")
    elif CFG["change"] == "mtime":
        os.utime(media, ns=(10 ** 18, 10 ** 18))
if ARGS[-1].startswith("file:"):
    if CFG.get("header_hang"):
        time.sleep(60)
    sys.stderr.write(HEADER.replace("INPUTPATH", ARGS[-1])); sys.stderr.flush(); sys.exit(1)
second = float(ARGS[ARGS.index("-ss") + 1])
number = calls - 2  # 0 is the first sample call
if CFG.get("hang_from") is not None and number >= CFG["hang_from"]:
    time.sleep(60)
colour = CFG["early"] if second < 5 else CFG["late"]
if CFG.get("steps"):
    colour = [min(value + CFG["steps"] * (number % 5), 255) for value in colour]
row = bytes(colour) * 256
if CFG.get("half") is not None:
    row = bytes(CFG["half"]) * 128 + bytes(colour) * 128
data = row * 144
if CFG.get("out_bytes") is not None:
    data = (data * 3)[:CFG["out_bytes"]]
text = CFG["err"]
if CFG.get("fixed_time") is not None:
    text = text.replace("pts:      0 ", "pts: %d " % round((CFG["fixed_time"] - second) * 10240))
sys.stderr.write(text + "x" * CFG.get("flood", 0)); sys.stderr.flush()
sys.stdout.buffer.write(data); sys.stdout.buffer.flush()
sys.exit(CFG.get("exit", 0))
'''


def picture(path: Path, colour=RED, size=(64, 36), mode: str = "RGB", **options) -> Path:
    """A flat reference picture made with Pillow (PNG or JPEG, by the name)."""
    Image.new(mode, size, colour).save(path, **options)
    return path


def chunk(tag: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF)


def raw_png(width: int = 16, height: int = 9, bits: int = 8, colour: int = 2, extra: bytes = b"", data: bytes | None = None) -> bytes:
    """A PNG written by hand, for the forms Pillow does not write (or would not let us write)."""
    if data is None:
        channels = {0: 1, 2: 3, 4: 2, 6: 4}[colour]
        line = b"\x00" + b"\xff" * ((width * channels * bits + 7) // 8)
        data = zlib.compress(line * height)
    head = struct.pack(">IIBBBBB", width, height, bits, colour, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + extra + chunk(b"IDAT", data) + chunk(b"IEND", b"")


MATRIX_LABELS = ("displaymatrix", "Display Matrix")  # the same side data as ffmpeg 7 and ffmpeg 8 name it


def two_streams(first: str = "", second: str = "", mapped: int = 0, label: str = "displaymatrix") -> str:
    """What ffmpeg prints before the showinfo lines for a file with two video streams (shaped like ffmpeg 7.1): the list
    of the input streams, each with its own side data, then which of them went into the output."""
    text = "Input #0, mov,mp4,m4a,3gp,3g2,mj2, from 'clip.mp4':\n  Duration: 00:00:10.00, start: 0.000000, bitrate: 1 kb/s\n"
    for number, angle in enumerate((first, second)):
        text += f"  Stream #0:{number}[0x{number + 1}](und): Video: mpeg4, yuv420p, 1920x1080, 10 fps (default)\n"
        text += "      Metadata:\n        handler_name    : VideoHandler\n"
        if angle:
            text += f"      Side data:\n        {label}: rotation of {angle} degrees\n"
    return text + f"Stream mapping:\n  Stream #0:{mapped} -> #0:0 (mpeg4 (native) -> rawvideo (native))\n"


class CompareCase(Fake):
    """A 10 second video, a red start and a blue end, and the two reference pictures of those colours."""

    def setUp(self) -> None:
        super().setUp()
        self.first = picture(self.inputs / "first.png", RED)
        self.last = picture(self.inputs / "last.png", BLUE)

    def cfg(self, **more) -> dict:
        base = {"early": RED, "late": BLUE, "err": showinfo(), "media": str(self.media)}
        base.update(more)
        return base

    def start(self, cfg: dict | None = None, header: str = TEN_SECONDS) -> None:
        self.log.unlink(missing_ok=True)  # the call numbers of the fake count from the first call of this run
        body = CHILD.replace("@CFG@", repr(json.dumps(cfg or self.cfg()))).replace("@LOG@", repr(str(self.log)))
        self.fake(body, header=header)

    def compare(self, cfg: dict | None = None, header: str = TEN_SECONDS, first=None, last=None, media=None,
                ffmpeg=None) -> tuple[int, str, dict]:
        self.start(cfg, header)
        words = ["compare", "--input", str(media or self.media), "--first", str(first or self.first),
                 "--last", str(last or self.last)]
        if ffmpeg is not False:
            words += ["--ffmpeg", str(ffmpeg or self.exe)]
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            if ffmpeg is False:
                os.environ.pop("RENDERBOSS_FFMPEG", None)
            code = mod.main(words)
        self.assertEqual(err.getvalue(), "")
        return code, out.getvalue(), json.loads(out.getvalue())

    def real_calls(self) -> list[list[str]]:
        if not self.log.exists():
            return []
        return [entry["args"] for entry in self.logged() if entry["args"] != ["-version"]]

    def refused(self, answer: dict, cause: str) -> None:
        self.assertEqual(answer, {"schema": 1, "tool": "av_check", "command": "compare", "error": "input_rejected", "cause": cause})

    def sides(self, answer: dict) -> tuple[dict, dict]:
        return answer["numbers"]["compare"]["first"], answer["numbers"]["compare"]["last"]

    def unmeasured_samples(self, cfg: dict, cause: str) -> None:
        """Every sample of both sides is unknown for this cause, and nothing is claimed."""
        code, _, answer = self.compare(cfg)
        self.assertEqual(code, 3)
        for side in self.sides(answer):
            self.assertEqual([entry["cause"] for entry in side["samples"]], [cause] * 5)
            self.assertEqual((side["compared_count"], side["mean_abs_diff_rgb"], side["changed_area_ratio"]), (0, None, None))
            self.assertEqual({entry["mean_luma"] for entry in side["samples"]}, {None})
        self.assertEqual(answer["numbers"]["causes"], [cause])
        self.assertEqual(answer["measured"], ["compare.duration"])
        self.assertEqual(answer["unmeasured"], ["compare.first", "compare.last"])


class NumbersTests(CompareCase):

    def test_the_same_pictures_give_zero_at_the_asked_times_of_both_ends(self) -> None:
        code, text, answer = self.compare()
        self.assertEqual(code, 0)
        first, last = self.sides(answer)
        self.assertEqual([entry["requested_seconds"] for entry in first["samples"]], [0.0, 0.5, 1.0, 1.5, 2.0])
        self.assertEqual([entry["requested_seconds"] for entry in last["samples"]], [7.8, 8.3, 8.8, 9.3, 9.8])
        for side in (first, last):
            for entry in side["samples"]:
                self.assertEqual((entry["mean_abs_diff_rgb"], entry["changed_area_ratio"], entry["cause"]), (0.0, 0.0, None))
                self.assertEqual(entry["display_aspect"], [16, 9])
                self.assertEqual(entry["actual_seconds"], entry["requested_seconds"])
                self.assertEqual(entry["worst_blocks"], [{"column": column, "row": 0, "value": 0.0} for column in range(3)])
            self.assertEqual(side["mean_abs_diff_rgb"], {"min": 0.0, "mean": 0.0, "max": 0.0})
            self.assertEqual((side["compared_count"], side["samples_wanted"], side["distinct_frame_count"]), (5, 5, 5))
            self.assertEqual(side["reference"]["display_aspect"], [16, 9])
            self.assertIsNone(side["reference"]["cause"])
        self.assertEqual([side["reference"]["mean_luma"] for side in (first, last)], [76.0, 28.0])
        self.assertEqual(answer["measured"], ["compare.duration", "compare.first", "compare.last"])
        self.assertEqual(answer["unmeasured"], [])
        self.assertEqual(answer["numbers"]["causes"], [])
        self.assertEqual(answer["limits"], list(mod.COMPARE_ALWAYS))
        self.assertEqual([(entry["role"], entry["name"]) for entry in answer["inputs"]],
                         [("media", "clip.mp4"), ("reference_first", "first.png"), ("reference_last", "last.png")])
        self.assertNotIn(str(self.root), text.replace("\\\\", "\\"))
        self.assertEqual(words_of(answer) & FORBIDDEN_WORDS, set())
        self.assertIs(answer["human_review_required"], True)
        items = answer["unseen_report"]["unseen_items"]
        self.assertEqual([(item["id"], item["what"], item["reason"]) for item in items],
                         [(1, "video", "measured_only"), (2, "image", "measured_only"), (3, "image", "measured_only"),
                          (1, "video", "video_not_played"), (1, "video", "frames_not_sampled")])
        self.assertEqual((answer["unseen_report"]["coverage"], answer["unseen_report"]["unseen_total"]), ("incomplete", 5))

    def test_the_numbers_of_a_different_picture(self) -> None:
        code, _, answer = self.compare(self.cfg(early=BLACK, late=BLUE))
        self.assertEqual(code, 0)
        first, last = self.sides(answer)
        self.assertEqual(first["mean_abs_diff_rgb"], {"min": 85.0, "mean": 85.0, "max": 85.0})  # 255 in one channel of three
        self.assertEqual(first["changed_area_ratio"], {"min": 1.0, "mean": 1.0, "max": 1.0})
        self.assertEqual(last["mean_abs_diff_rgb"]["max"], 0.0)
        self.assertEqual(first["dark_frame_count"], 5)
        self.assertEqual(first["uniform_frame_count"], 5)

    def test_only_the_changed_half_is_counted_and_the_worst_blocks_are_in_it(self) -> None:
        picture(self.first, BLACK)
        code, _, answer = self.compare(self.cfg(early=BLACK, half=(255, 255, 255)))
        self.assertEqual(code, 0)
        entry = self.sides(answer)[0]["samples"][0]
        self.assertEqual((entry["changed_area_ratio"], entry["mean_abs_diff_rgb"]), (0.5, 127.5))
        self.assertEqual(entry["worst_blocks"], [{"column": column, "row": 0, "value": 255.0} for column in range(3)])

    def test_a_pixel_is_changed_above_40_and_not_at_40(self) -> None:
        picture(self.first, BLACK)
        for level, ratio in ((40, 0.0), (41, 1.0)):
            with self.subTest(level=level):
                _, _, answer = self.compare(self.cfg(early=(level, level, level)))
                self.assertEqual(self.sides(answer)[0]["changed_area_ratio"]["max"], ratio)

    def test_min_mean_and_max_are_of_the_samples(self) -> None:
        picture(self.first, BLACK)
        _, _, answer = self.compare(self.cfg(early=BLACK, steps=30))
        first = self.sides(answer)[0]
        self.assertEqual([entry["mean_abs_diff_rgb"] for entry in first["samples"]], [0.0, 30.0, 60.0, 90.0, 120.0])
        self.assertEqual(first["mean_abs_diff_rgb"], {"min": 0.0, "mean": 60.0, "max": 120.0})
        self.assertEqual(first["changed_area_ratio"], {"min": 0.0, "mean": 0.6, "max": 1.0})

    def test_the_actual_time_is_the_asked_time_plus_what_ffmpeg_says(self) -> None:
        _, _, answer = self.compare(self.cfg(fixed_time=2.0))
        first = self.sides(answer)[0]
        self.assertEqual([entry["actual_seconds"] for entry in first["samples"]], [2.0] * 5)
        self.assertEqual([entry["requested_seconds"] for entry in first["samples"]], [0.0, 0.5, 1.0, 1.5, 2.0])
        self.assertEqual((first["distinct_frame_count"], first["compared_count"]), (1, 5))
        self.assertIn("actual_time_differs_from_requested", answer["limits"])

    def test_the_argument_list_of_a_sample_call_is_fixed(self) -> None:
        self.compare()
        calls = self.real_calls()
        self.assertEqual(len(calls), 11)
        self.assertEqual(calls[1], [
            "-nostdin", "-hide_banner", "-loglevel", "info", "-protocol_whitelist", "file", "-f", "mov", "-enable_drefs", "0",
            "-use_absolute_path", "0", "-ss", "0.000", "-i", "file:" + str(self.media), "-an", "-sn", "-dn", "-map", "0:V:0",
            "-frames:v", "1", "-vf", "showinfo,scale=256:144:flags=area,setsar=1,format=rgb24", "-f", "rawvideo", "-pix_fmt",
            "rgb24", "pipe:1"])
        self.assertEqual([word for call in calls for word in call if word.endswith(".png")], [])

    def test_a_short_video_keeps_only_the_times_inside_it(self) -> None:
        code, _, answer = self.compare(header=TEN_SECONDS.replace("00:00:10.00", "00:00:01.00"))
        self.assertEqual(code, 0)
        first, last = self.sides(answer)
        self.assertEqual([entry["requested_seconds"] for entry in first["samples"]], [0.0, 0.5])
        self.assertEqual([entry["requested_seconds"] for entry in last["samples"]], [0.3, 0.8])
        self.assertEqual(answer["numbers"]["causes"], ["sample_time_out_of_range"])

    def test_a_video_without_a_length_or_without_a_video_stream_gives_nothing(self) -> None:
        for header, cause in ((TEN_SECONDS.replace("00:00:10.00", "N/A"), "duration_unknown"), (AUDIO_ONLY, "video_no_stream")):
            with self.subTest(cause=cause):
                code, _, answer = self.compare(header=header)
                self.assertEqual((code, answer["numbers"]["causes"]), (3, [cause]))
                self.assertEqual([side["samples"] for side in self.sides(answer)], [[], []])
                self.assertEqual(len(self.real_calls()), 1)

    def test_without_ffmpeg_the_pictures_are_read_and_nothing_is_compared(self) -> None:
        code, _, answer = self.compare(ffmpeg=False)
        self.assertEqual((code, answer["numbers"]["causes"], answer["measured"]), (3, ["ffmpeg_not_given"], []))
        self.assertEqual(self.sides(answer)[0]["reference"]["mean_luma"], 76.0)
        self.assertEqual({(item["reason"], item["how"]) for item in answer["unseen_report"]["unseen_items"]},
                         {("tool_unavailable", "not_checked"), ("unknown_value", "not_checked")})
        self.assertEqual(self.real_calls(), [])


class SampleReadingTests(CompareCase):

    def test_only_a_picture_of_exactly_the_right_length_is_used(self) -> None:
        for length, cause in ((FRAME_BYTES - 1, "sample_unreadable"), (FRAME_BYTES + 1, "ffmpeg_output_too_large"),
                              (2 * FRAME_BYTES, "ffmpeg_output_too_large"), (0, "no_frame_decoded")):
            with self.subTest(length=length):
                self.unmeasured_samples(self.cfg(out_bytes=length), cause)

    def test_a_first_colour_value_that_looks_like_a_line_break_or_a_space_is_a_colour(self) -> None:
        for level in (0x0A, 0x20, 0x0D):
            with self.subTest(level=level):
                picture(self.first, (level, level, level))
                code, _, answer = self.compare(self.cfg(early=(level, level, level)))
                self.assertEqual((code, self.sides(answer)[0]["mean_abs_diff_rgb"]["max"]), (0, 0.0))

    def test_a_missing_doubled_or_differently_shaped_line_makes_the_sample_unknown(self) -> None:
        cases = {
            "no frame line": BASE_LINE + "\n",
            "no time base line": frame_line() + "\n",
            "two frame lines": showinfo() + frame_line() + "\n",
            "two time base lines": showinfo() + BASE_LINE + "\n",
            "another filter": showinfo().replace("showinfo_0", "showinfo_1"),
            "time base zero": showinfo().replace("1/10240", "1/0"),
            "sar 1/0": showinfo("1/0"),
            "sar 0/5": showinfo("0/5"),
            "sar 0/0": showinfo("0/0"),
            "sar N/A": showinfo("N/A"),
            "size zero": showinfo(size="0x1080"),
            "no pts": showinfo().replace("pts:      0 ", "pts:  NOPTS "),
        }
        for name, err in cases.items():
            with self.subTest(case=name):
                self.unmeasured_samples(self.cfg(err=err), "sample_unreadable")

    def test_a_full_error_text_store_is_not_trusted(self) -> None:
        self.unmeasured_samples(self.cfg(flood=mod.FFMPEG_STDERR_KEEP), "sample_unreadable")

    def test_a_failing_call_is_not_used_even_with_a_whole_picture(self) -> None:
        self.unmeasured_samples(self.cfg(exit=1), "sample_unreadable")

    def test_an_unspecified_pixel_shape_is_square_and_says_so(self) -> None:
        code, _, answer = self.compare(self.cfg(err=showinfo("0/1")))
        self.assertEqual(code, 0)
        self.assertEqual(self.sides(answer)[0]["samples"][0]["display_aspect"], [16, 9])
        self.assertIn("sample_aspect_unspecified_assumed_square", answer["limits"])

    def test_text_that_only_looks_like_a_line_of_showinfo_is_not_one(self) -> None:
        fake = "    comment         : " + frame_line("2/1") + "\n                  : " + BASE_LINE + "\n"
        code, _, answer = self.compare(self.cfg(err=showinfo(before=fake)))
        self.assertEqual((code, self.sides(answer)[0]["samples"][0]["display_aspect"]), (0, [16, 9]))

    def test_only_right_angle_turns_are_used(self) -> None:
        for label in MATRIX_LABELS:
            for angle in ("90.00", "-90.00", "180.00", "-180.00", "0.00", "-0.00"):
                with self.subTest(label=label, angle=angle):
                    code, _, _ = self.compare(self.cfg(err=showinfo(before=f"        {label}: rotation of {angle} degrees\n")))
                    self.assertEqual(code, 0)
            for angle in ("45.00", "-45.00", "89.00", "90.50", "nan", "900.00"):
                with self.subTest(label=label, angle=angle):
                    self.unmeasured_samples(self.cfg(err=showinfo(before=f"        {label}: rotation of {angle} degrees\n")),
                                            "video_rotation_unsupported")

    def test_the_turn_is_named_although_ffmpeg_8_glues_its_warning_to_the_next_line(self) -> None:
        # shaped like ffmpeg 8.1: its warning has no line end, so the first showinfo line is not at a line start
        warning = ("Odd rotation angle.\nIf you want to help, upload a sample of this file to the ffmpeg project. "
                   "(address)")
        err = two_streams(first="45.00", label="Display Matrix") + warning
        self.unmeasured_samples(self.cfg(err=showinfo(before=err)), "video_rotation_unsupported")

    def test_only_the_turn_of_the_stream_that_is_compared_counts(self) -> None:
        for label in MATRIX_LABELS:
            for name, err in (("second is turned", two_streams(second="45.00", label=label)),
                              ("second is compared, first is turned", two_streams(first="45.00", mapped=1, label=label))):
                with self.subTest(label=label, case=name):
                    code, _, answer = self.compare(self.cfg(err=showinfo(before=err)))
                    self.assertEqual((code, answer["numbers"]["causes"]), (0, []))
            for name, err in (("first is turned", two_streams(first="45.00", label=label)),
                              ("second is compared and turned", two_streams(second="45.00", mapped=1, label=label))):
                with self.subTest(label=label, case=name):
                    self.unmeasured_samples(self.cfg(err=showinfo(before=err)), "video_rotation_unsupported")

    def test_a_turn_whose_stream_cannot_be_told_is_not_ignored(self) -> None:
        good = two_streams(second="45.00")
        mapping = "  Stream #0:0 -> #0:0 (mpeg4 (native) -> rawvideo (native))\n"
        cases = {
            "no mapping": good.replace(mapping, ""),
            "two mappings": good + mapping,
            "stream not listed": good.replace(mapping, mapping.replace("#0:0 ->", "#0:7 ->")),
            "no input list": good.replace("Input #0", "Input #9"),
        }
        for name, err in cases.items():
            with self.subTest(case=name):
                self.unmeasured_samples(self.cfg(err=showinfo(before=err)), "video_rotation_unsupported")


class BoundaryTests(unittest.TestCase):
    """Times are compared as whole milliseconds, so the same gap means the same thing anywhere in the video."""

    def distinct(self, *times: float) -> int:
        info = {"after": 0.0, "unspecified": False, "shape": (16, 9), "picture": bytes(FRAME_BYTES)}
        reference = {"pixels": None, "cause": "reference_color_unsupported", "size": None}
        side, _, _ = mod.side_numbers([(seconds, info, None) for seconds in times], reference)
        return side["distinct_frame_count"]

    def test_two_milliseconds_apart_is_one_frame_and_three_are_two(self) -> None:
        for start in (0.0, 0.1, 0.5, 1.0, 7.8, 1000.0, 86000.0):
            with self.subTest(start=start):
                self.assertEqual(self.distinct(start, round(start + 0.002, 3)), 1)
                self.assertEqual(self.distinct(start, round(start + 0.003, 3)), 2)

    def test_no_asked_time_is_below_zero_and_the_ends_are_exact(self) -> None:
        for duration, wanted in ((0.7, [0.0, 0.5]), (0.2, [0.0]), (2.2, [0.0, 0.5, 1.0, 1.5, 2.0])):
            with self.subTest(duration=duration):
                times = mod.compare_times(duration)
                self.assertEqual(times["last"], wanted)
                self.assertEqual([repr(value) for value in times["last"]], [repr(value) for value in wanted])
        self.assertEqual(mod.compare_times(0.1), {"first": [0.0], "last": []})


class ShapeTests(CompareCase):

    def shapes(self, sar: str, size: str, reference: tuple[int, int]) -> tuple[int, dict]:
        picture(self.first, RED, reference)
        picture(self.last, BLUE, reference)
        code, _, answer = self.compare(self.cfg(err=showinfo(sar, size)))
        return code, answer

    def test_a_wide_or_narrow_pixel_shape_is_applied_before_the_comparison(self) -> None:
        code, answer = self.shapes("8/9", "720x480", (400, 300))  # 720*8 : 480*9 = 4 : 3
        self.assertEqual(code, 0)
        self.assertEqual(self.sides(answer)[0]["samples"][0]["display_aspect"], [4, 3])
        code, answer = self.shapes("1/1", "720x480", (400, 300))
        self.assertEqual((code, answer["numbers"]["causes"]), (3, ["reference_aspect_mismatch"]))

    def test_exactly_2_percent_is_compared_and_more_is_not(self) -> None:
        for width, expected in ((306, 0), (294, 0), (307, 3), (293, 3)):
            with self.subTest(width=width):
                code, answer = self.shapes("1/1", f"{width}x300", (100, 100))
                self.assertEqual(code, expected)
                entry = self.sides(answer)[0]["samples"][0]
                self.assertEqual(entry["cause"], None if expected == 0 else "reference_aspect_mismatch")
                self.assertEqual(entry["mean_abs_diff_rgb"], 0.0 if expected == 0 else None)
                self.assertIsNotNone(entry["mean_luma"])  # the picture was read: only the difference is not given

    def test_one_side_can_be_compared_while_the_other_is_not(self) -> None:
        picture(self.first, RED, (50, 50))
        code, _, answer = self.compare()
        self.assertEqual(code, 0)
        self.assertEqual(answer["measured"], ["compare.duration", "compare.last"])
        self.assertEqual(answer["unmeasured"], ["compare.first"])
        self.assertEqual(answer["numbers"]["causes"], ["reference_aspect_mismatch"])
        self.assertEqual([(item["id"], item["reason"], item["how"]) for item in answer["unseen_report"]["unseen_items"]
                          if item["what"] == "image"], [(3, "measured_only", "measured_only"), (2, "unknown_value", "not_checked")])


class ReferenceTests(CompareCase):

    def not_compared(self, path: Path, cause: str) -> None:
        code, _, answer = self.compare(first=path)
        self.assertEqual(code, 0)  # the other side is still compared
        first, last = self.sides(answer)
        self.assertEqual((first["reference"]["cause"], first["compared_count"], last["compared_count"]), (cause, 0, 5))
        self.assertEqual({entry["cause"] for entry in first["samples"]}, {cause})
        self.assertIsNone(first["reference"]["mean_luma"])
        self.assertEqual(answer["numbers"]["causes"], [cause])

    def compared(self, path: Path, limit: float = 0.0) -> None:
        code, _, answer = self.compare(first=path)
        self.assertEqual((code, answer["numbers"]["causes"]), (0, []))
        self.assertLessEqual(self.sides(answer)[0]["mean_abs_diff_rgb"]["max"], limit)

    def rejected(self, path, cause: str) -> None:
        code, _, answer = self.compare(first=path)
        self.assertEqual(code, 2, answer)
        self.refused(answer, cause)
        self.assertEqual(self.real_calls(), [])

    def write(self, name: str, data: bytes) -> Path:
        path = self.inputs / name
        path.write_bytes(data)
        return path

    def test_a_fully_opaque_alpha_channel_is_dropped(self) -> None:
        self.compared(picture(self.inputs / "a.png", (255, 0, 0, 255), mode="RGBA"))
        picture(self.first, (90, 90, 90))
        code, _, answer = self.compare(self.cfg(early=(90, 90, 90)),
                                       first=picture(self.inputs / "g.png", (90, 255), mode="LA"))
        self.assertEqual((code, self.sides(answer)[0]["mean_abs_diff_rgb"]["max"]), (0, 0.0))

    def test_one_see_through_pixel_is_enough_to_not_compare(self) -> None:
        for mode, colour, other in (("RGBA", (255, 0, 0, 255), (255, 0, 0, 254)), ("LA", (90, 255), (90, 254))):
            with self.subTest(mode=mode):
                image = Image.new(mode, (64, 36), colour)
                image.putpixel((63, 35), other)
                image.save(self.inputs / "t.png")
                self.not_compared(self.inputs / "t.png", "reference_color_unsupported")

    def test_colour_forms_we_would_have_to_guess_are_not_compared(self) -> None:
        cases = {
            "trns rgb": raw_png(extra=chunk(b"tRNS", b"\x00" * 6)),
            "trns gray": raw_png(colour=0, extra=chunk(b"tRNS", b"\x00" * 2)),
            "16 bit rgb": raw_png(bits=16),
            "16 bit rgba": raw_png(bits=16, colour=6),
            "16 bit gray": raw_png(bits=16, colour=0),
            "1 bit": raw_png(bits=1, colour=0),
        }
        for name, data in cases.items():
            with self.subTest(case=name):
                self.not_compared(self.write("c.png", data), "reference_color_unsupported")
        self.not_compared(picture(self.inputs / "p.png", 1, mode="P"), "reference_color_unsupported")
        self.not_compared(picture(self.inputs / "k.jpg", (0, 255, 255, 0), mode="CMYK"), "reference_color_unsupported")

    def test_only_the_chunks_that_matter_are_kept(self) -> None:
        many = b"".join(chunk(b"ab%02d" % number, b"x") for number in range(100))
        self.assertEqual(set(mod.png_header(raw_png(extra=many))[4]), {b"IEND"})

    def test_a_turned_picture_is_not_compared(self) -> None:
        for name in ("o.jpg", "o.png"):
            with self.subTest(name=name):
                exif = Image.Exif()
                exif[0x0112] = 6
                self.not_compared(picture(self.inputs / name, RED, exif=exif), "reference_orientation_unsupported")
                exif[0x0112] = 1
                self.compared(picture(self.inputs / name, RED, exif=exif), 1.0)

    def test_a_picture_with_pixels_that_are_not_square_is_not_compared(self) -> None:
        self.not_compared(picture(self.inputs / "d.png", RED, dpi=(72, 144)), "reference_pixel_aspect_unsupported")
        self.not_compared(picture(self.inputs / "d.jpg", RED, dpi=(72, 144)), "reference_pixel_aspect_unsupported")
        self.not_compared(self.write("r.png", raw_png(extra=chunk(b"pHYs", struct.pack(">IIB", 1, 2, 0)))),
                          "reference_pixel_aspect_unsupported")
        self.compared(picture(self.inputs / "e.png", RED, dpi=(96, 96)))
        self.compared(picture(self.inputs / "e.jpeg", RED, dpi=(96, 96)), 1.0)

    def test_gray_and_colour_jpeg_are_compared(self) -> None:
        self.compared(picture(self.inputs / "s.jpg", RED, quality=95), 1.0)
        code, _, answer = self.compare(self.cfg(early=(90, 90, 90)), first=picture(self.inputs / "g.jpg", 90, mode="L"))
        self.assertEqual(code, 0)
        self.assertLessEqual(self.sides(answer)[0]["mean_abs_diff_rgb"]["max"], 1.0)

    def test_a_png_with_a_damaged_chunk_is_refused(self) -> None:
        def damaged(data: bytes, tag: bytes) -> bytes:
            start = data.index(tag) - 4
            last = start + 11 + int.from_bytes(data[start:start + 4], "big")  # the last byte of the check value
            return data[:last] + bytes([data[last] ^ 1]) + data[last + 1:]

        whole = picture(self.inputs / "whole.png", RED, dpi=(96, 96)).read_bytes()
        noted = raw_png(extra=chunk(b"tEXt", b"note\x00x"))
        cases = {tag.decode(): damaged(whole, tag) for tag in (b"IHDR", b"pHYs", b"IDAT", b"IEND")}
        cases["tEXt"] = damaged(noted, b"tEXt")
        cases["end with a body"] = whole[:-12] + chunk(b"IEND", b"x")
        cases["damaged and of a colour form that is not compared"] = damaged(raw_png(bits=16), b"IDAT")
        for name, data in cases.items():
            with self.subTest(case=name):
                self.rejected(self.write("d.png", data), "image_unreadable")
        self.compared(self.write("t.png", whole + b"after the end"))  # what follows the end mark is not part of the picture

    def test_a_jpeg_cut_anywhere_is_refused(self) -> None:
        noise = Image.effect_noise((64, 48), 80).convert("RGB")
        for progressive in (False, True):
            noise.save(self.inputs / "n.jpg", progressive=progressive)
            whole = (self.inputs / "n.jpg").read_bytes()
            for length in (*range(4, len(whole), 41), len(whole) - 10, len(whole) - 2):
                with self.subTest(progressive=progressive, length=length):
                    self.rejected(self.write("c.jpg", whole[:length]), "image_unreadable")

    def test_broken_files_are_refused_before_any_program_runs(self) -> None:
        whole = self.first.read_bytes()
        jpeg = picture(self.inputs / "whole.jpg", RED).read_bytes()
        cases = {
            "cut.png": (whole[:-20], "image_unreadable"),
            "noend.png": (whole[:-12], "image_unreadable"),
            "length.png": (whole[:33] + struct.pack(">I", 10 ** 8) + whole[37:], "image_unreadable"),
            "headless.png": (whole[:8] + whole[33:], "image_unreadable"),
            "pixels.png": (raw_png(data=zlib.compress(b"\x00" * 5)), "image_unreadable"),
            "empty.png": (raw_png(width=0, data=b""), "image_unreadable"),
            "cut.jpg": (jpeg[:len(jpeg) // 2], "image_unreadable"),
            "other.png": (jpeg, "format_not_recognized"),
            "other.jpg": (whole, "format_not_recognized"),
        }
        for name, (data, cause) in cases.items():
            with self.subTest(name=name):
                self.rejected(self.write(name, data), cause)
        self.rejected(picture(self.inputs / "b.bmp", RED), "extension_not_allowed")

    def test_pictures_with_more_than_one_frame_are_refused(self) -> None:
        frames = [Image.new("RGB", (64, 36), colour) for colour in (RED, BLUE)]
        frames[0].save(self.inputs / "moving.png", save_all=True, append_images=frames[1:])
        self.rejected(self.inputs / "moving.png", "image_multi_frame")
        frames[0].save(self.inputs / "two.jpg", format="MPO", save_all=True, append_images=frames[1:])
        self.rejected(self.inputs / "two.jpg", "image_multi_frame")

    def test_a_picture_with_too_many_pixels_is_refused_before_it_is_decoded(self) -> None:
        before = Image.MAX_IMAGE_PIXELS
        with mock.patch.object(Image, "open", side_effect=AssertionError("decoded")):
            self.rejected(self.write("huge.png", raw_png(width=8000, height=5001, data=b"x")), "image_too_many_pixels")
        with mock.patch.object(mod, "MAX_REFERENCE_PIXELS", 64 * 36):
            self.compared(self.first)
            picture(self.inputs / "one.jpg", RED, (65, 36))
            self.rejected(self.inputs / "one.jpg", "image_too_many_pixels")
        with mock.patch.object(mod, "MAX_REFERENCE_PIXELS", 100):
            self.rejected(picture(self.inputs / "far.jpg", RED), "image_too_many_pixels")
        self.assertEqual(Image.MAX_IMAGE_PIXELS, before)

    def test_the_byte_limit_of_a_picture(self) -> None:
        size = max(self.first.stat().st_size, self.last.stat().st_size)
        with mock.patch.object(mod, "MAX_REFERENCE_BYTES", size):
            self.compared(self.first)
        with mock.patch.object(mod, "MAX_REFERENCE_BYTES", self.first.stat().st_size - 1):
            self.rejected(self.first, "over_size_limit")

    def test_a_picture_that_grows_after_the_size_check_is_not_used(self) -> None:
        size = self.first.stat().st_size
        real = mod.open_input

        def grows(text, extensions, limit):
            handle, status, path = real(text, extensions, limit)
            if path.endswith("first.png"):
                with open(path, "ab") as other:
                    other.write(b"x" * 10)
            return handle, status, path

        for limit, cause in ((size + 100, "changed_while_reading"), (size + 5, "over_size_limit")):
            with self.subTest(cause=cause), mock.patch.object(mod, "MAX_REFERENCE_BYTES", max(limit, self.last.stat().st_size)), \
                    mock.patch.object(mod, "open_input", side_effect=grows):
                picture(self.first, RED)
                self.rejected(self.first, cause)

    def test_a_read_that_gives_less_than_the_checked_length_is_not_used(self) -> None:
        real = mod.open_input

        class Short:
            def __init__(self, handle) -> None:
                self.handle = handle

            def __getattr__(self, name: str):
                return getattr(self.handle, name)

            def __enter__(self):
                return self

            def __exit__(self, *details) -> None:
                self.handle.close()

            def read(self, size: int = -1) -> bytes:
                return self.handle.read(size)[:-1]

        def short(text, extensions, limit):
            handle, status, path = real(text, extensions, limit)
            return (Short(handle) if path.endswith("first.png") else handle), status, path

        with mock.patch.object(mod, "open_input", side_effect=short):
            self.rejected(self.first, "changed_while_reading")

    def test_without_pillow_the_command_says_so(self) -> None:
        with mock.patch.dict(sys.modules, {"PIL": None}):
            self.rejected(self.first, "image_library_missing")

    def test_a_program_next_to_a_reference_picture_is_not_run(self) -> None:
        for side in ("first", "last"):
            with self.subTest(side=side):
                near = picture(self.bin / f"{side}.png", RED)
                code, _, answer = self.compare(**{side: near})
                self.assertEqual(code, 2)
                self.refused(answer, "ffmpeg_path_in_work_area")
                self.assertEqual(self.real_calls(), [])


class SameInputAndTimeTests(CompareCase):

    def test_a_video_that_changes_between_calls_gives_no_answer(self) -> None:
        for change in ("grow", "mtime"):
            for call in (2, 11):
                with self.subTest(change=change, call=call):
                    self.media.write_bytes(self.media.read_bytes()[:88])
                    code, _, answer = self.compare(self.cfg(change=change, change_call=call))
                    self.assertEqual(code, 2)
                    self.refused(answer, "changed_while_reading")

    def test_when_the_time_runs_out_the_answer_is_partial(self) -> None:
        # No real seconds are given to the calls that answer: each call starts a new Python program, and on a busy computer
        # a limit of 3 seconds for all of them decided the result. The test moves the clock of the command itself.
        original, given, passed = mod.run_limited, [], [0]

        def slow_call(command, timeout, *rest):  # as if every call that reads the video took 100 of the 240 seconds
            done = original(command, timeout, *rest)
            if command[-1] != "-version":
                given.append(timeout)
                passed[0] += 100
            return done

        clock = types.SimpleNamespace(monotonic=lambda: time.monotonic() + passed[0])
        with mock.patch.object(mod, "time", clock), mock.patch.object(mod, "run_limited", slow_call):
            code, _, answer = self.compare()
        self.partial_after_two_samples(code, answer)
        self.assertEqual((len(given), given[:2]), (3, [60, 60]))  # the length and two samples; no fourth call is started
        self.assertTrue(0 < given[2] <= 40, given)  # the last call got only what was left of the one limit

    def test_a_call_that_hangs_is_ended_and_the_answer_is_partial(self) -> None:
        original, ended = mod.run_limited, []

        def cut(hangs):  # only the call that hangs gets a short limit; it is really started and really ended
            def run(command, timeout, *rest):
                if not hangs(command):
                    return original(command, timeout, *rest)
                done = original(command, 0.5, *rest)
                ended.append(done["state"])
                return done
            return run

        samples = []

        def third_sample(command) -> bool:
            samples.extend([1] if "-ss" in command else [])
            return "-ss" in command and len(samples) == 3

        with mock.patch.object(mod, "run_limited", cut(third_sample)):
            code, _, answer = self.compare(self.cfg(hang_from=2))
        self.partial_after_two_samples(code, answer)
        with mock.patch.object(mod, "run_limited", cut(lambda command: command[-1].startswith("file:"))):
            code, _, answer = self.compare(self.cfg(header_hang=True))
        self.assertEqual((code, answer["numbers"]["compare"]["partial"], answer["measured"]), (3, True, []))
        self.assertEqual(ended, ["timeout", "timeout"])
        self.assert_no_child_left()

    def partial_after_two_samples(self, code: int, answer: dict) -> None:
        self.assertEqual(code, 0)
        first, last = self.sides(answer)
        self.assertIs(answer["numbers"]["compare"]["partial"], True)
        self.assertEqual((first["compared_count"], last["samples"]), (2, []))
        self.assertEqual(answer["numbers"]["causes"], ["ffmpeg_timeout"])
        self.assertEqual(answer["measured"], ["compare.duration", "compare.first"])


class NoWriteAndTextTests(CompareCase):

    def listing(self) -> list[tuple[str, int, int]]:
        return sorted((str(path), 0 if path.is_dir() else path.stat().st_size, 0 if path.is_dir() else path.stat().st_mtime_ns)
                      for path in [self.root, *self.root.rglob("*")] if path != self.log)

    def test_nothing_is_written_anywhere(self) -> None:
        work = self.root / "work"
        work.mkdir()
        (self.inputs / "bad.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        before = self.listing()
        old = os.getcwd()
        os.chdir(work)
        self.addCleanup(os.chdir, old)
        cases = (
            lambda: self.compare(),
            lambda: self.compare(self.cfg(out_bytes=3)),
            lambda: self.compare(first=self.inputs / "bad.png"),
            lambda: self.compare(ffmpeg=False),
            lambda: self.compare(header=AUDIO_ONLY),
        )
        with mock.patch.dict(os.environ, {"TEMP": str(work), "TMP": str(work), "TMPDIR": str(work)}):
            for number, case in enumerate(cases):
                with self.subTest(case=number):
                    case()
                    self.assertEqual(self.listing(), before)

    def test_the_decoder_library_gets_bytes_only_and_is_loaded_only_for_compare(self) -> None:
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        where = {id(node): function.name for function in ast.walk(tree) if isinstance(function, ast.FunctionDef)
                 for node in ast.walk(function)}
        imports = [where.get(id(node)) for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module == "PIL"]
        self.assertEqual(imports, ["read_reference"])
        opened = [ast.unparse(node.args[0]) for node in ast.walk(tree) if isinstance(node, ast.Call)
                  and isinstance(node.func, ast.Attribute) and node.func.attr == "open"
                  and ast.unparse(node.func.value) in ("Image", "image_module")]
        self.assertEqual(opened, ["BytesIO(data)"])

    def test_the_lists_are_closed_and_the_design_numbers_are_used(self) -> None:
        self.assertEqual(len(mod.COMPARE_LIMITS), len(set(mod.COMPARE_LIMITS)))
        self.assertEqual(mod.COMPARE_ITEMS, ("compare.duration", "compare.first", "compare.last"))
        self.assertEqual((mod.COMPARE_WIDTH, mod.COMPARE_HEIGHT, mod.MEASURE_WIDTH, mod.MEASURE_HEIGHT), (256, 144, 128, 72))
        self.assertEqual(mod.COMPARE_FRAME_BYTES, 110592)
        self.assertEqual((mod.COMPARE_OFFSETS, mod.COMPARE_END_MARGIN, mod.CHANGED_ABOVE), ((0.0, 0.5, 1.0, 1.5, 2.0), 0.2, 40))
        self.assertEqual((mod.ASPECT_TOLERANCE_PERCENT, mod.MAX_REFERENCE_BYTES, mod.MAX_REFERENCE_PIXELS),
                         (2, 52428800, 40000000))


@unittest.skipUnless(os.environ.get("RENDERBOSS_FFMPEG"), "RENDERBOSS_FFMPEG does not name a real ffmpeg: real-program tests skipped")
class RealFfmpegCompareTests(unittest.TestCase):
    """Only with a real ffmpeg (named by RENDERBOSS_FFMPEG; nothing is downloaded or installed). Video and pictures made
    here: 720x480 with 8:9 pixels (a 4:3 picture on screen), 3 seconds red and 3 seconds blue."""

    def setUp(self) -> None:
        self.program = os.environ["RENDERBOSS_FFMPEG"]
        self._tmp = tempfile.TemporaryDirectory(prefix="avcompare-")
        self.addCleanup(self._tmp.cleanup)
        self.folder = Path(self._tmp.name).resolve() / "한글 폴더"
        self.folder.mkdir()
        self.red = picture(self.folder / "처음.png", (254, 0, 0), (400, 300))
        self.blue = picture(self.folder / "끝.png", (0, 0, 254), (400, 300))

    def ffmpeg(self, *words: str) -> None:
        done = subprocess.run([self.program, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *words],
                              capture_output=True, check=False, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr[-300:])

    def make(self, name: str, shape: str = ",setsar=8/9", codec: str = "mpeg4") -> Path:
        path = self.folder / name
        self.ffmpeg("-f", "lavfi", "-i", "color=c=red:s=720x480:r=10:d=3", "-f", "lavfi", "-i", "color=c=blue:s=720x480:r=10:d=3",
                    "-filter_complex", f"[0:v][1:v]concat=n=2:v=1:a=0{shape}", "-c:v", codec, "-pix_fmt", "yuv420p", str(path))
        return path

    def compare(self, path: Path, first: Path | None = None, last: Path | None = None) -> tuple[int, dict]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = mod.main(["compare", "--input", str(path), "--first", str(first or self.red),
                             "--last", str(last or self.blue), "--ffmpeg", self.program])
        self.assertNotIn("한글 폴더", out.getvalue())
        return code, json.loads(out.getvalue())

    def aspects(self, answer: dict) -> set[tuple[int, int] | None]:
        return {None if entry["display_aspect"] is None else tuple(entry["display_aspect"])
                for side in ("first", "last") for entry in answer["numbers"]["compare"][side]["samples"]}

    def largest(self, answer: dict, side: str) -> float:
        return answer["numbers"]["compare"][side]["mean_abs_diff_rgb"]["max"]

    def test_the_two_lines_and_the_picture_are_collected_and_the_colours_match(self) -> None:
        video = self.make("영상.mp4")
        code, answer = self.compare(video)
        self.assertEqual((code, answer["numbers"]["causes"]), (0, []), answer)
        self.assertEqual(self.aspects(answer), {(4, 3)})
        for side in ("first", "last"):
            self.assertEqual(answer["numbers"]["compare"][side]["compared_count"], 5)
            self.assertLess(self.largest(answer, side), 8.0)
        code, answer = self.compare(video, self.blue, self.red)
        self.assertEqual(code, 0)
        self.assertGreater(answer["numbers"]["compare"]["first"]["mean_abs_diff_rgb"]["min"], 150.0)

    def test_a_shape_note_of_the_container_is_followed(self) -> None:
        video = self.folder / "덮어씀.mp4"
        self.ffmpeg("-i", str(self.make("원본.mp4")), "-c", "copy", "-aspect", "16:9", str(video))
        code, answer = self.compare(video)
        self.assertEqual((code, answer["numbers"]["causes"], self.aspects(answer)),
                         (3, ["reference_aspect_mismatch"], {(16, 9)}))

    def test_only_the_turn_of_the_compared_stream_counts(self) -> None:
        source = str(self.make("원본.mp4"))
        for first, second, expected in (("0", "45", 0), ("45", "0", 3), ("0", "90", 0), ("90", "45", 3)):
            with self.subTest(first=first, second=second):
                video = self.folder / f"두줄기{first}-{second}.mp4"
                self.ffmpeg("-display_rotation", first, "-i", source, "-display_rotation", second, "-i", source,
                            "-map", "0:v", "-map", "1:v", "-c", "copy", str(video))
                code, answer = self.compare(video)
                cause = [] if expected == 0 else ["reference_aspect_mismatch" if first == "90" else "video_rotation_unsupported"]
                self.assertEqual((code, answer["numbers"]["causes"]), (expected, cause), answer)

    def test_turned_videos(self) -> None:
        source = self.make("원본.mp4")
        for angle in ("90", "45"):
            with self.subTest(angle=angle):
                video = self.folder / f"돌림{angle}.mp4"
                self.ffmpeg("-display_rotation", angle, "-i", str(source), "-c", "copy", str(video))
                code, answer = self.compare(video)
                if angle == "45":
                    self.assertEqual((code, answer["numbers"]["causes"]), (3, ["video_rotation_unsupported"]))
                    continue
                self.assertEqual((code, self.aspects(answer)), (3, {(3, 4)}))
                tall = picture(self.folder / "세로.png", (254, 0, 0), (300, 400))
                code, answer = self.compare(video, tall, tall)
                self.assertEqual(code, 0)
                self.assertLess(self.largest(answer, "first"), 8.0)

    def test_an_unspecified_pixel_shape(self) -> None:
        video = self.make("모름.mkv", ",setsar=0", codec="rawvideo")  # mpeg4 would write 1:1 into the file
        wide = picture(self.folder / "넓게.png", (254, 0, 0), (600, 400))
        code, answer = self.compare(video, wide, wide)
        self.assertEqual((code, self.aspects(answer)), (0, {(3, 2)}), answer)
        self.assertIn("sample_aspect_unspecified_assumed_square", answer["limits"])

    def test_a_video_stream_that_starts_late_shows_the_actual_time(self) -> None:
        video = self.folder / "늦음.mkv"
        self.ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=8", "-itsoffset", "2", "-i", str(self.make("원본.mp4")),
                    "-map", "1:v", "-map", "0:a", "-c:v", "copy", "-c:a", "aac", str(video))
        code, answer = self.compare(video)
        self.assertEqual(code, 0, answer)
        first = answer["numbers"]["compare"]["first"]
        self.assertAlmostEqual(first["samples"][0]["actual_seconds"], 2.0, delta=0.15)
        self.assertEqual(first["samples"][0]["requested_seconds"], 0.0)
        self.assertLess(first["distinct_frame_count"], first["compared_count"])
        self.assertIn("actual_time_differs_from_requested", answer["limits"])


if __name__ == "__main__":
    unittest.main()
