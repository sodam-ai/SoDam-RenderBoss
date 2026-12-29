"""Tests of scripts/av_check.py, command `duration` and the ffmpeg wrapper (the same file runs in all three editions).

Two groups. (a) The checks of paths before anything runs: colon, link, network drive, device name, the work folder,
the first bytes of a file. (b) The wrapper that runs a program: a FAKE ffmpeg (a Python program started in place of
the real one; it records what it was given and does what the test tells it: print a header, hang, flood both streams)
and, only when the variable RENDERBOSS_FFMPEG names a real ffmpeg, the real one (skipped otherwise: the skips are counted).

ffmpeg is a program the person who runs this names and trusts: these tests show that mistakes and planted files are
caught, not that a harmful ffmpeg is stopped.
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
import threading
import time
import unittest
from pathlib import Path
from unittest import mock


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
FORBIDDEN_WORDS, make_wav, mod, run, words_of = _av.FORBIDDEN_WORDS, _av.make_wav, _av.mod, _av.run, _av.words_of

NT = os.name == "nt"
EXE = mod.FFMPEG_FILE_NAME
MP4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2" + b"\x00" * 64
MKV = b"\x1a\x45\xdf\xa3" + b"\x00" * 64
HEADER = (
    "Input #0, mov,mp4,m4a,3gp,3g2,mj2, from 'file:INPUTPATH':\n"
    "  Metadata:\n"
    "    major_brand     : isom\n"
    "  Duration: 00:01:40.50, start: 0.000000, bitrate: 1000 kb/s\n"
    "  Stream #0:0[0x1](und): Video: h264 (High), yuv420p, 1920x1080, 900 kb/s\n"
    "  Stream #0:1[0x2](und): Audio: aac (LC), 48000 Hz, stereo, fltp, 128 kb/s\n"
    "At least one output file must be specified\n")

PRELUDE = r'''
import json, os, sys, threading, time
HEADER = %(header)r
ARGS = sys.argv[1:]
with open(%(log)r, "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"args": ARGS, "pid": os.getpid(), "env": sorted(os.environ)}) + "\n")
if ARGS == ["-version"]:
    sys.stdout.write(%(version)r)
    sys.exit(0)
'''
SHOW_HEADER = "sys.stderr.write(HEADER.replace('INPUTPATH', ARGS[-1])); sys.stderr.flush(); sys.exit(1)\n"


class Fake(unittest.TestCase):
    """A folder with a fake ffmpeg program and an input folder; the real Popen starts a Python program instead."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="avff-")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()
        self.inputs = self.root / "in"
        self.bin = self.root / "bin"
        self.inputs.mkdir()
        self.bin.mkdir()
        self.exe = self.bin / EXE
        self.exe.write_bytes(b"")
        self.log = self.root / "fake.log"
        self.calls: list[tuple[list[str], dict]] = []
        self.children: list[subprocess.Popen] = []
        self.real_popen = subprocess.Popen
        self.media = self.inputs / "clip.mp4"
        self.media.write_bytes(MP4)
        self.addCleanup(self.kill_left)

    def kill_left(self) -> None:
        """Only the children this test itself started (the Popen objects kept in self.children) are ended here."""
        for child in self.children:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=30)

    def fake(self, body: str = SHOW_HEADER, header: str = HEADER, version: str = "ffmpeg version 7.0-fake\nbuilt\n"):
        code = PRELUDE % {"header": header, "log": str(self.log), "version": version} + body
        real = self.real_popen

        def start(command, **options):
            self.calls.append((list(command), options))
            child = real([sys.executable, "-c", code, *command[1:]], **options)
            self.children.append(child)
            return child

        patcher = mock.patch.object(mod.subprocess, "Popen", side_effect=start)
        patcher.start()
        self.addCleanup(patcher.stop)

    def go(self, media=None, ffmpeg=None, extra: tuple[str, ...] = ()) -> tuple[int, dict]:
        words = ["duration", "--input", str(media or self.media)]
        if ffmpeg is not False:
            words += ["--ffmpeg", str(ffmpeg or self.exe)]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = mod.main([*words, *extra])
        self.assertEqual(err.getvalue(), "")
        return code, json.loads(out.getvalue())

    def logged(self) -> list[dict]:
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def assert_refused(self, answer: dict, cause: str) -> None:
        self.assertEqual(answer, {"schema": 1, "tool": "av_check", "command": "duration", "error": "input_rejected",
                                  "cause": cause})
        self.assertIn(cause, mod.REFUSALS)

    def assert_no_child_left(self) -> None:
        self.assertTrue(self.children, "no child was started")
        for child in self.children:
            self.assertIsNotNone(child.poll(), "a child process is still running")


