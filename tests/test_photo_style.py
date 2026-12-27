"""STYLE-PICK-1227: --photo-style keep_objects|photo_first on --prepare (the same file in tests/, codex/tests/, agy/tests/).

There is no default. Leaving it out keeps the old instruction (test_space.py holds those bytes), records nothing and
says on stderr that the user was not asked yet. Job files of earlier versions have no "photo_style" and still finalize.
Only small flat pictures drawn here are used.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parents[1]
SCRIPT_DIRS = [path for path in (HERE / "scripts", HERE / "claude" / "plugins" / "sodam-renderboss" / "scripts",
                                 HERE / "plugins" / "architectural-render-guard" / "scripts",
                                 HERE / "plugins" / "sodam-renderboss" / "scripts")
               if (path / "builtin_guard.py").is_file()]
ENTRIES = ("builtin_guard.py", "render_guard.py")
STYLES = ("keep_objects", "photo_first")
ASK = "--photo-style"


class Base(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.folder = Path(holder.name).resolve()
        self.count = 0
        Image.new("RGB", (1024, 768), (120, 110, 100)).save(self.folder / "primary.png")

    def run_script(self, script: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(script), *args], capture_output=True,
                              text=True, encoding="utf-8", check=False, cwd=self.folder)

    def edit_arguments(self, *more: str) -> list[str]:
        return ["--image", str(self.folder / "primary.png"), "--locked-subject", "the room of image 1",
                "--style", "warm natural photograph", *more]

    def prepare(self, script: Path, *args: str) -> tuple[str, dict, str, Path]:
        self.count += 1
        done = self.run_script(script, "--prepare", *args, "--out-dir", str(self.folder / f"o{self.count}"),
                               "--prefix", "p")
        self.assertEqual(done.returncode, 0, done.stderr)
        job_path = Path(json.loads(done.stdout)["job_file"])
        job = json.loads(job_path.read_text(encoding="utf-8"))
        return Path(job["prompt_file"]).read_text(encoding="utf-8"), job, done.stderr, job_path

    def every(self):
        for directory in SCRIPT_DIRS:
            for entry in ENTRIES:
                yield directory / entry


class TwoWordings(Base):
    def test_each_style_has_its_own_instruction_inside_and_outside(self) -> None:
        for script in self.every():
            for space in ((), ("--space", "interior")):
                with self.subTest(script=script, space=space):
                    keep, keep_job, _, _ = self.prepare(script, *self.edit_arguments(*space, ASK, "keep_objects"))
                    photo, photo_job, _, _ = self.prepare(script, *self.edit_arguments(*space, ASK, "photo_first"))
                    self.assertEqual((keep_job["photo_style"], photo_job["photo_style"]), STYLES)
                    self.assertIn("Photo style: keep the objects.", keep)
                    self.assertIn("count, silhouette and base colour of every object", keep)
                    self.assertIn("cups, vases, books, pots", keep)
                    self.assertIn("Do not add new objects, and do not remove or move existing ones.", keep)
                    self.assertIn("added, removed or moved objects", keep.split("\nAvoid: ")[1])
                    self.assertIn("Photo style: photo feel first.", photo)
                    self.assertIn("Everything else may change", photo)
                    self.assertNotIn("Do not add new objects", photo)
                    self.assertNotIn("every object shown", photo)
                    # the old sentences that let small things change, or forbid anything else, would contradict a style
                    for old in ("small objects, and people's poses and faces may change",
                                "Change only requested materials, lighting, landscape"):
                        self.assertNotIn(old, keep)
                        self.assertNotIn(old, photo)

    def test_the_large_things_stay_fixed_in_both(self) -> None:
        for script in self.every():
            for style in STYLES:
                with self.subTest(script=script, style=style):
                    inside = self.prepare(script, *self.edit_arguments("--space", "interior", ASK, style))[0]
                    self.assertIn("position of the large furniture of image 1", inside)
                    outside = self.prepare(script, *self.edit_arguments(ASK, style))[0]
                    self.assertIn("Preserve the building massing", outside)

    def test_nothing_asks_the_generator_to_add_objects_and_no_scene_is_named(self) -> None:
        for script in self.every():
            for style in STYLES:
                with self.subTest(script=script, style=style):
                    text = self.prepare(script, *self.edit_arguments(ASK, style))[0].lower()
                    for word in ("you may add", "bicycle", "parked", "sofa", "fallen leaves", "tote bag"):
                        self.assertNotIn(word, text)


class OneAllowance(Base):
    """What may change and what is forbidden must not contradict each other, in every edition's real instruction."""

    BAN = "forest or tree reflections, or any reflection that image 1 does not already show, unless requested above."
    ONE = ("The sky, the reflections in glass and the view through windows may change to look real, but do not add a "
           "background, skyline, distant buildings, water or waterfront, or forest or tree reflections that image 1 "
           "does not already show, unless requested above.")

    def outputs(self, style: str, *space: str) -> list[tuple[Path, str]]:
        return [(script, self.prepare(script, *self.edit_arguments(*space, ASK, style))[0]) for script in self.every()]

    def test_outside_photo_first_says_what_may_change_in_one_sentence(self) -> None:
        for script, text in self.outputs("photo_first"):
            with self.subTest(script=script):
                self.assertIn(self.ONE, text)
                self.assertNotIn("any reflection that image 1 does not already show", text)
                self.assertNotIn("Do not change the buildings or windows", text)
                self.assertIn("the number, size and position of the windows", text)
                self.assertIn("Everything else may change to look like real life unless another line keeps it:", text)

    def test_outside_keep_objects_keeps_every_ban_and_asks_for_no_other_reflection(self) -> None:
        for script, text in self.outputs("keep_objects"):
            with self.subTest(script=script):
                self.assertIn(self.BAN, text)
                self.assertIn("Do not change the buildings or windows.", text)
                self.assertIn("only the reflections image 1 already shows", text)
                self.assertNotIn("texture, reflections", text)
                self.assertNotIn("may change", text)

    def test_inside_has_no_outside_ban(self) -> None:
        for style, part in (("photo_first", "may change to look like real life unless another line keeps it:"),
                            ("keep_objects", "surface texture, reflections, light")):
            for script, text in self.outputs(style, "--space", "interior"):
                with self.subTest(script=script, style=style):
                    self.assertIn(part, text)
                    self.assertNotIn("Do not add a background", text)
                    self.assertNotIn("any reflection that image 1", text)


