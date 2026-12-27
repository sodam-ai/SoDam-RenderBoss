"""MOVE-1227: a job file that was copied or moved to another folder must not quietly read the old folder."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
SCRIPT = SCRIPTS / "render_guard.py"
MOVED = "was written in another folder"


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), *args],
                          capture_output=True, text=True, encoding="utf-8", check=False)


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

    def assert_refused(self, done: subprocess.CompletedProcess, *folders: Path) -> None:
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertIn(MOVED, done.stderr)
        self.assertIn("--prepare", done.stderr)
        for folder in folders:
            self.assertEqual(sorted(path.name for path in folder.iterdir()),
                             ["t_attempt1_job.json", "t_attempt1_prompt.txt"])

    def test_new_job_records_its_folder(self) -> None:
        self.assertEqual(self.job()["job_dir"], str((self.work / "out").resolve()))

    def test_copied_folder_is_refused_and_nothing_is_saved(self) -> None:
        copy = self.copied()
        self.assert_refused(self.finalize(copy), copy.parent, self.work / "out")

    def test_moved_folder_says_it_was_moved(self) -> None:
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

    def test_older_job_with_relative_prompt_and_full_image_paths_is_left_as_before(self) -> None:
        self.rewrite(self.job_path, job_dir=None, prompt_file="t_attempt1_prompt.txt")
        done = self.finalize(self.job_path)
        self.assertEqual(done.returncode, 0, done.stderr)

    @unittest.skipUnless(os.name == "nt", "drive-relative and root-relative paths exist only on Windows")
    def test_older_job_with_a_half_full_prompt_path_is_refused(self) -> None:
        for value in ("C:prompt.txt", "\\elsewhere\\prompt.txt"):
            with self.subTest(value=value):
                self.rewrite(self.job_path, job_dir=None, prompt_file=value)
                done = self.finalize(self.job_path)
                self.assertEqual(done.returncode, 2, done.stdout)
                self.assertIn(MOVED, done.stderr)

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
                self.assertRaises(ValueError):
            guard.check_job_place(job, self.job_path)

    def test_comfy_run_refuses_a_copied_job_without_touching_the_server(self) -> None:
        connector = load("comfy_connector")
        copy = self.copied()
        client = mock.Mock()
        with self.assertRaisesRegex(ValueError, MOVED):
            connector.run_job(copy, client)
        self.assertEqual(client.mock_calls, [])
        self.assertEqual(sorted(path.name for path in copy.parent.iterdir()),
                         ["t_attempt1_job.json", "t_attempt1_prompt.txt"])


if __name__ == "__main__":
    unittest.main()
