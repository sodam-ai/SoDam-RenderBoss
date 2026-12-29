"""MOVE-1227: a job file that was copied or moved to another folder must not quietly read the old folder."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from PIL import Image

_ISOLATE = Path(__file__).resolve().parents[2] / "tests" / "edition_isolation.py"
exec(compile(_ISOLATE.read_bytes(), str(_ISOLATE), "exec"))  # noqa: S102 (our own file)

SCRIPTS = Path(__file__).resolve().parents[1] / "plugins" / "sodam-renderboss" / "scripts"
SCRIPT = SCRIPTS / "render_guard.py"
UNCONFIRMED = "Could not confirm that this job file is in the folder it was written in"
MIXED = "mixes a relative prompt path with full picture paths"


def run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), *args],
                          capture_output=True, text=True, encoding="utf-8", check=False, cwd=cwd)


def load(name: str):
    sys.path.insert(0, str(SCRIPTS))
    saved = {key: sys.modules.pop(key) for key in ("builtin_guard", name) if key in sys.modules}
    try:
        return __import__(name)
    finally:
        sys.modules.pop("builtin_guard", None)
        sys.modules.pop(name, None)
        sys.modules.update(saved)
        sys.path.remove(str(SCRIPTS))


def link_folder(link: Path, target: Path) -> None:
    if os.name == "nt":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        os.symlink(target, link, target_is_directory=True)


class MovedJobTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.work = self.root / "work"
        self.work.mkdir()
        Image.new("RGB", (1600, 900), "gray").save(self.work / "source.png")
        Image.new("RGB", (1600, 900), "navy").save(self.root / "drawn.png")
        done = run("--prepare", "--image", str(self.work / "source.png"), "--locked-subject", "Three floors",
                   "--style", "daylight", "--no-preview", "--out-dir", str(self.work / "out"), "--prefix", "t")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.name = "t_attempt1_job.json"
        self.job_path = self.work / "out" / self.name

    def job(self, path: Path | None = None) -> dict:
        return json.loads((path or self.job_path).read_text(encoding="utf-8"))

    def rewrite(self, path: Path, **changes: object) -> None:
        job = self.job(path)
        for key, value in changes.items():
            if value is None:
                job.pop(key, None)
            else:
                job[key] = value
        path.write_text(json.dumps(job), encoding="utf-8")

    def finalize(self, job_path: Path) -> subprocess.CompletedProcess:
        return run("--finalize", "--job", str(job_path), "--output", str(self.root / "drawn.png"), "--no-preview")

    def copied(self) -> Path:
        shutil.copytree(self.work, self.root / "copy")
        Image.new("RGB", (1600, 900), "red").save(self.root / "copy" / "source.png")
        return self.root / "copy" / "out" / self.name

    def assert_no_cause(self, text: str) -> None:
        facts, _, advice = text.partition(" If ")
        self.assertIn(UNCONFIRMED, facts)
        self.assertIn("folder in the job file: ", facts)
        self.assertIn("folder it is in now: ", facts)
        self.assertIn("No picture or prompt was read and nothing was saved.", facts)
        words = facts.split(" (folder in the job file: ")[0] + facts.rsplit(")", 1)[1]  # without paths
        self.assertNotRegex(words, r"(?i)moved|copied|another folder|disconnected|blocked|missing")
        self.assertIn("then run the same command again", advice)
        self.assertIn("Run --prepare again", advice)
        self.assertNotIn("copied or moved", text)
        self.assertNotIn("was written in another folder", text)

    def assert_refused(self, done: subprocess.CompletedProcess, *folders: Path, says: str = UNCONFIRMED) -> None:
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertIn(says, done.stderr)
        self.assertIn("--prepare", done.stderr)
        if says == UNCONFIRMED:
            self.assert_no_cause(done.stderr)
        for folder in folders:
            self.assertEqual(sorted(path.name for path in folder.iterdir()),
                             ["t_attempt1_job.json", "t_attempt1_prompt.txt", "t_attempt1_send"])
            # the files to send that --prepare made (the copy, and the padded picture with its restore note);
            # the refused command added nothing to them either
            self.assertEqual(sorted(path.name for path in (folder / "t_attempt1_send").iterdir()),
                             ["input.png", "input_padded.pad.json", "input_padded.png"])

    def test_new_job_records_its_folder(self) -> None:
        self.assertEqual(self.job()["job_dir"], str((self.work / "out").resolve()))

    def test_copied_folder_is_refused_and_nothing_is_saved(self) -> None:
        copy = self.copied()
        self.assert_refused(self.finalize(copy), copy.parent, self.work / "out")

    def test_moved_folder_is_refused_without_naming_a_cause(self) -> None:
        self.work.rename(self.root / "moved")
        moved = self.root / "moved" / "out" / self.name
        self.assert_refused(self.finalize(moved), moved.parent)

    def test_job_from_an_older_version_is_refused_after_a_copy(self) -> None:
        self.rewrite(self.job_path, job_dir=None)
        copy = self.copied()
        self.assert_refused(self.finalize(copy), copy.parent, self.work / "out")

    def test_job_from_an_older_version_still_works_in_place(self) -> None:
        self.rewrite(self.job_path, job_dir=None)
        done = self.finalize(self.job_path)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_older_mixed_job_is_refused_after_a_copy_and_nothing_is_saved(self) -> None:
        # relative prompt path + full picture paths: the copy would still read the old pictures
        self.rewrite(self.job_path, job_dir=None, prompt_file="t_attempt1_prompt.txt")
        copy = self.copied()
        self.assert_refused(self.finalize(copy), copy.parent, self.work / "out", says=MIXED)
        self.assert_refused(run("--check-job", "--job", str(copy)), copy.parent, says=MIXED)

    def test_any_one_full_picture_path_makes_a_relative_job_mixed(self) -> None:
        guard = load("builtin_guard")
        full = str(self.work / "source.png")
        relative = {"prompt_file": "p.txt", "images": ["a.png"], "mask_reference": None}
        guard.check_job_place(relative, self.job_path)  # plain relative paths only: left as before
        for changes in ({"images": ["a.png", full]}, {"mask_reference": full}, {"references": [{"location": full}]},
                        {"tool_call": {"referenced_image_paths": [full]}}, {"input_previews": {"image_1": full}}):
            with self.subTest(changes=list(changes)), self.assertRaisesRegex(ValueError, MIXED):
                guard.check_job_place({**relative, **changes}, self.job_path)

    def test_older_job_with_plain_relative_paths_still_works_in_place(self) -> None:
        self.rewrite(self.job_path, job_dir=None, prompt_file="t_attempt1_prompt.txt", images=["../source.png"],
                     tool_call=None, input_previews=None)
        done = run("--finalize", "--job", self.name, "--output", str(self.root / "drawn.png"), "--no-preview",
                   cwd=self.work / "out")
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_other_kinds_of_older_generated_jobs_pass_in_place(self) -> None:
        Image.new("RGBA", (1600, 900), (0, 0, 0, 0)).save(self.work / "mask.png")
        Image.new("RGB", (800, 600), "tan").save(self.work / "wood.png")
        cases = {
            "masked": ("--image", str(self.work / "source.png"), str(self.work / "wood.png"), "--ref-role", "material",
                       "--mask", str(self.work / "mask.png"), "--locked-subject", "Three floors", "--style", "day"),
            "generation": ("--prompt", "a small house"),
        }
        for name, extra in cases.items():
            with self.subTest(kind=name):
                done = run("--prepare", *extra, "--out-dir", str(self.work / name), "--prefix", "t")
                self.assertEqual(done.returncode, 0, done.stderr)
                job_path = self.work / name / self.name
                self.rewrite(job_path, job_dir=None)
                done = run("--check-job", "--job", str(job_path))
                self.assertEqual(done.returncode, 0, done.stderr)

    def test_no_cause_is_named_however_the_folder_fails_to_be_confirmed(self) -> None:
        guard = load("builtin_guard")
        other = self.root / "other"
        other.mkdir()
        job = {"job_dir": str(other.resolve())}
        errors = [FileNotFoundError(2, "not found"), PermissionError(13, "denied"), OSError(5, "i/o error")]
        if os.name == "nt":  # a drive that is not there: winerror 15 arrives as FileNotFoundError
            no_drive = OSError(0, "cannot find the drive specified", str(other), 15)
            self.assertIsInstance(no_drive, FileNotFoundError)
            errors.append(no_drive)
        for error in [*errors, None]:  # None: a real folder that is simply not this one
            stat = mock.patch.object(guard.os, "stat", side_effect=error) if error else nullcontext()
            with self.subTest(error=repr(error)):
                with stat, self.assertRaises(ValueError) as caught:
                    guard.check_job_place(job, self.job_path)
                text = str(caught.exception)
                self.assert_no_cause(text)
                self.assertIn(job["job_dir"], text)
                self.assertIn(os.path.realpath(self.job_path.parent), text)

    @unittest.skipUnless(os.name == "nt", "drive-relative and root-relative paths exist only on Windows")
    def test_older_job_with_a_half_full_prompt_path_is_refused(self) -> None:
        for value in ("C:prompt.txt", "\\elsewhere\\prompt.txt"):
            with self.subTest(value=value):
                self.rewrite(self.job_path, job_dir=None, prompt_file=value)
                done = self.finalize(self.job_path)
                self.assertEqual(done.returncode, 2, done.stdout)
                self.assertIn(UNCONFIRMED, done.stderr)

    def test_broken_job_folder_value_is_refused_not_treated_as_old(self) -> None:
        for value in ("", "out", 5, ["out"]):
            with self.subTest(value=value):
                self.rewrite(self.job_path, job_dir=value)
                done = self.finalize(self.job_path)
                self.assertEqual(done.returncode, 2, done.stdout)
                self.assertIn("job_dir", done.stderr)

    def test_the_same_folder_through_a_link_is_not_a_move(self) -> None:
        link = self.root / "link"
        link_folder(link, self.work)
        self.addCleanup(lambda: os.rmdir(link) if os.name == "nt" else link.unlink())
        done = self.finalize(link / "out" / self.name)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_check_job_answers_before_anything_is_sent_to_a_generator(self) -> None:
        done = run("--check-job", "--job", str(self.job_path))
        self.assertEqual(done.returncode, 0, done.stderr)
        copy = self.copied()
        self.assert_refused(run("--check-job", "--job", str(copy)), copy.parent)
        self.assertEqual(run("--check-job").returncode, 2)

    def test_a_missing_drive_or_folder_error_says_what_to_do_next(self) -> None:
        done = run("--finalize", "--job", str(self.root / "nowhere" / self.name), "--output", "x.png")
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertIn("Next: check that the drive, folder and file", done.stderr)

    def test_a_refused_write_says_what_to_do_next(self) -> None:
        guard = load("render_guard")
        self.assertIn("check that you may open and write that path", guard.next_step(PermissionError(13, "denied")))
        self.assertEqual(guard.next_step(ValueError("own message")), "")

    def test_missing_picture_says_what_to_do_next(self) -> None:
        (self.work / "source.png").unlink()
        done = self.finalize(self.job_path)
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertIn("Input image does not exist", done.stderr)
        self.assertIn("run --prepare again", done.stderr)

    def test_unknown_folder_identity_is_not_taken_as_the_same_folder(self) -> None:
        guard = load("builtin_guard")
        other = self.root / "other"
        other.mkdir()
        job = {"job_dir": str(other.resolve()), "prompt_file": str(other / "p.txt")}
        with mock.patch.object(guard.os, "stat", return_value=SimpleNamespace(st_ino=0, st_dev=0)), \
                self.assertRaisesRegex(ValueError, UNCONFIRMED):
            guard.check_job_place(job, self.job_path)

    def test_handoff_refuses_a_copied_job_and_prints_no_paths_to_paste(self) -> None:
        done = run("--print-agy-handoff", "--job", str(self.job_path))
        self.assertEqual(done.returncode, 0, done.stderr)
        copy = self.copied()
        refused = run("--print-agy-handoff", "--job", str(copy))
        self.assert_refused(refused, copy.parent)
        self.assertNotIn("agy_handoff", refused.stdout)

    def test_handoff_refuses_a_copied_mixed_job_and_prints_no_paths_to_paste(self) -> None:
        self.rewrite(self.job_path, job_dir=None, prompt_file="t_attempt1_prompt.txt")
        refused = run("--print-agy-handoff", "--job", str(self.copied()))
        self.assertEqual(refused.returncode, 2, refused.stdout)
        self.assertIn(MIXED, refused.stderr)
        self.assertNotIn("agy_handoff", refused.stdout)


if __name__ == "__main__":
    unittest.main()