class DurationWithFakeProgramTests(Fake):

    def test_the_length_is_read_from_the_header_and_nothing_else_is_said(self) -> None:
        self.fake()
        code, answer = self.go()
        self.assertEqual(code, 0)
        self.assertEqual(answer["numbers"]["duration"], {"seconds": 100.5, "has_video_stream": True, "has_audio_stream": True})
        self.assertEqual(answer["numbers"]["causes"], [])
        self.assertEqual(answer["inputs"], [{"id": 1, "role": "media", "name": "clip.mp4", "bytes": len(MP4)}])
        self.assertIs(answer["human_review_required"], True)
        self.assertEqual(answer["unseen_report"]["unseen_total"], 2)
        self.assertEqual(answer["unseen_report"]["contradictions_total"], 0)
        self.assertFalse(words_of(answer) & FORBIDDEN_WORDS)
        self.assertTrue({item["reason"] for item in answer["unseen_report"]["unseen_items"]} <= set(mod.REASONS))
        self.assert_no_child_left()

    def test_the_arguments_are_a_fixed_list_in_a_fixed_order_without_a_shell(self) -> None:
        self.fake()
        self.go()
        command, options = self.calls[-1]
        self.assertIs(options["shell"], False)
        self.assertIsInstance(command, list)
        self.assertEqual(command, [str(self.exe), "-nostdin", "-hide_banner", "-loglevel", "info", "-protocol_whitelist", "file",
                                   "-f", "mov", "-enable_drefs", "0", "-use_absolute_path", "0", "-i", "file:" + str(self.media)])
        self.assertEqual(self.calls[0][0], [str(self.exe), "-version"])

    def test_the_format_is_given_before_the_input(self) -> None:
        self.fake()
        self.go()
        command = self.calls[-1][0]
        self.assertIn("-f", command)
        self.assertLess(command.index("-f"), command.index("-i"))
        self.assertEqual(command[command.index("-f") + 1], "mov")

    def test_only_the_file_protocol_may_be_read_and_pipe_is_not_one_of_them(self) -> None:
        self.fake()
        self.go()
        command = self.calls[-1][0]
        self.assertIn("-protocol_whitelist", command)
        self.assertLess(command.index("-protocol_whitelist"), command.index("-i"))
        self.assertEqual(command[command.index("-protocol_whitelist") + 1], "file")
        self.assertFalse([word for word in command if "pipe" in word])

    def test_a_movie_may_not_point_to_other_files(self) -> None:
        self.fake()
        self.go()
        command = self.calls[-1][0]
        for option in ("-enable_drefs", "-use_absolute_path"):
            self.assertIn(option, command)
            self.assertLess(command.index(option), command.index("-i"))
            self.assertEqual(command[command.index(option) + 1], "0")
        self.assertNotIn("-ignore_editlist", command)

    def test_other_kinds_get_their_own_format_and_no_movie_options(self) -> None:
        for name, body, kind in (("a.mkv", MKV, "matroska"), ("b.webm", MKV, "matroska"),
                                 ("c.avi", b"RIFF\x00\x00\x00\x00AVI LIST", "avi"), ("d.wav", b"RIFF\x00\x00\x00\x00WAVEfmt ", "wav"),
                                 ("e.mp3", b"ID3\x04\x00\x00", "mp3"), ("f.aac", b"\xff\xf1\x50\x80", "aac"),
                                 ("g.flac", b"fLaC\x00\x00", "flac"), ("h.m4a", MP4, "mov"), ("i.mov", MP4, "mov"), ("j.m4v", MP4, "mov")):
            with self.subTest(name=name):
                path = self.inputs / name
                path.write_bytes(body)
                self.calls.clear()
                self.fake()
                code, _ = self.go(path)
                self.assertEqual(code, 0)
                command = self.calls[-1][0]
                self.assertEqual(command[command.index("-f") + 1], kind)
                self.assertEqual("-enable_drefs" in command, kind == "mov")

    def test_exit_code_1_with_a_header_is_normal_and_other_codes_are_not(self) -> None:
        for code_value, expected in ((0, 0), (1, 0), (2, 3), (7, 3), (255, 3)):
            with self.subTest(code=code_value):
                self.fake("sys.stderr.write(HEADER); sys.exit(" + str(code_value) + ")\n")
                code, answer = self.go()
                self.assertEqual(code, expected)
                if expected:
                    self.assertEqual(answer["numbers"]["causes"], ["ffmpeg_not_runnable"])
                    self.assertIsNone(answer["numbers"]["duration"]["seconds"])
                mock.patch.stopall()

    def test_a_crash_with_no_output_is_one_closed_cause(self) -> None:
        self.fake("os._exit(3)\n")
        code, answer = self.go()
        self.assertEqual((code, answer["numbers"]["causes"]), (3, ["ffmpeg_not_runnable"]))
        self.assertEqual(answer["unseen_report"]["unseen_items"][0]["reason"], "tool_unavailable")

    def test_only_a_real_duration_line_counts(self) -> None:
        plain = "Input #0, mov,mp4, from 'file:X':\n"
        stream = "  Stream #0:0[0x1](und): Video: h264, yuv420p, 1920x1080\n"
        cases = {
            "missing": (plain + stream, None),
            "not_available": (plain + "  Duration: N/A, bitrate: N/A\n" + stream, None),
            "twice": (plain + "  Duration: 00:00:10.00, start: 0.000000, bitrate: 1 kb/s\n"
                      "  Duration: 00:00:99.00, start: 0.000000, bitrate: 1 kb/s\n" + stream, None),
            "fake_in_a_comment": (plain + "    comment         : Duration: 00:59:00.00, start: 0.000000, bitrate: 1 kb/s\n"
                                  "  Duration: 00:00:10.00, start: 0.000000, bitrate: 1 kb/s\n" + stream, 10.0),
            "only_a_fake_in_a_comment": (plain + "    comment         : Duration: 00:59:00.00, start: 0.000000, bitrate: 1 kb/s\n"
                                         + stream, None),
            "before_the_input_line": ("  Duration: 00:00:10.00, start: 0.000000, bitrate: 1 kb/s\n" + plain + stream, None),
            "text_around": (plain + "  Duration: 00:00:10.00, start: 0.000000, bitrate: 1 kb/s extra\n" + stream, None),
            "minutes_out_of_range": (plain + "  Duration: 00:75:10.00, start: 0.000000, bitrate: 1 kb/s\n" + stream, None),
            "zero": (plain + "  Duration: 00:00:00.00, start: 0.000000, bitrate: 1 kb/s\n" + stream, None),
            "absurd": (plain + "  Duration: 99999:00:00.00, start: 0.000000, bitrate: 1 kb/s\n" + stream, None),
            "long_line": (plain + "  Duration: " + "9" * 20000 + "\n" + stream, None),
            "not_available_then_a_formal_line_in_the_header": (plain + "  Duration: N/A, bitrate: N/A\n"
                                                              "  Duration: 00:59:00.00, start: 0.000000, bitrate: 1 kb/s\n" + stream, None),
            "not_available_then_a_formal_line_in_the_log": (plain + "  Duration: N/A, bitrate: N/A\n" + stream +
                                                           "Output #0, null, to 'x':\n"
                                                           "  Duration: 00:59:00.00, start: 0.000000, bitrate: 1 kb/s\n", None),
            "a_formal_line_after_the_summary_is_not_taken": (plain + stream + "Output #0, null, to 'x':\n"
                                                             "  Duration: 00:59:00.00, start: 0.000000, bitrate: 1 kb/s\n", None),
            "wav_style_without_start": (plain + "  Duration: 00:00:05.00, bitrate: 128 kb/s\n" + stream, 5.0),
            "normal": (plain + "  Duration: 01:02:03.04, start: 0.000000, bitrate: N/A\n" + stream, 3723.04),
        }
        for name, (text, seconds) in cases.items():
            with self.subTest(case=name):
                self.calls.clear()
                self.fake("sys.stderr.write(HEADER); sys.exit(1)\n", header=text)
                code, answer = self.go()
                if seconds is None:
                    self.assertEqual((code, answer["numbers"]["causes"]), (3, ["duration_unknown"]))
                else:
                    self.assertEqual((code, answer["numbers"]["duration"]["seconds"]), (0, seconds))
                mock.patch.stopall()

    def test_a_file_without_a_video_stream_is_told_so(self) -> None:
        text = ("Input #0, mp3, from 'file:X':\n  Duration: 00:00:05.00, start: 0.025057, bitrate: 128 kb/s\n"
                "  Stream #0:0: Audio: mp3, 44100 Hz, stereo, fltp, 128 kb/s\n"
                "  Stream #0:1: Video: mjpeg, yuvj420p, 300x300 (attached pic)\n")
        self.fake("sys.stderr.write(HEADER); sys.exit(1)\n", header=text)
        code, answer = self.go()
        self.assertEqual(code, 0)
        self.assertEqual(answer["numbers"]["duration"], {"seconds": 5.0, "has_video_stream": False, "has_audio_stream": True})
        self.assertEqual([item["what"] for item in answer["unseen_report"]["unseen_items"]], ["audio", "audio"])

    def test_a_file_with_a_length_and_no_stream_is_not_called_audio(self) -> None:
        text = "Input #0, wav, from 'file:X':\n  Duration: 00:00:05.00, bitrate: 128 kb/s\n"
        self.fake("sys.stderr.write(HEADER); sys.exit(1)\n", header=text)
        code, answer = self.go()
        self.assertEqual(code, 0)
        self.assertEqual(answer["numbers"]["duration"]["seconds"], 5.0)
        self.assertEqual(answer["numbers"]["causes"], ["video_no_stream"])
        self.assertEqual([(item["what"], item["reason"]) for item in answer["unseen_report"]["unseen_items"]],
                         [("other", "measured_only"), ("other", "unknown_value")])

    def test_an_interrupt_while_waiting_ends_the_child_and_leaves_no_thread(self) -> None:
        self.fake("time.sleep(3600)\n")
        before = {thread.ident for thread in threading.enumerate()}
        real_wait = mod.threading.Event.wait
        count = {"n": 0}

        def interrupted(event, timeout=None):
            if len(self.calls) >= 2:  # the second program is the one that waits: the interrupt comes while it runs
                count["n"] += 1
                if count["n"] > 3:
                    raise KeyboardInterrupt
            return real_wait(event, timeout)

        fired = threading.Event()

        def watchdog() -> None:  # a program that does not clean up would wait for ever: the test ends its own children to fail instead
            fired.set()
            for child in list(self.children):
                if child.poll() is None:
                    child.kill()

        timer = threading.Timer(20, watchdog)
        timer.start()
        try:
            with mock.patch.object(mod.threading.Event, "wait", interrupted):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    code = mod.main(["duration", "--input", str(self.media), "--ffmpeg", str(self.exe)])
        finally:
            timer.cancel()
        self.assertFalse(fired.is_set(), "the program did not end its child by itself")
        self.assertEqual((code, json.loads(out.getvalue())["cause"]), (2, "interrupted"))
        self.assert_no_child_left()
        time.sleep(0.2)
        self.assertEqual({thread.ident for thread in threading.enumerate()} - before, set())

    def test_both_streams_flooding_at_once_does_not_block(self) -> None:
        body = (
            "def flood(stream):\n"
            "    for _ in range(16):\n"
            "        stream.write(b'x' * 65536); stream.flush()\n"
            "sys.stderr.write(HEADER); sys.stderr.flush()\n"
            "workers = [threading.Thread(target=flood, args=(sys.stdout.buffer,)), threading.Thread(target=flood, args=(sys.stderr.buffer,))]\n"
            "[w.start() for w in workers]; [w.join() for w in workers]\n"
            "sys.exit(1)\n")
        self.fake(body)
        started = time.monotonic()
        code, answer = self.go()
        self.assertLess(time.monotonic() - started, 30)
        self.assertEqual((code, answer["numbers"]["duration"]["seconds"]), (0, 100.5))  # the header came first, 64 KiB were kept
        self.assert_no_child_left()

    def test_a_stream_that_never_stops_is_cut_at_the_limit_and_the_child_is_ended(self) -> None:
        self.fake("while True:\n    sys.stdout.buffer.write(b'x' * 65536); sys.stdout.buffer.flush()\n")
        with mock.patch.object(mod, "FFMPEG_STDOUT_LIMIT", 1024 * 1024), mock.patch.object(mod, "FFMPEG_TIMEOUT_SECONDS", 20):
            started = time.monotonic()
            code, answer = self.go()
        self.assertLess(time.monotonic() - started, 15)
        self.assertEqual((code, answer["numbers"]["causes"]), (3, ["ffmpeg_output_too_large"]))
        self.assert_no_child_left()

    def test_the_limit_is_kept_in_memory_too(self) -> None:
        self.fake("sys.stdout.buffer.write(b'x' * 300000); sys.stdout.buffer.flush(); time.sleep(30)\n")
        with mock.patch.object(mod, "FFMPEG_TIMEOUT_SECONDS", 20):
            done = mod.run_limited([str(self.exe), "-f"], 20, 100000, 0)
        self.assertEqual(done["state"], "too_large")
        self.assertLessEqual(len(done["out"]), 100000)
        self.assert_no_child_left()

    def test_a_program_that_prints_nothing_and_waits_is_ended_by_the_time_limit(self) -> None:
        self.fake("time.sleep(3600)\n")
        with mock.patch.object(mod, "FFMPEG_TIMEOUT_SECONDS", 1):
            started = time.monotonic()
            code, answer = self.go()
        self.assertLess(time.monotonic() - started, 20)
        self.assertEqual((code, answer["numbers"]["causes"]), (3, ["ffmpeg_timeout"]))
        self.assertEqual(answer["unseen_report"]["unseen_items"][0]["reason"], "video_not_played")
        self.assert_no_child_left()

    def test_a_program_that_does_not_say_ffmpeg_is_not_asked_for_the_length(self) -> None:
        # a typing-mistake guard only: a program that lies about its first line would pass (ffmpeg is trusted by the user)
        self.fake(version="something else\n")
        code, answer = self.go()
        self.assertEqual((code, answer["numbers"]["causes"]), (3, ["ffmpeg_not_runnable"]))
        self.assertEqual(len(self.calls), 1)

    def test_a_program_that_waits_for_the_version_is_ended_too(self) -> None:
        self.fake(version="")
        code = "import sys, time\nif sys.argv[1:] == ['-version']:\n    time.sleep(3600)\n"
        real = self.real_popen
        patcher = mock.patch.object(mod.subprocess, "Popen", side_effect=lambda command, **o: real([sys.executable, "-c", code, *command[1:]], **o))
        mock.patch.stopall()
        patcher.start()
        self.addCleanup(patcher.stop)
        with mock.patch.object(mod, "FFMPEG_VERSION_TIMEOUT_SECONDS", 1):
            started = time.monotonic()
            code_value, answer = self.go()
        self.assertLess(time.monotonic() - started, 20)
        self.assertEqual((code_value, answer["numbers"]["causes"]), (3, ["ffmpeg_not_runnable"]))

    def test_the_answer_holds_no_path_error_text_or_variable(self) -> None:
        secret = "SECRETWORD " + ("C:" + "\\Users\\victim\\x" if NT else "/home/victim/x")
        text = HEADER.replace("INPUTPATH", str(self.media)) + "Error: " + secret + " " + str(self.bin) + "\n"
        self.fake("sys.stderr.write(HEADER); sys.exit(1)\n", header=text)
        with mock.patch.dict(os.environ, {"RENDERBOSS_FFMPEG": str(self.exe), "AVFF_SECRET": "TOPSECRETVALUE"}):
            code, answer = self.go(ffmpeg=False)
        self.assertEqual(code, 0)
        shown = json.dumps(answer)
        for forbidden in (str(self.root), self.root.name, "SECRETWORD", "victim", "TOPSECRETVALUE", str(self.bin), "Error"):
            self.assertNotIn(forbidden, shown)
        self.assertTrue(shown.isascii())

    def test_the_child_gets_a_small_environment(self) -> None:
        self.fake()
        with mock.patch.dict(os.environ, {"AVFF_SECRET": "TOPSECRETVALUE", "GEMINI_API_KEY": "x", "ANYTHING_ELSE": "y"}):
            self.go()
        seen = {name for entry in self.logged() for name in entry["env"]}
        self.assertFalse(seen & {"AVFF_SECRET", "GEMINI_API_KEY", "ANYTHING_ELSE", "RENDERBOSS_FFMPEG"})

    def test_ffmpeg_not_given_is_a_measured_nothing_not_a_refusal(self) -> None:
        self.fake()
        with mock.patch.dict(os.environ):
            os.environ.pop("RENDERBOSS_FFMPEG", None)
            code, answer = self.go(ffmpeg=False)
        self.assertEqual((code, answer["numbers"]["causes"]), (3, ["ffmpeg_not_given"]))
        self.assertEqual(answer["unseen_report"]["unseen_items"], [{"id": 1, "what": "video", "reason": "tool_unavailable",
                                                                    "how": "not_checked"}])
        self.assertEqual(self.calls, [])

    def test_the_variable_is_used_and_the_option_wins(self) -> None:
        other = self.root / "other"
        other.mkdir()
        (other / EXE).write_bytes(b"")
        self.fake()
        with mock.patch.dict(os.environ, {"RENDERBOSS_FFMPEG": str(other / EXE)}):
            self.go(ffmpeg=False)
            self.assertEqual(self.calls[0][0][0], str(other / EXE))
            self.calls.clear()
            self.go(ffmpeg=self.exe)
            self.assertEqual(self.calls[0][0][0], str(self.exe))

    def test_nothing_is_written_and_the_input_is_unchanged(self) -> None:
        def listing() -> list[tuple[str, int]]:
            return sorted((str(path.relative_to(self.root)), path.stat().st_size) for path in self.root.rglob("*") if path != self.log)

        before = listing()
        data = self.media.read_bytes()
        self.fake()
        self.go()
        self.go(self.inputs / "missing.mp4")
        self.assertEqual(listing(), before)
        self.assertEqual(self.media.read_bytes(), data)

    def test_the_program_text_has_no_call_that_writes(self) -> None:
        source = mod.__spec__.loader.get_source(mod.__spec__.name)
        for word in ('"w"', '"wb"', '"a"', '"x"', "write_text", "write_bytes", "os.makedirs", "os.mkdir", "shutil", "os.remove",
                     "os.rename", "os.replace", "unlink("):
            self.assertNotIn(word, source.replace("sys.stdout.write", ""))


