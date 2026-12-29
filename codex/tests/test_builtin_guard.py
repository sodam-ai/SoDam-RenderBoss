from __future__ import annotations

import argparse
import errno
import importlib.util
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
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


def args(out_dir: Path, **overrides: object) -> argparse.Namespace:
    defaults = {
        "image": [], "mask": None, "prompt": "A modern public library", "locked_subject": "",
        "style": "", "edit_area": "", "keep_text": "", "extra": "", "avoid": "",
        "aspect_ratio": "auto", "resolution": "2K", "size": None,
        "out_dir": out_dir, "prefix": "test",
    }
    defaults.update(overrides)
    return argparse.Namespace(**defaults)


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


class BuiltinGuardTests(unittest.TestCase):
    def test_failed_text_write_keeps_unidentifiable_file(self) -> None:
        attrs = {"st_dev": 1, "st_size": 0, "st_mtime_ns": 1, "st_ctime_ns": 2}
        for info in (SimpleNamespace(st_ino=0, **attrs), SimpleNamespace(**attrs)):
            with self.subTest(info=info), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "job.json"
                with (
                    patch.object(os, "fstat", return_value=info),
                    patch.object(Path, "lstat", return_value=info),
                    self.assertRaises(UnicodeEncodeError),
                ):
                    builtin_guard.create_new(path, "\ud800", "Job", "retry")
                self.assertTrue(path.is_file())

    def test_prompt_failure_preserves_replaced_job(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            job = root / "test_job.json"
            create = builtin_guard.create_new

            def fail_prompt(path, text, label, advice):
                if label == "Prompt":
                    other = root / "other.json"
                    other.write_bytes(b"other job")
                    replace_when_released(other, job)
                    raise OSError("injected")
                return create(path, text, label, advice)

            with patch.object(builtin_guard, "create_new", fail_prompt), self.assertRaisesRegex(OSError, "injected"):
                builtin_guard.prepare(args(root))
            self.assertEqual(job.read_bytes() if job.exists() else None, b"other job")

    def test_generation_prepares_keyless_job(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            result = builtin_guard.prepare(args(Path(folder)))
            self.assertFalse(result["api_key_required"])
            self.assertEqual(result["target_aspect_ratio"], "16:9")
            self.assertFalse(result["resolution_guaranteed"])
            self.assertIn("public library", Path(result["prompt_file"]).read_text())

    def test_edit_uses_primary_image_ratio_and_locks_building(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "input.png"
            Image.new("RGB", (1200, 800)).save(source)
            result = builtin_guard.prepare(args(Path(folder), image=[source], prompt="", style="daylight", locked_subject="Two floors, seven windows"))
            self.assertEqual(result["target_aspect_ratio"], "3:2")
            self.assertIn("Two floors, seven windows", Path(result["prompt_file"]).read_text())

    def test_edit_requires_constraints(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "input.png"
            Image.new("RGB", (100, 100)).save(source)
            with self.assertRaisesRegex(ValueError, "locked-subject"):
                builtin_guard.prepare(args(Path(folder), image=[source]))

    def test_existing_job_is_not_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            options = args(Path(folder))
            builtin_guard.prepare(options)
            with self.assertRaisesRegex(ValueError, "already exists"):
                builtin_guard.prepare(options)

    def test_verify_checks_ratio_and_leaves_semantic_review_pending(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            result = builtin_guard.prepare(args(root))
            image = root / "output.png"
            Image.new("RGB", (1600, 900)).save(image)
            checked = builtin_guard.verify(argparse.Namespace(job=Path(result["job_file"]), output=image))
            self.assertTrue(checked["aspect_ratio_pass"])
            self.assertEqual(checked["semantic_review"], "pending_visual_inspection")
            self.assertEqual(json.loads((root / "test_output_verification.json").read_text())["width"], 1600)

    def test_verify_flags_wrong_ratio(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            result = builtin_guard.prepare(args(root))
            image = root / "square.png"
            Image.new("RGB", (1024, 1024)).save(image)
            checked = builtin_guard.verify(argparse.Namespace(job=Path(result["job_file"]), output=image))
            self.assertFalse(checked["aspect_ratio_pass"])

    def test_verify_accepts_an_edit_result_that_keeps_an_odd_photo_ratio(self) -> None:
        """531x376 (1.412) is ~6% from the nearest preset 4:3: an automatic edit is checked against the photo."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "input.png"
            Image.new("RGB", (531, 376)).save(source)
            prepared = builtin_guard.prepare(args(root, image=[source], prompt="", style="daylight",
                                                  locked_subject="Two floors"))
            self.assertEqual(prepared["target_aspect_ratio"], "4:3")  # the preset label is unchanged
            output = root / "output.png"
            Image.new("RGB", (1152, 816)).save(output)
            checked = builtin_guard.verify(argparse.Namespace(job=Path(prepared["job_file"]), output=output))
            self.assertTrue(checked["aspect_ratio_pass"])

    def test_verify_stays_strict_for_an_explicit_ratio_and_for_old_job_files(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "input.png"
            Image.new("RGB", (1000, 1000)).save(source)
            prepared = builtin_guard.prepare(args(root, image=[source], prompt="", style="daylight",
                                                  locked_subject="Two floors", aspect_ratio="16:9"))
            square = root / "square.png"
            Image.new("RGB", (1000, 1000)).save(square)
            checked = builtin_guard.verify(argparse.Namespace(job=Path(prepared["job_file"]), output=square))
            self.assertFalse(checked["aspect_ratio_pass"])
            # a job written before this fix has no ratio_basis: it must keep the old preset-based check
            old = json.loads(Path(prepared["job_file"]).read_text(encoding="utf-8"))
            old.pop("ratio_basis", None)
            old.pop("source_size", None)
            old["target_aspect_ratio"] = "4:3"
            old_path = root / "old_job.json"
            old_path.write_text(json.dumps(old), encoding="utf-8")
            odd = root / "odd.png"
            Image.new("RGB", (1152, 816)).save(odd)
            self.assertFalse(builtin_guard.verify(argparse.Namespace(job=old_path, output=odd))["aspect_ratio_pass"])

    def test_edit_instruction_asks_for_the_photos_own_proportions_not_the_preset(self) -> None:
        """Codex review 19: the prompt said 'Target composition: 4:3' for a 531x376 photo while verify checks against
        the photo, so a generator that obeyed the prompt would be rejected."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "input.png"
            Image.new("RGB", (531, 376)).save(source)
            auto = builtin_guard.prepare(args(root, image=[source], prompt="", style="daylight",
                                              locked_subject="Two floors", prefix="auto"))
            text = Path(auto["prompt_file"]).read_text(encoding="utf-8")
            self.assertIn("531x376", text)
            self.assertNotIn("Target composition: 4:3", text)
            explicit = builtin_guard.prepare(args(root, image=[source], prompt="", style="daylight",
                                                  locked_subject="Two floors", aspect_ratio="16:9", prefix="exp"))
            self.assertIn("Target composition: 16:9", Path(explicit["prompt_file"]).read_text(encoding="utf-8"))
            generated = builtin_guard.prepare(args(root, prefix="gen"))
            self.assertIn("Target composition: 16:9", Path(generated["prompt_file"]).read_text(encoding="utf-8"))

    def test_masked_finalize_accepts_an_odd_photo_ratio_end_to_end(self) -> None:
        """Codex review 19: the 531x376 case existed only for verify; run it through the real --finalize with a mask."""
        import subprocess
        import sys
        guard = Path(__file__).resolve().parents[1] / "scripts" / "render_guard.py"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "input.png"
            Image.new("RGB", (531, 376), (90, 100, 110)).save(source)
            mask = Image.new("RGBA", (531, 376), (0, 0, 0, 255))
            mask.paste((0, 0, 0, 0), (0, 0, 531, 60))
            mask.save(root / "mask.png")
            out = root / "out"

            def run(*arguments: object) -> subprocess.CompletedProcess:
                return subprocess.run([sys.executable, "-X", "utf8", "-B", str(guard), *map(str, arguments)],
                                      capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)

            prepared = run("--prepare", "--image", source, "--mask", root / "mask.png", "--locked-subject", "building",
                           "--style", "sky", "--out-dir", out, "--prefix", "m")
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            generated = root / "generated.png"
            Image.new("RGB", (531, 376), (200, 120, 60)).save(generated)  # the size Codex really returned
            finalized = run("--finalize", "--job", out / "m_attempt1_job.json", "--output", generated)
            self.assertEqual(finalized.returncode, 0, finalized.stderr + finalized.stdout)
            self.assertIn('"aspect_ratio_pass": true', finalized.stdout)

    def test_expected_ratio_ignores_absurd_or_malformed_source_sizes(self) -> None:
        """A source_size of 10**400 once overflowed and crashed finalize/verify with a traceback."""
        for bad in ([0, 100], [100, 0], [-5, 10], ["a", 1], [1], [1, 2, 3], None, "531x376", [True, True],
                    [1.5, 2.0], [10**18, 1], [1, 10**18], [10**400, 1], {"w": 1}):
            with self.subTest(source_size=bad):
                job = {"target_aspect_ratio": "4:3", "ratio_basis": "source_image", "source_size": bad}
                self.assertAlmostEqual(builtin_guard.expected_ratio(job), 4 / 3)
        good = {"target_aspect_ratio": "4:3", "ratio_basis": "source_image", "source_size": [531, 376]}
        self.assertAlmostEqual(builtin_guard.expected_ratio(good), 531 / 376)

    def test_multiple_references_and_mask_are_recorded(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, reference, mask = (root / name for name in ("source.png", "reference.png", "mask.png"))
            for path in (source, reference):
                Image.new("RGB", (1200, 800)).save(path)
            Image.new("RGBA", (1200, 800), (255, 255, 255, 0)).save(mask)
            result = builtin_guard.prepare(args(root, image=[source, reference], mask=mask, style="daylight", locked_subject="Three floors", keep_text="LIBRARY"))
            self.assertEqual(len(result["images"]), 2)
            self.assertEqual(result["mask_reference"], str(mask.resolve()))
            self.assertIn("LIBRARY", Path(result["prompt_file"]).read_text())

    def test_prefix_cannot_escape_output_directory(self) -> None:
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(ValueError, "prefix"):
            builtin_guard.prepare(args(Path(folder), prefix="../outside"))

    def test_original_gpt_size_constraints_are_preserved(self) -> None:
        self.assertEqual(builtin_guard.parse_pixel_size("1536x864"), (1536, 864))
        builtin_guard.validate_gpt_size(1536, 864)
        with self.assertRaisesRegex(ValueError, "multiples of 16"):
            builtin_guard.validate_gpt_size(1600, 900)
        with self.assertRaisesRegex(ValueError, "positive"):
            builtin_guard.parse_pixel_size("0x864")


class ConcurrentUseTests(unittest.TestCase):
    """Two runs that start at the same moment must not both believe they own the same job (found 2026-12-12).

    The race is forced, not hoped for: every run is held at its FIRST write of any guarded file (whichever one the
    code writes first) until all the runs have arrived, so every run has already passed any "does it exist yet" look.
    Only an atomic "create only if absent" lets exactly one of them through. The helper also fails the test if the
    runs did not really meet there, so a slow machine can never turn it into a test that passes without testing.
    """

    def race(self, markers: tuple[str, ...], *works: object) -> list:
        gate = threading.Barrier(len(works), timeout=15)
        held: set[int] = set()  # each run is held only once, at the first guarded write it reaches
        arrived: list[int] = []
        broken: list[str] = []
        real_write_text, real_open = Path.write_text, Path.open

        def hold(path: Path) -> None:
            run_id = threading.get_ident()
            if run_id in held or not path.name.endswith(markers):
                return
            held.add(run_id)
            arrived.append(run_id)
            try:
                gate.wait()
            except threading.BrokenBarrierError:
                broken.append(path.name)

        def write_text(self: Path, *a: object, **k: object) -> int:
            hold(self)
            return real_write_text(self, *a, **k)

        def open_(self: Path, mode: str = "r", *a: object, **k: object) -> object:
            if "x" in mode:
                hold(self)
            return real_open(self, mode, *a, **k)

        outcomes: list = [None] * len(works)

        def run(index: int, work: object) -> None:
            try:
                outcomes[index] = work()
            except Exception as exc:  # noqa: BLE001 - whatever a run ends with is exactly what the test inspects
                outcomes[index] = exc

        with patch.object(Path, "write_text", write_text), patch.object(Path, "open", open_):
            threads = [threading.Thread(target=run, args=(index, work)) for index, work in enumerate(works)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=60)
        self.assertEqual([t.name for t in threads if t.is_alive()], [], "a run is still hanging")
        self.assertEqual((len(arrived), broken), (len(works), []), "the runs never met at the guarded write")
        return outcomes

    def test_two_prepare_runs_for_one_prefix_cannot_overwrite_each_other(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            outcomes = self.race(
                ("_prompt.txt", "_job.json"),
                lambda: builtin_guard.prepare(args(root, prompt="PROMPT-FROM-RUN-A")),
                lambda: builtin_guard.prepare(args(root, prompt="PROMPT-FROM-RUN-B")),
            )
            winners = [(label, o) for label, o in zip("AB", outcomes, strict=True) if isinstance(o, dict)]
            losers = [o for o in outcomes if isinstance(o, ValueError)]
            self.assertEqual((len(winners), len(losers)), (1, 1), outcomes)
            self.assertIn("already exists", str(losers[0]))
            label, winner = winners[0]
            kept = Path(winner["prompt_file"]).read_text(encoding="utf-8")
            self.assertIn(f"PROMPT-FROM-RUN-{label}", kept)
            self.assertNotIn("PROMPT-FROM-RUN-" + ("B" if label == "A" else "A"), kept)
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["test_job.json", "test_prompt.txt"])

    def test_two_verify_runs_for_one_output_cannot_overwrite_each_other(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            job = Path(builtin_guard.prepare(args(root))["job_file"])
            image = root / "output.png"
            Image.new("RGB", (1600, 900)).save(image)
            outcomes = self.race(
                ("_verification.json",),
                lambda: builtin_guard.verify(argparse.Namespace(job=job, output=image)),
                lambda: builtin_guard.verify(argparse.Namespace(job=job, output=image)),
            )
            self.assertEqual(sum(isinstance(o, dict) for o in outcomes), 1, outcomes)
            self.assertEqual(sum(isinstance(o, ValueError) for o in outcomes), 1, outcomes)
            self.assertEqual(len(list(root.glob("*_verification.json"))), 1)

    def test_prepare_that_is_refused_halfway_leaves_no_job_behind(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "test_prompt.txt").write_text("someone else's prompt", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Prompt already exists"):
                builtin_guard.prepare(args(root))
            self.assertFalse((root / "test_job.json").exists())
            self.assertEqual((root / "test_prompt.txt").read_text(encoding="utf-8"), "someone else's prompt")

    def test_prepare_refuses_a_dangling_link_in_place_of_the_job_file(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            target = root / "elsewhere.txt"
            link = root / "test_job.json"
            make_link(self, link, target)
            with self.assertRaisesRegex(ValueError, "already exists"):
                builtin_guard.prepare(args(root))
            self.assertFalse(target.exists(), "the guard must not write through a link someone put there")

    def test_dangling_link_test_skips_only_when_links_cannot_be_made(self) -> None:
        name = "test_prepare_refuses_a_dangling_link_in_place_of_the_job_file"
        cannot = [PermissionError(errno.EPERM, "injected"), PermissionError(errno.EACCES, "injected"),
                  OSError(errno.ENOTSUP, "injected"), NotImplementedError("injected")]
        must_fail = [OSError(errno.ENOSPC, "injected")]
        if os.name == "nt":
            cannot.append(OSError(errno.EINVAL, "injected", None, 1314))  # no privilege to create links
            cannot.append(PermissionError(errno.EACCES, "injected", None, 5))  # access denied
            must_fail.append(PermissionError(errno.EACCES, "injected", None, 32))  # sharing violation
        for error in (*cannot, *must_fail):
            with self.subTest(error=error), patch.object(Path, "symlink_to", side_effect=error):
                result = unittest.TestResult()
                type(self)(name).run(result)
                skips = error in cannot
                self.assertEqual((bool(result.skipped), bool(result.errors)), (skips, not skips))
                self.assertEqual(result.failures, [])


if __name__ == "__main__":
    unittest.main()
