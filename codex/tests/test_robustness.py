"""Regression tests for malformed or hostile inputs: the CLIs must fail cleanly (exit 2, no traceback),
and a rejected job must leave no half-written result behind."""

from __future__ import annotations

import argparse
import errno
import importlib.util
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
from unittest.mock import patch

from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"


def _own(name: str):
    """This edition's script <name>, by path, under the name the scripts use for each other."""
    path = SCRIPT_DIR / f"{name}.py"
    module = sys.modules.get(name)
    if module is None or Path(getattr(module, "__file__", None) or "").resolve() != path:
        spec = importlib.util.spec_from_file_location(name, path)
        module = sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


builtin_guard = _own("builtin_guard")
render_guard = _own("render_guard")

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
RENDER_GUARD = SCRIPTS / "render_guard.py"
BUILTIN_GUARD = SCRIPTS / "builtin_guard.py"


# The only reasons to skip a link test: this PC or account cannot make links. Windows numbers: 1 and 50
# come from a drive that cannot hold links, 5 and 1314 from an account denied the right to make them.
# When winerror is present, judge by winerror alone so Windows errors that map to EACCES (like 32,
# sharing violation) fail the test instead of skipping it.
NO_LINK_ERRNOS = (errno.EPERM, errno.EACCES, errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP)
NO_LINK_WINERRORS = (1, 5, 50, 1314)


def is_no_link_error(error: OSError) -> bool:
    winerror = getattr(error, "winerror", None)
    if winerror is not None:
        return winerror in NO_LINK_WINERRORS
    return error.errno in NO_LINK_ERRNOS


def make_link(test: unittest.TestCase, link: Path, target: Path) -> None:
    """Make a link, or skip the test where links cannot be made. Any other failure fails the test."""
    try:
        link.symlink_to(target)
        return
    except NotImplementedError:
        pass
    except OSError as error:
        if not is_no_link_error(error):
            raise
    test.skipTest("this account cannot create symbolic links")


def _chunk(kind: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + kind + data +
            struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))


def write_oversized_png(path: Path) -> None:
    """A tiny file whose header claims 30000x30000 pixels (Pillow's decompression-bomb guard must trip)."""
    header = struct.pack(">IIBBBBB", 30000, 30000, 8, 2, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", header) +
                     _chunk(b"IDAT", zlib.compress(b"")) + _chunk(b"IEND", b""))


def run(script: Path, *args: object, env: dict | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-B", str(script), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
                          env={**os.environ, **env} if env else None)


def prepared_job(root: Path) -> Path:
    done = run(RENDER_GUARD, "--prepare", "--prompt", "p", "--out-dir", root / "out", "--aspect-ratio", "16:9")
    assert done.returncode == 0, done.stderr
    return Path(json.loads(done.stdout)["job_file"])


def names(folder: Path) -> list[str]:
    return sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*"))


def replace_when_released(source, target) -> None:
    """source.replace(target), waiting out a short hold by another program on a just-written file.

    On Windows a virus scanner or indexer can hold a new file open, without delete sharing, for a few
    milliseconds after it is closed; the replace then fails with WinError 5 or 32. Only that error is waited
    out, for at most 10 seconds. Any other error, or a hold that does not end, still fails the test.
    """
    import time

    deadline = time.monotonic() + 10
    while True:
        try:
            source.replace(target)
            return
        except PermissionError as error:
            if getattr(error, "winerror", None) not in (5, 32) or time.monotonic() >= deadline:
                raise
            time.sleep(0.02)