class PathChecksBeforeAnythingRunsTests(Fake):
    """(a) Nothing is started when a check fails: the fake program is never called."""

    def refuse(self, media, ffmpeg, cause: str) -> None:
        self.fake()
        code, answer = self.go(media, ffmpeg)
        self.assertEqual(code, 2)
        self.assert_refused(answer, cause)
        self.assertEqual(self.calls, [])
        mock.patch.stopall()

    def test_a_colon_is_allowed_only_after_the_drive_letter(self) -> None:
        sep = "\\" if NT else "/"
        cases = [(str(self.media) + ":stream", "path_colon_rejected"), (str(self.inputs) + sep + "a:b" + sep + "c.mp4", "path_colon_rejected"),
                 ("a:b" + sep + "c.mp4", "path_colon_rejected"), (str(self.media) + "::$DATA", "path_colon_rejected")]
        if NT:
            cases += [("C:a.mp4", "path_colon_rejected"), ("\\\\?\\C:\\x\\a.mp4", "path_chars"), ("\\\\.\\C:\\x\\a.mp4", "unc_rejected"),
                      ("C::\\a.mp4", "path_colon_rejected"), ("C:", "path_colon_rejected")]
        for text, cause in cases:
            with self.subTest(text=text[-25:]):
                self.refuse(text, None, cause)
                self.refuse(None, text, cause)

    def test_the_colon_rule_also_holds_for_the_pace_paths(self) -> None:
        wav = self.inputs / "v.wav"
        make_wav(wav, [(100, 0.5)])
        script = self.inputs / "s.txt"
        script.write_text("가" * 100, encoding="utf-8")
        for text in (str(wav) + ":x", "C:v.wav" if NT else "v:w.wav"):
            with self.subTest(text=text[-12:]):
                code, answer, _ = run(text, script)
                self.assertEqual((code, answer["cause"]), (2, "path_colon_rejected"))
        code, answer, _ = run(wav, script)
        self.assertEqual(code, 0)

    @unittest.skipUnless(NT, "the drive letter form is a Windows form")
    def test_a_normal_drive_path_passes_the_colon_rule(self) -> None:
        drive, parts = mod.split_absolute(str(self.media))
        self.assertEqual(drive, self.media.drive)
        self.assertEqual(parts[-1], "clip.mp4")
        self.assertEqual(mod.split_absolute("c:/x/y.mp4")[1], ["x", "y.mp4"])

    def test_the_name_of_the_program_must_be_ffmpeg(self) -> None:
        for name in ("ffmpeg2" + Path(EXE).suffix, "notffmpeg" + Path(EXE).suffix, "ffplay" + Path(EXE).suffix):
            with self.subTest(name=name):
                (self.bin / name).write_bytes(b"")
                self.refuse(None, self.bin / name, "ffmpeg_name_rejected")
        if NT:
            (self.bin / "ffmpeg.cmd").write_bytes(b"")
            self.refuse(None, self.bin / "ffmpeg.cmd", "ffmpeg_name_rejected")

    def test_a_missing_program_or_a_folder_is_refused(self) -> None:
        self.refuse(None, self.bin / "nothing" / EXE, "missing_file")
        (self.root / "folder").mkdir()
        (self.root / "folder" / EXE).mkdir()
        self.refuse(None, self.root / "folder" / EXE, "not_regular_file")

    def test_a_device_name_and_a_network_name_are_refused(self) -> None:
        sep = "\\" if NT else "/"
        self.refuse(None, str(self.root) + sep + "com1" + sep + EXE, "device_name")
        self.refuse(str(self.root) + sep + "nul.mp4", None, "device_name")
        self.refuse(None, "\\\\server\\share\\" + EXE, "unc_rejected")
        self.refuse("//server/share/a.mp4", None, "unc_rejected")
        self.refuse(None, str(self.bin) + sep + ".." + sep + "bin" + sep + EXE, "dotdot")
        self.refuse(None, "bin" + sep + EXE, "path_not_absolute")

    def test_a_network_drive_is_refused_for_the_input_and_for_the_program(self) -> None:
        self.fake()
        with mock.patch.object(mod, "is_remote_drive", side_effect=[True]):
            code, answer = self.go()
        self.assertEqual(code, 2)
        self.assert_refused(answer, "remote_drive_rejected")
        with mock.patch.object(mod, "is_remote_drive", side_effect=[False, True]):
            code, answer = self.go()
        self.assertEqual(code, 2)
        self.assert_refused(answer, "remote_drive_rejected")
        self.assertEqual(self.calls, [])

    def junction(self, target: Path, name: str) -> Path:
        link = self.root / name
        try:
            if NT:
                made = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True,
                                      check=False).returncode == 0
            else:
                os.symlink(target, link)
                made = True
        except OSError:
            made = False
        if not made:
            self.skipTest("this system did not allow a link to be made")
        self.addCleanup(subprocess.run, ["cmd", "/c", "rmdir", str(link)] if NT else ["rm", str(link)], capture_output=True, check=False)
        return link

    def test_a_link_to_the_program_folder_or_to_the_input_folder_is_refused(self) -> None:
        self.refuse(None, self.junction(self.bin, "binlink") / EXE, "link_rejected")
        self.refuse(self.junction(self.inputs, "inlink") / "clip.mp4", None, "link_rejected")

    def test_a_program_that_is_a_link_is_refused(self) -> None:
        if not NT:
            os.symlink(self.exe, self.bin / "x")
        elif subprocess.run(["cmd", "/c", "mklink", "/H", str(self.root / "hard"), str(self.exe)], capture_output=True,
                            check=False).returncode != 0:
            self.skipTest("no link")
        self.refuse(None, self.bin / "x" if not NT else self.root / "hard", "ffmpeg_name_rejected")

    def test_a_file_that_only_has_the_name_of_a_video_is_never_given_to_the_program(self) -> None:
        cases = {"list.mp4": b"#EXTM3U\nhttp://example.invalid/x.ts\n", "concat.mp4": b"ffconcat version 1.0\nfile 'x.mp4'\n",
                 "empty.mp4": b"", "one.mp4": b"\x00", "text.mkv": b"hello world, this is text", "mkv_as.mp4": MKV, "mp4_as.mkv": MP4,
                 "mp4_as.wav": MP4, "wav_as.mp3": b"RIFF\x00\x00\x00\x00WAVEfmt ", "short.flac": b"fLa", "mp3_as.aac": b"ID3\x04\x00\x00",
                 "aac_as.mp3": b"\xff\xf1\x50\x80", "riff_as.avi": b"RIFF\x00\x00\x00\x00WAVE", "sdp.mov": b"v=0\r\no=- 0 0 IN IP4 127.0.0.1\r\n"}
        for name, body in cases.items():
            with self.subTest(name=name):
                path = self.inputs / name
                path.write_bytes(body)
                self.refuse(path, None, "format_not_recognized")

    def test_an_extension_that_is_not_listed_is_refused(self) -> None:
        for name in ("clip.txt", "clip.m3u8", "clip.ts", "clip.mp4.bak", "clip", "clip.exe"):
            with self.subTest(name=name):
                path = self.inputs / name
                path.write_bytes(MP4)
                self.refuse(path, None, "extension_not_allowed")

    def test_the_input_is_checked_before_the_program(self) -> None:
        self.refuse(self.inputs / "missing.mp4", self.bin / "nothing.exe", "missing_file")
        self.refuse(self.media, self.bin / "nothing" / EXE, "missing_file")

    def test_the_input_size_limit(self) -> None:
        self.fake()
        with mock.patch.object(mod, "MAX_MEDIA_BYTES", 10):
            code, answer = self.go()
        self.assertEqual(code, 2)
        self.assert_refused(answer, "over_size_limit")


