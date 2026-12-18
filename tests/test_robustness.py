"""Regression tests for malformed or hostile inputs: the CLIs must fail cleanly (exit 2, no traceback)."""

from __future__ import annotations

import argparse
import errno
import importlib.util
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import zlib
from pathlib import Path
from types import SimpleNamespace
from typing import ClassVar
from unittest.mock import patch

from PIL import Image

from scripts import builtin_guard, comfy_connector, render_guard
from tests.test_comfy_connector import MODELS, MockComfy

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
RENDER_GUARD = SCRIPTS / "render_guard.py"
BUILTIN_GUARD = SCRIPTS / "builtin_guard.py"
CONNECTOR = SCRIPTS / "comfy_connector.py"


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
    return subprocess.run([sys.executable, str(script), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", check=False,
                          env={**os.environ, **env} if env else None)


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
                                  ("null_resolution", json.dumps({"target_aspect_ratio": "16:9",
                                                                  "requested_resolution": None})),
                                  ("bad_ratio", json.dumps({"target_aspect_ratio": "9:5",
                                                            "requested_resolution": "2K"}))):
                with self.subTest(job=name):
                    job = root / f"{name}_job.json"
                    job.write_text(content, encoding="utf-8")
                    self.assert_clean_failure(run(BUILTIN_GUARD, "--verify", "--job", job,
                                                  "--output", output))

    def test_deeply_nested_job_file_is_rejected_cleanly(self) -> None:
        # RecursionError is not a ValueError, so the JSON parser giving up used to escape as a traceback.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "result.png"
            Image.new("RGB", (160, 90), "gray").save(output)
            job = root / "deep_job.json"
            job.write_text("[" * 100_000 + "]" * 100_000, encoding="utf-8")
            for script, args in ((RENDER_GUARD, ("--finalize", "--job", job, "--output", output)),
                                 (BUILTIN_GUARD, ("--verify", "--job", job, "--output", output)),
                                 # a closed port: if the rejection ever broke, this must not reach a real ComfyUI
                                 (CONNECTOR, ("--run", "--job", job, "--comfy-url", "http://127.0.0.1:9"))):
                with self.subTest(script=script.name):
                    process = run(script, *args)
                    self.assert_clean_failure(process)
                    self.assertIn("nested too deeply", process.stderr)

    def test_deeply_nested_server_answer_is_reported_not_raised(self) -> None:
        deep = b"[" * 100_000 + b"]" * 100_000
        client = comfy_connector.ComfyClient("http://127.0.0.1:8188")
        client._call = lambda *args, **kwargs: deep  # no network: only the parsing of the answer is under test
        with self.subTest(answer="system_stats"), self.assertRaisesRegex(
                comfy_connector.ConnectorError, "nested too deeply"):
            client.check()
        with self.subTest(answer="upload"), self.assertRaisesRegex(
                comfy_connector.ConnectorError, "nested too deeply"):
            client.upload(b"png")

    def test_valid_but_too_deep_server_answer_is_not_called_invalid_json(self) -> None:
        client = comfy_connector.ComfyClient("http://127.0.0.1:8188")
        client._call = lambda *args, **kwargs: b"[" * 501 + b"]" * 501
        with self.assertRaises(comfy_connector.ConnectorError) as caught:
            client.check()
        self.assertIn("nested too deeply", str(caught.exception))
        self.assertNotIn("is not JSON", str(caught.exception))

    def test_unused_deep_metadata_does_not_lose_a_finished_image(self) -> None:
        # The generation is already paid for at this point: metadata nobody reads must not discard it.
        image = {"filename": "a.png", "subfolder": "", "type": "temp"}
        meta = "[" * 300 + "]" * 300
        answer = ('{"pid-1": {"outputs": {"30": {"images": [' + json.dumps(image) + ']}}, "meta": ' + meta + "}}")
        client = comfy_connector.ComfyClient("http://127.0.0.1:8188")
        client._call = lambda *args, **kwargs: answer.encode()
        self.assertEqual(client.wait("pid-1", timeout=5), image)

    def test_parsable_but_deep_job_file_is_rejected_before_anything_is_sent(self) -> None:
        # Each Python version can read deeper than it can write back, so a job that parses could still
        # crash on save -- in --run that happened after the generation had already been submitted.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "source.png"
            Image.new("RGB", (64, 48), "gray").save(source)
            prepared = run(RENDER_GUARD, "--prepare", "--image", source, "--prompt", "p",
                           "--locked-subject", "b", "--out-dir", root / "out", "--no-install")
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            job = Path(json.loads(prepared.stdout)["job_file"])
            original = job.read_text(encoding="utf-8").rstrip()
            for depth in (600, 1_200, 2_900, 16_200):  # 1_200 and 16_200 sit in the 3.12 and 3.14 gaps
                job.write_text(original[:-1] + ', "extra": ' + "[" * depth + "]" * depth + "}", encoding="utf-8")
                with self.subTest(depth=depth), MockComfy() as mock:
                    process = run(CONNECTOR, "--run", "--job", job, "--comfy-url", mock.base, "--timeout", 30)
                    self.assert_clean_failure(process)
                    self.assertIn("nested too deeply", process.stderr)
                    self.assertEqual(mock.log, [], "nothing may be sent for a rejected job")

    def test_job_text_that_cannot_be_saved_is_rejected_before_any_work(self) -> None:
        # A lone surrogate parses fine but cannot be written as UTF-8. It used to fail only when the job or
        # manifest was saved: after the generation was submitted, or after the final image was written.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "source.png"
            Image.new("RGB", (64, 48), "gray").save(source)
            prepared = run(RENDER_GUARD, "--prepare", "--image", source, "--prompt", "p",
                           "--locked-subject", "b", "--out-dir", root / "out", "--no-install")
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            job = Path(json.loads(prepared.stdout)["job_file"])
            original = job.read_text(encoding="utf-8").rstrip()
            before = sorted(path.name for path in (root / "out").iterdir())
            for field in ('"engine": "\\ud800"', '"extra": {"\\udfff": 1}'):
                job.write_text(original[:-1] + ", " + field + "}", encoding="utf-8")
                with MockComfy() as mock:
                    attempts = {  # --run goes last: when it succeeds it rewrites the job the others would read
                        "finalize": run(RENDER_GUARD, "--finalize", "--job", job, "--output", source),
                        "verify": run(BUILTIN_GUARD, "--verify", "--job", job, "--output", source),
                        "run": run(CONNECTOR, "--run", "--job", job, "--comfy-url", mock.base, "--timeout", 30),
                    }
                    for name, process in attempts.items():
                        with self.subTest(field=field, command=name):
                            self.assert_clean_failure(process)
                            self.assertIn("cannot be saved as UTF-8", process.stderr)
                    self.assertEqual(mock.log, [], "nothing may be sent for a rejected job")
                    self.assertEqual(sorted(path.name for path in (root / "out").iterdir()), before)

    def test_paired_surrogates_are_ordinary_text(self) -> None:
        self.assertEqual(builtin_guard.parse_job('{"name": "\\ud83c\\udfe0"}'), {"name": chr(0x1F3E0)})

    def test_unsavable_server_text_does_not_lose_a_finished_image(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            prepared = run(RENDER_GUARD, "--prepare", "--prompt", "p", "--out-dir", root / "out",
                           "--aspect-ratio", "16:9", "--no-install")
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            job = Path(json.loads(prepared.stdout)["job_file"])
            with MockComfy(version="0.39.0\ud800") as mock:
                process = run(CONNECTOR, "--run", "--job", job, "--comfy-url", mock.base, "--timeout", 30)
            self.assertEqual(process.returncode, 0, process.stderr)
            saved = json.loads(job.read_text(encoding="utf-8"))
            self.assertEqual(saved["review_status"], "generated_pending_finalize")
            self.assertIn("ComfyUI 0.39.0?", saved["engine"])

    def test_nothing_is_needed_from_the_server_after_the_image_is_downloaded(self) -> None:
        # A second status request after the raw image was saved could fail (server closed, bad answer) and
        # leave the job unrecorded, with the existing raw image blocking every retry.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            prepared = run(RENDER_GUARD, "--prepare", "--prompt", "p", "--out-dir", root / "out",
                           "--aspect-ratio", "16:9", "--no-install")
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            job = Path(json.loads(prepared.stdout)["job_file"])
            with MockComfy() as mock:
                client = comfy_connector.ComfyClient(mock.base)
                real_call, downloaded = client._call, []

                def gone_after_download(method: str, path: str, *args: object, **kwargs: object) -> bytes:
                    if downloaded:
                        raise comfy_connector.ComfyOffline("server closed")
                    data = real_call(method, path, *args, **kwargs)
                    if path.startswith("/view"):
                        downloaded.append(path)
                    return data

                client._call = gone_after_download
                result = comfy_connector.run_job(job, client, timeout=30)
            saved = json.loads(job.read_text(encoding="utf-8"))
            self.assertEqual(saved["review_status"], "generated_pending_finalize")
            self.assertIn("ComfyUI 0.39.0 / ", saved["engine"])
            self.assertTrue(Path(result["raw_output"]).is_file())

    def test_unsavable_model_name_does_not_lose_a_finished_image(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            prepared = run(RENDER_GUARD, "--prepare", "--prompt", "p", "--out-dir", root / "out",
                           "--aspect-ratio", "16:9", "--no-install")
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            job = Path(json.loads(prepared.stdout)["job_file"])
            models = {"UnetLoaderGGUF": ("unet_name", ["qwen-image-2512-Q6_K\ud800.gguf"])}
            with patch.dict(MODELS, models), MockComfy() as mock:
                process = run(CONNECTOR, "--run", "--job", job, "--comfy-url", mock.base, "--timeout", 30)
            self.assertEqual(process.returncode, 0, process.stderr)
            saved = json.loads(job.read_text(encoding="utf-8"))
            self.assertEqual(saved["generation"]["unet"], "qwen-image-2512-Q6_K?.gguf")
            self.assertIn("qwen-image-2512-Q6_K?.gguf", saved["engine"])

    def test_nesting_limit_boundary(self) -> None:
        limit = builtin_guard.MAX_JSON_DEPTH
        self.assertEqual(limit, 500)  # pinned: Python 3.12 stops writing indented JSON at about 990 levels
        for opening, closing in (("[", "]"), ('{"k":', "}")):
            with self.subTest(container=opening):
                inner = "[]" if opening == "[" else "{}"
                allowed = opening * (limit - 1) + inner + closing * (limit - 1)
                builtin_guard.parse_json(allowed, "Test data")
                with self.assertRaisesRegex(ValueError, "nested too deeply"):
                    builtin_guard.parse_json(opening + allowed + closing, "Test data")
        self.assertEqual(builtin_guard.parse_json('"text"', "Test data"), "text")
        wide = "[" + ",".join(["[1]"] * 5_000) + "]"  # many siblings are not depth
        self.assertEqual(len(builtin_guard.parse_json(wide, "Test data")), 5_000)

    def test_deep_server_error_detail_is_summarised_as_text(self) -> None:
        detail = '{"error": ' + "[" * 990 + "]" * 990 + "}"
        summary = comfy_connector.ComfyClient._summarise(detail)
        self.assertTrue(summary.startswith('{"error": [['), summary[:40])
        self.assertLessEqual(len(summary), 600)

    def test_builtin_verify_rejects_oversized_output_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            prepared = run(BUILTIN_GUARD, "--prepare", "--prompt", "p", "--out-dir", root / "out")
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            job = json.loads(prepared.stdout)["job_file"]
            bomb = root / "bomb.png"
            write_oversized_png(bomb)
            self.assert_clean_failure(run(BUILTIN_GUARD, "--verify", "--job", job, "--output", bomb))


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

    def test_atomic_write_never_goes_through_a_link_left_at_the_part_name(self) -> None:
        # The temporary file used to be "<name>.part": a link put there received the picture.
        for existing in (None, b"keep me"):
            with self.subTest(existing=existing), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                final, link, target = root / "job_raw.png", root / "job_raw.png.part", root / "elsewhere.bin"
                if existing is not None:
                    target.write_bytes(existing)
                make_link(self, link, target)
                comfy_connector._write_atomic(final, b"new data")
                self.assertEqual(target.read_bytes() if target.exists() else None, existing,
                                 "the data must not be written through a link someone put there")
                self.assertFalse(final.is_symlink(), "the result must be a real file, not the link")
                self.assertEqual(final.read_bytes(), b"new data")
                self.assertTrue(link.is_symlink(), "the link is not this run's to remove")

    def test_failed_atomic_write_leaves_no_temporary_file(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch.object(comfy_connector.os, "replace", side_effect=OSError("injected")), \
                    self.assertRaisesRegex(OSError, "injected"):
                comfy_connector._write_atomic(root / "job_raw.png", b"new data")
            self.assertEqual(list(root.iterdir()), [])

    def test_atomic_write_keeps_a_file_that_already_has_the_temporary_name(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            real, theirs = Path.open, []

            def someone_got_there_first(path: Path, mode: str = "r", *args: object, **kwargs: object) -> object:
                if mode == "xb":
                    path.write_bytes(b"theirs")
                    theirs.append(path)
                return real(path, mode, *args, **kwargs)

            with patch.object(Path, "open", someone_got_there_first), self.assertRaises(FileExistsError):
                comfy_connector._write_atomic(root / "job_raw.png", b"new data")
            self.assertEqual(list(root.iterdir()), theirs, "a file this run did not create must stay")
            self.assertEqual(theirs[0].read_bytes(), b"theirs")

    def test_failed_atomic_write_keeps_a_file_that_replaced_the_temporary_one(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            real_replace = os.replace

            def swapped_then_failed(source: Path, _destination: Path) -> None:
                other = root / "other.bin"
                other.write_bytes(b"theirs")
                # A transient Windows read handle can prevent the test swap. Require a real swap.
                for attempt in range(6):
                    try:
                        real_replace(other, source)
                        break
                    except PermissionError as exc:
                        if getattr(exc, "winerror", None) not in (5, 32) or attempt == 5:
                            raise
                        time.sleep(0.02 * (attempt + 1))
                raise OSError("injected")

            with patch.object(comfy_connector.os, "replace", swapped_then_failed), \
                    self.assertRaisesRegex(OSError, "injected"):
                comfy_connector._write_atomic(root / "job_raw.png", b"new data")
            self.assertEqual([p.read_bytes() for p in root.iterdir()], [b"theirs"])

    def test_failed_atomic_write_keeps_changed_file_even_with_same_file_number(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)

            def changed_then_failed(source: Path, _destination: Path) -> None:
                stamp = source.stat().st_mtime_ns + 2_000_000_000
                source.write_bytes(b"replaced")
                os.utime(source, ns=(stamp, stamp))
                raise OSError("injected")

            with patch.object(comfy_connector.os, "replace", changed_then_failed), \
                    self.assertRaisesRegex(OSError, "injected"):
                comfy_connector._write_atomic(root / "job_raw.png", b"new data")
            self.assertEqual([p.read_bytes() for p in root.iterdir()], [b"replaced"])

    def test_failed_atomic_write_keeps_a_temporary_file_it_could_not_identify(self) -> None:
        # Without its identity nothing tells whether the file at that name is still this run's: leave it.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch.object(comfy_connector.os, "lstat", side_effect=OSError("injected")), \
                    self.assertRaisesRegex(OSError, "injected"):
                comfy_connector._write_atomic(root / "job_raw.png", b"new data")
            self.assertEqual([p.suffix for p in root.iterdir()], [".part"])

    def test_atomic_write_requires_a_known_file_number_for_replace_and_cleanup(self) -> None:
        attrs = {"st_dev": 77, "st_size": 8, "st_mtime_ns": 333, "st_ctime_ns": 444}
        known = SimpleNamespace(st_ino=5, **attrs)
        for unknown in (SimpleNamespace(st_ino=0, **attrs), SimpleNamespace(**attrs)):
            for written, first, expected_calls in (
                (unknown, unknown, 0), (unknown, known, 0), (known, unknown, 0), (known, known, 1),
            ):
                error = "injected" if expected_calls else "Temporary file changed before replacement"
                with self.subTest(written=written, first=first), tempfile.TemporaryDirectory() as tmp:
                    with (
                        patch.object(os, "fstat", return_value=written),
                        patch.object(os, "lstat", side_effect=[first, unknown]),
                        patch.object(os, "replace", side_effect=OSError("injected")) as replace,
                        patch.object(Path, "unlink") as unlink,
                        self.assertRaisesRegex(OSError, error),
                    ):
                        comfy_connector._write_atomic(Path(tmp) / "result.png", b"new data")
                    self.assertEqual(replace.call_count, expected_calls)
                    unlink.assert_not_called()
                    self.assertEqual([p.suffix for p in Path(tmp).iterdir()], [".part"])

    def test_one_failed_identity_check_is_enough_to_keep_the_file(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            real_lstat = os.lstat

            def fail_once(path: Path) -> os.stat_result:
                check.side_effect = real_lstat
                raise OSError("unidentified")

            with patch.object(os, "lstat", side_effect=fail_once) as check, \
                    self.assertRaisesRegex(OSError, "unidentified"):
                comfy_connector._write_atomic(root / "job_raw.png", b"new data")
            self.assertEqual([p.suffix for p in root.iterdir()], [".part"])

    def test_the_longest_job_name_that_used_to_work_still_saves_the_image_and_the_record(self) -> None:
        # "<name>_job.json.part" reached the 255-character limit of a file name with a 232-character prefix.
        # A temporary name built on the real name must not be longer than that: the image would be saved, the
        # record would not, and the existing image would then block every retry.
        with tempfile.TemporaryDirectory() as folder:
            # The \\?\ form lets Windows go past 260 characters for the whole path on any PC.
            root = Path("\\\\?\\" + str(Path(folder).resolve())) if os.name == "nt" else Path(folder)
            try:
                prepared = run(RENDER_GUARD, "--prepare", "--prompt", "p", "--out-dir", root / "out",
                               "--prefix", "a" * 232, "--aspect-ratio", "16:9", "--no-install")
                self.assertEqual(prepared.returncode, 0, prepared.stderr)
                job = Path(json.loads(prepared.stdout)["job_file"])
                self.assertEqual(len(job.name + ".part"), 255)
                with MockComfy() as mock:
                    result = comfy_connector.run_job(job, comfy_connector.ComfyClient(mock.base), timeout=30)
                self.assertTrue(Path(result["raw_output"]).is_file())
                saved = json.loads(job.read_text(encoding="utf-8"))
                self.assertEqual(saved["review_status"], "generated_pending_finalize")
                self.assertEqual([p.name for p in (root / "out").glob("*.part")], [])
            finally:
                shutil.rmtree(root / "out", ignore_errors=True)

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
                 "test_atomic_write_never_goes_through_a_link_left_at_the_part_name",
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


class JobWordingTests(unittest.TestCase):
    """A job file is read by whichever tool draws the picture (Codex, Antigravity or ComfyUI), so it must not say that
    ComfyUI is the only backend."""

    def test_prepare_output_does_not_name_comfyui_as_the_backend(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run([sys.executable, "-B", str(RENDER_GUARD), "--prepare", "--prompt", "p",
                                   "--out-dir", folder, "--aspect-ratio", "16:9"],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
            self.assertEqual(done.returncode, 0, done.stderr)
            job = next(Path(folder).glob("*_job.json")).read_text(encoding="utf-8")
            for text in ("ComfyUI", "local image backend"):
                with self.subTest(text=text):
                    self.assertNotIn(text, job)

    def test_init_tells_the_agent_to_settle_the_tool_with_the_user(self) -> None:
        done = subprocess.run([sys.executable, "-B", str(RENDER_GUARD), "--init", "--no-install"],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
        check = json.loads(done.stdout)["backend_check"]
        self.assertNotIn("ComfyUI", check)
        self.assertIn("user", check)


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
