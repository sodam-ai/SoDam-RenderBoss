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
GENERATORS = ROOT / "skills" / "renderboss" / "generators.md"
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


def help_text(script: str, *command: str) -> str:
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / script), *command, "--help"],
                          capture_output=True, text=True, encoding="utf-8", check=False)
    return done.stdout


class SkillTests(unittest.TestCase):
    def test_skill_name_matches_folder_and_description_is_present(self) -> None:
        fields = frontmatter(SKILL)
        self.assertEqual(fields["name"], SKILL.parent.name)
        self.assertTrue(40 < len(fields["description"]) < 1024)

    def test_every_documented_flag_exists(self) -> None:
        known = help_text("render_guard.py") + help_text("comfy_connector.py")
        # the skill also documents one command of the check program (R-072): only the options of that command are added
        known += help_text("render_gate.py", "video-check")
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

    def test_skill_lets_the_user_choose_the_generator_and_asks_before_any_runs(self) -> None:
        """Claude Code only gives the instructions; Codex, Antigravity or a local ComfyUI draws. The skill must name
        them, send the reader to the recipe file, and ask the user once before anything is started."""
        body = SKILL.read_text(encoding="utf-8")
        for word in ("Codex", "Antigravity", "ComfyUI", "generators.md"):
            with self.subTest(word=word):
                self.assertIn(word, body)
        # the step that tells the reader to run a tool by the recipe file must come after the confirmation
        self.assertLess(body.index("사용자에게 한 번 확인"), body.index("`generators.md`의 **명령과 공통 규칙**만 따르고"))
        fields = frontmatter(SKILL)
        self.assertNotIn("ComfyUI(Qwen-Image)만", fields["description"])

    def test_generators_file_uses_the_prompt_file_and_passes_references_in_order(self) -> None:
        """With a job file the instruction is its prompt_file, not an older template; images go original first."""
        body = GENERATORS.read_text(encoding="utf-8")
        self.assertIn("`prompt_file` 내용을 **그대로**", body)
        self.assertNotIn("아래 지시문 틀을 작업 폴더의 `prompt.txt`에 저장", body)
        self.assertIn("지시문 틀 (작업 JSON 없이 손으로 쓸 때만)", body)
        codex = next(line for line in body.splitlines() if line.startswith("codex exec"))
        self.assertLess(codex.index("input.jpg"), codex.index("ref1.jpg"))
        self.assertLess(codex.index("ref1.jpg"), codex.index("-o "))
        agy_part = body.split("## B. Antigravity")[1].split("## C.")[0]
        for phrase in ("ref1.jpg", "Image 1 = input.jpg", "원본 1번, 참조 2번~"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, agy_part)

    def test_generators_file_has_a_recipe_per_tool_and_the_safety_rules(self) -> None:
        self.assertTrue(GENERATORS.is_file())
        body = GENERATORS.read_text(encoding="utf-8")
        for phrase in ("codex exec", "agy", "사용자에게 한 번 확인", "동의한 뒤에만", "비공식", "--finalize",
                       "새로 실행", "고정 비율", "마스크 합성"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, body)
        self.assertNotRegex(body, r"[A-Za-z]:\\Users\\|/Users/|[A-Z]:/AI_Dev")
        self.assertNotRegex(body, r"(?i)api[_-]?key\s*[:=]\s*\S{8,}|sk-[A-Za-z0-9]{10,}")

    def test_generator_commands_keep_paths_whole_and_pass_the_instruction_as_a_file(self) -> None:
        """Codex review 18: a path with spaces split into several arguments and quotes inside the instruction changed
        what the tool received. Every path is quoted and the instruction travels in prompt.txt; the original is copied
        into the work folder, which is how the Antigravity edit was measured."""
        body = GENERATORS.read_text(encoding="utf-8")
        commands = [line for line in body.splitlines() if line.startswith(("codex exec", "agy "))]
        self.assertEqual(len(commands), 2)
        for line in commands:
            with self.subTest(command=line[:30]):
                self.assertIn("Read prompt.txt in the current folder and follow it exactly.", line)
                self.assertNotRegex(line, r"<지시문>")
                self.assertEqual(line.count('"') % 2, 0)
        codex = commands[0]
        for option in ("-C", "-i", "-o"):
            with self.subTest(option=option):
                self.assertRegex(codex, rf'{option} "<작업폴더>')
        for phrase in ("prompt.txt", "사본", "input.jpg"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, body)

    def test_resolution_wording_matches_what_finalize_really_does(self) -> None:
        """finalize resizes an in-tolerance output to the original size before compositing, so the skill must not say the
        sizes have to be equal, and the readme must not promise original pixels without a mask."""
        skill = SKILL.read_text(encoding="utf-8")
        self.assertNotIn("결과 크기가 원본과 같을 때만", skill)
        self.assertIn("3%", skill)
        # README-TOP-1227: the contents list now stands above the introduction. The introduction stays in a fixed place:
        # the first text under the first section after the contents list.
        lines = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
        self.assertEqual([line for line in lines if line.startswith("## ")][:2], ["## 목차", "## 먼저 읽어 주세요"])
        intro = next(line for line in lines[lines.index("## 먼저 읽어 주세요") + 1:] if line.strip())
        self.assertIn("마스크를 쓰면 마스크 밖은 원본 픽셀", intro)
        self.assertIn("눈 검수", intro)
        # the other three readmes must make the same promise, in their own language
        for name, phrases in (("README.en.md", ("With a mask, everything outside the mask", "check by eye")),):
            text = (ROOT / name).read_text(encoding="utf-8")
            for phrase in phrases:
                with self.subTest(file=name, phrase=phrase):
                    self.assertIn(phrase, text)
            self.assertNotIn("everything you did not ask to change stays pixel-for-pixel", text)
            self.assertNotIn("고치지 않을 부분은 원본 픽셀 그대로 지키는", text)

    def test_every_command_example_quotes_paths_and_the_promise_is_scoped_the_same_everywhere(self) -> None:
        """Codex review 19: the --finalize example had unquoted paths, the skill opening and the plugin descriptions
        still promised 'the original stays as is' without saying that only the area outside a mask is guaranteed,
        Codex keeping the original size was presented as a trait of the tool, and the edit template still said
        'attached photo' although the original now sits in the work folder."""
        skill = SKILL.read_text(encoding="utf-8")
        generators = GENERATORS.read_text(encoding="utf-8")
        for name, text in (("SKILL.md", skill), ("generators.md", generators)):
            for flag in ("--finalize --job", "--prepare --image"):
                for line in (line for line in text.splitlines() if flag in line):
                    with self.subTest(file=name, flag=flag):
                        self.assertRegex(line, r'(--job|--image) "', "path after the flag must be quoted")
        self.assertIn('--output "', skill)
        self.assertIn('--output "', generators)
        hint = (ROOT / "hooks" / "renderboss-hint.mjs").read_text(encoding="utf-8")
        self.assertIn('--finalize --job \\"<job.json>\\" --output \\"<받은 그림>\\"', hint)  # escaped inside a JS string
        self.assertNotIn("The attached photo", generators)
        self.assertIn("in the current folder is an architectural exterior", generators)
        self.assertNotIn("나머지 건물은 원본 그대로", skill)
        self.assertIn("마스크 밖 픽셀이 원본과 같음을 코드가 보장", skill)
        for name in ("plugin.json", "marketplace.json"):
            text = (ROOT / ".claude-plugin" / name).read_text(encoding="utf-8")
            with self.subTest(file=name):
                self.assertIn("마스크를 쓰면 마스크 밖", text)
                self.assertNotIn("고치지 않을 부분은 원본", text)
        for name in ("README.md", "README.en.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            with self.subTest(file=name):
                self.assertTrue("1회 관측" in text or "one edit observed" in text)

    def test_antigravity_advice_is_recorded_as_unmeasured_and_never_suggests_skipping_approvals(self) -> None:
        """The advisor window (Antigravity) warned about inherited global rules and approval stops; it also marked much
        of this as unknown, so the file must say 'not measured' and must forbid the auto-approve flag."""
        body = GENERATORS.read_text(encoding="utf-8")
        self.assertIn("기존 프로젝트(`.git`이 있는 폴더) 밖의 새 빈 폴더", body)
        self.assertIn("실측하지 않음", body)
        marker = "`--dangerously-skip-permissions`)은 쓰지 않습니다"
        self.assertIn(marker, body)
        self.assertEqual(body.count("--dangerously-skip-permissions"), 1)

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

    def test_report_format_does_not_call_a_result_with_unseen_items_ready(self) -> None:
        section = AGENT.read_text(encoding="utf-8").split("## 보고 형식", 1)[1]
        for needed in ('"사용 가능"은 쓰지 않고 첫 줄을 "미확인 N건 남음, 사용 전 확인 필요"로 시작합니다',
                       "미확인 N건의 목록을 함께 적고", "미확인은 통과로 세지 않습니다",
                       "어떻게 확인", "`viewed`", "`measured_only`", "`not_checked`",
                       # unseen items and a clear defect together: one first line carries both
                       "명백한 결함도 있으면 같은 줄에 결함 판정을 이어 적습니다",
                       "예: 미확인 2건 남음, 사용 전 확인 필요 · 수정 후 사용"):
            with self.subTest(needed=needed):
                self.assertIn(needed, section)
        # no second wording for the first line
        self.assertNotIn("사용 전 확인 필요(미확인", section)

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