class Choosing(Base):
    def test_not_chosen_is_said_and_nothing_is_recorded(self) -> None:
        for script in self.every():
            with self.subTest(script=script):
                text, job, errors, _ = self.prepare(script, *self.edit_arguments())
                self.assertNotIn("Photo style:", text)
                self.assertNotIn("photo_style", job)
                self.assertIn("warning: no --photo-style", errors)
                self.assertIn("ask the user", errors)
                for style in STYLES:
                    self.assertIn(style, errors)

    def test_chosen_is_not_asked_again(self) -> None:
        for script in self.every():
            with self.subTest(script=script):
                errors = self.prepare(script, *self.edit_arguments(ASK, "photo_first"))[2]
                self.assertNotIn("--photo-style", errors)

    def test_a_new_picture_from_words_has_no_style(self) -> None:
        words = ["--prompt", "a quiet room with a wooden table"]
        for script in self.every():
            with self.subTest(script=script):
                errors = self.prepare(script, *words)[2]
                self.assertNotIn("--photo-style", errors)
                out = self.folder / "refused"
                done = self.run_script(script, "--prepare", *words, ASK, "keep_objects", "--out-dir", str(out))
                self.assertEqual(done.returncode, 2)
                self.assertIn("--photo-style needs --image", done.stderr)
                self.assertFalse(out.exists())

    def test_an_unknown_style_and_a_wrong_mode_are_refused(self) -> None:
        for script in self.every():
            with self.subTest(script=script):
                done = self.run_script(script, "--prepare", *self.edit_arguments(ASK, "both"))
                self.assertEqual(done.returncode, 2)
                mode = "--finalize" if script.name == "render_guard.py" else "--verify"
                done = self.run_script(script, mode, ASK, "keep_objects", "--job", "x_job.json", "--output", "x.png")
                self.assertEqual(done.returncode, 2)
                self.assertIn("--photo-style is only for --prepare", done.stderr)