class CleanFailureTests(unittest.TestCase):
    def assert_clean_failure(self, process: subprocess.CompletedProcess[str]) -> None:
        self.assertEqual(process.returncode, 2, process.stderr[-600:])
        self.assertNotIn("Traceback", process.stderr)

    def test_prepare_rejects_oversized_image_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            bomb = root / "bomb.png"
            write_oversized_png(bomb)
            self.assert_clean_failure(run(RENDER_GUARD, "--prepare", "--image", bomb, "--style", "s",
                                          "--locked-subject", "l", "--out-dir", root / "out"))

    def test_finalize_and_verify_reject_oversized_output_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            job = prepared_job(root)
            bomb = root / "bomb.png"
            write_oversized_png(bomb)
            for script, action in ((RENDER_GUARD, "--finalize"), (BUILTIN_GUARD, "--verify")):
                with self.subTest(script=script.name):
                    self.assert_clean_failure(run(script, action, "--job", job, "--output", bomb))

    def test_verify_rejects_malformed_job_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "result.png"
            Image.new("RGB", (160, 90), "gray").save(output)
            for name, content in (("empty_object", "{}"), ("list", "[]"),
                                  ("null_resolution", json.dumps({"target_aspect_ratio": "16:9",
                                                                  "requested_resolution": None})),
                                  ("bad_ratio", json.dumps({"target_aspect_ratio": "9:5",
                                                            "requested_resolution": "2K"}))):
                with self.subTest(job=name):
                    job = root / f"{name}_job.json"
                    job.write_text(content, encoding="utf-8")
                    self.assert_clean_failure(run(BUILTIN_GUARD, "--verify", "--job", job, "--output", output))

    def test_deeply_nested_job_file_is_rejected_cleanly(self) -> None:
        # RecursionError is not a ValueError, so the JSON parser giving up used to escape as a traceback.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "result.png"
            Image.new("RGB", (160, 90), "gray").save(output)
            job = root / "deep_job.json"
            job.write_text("[" * 200_000 + "]" * 200_000, encoding="utf-8")
            for script, action in ((RENDER_GUARD, "--finalize"), (BUILTIN_GUARD, "--verify")):
                with self.subTest(script=script.name):
                    process = run(script, action, "--job", job, "--output", output)
                    self.assert_clean_failure(process)
                    self.assertIn("nested too deeply", process.stderr)

    def test_job_values_that_cannot_be_saved_leave_no_half_result(self) -> None:
        # finalize copies some job values into the manifest, which is written after the final image. A value
        # that parses but cannot be saved must be refused before anything is written, or a retry is blocked.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            job = prepared_job(root)
            output = root / "result.png"
            Image.new("RGB", (1600, 900), "gray").save(output)
            original = json.loads(job.read_text(encoding="utf-8"))
            before = names(root / "out")
            cases = {
                "lone_surrogate": (json.dumps({**original, "geometry_selection_reason": "\ud800"}),
                                   "cannot be saved as UTF-8"),
                "deep_value_2900": (json.dumps(original)[:-1] + ', "attempt": ' + "[" * 2900 + "]" * 2900 + "}",
                                    "nested too deeply"),
                "deep_value_600": (json.dumps(original)[:-1] + ', "attempt": ' + "[" * 600 + "]" * 600 + "}",
                                   "nested too deeply"),
            }
            for label, (content, message) in cases.items():
                with self.subTest(case=label):
                    job.write_text(content, encoding="utf-8")
                    process = run(RENDER_GUARD, "--finalize", "--job", job, "--output", output)
                    self.assert_clean_failure(process)
                    self.assertIn(message, process.stderr)
                    self.assertEqual(names(root / "out"), before, "a rejected job must write nothing")

    def test_nesting_limit_boundary_and_ordinary_text(self) -> None:
        limit = builtin_guard.MAX_JSON_DEPTH
        self.assertEqual(limit, 500)  # pinned: Python 3.12 stops writing indented JSON at about 990 levels
        allowed = "[" * (limit - 1) + "[]" + "]" * (limit - 1)
        builtin_guard.parse_json(allowed, "Test data")
        with self.assertRaisesRegex(ValueError, "nested too deeply"):
            builtin_guard.parse_json("[" + allowed + "]", "Test data")
        wide = "[" + ",".join(["[1]"] * 5_000) + "]"  # many siblings are not depth
        self.assertEqual(len(builtin_guard.parse_json(wide, "Test data")), 5_000)
        self.assertEqual(builtin_guard.parse_job('{"name": "\\ud83c\\udfe0"}'), {"name": chr(0x1F3E0)})


