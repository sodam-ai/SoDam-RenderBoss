"""RB-PHYS: every edition's review asks what holds each thing up, whether things pass through each other, which side they
are used from and whether the shadows still match image 1, and never asks for a result that cannot exist.

These are documents read by the reviewing AI, so the test reads them too. Kept only here: it reads all three editions."""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
AGY_SKILL = ROOT / "agy/plugins/sodam-renderboss/skills/renderboss"
KOREAN = (
    ROOT / "agents/renderboss-reviewer.md",
    ROOT / "claude/plugins/sodam-renderboss/agents/renderboss-reviewer.md",
    AGY_SKILL / "references/physical-review.md",
)
CODEX_SKILLS = (
    ROOT / "codex/skills/architectural-render-guard",
    ROOT / "codex/plugins/architectural-render-guard/skills/architectural-render-guard",
)
ENGLISH = tuple(skill / "references/physical-review.md" for skill in CODEX_SKILLS)
# What each rule says, in the two languages of the documents.
CHECKS = (
    ('"무엇이 받치나"', "ask what holds it up"),
    ("서로 뚫고 지나가거나", "pass through each other"),
    ('"누가 어느 쪽에서 쓰나"', "ask who uses it and from which side"),
    ("그림자 방향·길이를 견줍니다. 원본과 다르면 실패", "shadow direction and length of the same object in image 1 and the result; a difference from image 1 fails"),
)
# Each of these is a way out: without one of them some job would have no result that can pass.
WAYS_OUT = (
    ("그대로인 것은 실패가 아닙니다", "that image 1 already has and the result keeps"),
    ("직접 요청한 변경(예: 떠 있게, 돌려 놓게)", "because the user asked for that change"),
    ("원본과 견주지 않고 '해당 없음'", "do not compare them with image 1"),
    ("`lighting`·`mood` 참조", "`lighting` or `mood` reference"),
    ("`Avoid:` 줄의 금지 조건", "condition on the `Avoid:` line"),
    ("바꿔 달라고 직접 요청했거나", "directly asked to change the sun"),
    ("광원(조명 켜기·더하기·빼기)·카메라 시점", "light sources (lamps turned on, added or removed) or the camera view"),
    ("새로 넣거나 옮긴 물건의 그림자는 원본의 다른 그림자 방향", "added or moved object is compared with the direction of the other shadows"),
    ("딸린 물건", "things that rested on an object the request removed or moved"),
    ("마스크를 넓혀", "the mask must be drawn wider"),
    ("미확인으로 세지 않습니다", "do not count it as unseen"),
    ("원본과 달라진 것은 실패 대신 '의심(요청 확인 못 함)'", "\"doubtful (request not checked)\" instead of failed"),
)
# RB-PHYS-1: "not applicable" is a finding, not a way to skip what could not be seen, and the result's own shadows are
# judged even where there is nothing to compare them with.
SHADOW_LIMITS = (
    ("견줄 그림자가 없음을 직접 확인한 경우", "confirmed that it has no shadow to compare"),
    ("가림·어두움·저해상도·열기 실패", "something covers it, it is too dark or too small, or it would not open"),
    ("'해당 없음'이 아니라 '미확인'", "that is unseen, never \"not applicable\""),
    ("원본 대조와 따로", "apart from the comparison with image 1"),
    ("실내든 바깥이든 광원 쪽으로 뻗거나", "runs toward its light source (indoors as much as outdoors)"),
    ("결과 안의 그림자 판정은 그대로", "still judge the shadows within the result"),
)
NOT_ANY_MORE = ("흐려서 견줄 것이 없는", "서로 다른 방향이면 '의심'", "no shadow clear enough", 'point different ways "doubtful"')
# RB-PHYS-1: what the user said, what is protected and the fails without an exception come before the one exception.
PRIORITY = (
    ("지시가 없을 때만", "only when nothing was said about those things"),
    ("사용자의 요청·금지·보호 영역과 '예외 없음' 실패가 먼저", "come first"),
    ("컵은 남겨라", "keep the cup"),
    ("그 예외보다", "that exception comes after the user's request, what they forbade, the protected area"),
)
LABELS = ("Requested style and allowed changes", "Requested image", "Subject constraints", "Also requested", "Additional requirements",
          "Edit area", "Avoid")


