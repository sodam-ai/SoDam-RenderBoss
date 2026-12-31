"""Tests for the Codex hint hook: it may only add one hint line, must never fail or block, and must not misfire."""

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

_ISOLATE = Path(__file__).resolve().parents[2] / "tests" / "edition_isolation.py"
exec(compile(_ISOLATE.read_bytes(), str(_ISOLATE), "exec"))  # noqa: S102 (our own file)

ROOT = Path(__file__).resolve().parents[1]
HOOKS = ROOT / "hooks"
ENTRY = HOOKS / "renderboss-hint-codex.mjs"
CORE = HOOKS / "renderboss-hint-core.mjs"
HOOKS_JSON = HOOKS / "hooks.json"
NODE = shutil.which("node")
SENTENCE = "건물 외관 렌더링을 석양으로 바꿔줘"
# RB-HINT-VIDEO: the sentence that did not reach the video skill in an installed 0.18.0.
VIDEO_SENTENCE = ("이 폴더의 cut1.mp4 는 건물 영상인데 벽돌 무늬가 지글거려. 카메라는 멈춘 장면이고 원본 사진은 photo.png 야. "
                  "떨림 점검하고 정지 사진으로 고쳐줘.")


def run_hook(stdin: bytes | str, timeout: float = 10) -> subprocess.CompletedProcess[bytes]:
    data = stdin.encode("utf-8") if isinstance(stdin, str) else stdin
    return subprocess.run([NODE, str(ENTRY)], input=data, capture_output=True, timeout=timeout, check=False)


def prompt_event(prompt: object, cwd: str | None = None, **extra: object) -> str:
    event: dict[str, object] = {"hook_event_name": "UserPromptSubmit", "prompt": prompt,
                                "cwd": cwd or tempfile.gettempdir()}
    event.update(extra)
    return json.dumps(event)


def parse_hint(done: subprocess.CompletedProcess[bytes]) -> str | None:
    assert done.returncode == 0, done.stderr
    assert done.stderr == b"", done.stderr
    if not done.stdout.strip():
        return None
    payload = json.loads(done.stdout.decode("utf-8"))
    assert payload["continue"] is True
    assert payload["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
    assert set(payload) == {"continue", "hookSpecificOutput"}  # never a block or decision
    return payload["hookSpecificOutput"]["additionalContext"]


def hint_for(prompt: object, cwd: str | None = None, **extra: object) -> str | None:
    return parse_hint(run_hook(prompt_event(prompt, cwd, **extra)))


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
        # AGY-GLOBAL controls: building requests next to the IT and "constructive" wording below still get the hint.
        "Render an architecture image of a data center",
        "landscape architecture picture of a park pavilion",
        "software company building exterior render",
        "건설 현장 사진을 합성해줘",
        "건설적인 의견을 반영해서 건축 투시도 그려줘",
        # RB-AGY-GLOBAL-1: an IT word inside a building's name stays building work.
        "Generate a photo of the historic Cloud Architecture Center.",
        # AGY-GLOBAL compatibility round 2: building work worded like the IT shapes below.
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
        # AGY-GLOBAL: a global install sees every folder. IT "architecture" and "건설적" are not building work.
        "Draw a software architecture diagram image",
        "Design a microservice architecture picture",
        "마음의 건설적인 피드백 사진첩 정리",
        "sketch our micro-services architecture as an image",
        "cloud architecture picture for the slides",
        "System Architecture image of the app",
        "database architecture 그림 그려줘",
        "portrait photo of a software architect",
        "AI system architecture 그림 설명해줘",
        "건설적으로 그림 평가해줘",
        "Render network and security architecture as an image.",
        "application architecture building blocks image",
        # AGY-GLOBAL compatibility round 2: "architecture of our <IT>" and "<IT>'s architecture".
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
    )

    def test_expected_prompts_get_a_hint(self) -> None:
        for prompt in self.POSITIVE:
            with self.subTest(prompt=prompt):
                self.assertIsNotNone(hint_for(prompt))

    def test_unrelated_prompts_get_nothing(self) -> None:
        for prompt in self.NEGATIVE:
            with self.subTest(prompt=prompt):
                self.assertIsNone(hint_for(prompt))

    def test_only_the_first_3000_characters_are_scanned(self) -> None:
        filler = "가나다라 " * 800
        self.assertIsNone(hint_for(filler + " 건물 외관 렌더링 이미지"))
        self.assertIsNotNone(hint_for("건물 외관 렌더링 이미지 " + filler))

    def test_event_name_and_prompt_field_variants(self) -> None:
        """Only a UserPromptSubmit event (or one with no name) may produce a hint; other field spellings are accepted."""
        for other in ("SessionStart", "PostToolUse", "Stop"):
            with self.subTest(event=other):
                self.assertIsNone(hint_for(SENTENCE, hook_event_name=other))
        no_name = json.dumps({"prompt": SENTENCE, "cwd": tempfile.gettempdir()})
        self.assertIsNotNone(parse_hint(run_hook(no_name)))
        for key in ("user_prompt", "userPrompt"):
            with self.subTest(key=key):
                event = json.dumps({"hook_event_name": "UserPromptSubmit", key: SENTENCE, "cwd": tempfile.gettempdir()})
                self.assertIsNotNone(parse_hint(run_hook(event)))


