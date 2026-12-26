"""Tests of scripts/av_check.py, command `pace` (the command `duration` is tested in test_av_check_ffmpeg.py) (the same file runs in the Claude, Codex and Antigravity editions).

Only sound drawn here is used: square waves written with the standard `wave` module (nothing is recorded, generated,
sent or installed). The answer is checked for what it must never contain: a verdict word, a path, a folder name.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parents[1]
SCRIPT_DIR = HERE / "scripts" if (HERE / "scripts" / "av_check.py").is_file() else \
    HERE / "plugins" / "sodam-renderboss" / "scripts"
SCRIPT = SCRIPT_DIR / "av_check.py"
_spec = importlib.util.spec_from_file_location("av_check_under_test", SCRIPT)
mod = importlib.util.module_from_spec(_spec)
_keep = sys.dont_write_bytecode
sys.dont_write_bytecode = True  # loading the program under test must not leave a __pycache__ next to it
try:
    _spec.loader.exec_module(mod)
finally:
    sys.dont_write_bytecode = _keep

# The 13 reasons of the UNSEEN-F format (the UNSEEN-F "unseen" sheet format, schema 1, closed list of reasons):
# a copy, so that a reason typed here by mistake is caught by the subset test below.
CANON_REASONS = frozenset({
    "not_opened", "region_not_viewed", "text_unreadable", "detail_too_small", "mask_inside_unchecked",
    "reference_not_opened", "measured_only", "tool_unavailable", "video_not_played", "audio_not_heard",
    "frames_not_sampled", "drawing_unread", "unknown_value"})
CANON_WHAT = frozenset({"image", "video", "audio", "text", "drawing", "region", "mask", "reference", "other"})
CANON_HOW = frozenset({"viewed", "measured_only", "not_checked"})
FORBIDDEN_WORDS = frozenset({"verdict", "pass", "fail", "ok", "passed", "complete", "all_seen", "headline"})


def square(width: int, level: int) -> bytes:
    """Two samples (+level, -level) of a square wave: its volume is exactly level / full scale."""
    if width == 1:
        return bytes([128 + level, 128 - level])
    if width == 2:
        return struct.pack("<hh", level, -level)
    if width == 3:
        return (level & 0xFFFFFF).to_bytes(3, "little") + ((-level) & 0xFFFFFF).to_bytes(3, "little")
    return struct.pack("<ii", level, -level)


def make_wav(path: Path, plan: list[tuple[int, float]], rate: int = 8000, width: int = 2, channels: int = 1,
             shift: int = 0) -> None:
    """plan = [(windows, amplitude 0..1)]: a window is rate // 50 frames; amplitude 0 is digital silence.
    shift moves the whole sound by that many frames of silence at the start (to misalign the windows)."""
    window = rate // 50
    full = 1 << (8 * width - 1)
    out = bytearray(b"\x00" * (shift * channels * width) if width > 1 else b"\x80" * (shift * channels))
    for windows, amplitude in plan:
        level = int(amplitude * full)
        silent = square(width, 0)
        one = square(width, level) if level else silent
        frame = b"".join(one[(channel % 2) * width:(channel % 2 + 1) * width] for channel in range(channels))
        out += frame * (window * windows)
    with wave.open(str(path), "wb") as writer:
        writer.setnchannels(channels)
        writer.setsampwidth(width)
        writer.setframerate(rate)
        writer.writeframes(bytes(out))


def run(audio: object, script: object, extra: tuple[str, ...] = ()) -> tuple[int, dict, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = mod.main(["pace", "--audio", str(audio), "--script", str(script), *extra])
    text = out.getvalue()
    return code, json.loads(text) if text.strip() else {}, err.getvalue()


def words_of(value: object) -> set[str]:
    """Every key and every string value of the answer, however deep."""
    found: set[str] = set()
    if isinstance(value, dict):
        for key, inner in value.items():
            found.add(str(key))
            found |= words_of(inner)
    elif isinstance(value, list):
        for inner in value:
            found |= words_of(inner)
    elif isinstance(value, str):
        found.add(value)
    return found


ALLOWED_IMPORTS = frozenset({"__future__", "sys", "argparse", "array", "base64", "json", "math", "operator", "os", "re", "stat", "struct", "subprocess",
                             "threading", "time", "unicodedata", "warnings", "wave", "zlib", "ctypes"})
# outside ALLOWED_IMPORTS: exactly these names, without another name, and no plain `import` of their module
ALLOWED_FROM = frozenset({("io", "BytesIO"), ("PIL", "Image")})
FORBIDDEN_CALLS = frozenset({"eval", "exec", "compile", "__import__", "open_process", "system", "popen", "startfile", "posix_spawn",
                             "posix_spawnp", "run", "call", "check_call", "check_output", "getoutput", "getstatusoutput", "fork",
                             "forkpty", "import_module"})


def run_findings(source: str) -> list[str]:
    """Every way, in this source, to start a program or to run code that is not the one allowed place:
    subprocess.Popen only inside run_limited (once), ctypes only inside is_remote_drive, no other import of a module
    that can start a program, no eval/exec/__import__, no os.system/exec*/spawn*, no getattr trick on os/subprocess."""
    import ast
    found: list[str] = []
    tree = ast.parse(source)
    inside: dict[int, str] = {}
    for function in ast.walk(tree):
        if isinstance(function, ast.FunctionDef):
            for node in ast.walk(function):
                inside[id(node)] = function.name
    popen = 0
    for node in ast.walk(tree):
        where = inside.get(id(node), "")
        if isinstance(node, ast.Import):
            found += [f"import {alias.name}" for alias in node.names if alias.name.split(".")[0] not in ALLOWED_IMPORTS]
        elif isinstance(node, ast.ImportFrom):
            if not node.level and all((node.module, alias.name) in ALLOWED_FROM and alias.asname is None for alias in node.names):
                continue
            if node.level or (node.module or "").split(".")[0] not in ALLOWED_IMPORTS or (node.module or "") in ("os", "subprocess", "ctypes"):
                found.append(f"from {node.module} import")
        elif isinstance(node, ast.Call):
            function = node.func
            name = function.attr if isinstance(function, ast.Attribute) else function.id if isinstance(function, ast.Name) else ""
            owner = function.value.id if isinstance(function, ast.Attribute) and isinstance(function.value, ast.Name) else ""
            if owner == "subprocess" and name == "Popen":
                popen += 1
                if where != "run_limited":
                    found.append("Popen outside run_limited")
            elif name in FORBIDDEN_CALLS and (owner in ("os", "subprocess", "importlib", "ctypes", "") or name in ("system", "popen")):
                found.append(f"call {owner}.{name}")
            elif name.startswith(("exec", "spawn")) and owner == "os":
                found.append(f"call os.{name}")
            elif name == "getattr" and node.args and isinstance(node.args[0], ast.Name) and node.args[0].id in ("os", "subprocess", "ctypes"):
                if not (len(node.args) == 3 and isinstance(node.args[1], ast.Constant) and node.args[1].value == "CREATE_NO_WINDOW"):
                    found.append("getattr on a module that starts programs")
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "ctypes" and where != "is_remote_drive":
            found.append("ctypes outside is_remote_drive")
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "ctypes" and node.attr not in ("windll",):
            found.append("ctypes call other than windll")
    if popen != 1:
        found.append(f"{popen} Popen calls")
    tree_calls = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    if "run_pace" in {f.name for f in tree.body if isinstance(f, ast.FunctionDef)}:
        for function in tree.body:
            if isinstance(function, ast.FunctionDef) and function.name == "run_pace":
                for node in ast.walk(function):
                    if isinstance(node, ast.Name) and node.id in ("run_limited", "subprocess", "probe_duration", "check_ffmpeg"):
                        found.append("pace reaches the runner")
    del tree_calls
    return found


class Base(unittest.TestCase):

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="avcheck-")
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name).resolve()

    def script(self, text: str = "가" * 100, name: str = "script.txt") -> Path:
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return path

    def wav(self, plan: list[tuple[int, float]], name: str = "voice.wav", **kwargs) -> Path:
        path = self.dir / name
        make_wav(path, plan, **kwargs)
        return path


def slow_plan() -> list[tuple[int, float]]:
    """100 seconds (5000 windows): 1 s lead silence, speech, a 0.62 s pause, speech, a 1.10 s pause, speech, 2 s tail."""
    return [(50, 0), (1000, 0.5), (31, 0), (1500, 0.5), (55, 0), (2264, 0.5), (100, 0)]


class SlowNarrationTests(Base):
    """The deliberately wrong case of the task: a narration that is too slow shows up as a number (3.43)."""

    def test_the_slow_speech_is_shown_as_the_number_3_43(self) -> None:
        code, answer, err = run(self.wav(slow_plan()), self.script("가나다라 마바사\n" * 49))  # 49 * 7 = 343 syllables
        self.assertEqual((code, err), (0, ""))
        pace = answer["numbers"]["pace"]
        self.assertEqual(pace["script_syllables"], 343)
        self.assertEqual(pace["audio_seconds"], 100.0)
        self.assertAlmostEqual(pace["syllables_per_second_whole_file"], 3.43, places=3)
        self.assertEqual(pace["sound_window_seconds"], 97.0)
        self.assertAlmostEqual(pace["syllables_per_second_with_pauses"], 343 / 97.0, places=3)
        self.assertAlmostEqual(pace["syllables_per_second_without_pauses"], 343 / (97.0 - 1.72), places=3)
        self.assertEqual(pace["pause_count"], 2)
        self.assertEqual(pace["pauses"], [{"start_seconds": 21.0, "seconds": 0.62},
                                          {"start_seconds": 51.62, "seconds": 1.1}])
        self.assertEqual(pace["pause_seconds_total"], 1.72)

    def test_the_answer_has_no_verdict_anywhere(self) -> None:
        _, answer, _ = run(self.wav(slow_plan()), self.script("가" * 343))
        self.assertEqual(words_of(answer) & FORBIDDEN_WORDS, set())
        self.assertIs(answer["human_review_required"], True)
        self.assertNotIn("headline", answer)

    def test_the_thresholds_are_printed_with_the_real_pause_minimum(self) -> None:
        _, answer, _ = run(self.wav(slow_plan()), self.script("가" * 343))
        thresholds = answer["numbers"]["thresholds"]
        self.assertEqual(thresholds["min_pause_windows"], 13)
        self.assertEqual(thresholds["min_pause_seconds"], 0.26)
        self.assertIn("pause_minimum_is_0_26_seconds", answer["limits"])
        self.assertIn("thresholds_are_start_values", answer["limits"])
        self.assertIn("no_speech_recognition", answer["limits"])

    def test_two_runs_give_byte_identical_output(self) -> None:
        audio, script = self.wav(slow_plan()), self.script("가" * 343)
        first, second = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(first):
            mod.main(["pace", "--audio", str(audio), "--script", str(script)])
        with contextlib.redirect_stdout(second):
            mod.main(["pace", "--audio", str(audio), "--script", str(script)])
        self.assertEqual(first.getvalue(), second.getvalue())


class PauseEdgeTests(Base):

    def pauses_of(self, plan, **kwargs):
        _, answer, _ = run(self.wav(plan, **kwargs), self.script("가" * 100))
        return answer["numbers"]["pace"]

    def test_a_pause_of_12_windows_is_not_listed_and_13_is(self) -> None:
        short = self.pauses_of([(10, 0), (100, 0.5), (12, 0), (100, 0.5), (10, 0)])
        self.assertEqual(short["pause_count"], 0)
        full = self.pauses_of([(10, 0), (100, 0.5), (13, 0), (100, 0.5), (10, 0)])
        self.assertEqual(full["pause_count"], 1)
        self.assertEqual(full["pauses"][0]["seconds"], 0.26)

    def test_silence_before_and_after_the_speech_is_not_a_pause(self) -> None:
        pace = self.pauses_of([(60, 0), (100, 0.5), (60, 0)])
        self.assertEqual(pace["pause_count"], 0)
        self.assertEqual(pace["sound_window_seconds"], 2.0)

    def test_sound_that_starts_in_the_middle_of_a_window_moves_a_pause_by_one_window_at_most(self) -> None:
        pace = self.pauses_of([(10, 0), (100, 0.5), (14, 0), (100, 0.5), (10, 0)], shift=80)
        self.assertEqual(pace["pause_count"], 1)
        self.assertIn(pace["pauses"][0]["seconds"], (0.26, 0.28, 0.3))

    def test_a_click_shorter_than_3_windows_does_not_split_a_pause(self) -> None:
        pace = self.pauses_of([(10, 0), (100, 0.5), (10, 0), (2, 0.5), (10, 0), (100, 0.5), (10, 0)])
        self.assertEqual(pace["pause_count"], 1)
        self.assertEqual(pace["pauses"][0]["seconds"], 0.44)

    def test_many_pauses_are_cut_at_200_but_counted_all(self) -> None:
        plan = [(10, 0)] + [(3, 0.5), (13, 0)] * 400 + [(3, 0.5), (10, 0)]
        pace = self.pauses_of(plan)
        self.assertEqual(pace["pause_count"], 400)
        self.assertEqual(len(pace["pauses"]), 200)
        self.assertIs(pace["pauses_truncated"], True)


class SoundFormatTests(Base):

    def test_every_sample_size_and_channel_count_gives_the_same_levels(self) -> None:
        for width in (1, 2, 3, 4):
            for channels, rate in ((1, 8000), (2, 44100)):
                with self.subTest(width=width, channels=channels, rate=rate):
                    path = self.wav([(10, 0), (100, 0.5), (20, 0), (100, 0.5), (10, 0)], width=width,
                                    channels=channels, rate=rate, name=f"s{width}{channels}.wav")
                    code, answer, _ = run(path, self.script("가" * 100))
                    pace = answer["numbers"]["pace"]
                    self.assertEqual(code, 0)
                    self.assertAlmostEqual(pace["silence_level_dbfs"], -36.0, delta=0.15)
                    self.assertEqual(pace["pause_count"], 1)
                    self.assertEqual(pace["audio_seconds"], 4.8)

    def test_float_sound_is_not_read_and_says_so(self) -> None:
        body = struct.pack("<f", 0.5) * 8000
        fmt = struct.pack("<HHIIHH", 3, 1, 8000, 32000, 4, 32)
        data = (b"RIFF" + struct.pack("<I", 4 + 8 + len(fmt) + 8 + len(body)) + b"WAVE" + b"fmt " +
                struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", len(body)) + body)
        path = self.dir / "float.wav"
        path.write_bytes(data)
        code, answer, _ = run(path, self.script("가" * 10))
        self.assertEqual(code, 0)  # the script was counted, so something was measured
        self.assertEqual(answer["numbers"]["causes"], ["audio_format_unsupported"])
        self.assertIn({"id": 1, "what": "audio", "reason": "audio_not_heard", "how": "not_checked"},
                      answer["unseen_report"]["unseen_items"])
        self.assertEqual(answer["measured"], ["pace.syllables"])

    def test_nothing_measurable_is_exit_3(self) -> None:
        junk = self.dir / "junk.wav"
        junk.write_bytes(b"RIFF\x00\x00\x00\x00WAVEfmt \x10\x00\x00\x00" + b"\x00" * 40)
        script = self.dir / "cp949.txt"
        script.write_bytes("한글".encode("cp949"))
        code, answer, err = run(junk, script)
        self.assertEqual((code, err), (3, ""))
        self.assertEqual(answer["measured"], [])
        self.assertEqual(answer["numbers"]["causes"], ["audio_format_unsupported", "script_encoding_unknown"])
        self.assertEqual(answer["unseen_report"]["unseen_total"], 2)

    def test_a_header_that_claims_far_more_sound_than_the_file_holds(self) -> None:
        path = self.wav([(50, 0.5)])  # 1 second
        data = bytearray(path.read_bytes())
        data[40:44] = struct.pack("<I", 4_000_000_000)  # the data chunk size
        path.write_bytes(bytes(data))
        code, answer, _ = run(path, self.script("가" * 4))
        self.assertEqual(code, 0)
        self.assertEqual(answer["numbers"]["pace"]["audio_seconds"], 1.0)

    def test_a_file_cut_in_the_middle_of_a_frame_is_read_as_far_as_it_goes(self) -> None:
        path = self.wav([(50, 0.5)], width=2, channels=2)
        path.write_bytes(path.read_bytes()[:-4003])  # 1000 whole frames and 3 bytes of one more
        code, answer, _ = run(path, self.script("가" * 4))
        self.assertEqual(code, 0)
        self.assertEqual(answer["numbers"]["pace"]["audio_seconds"], 0.875)

    def test_the_sound_is_read_in_pieces(self) -> None:
        with mock.patch.object(mod, "BLOCK_WINDOWS", 7):
            code, answer, _ = run(self.wav(slow_plan()), self.script("가" * 343))
        self.assertEqual(code, 0)
        self.assertEqual(answer["numbers"]["pace"]["pause_count"], 2)


class NoPauseCasesTests(Base):

    def test_silent_file_gives_no_pauses_and_says_the_sound_was_not_heard(self) -> None:
        code, answer, _ = run(self.wav([(500, 0)]), self.script("가" * 20))
        pace = answer["numbers"]["pace"]
        self.assertEqual(code, 0)
        self.assertIn("audio_silent", answer["numbers"]["causes"])
        self.assertIsNone(pace["pause_count"])
        self.assertIsNone(pace["syllables_per_second_with_pauses"])
        self.assertIn("pace.pauses", answer["unmeasured"])
        self.assertIn({"id": 1, "what": "audio", "reason": "audio_not_heard", "how": "not_checked"},
                      answer["unseen_report"]["unseen_items"])

    def test_music_under_the_voice_gives_no_pause_numbers(self) -> None:
        plan = [(100, 0.3), (20, 0.2), (100, 0.3), (20, 0.2), (100, 0.3)]
        code, answer, _ = run(self.wav(plan), self.script("가" * 20))
        pace = answer["numbers"]["pace"]
        self.assertEqual(code, 0)
        self.assertEqual(answer["numbers"]["causes"], ["no_clear_pauses"])
        self.assertIsNone(pace["pause_count"])
        self.assertIsNone(pace["syllables_per_second_without_pauses"])
        self.assertIsNotNone(pace["syllables_per_second_whole_file"])  # a plain division still holds
        self.assertIn({"id": 1, "what": "audio", "reason": "audio_not_heard", "how": "measured_only"},
                      answer["unseen_report"]["unseen_items"])

    def test_a_sound_shorter_than_half_a_second_is_too_short(self) -> None:
        _, answer, _ = run(self.wav([(10, 0.5)]), self.script("가" * 1))
        self.assertEqual(answer["numbers"]["causes"], ["audio_too_short"])


class MismatchTests(Base):
    """A script and a sound that cannot belong together: the speeds stay empty, the raw numbers stay."""

    def check(self, syllables: int, windows: int):
        return run(self.wav([(windows, 0.5)]), self.script("가" * syllables))

    def test_3000_syllables_in_5_seconds_and_20_in_60_seconds_give_no_speed(self) -> None:
        for syllables, windows in ((3000, 250), (20, 3000)):
            with self.subTest(syllables=syllables):
                code, answer, _ = self.check(syllables, windows)
                pace = answer["numbers"]["pace"]
                self.assertEqual(code, 0)
                self.assertEqual(answer["numbers"]["causes"].count("script_audio_mismatch"), 1)
                self.assertIsNone(pace["syllables_per_second_whole_file"])
                self.assertIsNone(pace["syllables_per_second_with_pauses"])
                self.assertEqual(pace["script_syllables"], syllables)
                self.assertEqual(pace["audio_seconds"], windows / 50)
                self.assertIn({"id": 1, "what": "audio", "reason": "unknown_value", "how": "measured_only"},
                              answer["unseen_report"]["unseen_items"])

    def test_the_limits_of_a_person_are_inside(self) -> None:
        for syllables, expected in ((100, 1.0), (1200, 12.0)):
            with self.subTest(syllables=syllables):
                _, answer, _ = self.check(syllables, 5000)
                self.assertEqual(answer["numbers"]["pace"]["syllables_per_second_whole_file"], expected)
        for syllables in (99, 1201):  # 0.99 and 12.01 per second
            with self.subTest(syllables=syllables):
                _, answer, _ = self.check(syllables, 5000)
                self.assertIsNone(answer["numbers"]["pace"]["syllables_per_second_whole_file"])

    def test_a_script_without_countable_letters(self) -> None:
        code, answer, _ = self.check(0, 250)
        self.assertEqual(code, 0)
        self.assertIn("script_no_countable", answer["numbers"]["causes"])
        self.assertIn({"id": 2, "what": "text", "reason": "unknown_value", "how": "not_checked"},
                      answer["unseen_report"]["unseen_items"])


class ScriptCountTests(unittest.TestCase):

    def test_hangul_letters_are_syllables_and_the_rest_is_only_counted_apart(self) -> None:
        got = mod.count_script("안녕하세요, 2026년 CAD 도면 ㄱㅏ 100%. 终")
        self.assertEqual(got["syllables"], 8)  # 안녕하세요 + 년 + 도면
        self.assertEqual(got["uncounted"], {"digits": 7, "latin": 3, "jamo": 2, "other": 1})  # % and . are ignored

    def test_a_script_typed_as_separate_jamo_counts_the_same(self) -> None:
        import unicodedata
        text = "안녕하세요 감사합니다"
        self.assertEqual(mod.count_script(unicodedata.normalize("NFD", text))["syllables"], 10)
        self.assertEqual(mod.count_script(text)["syllables"], 10)

    def test_each_supported_bracket_pair_counts_inside_apart(self) -> None:
        for opener, closer in (("(", ")"), ("[", "]"), ("\uff08", "\uff09"), ("\uff3b", "\uff3d"), ("\u3010", "\u3011"),
                               ("\u300c", "\u300d"), ("\u300e", "\u300f")):
            with self.subTest(opener=opener):
                got = mod.count_script(f"가나{opener}다라마{closer}바")
                self.assertEqual((got["syllables"], got["bracket_syllables"], got["balanced"]), (6, 3, True))

    def test_nested_brackets_and_other_brackets_that_are_not_in_the_closed_list(self) -> None:
        got = mod.count_script("가(나[다]라)마")
        self.assertEqual((got["syllables"], got["bracket_syllables"]), (5, 3))
        got = mod.count_script("가{나}다<라>마")  # {} and <> are not brackets of this program
        self.assertEqual((got["syllables"], got["bracket_syllables"], got["balanced"]), (5, 0, True))

    def test_unbalanced_brackets_empty_the_bracket_numbers(self) -> None:
        for text in ("가나)다", "가(나다", "가(나]다", "가((나)다"):
            with self.subTest(text=text):
                got = mod.count_script(text)
                self.assertIs(got["balanced"], False)
                self.assertIsNone(got["bracket_syllables"])

    def test_the_excluded_speed_is_empty_when_the_brackets_do_not_match(self) -> None:
        script = mod.count_script("가나다(라마")
        block, causes = mod.pace_numbers(script, {"levels": [], "window_frames": 160, "rate": 8000, "channels": 1,
                                                  "frames": 8000 * 3}, None)
        self.assertEqual(block["syllables_per_second_whole_file"], 1.667)
        self.assertIsNone(block["syllables_per_second_whole_file_excl_brackets"])
        self.assertEqual(causes, [])

    def test_the_uncounted_ratio_is_printed_and_over_5_percent_only_warns(self) -> None:
        got = mod.count_script("가나다라마바사아자차" + "12345")
        self.assertEqual(got["uncounted_ratio"], 0.333)
        report, _ = mod.build_pace_report(("a.wav", "b.txt"), (1, 1), got, None)
        self.assertIn("script_has_uncounted_text", report["limits"])
        self.assertEqual(report["numbers"]["pace"]["script_uncounted_ratio"], 0.333)
        report, _ = mod.build_pace_report(("a.wav", "b.txt"), (1, 1), mod.count_script("가" * 100), None)
        self.assertNotIn("script_has_uncounted_text", report["limits"])
        self.assertEqual(report["numbers"]["pace"]["script_uncounted_ratio"], 0.0)

    def test_utf8_bom_is_allowed_and_other_bytes_are_not_text(self) -> None:
        self.assertEqual(mod.decode_script(b"\xef\xbb\xbf\xea\xb0\x80"), "가")
        self.assertIsNone(mod.decode_script("한글".encode("cp949")))
        self.assertIsNone(mod.decode_script(b"abc\x00def"))


class OutputShapeTests(Base):

    def answer(self):
        return run(self.wav(slow_plan()), self.script("가" * 343))[1]

    def test_the_unseen_report_has_the_six_fields_of_the_format_and_nothing_else(self) -> None:
        report = self.answer()["unseen_report"]
        self.assertEqual(sorted(report), ["contradictions_total", "coverage", "schema", "unreviewed_total",
                                          "unseen_items", "unseen_total"])
        self.assertEqual(report["schema"], 1)
        self.assertIsNone(report["unreviewed_total"])  # the program does not know how many items were meant
        self.assertEqual(report["contradictions_total"], 0)
        self.assertEqual(report["coverage"], "incomplete")
        self.assertEqual(report["unseen_total"], len(report["unseen_items"]))
        self.assertGreaterEqual(report["unseen_total"], 1)  # a success is never "nothing unseen"

    def test_every_item_has_four_fields_from_the_closed_lists_and_none_twice(self) -> None:
        items = self.answer()["unseen_report"]["unseen_items"]
        seen = set()
        for item in items:
            self.assertEqual(sorted(item), ["how", "id", "reason", "what"])
            self.assertIn(item["reason"], CANON_REASONS)
            self.assertIn(item["what"], CANON_WHAT)
            self.assertIn(item["how"], CANON_HOW)
            self.assertNotIn((item["id"], item["reason"]), seen)
            seen.add((item["id"], item["reason"]))
        self.assertIn({"id": 1, "what": "audio", "reason": "audio_not_heard", "how": "measured_only"}, items)
        self.assertIn({"id": 1, "what": "audio", "reason": "measured_only", "how": "measured_only"}, items)

    def test_the_reasons_this_program_may_print_are_a_subset_of_the_13(self) -> None:
        self.assertTrue(set(mod.REASONS) <= CANON_REASONS)
        self.assertNotIn("drawing_unread", mod.REASONS)

    def test_the_sound_item_is_never_seen(self) -> None:
        # a measured file always leaves at least the "not heard" entry: no pass can be made out of this answer
        self.assertTrue(any(item["reason"] == "audio_not_heard" for item in self.answer()["unseen_report"]["unseen_items"]))

    def test_measured_and_unmeasured_name_all_four_items(self) -> None:
        answer = self.answer()
        self.assertEqual(sorted(answer["measured"] + answer["unmeasured"]), sorted(mod.MEASURED_ITEMS))
        self.assertEqual(answer["measured"], list(mod.MEASURED_ITEMS))

    def test_inputs_show_file_names_and_sizes_only(self) -> None:
        folder = self.dir / "SECRETFOLDER"
        folder.mkdir()
        audio = folder / "voice.wav"
        make_wav(audio, slow_plan())
        script = folder / "s\u00e4tze.txt"
        script.write_text("가" * 343, encoding="utf-8")
        code, answer, err = run(audio, script)
        raw = json.dumps(answer)
        self.assertEqual((code, err), (0, ""))
        self.assertNotIn("SECRETFOLDER", raw)
        self.assertNotIn(str(self.dir), raw)
        self.assertEqual(answer["inputs"][0], {"id": 1, "role": "audio", "name": "voice.wav", "bytes": audio.stat().st_size})
        self.assertEqual(answer["inputs"][1]["name"], "s\u00e4tze.txt")
        self.assertNotIn("avcheck-", raw)
        self.assertEqual(mod.shown_name("C:\\a\\b\x07c.txt"), "b?c.txt")

    def test_the_output_is_one_line_of_plain_ascii(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            mod.main(["pace", "--audio", str(self.wav(slow_plan())), "--script", str(self.script("가" * 343, "대본.txt"))])
        text = out.getvalue()
        self.assertTrue(text.isascii())
        self.assertEqual(text.count("\n"), 1)


class RefusalTests(Base):

    def refused(self, audio, script, cause: str) -> None:
        code, answer, err = run(audio, script)
        self.assertEqual(code, 2)
        self.assertEqual(err, "")
        self.assertEqual(answer, {"schema": 1, "tool": "av_check", "command": "pace", "error": "input_rejected",
                                  "cause": cause})
        self.assertIn(cause, mod.REFUSALS)

    def test_paths_that_are_not_allowed(self) -> None:
        good_wav, good_txt = self.wav([(100, 0.5)]), self.script()
        cases = (("relative.wav", good_txt, "path_not_absolute"),
                 ("\\\\server\\share\\a.wav", good_txt, "unc_rejected"),
                 ("//server/share/a.wav", good_txt, "unc_rejected"),
                 (str(self.dir / "x" / ".." / "voice.wav"), good_txt, "dotdot"),
                 (str(self.dir / "nul.wav"), good_txt, "device_name"),
                 (str(self.dir / ("a" * 300 + ".wav")), good_txt, "path_too_long"),
                 (str(self.dir / "a|b.wav"), good_txt, "path_chars"),
                 (str(self.dir / "voice.wav."), good_txt, "path_chars"),
                 (str(self.dir / "voice.mp3"), good_txt, "extension_not_allowed"),
                 (str(self.dir / "-i.wav"), good_txt, "missing_file"),
                 (good_wav, str(self.dir / "script.md"), "extension_not_allowed"),
                 (good_wav, "", "path_not_absolute"),
                 (self.dir, good_txt, "extension_not_allowed"))
        for audio, script, cause in cases:
            with self.subTest(audio=str(audio)[-30:], cause=cause):
                self.refused(audio, script, cause)

    def test_a_folder_named_like_a_file_is_not_a_regular_file(self) -> None:
        folder = self.dir / "folder.wav"
        folder.mkdir()
        self.refused(folder, self.script(), "not_regular_file")

    def test_a_link_on_the_way_is_refused(self) -> None:
        real = self.dir / "real"
        real.mkdir()
        make_wav(real / "voice.wav", [(100, 0.5)])
        link = self.dir / "link"
        try:
            if os.name == "nt":
                made = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(real)], capture_output=True,
                                      check=False).returncode == 0
            else:
                os.symlink(real, link)
                made = True
        except OSError:
            made = False
        if not made:
            self.skipTest("this system did not allow a link to be made")
        if os.name == "nt":
            self.addCleanup(subprocess.run, ["cmd", "/c", "rmdir", str(link)], capture_output=True, check=False)
        self.refused(link / "voice.wav", self.script(), "link_rejected")

    def test_a_file_that_is_not_a_wav_is_refused_before_it_is_read_as_one(self) -> None:
        for name, body in (("list.wav", b"#EXTM3U\nhttp://example.invalid/x.ts\n"), ("empty.wav", b""),
                           ("one.wav", b"R"), ("concat.wav", b"ffconcat version 1.0\nfile 'x.wav'\n")):
            with self.subTest(name=name):
                path = self.dir / name
                path.write_bytes(body)
                self.refused(path, self.script(), "format_not_recognized")

    def test_size_limits(self) -> None:
        with mock.patch.object(mod, "MAX_SCRIPT_BYTES", 10):
            self.refused(self.wav([(100, 0.5)]), self.script("가" * 10), "over_size_limit")
        with mock.patch.object(mod, "MAX_WAV_BYTES", 100):
            self.refused(self.wav([(100, 0.5)]), self.script(), "over_size_limit")
        with mock.patch.object(mod, "MAX_AUDIO_SECONDS", 1):
            self.refused(self.wav([(100, 0.5)]), self.script(), "over_size_limit")

    def test_the_same_file_twice_is_refused(self) -> None:
        wav = self.wav([(100, 0.5)])
        twin = self.dir / "twin.txt"
        try:
            os.link(wav, twin)
        except OSError:
            self.skipTest("this system did not allow a hard link")
        self.refused(wav, twin, "inputs_same_file")

    def test_a_bad_command_line_repeats_nothing(self) -> None:
        for words in (["pace"], ["pace", "--audio", "SECRETWORD"], ["unknown", "SECRETWORD"], [], ["pace", "--bogus", "SECRETWORD"]):
            with self.subTest(words=words):
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = mod.main(words)
                self.assertEqual(code, 2)
                self.assertNotIn("SECRETWORD", out.getvalue() + err.getvalue())
                self.assertEqual(json.loads(out.getvalue())["cause"], "usage")

    def test_an_unexpected_failure_is_one_fixed_cause(self) -> None:
        with mock.patch.object(mod, "read_levels", side_effect=RuntimeError("SECRETWORD C:\\Users\\x")):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = mod.main(["pace", "--audio", str(self.wav([(100, 0.5)])), "--script", str(self.script())])
        self.assertEqual(code, 2)
        self.assertNotIn("SECRETWORD", out.getvalue())
        self.assertEqual(json.loads(out.getvalue())["cause"], "internal")


class Stopped(io.StringIO):
    """Takes the text and is stopped when it is flushed, the first `times` flushes."""

    def __init__(self, error: type[BaseException], times: int) -> None:
        super().__init__()
        self.error, self.times = error, times

    def flush(self) -> None:
        if self.times > 0:
            self.times -= 1
            raise self.error()


class StoppedOutputTests(Base):
    """Nothing follows an answer that was stopped while it went out (Ctrl+C, a reader that is gone)."""

    def words(self) -> list[str]:
        return ["pace", "--audio", str(self.wav(slow_plan())), "--script", str(self.script("가" * 343))]

    def go(self, words: list[str], error: type[BaseException], times: int) -> tuple[int, str, str]:
        out, err = Stopped(error, times), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = mod.main(words)
            except KeyboardInterrupt:  # it must not reach the test runner: that would end the whole run
                self.fail("Ctrl+C escaped from the program")
        return code, out.getvalue(), err.getvalue()

    def test_no_refusal_is_added_after_a_report_that_was_stopped(self) -> None:
        words = self.words()
        for error in (KeyboardInterrupt, BrokenPipeError):
            for times in (1, 99):
                with self.subTest(error=error.__name__, times=times):
                    code, out, err = self.go(words, error, times)
                    self.assertEqual((code, err, out.count("\n")), (2, "", 1))
                    self.assertNotIn("input_rejected", out)

    def test_a_refusal_line_that_is_stopped_is_not_sent_again_and_nothing_escapes(self) -> None:
        for error in (KeyboardInterrupt, BrokenPipeError):
            with self.subTest(error=error.__name__):
                code, out, err = self.go(["pace", "--audio", "relative.wav", "--script", "relative.txt"], error, 99)
                self.assertEqual((code, err, out.count("\n")), (2, "", 1))

    def test_a_stop_before_the_answer_is_still_named_also_after_a_stopped_run(self) -> None:
        words = self.words()
        self.go(words, KeyboardInterrupt, 1)
        with mock.patch.object(mod, "read_levels", side_effect=KeyboardInterrupt):
            code, out, err = self.go(words, KeyboardInterrupt, 0)
        self.assertEqual((code, err, json.loads(out)["cause"]), (2, "", "interrupted"))

    def test_a_reader_that_is_gone_gets_exit_2_and_no_other_text(self) -> None:
        words = self.words()
        read_end, write_end = os.pipe()
        os.close(read_end)  # closed before the program starts: its first flush fails
        try:
            done = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), *words], stdin=subprocess.DEVNULL,
                                  stdout=write_end, stderr=subprocess.PIPE, check=False, timeout=60, cwd=self.dir)
        finally:
            os.close(write_end)
        self.assertEqual((done.returncode, done.stderr), (2, b""))


class WritesNothingTests(Base):

    def listing(self) -> list[str]:
        return sorted(str(path.relative_to(self.dir)) for path in self.dir.rglob("*"))

    def test_no_new_file_for_a_success_a_refusal_and_a_failure_to_measure(self) -> None:
        wav, good = self.wav(slow_plan()), self.script("가" * 343)
        junk = self.dir / "junk.wav"
        junk.write_bytes(b"RIFF\x00\x00\x00\x00WAVEfmt \x10\x00\x00\x00" + b"\x00" * 40)
        before = self.listing()
        for audio, script in ((wav, good), (self.dir / "missing.wav", good), (junk, good)):
            run(audio, script)
            self.assertEqual(self.listing(), before)

    def test_the_command_line_run_leaves_no_python_cache_and_prints_json_only(self) -> None:
        wav, good = self.wav(slow_plan()), self.script("가" * 343)
        cache = SCRIPT_DIR / "__pycache__"
        existed = cache.exists()
        done = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), "pace", "--audio", str(wav), "--script",
                               str(good)], capture_output=True, text=True, encoding="utf-8", check=False, cwd=self.dir)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertEqual(json.loads(done.stdout)["tool"], "av_check")
        self.assertEqual(cache.exists(), existed)

    def test_help_prints_and_exits_zero(self) -> None:
        done = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), "-h"], capture_output=True, text=True,
                              encoding="utf-8", check=False)
        self.assertEqual(done.returncode, 0)
        self.assertIn("pace", done.stdout)

    def test_the_program_uses_no_network_and_no_other_program(self) -> None:
        source = SCRIPT.read_text(encoding="utf-8")
        for word in ("import socket", "import urllib", "import http", "import requests", "os.system", "import ftplib",
                     "shell=True", "from subprocess"):
            self.assertNotIn(word, source)
        # since AV-CHECK B1 one other program may be started (the ffmpeg of the user), at exactly one place, without a shell
        self.assertEqual(source.count("subprocess.Popen("), 1)
        self.assertEqual(source.count("shell=False"), 1)
        self.assertEqual(run_findings(source), [])

    def test_the_finder_of_ways_to_start_a_program_finds_them(self) -> None:
        """The check above is only worth something if it sees every other way. Each snippet is a wrong program."""
        base = SCRIPT.read_text(encoding="utf-8")
        wrong = ("subprocess.run(['x'])", "subprocess.check_output(['x'])", "subprocess.call(['x'])", "os.system('x')",
                 "os.popen('x')", "os.execv('x', [])", "os.spawnl(0, 'x')", "os.startfile('x')", "ctypes.windll.shell32.ShellExecuteW(0)",
                 "ctypes.CDLL('x')", "eval('1')", "exec('1')", "__import__('subprocess')", "getattr(os, 'system')('x')",
                 "getattr(subprocess, 'run')(['x'])", "importlib.import_module('subprocess')", "compile('1', 'x', 'eval')")
        for snippet in wrong:
            with self.subTest(snippet=snippet):
                self.assertTrue(run_findings(base + "\n\ndef sneaky():\n    " + snippet + "\n"), snippet)
        for line in ("import multiprocessing", "import pty", "import webbrowser", "import runpy", "import code", "import asyncio",
                     "import shlex", "import importlib", "from os import system", "from subprocess import run", "import io", "import PIL",
                     "from io import FileIO", "from PIL import ImageGrab", "from io import BytesIO as buffer"):
            with self.subTest(line=line):
                self.assertTrue(run_findings(base + "\n" + line + "\n"), line)
        # a second place that starts a program, even a plain Popen call in another function
        self.assertTrue(run_findings(base + "\n\ndef sneaky():\n    return subprocess.Popen(['x'], shell=False)\n"))
        # `pace` must not reach the runner
        self.assertTrue(run_findings(base.replace("    audio, audio_status, audio_path = open_input(args.audio",
                                                  "    run_limited(['x'], 1, 1, 0)\n    audio, audio_status, audio_path = open_input(args.audio", 1)))

    def test_pace_never_calls_the_runner(self) -> None:
        import ast
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        names = {node.id for function in tree.body if isinstance(function, ast.FunctionDef) and function.name == "run_pace"
                 for node in ast.walk(function) if isinstance(node, ast.Name)}
        self.assertFalse(names & {"run_limited", "probe_duration", "check_ffmpeg", "ffmpeg_command", "ffmpeg_is_ffmpeg", "subprocess"})


if __name__ == "__main__":
    unittest.main()
