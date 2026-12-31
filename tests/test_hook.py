"""Tests for the keyword hook: it may only add one hint line, must never fail or block, and must not misfire."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from tests.video_hint_cases import (
    CONDITIONAL,
    PICTURE_ONLY,
    REPORTED,
    VIDEO_NEGATIVE,
    VIDEO_POSITIVE,
)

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
class FiveCopiesTests(unittest.TestCase):
    """RB-AGY-GLOBAL-1: every copy of the judgment answers the two reported requests the same way."""

    COPIES = (
        "hooks/renderboss-hint.mjs",
        "claude/plugins/sodam-renderboss/hooks/renderboss-hint.mjs",
        "codex/hooks/renderboss-hint-core.mjs",
        "codex/plugins/architectural-render-guard/hooks/renderboss-hint-core.mjs",
        "agy/plugins/sodam-renderboss/hooks/renderboss-hint-core.mjs",
    )
    CASES = (
        ("Generate a photo of the historic Cloud Architecture Center.", True),
        ("Render network and security architecture as an image.", False),
        ("Draw a picture of the architecture of our software", False),
        ("Create an image of our software's architecture", False),
        ("Design the architecture of our database, include a picture", False),
        ("Draw an architecture diagram image of our React app", False),
        ("Make an architecture picture of my web app for the slides", True),
        ("우리 앱의 architecture 그림 그려줘", True),
        ("소프트웨어의 architecture 이미지", True),
        ("우리 소프트웨어의 아키텍처 그림 그려줘", False),
        # RB-AGY-GLOBAL-4: a missed building request is worse than a hint on an IT one.
        ("Create an image of the architecture of the timber system in the new museum.", True),
        ("Create an image of the architecture of our timber system in the new museum.", True),
        ("Create an image of the architecture of our timber system.", True),
        ("Draw a picture of the architecture of our system in the new museum", True),
        ("Render an image of our timber system's architecture in the new museum", True),
        ("Draw a picture of the architecture of our system, in the new museum", True),
        ("새 박물관 목구조 시스템의 architecture 이미지", True),
        ("Render a photo of the architecture of the computer and engineering building", True),
        ("Make an image of the architecture of the security and visitor center", True),
        ("Render the architecture of the museum as an image", True),
        ("Draw a picture of the architecture of our data center", True),
        ("Render a photo of the architecture of the app store building", True),
        ("Make an image of the architecture of the system headquarters", True),
        ("Draw the architecture of the library with a solar system model, as a picture", True),
        ("Show the architecture of the Cloud Architecture Center in a photo", True),
        ("Picture the architecture of our app company's new office", True),
        ("앱 화면에 넣을 건축 투시도 이미지", True),
        # RB-LIVE-0150: everyday wording, and a picture that goes into a video later.
        ("이 폴더의 거실.png 를 실제 사진처럼 바꾸고 싶어. 늦은 오후 분위기인데 빛은 중립광으로 해 줘. 아직 그림은 만들지 말고 만들기 직전까지만 준비해 줘.", True),
        ("건물앞.png 는 사람들이 크게 나오는 외관이고 로비.png 는 실내야. 둘 다 진짜 찍은 것처럼 만들어서 나중에 영상에 넣을 건데, 외관은 35mm 렌즈 느낌이고 사람 나오는 그 컷이 제일 중요해. 아직 그림은 만들지 말고 만들기 직전까지, 영상 넣기 전에 챙길 것도 같이 준비해 줘.", True),
        ("침실.png 실사화 해줘", True),
        ("주방을 진짜 찍은 것처럼 만들어줘", True),
        ("make my living room photorealistic", True),
        ("영상용 실사 이미지로 거실을 만들어줘", True),
        ("영상에 쓸 건물 외관 실사 사진 만들어줘", True),
        ("turn lobby.png into a photorealistic shot, we will use it in a video later", True),
        ("거실 영상을 실제 사진처럼 만들어줘", False),
        ("외관은 진짜 찍은 것처럼, 영상도 편집해줘", False),
        ("로비 사진으로 영상 만들어줘", False),
        ("나중에 영상에 넣을 건데 건물 사진으로 영상을 만들어줘", False),
        ("거실 도면을 실사로 바꿔줘", False),
        ("블렌더에서 거실을 실사처럼 렌더하는 법 알려줘", False),
        ("make a video of the living room look photorealistic", False),
        ("카페 음식 사진 진짜 찍은 것처럼 보정해줘", False),
        ("거실에서 찍은 강아지 사진을 실제 사진처럼 선명하게 해줘", False),
        ("사무실에서 찍은 인물 사진 피부 보정해서 실사처럼", False),
        ("a photorealistic portrait photo taken in my office", False),
        ("거실 책상 정리하는 방법 알려줘", False),
        ("회의실 재고 실사 결과를 표로 정리해줘", False),
        ("sales.csv 매출 합계랑 평균 알려 줘.", False),
        ("강아지를 실사처럼 그려줘", False),
        ("건물 외관 사진으로 영상에 넣을 자막 문구만 써줘", False),
        ("나중에 영상에 넣을 건물 외관 이미지로 10초짜리 쇼츠를 편집해줘", False),
        ("건물 외관 실사 이미지로 나중에 영상에 넣을 자막 문구만 써줘", False),
        ("거실 실사 사진을 영상에 넣을 릴스로 편집해줘", False),
        ("make the lobby photorealistic and add captions, we will use it in a video later", False),
        ("나중에 영상에 쓸 건축 투시도 이미지 만들어줘", False),
        ("거실 사진을 실물처럼 바꿔줘", True),
        ("make this house look realistic", True),
        ("in-house tool to build photorealistic avatars", False),
        ("주방 용품 재고 실사 일정 알려줘", False),
        ("영상에 넣을 음악 골라줘", False),
    )

    def test_every_copy_answers_the_reported_requests(self) -> None:
        script = (
            "const [urls, prompts] = JSON.parse(process.argv[1]);"
            "const out = [];"
            "for (const url of urls) { const m = await import(url);"
            "out.push(prompts.map((p) => m.looksLikeArchitecturalImageWork(p))); }"
            "process.stdout.write(JSON.stringify(out));"
        )
        payload = json.dumps([[(ROOT / copy).as_uri() for copy in self.COPIES], [prompt for prompt, _ in self.CASES]])
        done = subprocess.run(
            [NODE, "--input-type=module", "-e", script, payload], capture_output=True, timeout=30, check=False
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        for copy, answers in zip(self.COPIES, json.loads(done.stdout)):
            with self.subTest(copy=copy):
                self.assertEqual(answers, [wanted for _, wanted in self.CASES])


# The video hint states itself when it applies: the hook picks the topic, its reader judges the intent.
VIDEO_CONDITION = (
    "기존 건축 영상의 떨림·지글거림·깜빡임을 점검·고치려는 요청일 때만",
    "사용자가 새 영상을 만들려 하거나 점검·고침을 원하지 않으면 이 안내는 무시하고 사용자 말을 따르세요.",
)


@unittest.skipUnless(NODE, "node is required for hook tests")
class VideoShimmerTests(unittest.TestCase):
    """RB-HINT-VIDEO: a plain request about a shimmering building video must reach the renderboss-video skill."""

    def test_every_copy_tells_video_shimmer_requests_apart(self) -> None:
        prompts = VIDEO_POSITIVE + VIDEO_NEGATIVE + CONDITIONAL
        script = (
            "const [urls, prompts] = JSON.parse(process.argv[1]);"
            "const out = [];"
            "for (const url of urls) { const m = await import(url);"
            "out.push(prompts.map((p) => m.looksLikeArchitecturalVideoShimmer(p))); }"
            "process.stdout.write(JSON.stringify(out));"
        )
        payload = json.dumps([[(ROOT / copy).as_uri() for copy in FiveCopiesTests.COPIES], list(prompts)])
        done = subprocess.run(
            [NODE, "--input-type=module", "-e", script, payload], capture_output=True, timeout=30, check=False
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        results = json.loads(done.stdout)
        for copy, answers in zip(FiveCopiesTests.COPIES, results):
            for prompt, answer, first in zip(prompts, answers, results[0]):
                with self.subTest(copy=copy, prompt=prompt):
                    self.assertEqual(answer, first if prompt in CONDITIONAL else prompt in VIDEO_POSITIVE)

    def test_the_reported_sentence_points_to_the_video_skill(self) -> None:
        for prompt in VIDEO_POSITIVE:
            with self.subTest(prompt=prompt):
                hint = hint_for(prompt)
                self.assertIsNotNone(hint)
                self.assertIn("renderboss-video", hint)
        hint = hint_for(REPORTED)
        skill = ROOT / "skills" / "renderboss-video" / "SKILL.md"
        self.assertIn(f'"{skill}"', hint)
        self.assertTrue(skill.is_file())
        self.assertNotIn("render_guard.py", hint)
        self.assertNotIn("\n", hint)
        self.assertLess(len(hint), 900)

    def test_video_hint_keeps_the_roles_and_the_consent_rule(self) -> None:
        hint = hint_for(REPORTED)
        self.assertIsNotNone(hint)
        for phrase in ("직접 실행하지", "Codex", "Antigravity", "topaz --check", "measure", "사용자에게 확인",
                       "동의한 뒤에만", "실행 승인이 아니므로", *VIDEO_CONDITION):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, hint)

    def test_refusals_and_new_videos_get_at_most_a_conditional_hint(self) -> None:
        hinted = 0
        for prompt in CONDITIONAL:
            with self.subTest(prompt=prompt):
                hint = hint_for(prompt)
                if hint is None:
                    continue
                hinted += 1
                for phrase in VIDEO_CONDITION:
                    self.assertIn(phrase, hint)
        self.assertGreater(hinted, 0)

    def test_unrelated_video_requests_stay_silent(self) -> None:
        for prompt in VIDEO_NEGATIVE:
            if prompt.startswith("나중에") or prompt in PICTURE_ONLY:
                continue  # picture requests keep the picture hint (checked below)
            with self.subTest(prompt=prompt):
                self.assertIsNone(hint_for(prompt))

    def test_picture_requests_keep_the_picture_hint(self) -> None:
        for prompt in ("나중에 영상에 쓸 건물 외관 실사 사진 만들어줘", *PICTURE_ONLY):
            with self.subTest(prompt=prompt):
                hint = hint_for(prompt)
                self.assertIn("render_guard.py", hint)
                self.assertNotIn("renderboss-video", hint)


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

    def test_hint_is_short_and_points_to_real_files(self) -> None:
        hint = hint_for("건물 외관 렌더링을 석양으로 바꿔줘")
        self.assertIsNotNone(hint)
        self.assertLess(len(hint), 900)
        self.assertEqual(len(hint.strip().splitlines()), 1 + hint.count("\n"))
        for name in ("render_guard.py", "comfy_connector.py"):
            script = ROOT / "scripts" / name
            self.assertIn(f'"{script}"', hint)
            self.assertTrue(script.is_file())
        self.assertIn("다른", hint)  # defers to the user's own instructions

    def test_hint_never_leads_to_a_job_without_asking_the_user(self) -> None:
        """The hint is an instruction too: a session may act on it alone, so it must carry the skill's safety order
        (check the connection, then ask the user, and only then submit a job that uses the GPU and ComfyUI's queue)."""
        hint = hint_for("건물 외관 렌더링을 석양으로 바꿔줘")
        self.assertIsNotNone(hint)
        for phrase in ("--check", "사용자에게 한 번 확인", "동의한 뒤에만", "--run"):
            self.assertIn(phrase, hint)
        self.assertLess(hint.index("--check"), hint.index("--run"))
        self.assertLess(hint.index("사용자에게 한 번 확인"), hint.index("--run"))
        self.assertLess(hint.index("동의한 뒤에만"), hint.index("--run"))

    def test_hint_names_the_generators_and_where_their_recipes_are(self) -> None:
        """The picture is drawn by a tool the user picks (Codex, Antigravity or a local ComfyUI); the hint must say so
        and point to the recipe file, which lives next to the skill."""
        hint = hint_for("건물 외관 렌더링을 석양으로 바꿔줘")
        self.assertIsNotNone(hint)
        for word in ("Codex", "Antigravity", "ComfyUI", "generators.md"):
            with self.subTest(word=word):
                self.assertIn(word, hint)
        self.assertLess(len(hint), 1300)
        self.assertTrue((Path(__file__).resolve().parents[1] / "skills" / "renderboss" / "generators.md").is_file())

    def test_naming_a_tool_does_not_waive_the_consent_rule(self) -> None:
        """Codex review 18: 'ignore this hint if the user named another tool' could be read as skipping the one-time
        confirmation too. Naming a tool is not approval to run it."""
        hint = hint_for("건물 외관 렌더링을 석양으로 바꿔줘")
        self.assertIsNotNone(hint)
        self.assertNotIn("다른 도구나 방법을 지시했거나", hint)
        self.assertIn("지명한 것은 실행 승인이 아니므로", hint)
        self.assertIn("확인·동의 규칙은 그대로 적용", hint)
        self.assertIn('--finalize --job "<job.json>" --output "<받은 그림>"', hint)  # what the hook really prints
        self.assertLess(len(hint), 1300)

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
        for cwd in (str(ROOT).upper(), str(ROOT).lower(), str(ROOT / "scripts").upper()):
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
            try:
                enabled = subprocess.run(["fsutil", "file", "setCaseSensitiveInfo", base, "enable"],
                                         capture_output=True, timeout=15, check=False)
            except (OSError, subprocess.TimeoutExpired):
                self.skipTest("fsutil is not available or did not answer")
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

    def test_unrelated_prompts_never_ask_the_file_system_about_the_folder(self) -> None:
        """Third Codex review: the real-path lookup ran before the keyword check, so a slow folder slowed every prompt.

        A spy replaces fs.realpathSync.native and records every call, so this does not depend on any network.
        """
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "lookups.txt"
            spy = Path(folder) / "spy.cjs"
            spy.write_text('const fs = require("node:fs");\nconst log = process.env.SPY_LOG;\n'
                           'fs.realpathSync.native = (path) => {\n'
                           '  fs.appendFileSync(log, String(path) + "\\n");\n'
                           '  throw new Error("spy");\n};\n', encoding="utf-8")

            def lookups(prompt: str) -> list[str]:
                log.write_text("", encoding="utf-8")
                done = subprocess.run([NODE, "--require", str(spy), str(HOOK)], input=prompt_event(prompt).encode("utf-8"),
                                      env={**os.environ, "SPY_LOG": str(log)}, capture_output=True, timeout=15,
                                      check=False)
                self.assertEqual(done.returncode, 0, done.stderr)
                return log.read_text(encoding="utf-8").splitlines()

            self.assertEqual(lookups("파이썬 함수 하나 만들어줘"), [])             # not about images: no lookup at all
            self.assertEqual(lookups("이 건물 도면 DWG를 JSON으로 변환해줘"), [])   # excluded topic: no lookup either
            self.assertGreater(len(lookups("건물 외관 렌더링을 석양으로 바꿔줘")), 0)  # the spy really is hit when it matters

    def test_folder_check_never_guesses_about_letter_case_when_the_file_system_cannot_answer(self) -> None:
        """Third Codex review: after a failed lookup, folding to lower case merged two folders that differ only by case."""
        script = """
import { isInsidePluginFolder as inside } from "__HOOK_URL__";
const denied = () => { throw Object.assign(new Error("denied"), { code: "EACCES" }); };
const lower = (path) => path.toLowerCase();   // pretends to be a case-insensitive file system
const same = (path) => path;                  // pretends to be a case-sensitive file system
console.log(JSON.stringify({
  deniedSameSpelling: inside("/a/plug", "/a/plug", denied),
  deniedInside: inside("/a/plug/sub", "/a/plug", denied),
  deniedOnlyCaseDiffers: inside("/a/PLUG", "/a/plug", denied),
  deniedLookalikeSibling: inside("/a/plug2", "/a/plug", denied),
  insensitiveFileSystem: inside("/a/PLUG/sub", "/a/plug", lower),
  sensitiveFileSystem: inside("/a/PLUG", "/a/plug", same),
}));
""".replace("__HOOK_URL__", HOOK.as_uri())
        done = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, timeout=15, check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout.decode("utf-8")),
                         {"deniedSameSpelling": True, "deniedInside": True, "deniedOnlyCaseDiffers": False,
                          "deniedLookalikeSibling": False, "insensitiveFileSystem": True,
                          "sensitiveFileSystem": False})


