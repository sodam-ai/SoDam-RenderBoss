"""Antigravity PreInvocation 훅(renderboss-hint-agy.mjs) 단위 시험."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_ISOLATE = Path(__file__).resolve().parents[2] / "tests" / "edition_isolation.py"
exec(compile(_ISOLATE.read_bytes(), str(_ISOLATE), "exec"))  # noqa: S102 (our own file)

AGY_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ROOT = AGY_ROOT / "plugins" / "sodam-renderboss"
HOOK_SCRIPT = PLUGIN_ROOT / "hooks" / "renderboss-hint-agy.mjs"


def run_hook(payload: str, cwd: Path | None = None, script: Path = HOOK_SCRIPT) -> tuple[int, str, str]:
    """node로 훅 스크립트를 실행하고 (종료코드, stdout, stderr)를 반환합니다."""
    proc = subprocess.run(
        ["node", str(script)],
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

    def test_a_shimmering_building_video_reaches_the_video_skill(self) -> None:
        """RB-HINT-VIDEO: the sentence that did not reach the video skill in an installed edition."""
        sentence = ("이 폴더의 cut1.mp4 는 건물 영상인데 벽돌 무늬가 지글거려. 카메라는 멈춘 장면이고 원본 사진은 photo.png 야. "
                    "떨림 점검하고 정지 사진으로 고쳐줘.")
        with tempfile.TemporaryDirectory() as tmp:
            event = {"hookEventName": "PreInvocation", "invocationNum": 0, "lastUserInput": sentence, "cwd": tmp}
            code, stdout, stderr = run_hook(json.dumps(event))
            self.assertEqual(code, 0, stderr)
            steps = json.loads(stdout)["injectSteps"]
            self.assertEqual(len(steps), 1)
            msg = steps[0]["systemMessage"]["systemMessage"]
            skill = (PLUGIN_ROOT / "skills" / "renderboss-video" / "SKILL.md").resolve()
            self.assertIn(f'"{skill}"', msg)
            self.assertTrue(skill.is_file())
            self.assertNotIn("render_guard.py", msg)
            for phrase in ("사용자에게 한 번 확인", "동의한 뒤에만", "덮어쓰지", "실행 승인이 아니므로",
                           "기존 건축 영상의 떨림·지글거림·깜빡임을 점검·고치려는 요청일 때만",
                           "사용자가 새 영상을 만들려 하거나 점검·고침을 원하지 않으면 이 안내는 무시하고 사용자 말을 따르세요."):
                self.assertIn(phrase, msg)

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


class QuietOnUnrelatedWorkTests(unittest.TestCase):
    """AGY-GLOBAL: a global install runs the hook in every folder, so unrelated requests must stay silent."""

    def output_for(self, prompt: str, folder: str) -> dict:
        event = {"hookEventName": "PreInvocation", "invocationNum": 0, "lastUserInput": prompt, "cwd": folder}
        code, stdout, stderr = run_hook(json.dumps(event))
        self.assertEqual(code, 0, stderr)
        return json.loads(stdout)

    def test_it_architecture_and_constructive_wording_stay_silent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for prompt in (
                "Draw a software architecture diagram image",
                "Design a microservice architecture picture",
                "마음의 건설적인 피드백 사진첩 정리",
                "Render network and security architecture as an image.",
                "Draw a picture of the architecture of our software",
                "Create an image of our software's architecture",
                "Design the architecture of our database, include a picture",
                "Draw an architecture diagram image of our React app",
                "우리 소프트웨어의 아키텍처 그림 그려줘",
                # RB-LIVE-0150: video work, CAD and 3D tools, and photos that are not about buildings.
                "거실 영상을 실제 사진처럼 만들어줘",
                "외관은 진짜 찍은 것처럼, 영상도 편집해줘",
                "로비 사진으로 영상 만들어줘",
                "나중에 영상에 넣을 건데 건물 사진으로 영상을 만들어줘",
                "거실 도면을 실사로 바꿔줘",
                "블렌더에서 거실을 실사처럼 렌더하는 법 알려줘",
                "make a video of the living room look photorealistic",
                "카페 음식 사진 진짜 찍은 것처럼 보정해줘",
                "거실에서 찍은 강아지 사진을 실제 사진처럼 선명하게 해줘",
                "사무실에서 찍은 인물 사진 피부 보정해서 실사처럼",
                "a photorealistic portrait photo taken in my office",
                "거실 책상 정리하는 방법 알려줘",
                "회의실 재고 실사 결과를 표로 정리해줘",
                "sales.csv 매출 합계랑 평균 알려 줘.",
                "강아지를 실사처럼 그려줘",
                "건물 외관 사진으로 영상에 넣을 자막 문구만 써줘",
                "나중에 영상에 넣을 건물 외관 이미지로 10초짜리 쇼츠를 편집해줘",
                "건물 외관 실사 이미지로 나중에 영상에 넣을 자막 문구만 써줘",
                "거실 실사 사진을 영상에 넣을 릴스로 편집해줘",
                "make the lobby photorealistic and add captions, we will use it in a video later",
                "나중에 영상에 쓸 건축 투시도 이미지 만들어줘",
            ):
                with self.subTest(prompt=prompt):
                    self.assertEqual(self.output_for(prompt, tmp), {})

    def test_building_requests_still_get_the_hint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for prompt in (
                "Render an exterior image of a modern house, architecture",
                "아파트 투시도 그려줘",
                "건설 현장 사진을 합성해줘",
                "카페 인테리어 이미지 만들어줘",
                "Generate a photo of the historic Cloud Architecture Center.",
                # RB-AGY-GLOBAL-4: a missed building request is worse than a hint on an IT one.
                "Create an image of the architecture of the timber system in the new museum.",
                "Create an image of the architecture of our timber system in the new museum.",
                "Create an image of the architecture of our timber system.",
                "Draw a picture of the architecture of our system in the new museum",
                "Render an image of our timber system's architecture in the new museum",
                "Draw a picture of the architecture of our system, in the new museum",
                "새 박물관 목구조 시스템의 architecture 이미지",
                "Make an architecture picture of my web app for the slides",
                "우리 앱의 architecture 그림 그려줘",
                "소프트웨어의 architecture 이미지",
                "Render a photo of the architecture of the computer and engineering building",
                "Make an image of the architecture of the security and visitor center",
                "Render the architecture of the museum as an image",
                "Draw a picture of the architecture of our data center",
                "Render a photo of the architecture of the app store building",
                "Make an image of the architecture of the system headquarters",
                "Draw the architecture of the library with a solar system model, as a picture",
                "Show the architecture of the Cloud Architecture Center in a photo",
                "Picture the architecture of our app company's new office",
                "앱 화면에 넣을 건축 투시도 이미지",
                # RB-LIVE-0150: everyday wording, and a picture that goes into a video later.
                "이 폴더의 거실.png 를 실제 사진처럼 바꾸고 싶어. 늦은 오후 분위기인데 빛은 중립광으로 해 줘. 아직 그림은 만들지 말고 만들기 직전까지만 준비해 줘.",
                "건물앞.png 는 사람들이 크게 나오는 외관이고 로비.png 는 실내야. 둘 다 진짜 찍은 것처럼 만들어서 나중에 영상에 넣을 건데, 외관은 35mm 렌즈 느낌이고 사람 나오는 그 컷이 제일 중요해. 아직 그림은 만들지 말고 만들기 직전까지, 영상 넣기 전에 챙길 것도 같이 준비해 줘.",
                "침실.png 실사화 해줘",
                "주방을 진짜 찍은 것처럼 만들어줘",
                "make my living room photorealistic",
                "영상용 실사 이미지로 거실을 만들어줘",
                "영상에 쓸 건물 외관 실사 사진 만들어줘",
                "turn lobby.png into a photorealistic shot, we will use it in a video later",
            ):
                with self.subTest(prompt=prompt):
                    self.assertIn("injectSteps", self.output_for(prompt, tmp))


class GlobalAndProjectInstallTests(unittest.TestCase):
    """AGY-GLOBAL: the global hook speaks by its own judgment, whatever the workspace holds.

    Files cannot show whether the host really runs a workspace hook, so the global copy never steps aside for one.
    With both installs two hints are a known limit.
    """

    PROMPT = "이 건물 외관 사진 노을 조명으로 바꿔줘"

    def setUp(self) -> None:
        base = tempfile.TemporaryDirectory()
        self.addCleanup(base.cleanup)
        self.base = Path(os.path.realpath(base.name))
        self.global_root = self.base / "home" / ".gemini" / "config" / "plugins" / "sodam-renderboss"
        shutil.copytree(PLUGIN_ROOT, self.global_root, ignore=shutil.ignore_patterns("__pycache__"))
        self.project = self.base / "project"
        self.project.mkdir()
        self.project_root = self.project / ".agents" / "plugins" / "sodam-renderboss"

    def install_project(self) -> None:
        done = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(AGY_ROOT / "install.py"), "--project", str(self.project)],
            capture_output=True, check=False,
        )
        self.assertEqual(done.returncode, 0, done.stderr)

    def hint(self, root: Path, folder: Path, **extra: object) -> str | None:
        event = {"invocationNum": 0, "lastUserInput": self.PROMPT, "cwd": str(folder), **extra}
        code, stdout, stderr = run_hook(json.dumps(event), cwd=root, script=root / "hooks" / HOOK_SCRIPT.name)
        self.assertEqual(code, 0, stderr)
        parsed = json.loads(stdout)
        return parsed["injectSteps"][0]["systemMessage"]["systemMessage"] if parsed else None

    def test_global_only_gives_the_hint_from_an_empty_folder_with_files_that_exist(self) -> None:
        hint = self.hint(self.global_root, self.project)
        self.assertIsNotNone(hint)
        for relative in ("skills/renderboss/SKILL.md", "scripts/render_guard.py", "scripts/agy_ratio.py"):
            path = self.global_root / relative
            self.assertIn(f'"{path}"', hint)
            self.assertTrue(path.is_file(), relative)

    def test_with_both_installs_each_copy_speaks(self) -> None:
        self.install_project()
        self.assertIn(str(self.global_root), self.hint(self.global_root, self.project))
        self.assertIn(str(self.project_root), self.hint(self.project_root, self.project))

    def test_workspace_paths_are_used_when_cwd_is_missing(self) -> None:
        self.install_project()
        event = {"invocationNum": 0, "lastUserInput": self.PROMPT, "workspacePaths": [str(self.project)]}
        code, stdout, stderr = run_hook(
            json.dumps(event), cwd=self.global_root, script=self.global_root / "hooks" / HOOK_SCRIPT.name
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn("injectSteps", json.loads(stdout))

    def test_global_still_speaks_in_other_folders(self) -> None:
        self.install_project()
        below = self.project / "sub"
        below.mkdir()
        other = self.base / "other"
        other.mkdir()
        for folder in (other, below, self.base):
            with self.subTest(folder=folder.name):
                self.assertIsNotNone(self.hint(self.global_root, folder))

    def test_global_speaks_whatever_state_the_project_copy_is_in(self) -> None:
        ours = json.loads((PLUGIN_ROOT / "hooks.json").read_text(encoding="utf-8"))
        manifest = json.loads((PLUGIN_ROOT / "plugin.json").read_text(encoding="utf-8"))
        switched_off = {"sodam-renderboss": {"enabled": False, **ours["sodam-renderboss"]}}
        script, core = "hooks/renderboss-hint-agy.mjs", "hooks/renderboss-hint-core.mjs"
        other_code = (PLUGIN_ROOT / core).read_text(encoding="utf-8") + "// another version\n"
        unchanged = object()
        cases = {
            "as installed": ("hooks.json", unchanged),
            "hook switched off": ("hooks.json", json.dumps(switched_off)),
            "empty hooks.json": ("hooks.json", ""),
            "broken hooks.json": ("hooks.json", '{"sodam-renderboss": '),
            "nothing registered": ("hooks.json", "{}"),
            "no hooks.json": ("hooks.json", None),
            "plugin switched off": ("plugin.json", json.dumps({**manifest, "disabled": True})),
            "no plugin manifest": ("plugin.json", None),
            "no hook script": (script, None),
            "empty hook script": (script, ""),
            "no judgment code": (core, None),
            "different judgment code": (core, other_code),
        }
        for label, (relative, content) in cases.items():
            with self.subTest(label):
                shutil.rmtree(self.project_root, ignore_errors=True)
                self.install_project()
                target = self.project_root / relative
                if content is None:
                    target.unlink()
                elif content is not unchanged:
                    target.write_text(content, encoding="utf-8", newline="\n")
                self.assertIsNotNone(self.hint(self.global_root, self.project))

    def test_a_project_hooks_folder_that_links_to_the_global_one_does_not_silence_it(self) -> None:
        # Node runs a linked script from its real place, so the project hook would act as the global copy does.
        self.install_project()
        linked = self.project_root / "hooks"
        shutil.rmtree(linked)
        if os.name == "nt":
            import _winapi

            _winapi.CreateJunction(str(self.global_root / "hooks"), str(linked))
        else:
            os.symlink(self.global_root / "hooks", linked, target_is_directory=True)
        self.addCleanup(os.rmdir if os.name == "nt" else os.unlink, linked)
        self.assertIsNotNone(self.hint(self.global_root, self.project))
        self.assertIsNotNone(self.hint(self.project_root, self.project))

    def test_a_project_folder_that_links_to_the_global_copy_does_not_silence_it(self) -> None:
        self.project_root.parent.mkdir(parents=True)
        if os.name == "nt":
            import _winapi

            _winapi.CreateJunction(str(self.global_root), str(self.project_root))
        else:
            os.symlink(self.global_root, self.project_root, target_is_directory=True)
        self.addCleanup(os.rmdir if os.name == "nt" else os.unlink, self.project_root)
        self.assertIsNotNone(self.hint(self.project_root, self.project))
        self.assertIsNotNone(self.hint(self.global_root, self.project))


if __name__ == "__main__":
    unittest.main()
