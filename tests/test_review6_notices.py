"""Notices that never block (the same file in tests/, codex/tests/ and agy/tests/).

--prepare says which of the material and lighting references are missing and whether the light descriptions disagree;
--finalize says whether the result is smaller than the source. Only small pictures drawn here are used.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parents[1]
SCRIPT_DIR = HERE / "scripts" if (HERE / "scripts" / "render_guard.py").is_file() else \
    HERE / "plugins" / "sodam-renderboss" / "scripts"
SCRIPT = SCRIPT_DIR / "render_guard.py"
sys.path.insert(0, str(SCRIPT_DIR))


def _own(name: str):
    """This edition's script <name>, by path, under the name the scripts use for each other."""
    path = SCRIPT_DIR / f"{name}.py"
    module = sys.modules.get(name)
    if module is None or Path(getattr(module, "__file__", None) or "").resolve() != path:
        spec = importlib.util.spec_from_file_location(name, path)
        module = sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


_own("builtin_guard")  # render_guard imports its sibling by this name


def load(name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_notices_under_test", SCRIPT_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Base(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name)
        self.number = 0
        for name, color in (("source.png", "gray"), ("ref_a.png", "orange"), ("ref_b.png", "navy")):
            Image.new("RGB", (1200, 800), color).save(self.root / name)

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), *args], capture_output=True,
                              text=True, encoding="utf-8", check=False)

    def prepare(self, *extra: str, images: tuple = ("source.png",), style: str = "keep the materials"):
        """One prepare run; returns (finished process, the printed answer, the job file)."""
        self.number += 1
        args = ["--prepare", "--no-preview", "--out-dir", str(self.root / "out"), "--prefix", f"p{self.number}"]
        if images:
            args += ["--image", *(str(self.root / name) for name in images),
                     "--locked-subject", "Three floors", "--style", style]
        done = self.run_cli(*args, *extra)
        self.assertEqual(done.returncode, 0, done.stderr)
        answer = json.loads(done.stdout)
        return done, answer, json.loads(Path(answer["job_file"]).read_text(encoding="utf-8"))

    def light(self, *extra: str, **options) -> tuple[bool, bool]:
        _, answer, job = self.prepare(*extra, **options)
        for name in ("light_conflict", "light_check_needed"):
            self.assertIs(type(answer[name]), bool)
            self.assertEqual(job[name], answer[name])
        return answer["light_conflict"], answer["light_check_needed"]


class ReferenceRoles(Base):
    def test_the_missing_roles_are_listed(self) -> None:
        refs = ("source.png", "ref_a.png", "ref_b.png")
        table = [
            ((), ("source.png",), ["material", "lighting"]),
            ((), refs, ["material", "lighting"]),  # references without a named role are not counted
            (("--ref-role", "material", "--ref-role", "lighting"), refs, []),
            (("--ref-role", "color", "--ref-role", "mood"), refs, ["lighting"]),
            (("--ref-role", "lighting", "--ref-role", "lighting"), refs, ["material"]),
        ]
        for extra, images, expected in table:
            with self.subTest(extra=extra, images=len(images)):
                _, answer, job = self.prepare(*extra, images=images)
                self.assertEqual(answer["reference_roles_missing"], expected)
                self.assertEqual(job["reference_roles_missing"], expected)

    def test_a_missing_reference_is_also_said_on_stderr(self) -> None:
        """RB-LIVE-0150: a field in the job file alone was not passed on to the user."""
        done, _, _ = self.prepare()
        self.assertIn("warning: no reference picture is marked (--ref-role) for material, lighting", done.stderr)
        self.assertIn("tell the user", done.stderr)
        refs = ("source.png", "ref_a.png", "ref_b.png")
        done, _, _ = self.prepare("--ref-role", "material", "--ref-role", "mood", images=refs)
        self.assertIn("warning: no reference picture is marked (--ref-role) for lighting:", done.stderr)
        done, _, _ = self.prepare("--ref-role", "material", "--ref-role", "lighting", images=refs)
        self.assertNotIn("no reference picture is marked", done.stderr)

    def test_a_text_only_job_lists_both(self) -> None:
        _, answer, _ = self.prepare("--prompt", "a small house", images=())
        self.assertEqual(answer["reference_roles_missing"], ["material", "lighting"])


