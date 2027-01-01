"""Tests of scripts/video_steady.py (the same file runs in the Claude, Codex and Antigravity editions).

Only pictures drawn here are used. ffmpeg and Topaz are played by a FAKE program (a Python program started in place of
both): it records what it was given and does what the test tells it. No Topaz, no graphics card and no real process
list is used. The tests with a real ffmpeg run only when RENDERBOSS_FFMPEG names one (skipped otherwise: counted).
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import itertools
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar
from unittest import mock

from PIL import Image

HERE = Path(__file__).resolve().parents[1]
SCRIPT_DIR = HERE / "scripts" if (HERE / "scripts" / "video_steady.py").is_file() else \
    HERE / "plugins" / "sodam-renderboss" / "scripts"
_spec = importlib.util.spec_from_file_location("video_steady_under_test", SCRIPT_DIR / "video_steady.py")
mod = importlib.util.module_from_spec(_spec)
_keep = sys.dont_write_bytecode
sys.dont_write_bytecode = True
try:
    _spec.loader.exec_module(mod)
finally:
    sys.dont_write_bytecode = _keep

EXE = mod.av.FFMPEG_FILE_NAME
MP4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2" + b"\x00" * 64

FAKE = r'''
import json, os, sys
program, *args = sys.argv[1:]
config = json.load(open(%r, encoding="utf-8"))
with open(config["log"], "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"program": program, "args": args, "env": dict(os.environ)}) + "\n")
if args == ["-version"]:
    print("ffmpeg version 7.0-fake")
    sys.exit(0)
inputs = [args[i + 1][5:] for i, word in enumerate(args) if word == "-i"]
name = os.path.basename(inputs[0])
if "framecrc" in args:
    width, height, frames, *shape = config["probe"][name]
    print("#tb 0: 1/24\n#dimensions 0: %%dx%%d\n#sar 0: %%s" %% (width, height, shape[0] if shape else "1/1"))
    for number in range(min(frames, int(args[args.index("-frames:v") + 1]))):
        print("0, %%d, %%d, 1, 8, 0x00000000" %% (number, number))
    sys.exit(0)
if "rawvideo" in args:
    with open(config["raw"][name], "rb") as handle:
        sys.stdout.buffer.write(handle.read())
    sys.exit(0)
made = args[-1][5:]
step = os.path.basename(made)
with open(made, "wb") as handle:
    handle.write(b"made by the fake program")
sys.exit(config["fail"].get(step, 0))
'''


NET = "fgnet-fp16-[H]x[W]-[S]x-rt[C]-[R].tz"  # how prob-4.json names its weights files
MODEL = json.dumps({"backends": {"coreml": {"scales": {"2": {"blocks": []}}},  # as installed: no weights named
                                 "tensorrt": {"scales": {"2": {"nets": [NET]}}}}})
WEIGHTS = "prob-v4-fgnet-fp16-576x672-2x-rt809-8500.tz"


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="vsteady-")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()
        for name in ("in", "out", "bin", "topaz", "models"):
            (self.root / name).mkdir()
        self.inputs, self.out = self.root / "in", self.root / "out"
        self.exe = self.root / "bin" / EXE
        self.exe.write_bytes(b"")
        (self.root / "topaz" / EXE).write_bytes(b"")
        (self.root / "models" / "prob-4.json").write_text(MODEL, encoding="utf-8")
        (self.root / "models" / WEIGHTS).write_bytes(b"x")
        self.photo = self.inputs / "photo.png"
        Image.linear_gradient("L").resize((320, 180)).convert("RGB").save(self.photo)
        self.clip = self.inputs / "clip.mp4"
        self.clip.write_bytes(MP4)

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


REAL_POPEN = subprocess.Popen


class FakeProgram(Base):
    def fake(self, probe: dict | None = None, fail: dict | None = None, raw: dict | None = None) -> None:
        config = self.root / "fake.json"
        self.log = self.root / "fake.log"
        config.write_text(json.dumps({"log": str(self.log), "probe": probe or {}, "fail": fail or {},
                                      "raw": {name: str(path) for name, path in (raw or {}).items()}}), encoding="utf-8")
        code = FAKE % str(config)
        self.log.unlink(missing_ok=True)

        def start(command, **options):
            self.assertIs(options["shell"], False)
            return REAL_POPEN([sys.executable, "-c", code, *command], **options)

        patcher = mock.patch.object(mod.subprocess, "Popen", side_effect=start)
        patcher.start()
        self.addCleanup(patcher.stop)

    def logged(self) -> list[dict]:
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]


class StillTests(FakeProgram):
    PROBE: ClassVar[dict] = {"still.mp4": [320, 180, 48]}

    def still(self, *extra: object) -> tuple[int, dict]:
        return self.run_words("still", "--photo", self.photo, "--out", self.out / "a.mp4", "--ffmpeg", self.exe,
                              "--size", "320x180", "--seconds", 2, *extra)

    def test_a_still_photo_is_encoded_read_back_and_only_then_named(self) -> None:
        self.fake(self.PROBE)
        before = self.photo.read_bytes()
        code, answer = self.still()
        self.assertEqual(code, 0, answer)
        self.assertEqual((answer["frames"], answer["fps"], answer["size"], answer["move"], answer["amount_percent"]),
                         (48, 24, "320x180", "none", 0))
        self.assertIs(answer["human_review_required"], True)
        self.assertEqual(len(answer["costs"]), 4)
        self.assertEqual(self.left_in_out(), ["a.mp4"])
        self.assertEqual(self.photo.read_bytes(), before)
        encode = next(call["args"] for call in self.logged() if "libx264" in call["args"])
        self.assertIn("-n", encode)
        self.assertNotIn("-y", encode)
        self.assertNotIn("perspective", encode[encode.index("-vf") + 1])
        self.assertEqual(encode[encode.index("-pattern_type") + 1], "none")
        self.assertEqual(encode[encode.index("-frames:v") + 1], "48")

    def test_a_moving_camera_draws_on_a_larger_picture(self) -> None:
        self.fake(self.PROBE)
        code, answer = self.still("--move", "zoom-in")
        self.assertEqual((code, answer["amount_percent"]), (0, 4))
        encode = next(call["args"] for call in self.logged() if "libx264" in call["args"])
        steps = encode[encode.index("-vf") + 1]
        self.assertIn("perspective=", steps)
        self.assertIn("interpolation=cubic:eval=frame", steps)
        self.assertIn("scale=320:180:flags=lanczos", steps)

    def test_an_existing_file_is_never_replaced(self) -> None:
        self.fake(self.PROBE)
        (self.out / "a.mp4").write_bytes(b"keep me")
        code, answer = self.still()
        self.assertEqual((code, answer["cause"]), (2, "output_exists"))
        self.assertEqual((self.out / "a.mp4").read_bytes(), b"keep me")
        self.assertEqual(self.logged(), [])

    def test_a_result_with_too_few_frames_is_not_put_out(self) -> None:
        self.fake({"still.mp4": [320, 180, 47]})
        code, answer = self.still()
        self.assertEqual((code, answer["cause"], answer["output_written"]), (3, "result_incomplete", False))
        self.assertEqual(self.left_in_out(), [])

    def test_a_failed_encoding_leaves_nothing(self) -> None:
        self.fake(self.PROBE, fail={"still.mp4": 7})
        code, answer = self.still()
        self.assertEqual((code, answer["cause"], answer["program_exit_code"]), (3, "encode_failed", 7))
        self.assertEqual(self.left_in_out(), [])

    def test_a_work_folder_that_stays_is_said_after_a_failure_too(self) -> None:
        self.fake(self.PROBE, fail={"still.mp4": 7})
        with mock.patch.object(mod.shutil, "rmtree"):
            code, answer = self.still()
        self.assertEqual((code, answer["cause"]), (3, "encode_failed"))
        self.assertEqual([answer.get("leftover_work_folder")], self.left_in_out())

    def test_a_work_folder_that_stays_is_said_after_a_write_error_or_an_interrupt(self) -> None:
        self.fake(self.PROBE)
        for stopped, cause in ((OSError("disk full"), "internal"), (KeyboardInterrupt(), "interrupted")):
            with self.subTest(cause=cause):
                with mock.patch.object(mod.shutil, "rmtree"), mock.patch.object(mod, "run_step", side_effect=stopped):
                    code, answer = self.still()
                self.assertEqual((code, answer["cause"]), (3, cause), answer)
                left = self.left_in_out()
                self.assertEqual([answer.get("leftover_work_folder")], left)
                (self.out / left[0] / "photo.png").unlink()
                (self.out / left[0]).rmdir()

    def test_refused_words_start_no_program(self) -> None:
        self.fake(self.PROBE)
        good = {"--photo": self.photo, "--out": self.out / "a.mp4", "--ffmpeg": self.exe}
        for name, value in (("--photo", "photo.png"), ("--photo", self.inputs / "none.png"), ("--photo", self.clip),
                            ("--out", "a.mp4"), ("--out", self.out / "a.gif"), ("--out", self.out / "no" / "a.mp4"),
                            ("--size", "321x180"), ("--size", "8000x8000"), ("--amount", "0"), ("--amount", "50"),
                            ("--move", "spin"), ("--fps", "0"), ("--seconds", "61"),
                            ("--ffmpeg", self.inputs / EXE)):
            with self.subTest(name=name, value=str(value)):
                words = dict(good, **{name: value})
                code, answer = self.run_words("still", *[part for pair in words.items() for part in pair])
                self.assertEqual((code, answer["error"]), (2, "input_rejected"))
        self.assertEqual(self.logged(), [])
        self.assertEqual(self.left_in_out(), [])

    def test_the_photo_is_turned_cropped_and_filled(self) -> None:
        source, target = self.inputs / "s.png", self.out / "p.png"
        Image.new("RGBA", (100, 100), (10, 20, 30, 0)).save(source)
        notes = mod.prepare_photo(str(source), (320, 180), str(target))
        self.assertEqual(notes, ["transparency_filled_white", "cropped_to_shape_of_video", "photo_smaller_than_video"])
        with Image.open(target) as made:
            self.assertEqual((made.size, made.mode, made.getpixel((0, 0))), ((320, 180), "RGB", (255, 255, 255)))
        sideways = Image.new("RGB", (180, 320), (1, 2, 3))
        exif = sideways.getexif()
        exif[0x0112] = 6  # turned by a quarter
        sideways.save(self.inputs / "t.jpg", exif=exif)
        self.assertEqual(mod.prepare_photo(str(self.inputs / "t.jpg"), (320, 180), str(target)), [])


class CameraTests(unittest.TestCase):
    """The expressions ffmpeg gets are worked out here with the same numbers, frame by frame."""

    def corners(self, move: str, on: int, frames: int = 96, amount: float = 0.04) -> dict[str, float]:
        text = mod.camera(move, amount, frames)
        found = dict(part.split("='") for part in text.removeprefix("perspective=").split("':") if "='" in part)
        return {name: eval(value.rstrip("'"), {"__builtins__": {}}, {"W": 3840, "H": 2160, "on": on})
                for name, value in found.items()}

    def test_every_move_starts_and_ends_where_its_name_says(self) -> None:
        full = {"x0": 0, "y0": 0, "x1": 3840, "y1": 0, "x2": 0, "y2": 2160, "x3": 3840, "y3": 2160}
        self.assertEqual(self.corners("zoom-in", 1), full)
        self.assertEqual(self.corners("zoom-out", 96), full)
        self.assertAlmostEqual(self.corners("zoom-in", 96)["x1"] - self.corners("zoom-in", 96)["x0"], 3840 / 1.04, 3)
        for move, key, rises in (("pan-right", "x0", True), ("pan-left", "x0", False),
                                 ("pan-down", "y0", True), ("pan-up", "y0", False)):
            with self.subTest(move=move):
                places = [self.corners(move, on)[key] for on in range(1, 97)]
                steps = [second - first for first, second in itertools.pairwise(places)]
                self.assertTrue(all((step > 0) is rises for step in steps))
                self.assertLess(max(steps) - min(steps), 1e-6)  # even steps, smaller than a pixel apart
                first, last = self.corners(move, 1), self.corners(move, 96)
                self.assertAlmostEqual(min(first[key], last[key]), 0, 3)

    def test_the_window_keeps_the_shape_and_stays_inside(self) -> None:
        for move in mod.MOVES[1:]:
            for on in (1, 40, 96):
                with self.subTest(move=move, on=on):
                    c = self.corners(move, on)
                    self.assertAlmostEqual((c["x1"] - c["x0"]) / (c["y2"] - c["y0"]), 3840 / 2160, 4)
                    self.assertTrue(all(-0.001 <= c[key] <= 3840.001 for key in ("x0", "x1", "x2", "x3")))
                    self.assertTrue(all(-0.001 <= c[key] <= 2160.001 for key in ("y0", "y1", "y2", "y3")))


class PrecheckTests(Base):
    CALM: ClassVar[list] = [{"Name": "System", "CommandLine": None, "ExecutablePath": None},
            {"Name": "explorer.exe", "CommandLine": "explorer.exe", "ExecutablePath": r"C:\Windows\explorer.exe"}]

    def check(self, processes=None, memory: int = 32 * 1024 ** 3, port: bool = False, windows: bool = True) -> list[str]:
        listed = self.CALM if processes is None else processes
        with mock.patch.object(mod, "windows", return_value=windows), \
                mock.patch.object(mod, "process_list", side_effect=listed if isinstance(listed, Exception) else None,
                                  return_value=None if isinstance(listed, Exception) else listed), \
                mock.patch.object(mod, "free_memory", return_value=memory), \
                mock.patch.object(mod.time, "sleep"), \
                mock.patch.object(mod, "port_answers", return_value=port):
            return mod.precheck(str(self.root / "topaz"), str(self.root / "models"))

    def one(self, name: str, line: str | None = "", where: str | None = "") -> list[str]:
        return self.check([*self.CALM, {"Name": name, "CommandLine": line, "ExecutablePath": where}])

    def test_a_calm_pc_may_start(self) -> None:
        self.assertEqual(self.check(), [])

    def test_each_reason_stops_the_start(self) -> None:
        inside = str(self.root / "topaz" / "ffmpeg.exe")
        for expected, got in (
                ("blender_running", self.one("blender.exe")),
                ("comfyui_running", self.one("ComfyUI.exe")),
                ("comfyui_running", self.one("python.exe", r"C:\x\ComfyUI\python.exe -s ComfyUI\main.py")),
                ("comfyui_running", self.check(port=True)),
                ("check_unavailable", self.one("python.exe", None)),
                ("topaz_busy", self.one("ffmpeg.exe", "ffmpeg -i a", inside)),
                ("topaz_busy", self.one("ffmpeg.exe", "ffmpeg -vf tvai_up=model=prob-4", r"D:\else\ffmpeg.exe")),
                ("check_unavailable", self.one("ffmpeg.exe", None, None)),
                ("memory_low", self.check(memory=10 * 1024 ** 3 - 1)),
                ("check_unavailable", self.check(OSError("no list"))),
                ("topaz_windows_only", self.check(windows=False))):
            with self.subTest(expected=expected):
                self.assertEqual(got, [expected])
                self.assertIn(expected, mod.NOT_STARTED)

    def test_helpers_with_a_similar_name_do_not_count(self) -> None:
        self.assertEqual(self.one("blender-mcp.exe"), [])
        self.assertEqual(self.one("python.exe", "python -m comfyui_mcp"), [])
        self.assertEqual(self.one("ffmpeg.exe", "ffmpeg -i a.mp4 b.mp4", r"D:\else\ffmpeg.exe"), [])

    def test_a_process_that_could_not_be_read_is_looked_at_again(self) -> None:
        unread = [*self.CALM, {"Name": "python.exe", "CommandLine": None, "ExecutablePath": None}]
        blender = [*unread, {"Name": "blender.exe", "CommandLine": "", "ExecutablePath": ""}]
        for looks, expected in (([unread, self.CALM], []), ([blender, self.CALM], ["blender_running"]),
                                ([unread] * mod.PROCESS_LOOKS, ["check_unavailable"])):
            with self.subTest(expected=expected), mock.patch.object(mod.time, "sleep"), \
                    mock.patch.object(mod, "process_list", side_effect=looks) as listing:
                self.assertEqual(mod.running_causes(str(self.root / "topaz")), expected)
                self.assertEqual(listing.call_count, len(looks))

    def test_a_missing_program_or_model_stops_the_start(self) -> None:
        (self.root / "models" / WEIGHTS).unlink()
        self.assertEqual(self.check(), ["topaz_model_missing"])
        (self.root / "topaz" / EXE).unlink()
        self.assertEqual(self.check(), ["topaz_not_found", "topaz_model_missing"])

    def test_only_whole_local_model_files_count(self) -> None:
        models = self.root / "models"
        other = models / "prob-v4-fgnet-fp16-448x576-1x-rt809-8500.tz"
        for label, prepare in (("a folder", lambda: ((models / WEIGHTS).unlink(), (models / WEIGHTS).mkdir())),
                               ("an empty file", lambda: (models / WEIGHTS).write_bytes(b"")),
                               ("one of two is empty", lambda: other.write_bytes(b"")),
                               ("an unrelated name", lambda: (models / WEIGHTS).rename(models / "prob-v4-x.tz")),
                               ("no description", lambda: (models / "prob-4.json").write_text("{}", encoding="utf-8")),
                               ("a broken description", lambda: (models / "prob-4.json").write_text("{", "utf-8"))):
            with self.subTest(label):
                shutil.rmtree(models)
                models.mkdir()
                (models / "prob-4.json").write_text(MODEL, encoding="utf-8")
                (models / WEIGHTS).write_bytes(b"x")
                self.assertEqual(self.check(), [])
                prepare()
                self.assertEqual(self.check(), ["topaz_model_missing"])

    def test_a_server_that_cannot_be_told_from_comfyui_stops_the_start(self) -> None:
        for line in ("python.exe main.py --port 8190", r'"C:\py\python.exe" -s .\main.py', "python.exe -m main",
                     r"python.exe C:\tools\ai\main.py --listen", r"python.exe C:\tools\ai\main.py --port=8190"):
            with self.subTest(line=line):
                self.assertEqual(self.one("python.exe", line), ["check_unavailable"])
        self.assertEqual(self.one("python.exe", "python.exe main.py --port 8190", r"D:\ComfyUI\venv\python.exe"),
                         ["comfyui_running"])
        for line in (r"python.exe C:\proj\main.py", "python.exe tool.py --port 9000", "python.exe -c pass"):
            with self.subTest(line=line):
                self.assertEqual(self.one("python.exe", line), [])

    def test_our_own_job_on_a_video_from_a_comfyui_folder_does_not_count(self) -> None:
        line = r"python.exe C:\p\scripts\video_steady.py topaz --video D:\ComfyUI\output\a.mp4"
        self.assertEqual(self.one("python.exe", line), [])

    @unittest.skipUnless(os.name == "nt", "the list is read with Windows PowerShell")
    def test_an_error_while_listing_processes_is_no_list(self) -> None:
        partial = ("function Get-CimInstance { [CmdletBinding()] param($Name) Write-Error 'partly';"
                   " [pscustomobject]@{Name='a'}; [pscustomobject]@{Name='b'} }; ")
        real = mod.av.run_limited

        def limited(command, *rest, **options):
            return real([*command[:-1], partial + command[-1]], *rest, **options)

        with mock.patch.object(mod.av, "run_limited", side_effect=limited), self.assertRaises(OSError):
            mod.process_list()


class TopazTests(FakeProgram):
    PROBE: ClassVar[dict] = {"clip.mp4": [1344, 768, 96], "topaz.nut": [1920, 1080, 96], "steady.mp4": [1920, 1080, 96]}

    def topaz(self, *extra: object, causes: list[str] | None = None) -> tuple[int, dict]:
        with mock.patch.object(mod, "precheck", return_value=causes or []):
            return self.run_words("topaz", "--video", self.clip, "--out", self.out / "a.mp4", "--ffmpeg", self.exe,
                                  "--topaz", self.root / "topaz", "--models", self.root / "models", *extra)

    def engine_calls(self) -> list[dict]:
        return [call for call in self.logged() if Path(call["program"]).parent.name == "topaz"]

    def test_the_job_runs_with_downloads_off_and_no_keys_of_ours(self) -> None:
        self.fake(self.PROBE)
        with mock.patch.dict(os.environ, {"SOME_API_KEY": "not for it"}):
            code, answer = self.topaz()
        self.assertEqual(code, 0, answer)
        self.assertEqual((answer["frames"], answer["size"], answer["source_size"], answer["model"]),
                         (96, "1920x1080", "1344x768", "prob-4"))
        self.assertEqual(answer["notes"], ["cropped_to_shape_of_video"])  # 7:4 to 16:9: cut, never stretched
        self.assertEqual(self.left_in_out(), ["a.mp4"])
        self.assertEqual(self.clip.read_bytes(), MP4)
        calls = self.engine_calls()
        self.assertEqual(len(calls), 1)
        args = calls[0]["args"]
        steps = args[args.index("-vf") + 1]
        for word in ("tvai_up=model=prob-4", "preblur=-0.3", "noise=0.8", "details=-0.3", "compression=0.6",
                     "download=0", "w=1920:h=1080", "setsar=1", "crop=w='min(iw,"):
            self.assertIn(word, steps)
        self.assertIn("-n", args)
        self.assertNotIn("-y", args)
        self.assertEqual(args[args.index("-protocol_whitelist") + 1], "file")
        self.assertEqual(calls[0]["env"]["TVAI_MODEL_DIR"], str(self.root / "models"))
        self.assertNotIn("SOME_API_KEY", calls[0]["env"])

    def test_a_reason_of_the_check_starts_nothing(self) -> None:
        self.fake(self.PROBE)
        code, answer = self.topaz(causes=["blender_running", "memory_low"])
        self.assertEqual((code, answer["error"], answer["causes"]), (2, "not_started", ["blender_running", "memory_low"]))
        self.assertEqual(len(answer["why"]), 2)
        self.assertEqual(self.logged(), [])
        self.assertEqual(self.left_in_out(), [])

    def test_a_job_that_fails_or_stops_short_is_no_success(self) -> None:
        for probe, fail, cause in ((self.PROBE, {"topaz.nut": 1}, "topaz_failed"),
                                   (dict(self.PROBE, **{"topaz.nut": [1920, 1080, 95]}), {}, "result_incomplete"),
                                   (self.PROBE, {"steady.mp4": 1}, "encode_failed")):
            with self.subTest(cause=cause, fail=fail):
                self.fake(probe, fail)
                code, answer = self.topaz()
                self.assertEqual((code, answer["cause"], answer["output_written"]), (3, cause, False))
                self.assertEqual(self.left_in_out(), [])

    def test_the_check_is_made_again_right_before_the_start(self) -> None:
        self.fake(self.PROBE)
        with mock.patch.object(mod, "precheck", side_effect=[[], ["memory_low"]]):
            code, answer = self.run_words("topaz", "--video", self.clip, "--out", self.out / "a.mp4", "--ffmpeg",
                                          self.exe, "--topaz", self.root / "topaz", "--models", self.root / "models")
        self.assertEqual((code, answer.get("causes")), (2, ["memory_low"]))
        self.assertEqual(self.engine_calls(), [])
        self.assertTrue(any("framecrc" in call["args"] for call in self.logged()))  # the source was decoded between
        self.assertEqual(self.left_in_out(), [])

    def test_pixels_that_are_not_square_are_refused(self) -> None:
        self.fake(dict(self.PROBE, **{"clip.mp4": [1344, 768, 96, "63/64"]}))
        code, answer = self.topaz()
        self.assertEqual((code, answer.get("cause")), (2, "non_square_pixels"))
        self.assertEqual(self.engine_calls(), [])
        self.fake(dict(self.PROBE, **{"clip.mp4": [1344, 768, 96, "0/1"]}))  # not said: taken as square
        self.assertEqual(self.topaz()[0], 0)

    def test_another_shape_is_refused(self) -> None:
        self.fake(self.PROBE)
        code, answer = self.topaz("--size", "1080x1920")
        self.assertEqual((code, answer["cause"]), (2, "size_shape_differs"))
        self.assertEqual(self.engine_calls(), [])

    def test_a_program_that_does_not_end_is_stopped(self) -> None:
        stopped = {"state": "timeout", "code": None}
        with mock.patch.object(mod.av, "run_limited", return_value=stopped), self.assertRaises(mod.Failed) as caught:
            mod.run_step(["x"], 1, "topaz")
        self.assertEqual(caught.exception.cause, "topaz_timeout")

    def test_only_the_check(self) -> None:
        with mock.patch.object(mod, "precheck", return_value=[]):
            self.assertEqual(self.run_words("topaz", "--check")[1]["ready"], True)
        with mock.patch.object(mod, "precheck", return_value=["memory_low"]):
            code, answer = self.run_words("topaz", "--check")
        self.assertEqual((code, answer["ready"], answer["causes"]), (2, False, ["memory_low"]))

    @unittest.skipUnless(os.name == "nt", "the lock is a Windows one")
    def test_only_one_job_at_a_time(self) -> None:
        with mod.only_one_topaz_job(), self.assertRaises(mod.NotStarted) as caught, mod.only_one_topaz_job():
            pass
        self.assertEqual(caught.exception.causes, ["topaz_busy"])
        with mod.only_one_topaz_job():  # released afterwards
            pass


class MeasureTests(FakeProgram):
    SIZE = (64, 36)

    def raw(self, name: str, levels: list[int], stripes: bool = True) -> Path:
        """Frames of one grey each, with stripes so that there is a textured part."""
        frames = b""
        for level in levels:
            picture = Image.new("L", self.SIZE, level)
            for x in range(0, self.SIZE[0] if stripes else 0, 8):
                picture.paste(level + 100, (x, 0, x + 2, self.SIZE[1]))
            frames += picture.tobytes()
        path = self.root / (name + ".raw")
        path.write_bytes(frames)
        return path

    def measure(self, levels: list[int], after: list[int] | None = None, flat_before: bool = False) -> tuple[int, dict]:
        raw = {"clip.mp4": self.raw("a", levels, stripes=not flat_before)}
        words = ["measure", "--video", self.clip, "--ffmpeg", self.exe]
        if after:
            (self.inputs / "new.mp4").write_bytes(MP4)
            raw["new.mp4"] = self.raw("b", after)
            words += ["--after", self.inputs / "new.mp4"]
        self.fake({"clip.mp4": [*self.SIZE, 1], "new.mp4": [*self.SIZE, 1]}, raw=raw)
        return self.run_words(*words)

    def test_the_three_numbers(self) -> None:
        self.assertEqual(mod.numbers([1.0, 3.0]), {"mean": 2.0, "worst": 2.9, "swing": 1.0})
        code, answer = self.measure([50, 52, 52, 56])
        self.assertEqual(code, 0, answer)
        found = answer["video"]
        self.assertEqual((found["mean"], found["swing"], found["frames"], found["area"]), (2.0, 1.633, 4, "textured"))
        self.assertIs(answer["camera_motion_removed"], False)
        self.assertIs(answer["human_review_required"], True)
        self.assertNotIn("passed", json.dumps(answer))

    def test_before_and_after(self) -> None:
        code, answer = self.measure([50, 54, 50, 58], [50, 52, 50, 54])
        self.assertEqual(code, 0, answer)
        self.assertEqual(answer["change_percent"], {"mean": -50.0, "swing": -50.0, "worst": -50.0})
        self.assertIs(answer["same_number_of_frames"], True)

    def test_the_area_of_the_first_video_is_kept_for_the_second(self) -> None:
        code, answer = self.measure([50, 54, 50], [50, 52, 50], flat_before=True)
        self.assertEqual(code, 0, answer)
        self.assertEqual((answer["before"]["area"], answer["after"]["area"]), ("whole_picture", "whole_picture"))

    def test_a_video_that_was_cut_has_an_unknown_number_of_frames(self) -> None:
        with mock.patch.object(mod, "MAX_MEASURE_FRAMES", 3):
            for before, after in (([50, 52, 50], [50, 52, 50, 52]), ([50, 52, 50, 52, 50], [50, 52, 50, 52])):
                with self.subTest(before=len(before), after=len(after)):
                    code, answer = self.measure(before, after)
                    self.assertEqual(code, 0, answer)
                    self.assertIsNone(answer["same_number_of_frames"])

    def test_one_frame_is_not_enough(self) -> None:
        code, answer = self.measure([50])
        self.assertEqual((code, answer["cause"]), (3, "too_few_frames"))

    def test_a_flat_picture_is_measured_whole(self) -> None:
        self.assertIsNone(mod.textured_mask(Image.new("L", self.SIZE, 9)))


@unittest.skipUnless(os.environ.get("RENDERBOSS_FFMPEG"), "RENDERBOSS_FFMPEG does not name a real ffmpeg")
class RealFfmpegTests(Base):
    def test_the_shape_of_a_pixel_is_read(self) -> None:
        ffmpeg = os.environ["RENDERBOSS_FFMPEG"]
        for shape, square in (("1/1", True), ("63/64", False)):
            with self.subTest(shape=shape):
                clip = self.inputs / f"{int(square)}.mp4"
                subprocess.run([ffmpeg, "-v", "error", "-f", "lavfi", "-i", "color=s=64x36:d=0.2", "-vf",
                                "setsar=" + shape, str(clip)], check=True)
                self.assertIs(mod.probe(ffmpeg, str(clip), "mov", 2)["square"], square)

    def made(self, move: str, amount: int = 4) -> Path:
        out = self.out / f"{move}.mp4"
        photo = self.inputs / "edge.png"
        picture = Image.new("RGB", (320, 180), (30, 30, 30))
        picture.paste((220, 220, 220), (160, 0, 320, 180))
        picture.save(photo)
        code, answer = self.run_words("still", "--photo", photo, "--out", out, "--size", "320x180", "--seconds", 2,
                                      "--move", move, "--amount", amount)
        self.assertEqual((code, answer["frames"]), (0, 48), answer)
        return out

    def test_a_still_scene_does_not_change_at_all_and_a_moving_one_does(self) -> None:
        still, moving = self.made("none"), self.made("pan-right")
        code, answer = self.run_words("measure", "--video", moving, "--after", still)
        self.assertEqual(code, 0, answer)
        self.assertLess(answer["after"]["mean"], 0.05)
        self.assertGreater(answer["before"]["mean"], answer["after"]["mean"])

    def test_a_slow_pan_moves_in_even_steps_smaller_than_a_pixel(self) -> None:
        out = self.made("pan-right", 10)
        raw = subprocess.run([os.environ["RENDERBOSS_FFMPEG"], "-v", "error", "-i", str(out), "-vf", "format=gray",
                              "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
        places = []
        for start in range(90 * 320, len(raw), 320 * 180):
            row = raw[start + 100:start + 220]
            places.append(sum((row[-1] - value) / (row[-1] - row[0]) for value in row))
        steps = [first - second for first, second in itertools.pairwise(places)]
        self.assertEqual(len(steps), 47)
        self.assertTrue(all(0.2 < step < 1.0 for step in steps), steps)  # never a stop, never a whole-pixel jump


class SkillTests(unittest.TestCase):
    """The video skill of each edition names the three commands and the check, and its script path leads to the file."""

    def test_the_skill_of_each_edition(self) -> None:
        skills = [path for pattern in ("skills/renderboss-video/SKILL.md", "claude/plugins/*/skills/renderboss-video/SKILL.md",
                                       "plugins/*/skills/renderboss-video/SKILL.md") for path in HERE.glob(pattern)]
        self.assertTrue(skills)
        for path in skills:
            with self.subTest(skill=path):
                text = path.read_text(encoding="utf-8")
                self.assertTrue(text.startswith("---\nname: renderboss-video\ndescription: "))
                for word in ("video_steady.py", "topaz --check", "--ffmpeg", *mod.COMMANDS):
                    self.assertIn(word, text)
                said = "<plugin root>/scripts/video_steady.py" if "<plugin root>" in text else "../../scripts/video_steady.py"
                self.assertIn(said, text)
                self.assertTrue((path.parents[2] / "scripts" / "video_steady.py").is_file())
                self.assertIn("AAC", text)  # the sound is encoded again, it is not carried over as it was
                # TEAM-RULES 2-2: Claude Code writes the instructions and checks; making is for Codex or Antigravity
                claude = (path.parents[2] / ".claude-plugin").is_dir()
                self.assertEqual("`still`·`topaz` 는 직접 실행하지 않습니다" in text, claude)
                if claude:
                    for word in ("Codex", "Antigravity", "지시서", "measure"):
                        self.assertIn(word, text)


if __name__ == "__main__":
    unittest.main()