class ReviewPhysicsTests(unittest.TestCase):
    def test_every_edition_makes_the_four_checks(self) -> None:
        for column, paths in enumerate((KOREAN, ENGLISH)):
            for path in paths:
                text = path.read_text(encoding="utf-8")
                for phrases in CHECKS:
                    with self.subTest(document=path.relative_to(ROOT).as_posix(), rule=phrases[1]):
                        self.assertIn(phrases[column], text)

    def test_every_edition_leaves_a_result_that_can_pass(self) -> None:
        for column, paths in enumerate((KOREAN, ENGLISH)):
            for path in paths:
                text = path.read_text(encoding="utf-8")
                for phrases in WAYS_OUT:
                    with self.subTest(document=path.relative_to(ROOT).as_posix(), rule=phrases[1]):
                        self.assertIn(phrases[column], text)

    def test_what_cannot_be_seen_is_not_called_not_applicable(self) -> None:
        for column, paths in enumerate((KOREAN, ENGLISH)):
            for path in paths:
                text = path.read_text(encoding="utf-8")
                for phrases in SHADOW_LIMITS:
                    with self.subTest(document=path.relative_to(ROOT).as_posix(), rule=phrases[1]):
                        self.assertIn(phrases[column], text)
                for phrase in NOT_ANY_MORE:
                    with self.subTest(document=path.relative_to(ROOT).as_posix(), gone=phrase):
                        self.assertNotIn(phrase, text)

    def test_the_request_comes_before_the_one_exception(self) -> None:
        for column, paths in enumerate((KOREAN, ENGLISH)):
            for path in paths:
                text = path.read_text(encoding="utf-8")
                for phrases in PRIORITY:
                    with self.subTest(document=path.relative_to(ROOT).as_posix(), rule=phrases[1]):
                        self.assertIn(phrases[column], text)

    def test_the_instruction_file_is_handed_over_for_every_style(self) -> None:
        for skill in (ROOT / "skills/renderboss/SKILL.md", ROOT / "claude/plugins/sodam-renderboss/skills/renderboss/SKILL.md"):
            with self.subTest(skill=skill.relative_to(ROOT).as_posix()):
                step = next(line for line in skill.read_text(encoding="utf-8").splitlines() if line.startswith("5. **검수**"))
                self.assertIn("manifest 경로·`prompt_file` 경로를 주어", step)
                self.assertNotRegex(step, "`real_products` 면")
        for reviewer in KOREAN[:2]:
            with self.subTest(reviewer=reviewer.relative_to(ROOT).as_posix()):
                given = reviewer.read_text(encoding="utf-8").split("## 입력으로 받는 것", 1)[1].split("\n## ", 1)[0]
                self.assertIn("`prompt_file` 경로(방식과 상관없이)", given)
        for folder in CODEX_SKILLS:
            with self.subTest(skill=folder.relative_to(ROOT).as_posix()):
                self.assertRegex((folder / "SKILL.md").read_text(encoding="utf-8"),
                                 r"If another AI is to review the result,[^\n]*the path of the job's `prompt_file` \(every style\)")
        agy = (AGY_SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertRegex(agy, r"다른 AI 에게 넘길 때는[^\n]*`prompt_file`\) 경로도 방식과 상관없이")

    def test_agy_reads_the_checks_from_its_review_step(self) -> None:
        skill = (AGY_SKILL / "SKILL.md").read_text(encoding="utf-8")
        step = skill.split("8. **검수", 1)[1].split("\n## ", 1)[0]
        self.assertRegex(step, re.escape("references/physical-review.md") + ".*확인 못 함")

    def test_codex_reads_the_checks_from_its_review_step(self) -> None:
        for folder in CODEX_SKILLS:
            with self.subTest(skill=folder.relative_to(ROOT).as_posix()):
                skill = (folder / "SKILL.md").read_text(encoding="utf-8")
                step = skill.split("6. Check `aspect_ratio_pass`", 1)[1].split("\n7. ", 1)[0]
                self.assertRegex(step, re.escape("references/physical-review.md") + ".*never as passed")
        self.assertIn('"skills/architectural-render-guard/references/physical-review.md"',
                      (ROOT / "codex/scripts/build_local_marketplace.py").read_text(encoding="utf-8"))

    def test_the_lines_the_review_reads_are_the_ones_the_instruction_has(self) -> None:
        for path in (*KOREAN, *ENGLISH):
            text = path.read_text(encoding="utf-8")
            for label in LABELS:
                with self.subTest(document=path.relative_to(ROOT).as_posix(), label=label):
                    self.assertIn(f"`{label}", text)
        for scripts in (ROOT / "scripts", ROOT / "codex/scripts", ROOT / "agy/plugins/sodam-renderboss/scripts"):
            with tempfile.TemporaryDirectory() as folder:
                image = Path(folder) / "a.png"
                Image.new("RGB", (160, 90), (120, 130, 140)).save(image)
                words = ["--style", "evening", "--prompt", "add one bench", "--extra", "keep the door",
                         "--edit-area", "the floor", "--avoid", "no people", "--photo-style", "photo_first"]
                edit = self.instruction(scripts, folder, "--image", str(image), "--locked-subject", "room", *words)
                new = self.instruction(scripts, folder, "--prompt", "a small house", "--locked-subject", "two floors")
                for label in LABELS:
                    with self.subTest(edition=scripts.relative_to(ROOT).as_posix(), label=label):
                        self.assertRegex(edit + new, rf"(?m)^{re.escape(label)}: ")

    def instruction(self, scripts: Path, folder: str, *words: str) -> str:
        prefix = f"job{len(list(Path(folder).glob('*_prompt.txt')))}"
        run = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(scripts / "builtin_guard.py"), "--prepare", *words,
             "--out-dir", folder, "--prefix", prefix],
            capture_output=True, text=True, encoding="utf-8", timeout=120, check=False)
        self.assertEqual(run.returncode, 0, run.stderr)
        written = sorted(Path(folder).glob(f"{prefix}*_prompt.txt"))
        self.assertEqual(len(written), 1)
        return written[0].read_text(encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