class Light(Base):
    def test_a_time_of_day_against_the_built_in_neutral_light_is_a_conflict_and_does_not_block(self) -> None:
        done, answer, job = self.prepare(style="late afternoon golden light")
        self.assertEqual((answer["light_conflict"], answer["light_check_needed"]), (True, False))
        self.assertIn("warning: light", done.stderr)
        self.assertIn("late afternoon", done.stderr)
        prompt = Path(job["prompt_file"]).read_text(encoding="utf-8")
        self.assertIn("late afternoon golden light", prompt)  # the instruction is written as asked

    def test_a_lighting_reference_drops_the_built_in_sentence(self) -> None:
        self.assertEqual(self.light("--ref-role", "lighting", images=("source.png", "ref_a.png"),
                                    style="late afternoon"), (False, False))
        self.assertEqual(self.light("--ref-role", "material", images=("source.png", "ref_a.png"),
                                    style="late afternoon"), (True, False))

    def test_two_written_descriptions(self) -> None:
        table = [
            ("늦은 오후 분위기, 중립광", (True, False)),
            ("늦은 오후와 중립광", (True, False)),
            ("late afternoon, neutral lighting", (True, False)),
            ("Golden-hour and neutral light", (True, False)),
            ("야경, 정오", (True, False)),
            ("Golden-hour sun with a neutral color temperature", (False, True)),
            ("야경인데 정오의 햇빛", (False, True)),
            ("night view at noon", (False, True)),
            ("overcast sky with golden hour glow", (False, True)),
            ("sunset night view", (False, True)),
            ("sunrise or sunset mood", (False, False)),
        ]
        for text, expected in table:
            with self.subTest(text=text):
                self.assertEqual(self.light("--ref-role", "lighting", images=("source.png", "ref_a.png"),
                                            style=text), expected)

    def test_a_doubtful_case_only_asks_for_a_check(self) -> None:
        for text in ("warm lighting from the lamps", "따뜻한 조명", "evening mood", "야간 장면",
                     "no golden hour, keep it calm", "노을 없이 깔끔하게"):
            with self.subTest(text=text):
                self.assertEqual(self.light(style=text), (False, True))

    def test_words_that_do_not_describe_the_light_are_left_alone(self) -> None:
        for text in ("neutral light", "warm wood and brick", "clear daylight", "overcast sky",
                     "흐림 효과 없이 선명하게", "밤색 벽돌", "a knight statue at the noonan gate"):
            with self.subTest(text=text):
                self.assertEqual(self.light(style=text), (False, False))
        self.assertEqual(self.light("--avoid", "sunset colors", "--keep-text", "Golden Hour Cafe"), (False, False))

    def test_extra_requirements_and_the_edit_area_are_read(self) -> None:
        self.assertEqual(self.light("--extra", "sunset", style="mood"), (True, False))
        self.assertEqual(self.light("--extra", "add a sunset sky"), (False, True))
        self.assertEqual(self.light("--edit-area", "the sky, as at dusk"), (False, True))

    def test_a_text_only_job_has_no_built_in_neutral_light(self) -> None:
        self.assertEqual(self.light("--prompt", "a house at sunset", images=()), (False, False))
        self.assertEqual(self.light("--prompt", "a house at sunset in neutral light", images=()), (False, True))
        self.assertEqual(self.light("--prompt", "sunset, neutral light", images=()), (True, False))

    def test_any_other_words_only_ask_for_a_check(self) -> None:
        texts = ("Neutral lighting indoors, sunset seen out the window.", "실내는 중립광, 유리 너머로 노을이 보이게",
                 "Neutral lighting indoors, sunset visible through the windows.", "실내는 중립광, 창밖으로 노을이 보이게",
                 "Indoors, neutral light. Outside, sunset.", "실내: 중립광, 실외: 노을",
                 "늦은 오후 분위기, 중립광, 창문 위치는 그대로", "late afternoon, neutral light, keep the windows")
        for text in texts:
            with self.subTest(text=text):  # two written descriptions, then with the built-in neutral sentence too
                self.assertEqual(self.light("--ref-role", "lighting", images=("source.png", "ref_a.png"),
                                            style=text), (False, True))
                self.assertEqual(self.light(style=text), (False, True))

    def test_other_words_in_another_box_also_only_ask_for_a_check(self) -> None:
        self.assertEqual(self.light("--extra", "only outside the window", style="sunset"), (False, True))
        self.assertEqual(self.light("--edit-area", "the sky", style="노을"), (False, True))
        self.assertEqual(self.light("--extra", "sunset", style="keep every window"), (False, True))

    def test_no_warning_without_a_finding(self) -> None:
        done, _, _ = self.prepare()
        self.assertNotIn("warning: light", done.stderr)


class SmallerResult(Base):
    def finalize(self, size: tuple[int, int], *extra: str, images: tuple = ("source.png",)) -> dict:
        _, answer, _ = (self.prepare(images=images) if images else
                        self.prepare("--prompt", "a small house", "--aspect-ratio", "3:2", images=()))
        output = self.root / f"result{self.number}.png"
        Image.new("RGB", size, "white").save(output)
        done = self.run_cli("--finalize", "--no-preview", "--job", answer["job_file"], "--output", str(output), *extra)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        result = json.loads(done.stdout)
        manifest = json.loads(Path(result["manifest_file"]).read_text(encoding="utf-8"))
        self.assertEqual(manifest.get("result_smaller_than_source", "absent"),
                         result.get("result_smaller_than_source", "absent"))
        return result

    def test_a_smaller_picture_is_said_and_does_not_fail_the_job(self) -> None:
        result = self.finalize((600, 400))
        self.assertIs(result["result_smaller_than_source"], True)
        self.assertEqual(result["errors"], [])

    def test_the_generator_size_counts_when_it_is_given(self) -> None:
        self.assertIs(self.finalize((1200, 800), "--generated-size", "900x600")["result_smaller_than_source"], True)
        self.assertIs(self.finalize((1200, 800), "--generated-size", "1200x800")["result_smaller_than_source"], False)
        self.assertIs(self.finalize((1800, 1200), "--generated-size", "1800x1200")["result_smaller_than_source"], False)

    def test_a_restored_picture_of_unknown_generator_size_is_not_called_large_enough(self) -> None:
        expected = False if load("render_guard").OUTPUT_FILE_IS_RAW else "unknown"
        self.assertEqual(self.finalize((1200, 800))["result_smaller_than_source"], expected)

    def test_a_text_only_job_has_nothing_to_compare_with(self) -> None:
        self.assertNotIn("result_smaller_than_source", self.finalize((600, 400), images=()))


if __name__ == "__main__":
    unittest.main()