class WorkFolderTests(Fake):
    """The program must not stand in the folder we work in, the folder of the input, or below them."""

    def moved_in(self, folder: Path) -> Path:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / EXE).write_bytes(b"")
        return folder / EXE

    def test_a_program_in_the_folder_of_the_input_or_below_it_is_refused(self) -> None:
        for folder in (self.inputs, self.inputs / "deep" / "deeper"):
            with self.subTest(folder=folder.name):
                self.fake()
                code, answer = self.go(ffmpeg=self.moved_in(folder))
                self.assertEqual(code, 2)
                self.assert_refused(answer, "ffmpeg_path_in_work_area")
                self.assertEqual(self.calls, [])
                mock.patch.stopall()

    def test_a_program_in_the_current_folder_or_below_it_is_refused(self) -> None:
        here = Path.cwd()
        self.addCleanup(os.chdir, here)
        os.chdir(self.bin)
        for exe in (self.exe, self.moved_in(self.bin / "sub")):
            with self.subTest(exe=str(exe.parent.name)):
                self.fake()
                code, answer = self.go(ffmpeg=exe)
                self.assertEqual(code, 2)
                self.assert_refused(answer, "ffmpeg_path_in_work_area")
                self.assertEqual(self.calls, [])
                mock.patch.stopall()

    def test_the_variable_gets_the_same_check(self) -> None:
        self.fake()
        with mock.patch.dict(os.environ, {"RENDERBOSS_FFMPEG": str(self.moved_in(self.inputs))}):
            code, answer = self.go(ffmpeg=False)
        self.assertEqual(code, 2)
        self.assert_refused(answer, "ffmpeg_path_in_work_area")

    def test_a_sibling_folder_with_the_same_beginning_is_not_inside(self) -> None:
        first = self.root / "b"
        first.mkdir()
        media = first / "clip.mp4"
        media.write_bytes(MP4)
        sibling = self.moved_in(self.root / "bc")
        self.fake()
        code, answer = self.go(media, sibling)
        self.assertEqual(code, 0)
        self.assertEqual(answer["numbers"]["duration"]["seconds"], 100.5)
        self.assertTrue(mod.ffmpeg_in_area(str(first / EXE), str(first)))
        self.assertFalse(mod.ffmpeg_in_area(str(self.root / "bc" / EXE), str(first)))
        self.assertFalse(mod.ffmpeg_in_area(str(self.root / "b2" / "x" / EXE), str(first)))
        self.assertTrue(mod.ffmpeg_in_area(str(first / "x" / "y" / EXE), str(first)))

    @unittest.skipUnless(NT, "the case of letters matters only on Windows")
    def test_letters_in_another_case_are_the_same_folder(self) -> None:
        first = self.root / "b"
        exe = self.moved_in(first)
        media = first / "clip.mp4"
        media.write_bytes(MP4)
        self.fake()
        code, answer = self.go(media, str(exe).upper())
        self.assertEqual(code, 2)
        self.assert_refused(answer, "ffmpeg_path_in_work_area")
        self.assertTrue(mod.ffmpeg_in_area(str(exe).lower(), str(first).upper()))

    def test_when_the_work_folder_is_a_drive_root_only_a_program_right_in_it_counts(self) -> None:
        drive = os.path.splitdrive(str(self.root))[0]
        root = drive + os.sep
        self.assertTrue(mod.ffmpeg_in_area(root + EXE, root, True))
        self.assertFalse(mod.ffmpeg_in_area(os.path.join(root, "tools", EXE), root, True))
        self.assertFalse(mod.ffmpeg_in_area(str(self.exe), root, True))
        here = Path.cwd()
        self.addCleanup(os.chdir, here)
        os.chdir(root)
        self.fake()
        code, answer = self.go()  # the program stands deep below the root, the input too: accepted
        self.assertEqual(code, 0)
        self.assertEqual(answer["numbers"]["duration"]["seconds"], 100.5)

    def test_the_root_exception_is_for_the_current_folder_only_not_for_the_folder_of_the_input(self) -> None:
        drive = os.path.splitdrive(str(self.root))[0]
        root = drive + os.sep
        # the input stands right in a drive root: a program below that root is inside the folder of the input
        self.assertTrue(mod.ffmpeg_in_area(str(self.exe), root))
        self.assertTrue(mod.ffmpeg_in_area(os.path.join(root, "tools", EXE), root))
        with self.assertRaises(mod.Refusal) as caught:
            mod.check_ffmpeg(str(self.exe), str(self.inputs), root)
        self.assertEqual(caught.exception.cause, "ffmpeg_path_in_work_area")
        # the current folder is a root: the exception holds there (a program deep below it is accepted)
        self.assertEqual(mod.check_ffmpeg(str(self.exe), root, str(self.inputs / "other")), str(self.exe))
        # and the same program, current folder elsewhere, input elsewhere: accepted
        self.assertEqual(mod.check_ffmpeg(str(self.exe), str(self.inputs), str(self.inputs)), str(self.exe))