class NoHalfResultTests(unittest.TestCase):
    """A failed save (full disk, permissions) must leave nothing that blocks a retry of the same job."""

    def prepared(self, root: Path) -> tuple:
        job = root / "out" / "render_guard_attempt1_job.json"
        done = subprocess.run([sys.executable, "-B", str(RENDER_GUARD), "--prepare", "--prompt", "p",
                               "--out-dir", str(root / "out"), "--aspect-ratio", "16:9"],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(job.is_file(), done.stdout)
        output = root / "result.png"
        Image.new("RGB", (1600, 900), "gray").save(output)
        return job, argparse.Namespace(job=job, output=output, no_preview=False, preview_max_edge=256,
                                       preview_quality=72)

    def files(self, root: Path) -> list:
        return sorted(p.relative_to(root).as_posix() for p in (root / "out").rglob("*") if p.is_file())

    def assert_fails_cleanly_then_retries(self, root: Path, args: argparse.Namespace, patcher: object) -> None:
        before = self.files(root)
        with patcher, self.assertRaisesRegex(OSError, "injected"):
            render_guard.finalize(args)
        self.assertEqual(self.files(root), before, "a failed finalize must leave no new file")
        result = render_guard.finalize(args)
        self.assertTrue(Path(result["manifest_file"]).is_file())
        self.assertTrue(Path(result["outputs"]["gpt"]).is_file())

    def test_rollback_preserves_claim_when_write_check_fails(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "output"
            with (
                self.assertRaisesRegex(OSError, "unknown"),
                render_guard.claimed_outputs([path]) as claims,
                patch.object(os, "fstat", side_effect=OSError("unknown")),
            ):
                render_guard.write_claimed(path, claims, b"data")
                self.fail("should not write to an unidentified output")
            self.assertTrue(path.exists())
            self.assertEqual(path.read_bytes(), b"")

    def test_rollback_preserves_replaced_and_changed_claims(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            changed, replaced, untouched = (root / name for name in ("changed", "replaced", "untouched"))
            with self.assertRaisesRegex(OSError, "injected"), render_guard.claimed_outputs([changed, replaced, untouched]):
                changed.write_bytes(b"changed")
                other = root / "other"
                other.touch()
                replace_when_released(other, replaced)
                raise OSError("injected")
            self.assertTrue(replaced.exists())
            self.assertEqual(changed.read_bytes(), b"changed")
            self.assertFalse(untouched.exists())

    def test_preview_failure_preserves_replacement(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            job, args = self.prepared(root)
            target = job.parent / "_previews" / (job.stem.removesuffix("_job") + "_gpt_preview.jpg")

            def fail_preview(*args, **kwargs):
                other = root / "other.jpg"
                other.write_bytes(b"other preview")
                replace_when_released(other, target)
                raise OSError("injected")

            with patch.object(render_guard, "preview", fail_preview):
                result = render_guard.finalize(args)
            self.assertIn("Preview failed: injected", result["errors"])
            self.assertEqual(target.read_bytes() if target.exists() else None, b"other preview")

    @staticmethod
    def disk_fails(suffix: str, step: str) -> object:
        """The file whose name ends with `suffix` takes a partial write ("write") or fails at flush ("flush")."""
        real_open = Path.open

        class Failing:
            def __init__(self, handle: object) -> None:
                self.handle = handle

            def __enter__(self) -> object:
                self.handle.__enter__()
                return self

            def __exit__(self, *error: object) -> object:
                return self.handle.__exit__(*error)

            def write(self, data: bytes) -> int:
                if step == "write":
                    self.handle.write(bytes(data[:10]))  # a partial file, then the disk is full
                    raise OSError("injected")
                return self.handle.write(data)

            def flush(self) -> None:
                if step == "flush":
                    raise OSError("injected")  # the data went out, but its status is unknown
                self.handle.flush()

            def __getattr__(self, name: str) -> object:
                return getattr(self.handle, name)

        def opened(path: Path, mode: str = "r", *more: object, **options: object) -> object:
            handle = real_open(path, mode, *more, **options)
            return Failing(handle) if mode == "r+b" and path.name.endswith(suffix) else handle

        return patch.object(Path, "open", opened)

    def test_output_that_cannot_be_written_or_flushed_leaves_nothing_behind_and_retries(self) -> None:
        for suffix in ("_manifest.json", "_gpt.png"):
            for step in ("write", "flush"):
                with self.subTest(file=suffix, step=step), tempfile.TemporaryDirectory() as folder:
                    root = Path(folder)
                    _, args = self.prepared(root)
                    self.assert_fails_cleanly_then_retries(root, args, self.disk_fails(suffix, step))

    def test_manifest_that_cannot_be_written_leaves_nothing_behind(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            _, args = self.prepared(root)
            self.assert_fails_cleanly_then_retries(root, args, self.disk_fails("_manifest.json", "write"))

    def test_final_picture_that_cannot_be_written_leaves_nothing_behind(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            _, args = self.prepared(root)
            self.assert_fails_cleanly_then_retries(root, args, self.disk_fails("_gpt.png", "write"))

    def test_files_another_run_creates_meanwhile_are_never_overwritten_or_removed(self) -> None:
        # Two finalizes of one job can both pass the "does it exist" checks. The one that arrives second must
        # leave the other's files exactly as they are.
        for others in (("_gpt.png", "_manifest.json"), ("_manifest.json",)):
            with self.subTest(other_run_has=others), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                job, args = self.prepared(root)
                stem = job.stem.removesuffix("_job")
                theirs = [job.with_name(stem + suffix) for suffix in others]
                real = render_guard.ImageOps.exif_transpose

                def other_run_finishes_first(image: Image.Image, theirs: list = theirs,
                                             real: object = real) -> Image.Image:
                    for path in theirs:
                        if not path.exists():
                            path.write_bytes(b"other run")
                    return real(image)

                with patch.object(render_guard.ImageOps, "exif_transpose", other_run_finishes_first), \
                        self.assertRaisesRegex(ValueError, "already exists"):
                    render_guard.finalize(args)
                self.assertEqual(self.files(root), sorted(
                    [p.relative_to(root).as_posix() for p in theirs] +
                    [f"out/{stem}_job.json", f"out/{stem}_prompt.txt"]))
                for path in theirs:
                    self.assertEqual(path.read_bytes(), b"other run")


    def test_preview_another_run_creates_meanwhile_is_never_overwritten_or_removed(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            job, args = self.prepared(root)
            stem = job.stem.removesuffix("_job")
            theirs = root / "out" / "_previews" / f"{stem}_gpt_preview.jpg"
            real = render_guard.ImageOps.exif_transpose

            def other_run_makes_preview(image: Image.Image) -> Image.Image:
                theirs.parent.mkdir(parents=True, exist_ok=True)
                theirs.write_bytes(b"other preview")
                return real(image)

            with patch.object(render_guard.ImageOps, "exif_transpose", other_run_makes_preview), \
                    self.assertRaisesRegex(ValueError, "already exists"):
                render_guard.finalize(args)
            self.assertEqual(theirs.read_bytes(), b"other preview")
            self.assertEqual(self.files(root), sorted(
                [theirs.relative_to(root).as_posix(), f"out/{stem}_job.json", f"out/{stem}_prompt.txt"]))

    def test_failed_preview_leaves_no_empty_preview_file_and_keeps_the_result(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            _job, args = self.prepared(root)
            with patch.object(render_guard, "preview", side_effect=OSError("injected")):
                result = render_guard.finalize(args)
            self.assertTrue(Path(result["outputs"]["gpt"]).is_file())
            self.assertTrue(Path(result["manifest_file"]).is_file())
            self.assertEqual([p for p in (root / "out").rglob("*.jpg")], [])

    def test_finalize_refuses_a_dangling_link_in_place_of_any_output(self) -> None:
        # Windows follows a link whose target is missing even with "only if absent", and writes at the far end.
        for suffix in ("_gpt.png", "_manifest.json", "_gpt_preview.jpg"):
            with self.subTest(link=suffix), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                job, args = self.prepared(root)
                stem = job.stem.removesuffix("_job")
                parent = job.parent / "_previews" if suffix.endswith(".jpg") else job.parent
                parent.mkdir(exist_ok=True)
                link = parent / (stem + suffix)
                target = root / "elsewhere.bin"
                make_link(self, link, target)
                with self.assertRaisesRegex(ValueError, "already exists"):
                    render_guard.finalize(args)
                self.assertFalse(target.exists(), "finalize must not write through a link someone put there")
                self.assertTrue(link.is_symlink(), "the link is not this run's to remove")
                self.assertEqual(self.files(root), [f"out/{stem}_job.json", f"out/{stem}_prompt.txt"])

    def linked_preview(self, root: Path, name: str) -> tuple[Path, Path]:
        """Put a link whose target is missing where a preview would be written."""
        link = root / "out" / "_previews" / name
        link.parent.mkdir(parents=True)
        target = root / "elsewhere.bin"
        make_link(self, link, target)
        return link, target

    def test_preview_function_refuses_a_dangling_link(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "source.png"
            Image.new("RGB", (320, 240), "gray").save(source)
            link, target = self.linked_preview(root, "p_preview.jpg")
            with self.assertRaisesRegex(ValueError, "already exists"):
                render_guard.preview(source, root / "out", "p", 960, 72)
            self.assertFalse(target.exists(), "a preview must not be written through a link someone put there")
            self.assertTrue(link.is_symlink(), "the link is not this run's to remove")

    def test_preview_only_and_prepare_refuse_a_dangling_link_before_writing_anything(self) -> None:
        cases = (("--preview-only", "p_input2_preview.jpg"), ("--prepare", "p_attempt1_input2_preview.jpg"))
        for mode, name in cases:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                sources = [root / "first.png", root / "second.png"]
                for source in sources:
                    Image.new("RGB", (320, 240), "gray").save(source)
                link, target = self.linked_preview(root, name)
                extra = ["--style", "s", "--locked-subject", "l"] if mode == "--prepare" else []
                process = run(RENDER_GUARD, mode, "--image", *sources, *extra,
                              "--prefix", "p", "--out-dir", root / "out")
                self.assertFalse(target.exists(), "a preview must not be written through a link someone put there")
                self.assertEqual(process.returncode, 2, process.stdout + process.stderr)
                self.assertIn("already exists", process.stdout + process.stderr)
                self.assertNotIn("Traceback", process.stderr)
                self.assertTrue(link.is_symlink(), "the link is not this run's to remove")
                written = sorted(p.name for p in (root / "out").rglob("*") if not p.is_symlink() and p.is_file())
                self.assertEqual(written, [], "a refused run must not leave half a result")

    def test_a_link_test_is_skipped_only_when_links_cannot_be_made_here(self) -> None:
        # Any other failure to make the link must show up: a skip would let the check silently disappear.
        names = ("test_finalize_refuses_a_dangling_link_in_place_of_any_output",
                 "test_preview_function_refuses_a_dangling_link",
                 "test_preview_only_and_prepare_refuse_a_dangling_link_before_writing_anything")
        cannot = [PermissionError(errno.EPERM, "injected"), PermissionError(errno.EACCES, "injected"),
                  OSError(errno.ENOTSUP, "injected"), NotImplementedError("injected")]
        must_fail = [OSError(errno.ENOSPC, "injected")]
        if os.name == "nt":
            cannot.append(OSError(errno.EINVAL, "injected", None, 1314))  # no privilege to create links
            cannot.append(PermissionError(errno.EACCES, "injected", None, 5))  # access denied
            must_fail.append(PermissionError(errno.EACCES, "injected", None, 32))  # sharing violation
        for name in names:
            for error in (*cannot, *must_fail):
                with self.subTest(test=name, error=error), patch.object(Path, "symlink_to", side_effect=error):
                    result = unittest.TestResult()
                    type(self)(name).run(result)
                    skips = error in cannot
                    self.assertEqual((bool(result.skipped), bool(result.errors)), (skips, not skips))
                    self.assertEqual(result.failures, [])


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
                    self.assertEqual(done.returncode, 0, done.stderr[-600:])
                    self.assertIn("job_file", json.loads(done.stdout))

    def test_normal_korean_paths_are_still_printed_as_readable_text(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            out_dir = Path(folder) / "건축폴더"
            done = subprocess.run(
                [sys.executable, "-B", str(RENDER_GUARD), "--prepare", "--prompt", "a cabin", "--out-dir",
                 str(out_dir), "--prefix", "kor"],
                capture_output=True, text=True, encoding="cp949", check=False, env={**os.environ, **self.CP949})
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("건축폴더", done.stdout)


class EnsurePillowTests(unittest.TestCase):
    """`--init` may install Pillow for a new user. These cover what that user sees (found 2026-12-12 on a fresh
    Python): the install worked but the same run then died with a traceback, because the user's package folder
    did not exist yet when Python started and so was not on sys.path."""

    MISSING = "renderboss_pillow_stand_in"  # a module name that is never installed

    def test_installed_during_this_run_is_importable_in_this_run(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            user_site = Path(folder) / "site-packages"  # does not exist yet, like a brand-new Python user folder

            def fake_pip(*_a: object, **_k: object) -> int:
                package = user_site / self.MISSING
                package.mkdir(parents=True)
                (package / "__init__.py").write_text("", encoding="utf-8")
                return 0

            saved = list(sys.path)
            self.addCleanup(lambda: (sys.path.__setitem__(slice(None), saved), importlib.invalidate_caches(),
                                     sys.modules.pop(self.MISSING, None)))
            self.assertIsNone(importlib.util.find_spec(self.MISSING))
            with patch.object(render_guard.subprocess, "check_call", side_effect=fake_pip) as pip, \
                    patch.object(render_guard.site, "getusersitepackages", return_value=str(user_site)):
                render_guard.ensure_pillow(["--init"], module=self.MISSING)
            pip.assert_called_once()
            self.assertIsNotNone(importlib.util.find_spec(self.MISSING))

    def test_a_failed_install_stops_with_one_short_message_and_no_traceback(self) -> None:
        failure = subprocess.CalledProcessError(1, ["python", "-m", "pip", "install", "--user", "Pillow"])
        with patch.object(render_guard.subprocess, "check_call", side_effect=failure), \
                self.assertRaises(SystemExit) as caught:
            render_guard.ensure_pillow(["--init"], module=self.MISSING)
        message = str(caught.exception)
        self.assertIn("Pillow could not be installed", message)
        self.assertIn("requirements.txt", message)
        self.assertNotIn("Traceback", message)
        self.assertNotIn("CalledProcessError", message)

    def test_an_install_that_changes_nothing_says_to_run_it_again(self) -> None:
        with patch.object(render_guard.subprocess, "check_call", return_value=0), \
                self.assertRaises(SystemExit) as caught:
            render_guard.ensure_pillow(["--init"], module=self.MISSING)
        self.assertIn("again", str(caught.exception))

    def test_without_init_or_with_no_install_pip_is_never_started(self) -> None:
        for argv in (["--prepare"], ["--init", "--no-install"]):
            with self.subTest(argv=argv), patch.object(render_guard.subprocess, "check_call") as pip:
                with self.assertRaises(SystemExit) as caught:
                    render_guard.ensure_pillow(argv, module=self.MISSING)
                pip.assert_not_called()
                self.assertIn("Pillow is missing", str(caught.exception))

    def test_nothing_happens_when_pillow_is_already_there(self) -> None:
        with patch.object(render_guard.subprocess, "check_call") as pip:
            render_guard.ensure_pillow(["--init"])
        pip.assert_not_called()



class ErrorGuidanceTests(unittest.TestCase):
    def test_missing_output_and_preview_collision_guidance(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            src = root / "input.png"
            Image.new("RGB", (160, 90), (120, 140, 160)).save(src, "PNG")
            prep = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(RENDER_GUARD),
                 "--prepare", "--out-dir", str(root / "out"), "--prompt", "test render",
                 "--locked-subject", "building", "--image", str(src), "--no-install"],
                capture_output=True, text=True, check=True,
            )
            job_path = Path(json.loads(prep.stdout)["job_file"])
            missing = root / "does_not_exist.png"

            fin_missing = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(RENDER_GUARD),
                 "--finalize", "--job", str(job_path), "--output", str(missing)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(fin_missing.returncode, 2)
            fin_err_line = fin_missing.stderr.strip().splitlines()[-1]
            self.assertIn("--output", fin_err_line)

            ver_missing = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(BUILTIN_GUARD),
                 "--verify", "--job", str(job_path), "--output", str(missing)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(ver_missing.returncode, 2)
            ver_err_line = ver_missing.stderr.strip().splitlines()[-1]
            self.assertIn("--output", ver_err_line)

            generated = root / "raw.png"
            Image.new("RGB", (160, 90), (100, 120, 140)).save(generated, "PNG")
            dest = job_path.with_name(job_path.stem.removesuffix("_job") + "_gpt.png")
            preview = dest.parent / "_previews" / f"{dest.stem}_preview.jpg"
            preview.parent.mkdir(parents=True, exist_ok=True)
            preview.write_bytes(b"existing")

            fin_preview = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(RENDER_GUARD),
                 "--finalize", "--job", str(job_path), "--output", str(generated)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(fin_preview.returncode, 2)
            prev_err_line = fin_preview.stderr.strip().splitlines()[-1]
            self.assertIn("--prepare", prev_err_line)
            self.assertIn("--attempt", prev_err_line)
            self.assertIn("--job", prev_err_line)

            # --prepare preview collision guidance
            prep_dup = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(RENDER_GUARD),
                 "--prepare", "--out-dir", str(root / "out"), "--prompt", "test render",
                 "--locked-subject", "building", "--image", str(src), "--no-install"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(prep_dup.returncode, 2)
            prep_err_line = prep_dup.stderr.strip().splitlines()[-1]
            self.assertIn("--attempt", prep_err_line)
            self.assertIn("--prefix", prep_err_line)

            # --preview-only preview collision guidance
            prev_only1 = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(RENDER_GUARD),
                 "--preview-only", "--out-dir", str(root / "po"), "--prefix", "pv",
                 "--image", str(src), "--no-install"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(prev_only1.returncode, 0, prev_only1.stderr)
            prev_only2 = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(RENDER_GUARD),
                 "--preview-only", "--out-dir", str(root / "po"), "--prefix", "pv",
                 "--image", str(src), "--no-install"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(prev_only2.returncode, 2)
            po_err_line = prev_only2.stderr.strip().splitlines()[-1]
            self.assertIn("--prefix", po_err_line)
            self.assertIn("--out-dir", po_err_line)

if __name__ == "__main__":
    unittest.main()
