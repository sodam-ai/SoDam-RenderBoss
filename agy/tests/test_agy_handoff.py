"""R-050: --print-agy-handoff only prints what the user does next; it never runs agy and never uses a risky flag."""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import inspect
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

from PIL import Image, PngImagePlugin

_ISOLATE = Path(__file__).resolve().parents[2] / "tests" / "edition_isolation.py"
exec(compile(_ISOLATE.read_bytes(), str(_ISOLATE), "exec"))  # noqa: S102 (our own file)

SCRIPT = Path(__file__).resolve().parents[1] / "plugins" / "sodam-renderboss" / "scripts" / "render_guard.py"
FORBIDDEN = ("--dangerously", "skip-permissions", "bypass", "--yolo", "danger-full-access", "approval_policy")


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), *args],
                          capture_output=True, text=True, encoding="utf-8", check=False)


def deep_png(kind: int, size: tuple[int, int] = (160, 100)) -> bytes:
    """A PNG with 16 bits per value (colour type 2 RGB, 4 gray+alpha, 6 RGBA), written by hand."""
    width, height = size
    channels = {2: 3, 4: 2, 6: 4}[kind]
    rows = b"".join(b"\0" + b"".join((x * 257 + 1).to_bytes(2, "big") * channels for x in range(width))
                    for _ in range(height))

    def chunk(name: bytes, body: bytes) -> bytes:
        return len(body).to_bytes(4, "big") + name + body + zlib.crc32(name + body).to_bytes(4, "big")

    header = width.to_bytes(4, "big") + height.to_bytes(4, "big") + bytes((16, kind, 0, 0, 0))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def load_module():
    sys.path.insert(0, str(SCRIPT.parent))
    try:
        spec = importlib.util.spec_from_file_location("render_guard_r050_probe", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(SCRIPT.parent))


