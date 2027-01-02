"""Antigravity loads only the first 24000 bytes of a SKILL.md body: what comes after is never read (RB-SEND-CLEAN)."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOADED_BYTES = 24000
# A margin, so the next small addition does not cut a rule off without anyone noticing.
LIMIT = LOADED_BYTES - 500
SKILLS = (
    "skills/renderboss/SKILL.md",
    "claude/plugins/sodam-renderboss/skills/renderboss/SKILL.md",
    "codex/skills/architectural-render-guard/SKILL.md",
    "codex/plugins/architectural-render-guard/skills/architectural-render-guard/SKILL.md",
    "agy/plugins/sodam-renderboss/skills/renderboss/SKILL.md",
    "skills/renderboss-motion/SKILL.md",
    "claude/plugins/sodam-renderboss/skills/renderboss-motion/SKILL.md",
    "codex/skills/renderboss-motion/SKILL.md",
    "codex/plugins/architectural-render-guard/skills/renderboss-motion/SKILL.md",
    "agy/plugins/sodam-renderboss/skills/renderboss-motion/SKILL.md",
    "skills/renderboss-thumbnail/SKILL.md",
    "claude/plugins/sodam-renderboss/skills/renderboss-thumbnail/SKILL.md",
    "codex/skills/renderboss-thumbnail/SKILL.md",
    "codex/plugins/architectural-render-guard/skills/renderboss-thumbnail/SKILL.md",
    "agy/plugins/sodam-renderboss/skills/renderboss-thumbnail/SKILL.md",
    "skills/renderboss-intent/SKILL.md",
    "claude/plugins/sodam-renderboss/skills/renderboss-intent/SKILL.md",
    "codex/skills/renderboss-intent/SKILL.md",
    "codex/plugins/architectural-render-guard/skills/renderboss-intent/SKILL.md",
    "agy/plugins/sodam-renderboss/skills/renderboss-intent/SKILL.md",
    "skills/renderboss-video/SKILL.md",
    "claude/plugins/sodam-renderboss/skills/renderboss-video/SKILL.md",
    "codex/skills/renderboss-video/SKILL.md",
    "codex/plugins/architectural-render-guard/skills/renderboss-video/SKILL.md",
    "agy/plugins/sodam-renderboss/skills/renderboss-video/SKILL.md",
)


def body(path: Path) -> bytes:
    """Everything after the front matter, as it is on disk."""
    parts = re.split(rb"(?m)^---\r?\n", path.read_bytes(), maxsplit=2)
    if len(parts) != 3 or parts[0]:
        raise AssertionError(f"{path} has no front matter")
    return parts[2]


class SkillSizeTests(unittest.TestCase):
    def test_every_skill_body_is_read_to_its_end(self) -> None:
        for name in SKILLS:
            with self.subTest(skill=name):
                self.assertLessEqual(len(body(ROOT / name)), LIMIT)

    def test_every_reference_a_skill_names_is_there(self) -> None:
        for name in SKILLS:
            skill = ROOT / name
            for reference in set(re.findall(r"references/[A-Za-z0-9_-]+\.md", skill.read_text(encoding="utf-8"))):
                with self.subTest(skill=name, reference=reference):
                    self.assertTrue((skill.parent / reference).is_file())


if __name__ == "__main__":
    unittest.main()
