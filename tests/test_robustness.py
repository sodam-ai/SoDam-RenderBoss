"""Regression tests for malformed or hostile inputs: the CLIs must fail cleanly (exit 2, no traceback)."""

from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from typing import ClassVar

from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
RENDER_GUARD = SCRIPTS / "render_guard.py"
BUILTIN_GUARD = SCRIPTS / "builtin_guard.py"


def _chunk(kind: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + kind + data +
            struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))


def write_oversized_png(path: Path) -> None:
    """A tiny file whose header claims 30000x30000 pixels (Pillow's decompression-bomb guard must trip)."""
    header = struct.pack(">IIBBBBB", 30000, 30000, 8, 2, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", header) +
                     _chunk(b"IDAT", zlib.compress(b"")) + _chunk(b"IEND", b""))


def run(script: Path, *args: object, env: dict | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(script), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", check=False,
                          env={**os.environ, **env} if env else None)


class CleanFailureTests(unittest.TestCase):
    def assert_clean_failure(self, process: subprocess.CompletedProcess[str]) -> None:
        self.assertEqual(process.returncode, 2, process.stderr)
        self.assertNotIn("Traceback", process.stderr)

    def test_prepare_rejects_oversized_image_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            bomb = root / "bomb.png"
            write_oversized_png(bomb)
            self.assert_clean_failure(run(
                RENDER_GUARD, "--prepare", "--image", bomb, "--style", "s",
                "--locked-subject", "l", "--out-dir", root / "out"))

    def test_finalize_rejects_oversized_output_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            prepared = run(RENDER_GUARD, "--prepare", "--prompt", "p", "--out-dir", root / "out")
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            job = json.loads(prepared.stdout)["job_file"]
            bomb = root / "bomb.png"
            write_oversized_png(bomb)
            self.assert_clean_failure(run(RENDER_GUARD, "--finalize", "--job", job, "--output", bomb))

    def test_builtin_verify_rejects_malformed_job_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "result.png"
            Image.new("RGB", (160, 90), "gray").save(output)
            for name, content in (("empty_object", "{}"), ("list", "[]"),
                                  ("bad_ratio", json.dumps({"target_aspect_ratio": "9:5",
                                                            "requested_resolution": "2K"}))):
                with self.subTest(job=name):
                    job = root / f"{name}_job.json"
                    job.write_text(content, encoding="utf-8")
                    self.assert_clean_failure(run(BUILTIN_GUARD, "--verify", "--job", job,
                                                  "--output", output))

    def test_builtin_verify_rejects_oversized_output_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            prepared = run(BUILTIN_GUARD, "--prepare", "--prompt", "p", "--out-dir", root / "out")
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            job = json.loads(prepared.stdout)["job_file"]
            bomb = root / "bomb.png"
            write_oversized_png(bomb)
            self.assert_clean_failure(run(BUILTIN_GUARD, "--verify", "--job", job, "--output", bomb))


class ConsoleEncodingTests(unittest.TestCase):
    """A Korean Windows console is cp949: characters it cannot show (emoji, some Hanja) in a path must not crash."""

    CP949: ClassVar[dict[str, str]] = {"PYTHONIOENCODING": "cp949:strict", "PYTHONUTF8": "0"}
    UNPRINTABLE = chr(0x1F3E0)  # house emoji: not in cp949

    def test_clis_do_not_crash_when_the_console_cannot_show_a_path_character(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            out_dir = Path(folder) / ("폴더" + self.UNPRINTABLE + "x")
            for index, script in enumerate((RENDER_GUARD, BUILTIN_GUARD)):
                with self.subTest(script=script.name):
                    done = run(script, "--prepare", "--prompt", "a cabin", "--out-dir", out_dir,
                               "--prefix", f"enc{index}", env=self.CP949)
                    self.assertEqual(done.returncode, 0, done.stderr)
                    self.assertNotIn("Traceback", done.stderr)
                    self.assertIn("job_file", json.loads(done.stdout))

    def test_normal_korean_paths_are_still_printed_as_readable_text(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            out_dir = Path(folder) / "건축폴더"
            done = subprocess.run(
                [sys.executable, str(RENDER_GUARD), "--prepare", "--prompt", "a cabin", "--out-dir", str(out_dir),
                 "--prefix", "kor"],
                capture_output=True, text=True, encoding="cp949", check=False, env={**os.environ, **self.CP949})
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("건축폴더", done.stdout)


class InitWithoutPillowTests(unittest.TestCase):
    def test_init_with_install_disabled_fails_cleanly_when_pillow_is_missing(self) -> None:
        probe = subprocess.run([sys.executable, "-I", "-c", "import PIL"], capture_output=True, check=False)
        if probe.returncode == 0:
            self.skipTest("Pillow is visible in isolated mode on this machine")
        done = subprocess.run([sys.executable, "-I", str(RENDER_GUARD), "--init", "--no-install"],
                              capture_output=True, text=True, encoding="utf-8", check=False)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("Pillow is missing", done.stderr)
        self.assertNotIn("Traceback", done.stderr)


if __name__ == "__main__":
    unittest.main()