@unittest.skipUnless(NODE, "node is required for hook tests")
class HintContentTests(unittest.TestCase):
    def test_hint_is_one_short_line_and_points_to_real_files(self) -> None:
        hint = hint_for(SENTENCE)
        self.assertIsNotNone(hint)
        self.assertLess(len(hint), 1300)
        self.assertNotIn("\n", hint)
        skill = re.search(r'"([^"]*SKILL\.md)"', hint)
        self.assertIsNotNone(skill, hint)
        self.assertTrue(Path(skill.group(1)).is_file())
        script = re.search(r'python "([^"]*render_guard\.py)"', hint)
        self.assertIsNotNone(script, hint)
        self.assertTrue(Path(script.group(1)).is_file())
        self.assertIn("다른", hint)  # defers to the user's own instructions

    def test_hint_reaches_the_skill_even_when_it_is_hidden_from_the_list(self) -> None:
        hint = hint_for(SENTENCE)
        self.assertIsNotNone(hint)
        self.assertIn("스킬 목록에 보이지 않아도", hint)
        self.assertLess(hint.index("SKILL.md"), hint.index("--prepare"))

    def test_hint_carries_the_safety_order(self) -> None:
        """The hint is an instruction too: a session may act on it alone, so it must carry the skill's safety order
        (prepare, ask once, never overwrite the original, review apart from the maker)."""
        hint = hint_for(SENTENCE)
        self.assertIsNotNone(hint)
        for phrase in ("--prepare", "사용자에게 한 번 확인", "동의한 뒤에만", "덮어쓰지", "--finalize", "분리해"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, hint)
        self.assertLess(hint.index("--prepare"), hint.index("사용자에게 한 번 확인"))
        self.assertLess(hint.index("사용자에게 한 번 확인"), hint.index("--finalize"))
        self.assertIn("지명한 것은 실행 승인이 아니므로", hint)

    def test_installed_copy_points_to_its_own_files(self) -> None:
        """The copy GitHub installs from (plugins/...) is what Codex really runs: its hint must name files inside it."""
        plugin = ROOT / "plugins" / "architectural-render-guard"
        done = subprocess.run([NODE, str(plugin / "hooks" / "renderboss-hint-codex.mjs")],
                              input=prompt_event(SENTENCE).encode("utf-8"), capture_output=True, timeout=15, check=False)
        hint = parse_hint(done)
        self.assertIsNotNone(hint)
        skill = re.search(r'"([^"]*SKILL\.md)"', hint)
        script = re.search(r'python "([^"]*render_guard\.py)"', hint)
        self.assertIsNotNone(skill, hint)
        self.assertIsNotNone(script, hint)
        for found in (skill.group(1), script.group(1)):
            with self.subTest(path=found):
                self.assertTrue(Path(found).is_file())
                self.assertTrue(Path(found).resolve().is_relative_to(plugin.resolve()))

    def test_codex_edition_does_not_mention_other_generators(self) -> None:
        hint = hint_for(SENTENCE)
        self.assertIsNotNone(hint)
        self.assertIn("image_gen", hint)
        for word in ("ComfyUI", "Antigravity", "Gemini", "API 키"):
            with self.subTest(word=word):
                self.assertNotIn(word, hint)


