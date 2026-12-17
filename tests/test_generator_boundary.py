"""The consent boundary and the generator command recipes, checked with stand-in `codex` and `agy` programs.

Codex review 18 said the earlier tests only looked at wording. These run the real scripts with stand-ins first on the
PATH: if a script ever started a generator by itself, the stand-in would leave a marker file.
"""
from __future__ import annotations

import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "scripts" / "render_guard.py"
GENERATORS = ROOT / "skills" / "renderboss" / "generators.md"
SENTENCE = "Read prompt.txt in the current folder and follow it exactly."


def make_stand_ins(folder: Path, marker: Path) -> dict:
    """Programs named codex and agy that only record that they were started; returns an environment that finds them."""
    for name in ("codex", "agy"):
        (folder / f"{name}.cmd").write_text(f'@echo off\r\necho {name} >> "{marker}"\r\n', encoding="utf-8")
        script = folder / name
        script.write_text(f'#!/bin/sh\necho {name} >> "{marker}"\n', encoding="utf-8")
        script.chmod(0o755)
    env = dict(os.environ)
    env["PATH"] = str(folder) + os.pathsep + env.get("PATH", "")
    return env


def guard(env: dict, *arguments: object) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-X", "utf8", "-B", str(GUARD), *map(str, arguments)], env=env,
                          capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)


class ConsentBoundaryTests(unittest.TestCase):
    def test_prepare_and_finalize_never_start_a_generator_on_their_own(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            marker = root / "started.txt"
            env = make_stand_ins(root, marker)
            photo = root / "photo.png"
            Image.new("RGB", (800, 600), (120, 130, 140)).save(photo)
            out = root / "out"
            prepared = guard(env, "--prepare", "--image", photo, "--locked-subject", "two floors", "--style", "dusk sky",
                             "--out-dir", out, "--prefix", "t")
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            self.assertFalse(marker.exists(), "--prepare started a generator")
            generated = root / "generated.png"
            Image.new("RGB", (800, 600), (200, 100, 50)).save(generated)
            finalized = guard(env, "--finalize", "--job", out / "t_attempt1_job.json", "--output", generated)
            self.assertEqual(finalized.returncode, 0, finalized.stderr)
            self.assertFalse(marker.exists(), "--finalize started a generator")

    def test_the_stand_ins_really_record_a_start(self) -> None:
        """Guards the test above against passing for the wrong reason: a started stand-in must leave the marker."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            marker = root / "started.txt"
            env = make_stand_ins(root, marker)
            command = ["cmd", "/c", "codex"] if os.name == "nt" else ["codex"]
            subprocess.run(command, env=env, capture_output=True, check=False)
            self.assertTrue(marker.exists())
            self.assertIn("codex", marker.read_text(encoding="utf-8", errors="replace"))


class RecipeTests(unittest.TestCase):
    def commands(self) -> list:
        lines = [line for line in GENERATORS.read_text(encoding="utf-8").splitlines()
                 if line.startswith(("codex exec", "agy "))]
        self.assertEqual(len(lines), 2)
        return lines

    def test_a_work_folder_with_spaces_stays_one_argument(self) -> None:
        workdir = "D:/some one/My Work/render 01"
        codex = self.commands()[0].replace("<작업폴더>", workdir)
        self.assertNotIn("<", codex)
        tokens = shlex.split(codex)
        self.assertEqual(tokens[:2], ["codex", "exec"])
        for option, expected in (("-C", workdir), ("-i", workdir + "/input.jpg"), ("-o", workdir + "/last-message.txt")):
            with self.subTest(option=option):
                self.assertEqual(tokens[tokens.index(option) + 1], expected)
        # the reference copy follows the original (image 1, then references 2+) and is one argument too
        self.assertEqual(tokens[tokens.index("-i") + 2], workdir + "/ref1.jpg")
        self.assertEqual(tokens[-1], SENTENCE)
        self.assertEqual(len(tokens), 13)

    def test_the_instruction_never_travels_on_the_command_line(self) -> None:
        """Quotes or shell characters in the user's wording cannot change the command: only a fixed sentence is sent."""
        for line in self.commands():
            with self.subTest(command=line[:20]):
                tokens = shlex.split(line.replace("<작업폴더>", "C:/work"))
                self.assertEqual(tokens[-1], SENTENCE)
                self.assertIsNone(re.search(r"[`$;&|<>]", SENTENCE))
        agy = shlex.split(self.commands()[1])
        self.assertEqual(agy[:2], ["agy", "--sandbox"])
        self.assertIn("-p", agy)


if __name__ == "__main__":
    unittest.main()
