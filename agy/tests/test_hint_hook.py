"""Antigravity PreInvocation 훅(renderboss-hint-agy.mjs) 단위 시험."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

AGY_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ROOT = AGY_ROOT / "plugins" / "sodam-renderboss"
HOOK_SCRIPT = PLUGIN_ROOT / "hooks" / "renderboss-hint-agy.mjs"


def run_hook(payload: str, cwd: Path | None = None) -> tuple[int, str, str]:
    """node로 훅 스크립트를 실행하고 (종료코드, stdout, stderr)를 반환합니다."""
    proc = subprocess.run(
        ["node", str(HOOK_SCRIPT)],
        input=payload,
        text=True,
        encoding="utf-8",
        capture_output=True,
        cwd=str(cwd or PLUGIN_ROOT),
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


class HintHookTests(unittest.TestCase):
    def test_architectural_prompt_invocation_zero_returns_strict_hint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            event = {
                "hookEventName": "PreInvocation",
                "invocationNum": 0,
                "lastUserInput": "이 건물 외관 사진을 석양 조명으로 바꿔줘",
                "cwd": tmp,
                "workspacePaths": [tmp],
            }
            code, stdout, stderr = run_hook(json.dumps(event))
            self.assertEqual(code, 0, stderr)
            parsed = json.loads(stdout)
            self.assertEqual(set(parsed.keys()), {"injectSteps", "terminationBehavior"})
            self.assertEqual(parsed["terminationBehavior"], "")
            self.assertEqual(len(parsed["injectSteps"]), 1)
            msg = parsed["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn(str((PLUGIN_ROOT / "skills" / "renderboss" / "SKILL.md").resolve()), msg)
            self.assertIn(str((PLUGIN_ROOT / "scripts" / "render_guard.py").resolve()), msg)
            self.assertIn(str((PLUGIN_ROOT / "scripts" / "agy_ratio.py").resolve()), msg)

    def test_invocation_num_nonzero_returns_empty_object(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            event = {
                "hookEventName": "PreInvocation",
                "invocationNum": 1,
                "lastUserInput": "건물 외관 사진을 석양으로 바꿔줘",
                "cwd": tmp,
            }
            code, stdout, _ = run_hook(json.dumps(event))
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(stdout), {})

    def test_non_architectural_and_excluded_prompts_return_empty_object(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for prompt in (
                "파이썬 리스트 정렬 방법 알려줘",
                "건축 CAD 도면과 3D 블렌더 영상 만들어줘",
            ):
                with self.subTest(prompt=prompt):
                    event = {
                        "hookEventName": "PreInvocation",
                        "invocationNum": 0,
                        "lastUserInput": prompt,
                        "cwd": tmp,
                    }
                    code, stdout, _ = run_hook(json.dumps(event))
                    self.assertEqual(code, 0)
                    self.assertEqual(json.loads(stdout), {})

    def test_plan_prefix_with_architectural_prompt_triggers_hint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            event = {
                "hookEventName": "PreInvocation",
                "invocationNum": 0,
                "lastUserInput": "/plan 건물 외관 렌더링을 야경 조명으로 바꿔줘",
                "cwd": tmp,
            }
            code, stdout, _ = run_hook(json.dumps(event))
            self.assertEqual(code, 0)
            parsed = json.loads(stdout)
            self.assertEqual(set(parsed.keys()), {"injectSteps", "terminationBehavior"})
            self.assertIn("agy_ratio.py", parsed["injectSteps"][0]["systemMessage"]["systemMessage"])

    def test_invalid_json_or_non_object_returns_empty_object_and_exit_zero(self) -> None:
        for raw in ("{not valid json", "", "[]", "null", '"hello"'):
            with self.subTest(raw=raw):
                code, stdout, _ = run_hook(raw)
                self.assertEqual(code, 0)
                self.assertEqual(json.loads(stdout), {})

    def test_cwd_inside_plugin_folder_returns_empty_object(self) -> None:
        for inside in (PLUGIN_ROOT, PLUGIN_ROOT / "scripts"):
            with self.subTest(cwd=str(inside)):
                event = {
                    "hookEventName": "PreInvocation",
                    "invocationNum": 0,
                    "lastUserInput": "건물 외관 사진을 석양으로 바꿔줘",
                    "cwd": str(inside),
                }
                code, stdout, _ = run_hook(json.dumps(event))
                self.assertEqual(code, 0)
                self.assertEqual(json.loads(stdout), {})

    def test_missing_cwd_falls_back_to_workspace_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            event_outside = {
                "hookEventName": "PreInvocation",
                "invocationNum": 0,
                "lastUserInput": "건축 투시도 이미지를 만들어줘",
                "workspacePaths": [tmp],
            }
            code, stdout, _ = run_hook(json.dumps(event_outside))
            self.assertEqual(code, 0)
            parsed = json.loads(stdout)
            self.assertEqual(set(parsed.keys()), {"injectSteps", "terminationBehavior"})

            event_inside = {
                "hookEventName": "PreInvocation",
                "invocationNum": 0,
                "lastUserInput": "건축 투시도 이미지를 만들어줘",
                "workspacePaths": [str(PLUGIN_ROOT)],
            }
            code2, stdout2, _ = run_hook(json.dumps(event_inside))
            self.assertEqual(code2, 0)
            self.assertEqual(json.loads(stdout2), {})


if __name__ == "__main__":
    unittest.main()
