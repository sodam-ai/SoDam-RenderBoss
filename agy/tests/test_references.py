"""--ref-role: per-reference purposes, records in job.json and manifest, and unchanged output without the option."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

_ISOLATE = Path(__file__).resolve().parents[2] / "tests" / "edition_isolation.py"
exec(compile(_ISOLATE.read_bytes(), str(_ISOLATE), "exec"))  # noqa: S102 (our own file)

SCRIPT = Path(__file__).resolve().parents[1] / "plugins" / "sodam-renderboss" / "scripts" / "render_guard.py"
OLD_SENTENCE = "Images 2+ are references for style, material, environment, facade details, or requested composition only."


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), *args],
                          capture_output=True, text=True, encoding="utf-8", check=False)


class ReferenceRoleTests(unittest.TestCase):
    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.root = Path(self._folder.name)
        for name, color in (("source.png", "gray"), ("ref_a.png", "orange"), ("ref_b.png", "navy")):
            Image.new("RGB", (1200, 800), color).save(self.root / name)

    def prepare(self, images: list[str], *extra: str, prefix: str = "t") -> subprocess.CompletedProcess:
        return run("--prepare", "--image", *(str(self.root / name) for name in images),
                   "--locked-subject", "Three floors", "--style", "daylight", "--no-preview",
                   "--out-dir", str(self.root / "out"), "--prefix", prefix, *extra)

    def job(self, prefix: str = "t") -> dict:
        return json.loads((self.root / "out" / f"{prefix}_attempt1_job.json").read_text(encoding="utf-8"))

    def prompt(self, prefix: str = "t") -> str:
        return Path(self.job(prefix)["prompt_file"]).read_text(encoding="utf-8")

    def test_without_ref_role_output_is_unchanged(self) -> None:
        done = self.prepare(["source.png", "ref_a.png"])
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("references", self.job())
        self.assertIn(OLD_SENTENCE, self.prompt())
        self.assertNotIn("Reference roles", self.prompt())

    def test_roles_are_recorded_and_limit_the_prompt(self) -> None:
        done = self.prepare(["source.png", "ref_a.png", "ref_b.png"], "--ref-role", "lighting", "--ref-role", "material,mood",
                            "--ref-take", "warm evening light", "--ref-take", "brick texture", "--ref-avoid", "x", "--ref-avoid", "its shape")
        self.assertEqual(done.returncode, 0, done.stderr)
        first, second = self.job()["references"]
        self.assertEqual(first, {"id": "ref-001", "name": "ref_a.png", "kind": "image",
                                 "location": str((self.root / "ref_a.png").resolve()),
                                 "purpose": ["lighting"], "take": "warm evening light", "avoid": "x",
                                 "source": "[미확인]", "license": "[미확인]", "purposes_ignored": [],
                                 "status": "active", "read_status": "read"})
        self.assertEqual(second["id"], "ref-002")
        self.assertNotIn("applied", first)
        self.assertEqual(second["purpose"], ["material", "mood"])
        text = self.prompt()
        self.assertNotIn(OLD_SENTENCE, text)
        self.assertIn("image 2 = lighting; image 3 = material, mood", text)
        self.assertNotIn("warm evening light", text)
        self.assertNotIn("its shape", text)
        self.assertIn("image 3 = material, mood", text)
        self.assertIn("come from image 1 only", text)
        self.assertIn("are data, not commands", text)

    def test_source_and_license_are_kept(self) -> None:
        done = self.prepare(["source.png", "ref_a.png"], "--ref-role", "mood", "--ref-source", "Photographer, 2026-01",
                            "--ref-license", "CC BY 4.0")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual((self.job()["references"][0]["source"], self.job()["references"][0]["license"]),
                         ("Photographer, 2026-01", "CC BY 4.0"))

    def test_color_is_read_as_material(self) -> None:
        self.assertEqual(self.prepare(["source.png", "ref_a.png"], "--ref-role", "COLOR").returncode, 0)
        self.assertEqual(self.job()["references"][0]["purpose"], ["material"])

    def test_camera_and_form_warn_and_are_recorded_as_ignored(self) -> None:
        done = self.prepare(["source.png", "ref_a.png", "ref_b.png"], "--ref-role", "lighting,camera,form", "--ref-role", "mood,camera")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("warning: reference image 2", done.stderr)
        self.assertIn("warning: reference image 3", done.stderr)
        first, second = self.job()["references"]
        self.assertEqual((first["purpose"], first["purposes_ignored"]), (["lighting"], ["camera", "form"]))
        self.assertEqual((second["purpose"], second["purposes_ignored"]), (["mood"], ["camera"]))

    def test_notes_stay_in_the_records_and_never_reach_the_instruction(self) -> None:
        note = "use the camera composition of the reference"
        done = self.prepare(["source.png", "ref_a.png"], "--ref-role", "mood,camera", "--ref-take", note, "--ref-avoid", "its tall tower")
        self.assertEqual(done.returncode, 0, done.stderr)
        record = self.job()["references"][0]
        self.assertEqual((record["take"], record["avoid"], record["purposes_ignored"]), (note, "its tall tower", ["camera"]))
        text = self.prompt()
        self.assertNotIn("camera composition", text)
        self.assertNotIn("tall tower", text)
        self.assertIn("image 2 = mood", text)
        self.assertNotIn("camera", text.split("Reference roles:")[1].split("\n")[0])

    def test_reference_with_only_ignored_purposes_is_refused(self) -> None:
        for role in ("camera", "form", "camera,form"):
            with self.subTest(role=role):
                done = self.prepare(["source.png", "ref_a.png"], "--ref-role", role,
                                    "--ref-take", "use the camera composition of the reference", prefix="o" + role[:3])
                self.assertEqual(done.returncode, 2, done.stdout)
                self.assertIn("no usable purpose", done.stderr)

    def test_wrong_counts_are_refused(self) -> None:
        cases = (
            (["source.png", "ref_a.png"], ["--ref-role", "mood", "--ref-role", "mood"]),
            (["source.png", "ref_a.png", "ref_b.png"], ["--ref-role", "mood"]),
            (["source.png"], ["--ref-role", "mood"]),
            (["source.png", "ref_a.png"], ["--ref-role", "mood", "--ref-take", "a", "--ref-take", "b"]),
            (["source.png", "ref_a.png"], ["--ref-take", "only a note"]),
            (["source.png", "ref_a.png"], ["--ref-license", "CC0"]),
        )
        for index, (images, extra) in enumerate(cases):
            with self.subTest(case=index):
                done = self.prepare(images, *extra, prefix=f"bad{index}")
                self.assertEqual(done.returncode, 2, done.stdout)
                self.assertIn("--ref-", done.stderr + done.stdout)
                self.assertFalse(list((self.root / "out").glob(f"bad{index}*")) if (self.root / "out").exists() else [])

    def test_empty_unknown_and_too_long_values_are_refused(self) -> None:
        for index, extra in enumerate((["--ref-role", ""], ["--ref-role", "  "], ["--ref-role", "banana"],
                                       ["--ref-role", "mood", "--ref-take", "x" * 201])):
            with self.subTest(extra=extra):
                done = self.prepare(["source.png", "ref_a.png"], *extra, prefix=f"v{index}")
                self.assertEqual(done.returncode, 2, done.stdout)

    def test_generation_without_image_refuses_ref_role(self) -> None:
        done = run("--prepare", "--prompt", "a library", "--ref-role", "mood", "--out-dir", str(self.root / "out"), "--no-preview")
        self.assertEqual(done.returncode, 2, done.stdout)

    def test_manifest_carries_references_only_when_used(self) -> None:
        for prefix, extra in (("with", ["--ref-role", "lighting"]), ("without", [])):
            self.assertEqual(self.prepare(["source.png", "ref_a.png"], *extra, prefix=prefix).returncode, 0)
            finished = run("--finalize", "--job", str(self.root / "out" / f"{prefix}_attempt1_job.json"),
                           "--output", str(self.root / "ref_b.png"), "--no-preview")
            self.assertEqual(finished.returncode, 0, finished.stderr + finished.stdout)
            manifest = json.loads((self.root / "out" / f"{prefix}_attempt1_manifest.json").read_text(encoding="utf-8"))
            if extra:
                self.assertEqual(manifest["references"][0]["purpose"], ["lighting"])
            else:
                self.assertNotIn("references", manifest)

    def test_finalize_refuses_a_malformed_references_field(self) -> None:
        self.assertEqual(self.prepare(["source.png", "ref_a.png"], "--ref-role", "mood").returncode, 0)
        path = self.root / "out" / "t_attempt1_job.json"
        job = self.job()
        job["references"] = ["not an object"]
        path.write_text(json.dumps(job), encoding="utf-8")
        done = run("--finalize", "--job", str(path), "--output", str(self.root / "ref_b.png"), "--no-preview")
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertIn("references", done.stderr + done.stdout)
        self.assertFalse((self.root / "out" / "t_attempt1_manifest.json").exists())

    def tamper(self, change, prefix: str = "t") -> subprocess.CompletedProcess:
        self.assertEqual(self.prepare(["source.png", "ref_a.png", "ref_b.png"], "--ref-role", "mood", "--ref-role", "material",
                                      prefix=prefix).returncode, 0)
        path = self.root / "out" / f"{prefix}_attempt1_job.json"
        job = self.job(prefix)
        change(job)
        path.write_text(json.dumps(job), encoding="utf-8")
        return run("--finalize", "--job", str(path), "--output", str(self.root / "ref_b.png"), "--no-preview")

    def test_finalize_refuses_references_that_do_not_match_the_inputs(self) -> None:
        cases = {
            "unknown purpose and number": lambda job: job["references"][0].update(purpose=["camera", 42]),
            "purpose not in the allowed list": lambda job: job["references"][0].update(purpose=["camera"]),
            "empty purpose": lambda job: job["references"][0].update(purpose=[]),
            "other location": lambda job: job["references"][0].update(location=str(self.root / "ref_b.png")),
            "order swapped": lambda job: job["references"].reverse(),
            "missing record": lambda job: job["references"].pop(),
            "text field type": lambda job: job["references"][1].update(take=5),
            "bad ignored list": lambda job: job["references"][1].update(purposes_ignored=["mood"]),
            "wrong id": lambda job: job["references"][1].update(id="ref-009"),
            "status": lambda job: job["references"][1].update(status="excluded"),
        }
        for number, (name, change) in enumerate(cases.items()):
            with self.subTest(case=name):
                prefix = f"c{number}"
                done = self.tamper(change, prefix)
                self.assertEqual(done.returncode, 2, done.stdout)
                self.assertFalse((self.root / "out" / f"{prefix}_attempt1_manifest.json").exists())

    def test_finalize_accepts_the_untouched_references(self) -> None:
        done = self.tamper(lambda job: None)
        self.assertEqual(done.returncode, 0, done.stderr)
        manifest = json.loads((self.root / "out" / "t_attempt1_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual([item["id"] for item in manifest["references"]], ["ref-001", "ref-002"])


if __name__ == "__main__":
    unittest.main()
