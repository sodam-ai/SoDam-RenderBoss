"""Regression tests for malformed or hostile inputs: the CLIs must fail cleanly (exit 2, no traceback)."""

from __future__ import annotations

import json
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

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


def run(script: Path, *args: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(script), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", check=False)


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


if __name__ == "__main__":
    unittest.main()