@unittest.skipUnless(NODE, "node is required for hook tests")
class VideoShimmerHintTests(unittest.TestCase):
    def test_a_shimmering_building_video_reaches_the_video_skill(self) -> None:
        for plugin in (ROOT, ROOT / "plugins" / "architectural-render-guard"):
            with self.subTest(plugin=plugin.name):
                done = subprocess.run([NODE, str(plugin / "hooks" / "renderboss-hint-codex.mjs")],
                                      input=prompt_event(VIDEO_SENTENCE).encode("utf-8"), capture_output=True,
                                      timeout=15, check=False)
                hint = parse_hint(done)
                self.assertIsNotNone(hint)
                skill = re.search(r'"([^"]*SKILL\.md)"', hint)
                self.assertIsNotNone(skill, hint)
                self.assertEqual(Path(skill.group(1)).resolve(),
                                 (plugin / "skills" / "renderboss-video" / "SKILL.md").resolve())
                self.assertTrue(Path(skill.group(1)).is_file())
                self.assertNotIn("image_gen", hint)
                self.assertNotIn("\n", hint)
                self.assertLess(len(hint), 1300)
                for phrase in ("사용자에게 한 번 확인", "동의한 뒤에만", "덮어쓰지", "실행 승인이 아니므로",
                               "기존 건축 영상의 떨림·지글거림·깜빡임을 점검·고치려는 요청일 때만",
                               "사용자가 새 영상을 만들려 하거나 점검·고침을 원하지 않으면 이 안내는 무시하고 사용자 말을 따르세요."):
                    self.assertIn(phrase, hint)

    def test_other_video_work_stays_silent(self) -> None:
        for prompt in ("건물 영상 새로 생성해줘", "건축 영상에 자막 넣어줘", "가족 영상이 깜빡여", "React 화면이 깜빡이는 버그 고쳐줘",
                       "건물 외벽 벽돌이 지글거리는 새 AI 영상 만들어줘.",
                       "Create a new AI video of a brick building with a shimmer effect.",
                       "벽돌 무늬가 지글거리는 건물 영상인데 이번에는 자막만 추가해줘.",
                       "건물 사진 한 장으로 만든 정지 컷 영상에 자막만 넣어줘.",
                       "Just add subtitles to this static shot of a building that was made from one photo.",
                       "건물 창살이 깜빡이는 새 영상 만들어서 teaser.mp4로 저장해줘."):
            with self.subTest(prompt=prompt):
                self.assertIsNone(hint_for(prompt))


@unittest.skipUnless(NODE, "node is required for hook tests")
class FolderRuleTests(unittest.TestCase):
    def test_silent_inside_the_plugin_folder_itself(self) -> None:
        self.assertIsNone(hint_for(SENTENCE, cwd=str(ROOT)))
        self.assertIsNone(hint_for(SENTENCE, cwd=str(ROOT / "scripts")))

    @unittest.skipUnless(os.name == "nt", "only Windows treats upper and lower case folder names as the same folder")
    def test_silent_inside_the_plugin_folder_whatever_the_letter_case(self) -> None:
        for cwd in (str(ROOT).upper(), str(ROOT).lower(), str(ROOT / "scripts").upper()):
            with self.subTest(cwd=cwd):
                self.assertIsNone(hint_for(SENTENCE, cwd=cwd))

    def test_folders_next_to_or_above_the_plugin_folder_still_get_the_hint(self) -> None:
        for cwd in (str(ROOT) + "-copy", str(ROOT) + "2", str(ROOT.parent), str(ROOT.parent / "other-project")):
            with self.subTest(cwd=cwd):
                self.assertIsNotNone(hint_for(SENTENCE, cwd=cwd))

    def test_unrelated_prompts_never_ask_the_file_system_about_the_folder(self) -> None:
        """The real-path lookup must run after the keyword check, so a slow folder cannot delay ordinary prompts."""
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "lookups.txt"
            spy = Path(folder) / "spy.cjs"
            spy.write_text('const fs = require("node:fs");\nconst log = process.env.SPY_LOG;\n'
                           'fs.realpathSync.native = (path) => {\n'
                           '  fs.appendFileSync(log, String(path) + "\\n");\n'
                           '  throw new Error("spy");\n};\n', encoding="utf-8")

            def lookups(prompt: str) -> list[str]:
                log.write_text("", encoding="utf-8")
                done = subprocess.run([NODE, "--require", str(spy), str(ENTRY)], input=prompt_event(prompt).encode("utf-8"),
                                      env={**os.environ, "SPY_LOG": str(log)}, capture_output=True, timeout=15,
                                      check=False)
                self.assertEqual(done.returncode, 0, done.stderr)
                return log.read_text(encoding="utf-8").splitlines()

            self.assertEqual(lookups("파이썬 함수 하나 만들어줘"), [])
            self.assertEqual(lookups("이 건물 도면 DWG를 JSON으로 변환해줘"), [])
            self.assertGreater(len(lookups(SENTENCE)), 0)  # the spy really is hit when it matters

    def test_folder_check_never_guesses_about_letter_case_when_the_file_system_cannot_answer(self) -> None:
        script = """
import { isInsidePluginFolder as inside } from "__CORE_URL__";
const denied = () => { throw Object.assign(new Error("denied"), { code: "EACCES" }); };
const lower = (path) => path.toLowerCase();
const same = (path) => path;
console.log(JSON.stringify({
  deniedSameSpelling: inside("/a/plug", "/a/plug", denied),
  deniedInside: inside("/a/plug/sub", "/a/plug", denied),
  deniedOnlyCaseDiffers: inside("/a/PLUG", "/a/plug", denied),
  deniedLookalikeSibling: inside("/a/plug2", "/a/plug", denied),
  insensitiveFileSystem: inside("/a/PLUG/sub", "/a/plug", lower),
  sensitiveFileSystem: inside("/a/PLUG", "/a/plug", same),
}));
""".replace("__CORE_URL__", CORE.as_uri())
        done = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, timeout=15, check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout.decode("utf-8")),
                         {"deniedSameSpelling": True, "deniedInside": True, "deniedOnlyCaseDiffers": False,
                          "deniedLookalikeSibling": False, "insensitiveFileSystem": True,
                          "sensitiveFileSystem": False})