class Records(Base):
    def finalize(self, script: Path, job_path: Path) -> subprocess.CompletedProcess:
        return self.run_script(script, "--finalize", "--job", str(job_path), "--output",
                               str(self.folder / "primary.png"), "--no-preview")

    def test_the_manifest_keeps_the_choice(self) -> None:
        for directory in SCRIPT_DIRS:
            script = directory / "render_guard.py"
            for style in STYLES:
                with self.subTest(script=script, style=style):
                    job_path = self.prepare(script, *self.edit_arguments(ASK, style))[3]
                    done = self.finalize(script, job_path)
                    self.assertEqual(done.returncode, 0, done.stderr)
                    self.assertEqual(json.loads(done.stdout)["photo_style"], style)

    def test_a_job_without_the_field_still_finalizes_and_gets_none(self) -> None:
        for directory in SCRIPT_DIRS:
            script = directory / "render_guard.py"
            with self.subTest(script=script):
                job, job_path = self.prepare(script, *self.edit_arguments())[1::2]
                for key in ("photo_style", "job_dir"):  # as an earlier version wrote it
                    job.pop(key, None)
                job_path.write_text(json.dumps(job), encoding="utf-8")
                done = self.finalize(script, job_path)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertNotIn("photo_style", json.loads(done.stdout))

    def test_a_job_with_another_value_is_refused(self) -> None:
        for directory in SCRIPT_DIRS:
            script = directory / "render_guard.py"
            for value in ("both", "", 1, ["keep_objects"]):
                with self.subTest(script=script, value=value):
                    job, job_path = self.prepare(script, *self.edit_arguments())[1::2]
                    job["photo_style"] = value
                    job_path.write_text(json.dumps(job), encoding="utf-8")
                    done = self.finalize(script, job_path)
                    self.assertEqual(done.returncode, 2)
                    self.assertIn("invalid photo style", done.stderr)


# Runs a script as `python script.py ...` would, on a Python where Pillow cannot be imported.
HIDE_PILLOW = ("import os, runpy, sys; sys.modules['PIL'] = None; sys.argv = sys.argv[1:]; "
               "sys.path.insert(0, os.path.dirname(sys.argv[0])); runpy.run_path(sys.argv[0], run_name='__main__')")


class WithoutPillow(Base):
    """Pillow is hidden, so this runs on every machine. Nothing is installed: --init is only given with --no-install."""

    def run_without_pillow(self, script: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", HIDE_PILLOW, str(script), *args],
                              capture_output=True, text=True, encoding="utf-8", check=False, cwd=self.folder)

    def test_the_guard_stops_with_one_message_however_it_is_started(self) -> None:
        starts = (("--init", "--no-install"), ("--prepare", "--photo-style", "keep_objects"),
                  ("--finalize",))
        for directory in SCRIPT_DIRS:
            for args in starts:
                with self.subTest(script=directory / "render_guard.py", args=args):
                    done = self.run_without_pillow(directory / "render_guard.py", *args)
                    self.assertEqual((done.returncode, done.stderr.strip()), (
                        1, "Pillow is missing. Run --init to install it, or install requirements.txt."))

    def test_help_ends_without_a_traceback(self) -> None:  # the agy guard answers --help itself, without Pillow
        # builtin_guard.py is the library of the guard and comfy_connector.py needs it: neither has a message of its own.
        for directory in SCRIPT_DIRS:
            for script in sorted(directory.glob("*.py")):
                if script.name not in ("builtin_guard.py", "comfy_connector.py"):
                    with self.subTest(script=script):
                        done = self.run_without_pillow(script, "--help")
                        self.assertNotIn("Traceback", done.stderr)


if __name__ == "__main__":
    unittest.main()
