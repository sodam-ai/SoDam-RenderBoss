"""Tests for the keyword hook: it may only add one hint line, must never fail or block, and must not misfire."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "hooks" / "renderboss-hint.mjs"
HOOKS_JSON = ROOT / "hooks" / "hooks.json"
NODE = shutil.which("node")


def run_hook(stdin: bytes | str, timeout: float = 10) -> subprocess.CompletedProcess[bytes]:
    data = stdin.encode("utf-8") if isinstance(stdin, str) else stdin
    return subprocess.run([NODE, str(HOOK)], input=data, capture_output=True, timeout=timeout, check=False)


def prompt_event(prompt: object, cwd: str | None = None) -> str:
    return json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": prompt,
                       "cwd": cwd or tempfile.gettempdir()})


def hint_for(prompt: object, cwd: str | None = None) -> str | None:
    done = run_hook(prompt_event(prompt, cwd))
    assert done.returncode == 0, done.stderr
    assert done.stderr == b"", done.stderr
    if not done.stdout.strip():
        return None
    payload = json.loads(done.stdout.decode("utf-8"))
    assert payload["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
    return payload["hookSpecificOutput"]["additionalContext"]


@unittest.skipUnless(NODE, "node is required for hook tests")
class MatchingTests(unittest.TestCase):
    POSITIVE = (
        "이 건물 외관 렌더링을 석양 조명으로 바꿔줘",
        "건축 투시도 이미지 새로 만들어줘",
        "인테리어 이미지를 AI로 만들어줘",
        "건축시각화 하고 싶어",
        "건축CG 작업 도와줘",
        "건축 시각화 이미지 뽑아줘",
        "AI를 활용한 건축 작업을 하자",
        "AI를 활용한 인테리어 디자인 해보고 싶어",
        "AI를 활용한 건설 이미지 만들기",
        "AI를 활용한 건축시각화",
        "건물 외관 하늘을 노을로 바꿔줘",
        "건물 사진을 야경 분위기로 편집해줘",
        "make an architectural render of a small library",
        "edit this facade photo to golden hour sunset lighting",
        "archviz of a house, please generate an image",
    )
    NEGATIVE = (
        "",
        "파이썬 리팩토링 해줘",
        "React 컴포넌트 이미지 업로드 버그 고쳐줘",
        "docker image build가 실패해",
        "building the project with npm install",
        "건축법 개정 내용 요약해줘",
        "건설 현장 데이터 시각화 차트 만들어줘",
        "이 사진 석양으로 바꿔줘",
        "건물 관리 규정 문서 수정해줘",
        "건축 CAD 도면 이미지 변환해줘",
        "건축 BIM 모델 렌더링 해줘",
        "건축시각화 영상 만들어줘",
        "건물 3D 이미지 만들어줘",
        "인테리어 동영상 편집",
        "Revit 모델을 이미지로 렌더",
        "AI 에이전트 오케스트레이션 구조 설명해줘",
        "git push 해줘",
    )

    def test_expected_prompts_get_a_hint(self) -> None:
        for prompt in self.POSITIVE:
            with self.subTest(prompt=prompt):
                self.assertIsNotNone(hint_for(prompt))

    def test_unrelated_prompts_get_nothing(self) -> None:
        for prompt in self.NEGATIVE:
            with self.subTest(prompt=prompt):
                self.assertIsNone(hint_for(prompt))

    def test_hint_is_short_and_points_to_real_files(self) -> None:
        hint = hint_for("건물 외관 렌더링을 석양으로 바꿔줘")
        self.assertIsNotNone(hint)
        self.assertLess(len(hint), 900)
        self.assertEqual(len(hint.strip().splitlines()), 1 + hint.count("\n"))
        for name in ("render_guard.py", "comfy_connector.py"):
            self.assertIn(name, hint)
        scripts = re.search(r"([A-Za-z]:[\\/][^\s\"'`]*scripts)", hint)
        self.assertIsNotNone(scripts, hint)
        self.assertTrue(Path(scripts.group(1)).is_dir())
        self.assertIn("다른", hint)  # defers to the user's own instructions

    def test_only_the_first_3000_characters_are_scanned(self) -> None:
        filler = "가나다라 " * 800
        self.assertIsNone(hint_for(filler + " 건물 외관 렌더링 이미지"))
        self.assertIsNotNone(hint_for("건물 외관 렌더링 이미지 " + filler))

    def test_silent_inside_the_plugin_folder_itself(self) -> None:
        self.assertIsNone(hint_for("건물 외관 렌더링을 석양으로 바꿔줘", cwd=str(ROOT)))
        self.assertIsNone(hint_for("건물 외관 렌더링을 석양으로 바꿔줘", cwd=str(ROOT / "scripts")))

    @unittest.skipUnless(os.name == "nt", "only Windows treats upper and lower case folder names as the same folder")
    def test_silent_inside_the_plugin_folder_whatever_the_letter_case(self) -> None:
        """Found by the independent Codex review: an upper-case spelling of the same Windows folder was not recognised."""
        sentence = "건물 외관 렌더링을 석양으로 바꿔줘"
        for cwd in (str(ROOT).upper(), str(ROOT).lower(), str(ROOT / "scripts").upper(),
                    str(ROOT / "folder-that-does-not-exist-yet").upper()):
            with self.subTest(cwd=cwd):
                self.assertIsNone(hint_for(sentence, cwd=cwd))

    def test_folders_next_to_or_above_the_plugin_folder_still_get_the_hint(self) -> None:
        """The silent rule must not spill over: a look-alike sibling name and the parent folder are ordinary folders."""
        sentence = "건물 외관 렌더링을 석양으로 바꿔줘"
        for cwd in (str(ROOT) + "-copy", str(ROOT) + "2", str(ROOT.parent), str(ROOT.parent / "other-project")):
            with self.subTest(cwd=cwd):
                self.assertIsNotNone(hint_for(sentence, cwd=cwd))

    @unittest.skipUnless(os.name == "nt", "case-sensitive folders are checked with a Windows file-system feature")
    def test_folder_that_differs_only_by_case_is_another_folder_where_the_file_system_says_so(self) -> None:
        """Second Codex review: folding every path to lower case merged two separate folders on a case-sensitive directory."""
        sentence = "건물 외관 렌더링을 석양으로 바꿔줘"
        with tempfile.TemporaryDirectory() as base:
            enabled = subprocess.run(["fsutil", "file", "setCaseSensitiveInfo", base, "enable"],
                                     capture_output=True, check=False)
            if enabled.returncode != 0:
                self.skipTest("this PC cannot make a case-sensitive folder")
            plugin = Path(base) / "plug"
            (plugin / "hooks").mkdir(parents=True)
            (Path(base) / "PLUG").mkdir()
            copied = plugin / "hooks" / "renderboss-hint.mjs"
            shutil.copy(HOOK, copied)

            def prints_hint(cwd: Path) -> bool:
                done = subprocess.run([NODE, str(copied)], input=prompt_event(sentence, str(cwd)).encode("utf-8"),
                                      capture_output=True, timeout=10, check=False)
                self.assertEqual(done.returncode, 0, done.stderr)
                return bool(done.stdout.strip())

            self.assertFalse(prints_hint(plugin))               # the plugin folder itself stays silent
            self.assertTrue(prints_hint(Path(base) / "PLUG"))   # a separate folder is an ordinary folder


@unittest.skipUnless(NODE, "node is required for hook tests")
class NeverBreaksTests(unittest.TestCase):
    def assert_silent_success(self, stdin: bytes | str) -> None:
        done = run_hook(stdin)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.strip(), b"")
        self.assertEqual(done.stderr, b"")

    def test_bad_inputs_are_ignored_quietly(self) -> None:
        cases = (b"", "not json at all", "{", "[]", "null", "42", json.dumps({}),
                 json.dumps({"prompt": None}), json.dumps({"prompt": 42}),
                 json.dumps({"prompt": ["건물", "렌더링"]}), json.dumps({"prompt": {"a": 1}}),
                 b"\xff\xfe\x00\x00 broken bytes", b'{"prompt": "\xff\xff"}')
        for stdin in cases:
            with self.subTest(stdin=stdin[:30]):
                self.assert_silent_success(stdin)

    def test_huge_input_is_handled_fast(self) -> None:
        started = time.monotonic()
        self.assert_silent_success(prompt_event("가나다 " * 2_000_000))
        self.assertLess(time.monotonic() - started, 5)

    def test_normal_run_is_fast(self) -> None:
        started = time.monotonic()
        run_hook(prompt_event("건물 외관 렌더링 이미지"))
        self.assertLess(time.monotonic() - started, 2)

    def test_closed_stdin_does_not_hang(self) -> None:
        done = subprocess.run([NODE, str(HOOK)], stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=10, check=False)
        self.assertEqual(done.returncode, 0)


class StaticSafetyTests(unittest.TestCase):
    def test_hooks_json_only_registers_a_short_user_prompt_hook(self) -> None:
        config = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
        self.assertEqual(list(config["hooks"]), ["UserPromptSubmit"])
        entries = [hook for group in config["hooks"]["UserPromptSubmit"] for hook in group["hooks"]]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["type"], "command")
        self.assertIn("renderboss-hint.mjs", entries[0]["command"])
        self.assertIn("${CLAUDE_PLUGIN_ROOT}", entries[0]["command"])
        self.assertLessEqual(entries[0]["timeout"], 5)

    def test_hook_source_has_no_side_effects(self) -> None:
        source = HOOK.read_text(encoding="utf-8")
        for forbidden in ("writeFile", "appendFile", "createWriteStream", "child_process", "spawn", "exec(",
                          "fetch(", "node:http", "node:https", "node:net", "unlink", "rmSync", "process.env"):
            self.assertNotIn(forbidden, source)
        self.assertNotIn("decision", source)  # a hint hook must never block (no "block"/"decision")
        self.assertNotRegex(source, r"exit\(\s*[1-9]")


if __name__ == "__main__":
    unittest.main()