class PieceTests(unittest.TestCase):

    def test_first_bytes_and_extension_must_agree(self) -> None:
        good = {".mp4": b"\x00\x00\x00\x18ftypisom", ".mov": b"\x00\x00\x00\x08wide", ".m4a": b"\x00\x00\x00\x08moov", ".m4v": b"\x00\x00\x00\x08mdat",
                ".mkv": MKV, ".webm": MKV, ".avi": b"RIFF\x01\x02\x03\x04AVI LIST", ".wav": b"RIFF\x01\x02\x03\x04WAVEfmt ",
                ".mp3": b"\xff\xfb\x90\x00", ".aac": b"\xff\xf9\x50\x80", ".flac": b"fLaC\x00"}
        for extension, head in good.items():
            with self.subTest(extension=extension):
                self.assertEqual(mod.sniff_kind(head, extension), mod.MEDIA_KINDS[extension])
        self.assertEqual(mod.sniff_kind(b"ID3\x03", ".mp3"), "mp3")
        self.assertIsNone(mod.sniff_kind(b"\xff\xf1\x50\x80", ".mp3"))  # an AAC frame is not an MP3 frame
        self.assertIsNone(mod.sniff_kind(b"\xff\xfb\x90\x00", ".aac"))
        self.assertIsNone(mod.sniff_kind(b"", ".mp4"))
        self.assertIsNone(mod.sniff_kind(b"\x00" * 16, ".mp4"))
        self.assertIsNone(mod.sniff_kind(MP4, ".txt"))

    def test_the_lists_of_the_program_are_closed(self) -> None:
        self.assertEqual(set(mod.MEDIA_KINDS), {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".wav", ".mp3", ".m4a", ".aac", ".flac"})
        self.assertEqual(len(mod.REFUSALS), len(set(mod.REFUSALS)))
        self.assertEqual(len(mod.CAUSES), len(set(mod.CAUSES)))


