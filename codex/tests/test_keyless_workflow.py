from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

_ISOLATE = Path(__file__).resolve().parents[2] / "tests" / "edition_isolation.py"
exec(compile(_ISOLATE.read_bytes(), str(_ISOLATE), "exec"))  # noqa: S102 (our own file)

from scripts import build_local_marketplace, render_guard


def options(folder: Path, **overrides: object) -> argparse.Namespace:
    values = {
        "image": [], "mask": None, "prompt": "One-story clinic", "locked_subject": "",
        "style": "", "edit_area": "", "keep_text": "", "extra": "", "avoid": "",
        "aspect_ratio": "auto", "resolution": "2K", "size": None, "out_dir": folder,
        "prefix": "trial", "attempt": 1, "preview_max_edge": 256,
        "preview_quality": 72, "no_preview": False,
    }
    values.update(overrides)
    return argparse.Namespace(**values)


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


class KeylessWorkflowTests(unittest.TestCase):
    def test_generation_prepare_and_finish(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            job = render_guard.prepare(options(root))
            self.assertFalse(job["api_key_required"])
            self.assertEqual(job["tool_call"]["referenced_image_paths"], [])
            raw = root / "built_in_result.png"
            Image.new("RGB", (1600, 900), "gray").save(raw)
            result = render_guard.finalize(argparse.Namespace(
                job=Path(job["job_file"]), output=raw, no_preview=False,
                preview_max_edge=256, preview_quality=72))
            self.assertTrue(result["aspect_ratio_pass"])
            self.assertIsNone(result["requested_size_pass"])
            self.assertEqual(result["output_geometry"]["reference_size"], [2752, 1536])
            self.assertTrue(Path(result["outputs"]["gpt"]).is_file())
            self.assertTrue(Path(result["previews"]["gpt"]).is_file())
            self.assertTrue(Path(result["manifest_file"]).is_file())
            self.assertEqual(result["semantic_review"], "pending_visual_inspection")

    def test_edit_references_and_attempts(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            primary, reference = root / "primary.png", root / "reference.png"
            Image.new("RGB", (1200, 800), "white").save(primary)
            Image.new("RGB", (400, 400), "blue").save(reference)
            job = render_guard.prepare(options(root, image=[primary, reference],
                prompt="", style="warm stone", locked_subject="Two floors", attempt=2))
            self.assertEqual(job["target_aspect_ratio"], "3:2")
            self.assertEqual(len(job["input_previews"]), 2)
            sent = (root / "trial_attempt2_send").resolve()  # copies without hidden information, not the originals
            self.assertEqual(job["tool_call"]["referenced_image_paths"],
                             [str(sent / "input.png"), str(sent / "ref1.png")])
            self.assertEqual(job["images"], [str(primary.resolve()), str(reference.resolve())])
            self.assertIn("attempt2", job["job_file"])
            self.assertIn("Two floors", Path(job["prompt_file"]).read_text())

    def test_finalize_rejects_missing_primary_after_project_move(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            primary = root / "primary.png"
            Image.new("RGB", (1600, 900)).save(primary)
            job = render_guard.prepare(options(root, image=[primary], prompt="",
                style="overcast", locked_subject="Two floors", no_preview=True))
            raw = root / "raw.png"
            Image.new("RGB", (1600, 900)).save(raw)
            replace_when_released(primary, root / "moved.png")
            with self.assertRaisesRegex(ValueError, "Input image does not exist"):
                render_guard.finalize(argparse.Namespace(
                    job=Path(job["job_file"]), output=raw, no_preview=True,
                    preview_max_edge=256, preview_quality=72))
            self.assertFalse((root / "trial_attempt1_gpt.png").exists())

    def test_explicit_size_is_checked_against_actual_output(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            job = render_guard.prepare(options(root, size="1536x864"))
            self.assertEqual(job["requested_size"], [1536, 864])
            self.assertEqual(job["target_aspect_ratio"], "16:9")
            raw = root / "raw.png"
            Image.new("RGB", (1600, 900)).save(raw)
            result = render_guard.finalize(argparse.Namespace(
                job=Path(job["job_file"]), output=raw, no_preview=True,
                preview_max_edge=256, preview_quality=72))
            self.assertTrue(result["aspect_ratio_pass"])
            self.assertFalse(result["requested_size_pass"])
            self.assertIn("Output pixel size differs from explicit --size", result["errors"])

    def test_explicit_size_rejects_conflicting_ratio(self) -> None:
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(ValueError, "different output proportions"):
            render_guard.prepare(options(Path(folder), size="1536x864", aspect_ratio="1:1"))

    def test_cli_reports_size_mismatch_as_failure(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            job = render_guard.prepare(options(root, size="1536x864", no_preview=True))
            raw = root / "raw.png"
            Image.new("RGB", (1600, 900)).save(raw)
            command = [sys.executable, str(Path(render_guard.__file__).resolve()),
                       "--finalize", "--job", job["job_file"], "--output", str(raw),
                       "--no-preview"]
            process = subprocess.run(command, capture_output=True, text=True, check=False)
            self.assertEqual(process.returncode, 2)
            self.assertFalse(json.loads(process.stdout)["requested_size_pass"])

    def test_preview_only_preserves_geometry_information(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "building.png"
            Image.new("RGB", (1200, 800)).save(source)
            process = subprocess.run([sys.executable, str(Path(render_guard.__file__).resolve()),
                "--preview-only", "--image", str(source), "--out-dir", str(root / "out")],
                capture_output=True, text=True, check=False)
            self.assertEqual(process.returncode, 0, process.stderr)
            result = json.loads(process.stdout)
            self.assertEqual(result["output_geometry"]["aspect_ratio"], "3:2")
            self.assertTrue(Path(result["previews"][str(source)]).is_file())

    def test_preview_only_validates_all_inputs_before_writing(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "building.png"
            Image.new("RGB", (1200, 800)).save(source)
            out_dir = root / "out"
            process = subprocess.run([
                sys.executable, str(Path(render_guard.__file__).resolve()),
                "--preview-only", "--image", str(source), str(root / "missing.png"),
                "--out-dir", str(out_dir),
            ], capture_output=True, text=True, check=False)
            self.assertEqual(process.returncode, 2)
            self.assertFalse((out_dir / "_previews").exists())

    def test_mask_keeps_unedited_pixels_exact(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            primary, mask, raw = root / "primary.png", root / "mask.png", root / "raw.png"
            Image.new("RGB", (100, 100), "red").save(primary)
            mask_image = Image.new("RGBA", (100, 100), (255, 255, 255, 255))
            for x in range(20, 40):
                for y in range(20, 40):
                    mask_image.putpixel((x, y), (255, 255, 255, 0))
            mask_image.save(mask)
            Image.new("RGB", (100, 100), "blue").save(raw)
            job = render_guard.prepare(options(root, image=[primary], mask=mask,
                prompt="", style="change local area", locked_subject="One floor"))
            result = render_guard.finalize(argparse.Namespace(
                job=Path(job["job_file"]), output=raw, no_preview=True,
                preview_max_edge=256, preview_quality=72))
            with Image.open(result["outputs"]["gpt"]) as image:
                self.assertEqual(image.getpixel((0, 0)), (255, 0, 0, 255))
                self.assertEqual(image.getpixel((30, 30)), (0, 0, 255, 255))
            self.assertTrue(result["mask_applied_locally"])

    def test_mask_resize_does_not_fake_exact_native_size(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            primary, mask, raw = root / "primary.png", root / "mask.png", root / "raw.png"
            Image.new("RGB", (1536, 864), "red").save(primary)
            Image.new("RGBA", (1536, 864), (255, 255, 255, 0)).save(mask)
            Image.new("RGB", (1600, 900), "blue").save(raw)
            job = render_guard.prepare(options(root, image=[primary], mask=mask,
                prompt="", style="change sky", locked_subject="Two floors", size="1536x864",
                no_preview=True))
            result = render_guard.finalize(argparse.Namespace(
                job=Path(job["job_file"]), output=raw, no_preview=True,
                preview_max_edge=256, preview_quality=72))
            self.assertEqual(result["output_dimensions"]["gpt"], {"width": 1536, "height": 864})
            self.assertEqual(result["raw_output_dimensions"], {"width": 1600, "height": 900})
            self.assertFalse(result["requested_size_pass"])

    def test_mask_requires_alpha(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            primary, mask = root / "primary.png", root / "mask.png"
            Image.new("RGB", (100, 100)).save(primary)
            Image.new("RGB", (100, 100)).save(mask)
            with self.assertRaisesRegex(ValueError, "RGBA"):
                render_guard.prepare(options(root, image=[primary], mask=mask,
                    prompt="", style="edit", locked_subject="One floor"))

    def test_final_does_not_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            job = render_guard.prepare(options(root))
            raw = root / "raw.png"
            Image.new("RGB", (1600, 900)).save(raw)
            finish = argparse.Namespace(job=Path(job["job_file"]), output=raw,
                no_preview=True, preview_max_edge=256, preview_quality=72)
            render_guard.finalize(finish)
            with self.assertRaisesRegex(ValueError, "already exists"):
                render_guard.finalize(finish)

    def test_preview_failure_is_recorded_with_output(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            job = render_guard.prepare(options(root, no_preview=True))
            raw = root / "raw.png"
            Image.new("RGB", (1600, 900)).save(raw)
            result = render_guard.finalize(argparse.Namespace(
                job=Path(job["job_file"]), output=raw, no_preview=False,
                preview_max_edge=100, preview_quality=72))
            self.assertTrue(Path(result["outputs"]["gpt"]).is_file())
            self.assertTrue(Path(result["manifest_file"]).is_file())
            self.assertIn("Preview failed", result["errors"][0])

    def test_cli_reports_preview_failure_as_failure(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            job = render_guard.prepare(options(root, no_preview=True))
            raw = root / "raw.png"
            Image.new("RGB", (1600, 900)).save(raw)
            process = subprocess.run([
                sys.executable, str(Path(render_guard.__file__).resolve()),
                "--finalize", "--job", job["job_file"], "--output", str(raw),
                "--preview-max-edge", "100",
            ], capture_output=True, text=True, check=False)
            self.assertEqual(process.returncode, 2)
            result = json.loads(process.stdout)
            self.assertIn("Preview failed", result["errors"][0])
            self.assertTrue(Path(result["manifest_file"]).is_file())

    def test_cli_rejects_malformed_job_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            raw = root / "raw.png"
            Image.new("RGB", (1600, 900)).save(raw)
            job_path = root / "bad_job.json"
            for job, message in (
                ([], "JSON object"),
                ({}, "missing required field"),
                ({"mode": "generation", "images": [], "mask_reference": None,
                  "target_aspect_ratio": "0:0", "requested_resolution": "2K",
                  "prompt_file": "prompt.txt"}, "invalid target aspect ratio"),
            ):
                job_path.write_text(json.dumps(job), encoding="utf-8")
                process = subprocess.run([
                    sys.executable, str(Path(render_guard.__file__).resolve()),
                    "--finalize", "--job", str(job_path), "--output", str(raw),
                    "--no-preview",
                ], capture_output=True, text=True, check=False)
                self.assertEqual(process.returncode, 2)
                self.assertIn(message, process.stderr)
                self.assertNotIn("Traceback", process.stderr)

    def test_mask_rejects_wrong_dimensions(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            primary, mask = root / "primary.png", root / "mask.png"
            Image.new("RGB", (100, 100)).save(primary)
            Image.new("RGBA", (80, 80), (255, 255, 255, 0)).save(mask)
            with self.assertRaisesRegex(ValueError, "dimensions"):
                render_guard.prepare(options(root, image=[primary], mask=mask,
                    prompt="", style="edit", locked_subject="One floor"))

    def test_committed_marketplace_plugin_matches_sources(self) -> None:
        repo = Path(__file__).resolve().parents[1]
        marketplace = json.loads((Path(__file__).resolve().parents[2] / ".agents/plugins/marketplace.json").read_text(encoding="utf-8"))
        entry = marketplace["plugins"][0]
        self.assertEqual(entry["source"]["source"], "git-subdir")
        self.assertEqual(entry["source"]["path"], "./codex/plugins/architectural-render-guard")
        self.assertEqual(entry["source"]["url"], "https://github.com/sodam-ai/SoDam-RenderBoss.git")
        self.assertEqual(marketplace["name"], "architectural-render-guard")
        plugin = repo / "plugins/architectural-render-guard"
        manifest = json.loads((plugin / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(entry["name"], manifest["name"])
        for relative in build_local_marketplace.FILES:
            with self.subTest(relative=relative):
                self.assertEqual((repo / relative).read_bytes(), (plugin / relative).read_bytes())

    def test_every_script_of_the_plugin_is_in_the_package_list(self) -> None:
        """A new script must not be forgotten by the packager: the scripts of the committed plugin folder, the
        scripts of codex/scripts that are not developer tools, and the scripts in FILES are the same set."""
        repo = Path(__file__).resolve().parents[1]
        plugin = repo / "plugins/architectural-render-guard"
        listed = sorted(Path(name).name for name in build_local_marketplace.FILES
                        if name.startswith("scripts/") and name.endswith(".py"))
        shipped = sorted(path.name for path in (plugin / "scripts").iterdir() if path.suffix == ".py")
        developer_tools = {"build_local_marketplace.py", "check_hook_trust.py"}  # not part of the installed plugin
        own = sorted(path.name for path in (repo / "scripts").glob("*.py") if path.name not in developer_tools)
        self.assertEqual(listed, shipped)
        self.assertEqual(listed, own)
        self.assertIn("retouch_check.py", listed)
        self.assertIn("render_gate.py", listed)  # R-057
        self.assertIn("av_check.py", listed)  # AV-CHECK-A
        self.assertIn("plan_compare.py", listed)  # RECOG-R1 PR1
        self.assertIn("send_copy.py", listed)  # RB-SEND-CLEAN
        self.assertIn("video_steady.py", listed)  # RB-FLICKER
        self.assertIn("video_motion.py", listed)  # MOTION-1231
        self.assertIn("thumb_make.py", listed)  # THUMB-MAKE
        self.assertIn("intent_page.py", listed)  # RB-INTENT

    def test_plugin_folder_ships_no_readme_copies(self) -> None:
        # Codex hashes the whole installed plugin folder and compares it with the approved hook hash on every run,
        # so a documentation edit inside that folder would silently withdraw the hook approval.
        repo = Path(__file__).resolve().parents[1]
        plugin = repo / "plugins/architectural-render-guard"
        self.assertEqual(sorted(path.name for path in plugin.rglob("README*")), [])
        self.assertEqual([name for name in build_local_marketplace.FILES if Path(name).name.startswith("README")], [])

    def test_local_package_contains_keyless_source_only(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / "marketplace"
            repo = Path(__file__).resolve().parents[1]
            result = build_local_marketplace.build(repo, destination)
            marketplace = json.loads((destination / ".agents/plugins/marketplace.json").read_text())
            self.assertEqual(marketplace["plugins"][0]["source"]["source"], "local")
            plugin = Path(result["plugin_root"])
            self.assertTrue((plugin / "scripts/render_guard.py").is_file())
            self.assertTrue((plugin / "scripts/retouch_check.py").is_file())
            # R-056: the way the docs call it, from the folder that Codex installs (no -B on purpose)
            helped = subprocess.run([sys.executable, "-X", "utf8", "scripts/retouch_check.py", "-h"], text=True,
                                    encoding="utf-8", capture_output=True, check=False, cwd=str(plugin))
            self.assertEqual(helped.returncode, 0, helped.stderr)
            self.assertIn("compare", helped.stdout)
            # R-057: the render gate, from the same folder, plus one minimal valid check of a drawn picture
            self.assertTrue((plugin / "scripts/render_gate.py").is_file())
            gate = subprocess.run([sys.executable, "-X", "utf8", "scripts/render_gate.py", "-h"], text=True,
                                  encoding="utf-8", capture_output=True, check=False, cwd=str(plugin))
            self.assertEqual(gate.returncode, 0, gate.stderr)
            self.assertIn("check", gate.stdout)
            # AV-CHECK-A: the sound pace tool, from the same folder
            self.assertTrue((plugin / "scripts/av_check.py").is_file())
            pace = subprocess.run([sys.executable, "-X", "utf8", "scripts/av_check.py", "-h"], text=True,
                                  encoding="utf-8", capture_output=True, check=False, cwd=str(plugin))
            self.assertEqual(pace.returncode, 0, pace.stderr)
            self.assertIn("pace", pace.stdout)
            # RB-FLICKER: the video tool and its skill, from the same folder
            self.assertTrue((plugin / "skills/renderboss-video/SKILL.md").is_file())
            video = subprocess.run([sys.executable, "-X", "utf8", "scripts/video_steady.py", "-h"], text=True,
                                   encoding="utf-8", capture_output=True, check=False, cwd=str(plugin))
            self.assertEqual(video.returncode, 0, video.stderr)
            self.assertIn("topaz", video.stdout)
            # MOTION-1231: the title and before/after tool and its skill, from the same folder
            self.assertTrue((plugin / "skills/renderboss-motion/SKILL.md").is_file())
            motion = subprocess.run([sys.executable, "-X", "utf8", "scripts/video_motion.py", "-h"], text=True,
                                    encoding="utf-8", capture_output=True, check=False, cwd=str(plugin))
            self.assertEqual(motion.returncode, 0, motion.stderr)
            self.assertIn("compare", motion.stdout)
            # THUMB-MAKE: the thumbnail tool and its skill, from the same folder
            self.assertTrue((plugin / "skills/renderboss-thumbnail/SKILL.md").is_file())
            thumb = subprocess.run([sys.executable, "-X", "utf8", "scripts/thumb_make.py", "-h"], text=True,
                                   encoding="utf-8", capture_output=True, check=False, cwd=str(plugin))
            self.assertEqual(thumb.returncode, 0, thumb.stderr)
            self.assertIn("--words-file", thumb.stdout)
            self.assertTrue((plugin / "skills/renderboss-intent/SKILL.md").is_file())  # RB-INTENT
            page = subprocess.run([sys.executable, "-X", "utf8", "scripts/intent_page.py", "-h"], text=True,
                                  encoding="utf-8", capture_output=True, check=False, cwd=str(plugin))
            self.assertEqual(page.returncode, 0, page.stderr)
            self.assertTrue((plugin / "scripts/plan_compare.py").is_file())  # RECOG-R1 PR1
            plans = subprocess.run([sys.executable, "-X", "utf8", "scripts/plan_compare.py", "-h"], text=True,
                                   encoding="utf-8", capture_output=True, check=False, cwd=str(plugin))
            self.assertEqual(plans.returncode, 0, plans.stderr)
            work = Path(folder) / "gate-work"
            work.mkdir()
            from PIL import Image
            Image.new("RGB", (64, 48), (200, 200, 200)).save(work / "a.png")
            (work / "r.json").write_text('{"version": 1, "items": [{"id": "a", "original": "a.png"}]}', encoding="utf-8")
            ran = subprocess.run([sys.executable, "-X", "utf8", "scripts/render_gate.py", "check", "--root", str(work),
                                  "--requests", "r.json"], text=True, encoding="utf-8", capture_output=True,
                                 check=False, cwd=str(plugin))
            self.assertEqual(ran.returncode, 0, ran.stderr)
            self.assertEqual(json.loads(ran.stdout)["run"], "ok")
            self.assertEqual(list(plugin.rglob("__pycache__")), [])
            self.assertFalse((plugin / "outputs").exists())
            with self.assertRaisesRegex(ValueError, "already exists"):
                build_local_marketplace.build(repo, destination)


if __name__ == "__main__":
    unittest.main()