@unittest.skipUnless(NODE, "node is required for hook tests")
class NeverBreaksTests(unittest.TestCase):
    def test_exit_code_stays_zero_when_the_host_stops_reading_the_output(self) -> None:
        process = subprocess.Popen([NODE, str(ENTRY)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE)
        process.stdout.close()
        process.stdin.write(prompt_event(SENTENCE).encode("utf-8"))
        process.stdin.close()
        exit_code = process.wait(timeout=10)
        errors = process.stderr.read()
        process.stderr.close()
        self.assertEqual(exit_code, 0, errors)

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
        done = subprocess.run([NODE, str(ENTRY)], stdin=subprocess.DEVNULL, capture_output=True, timeout=10, check=False)
        self.assertEqual(done.returncode, 0)


@unittest.skipUnless(NODE, "node is required for hook tests")
class CodexLaunchTests(unittest.TestCase):
    """The commands in hooks.json must really work the way Codex starts them."""

    def entries(self) -> list[dict[str, object]]:
        config = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
        return [hook for group in config["hooks"]["UserPromptSubmit"] for hook in group["hooks"]]

    def test_windows_command_runs_through_plugin_root(self) -> None:
        command = str(self.entries()[0]["commandWindows"])
        match = re.fullmatch(r'node -e "(.*)"', command)
        self.assertIsNotNone(match, command)
        done = subprocess.run([NODE, "-e", match.group(1)], input=prompt_event(SENTENCE).encode("utf-8"),
                              env={**os.environ, "PLUGIN_ROOT": str(ROOT)}, capture_output=True, timeout=15, check=False)
        self.assertIsNotNone(parse_hint(done))

    def test_posix_command_runs_through_plugin_root(self) -> None:
        command = str(self.entries()[0]["command"])
        match = re.fullmatch(r'node "\$\{PLUGIN_ROOT\}/(hooks/[A-Za-z0-9._-]+\.mjs)"', command)
        self.assertIsNotNone(match, command)
        done = subprocess.run([NODE, str(ROOT / match.group(1))], input=prompt_event(SENTENCE).encode("utf-8"),
                              capture_output=True, timeout=15, check=False)
        self.assertIsNotNone(parse_hint(done))


class StaticSafetyTests(unittest.TestCase):
    def test_hooks_json_only_registers_a_short_user_prompt_hook(self) -> None:
        config = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
        self.assertEqual(list(config), ["hooks"])
        self.assertEqual(list(config["hooks"]), ["UserPromptSubmit"])
        entries = [hook for group in config["hooks"]["UserPromptSubmit"] for hook in group["hooks"]]
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual(entry["type"], "command")
        self.assertLessEqual(entry["timeout"], 5)
        for key in ("command", "commandWindows"):
            with self.subTest(key=key):
                self.assertIn("renderboss-hint-codex.mjs", entry[key])
                self.assertIn("PLUGIN_ROOT", entry[key])
                self.assertNotRegex(entry[key], r"[A-Za-z]:[\\/]")  # no absolute paths: it must work after any install
        self.assertTrue((HOOKS / "renderboss-hint-codex.mjs").is_file())

    def test_hook_sources_have_no_side_effects(self) -> None:
        for path in (ENTRY, CORE):
            source = path.read_text(encoding="utf-8")
            for forbidden in ("writeFile", "appendFile", "createWriteStream", "child_process", "spawn", "exec(",
                              "fetch(", "node:http", "node:https", "node:net", "unlink", "rmSync", "process.env"):
                with self.subTest(file=path.name, forbidden=forbidden):
                    self.assertNotIn(forbidden, source)
            self.assertNotIn("decision", source)
            self.assertNotRegex(source, r"exit\(\s*[1-9]")

    def test_core_has_no_side_effects_when_imported(self) -> None:
        script = f'import "{CORE.as_uri()}"; console.log("imported");'
        done = subprocess.run([NODE, "--input-type=module", "-e", script], stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=15, check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.decode("utf-8").strip(), "imported")


if __name__ == "__main__":
    unittest.main()