class AgyHandoffTests(unittest.TestCase):
    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.root = Path(self._folder.name) / "한글 폴더 with space"
        self.root.mkdir()
        Image.new("RGB", (1600, 900), "white").save(self.root / "원본 사진.png")
        Image.new("RGB", (800, 450), "gray").save(self.root / "참고 1.png")

    def prepare(self, *images: str) -> Path:
        done = run("--prepare", "--image", *(str(self.root / name) for name in images), "--locked-subject", "Three floors",
                   "--style", "daylight", "--no-preview", "--out-dir", str(self.root / "out 폴더"), "--prefix", "t",
                   *(["--ref-role", "mood"] * (len(images) - 1)))
        self.assertEqual(done.returncode, 0, done.stderr)
        return self.root / "out 폴더" / "t_attempt1_job.json"

    def handoff(self, job: Path) -> tuple[subprocess.CompletedProcess, dict]:
        done = run("--print-agy-handoff", "--job", str(job))
        return done, (json.loads(done.stdout)["agy_handoff"] if done.returncode == 0 else {})

    def test_korean_and_spaced_paths_are_quoted_exactly(self) -> None:
        job = self.prepare("원본 사진.png", "참고 1.png")
        before = sorted(path.name for path in self.root.rglob("*"))
        done, info = self.handoff(job)
        self.assertEqual(done.returncode, 0, done.stderr)
        prompt_file = json.loads(job.read_text(encoding="utf-8"))["prompt_file"]
        folder = job.resolve().parent
        self.assertEqual(info["work_folder"], str(folder))
        self.assertIn(f'"{prompt_file}"', info["paste_text"])
        self.assertIn(f'1번 이미지는 패딩한 원본 "{folder / "t_attempt1_send" / "input_padded.png"}"', info["paste_text"])
        self.assertIn(f'2번 이미지는 참고 "{folder / "t_attempt1_send" / "ref1.png"}"', info["paste_text"])
        self.assertNotIn("참고 1.png", info["paste_text"])
        raw = folder / "t_attempt1_agy_raw.png"
        self.assertIn('저장해 주세요', info["paste_text"])
        self.assertIn(f'"{raw}"', info["paste_text"])
        final = folder / "t_attempt1_agy_result.png"
        self.assertEqual(info["generated_file"], str(raw))
        self.assertEqual(info["final_file"], str(final))
        self.assertTrue(info["finalize_command"].startswith(f"python '{SCRIPT.resolve()}' --finalize --job '{job.resolve()}'"))
        self.assertIn(f"--output '{final}'", info["finalize_command"])
        self.assertIn(f"--generated-image '{raw}'", info["finalize_command"])
        self.assertEqual(info["finalize_argv"][-4:], ["--output", str(final), "--generated-image", str(raw)])
        self.assertEqual(info["open_command"], "agy")
        self.assertIs(info["runs_agy"], False)
        self.assertEqual(before, sorted(path.name for path in self.root.rglob("*")), "printing the handoff writes nothing")

    def test_a_new_image_job_has_no_source_and_the_raw_file_is_the_final_one(self) -> None:
        done = run("--prepare", "--prompt", "a library", "--out-dir", str(self.root / "out"), "--prefix", "g", "--no-preview")
        self.assertEqual(done.returncode, 0, done.stderr)
        done, info = self.handoff(self.root / "out" / "g_attempt1_job.json")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(info["generated_file"], info["final_file"])
        self.assertNotIn("--generated-image", info["finalize_command"])
        self.assertIn("원본 이미지 없이 새로 그리기", info["paste_text"])
        self.assertEqual([item["name"] for item in info["commands"]], ["finalize"], "a new image is not padded")
        self.assertIn("비율은 16:9", info["paste_text"])
        for text in ("gray borders", "same framing", "패딩"):
            self.assertNotIn(text, info["paste_text"] + " ".join(info["steps"]))

    def test_no_risky_flag_or_approval_bypass_appears_anywhere(self) -> None:
        job = self.prepare("원본 사진.png")
        done = run("--print-agy-handoff", "--job", str(job))
        self.assertEqual(done.returncode, 0, done.stderr)
        for text in (done.stdout.lower(), done.stderr.lower()):
            for word in FORBIDDEN:
                self.assertNotIn(word.lower(), text)
        self.assertIn("승인", done.stdout)

    def test_the_handoff_runs_no_program(self) -> None:
        module = load_module()
        job = self.prepare("원본 사진.png")
        args = module.argparse.Namespace(job=job)
        blocked = mock.Mock(side_effect=AssertionError("a program was started"))
        names = ("run", "Popen", "call", "check_call", "check_output")
        with mock.patch.multiple(module.subprocess, **{name: blocked for name in names}), \
                mock.patch.object(os, "system", blocked), mock.patch.object(os, "execv", blocked), \
                mock.patch.object(os, "startfile", blocked, create=True), mock.patch.object(os, "popen", blocked):
            result = module.agy_handoff(args)
        blocked.assert_not_called()
        self.assertIs(result["agy_handoff"]["runs_agy"], False)
        source = inspect.getsource(module.agy_handoff) + inspect.getsource(module.quoted)
        for word in ("subprocess", "os.system", "Popen", "startfile", "execv", "spawn"):
            self.assertNotIn(word, source)

    def test_a_path_that_cannot_be_quoted_safely_is_refused(self) -> None:
        module = load_module()
        for bad in ('a"b', "a\nb"):
            with self.assertRaises(ValueError):
                module.quoted(bad)
        self.assertEqual(module.quoted("한글 경로/파일.png"), '"한글 경로/파일.png"')

    def test_a_reference_is_never_handed_over_as_the_original(self) -> None:
        """Without a usable copy (an older job, or a changed one) nothing is handed over."""
        job = self.prepare("원본 사진.png", "참고 1.png")
        written = json.loads(job.read_text(encoding="utf-8"))
        self.assertEqual(len(written["send_images"]), 2)
        note = PngImagePlugin.PngInfo()
        note.add_text("Source", "Z:\\RB-FAKE\\draft.skp")
        noted = job.parent / "noted.png"
        Image.new("RGB", (8, 8)).save(noted, pnginfo=note)
        copies = written["send_images"]
        older = {key: value for key, value in written.items() if key != "send_images"}
        cases = {"an older job": older,
                 "a file with words in it": {**written, "send_images": [copies[0], str(noted)]},
                 "a copy that is gone": {**written, "send_images": [copies[0], str(noted.with_name("gone.png"))]}}
        for name, changed in cases.items():
            with self.subTest(case=name):
                job.write_text(json.dumps(changed), encoding="utf-8")
                done, _ = self.handoff(job)
                self.assertEqual(done.returncode, 2, done.stdout)
                self.assertIn("Run --prepare again", done.stderr)
                self.assertEqual(done.stdout, "")

    def test_a_single_picture_job_is_handed_over_only_with_its_copy(self) -> None:
        job = self.prepare("원본 사진.png")  # no reference picture: the copy is still checked
        copy = Path(json.loads(job.read_text(encoding="utf-8"))["send_images"][0])
        made = copy.read_bytes()
        for name, data in (("gone", None), ("changed", (self.root / "참고 1.png").read_bytes())):
            with self.subTest(copy=name):
                if data is None:
                    copy.unlink()
                else:
                    copy.write_bytes(data)
                done, _ = self.handoff(job)
                self.assertEqual(done.returncode, 2, done.stdout)
                self.assertEqual(done.stdout, "")
                self.assertIn("Run --prepare again", done.stderr)
                copy.write_bytes(made)

    def test_no_attached_picture_carries_the_name_of_the_work(self) -> None:
        done = run("--prepare", "--image", str(self.root / "원본 사진.png"), str(self.root / "참고 1.png"), "--ref-role",
                   "mood", "--locked-subject", "x", "--style", "y", "--no-preview", "--out-dir", str(self.root / "o"),
                   "--prefix", "workname")
        self.assertEqual(done.returncode, 0, done.stderr)
        job = self.root / "o" / "workname_attempt1_job.json"
        done, info = self.handoff(job)
        self.assertEqual(done.returncode, 0, done.stderr)
        sent = json.loads(job.read_text(encoding="utf-8"))["send_images"]
        for attached in [info["input_file"], *sent[1:]]:
            self.assertNotIn("workname", Path(attached).name)

    def test_the_attached_picture_is_made_at_prepare_from_the_checked_copy(self) -> None:
        source = self.root / "원본 사진.png"
        picture = Image.new("RGB", (1000, 500))
        picture.putdata([((x * 7) % 256, (y * 5) % 256, (x + y) % 256) for y in range(500) for x in range(1000)])
        picture.save(source)
        job = self.prepare("원본 사진.png", "참고 1.png")
        written = json.loads(job.read_text(encoding="utf-8"))
        attached = written["tool_call"]["referenced_image_paths"]
        padded = job.resolve().parent / "t_attempt1_send" / "input_padded.png"
        self.assertEqual(attached, [str(padded), written["send_images"][1]])
        Image.new("RGB", (1000, 500), "red").save(source)  # the original changes after prepare
        done, info = self.handoff(job)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(info["input_file"], str(padded))
        self.assertNotIn("pad", [item["name"] for item in info["commands"]], "nothing is made again from the original")
        with Image.open(padded) as made:
            self.assertEqual(made.size, (1000, 562))
            self.assertEqual(made.crop((0, 31, 1000, 531)).tobytes(), picture.tobytes())
        self.assertEqual(written["send_files"][str(padded)], hashlib.sha256(padded.read_bytes()).hexdigest())
        unpadded = {**written, "tool_call": {**written["tool_call"], "referenced_image_paths": written["send_images"]},
                    "send_files": {path: digest for path, digest in written["send_files"].items() if path != str(padded)}}
        unpadded.pop("send_padded")
        for name, changed, altered in (("padded picture changed", written, (self.root / "참고 1.png").read_bytes()),
                                       ("padded picture left out of the job", unpadded, None)):
            with self.subTest(case=name):
                job.write_text(json.dumps(changed), encoding="utf-8")
                if altered:
                    padded.write_bytes(altered)
                for command in ("--print-agy-handoff", "--check-job"):
                    done = run(command, "--job", str(job))
                    self.assertEqual(done.returncode, 2, done.stdout)
                    self.assertEqual(done.stdout, "")
                    self.assertIn("Run --prepare again", done.stderr)

    def test_a_picture_whose_depth_or_frames_cannot_be_kept_stops_prepare(self) -> None:
        frames = [Image.new("RGB", (160, 100), "white"), Image.new("RGB", (160, 100), "black")]
        moving = io.BytesIO()
        frames[0].save(moving, "PNG", save_all=True, append_images=frames[1:])
        for name, data in (("rgb16.png", deep_png(2)), ("gray_alpha16.png", deep_png(4)), ("rgba16.png", deep_png(6)),
                           ("moving.png", moving.getvalue())):
            with self.subTest(picture=name):
                (self.root / name).write_bytes(data)
                out = self.root / f"out_{name}"
                done = run("--prepare", "--image", str(self.root / name), "--locked-subject", "x", "--style", "y",
                           "--out-dir", str(out), "--prefix", "t")
                self.assertEqual(done.returncode, 2, done.stdout)
                self.assertIn("아무것도 만들지 않았습니다", done.stderr)
                self.assertFalse(out.exists())

    def test_an_edit_without_its_own_restore_note_is_refused_before_anything_is_generated(self) -> None:
        job = self.prepare("원본 사진.png", "참고 1.png")
        written = job.read_text(encoding="utf-8")
        note = job.resolve().parent / "t_attempt1_send" / "input_padded.pad.json"
        good = note.read_bytes()
        mine = json.loads(good)
        # a note unpad would read without complaint, but of another canvas: the result would be cut in the wrong place
        other = {**mine, "padded": [1600, 1600], "box": [0, 350, 1600, 1250]}
        unrecorded = json.dumps({key: value for key, value in json.loads(written).items() if key != "pad"})
        cases = (("missing", None, written), ("empty", b"", written), ("cut off", good[:20], written),
                 ("not an object", b"[]", written), ("not text", b"\xff\xfe\x00", written),
                 ("fractions for pixels", json.dumps({**mine, "padded": [1600.0, 900.0]}).encode(), written),
                 ("another job's", json.dumps(other).encode(), written), ("job without the values", good, unrecorded))
        for name, data, text in cases:
            with self.subTest(case=name):
                job.write_text(text, encoding="utf-8")
                note.unlink(missing_ok=True)
                if data is not None:
                    note.write_bytes(data)
                for command in ("--print-agy-handoff", "--check-job"):
                    done = run(command, "--job", str(job))
                    self.assertEqual(done.returncode, 2, done.stdout)
                    self.assertEqual(done.stdout, "")
                    self.assertIn("input_padded.pad.json", done.stderr)
                    self.assertIn("Run --prepare again", done.stderr)
        job.write_text(written, encoding="utf-8")
        note.write_bytes(good)
        self.assertNotIn(str(note), json.loads(written)["send_files"], "the note is not a file to attach")
        for command in ("--print-agy-handoff", "--check-job"):
            done = run(command, "--job", str(job))
            self.assertEqual(done.returncode, 0, done.stderr)

    def test_the_skill_attaches_only_the_files_the_job_lists(self) -> None:
        skill = (SCRIPT.parents[1] / "skills" / "renderboss" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("tool_call.referenced_image_paths", skill)
        self.assertNotIn('agy_ratio.py>" pad', skill, "the attached picture is made by --prepare only")

    def test_an_edit_handoff_follows_the_padding_flow_of_the_skill(self) -> None:
        job = self.prepare("원본 사진.png", "참고 1.png")
        done, info = self.handoff(job)
        self.assertEqual(done.returncode, 0, done.stderr)
        names = [item["name"] for item in info["commands"]]
        self.assertEqual(names, ["unpad", "check", "finalize"])
        steps = info["steps"]
        position = {key: next(i for i, text in enumerate(steps) if key in text) for key in ("agy", "붙여 넣", "'unpad'", "'check'", "'finalize'")}
        self.assertEqual(list(position.values()), sorted(position.values()), "open agy, paste, unpad, check, finalize in this order")
        self.assertEqual(len(set(position.values())), 5)
        ratio = json.loads(job.read_text(encoding="utf-8"))["target_aspect_ratio"]
        paste = info["paste_text"]
        self.assertIn(f"비율은 {ratio}", paste)
        for phrase in ("same framing", "no zoom", "no crop", "no shift", "keep the gray borders"):
            self.assertIn(phrase, paste)
        self.assertEqual(info["input_file"], str(job.resolve().parent / "t_attempt1_send" / "input_padded.png"))
        self.assertTrue(paste.index("1번 이미지는 패딩한 원본") < paste.index("2번 이미지는 참고"))
        unpad, check, finalize = (item["argv"] for item in info["commands"])
        original = str((self.root / "원본 사진.png").resolve())
        self.assertTrue(Path(info["input_file"]).is_file(), "the picture to attach is there before the handoff")
        self.assertEqual(unpad[2:], ["unpad", "--result", info["generated_file"], "--pad-info",
                                     str(job.resolve().parent / "t_attempt1_send" / "input_padded.pad.json"), "--out", info["final_file"]])
        self.assertEqual(check[2:], ["check", "--original", original, "--candidate", info["final_file"]])
        self.assertEqual(finalize[-2:], ["--generated-image", info["generated_file"]])
        joined = " ".join(steps)
        self.assertIn("종료코드 3", joined)
        self.assertIn("finalize 하지 말고", joined)

    def test_a_masked_edit_stops_before_finalize_when_the_alignment_check_fails(self) -> None:
        mask = Image.new("RGBA", (1600, 900), (0, 0, 0, 255))
        mask.putpixel((0, 0), (0, 0, 0, 0))
        mask.save(self.root / "mask.png")
        done = run("--prepare", "--image", str(self.root / "원본 사진.png"), "--mask", str(self.root / "mask.png"), "--locked-subject", "x",
                   "--style", "y", "--no-preview", "--out-dir", str(self.root / "m"), "--prefix", "t")
        self.assertEqual(done.returncode, 0, done.stderr)
        done, info = self.handoff(self.root / "m" / "t_attempt1_job.json")
        self.assertEqual(done.returncode, 0, done.stderr)
        check = next(item for item in info["commands"] if item["name"] == "check")["argv"]
        self.assertIn("--mask", check)
        self.assertTrue(any("종료코드가 4" in text and "finalize 하지 말고" in text for text in info["steps"]))

    def test_shell_commands_keep_dollar_backtick_and_single_quotes_literal_in_powershell(self) -> None:
        module = load_module()
        self.assertEqual(module.ps("a'b"), "'a''b'")
        self.assertEqual(module.ps("$HOME `n"), "'$HOME `n'")
        self.assertEqual(module.ps("a\u2018b\u2019c"), "'a\u2018\u2018b\u2019\u2019c'")
        with self.assertRaises(ValueError):
            module.ps('a"b')
        folder = self.root / "dir $x `y 'z'"
        folder.mkdir()
        Image.new("RGB", (1600, 900), "white").save(folder / "원본 $a.png")
        done = run("--prepare", "--image", str(folder / "원본 $a.png"), "--locked-subject", "x", "--style", "y", "--no-preview",
                   "--out-dir", str(folder / "o"), "--prefix", "t")
        self.assertEqual(done.returncode, 0, done.stderr)
        done, info = self.handoff(folder / "o" / "t_attempt1_job.json")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("dir $x `y ''z''", info["commands"][0]["powershell"])
        self.assertIn("Set-Location -LiteralPath", " ".join(info["steps"]))
        powershell = shutil.which("powershell")
        if not powershell:
            self.skipTest("Windows PowerShell is not available to parse the commands")
        script = ("$t=$null;$e=$null;$ast=[System.Management.Automation.Language.Parser]::ParseInput($env:R050_LINE,[ref]$t,[ref]$e);"
                  "$bad=@($ast.FindAll({param($n) $n -is [System.Management.Automation.Language.VariableExpressionAst] -or "
                  "$n -is [System.Management.Automation.Language.ExpandableStringExpressionAst] -or "
                  "$n -is [System.Management.Automation.Language.SubExpressionAst]},$true)).Count;"
                  "$q=@($ast.FindAll({param($n) $n -is [System.Management.Automation.Language.StringConstantExpressionAst] -and "
                  "$n.StringConstantType -eq 'SingleQuoted'},$true)|ForEach-Object{$_.Value});"
                  "[Console]::OutputEncoding=[Text.Encoding]::UTF8;(@{errors=$e.Count;bad=$bad;quoted=$q}|ConvertTo-Json -Compress)")
        for item in info["commands"]:
            with self.subTest(command=item["name"]):
                parsed = subprocess.run([powershell, "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True, text=True,
                                        encoding="utf-8", check=False, env={**os.environ, "R050_LINE": item["powershell"]})
                self.assertEqual(parsed.returncode, 0, parsed.stderr)
                result = json.loads(parsed.stdout)
                self.assertEqual((result["errors"], result["bad"]), (0, 0), "nothing is expanded or run by PowerShell")
                quoted_values = result["quoted"] if isinstance(result["quoted"], list) else [result["quoted"]]
                self.assertEqual(quoted_values, [word for word in item["argv"][1:] if not word.startswith("--") and word not in ("pad", "unpad", "check")])

    def missing_pillow(self, *argv: str) -> tuple[object, int]:
        """Run the start-up check as if Pillow were missing (argv as sys.argv: program name first); count pip calls."""
        module = load_module()
        with mock.patch.object(module.subprocess, "check_call", side_effect=subprocess.CalledProcessError(1, ["pip"])) as pip:
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    module.ensure_pillow(["render_guard.py", *argv], module="r050_no_such_module")
                outcome = None
            except SystemExit as exc:
                outcome = exc.code
        return outcome, pip.call_count

    def test_init_with_another_action_is_refused_before_anything_is_installed(self) -> None:
        for argv in (["--print-agy-handoff", "--init"], ["--init", "--print-agy-handoff", "--job", "x"], ["--init", "--prepare"],
                     ["--init", "--print-agy"], ["--init", "--print-agy-handoff"], ["--print-agy", "--init"], ["--init", "--fin"]):
            with self.subTest(argv=argv):
                outcome, calls = self.missing_pillow(*argv)
                self.assertEqual((outcome, calls), (2, 0), "refused by the one argument parse, pip never started")
        done = run("--print-agy-handoff", "--init")
        self.assertEqual(done.returncode, 2)
        self.assertIn("not allowed with", done.stderr)

    def test_without_pillow_only_a_valid_standalone_init_installs(self) -> None:
        outcome, calls = self.missing_pillow("--init")
        self.assertEqual(calls, 1)
        self.assertIn("Pillow could not be installed", str(outcome))
        for argv in (["--init", "--no-install"], ["--print-agy-handoff"], ["--print-agy-handoff", "--job", "x"], ["--list-formats"], []):
            with self.subTest(argv=argv):
                outcome, calls = self.missing_pillow(*argv)
                self.assertEqual(calls, 0)
                self.assertTrue(outcome == 2 or "Pillow is missing" in str(outcome), outcome)

    def test_init_is_a_closed_set_for_every_option_with_a_right_or_wrong_value(self) -> None:
        """Every option the parser has (taken from its own action list) given with --init is refused before pip."""
        module = load_module()
        options = [action for action in module.build_parser()._actions if action.option_strings and action.dest not in ("help", "init", "no_install")]
        self.assertGreater(len(options), 25, "the option list was really read from the parser")
        checked = 0
        for action in options:
            flag = action.option_strings[0]
            if action.nargs == 0:
                values = [[]]
            else:
                good = next((c for c in (action.choices or ()) if c != action.default), None)
                if good is None:
                    good = "7" if action.type is int else "v"
                values = [[good], ["not-a-valid-value"]]
                if action.default not in (None, []):
                    values.append([str(action.default)])  # the default value given explicitly
            for value in values:
                with self.subTest(option=flag, value=value):
                    for order in (["--init", flag, *value], [flag, *value, "--init"]):
                        outcome, calls = self.missing_pillow(*order)
                        self.assertEqual((outcome, calls), (2, 0))
                        checked += 1
                    if len(value) == 1 and flag.startswith("--"):
                        outcome, calls = self.missing_pillow(f"{flag}={value[0]}", "--init")
                        self.assertEqual((outcome, calls), (2, 0), "the --option=value form too")
                        checked += 1
        self.assertGreater(checked, 150)
        for argv in (["--init", "--aspect-ratio", "auto"], ["--resolution=2K", "--init"], ["--init", "--attempt", "1"],
                     ["--init", "--attempt=1"], ["--init", "stray"], ["--init", "--no-install", "--prefix", "render_guard"]):
            with self.subTest(explicit_default=argv):
                self.assertEqual(self.missing_pillow(*argv), (2, 0))
        outcome, calls = self.missing_pillow("--init", "--help")
        self.assertEqual((outcome, calls), (0, 0), "--help is answered by argparse, pip never starts")
        outcome, calls = self.missing_pillow("--init")
        self.assertEqual(calls, 1)
        outcome, calls = self.missing_pillow("--init", "--no-install")
        self.assertEqual(calls, 0)
        outcome, calls = self.missing_pillow("--no-install", "--init", "--aspect-ratio", "invalid")
        self.assertEqual((outcome, calls), (2, 0))

    def test_init_with_a_render_option_is_refused_the_same_way_with_pillow_present(self) -> None:
        for extra in (["--aspect-ratio", "invalid"], ["--aspect-ratio", "16:9"], ["--prefix", "x"]):
            with self.subTest(extra=extra):
                done = run("--init", *extra)
                self.assertEqual(done.returncode, 2)
                self.assertRegex(done.stderr, "not allowed with argument --init|invalid choice")
        self.assertEqual(run("--init", "--no-install").returncode, 0)

    def test_abbreviated_option_names_are_not_accepted(self) -> None:
        done = run("--print-agy", "--job", "x")
        self.assertEqual(done.returncode, 2)
        self.assertRegex(done.stderr, "is required|unrecognized arguments")

    def test_job_is_required_and_must_be_a_renderboss_job(self) -> None:
        self.assertEqual(run("--print-agy-handoff").returncode, 2)
        bad = self.root / "bad_job.json"
        bad.write_text('{"mode": "edit"}', encoding="utf-8")
        done = run("--print-agy-handoff", "--job", str(bad))
        self.assertEqual(done.returncode, 2)
        self.assertIn("not a RenderBoss job", done.stderr)


if __name__ == "__main__":
    unittest.main()
