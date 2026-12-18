"""R-050: --print-agy-handoff only prints what the user does next; it never runs agy and never uses a risky flag."""

from __future__ import annotations

import importlib.util
import inspect
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

SCRIPT = Path(__file__).resolve().parents[1] / "plugins" / "sodam-renderboss" / "scripts" / "render_guard.py"
FORBIDDEN = ("--dangerously", "skip-permissions", "bypass", "--yolo", "danger-full-access", "approval_policy")


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), *args],
                          capture_output=True, text=True, encoding="utf-8", check=False)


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
        self.assertIn(f'원본=1번 이미지 "{(self.root / "원본 사진.png").resolve()}"', info["paste_text"])
        self.assertIn(f'참고=2번 이미지 "{(self.root / "참고 1.png").resolve()}"', info["paste_text"])
        raw = folder / "t_attempt1_agy_raw.png"
        self.assertIn('저장해 주세요', info["paste_text"])
        self.assertIn(f'"{raw}"', info["paste_text"])
        final = folder / "t_attempt1_agy_result.png"
        self.assertEqual(info["generated_file"], str(raw))
        self.assertEqual(info["final_file"], str(final))
        self.assertTrue(info["finalize_command"].startswith(f'python "{SCRIPT.resolve()}" --finalize --job "{job.resolve()}"'))
        self.assertIn(f'--output "{final}"', info["finalize_command"])
        self.assertIn(f'--generated-image "{raw}"', info["finalize_command"])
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

    def test_job_is_required_and_must_be_a_renderboss_job(self) -> None:
        self.assertEqual(run("--print-agy-handoff").returncode, 2)
        bad = self.root / "bad_job.json"
        bad.write_text('{"mode": "edit"}', encoding="utf-8")
        done = run("--print-agy-handoff", "--job", str(bad))
        self.assertEqual(done.returncode, 2)
        self.assertIn("not a RenderBoss job", done.stderr)


if __name__ == "__main__":
    unittest.main()
