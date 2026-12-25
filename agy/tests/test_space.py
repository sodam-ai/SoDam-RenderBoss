"""R-072: --space interior|exterior on --prepare (the same file in tests/, codex/tests/ and agy/tests/).

GOLDEN holds the sha256 of the instruction file that main 9fb0bd1 wrote for fixed inputs, taken before the option
existed. Leaving the option out, and "exterior", must give exactly those bytes. Newlines are compared as "\\n"
(the program writes the instruction as text). Only small flat pictures drawn here are used.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parents[1]
EDITION = "codex" if HERE.name == "codex" else "root"  # the agy edition words its instruction like the root one
SCRIPT_DIRS = [path for path in (HERE / "scripts", HERE / "claude" / "plugins" / "sodam-renderboss" / "scripts",
                                 HERE / "plugins" / "architectural-render-guard" / "scripts",
                                 HERE / "plugins" / "sodam-renderboss" / "scripts")
               if (path / "builtin_guard.py").is_file()]
ENTRIES = ("builtin_guard.py", "render_guard.py")

GOLDEN = {
    "root": {"edit": "cba8602fffeef20da3845f225f5ddfbe5eb7aea2141e046fd652a1e809bb63c1",
             "generation": "33bde45a4e012daa63bb4ea3d1e3fc035d4f6ad1772519e35378a9d5d45014ef",
             "references": "5f3fa1d91ba5db0054c1cdd137df7e2d2412858eaff94b27ace5cbdfa0c5d4d4",
             "plain_reference": "29347a4d487cabde7a6dd9a784cfc529799e34fec72afddc65a9ff6a3db18742",
             "landmarks": "95ad462e09dca093a2dee7f15d689e675d96cabfda1f952519d2c920a6e7a825"},
    "codex": {"edit": "5a90cf5273b64832a9285ca0cbdc79a2ca16eff5c337ac74d29816aca0281bde",
              "generation": "e0e5a0c8214560e767fe305c47a4a85b43090ba79e65c115b903b7999379132c",
              "references": "d9cebac882ec4a7ca23f713d039f2938c6eec0d4af984f0cf226bc86334316d8",
              "plain_reference": "d2ba958a16c1b3459da0fa8ed4fe0d659d195f887dac23f6125ffc9db73394fe",
              "landmarks": "f21bffa93a26421fa76989c9f2441a6f1d18616b5d4231866dc0138aa8105191"},
}

# sentences that keep an outside view, or a person's pose, fixed: none of them may reach an interior instruction
NOT_INSIDE = ("building", "facade", "roofline", "floor count", "footprint", "massing", "balcon", "terrace",
              "canopy", "skyline", "landscape", "pavement", "entrance")


def case_arguments(folder: Path, case: str) -> list[str]:
    def picture(name: str, mode: str = "RGB", color=(120, 110, 100)) -> str:
        path = folder / name
        Image.new(mode, (1024, 768), color).save(path)
        return str(path)

    primary = picture("primary.png")
    words = ["--locked-subject", "the room of image 1", "--style", "warm natural photograph"]
    if case == "edit":
        return ["--image", primary, *words]
    if case == "generation":
        return ["--prompt", "a quiet room with a wooden table", "--locked-subject", "one window"]
    if case == "plain_reference":
        return ["--image", primary, picture("ref.png", color=(10, 20, 30)), *words]
    more = []
    if case == "landmarks":
        landmarks = folder / "landmarks.txt"
        landmarks.write_text("door: x=10%, y=20%\n", encoding="utf-8")
        more = ["--landmarks", str(landmarks)]
    return ["--image", primary, picture("light.png", color=(200, 190, 180)), picture("wood.png", color=(90, 60, 30)),
            *words, "--ref-role", "lighting", "--ref-role", "material", "--mask",
            picture("mask.png", "RGBA", (0, 0, 0, 255)), "--edit-area", "the floor", "--keep-text", "EXIT", "--extra",
            "soft daylight", *more]


CASES = ("edit", "generation", "references", "plain_reference", "landmarks")


def cases_of(entry: str) -> tuple[str, ...]:
    return CASES if entry == "render_guard.py" else CASES[:-1]  # only render_guard takes --landmarks


class Base(unittest.TestCase):
    def run_script(self, script: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(script), *args], capture_output=True,
                              text=True, encoding="utf-8", check=False, cwd=self.folder)

    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.folder = Path(holder.name).resolve()
        self.count = 0

    def prepare(self, script: Path, case: str, *more: str) -> tuple[bytes, dict]:
        self.count += 1
        out = self.folder / f"out{self.count}"
        done = self.run_script(script, "--prepare", *case_arguments(self.folder, case), "--out-dir", str(out), *more)
        self.assertEqual(done.returncode, 0, done.stderr)
        job = json.loads(Path(json.loads(done.stdout)["job_file"]).read_text(encoding="utf-8"))
        return Path(job["prompt_file"]).read_bytes().replace(b"\r\n", b"\n"), job


class OutsideIsUnchanged(Base):
    def test_left_out_and_exterior_write_the_instruction_of_main_9fb0bd1(self) -> None:
        self.assertTrue(SCRIPT_DIRS)
        for folder in SCRIPT_DIRS:
            for entry in ENTRIES:
                for case in cases_of(entry):
                    for more in ((), ("--space", "exterior")):
                        with self.subTest(folder=folder.parent.name, entry=entry, case=case, more=more):
                            prompt, job = self.prepare(folder / entry, case, *more)
                            self.assertEqual(hashlib.sha256(prompt).hexdigest(), GOLDEN[EDITION][case])
                            self.assertNotIn("space", job)


class Inside(Base):
    def test_an_interior_instruction_fixes_room_camera_and_large_furniture_only(self) -> None:
        for folder in SCRIPT_DIRS:
            for entry in ENTRIES:
                for case in cases_of(entry):
                    with self.subTest(folder=folder.parent.name, entry=entry, case=case):
                        prompt, job = self.prepare(folder / entry, case, "--space", "interior")
                        text = prompt.decode("utf-8")
                        self.assertEqual(job["space"], "interior")
                        low = text.lower()
                        for word in NOT_INSIDE:
                            self.assertNotIn(word, low)
                        for line in low.splitlines():  # no line may hold a person still
                            if {"pose", "poses", "face", "faces"} & set(re.findall("[a-z]+", line)):
                                self.assertIn("may change", line)
                        for word in ("walls", "windows", "doors", "columns", "ceiling"):
                            self.assertIn(word, low)
                        if case != "generation":
                            self.assertIn("Preserve the shape and position of the walls, windows, doors, columns and "
                                          "ceiling, the camera view, and the position of the large furniture of "
                                          "image 1.", text)
                            self.assertIn("Materials, furniture details, small objects, and people's poses and faces "
                                          "may change naturally", text)
                            self.assertIn("Locked interior subject: ", text)

    def test_the_job_of_an_interior_prepare_is_taken_by_finalize_and_verify(self) -> None:
        for folder in SCRIPT_DIRS:
            with self.subTest(folder=folder.parent.name):
                _, job = self.prepare(folder / "render_guard.py", "edit", "--space", "interior", "--no-preview",
                                      "--prefix", "inside")
                job_file = str(Path(job["prompt_file"]).with_name(Path(job["prompt_file"]).name.replace(
                    "_prompt.txt", "_job.json")))
                output = self.folder / f"drawn{self.count}.png"
                Image.new("RGB", (1024, 768), (100, 100, 100)).save(output)
                done = self.run_script(folder / "render_guard.py", "--finalize", "--job", job_file, "--output",
                                       str(output), "--no-preview")
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                done = self.run_script(folder / "builtin_guard.py", "--verify", "--job", job_file, "--output",
                                       str(output))
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_other_words_and_other_modes_are_refused(self) -> None:
        for folder in SCRIPT_DIRS:
            for entry in ENTRIES:
                with self.subTest(folder=folder.parent.name, entry=entry):
                    for value in ("inside", "Interior", "interior\n", ""):
                        done = self.run_script(folder / entry, "--prepare", *case_arguments(self.folder, "edit"),
                                               "--out-dir", str(self.folder / "no"), "--space", value)
                        self.assertEqual(done.returncode, 2, done.stdout)
                    other = "--verify" if entry == "builtin_guard.py" else "--finalize"
                    done = self.run_script(folder / entry, other, "--job", "a.json", "--output", "a.png", "--space",
                                           "interior")
                    self.assertEqual(done.returncode, 2, done.stdout)
                    self.assertFalse((self.folder / "no").exists())


if __name__ == "__main__":
    unittest.main()