@unittest.skipUnless(NODE, "node is required for hook tests")
class NeverBreaksTests(unittest.TestCase):
    def test_exit_code_stays_zero_when_the_host_stops_reading_the_output(self) -> None:
        """Third Codex review: closing the output pipe early made the hook die with EPIPE and exit code 1."""
        process = subprocess.Popen([NODE, str(HOOK)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE)
        process.stdout.close()
        process.stdin.write(prompt_event("건물 외관 렌더링을 석양으로 바꿔줘").encode("utf-8"))
        process.stdin.close()
        exit_code = process.wait(timeout=10)   # wait first: reading stderr first could outlast the time limit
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
        done = subprocess.run([NODE, str(HOOK)], stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=10, check=False)
        self.assertEqual(done.returncode, 0)


@unittest.skipUnless(NODE, "node is required for hook tests")
class EntryPointTests(unittest.TestCase):
    """The hook runs when node starts it, also through a junction or a symlink, and not when it is only imported."""

    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.base = Path(holder.name).resolve()
        self.real = self.base / "real plugin"
        (self.real / "hooks").mkdir(parents=True)
        shutil.copyfile(HOOK, self.real / "hooks" / HOOK.name)
        self.link = self.base / "linked plugin"
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(self.real), str(self.link))
            self.addCleanup(os.rmdir, self.link)  # runs before the folder is cleared; removes the junction only
        else:
            os.symlink(self.real, self.link, target_is_directory=True)
            self.addCleanup(os.remove, self.link)
        self.event = prompt_event("건축 투시도 이미지 새로 만들어줘").encode("utf-8")

    def test_a_typed_path_and_a_linked_path_both_give_the_hint(self) -> None:
        for folder in (self.real, self.link):
            with self.subTest(folder=folder.name):
                done = subprocess.run([NODE, str(folder / "hooks" / HOOK.name)], input=self.event, capture_output=True,
                                      timeout=10, check=False)
                self.assertEqual((done.returncode, done.stderr), (0, b""))
                self.assertTrue(done.stdout.strip(), "the hook did nothing")
                self.assertTrue(json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"])

    def test_importing_the_hook_leaves_stdin_alone(self) -> None:
        runner = self.base / "runner.mjs"
        runner.write_text("await import(process.argv[2]);\nlet text = '';\n"
                          "for await (const chunk of process.stdin) text += chunk;\nprocess.stdout.write(text);\n",
                          encoding="utf-8")
        for folder in (self.real, self.link):
            with self.subTest(folder=folder.name):
                done = subprocess.run([NODE, str(runner), (folder / "hooks" / HOOK.name).as_uri()], input=self.event,
                                      capture_output=True, timeout=10, check=False)
                self.assertEqual((done.returncode, done.stdout, done.stderr), (0, self.event, b""))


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