@unittest.skipUnless(os.environ.get("RENDERBOSS_FFMPEG"), "RENDERBOSS_FFMPEG does not name a real ffmpeg: real-program tests skipped")
class RealFfmpegTests(unittest.TestCase):
    """Only with a real ffmpeg (named by RENDERBOSS_FFMPEG; nothing is downloaded or installed). Korean folder and file
    names, a drive path, a file in and the standard output out."""

    def setUp(self) -> None:
        self.program = os.environ["RENDERBOSS_FFMPEG"]
        self._tmp = tempfile.TemporaryDirectory(prefix="avff-")
        self.addCleanup(self._tmp.cleanup)
        self.folder = Path(self._tmp.name).resolve() / "한글 폴더"
        self.folder.mkdir()

    def make_clip(self) -> Path:
        path = self.folder / "테스트 영상.mp4"
        done = subprocess.run([self.program, "-nostdin", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                               "testsrc=size=160x90:rate=10:duration=2", "-f", "lavfi", "-i", "sine=duration=2", "-pix_fmt", "yuv420p",
                               "-shortest", str(path)], capture_output=True, check=False, timeout=120)
        self.assertEqual(done.returncode, 0)
        return path

    def test_a_video_with_korean_names_gives_its_length(self) -> None:
        clip = self.make_clip()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = mod.main(["duration", "--input", str(clip), "--ffmpeg", self.program])
        answer = json.loads(out.getvalue())
        self.assertEqual(code, 0, answer)
        self.assertAlmostEqual(answer["numbers"]["duration"]["seconds"], 2.0, delta=0.2)
        self.assertEqual((answer["numbers"]["duration"]["has_video_stream"], answer["numbers"]["duration"]["has_audio_stream"]), (True, True))
        self.assertNotIn("한글", out.getvalue())
        self.assertNotIn(str(self.folder), out.getvalue())

    def test_a_wav_with_a_drive_path_gives_its_length_and_a_file_goes_in_and_pipe_1_comes_out(self) -> None:
        wav = self.folder / "소리.wav"
        make_wav(wav, [(100, 0.5)], rate=8000)  # 2 seconds
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = mod.main(["duration", "--input", str(wav), "--ffmpeg", self.program])
        self.assertEqual(code, 0, out.getvalue())
        self.assertAlmostEqual(json.loads(out.getvalue())["numbers"]["duration"]["seconds"], 2.0, delta=0.1)
        command = mod.ffmpeg_command(self.program, str(wav), "wav", "error", ["-map", "0:a", "-c", "copy", "-f", "wav", "pipe:1"])
        done = mod.run_limited(command, 60, 10 * 1024 * 1024, 4096)
        self.assertEqual(done["state"], "done")
        self.assertEqual(done["code"], 0)
        self.assertEqual(done["out"][:4], b"RIFF")
        self.assertGreater(len(done["out"]), 1000)

    def test_a_list_file_called_mp4_is_not_followed(self) -> None:
        clip = self.make_clip()
        playlist = self.folder / "목록.mp4"
        playlist.write_bytes(b"ffconcat version 1.0\nfile '" + str(clip).encode("utf-8") + b"'\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = mod.main(["duration", "--input", str(playlist), "--ffmpeg", self.program])
        self.assertEqual((code, json.loads(out.getvalue())["cause"]), (2, "format_not_recognized"))

    def test_a_wrong_program_name_or_a_bad_file_is_a_closed_answer(self) -> None:
        broken = self.folder / "broken.mp4"
        broken.write_bytes(MP4)  # the first bytes are right, the rest is nothing
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = mod.main(["duration", "--input", str(broken), "--ffmpeg", self.program])
        self.assertEqual(code, 3)
        self.assertIn(json.loads(out.getvalue())["numbers"]["causes"][0], mod.CAUSES)


if __name__ == "__main__":
    unittest.main()
