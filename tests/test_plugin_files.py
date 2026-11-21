"""Structure tests for the skill and the review sub-agent (names, read-only tools, documented flags exist)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "renderboss" / "SKILL.md"
AGENT = ROOT / "agents" / "renderboss-reviewer.md"
HOOK = ROOT / "hooks" / "renderboss-hint.mjs"


def frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
    assert match, f"{path} has no frontmatter"
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip().strip('"')
    return fields


def help_text(script: str) -> str:
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / script), "--help"],
                          capture_output=True, text=True, encoding="utf-8", check=False)
    return done.stdout


class SkillTests(unittest.TestCase):
    def test_skill_name_matches_folder_and_description_is_present(self) -> None:
        fields = frontmatter(SKILL)
        self.assertEqual(fields["name"], SKILL.parent.name)
        self.assertTrue(40 < len(fields["description"]) < 1024)

    def test_every_documented_flag_exists(self) -> None:
        known = help_text("render_guard.py") + help_text("comfy_connector.py")
        body = SKILL.read_text(encoding="utf-8")
        flags = set(re.findall(r"`[^`]*?(--[a-z][a-z-]+)", body))
        flags |= set(re.findall(r"(?<=\s)(--[a-z][a-z-]+)(?=[\s`=,)])", body))
        self.assertTrue(flags)
        for flag in sorted(flags):
            with self.subTest(flag=flag):
                self.assertIn(flag, known)

    def test_skill_names_the_reviewer_and_the_offline_rule(self) -> None:
        body = SKILL.read_text(encoding="utf-8")
        self.assertIn("renderboss-reviewer", body)
        self.assertIn("자동으로 켜지 말고", body)
        self.assertIn("/interrupt", body)

    def test_skill_asks_the_user_once_before_submitting_a_job_to_comfyui(self) -> None:
        """Submitting uses ~22GB of GPU memory for ~2 minutes and may queue behind others: ask first."""
        body = SKILL.read_text(encoding="utf-8")
        self.assertIn("사용자에게 한 번 확인", body)
        self.assertIn("동의한 뒤에만", body)
        # the confirmation must come before the --run step in the procedure
        self.assertLess(body.index("사용자에게 한 번 확인"), body.index("comfy_connector.py --run"))

    def test_skill_never_treats_silence_as_a_choice_of_an_unmasked_edit(self) -> None:
        """Live tests: Claude offered 'no answer = go without a mask'. An unmasked edit can redraw the building
        (a real run added two columns that the photo does not have), so the user must choose; silence is not consent."""
        body = SKILL.read_text(encoding="utf-8")
        self.assertIn("마스크 없는 편집을 임의로 기본값으로 정하지 않습니다", body)
        self.assertIn("무응답은 동의가 아닙니다", body)

    def test_skill_says_edits_keep_the_photos_own_proportions(self) -> None:
        """Claude once told a user an odd-ratio photo would be 'cropped to 4:3'; the skill must say otherwise."""
        body = SKILL.read_text(encoding="utf-8")
        self.assertIn("원본 사진의 가로세로 비율을 그대로 유지", body)

    def test_skill_allows_remote_comfyui_only_with_the_users_consent(self) -> None:
        """--allow-remote sends images over the network unencrypted: the skill must gate it on the user."""
        body = SKILL.read_text(encoding="utf-8")
        self.assertIn("--allow-remote", body)
        self.assertIn("동의", body)
        self.assertIn("127.0.0.1", body)

    def test_no_machine_specific_paths_or_secrets(self) -> None:
        for path in (SKILL, AGENT, HOOK):
            text = path.read_text(encoding="utf-8")
            with self.subTest(path=path.name):
                self.assertNotRegex(text, r"[A-Za-z]:\\Users\\|/Users/|[A-Z]:/AI_Dev")
                self.assertNotRegex(text, r"(?i)api[_-]?key\s*[:=]\s*\S{8,}|sk-[A-Za-z0-9]{10,}")


class AgentTests(unittest.TestCase):
    def test_reviewer_is_read_only_and_named_like_its_file(self) -> None:
        fields = frontmatter(AGENT)
        self.assertEqual(fields["name"], AGENT.stem)
        self.assertEqual(fields["name"], "renderboss-reviewer")
        self.assertEqual({tool.strip() for tool in fields["tools"].split(",")}, {"Read", "Grep", "Glob"})
        self.assertTrue(fields["description"])

    def test_hook_and_skill_refer_to_the_real_reviewer(self) -> None:
        self.assertIn("renderboss-reviewer", HOOK.read_text(encoding="utf-8"))


class InitTests(unittest.TestCase):
    def test_init_now_finds_the_skill(self) -> None:
        done = subprocess.run([sys.executable, str(ROOT / "scripts" / "render_guard.py"), "--init"],
                              capture_output=True, text=True, encoding="utf-8", check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        result = json.loads(done.stdout)
        self.assertTrue(result["skill_file_exists"])
        self.assertTrue(result["ok"])


if __name__ == "__main__":
    unittest.main()
