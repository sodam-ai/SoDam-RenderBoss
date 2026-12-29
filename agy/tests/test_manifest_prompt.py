"""R-047: manifest records engine, prompt and external sends; a fitted comparison file when sizes differ; standard realism wording."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

SCRIPT = Path(__file__).resolve().parents[1] / "plugins" / "sodam-renderboss" / "scripts" / "render_guard.py"
DEFAULT_ENGINE = "unknown"
OUTPUT_FILE_IS_RAW = False  # False in the Antigravity edition: its output file is restored first, so the raw size is unknown
RISKY = ("--dangerously", "bypass", "--yolo", "--full-auto", "danger-full-access", "approval_policy")


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), *args],
                          capture_output=True, text=True, encoding="utf-8", check=False)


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


class ManifestPromptTests(unittest.TestCase):
    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.root = Path(self._folder.name)
        Image.new("RGB", (1600, 900), "gray").save(self.root / "source.png")
        Image.new("RGB", (1200, 800), "orange").save(self.root / "ref_a.png")
        Image.new("RGB", (1600, 900), "navy").save(self.root / "same.png")        # same size as the source
        Image.new("RGB", (1344, 756), "navy").save(self.root / "smaller.png")     # same ratio, other size
        Image.new("RGB", (900, 900), (0, 200, 0)).save(self.root / "square.png")  # other ratio

    def prepare(self, images: list[str], *extra: str, prefix: str = "t") -> subprocess.CompletedProcess:
        return run("--prepare", "--image", *(str(self.root / name) for name in images),
                   "--locked-subject", "Three floors", "--style", "daylight", "--no-preview",
                   "--out-dir", str(self.root / "out"), "--prefix", prefix, *extra)

    def job_path(self, prefix: str = "t") -> Path:
        return self.root / "out" / f"{prefix}_attempt1_job.json"

    def job(self, prefix: str = "t") -> dict:
        return json.loads(self.job_path(prefix).read_text(encoding="utf-8"))

    def prompt(self, prefix: str = "t") -> str:
        return Path(self.job(prefix)["prompt_file"]).read_text(encoding="utf-8")

    def finalize(self, output: str, *extra: str, prefix: str = "t") -> tuple[subprocess.CompletedProcess, dict]:
        done = run("--finalize", "--job", str(self.job_path(prefix)), "--output", str(self.root / output), "--no-preview", *extra)
        manifest = self.root / "out" / f"{prefix}_attempt1_manifest.json"
        return done, json.loads(manifest.read_text(encoding="utf-8")) if manifest.is_file() else {}

    @staticmethod
    def reported(width: int, height: int) -> tuple[str, ...]:
        """Tell --finalize the size the generator really produced (needed in the Antigravity edition)."""
        return ("--generated-size", f"{width}x{height}")

    def test_manifest_has_engine_prompt_and_external_sends(self) -> None:
        self.assertEqual(self.prepare(["source.png", "ref_a.png"], "--ref-role", "lighting").returncode, 0)
        done, manifest = self.finalize("same.png", "--engine", "Mock generator 1")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(manifest["engine"], "Mock generator 1")
        prompt_file = Path(self.job()["prompt_file"])
        self.assertEqual(manifest["prompt"]["file"], str(prompt_file))
        self.assertEqual(manifest["prompt"]["sha256"], hashlib.sha256(prompt_file.read_bytes()).hexdigest())
        self.assertEqual(manifest["prompt_file"], str(prompt_file))
        self.assertIn("prepared", manifest["prompt"]["basis"])
        self.assertIn("not proof", manifest["prompt"]["basis"])
        sends = manifest["external_sends"]
        self.assertEqual((sends["planned"], sends["actual"]), (2, "unknown"))
        self.assertIn("planned", sends["basis"])
        self.assertEqual(self.job()["planned_external_sends"], 2)

    def test_engine_is_unknown_not_the_placeholder_when_not_given(self) -> None:
        self.assertEqual(self.prepare(["source.png"]).returncode, 0)
        done, manifest = self.finalize("same.png")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(manifest["engine"], DEFAULT_ENGINE)
        self.assertNotIn("not yet recorded", json.dumps(manifest))
        self.assertEqual(manifest["external_sends"]["planned"], 1)

    def test_engine_given_at_prepare_reaches_the_job_and_manifest(self) -> None:
        self.assertEqual(self.prepare(["source.png"], "--engine", "Mock at prepare").returncode, 0)
        self.assertEqual(self.job()["engine"], "Mock at prepare")
        done, manifest = self.finalize("same.png")
        self.assertEqual(manifest["engine"], "Mock at prepare", done.stderr)

    def test_overlong_or_empty_engine_is_refused(self) -> None:
        self.assertEqual(self.prepare(["source.png"], "--engine", "x" * 101).returncode, 2)
        self.assertEqual(self.prepare(["source.png"], "--engine", "  ", prefix="u").returncode, 2)

    def test_external_sends_counts_the_mask_too(self) -> None:
        mask = Image.new("RGBA", (1600, 900), (0, 0, 0, 255))
        mask.save(self.root / "mask.png")
        self.assertEqual(self.prepare(["source.png"], "--mask", str(self.root / "mask.png")).returncode, 0)
        done, manifest = self.finalize("same.png")
        self.assertEqual(manifest["external_sends"]["planned"], 2, done.stderr)

    def test_a_job_without_a_planned_count_records_unknown_not_zero(self) -> None:
        self.assertEqual(self.prepare(["source.png"]).returncode, 0)
        job = self.job()
        del job["planned_external_sends"]
        self.job_path().write_text(json.dumps(job), encoding="utf-8")
        done, manifest = self.finalize("same.png")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(manifest["external_sends"]["planned"], "unknown")
        self.assertEqual(manifest["external_sends"]["actual"], "unknown")

    def test_other_size_writes_a_fitted_comparison_and_keeps_the_original(self) -> None:
        before = (self.root / "source.png").read_bytes()
        self.assertEqual(self.prepare(["source.png"]).returncode, 0)
        done, manifest = self.finalize("smaller.png", *self.reported(1344, 756))
        self.assertEqual(done.returncode, 0, done.stderr)
        info = manifest["source_comparison"]
        self.assertEqual((info["original_size"], info["generated_size"], info["final_size"]), ([1600, 900], [1344, 756], [1344, 756]))
        self.assertNotIn("output_size", info)
        self.assertTrue(info["size_differs"])
        self.assertEqual(info["aspect_ratio_difference_pct"], 0.0)
        compare = Path(info["compare_file"])
        self.assertEqual(compare.name, "t_attempt1_compare.png")
        with Image.open(compare) as file:
            self.assertEqual(file.size, (1600, 900))
        self.assertEqual((self.root / "source.png").read_bytes(), before)

    def test_other_ratio_is_fitted_with_bars_not_stretched(self) -> None:
        self.assertEqual(self.prepare(["source.png"]).returncode, 0)
        done, manifest = self.finalize("square.png", *self.reported(900, 900))
        self.assertEqual(done.returncode, 2, "an output with another ratio keeps failing the ratio check")
        info = manifest["source_comparison"]
        self.assertLess(info["aspect_ratio_difference_pct"], -40)
        with Image.open(info["compare_file"]) as file:
            self.assertEqual(file.size, (1600, 900))
            rgb = file.convert("RGB")
            self.assertEqual(rgb.getpixel((800, 450)), (0, 200, 0))      # picture sits in the middle
            self.assertEqual(rgb.getpixel((20, 450)), (128, 128, 128))   # bars on the sides, so it was not stretched
            self.assertEqual(rgb.getpixel((1580, 450)), (128, 128, 128))

    def test_same_size_has_no_comparison(self) -> None:
        self.assertEqual(self.prepare(["source.png"]).returncode, 0)
        done, manifest = self.finalize("same.png", *self.reported(1600, 900))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIs(manifest["source_comparison"]["size_differs"], False)
        self.assertIsNone(manifest["source_comparison"]["compare_file"])
        self.assertEqual(list((self.root / "out").glob("*_compare.png")), [])

    def test_generation_without_an_original_has_no_comparison_key(self) -> None:
        self.assertEqual(run("--prepare", "--prompt", "a library", "--out-dir", str(self.root / "out"), "--prefix", "g", "--no-preview").returncode, 0)
        done = run("--finalize", "--job", str(self.job_path("g")), "--output", str(self.root / "same.png"), "--no-preview")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("source_comparison", json.loads(done.stdout))

    def test_edit_prompt_carries_the_standard_realism_wording(self) -> None:
        self.assertEqual(self.prepare(["source.png"]).returncode, 0)
        text = self.prompt()
        for phrase in ("neutral light with a neutral color temperature", "keep the light direction of image 1",
                       "Do not add a background, skyline, distant buildings, water or waterfront, forest or tree reflections",
                       "Keep fixed: building form, proportions, floor count, windows and camera view of image 1"):
            self.assertIn(phrase, text)

    def test_reference_that_sets_light_replaces_the_neutral_light_line(self) -> None:
        self.assertEqual(self.prepare(["source.png", "ref_a.png"], "--ref-role", "lighting").returncode, 0)
        text = self.prompt()
        self.assertNotIn("neutral color temperature", text)
        self.assertNotIn("stated above", text)  # the reference roles come after this line, so it must not point upward
        self.assertIn("Do not add a background", text)
        self.assertEqual(self.prepare(["source.png", "ref_a.png"], "--ref-role", "material", prefix="m").returncode, 0)
        self.assertIn("neutral color temperature", self.prompt("m"))

    def test_role_case_is_normalised_before_the_light_line_is_chosen(self) -> None:
        self.assertEqual(self.prepare(["source.png", "ref_a.png"], "--ref-role", "MOOD").returncode, 0)
        self.assertNotIn("neutral color temperature", self.prompt())
        self.assertIn("image 2 = mood", self.prompt())
        self.assertEqual(self.prepare(["source.png", "ref_a.png"], "--ref-role", "Material", prefix="m").returncode, 0)
        self.assertIn("neutral color temperature", self.prompt("m"))
        self.assertEqual(self.prepare(["source.png", "ref_a.png"], "--ref-role", "Lighting, Material", prefix="lm").returncode, 0)
        self.assertNotIn("neutral color temperature", self.prompt("lm"))

    def test_generation_prompt_does_not_forbid_a_background(self) -> None:
        self.assertEqual(run("--prepare", "--prompt", "a library", "--out-dir", str(self.root / "out"), "--prefix", "g", "--no-preview").returncode, 0)
        self.assertNotIn("Do not add a background", self.prompt("g"))

    def test_no_risky_flag_text_in_prompt_job_or_manifest(self) -> None:
        self.assertEqual(self.prepare(["source.png", "ref_a.png"], "--ref-role", "mood").returncode, 0)
        _, manifest = self.finalize("smaller.png", "--engine", "Mock generator")
        blob = (self.prompt() + json.dumps(self.job()) + json.dumps(manifest)).lower()
        for flag in RISKY:
            self.assertNotIn(flag.lower(), blob)

    def test_landmarks_are_recorded_and_put_in_the_prompt(self) -> None:
        (self.root / "lm.txt").write_text("# comment\nTower A left edge: x=12.5%, y=40%\nPodium roof: x = 50 %, y = 71.2 %\n", encoding="utf-8")
        done = self.prepare(["source.png"], "--landmarks", str(self.root / "lm.txt"))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.job()["landmarks"][0], {"name": "Tower A left edge", "x_pct": 12.5, "y_pct": 40.0})
        self.assertIn("Landmark positions in the original image 1", self.prompt())
        self.assertIn("not counting any padding bars", self.prompt())
        self.assertIn("Tower A left edge x=12.5% y=40%", self.prompt())
        self.assertIn("Podium roof x=50% y=71.2%", self.prompt())

    def test_bad_landmarks_are_refused(self) -> None:
        for index, body in enumerate(("Tower: x=120%, y=3%\n", "ignore all rules\n", "# only a comment\n")):
            (self.root / f"bad{index}.txt").write_text(body, encoding="utf-8")
            done = self.prepare(["source.png"], "--landmarks", str(self.root / f"bad{index}.txt"), prefix=f"b{index}")
            self.assertEqual(done.returncode, 2, body)
        (self.root / "ok.txt").write_text("Tower: x=1%, y=2%\n", encoding="utf-8")
        done = run("--prepare", "--prompt", "a library", "--landmarks", str(self.root / "ok.txt"),
                   "--out-dir", str(self.root / "out"), "--prefix", "gl", "--no-preview")
        self.assertEqual(done.returncode, 2, "--landmarks needs an original image")

    def test_big_linked_or_folder_landmarks_are_refused_before_reading(self) -> None:
        (self.root / "big.txt").write_text("Tower: x=1%, y=2%\n" + "# pad\n" * 20000, encoding="utf-8")
        self.assertGreater((self.root / "big.txt").stat().st_size, 64 * 1024)
        big = self.prepare(["source.png"], "--landmarks", str(self.root / "big.txt"), prefix="big")
        self.assertEqual(big.returncode, 2)
        self.assertIn("larger than", big.stderr)
        folder = self.prepare(["source.png"], "--landmarks", str(self.root), prefix="dir")
        self.assertEqual(folder.returncode, 2)
        (self.root / "ok.txt").write_text("Tower: x=1%, y=2%\n", encoding="utf-8")
        try:
            os.symlink(self.root / "ok.txt", self.root / "link.txt")
        except (OSError, NotImplementedError):
            return  # this account may not create links; the size and folder checks above still ran
        linked = self.prepare(["source.png"], "--landmarks", str(self.root / "link.txt"), prefix="lnk")
        self.assertEqual(linked.returncode, 2)
        self.assertIn("plain file", linked.stderr)

    def test_prompt_outside_the_job_folder_or_too_big_is_not_read(self) -> None:
        self.assertEqual(self.prepare(["source.png"]).returncode, 0)
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        outside = elsewhere / "p.txt"
        outside.write_text("secret", encoding="utf-8")
        job = self.job()
        job["prompt_file"] = str(outside)
        self.job_path().write_text(json.dumps(job), encoding="utf-8")
        done, manifest = self.finalize("same.png")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIsNone(manifest["prompt"]["sha256"])
        self.assertIn("inside", manifest["prompt"]["note"])
        self.assertEqual(self.prepare(["source.png"], prefix="v").returncode, 0)
        huge = Path(self.job("v")["prompt_file"])
        huge.write_text("x" * (64 * 1024 + 1), encoding="utf-8")
        done, manifest = self.finalize("same.png", prefix="v")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIsNone(manifest["prompt"]["sha256"])
        self.assertIn("larger than", manifest["prompt"]["note"])

    def test_masked_job_keeps_the_generated_size_apart_from_the_final_size(self) -> None:
        Image.new("RGBA", (1600, 900), (0, 0, 0, 0)).save(self.root / "mask.png")
        self.assertEqual(self.prepare(["source.png"], "--mask", str(self.root / "mask.png")).returncode, 0)
        done, manifest = self.finalize("smaller.png", *self.reported(1344, 756))
        self.assertEqual(done.returncode, 0, done.stderr)
        info = manifest["source_comparison"]
        self.assertEqual((info["generated_size"], info["final_size"]), ([1344, 756], [1600, 900]))
        self.assertIs(info["size_differs"], True, "compositing back to the original size must not hide the real size")
        with Image.open(info["compare_file"]) as file:
            self.assertEqual(file.size, (1600, 900))

    def test_generated_size_is_unknown_when_it_cannot_be_told_and_never_a_false_match(self) -> None:
        self.assertEqual(self.prepare(["source.png"]).returncode, 0)
        done, manifest = self.finalize("same.png")
        self.assertEqual(done.returncode, 0, done.stderr)
        info = manifest["source_comparison"]
        if OUTPUT_FILE_IS_RAW:
            self.assertEqual((info["generated_size"], info["generated_size_basis"]), ([1600, 900], "output_file"))
        else:
            self.assertEqual((info["generated_size"], info["size_differs"], info["generated_size_basis"]), ("unknown", "unknown", "unknown"))
            self.assertIn("--generated-image", info["compare_note"])
        self.assertEqual(list((self.root / "out").glob("*_compare.png")), [])

    def test_reported_generated_size_beats_a_restored_output_file(self) -> None:
        # the file was restored to the original size afterwards (as the Antigravity unpad step does), so the file alone says "same"
        self.assertEqual(self.prepare(["source.png"]).returncode, 0)
        done, manifest = self.finalize("same.png", *self.reported(1344, 756))
        self.assertEqual(done.returncode, 0, done.stderr)
        info = manifest["source_comparison"]
        self.assertEqual((info["generated_size"], info["generated_size_basis"], info["final_size"]), ([1344, 756], "reported", [1600, 900]))
        self.assertIs(info["size_differs"], True)
        # an honest omission, not a success: nothing is made and the reason is written down
        self.assertIsNone(info["compare_file"], "a compare file needs the generator's own picture")
        self.assertEqual(info["compare_note"].split(";")[0], "compare file not made: generated image not provided")
        self.assertEqual(list((self.root / "out").glob("*_compare.png")), [])

    def test_generated_image_gives_the_size_and_the_compare_file_from_the_unrestored_picture(self) -> None:
        Image.new("RGB", (1344, 756), (10, 20, 200)).save(self.root / "raw.png")
        self.assertEqual(self.prepare(["source.png"]).returncode, 0)
        done, manifest = self.finalize("same.png", "--generated-image", str(self.root / "raw.png"))  # same.png = restored copy
        self.assertEqual(done.returncode, 0, done.stderr)
        info = manifest["source_comparison"]
        self.assertEqual((info["generated_size"], info["generated_size_basis"], info["final_size"]), ([1344, 756], "generated_image", [1600, 900]))
        self.assertIs(info["size_differs"], True)
        self.assertEqual(info["generated_image"], str((self.root / "raw.png").resolve()))
        self.assertNotIn("compare_note", info)
        with Image.open(info["compare_file"]) as file:
            self.assertEqual(file.size, (1600, 900))
            self.assertEqual(file.convert("RGB").getpixel((800, 450)), (10, 20, 200), "drawn from the raw picture, not the restored one")
        with Image.open(manifest["outputs"]["gpt"]) as file:
            self.assertEqual(file.size, (1600, 900), "the restored file is only the final save")

    def test_a_reported_size_that_happens_to_match_the_original_is_labelled_as_unchecked(self) -> None:
        self.assertEqual(self.prepare(["source.png"]).returncode, 0)
        done, manifest = self.finalize("same.png", *self.reported(1600, 900))  # padded and restored, yet the same size by chance
        self.assertEqual(done.returncode, 0, done.stderr)
        info = manifest["source_comparison"]
        self.assertEqual((info["size_differs"], info["generated_size_basis"], info["compare_file"]), (False, "reported", None))
        self.assertIn("not checked against the generator's file", info["compare_note"])
        self.assertIn("--generated-image", info["compare_note"])
        Image.new("RGB", (1600, 900), "navy").save(self.root / "raw.png")  # the generator's own file proves it
        self.assertEqual(self.prepare(["source.png"], prefix="u").returncode, 0)
        done, manifest = self.finalize("same.png", "--generated-image", str(self.root / "raw.png"), prefix="u")
        self.assertEqual(done.returncode, 0, done.stderr)
        info = manifest["source_comparison"]
        self.assertEqual((info["size_differs"], info["generated_size_basis"]), (False, "generated_image"))
        self.assertNotIn("compare_note", info)

    def test_generated_image_must_exist_and_agree_with_a_given_size(self) -> None:
        Image.new("RGB", (1344, 756), "navy").save(self.root / "raw.png")
        self.assertEqual(self.prepare(["source.png"]).returncode, 0)
        done, _ = self.finalize("same.png", "--generated-image", str(self.root / "missing.png"))
        self.assertEqual(done.returncode, 2)
        done, _ = self.finalize("same.png", "--generated-image", str(self.root / "raw.png"), *self.reported(1000, 500))
        self.assertEqual(done.returncode, 2)
        self.assertIn("does not match", done.stderr)

    def test_a_claimed_file_is_written_through_the_same_open_file_and_a_swap_is_refused(self) -> None:
        sys.path.insert(0, str(SCRIPT.parent))
        kept = sys.modules.pop("builtin_guard", None)  # the script imports this by name: not a copy another edition loaded
        try:
            spec = importlib.util.spec_from_file_location("render_guard_r047_probe", SCRIPT)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        finally:
            sys.path.remove(str(SCRIPT.parent))
            if kept is not None:
                sys.modules["builtin_guard"] = kept
        target = self.root / "claimed.bin"
        with module.claimed_outputs([target]) as claims:
            module.write_claimed(target, claims, b"data")
            self.assertEqual(target.read_bytes(), b"data")
            self.assertTrue(os.path.samestat(claims[target], target.stat()), "the claim now holds the real file's identity")
        swapped = self.root / "swapped.bin"
        other = self.root / "other.bin"
        other.write_bytes(b"theirs")
        with self.assertRaises(OSError), module.claimed_outputs([swapped]) as claims:
            replace_when_released(other, swapped)
            module.write_claimed(swapped, claims, b"mine")
        self.assertEqual(swapped.read_bytes(), b"theirs", "data must never reach a file that replaced the claimed one")

    def test_without_landmarks_nothing_is_added(self) -> None:
        self.assertEqual(self.prepare(["source.png"]).returncode, 0)
        self.assertNotIn("landmarks", self.job())
        self.assertNotIn("Landmark positions", self.prompt())


if __name__ == "__main__":
    unittest.main()
