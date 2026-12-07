from __future__ import annotations

import argparse
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from scripts import builtin_guard


def args(out_dir: Path, **overrides: object) -> argparse.Namespace:
    defaults = {
        "image": [], "mask": None, "prompt": "A modern public library", "locked_subject": "",
        "style": "", "edit_area": "", "keep_text": "", "extra": "", "avoid": "",
        "aspect_ratio": "auto", "resolution": "2K", "size": None,
        "out_dir": out_dir, "prefix": "test",
    }
    defaults.update(overrides)
    return argparse.Namespace(**defaults)


class BuiltinGuardTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
