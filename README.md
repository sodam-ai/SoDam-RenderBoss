# SoDam RenderBoss (Claude Code판)

[English](README.en.md)

## 목차

0. [먼저 읽어 주세요](#read-first) (상태·주의) · [현재 상태](#release-status) · [세 가지 판과 설치](#editions)
1. [프로젝트 소개](#1-프로젝트-소개)
2. [주요 기능](#2-주요-기능)
3. [사전 준비물과 필요 프로그램](#3-사전-준비물과-필요-프로그램)
4. [다운로드와 설치](#4-다운로드와-설치)
5. [빠른 시작](#5-빠른-시작)
6. [사용 방법](#6-사용-방법)
7. [설정 방법](#7-설정-방법)
8. [명령어 모음](#8-명령어-모음) · [의도 → 장면 한 장과 영상 확인](#intent-page)
9. [작동 방법과 워크플로우](#9-작동-방법과-워크플로우)
10. [아키텍처와 파일 위치](#10-아키텍처와-파일-위치)
11. [보안과 데이터 흐름](#11-보안과-데이터-흐름)
12. [한계와 주의](#12-한계와-주의)
13. [문제 해결](#13-문제-해결)
14. [테스트와 배포 방법](#14-테스트와-배포-방법)
15. [업데이트 내용 요약](#15-업데이트-내용-요약)
16. [FAQ](#16-faq)
17. [법률과 라이선스](#17-법률과-라이선스)

<a id="read-first"></a>
## 먼저 읽어 주세요

**건물·건축·인테리어 이미지 작업에서 Claude Code가 지시서를 만들고, 그림은 사용자가 고른 도구(Codex, Antigravity, 이 PC의 ComfyUI)가 만들며, 돌려받은 결과를 검증하는 Claude Code 플러그인입니다. 마스크를 쓰면 마스크 밖은 원본 픽셀 그대로 지키고, 마스크 없는 편집이나 그림 전체를 다시 그리는 도구의 결과는 눈 검수를 거칩니다.** 이 플러그인은 이미지 생성 API 키를 다루지 않습니다.

<a id="release-status"></a>

> 상태: 현재 Release **v0.23.0** (Claude 0.23.0 · Codex `0.23.0+codex.20270102081059` · Antigravity 0.22.0, 2027-01-02). 그림 작업은 ComfyUI·Codex·Antigravity에 넘길 수 있고, 이 저장소에는 Codex판과 Antigravity판도 함께 있습니다(아래 표). GitHub 저장소는 **공개(PUBLIC)** 상태입니다(2026-12-09 확인). 아래 "실측 결과"는 개발 PC 1대에서 잰 값이며 모든 건물·모든 PC에서의 품질을 보장하지 않습니다.

<details>
<summary>이전 판부터의 변화 보기</summary>

- 0.1.3까지는 ComfyUI만 쓸 수 있었습니다.
- 0.1.4부터 Codex·Antigravity에도 넘길 수 있습니다.
- 0.2.0부터 이 저장소에 Codex판과 Antigravity판이 함께 들어 있습니다.

</details>

<a id="editions"></a>

**세 가지 판 — 쓰는 AI 도구에 맞는 것을 고르세요.**

| 판 | 위치 | 설치 | 그림을 그리는 쪽 |
|---|---|---|---|
| Claude Code판 | 저장소 루트(이 문서). 설치되는 것은 `claude/plugins/sodam-renderboss/` 폴더뿐 | `claude plugin install sodam-renderboss --marketplace sodam-ai/SoDam-RenderBoss` ([4장](#4-다운로드와-설치)) | 사용자가 고른 도구(Codex, Antigravity, ComfyUI) |
| Codex판 | [`codex/`](codex/README.md) | `codex plugin marketplace add https://github.com/sodam-ai/SoDam-RenderBoss.git --ref main` 다음 `codex plugin add architectural-render-guard@architectural-render-guard` | Codex 내장 이미지 생성 |
| Antigravity판 | [`agy/`](agy/README.md) | 저장소를 받은 뒤 `agy plugin install "<내려받은 저장소>\agy\plugins\sodam-renderboss"` (전역 설치. 실제 대화에 적용되는 범위는 미확인). 전역 대신 한 폴더에만 쓸 때: `python agy/install.py --project "<내 프로젝트 폴더>"` (그 폴더에서 시작한 대화만) | Antigravity 내장 이미지 생성 |

Claude Code를 쓰면 Claude Code판, Codex만 쓰면 Codex판, Antigravity만 쓰면 Antigravity판을 고르세요. 이 문서의 3~7장은 **Claude Code판** 기준이고, 다른 두 판은 표의 안내 문서를 따라 하세요. Antigravity판에서 저장소를 받는 방법은 [Antigravity판 안내](agy/README.md)의 첫 단계에 있습니다.

세 판은 같은 검증 코드를 나눠 씁니다. 똑같아야 하는 파일은 시험(`tests/test_edition_drift.py`)이 같은지 확인하고, 일부러 다른 파일(문구·기본 폴더)은 지문으로 고정해 한쪽만 바뀌면 시험이 알려 줍니다. Codex판은 따로 있던 저장소 `sodam-ai/SoDam-RenderBoss-Codex`를 기록째 옮겨 온 것입니다. 그 저장소를 Codex에 등록해 둔 분은 [Codex판 안내](codex/README.md)의 옮기는 방법을 따르세요.

이 문서의 표시: **[일반 사용자]** 는 말로 시키기만 하면 되는 분을, **[개발자·관리자]** 는 명령어를 직접 다루거나 코드를 고치는 분을 위한 내용입니다. 모르는 낱말은 [용어 풀이](#용어-풀이)를 보세요.

## 1. 프로젝트 소개

**한 줄로 말하면:** 사진 속 건물을 AI로 고칠 때(예: 낮 사진을 석양으로) **건물 모양이 멋대로 바뀌지 않게 지켜 주는 도우미**입니다.

공사 현장에 비유하면 이렇습니다.

| 역할 | 누가 맡나요 | 하는 일 |
|---|---|---|
| 감독 | Claude Code + 이 플러그인 | 무엇을 바꾸고 무엇을 지킬지 **작업지시서**를 쓰고, 일이 끝나면 결과를 검사합니다. 그림은 직접 그리지 않습니다. |
| 화가 | 사용자가 고른 도구(Codex, Antigravity, ComfyUI) | 지시서를 보고 그림을 그립니다. |
| 검사원 | `render_guard.py` 와 `renderboss-reviewer` | 크기·비율을 재고, 마스크 밖은 원본 사진의 픽셀로 도로 덮어씁니다(합성). 검수 담당 AI(`renderboss-reviewer`)가 원본과 결과를 나란히 보며 비교합니다. |

**하지 않는 일:** AI 영상 생성, CAD·BIM·3D, ComfyUI를 대신 켜는 일, 이미 열려 있는 다른 대화창에 작업을 보내는 일, 이미지 해상도 보장.

AI 로 영상을 새로 지어내지 않습니다. 사람 대신 영상을 봐 주지도 않습니다. 영상 쪽에서 돕는 일은 아래 점검(숫자와 견본 사진)과, 0.18.0부터의 **떨림 줄이기**([8.9](#89-video_steadypy-영상-떨림-줄이기))입니다. 0.19.0부터는 **제목 넣기와 전·후 비교 영상**([8.10](#810-video_motionpy-영상-제목과-전후-비교))도 만듭니다. 0.20.0부터는 **썸네일(표지) 시안**([8.11](#811-thumb_makepy-썸네일-시안))도 만듭니다.

- `av_check.py pace`: 나레이션 소리의 속도를 숫자로 냅니다.
- `av_check.py duration`: 영상·소리 파일의 길이와 영상·소리 줄기(트랙)가 있는지만 냅니다. 파일을 쓰지 않으며, 영상을 봤다는 뜻이 아닙니다.
- `av_check.py sheet`: 영상에서 견본 사진을 뽑고 숫자를 알려 줍니다. 영상을 봤다는 뜻이 아닙니다.
- `av_check.py compare`: 영상의 처음·끝을 참고그림과 견줘 차이 숫자를 냅니다. 판정은 없습니다.
- `video_steady.py`: 지글거리는 영상의 떨림을 줄입니다. 사진 1장으로 멈춘 장면 영상을 만들거나, 이미 설치한 Topaz Video AI 로 영상을 다시 만들고, 떨림 수치를 잽니다. Claude Code 는 지시서·확인·수치 재기(`measure`, `topaz --check`)를 맡고, 영상을 만드는 `still`·`topaz` 실행은 Codex/Antigravity 에 맡깁니다.
- `video_motion.py`: 영상·사진에 내가 쓴 제목을 넣고, 전·후 그림 두 장으로 비교 영상을 만듭니다. Claude Code 는 지시서·확인(`title --check`)을 맡고, 영상 만들기는 Codex/Antigravity 에 맡깁니다.
- `thumb_make.py`: 내 그림과 내가 쓴 글자로 올릴 곳 6곳의 썸네일 시안을 곳마다 두 개씩 만듭니다. Claude Code 는 지시서·확인(`--check`)을 맡고, 만들기는 Codex/Antigravity 에 맡깁니다.
- `intent_page.py`: 내 작품의 마지막 한 장 "의도 → 장면"을 만듭니다. 네 칸 확인은 사람이 적은 값만 견줍니다(그림을 알아보지 않습니다). 선 그림은 PNG 로 받거나, 대화 글로 받은 선 좌표를 직접 그립니다. `video_motion.py frames` 는 영상의 처음·가운데·끝 그림을 뽑습니다.

### 용어 풀이

| 낱말 | 쉬운 설명 |
|---|---|
| 플러그인 | Claude Code에 붙여서 쓰는 추가 기능 꾸러미입니다. |
| 터미널(PowerShell) | 명령을 글자로 입력하는 검은(또는 파란) 창입니다. |
| 마스크 | 사진 위에 덮는 "여기만 고쳐도 됩니다" 표시 그림입니다. 투명한 곳은 고쳐도 되고, 불투명한 곳은 그대로 둡니다. |
| ComfyUI | 내 컴퓨터의 그래픽카드로 그림을 그리는 프로그램입니다(선택 사항). |
| 훅(hook) | 말을 입력할 때 자동으로 끼어드는 작은 프로그램입니다. 여기서는 안내 한 줄만 붙입니다. |
| 서브에이전트 | Claude가 일을 나눠 맡기는 보조 담당자입니다. 여기서는 읽기만 하는 검수자입니다. |
| 작업 파일(job) · 기록 파일(manifest) | 작업지시서와 결과 기록을 담은 작은 글자 파일(JSON)입니다. |
| RGBA PNG | 투명도(알파)가 들어 있는 PNG 그림 파일 형식입니다. 마스크가 이 형식이어야 합니다. |
| 종료코드 | 명령이 끝날 때 남기는 번호입니다. 0은 성공, 0이 아니면 문제가 있었다는 뜻입니다. |
| 비율 | 그림의 가로 길이와 세로 길이의 비입니다(예: 16:9). 원본과 결과의 비가 3%를 넘게 다르면 검증에서 문제로 표시합니다. |
| 픽셀(화소) | 그림을 이루는 아주 작은 점 하나입니다. |
| 합성 | 두 그림을 겹쳐 하나로 만드는 일입니다. 여기서는 마스크 밖을 원본 그림의 점으로 되돌려 붙이는 일을 뜻합니다. 0.16.2부터는 경계 자국을 줄이려고 마스크 안쪽 색도 손봅니다. |
| 저장소 | GitHub에 올려 둔 프로그램 파일 모음 폴더입니다. |
| 마켓플레이스 | 플러그인을 내려받는 목록(가게)입니다. |
| 세션 | Claude Code를 열어 대화를 시작한 한 번의 작업 창입니다. 플러그인은 설치 뒤 새로 연 세션부터 적용됩니다. |
| 환경변수 | 윈도우가 기억해 두는, 이름 붙은 설정값입니다. |
| 스크립트 | 이 플러그인이 쓰는 작은 프로그램 파일(`.py`)입니다. |
| Pillow | 파이썬이 그림 파일을 읽고 저장하게 해 주는 부품입니다. |
| 참조 이미지 | 원본 외에 "이런 느낌으로"라고 함께 보여 주는 보조 사진입니다. |
| Codex · Antigravity | 각각 OpenAI와 Google이 만든 AI 프로그램입니다. 이 플러그인에서는 그림을 그리는 역할을 맡을 수 있습니다(각자 계정 필요). |

### 현재 상태 한눈에

| 항목 | 내용 |
|---|---|
| 버전 | 현재 Release `v0.23.0 — 선 좌표를 받아 '의도 → 장면' 한 장에 직접 그리기 (Claude 0.23.0 · Codex 0.23.0 · Antigravity 0.22.0)` (2027-01-02, Codex `0.23.0+codex.20270102081059`) |
| 시험한 환경 | Windows 11, Claude Code 2.1.337, Python 3.14.7 · 3.13.7 · 3.12.9 · 3.11.13(격리 venv, 2026-12-14) · 3.10.11, Node.js v26.7.0 (2026-12-09) |
| 자동 시험 | v0.23.0 의 시험 수는 저장소 루트 1330개 · `codex/` 1187개 · `agy/` 1102개입니다(2027-01-02, 개발 PC 의 Windows · Python 3.14, 건너뜀 23·29·29, 실패 0). 아래 실행 결과는 v0.13.0 의 것입니다. v0.13.0 코드를 개발 PC에서 Python 3.14와 실제 ffmpeg 로 실행했습니다(2026-12-24). 저장소 루트 945개 · `codex/` 847개 · `agy/` 739개입니다. 전체 시험 수 가운데 건너뜀 1·7·7개, 실패 0개입니다. Python 3.10은 루트만: 945개 중 건너뜀 2, 실패 0개. Pillow가 보이는 환경에서는 루트 시험 1개를 더 건너뜁니다. 아래 단위 시험 줄 참고. Pull Request와 `main` 변경마다 GitHub가 Windows에서 이 시험을 자동으로 돌립니다([14장](#14-테스트와-배포-방법)) |
| 저장소 | `sodam-ai/SoDam-RenderBoss` (GitHub, 공개) |
| 라이선스 | Apache-2.0 (새로 만든 부분), 업스트림 MIT 고지 보존 → [17장](#17-법률과-라이선스) |
| 시험하지 못한 것 | macOS · 독립 설치한 Linux, 22GB보다 작은 그래픽카드, 다른 PC |

## 2. 주요 기능

| 하는 일 | 설명 |
|---|---|
| 새 이미지 만들기 | 글로 설명하면 건축 이미지를 만듭니다(예: 목조 2층 도서관, 16:9). |
| 기존 건물 이미지 고치기 | 조명·재질·하늘 등을 바꿉니다. 참조 이미지(원본 외 최대 2장, ComfyUI를 쓸 때의 제한)와 마스크도 쓸 수 있습니다. |
| 원본 보호 | 마스크가 있으면 **마스크 밖은 원본 픽셀 그대로** 복원합니다(투명=고쳐도 됨, 불투명=그대로). |
| 결과 검증 | 결과 그림의 실제 크기·비율을 재고(원본과 비율 차이 3% 이내), 기록 파일을 남깁니다. |
| 분리 검수 | 만든 쪽과 별개인 읽기 전용 검수자(`renderboss-reviewer`)가 원본과 결과를 눈으로 비교합니다. |
| 보정 확인 | 보정 전후 그림을 견주어 건물 모양(선)이 바뀐 것 같으면 "의심"으로 표시합니다([8.5](#85-retouch_checkpy-보정-확인)). 판정이 아니라 표시이며 놓치는 경우가 있습니다. |
| 렌더 확인 | 만든 그림의 크기·늘어난 정도·모양 변화·반복무늬·빈 면을 표시하고, 다른 눈이 볼 검토 기록을 정리합니다([8.6](#86-render_gatepy-렌더-확인)). 크기·반복무늬 표시와 검토 기록 정리(`check`·`review`)는 참고용이며 막지도 판정하지도 않습니다. |
| 영상 전 확인 | 목록에 적은 각 그림의 **지금 파일**과 일치하는 통과 기록이 있는지, 대표 컷은 사람이 확인한 기록까지 있는지 검사합니다(`video-check`, [8.6](#86-render_gatepy-렌더-확인)). |
| 실내 지시문 | 실내 사진은 `--prepare --space interior` 로 구조와 큰 가구 위치를 지키라는 지시문을 만듭니다. 실제 생성 결과는 미확인. |
| 영상 견본 시트 | 영상에서 작은 사진 몇 장을 뽑고 장면 바뀜 후보와 밝기 숫자를 알려 줍니다([8.7](#87-av_checkpy-소리-속도-확인)). 파일을 쓰지 않고 판정도 없으며, 영상은 미확인이라 사람이 봐야 합니다. |
| 영상 처음·끝 비교 | 영상의 처음·끝 장면이 참고그림 두 장과 얼마나 다른지 숫자로만 알려 줍니다([8.7](#87-av_checkpy-소리-속도-확인)). 판정이 없고 그림을 만들지 않으며 사람이 봐야 합니다. |
| 소리 속도 확인 | 나레이션 소리(WAV)와 대본으로 초당 음절 수와 쉼을 숫자로 알려 줍니다([8.7](#87-av_checkpy-소리-속도-확인)). 음성 인식이 없고 판정도 없으며 사람이 들어야 합니다. |
| 영상 떨림 줄이기 | 카메라가 멈춘 장면은 사진 1장으로 영상을 만들고, 움직이는 컷은 이미 설치한 Topaz Video AI 로 다시 만든 뒤 전·후 떨림 수치를 잽니다. 떨림이 없어진다고 보장하지 않습니다([8.9](#89-video_steadypy-영상-떨림-줄이기)). Claude Code 는 지시서·확인·`measure`(와 `topaz --check`), `still`·`topaz` 실행은 Codex/AGY 입니다. |
| 영상 제목·전후 비교 | 영상이나 사진에 내가 쓴 제목을 넣거나(기본은 건물을 가리지 않는 바깥 띠), 전·후 그림 두 장을 비교 영상으로 만듭니다([8.10](#810-video_motionpy-영상-제목과-전후-비교)). Claude Code 는 지시서·확인, 만들기는 Codex/AGY 입니다. |
| 썸네일 시안 | 완성 그림·3D·도면·전 그림과 내가 쓴 글자로 유튜브·인스타그램·링크드인·비핸스·개인 홈페이지·리틀리용 시안을 곳마다 두 개 만듭니다([8.11](#811-thumb_makepy-썸네일-시안)). Claude Code 는 지시서·확인, 만들기는 Codex/AGY 입니다. |
| 도면·모델 표 비교 | 도면에서 읽은 표와 모델에서 읽은 표에서 벽·문·창이 짝이 되는 수를 세고, 짝에서 위치 차·벽 길이 차·끝점 거리·문·창 폭 차를 계산해 범주별 개수·중앙값·최댓값(정수 mm)으로만 알려 주며 못 본 것을 적습니다([8.8](#88-plan_comparepy-도면모델-표-비교)). 판정이 없고 사람이 확인해야 합니다. 일부만 읽은 표는 부분 비교를 하고, 두 표를 겹친 그림도 볼 수 있으며, 좌표를 1 mm 에 맞춘 벽을 표시하는 `rounded` 칸을 받습니다. |
| 자동 안내 | "건물 외관 렌더링을 석양으로 바꿔줘"처럼 건축 이미지 작업을 말하면 한 줄 안내가 붙습니다. 건축 영상이 떨리거나 지글거리거나 깜빡인다고 말하거나 고쳐 달라면 붙습니다(0.18.1부터). 작업을 막지 않습니다. |

<details>
<summary>위 기능이 들어온 버전</summary>

- `av_check.py duration`: v0.8.0 부터
- `av_check.py sheet`, `av_check.py compare`, 도면·모델 표 비교: v0.9.0 부터
- 도면·모델 표의 부분 비교: v0.10.0 부터
- 두 표를 겹친 그림: v0.11.0 부터
- `rounded` 칸: v0.12.0 부터

</details>

### 그림은 누가 만드나요

| 도구 | 특징 | 개발 PC 1회 측정 (2026-12-02) |
|---|---|---|
| Codex (GPT) | 내장 이미지 도구, 원본을 참조로 받음, 편집 결과가 원본 크기 그대로였음(1회 관측) | 새로 그리기 약 10분(1672×941), 원본 편집 약 9분(531×376) |
| Antigravity (Gemini) | 원본을 참조로 받음, 고정 비율만 지원, 그림 전체를 다시 그려 원본과 어긋날 수 있어 마스크 합성은 권하지 않음(Antigravity판은 정렬 확인을 통과할 때만 합성) | 새로 그리기 약 3분(1376×768), 원본 편집 약 5.5분(1200×896, 원본과 비율 차이 약 5%) |
| 이 PC의 ComfyUI | 이 PC의 그래픽카드 사용, 마스크 합성 지원 | [12장](#12-한계와-주의)의 "실측 결과"(2026-11-20) |

어떤 도구든 시작하기 전에 Claude가 **한 번 확인**하고, 동의한 뒤에만 새로 실행합니다(사용자 구독 사용량을 씁니다). 도구마다 결과를 저장하는 위치가 달라 지시서에 받을 파일 경로를 넣습니다. 수치는 1회 측정이며 도구 버전과 계정에 따라 달라집니다. 이 표만으로 어느 도구가 더 좋다고 단정할 수 없습니다. 그림 도구에는 원본이 아니라 PC 경로 같은 숨은 정보를 뺀 사본을 넘깁니다([개인정보와 외부 전송](#개인정보와-외부-전송)). 넘긴 사본과 결과는 각 도구의 내부 기록 폴더에 남을 수 있습니다. 명령과 지시문 틀은 [`skills/renderboss/generators.md`](skills/renderboss/generators.md)에 있습니다.

## 3. 사전 준비물과 필요 프로그램

**[일반 사용자]** 아래 표의 "필수"만 갖추고, 그림 도구는 **하나 이상** 고르세요. 이 플러그인은 지시서를 쓰고 검사하는 일만 하므로, 그림을 그릴 도구가 하나도 없으면 그림이 나오지 않습니다.

| 구분 | 필요한 것 | 왜 필요한가요 | 없으면 생기는 일 | 비용 |
|---|---|---|---|---|
| 권장 (시험한 환경) | Windows 11 PC | 개발 PC의 WSL(Ubuntu)에서도 단위 시험을 실행했습니다. Windows 10, macOS, 독립 설치한 Linux는 시험하지 않았습니다. | 다른 환경에서는 동작을 보장하지 못합니다. | PC |
| 필수 | Claude Code (플러그인 사용 가능 버전, 2.1.337에서 시험) | 이 플러그인이 올라타는 프로그램입니다. | 설치할 수 없습니다. | Anthropic 계정 필요. 요금제는 공식 안내를 확인하세요. |
| 필수 | Python 3 + Pillow (`requirements.txt`: Pillow 10 이상 13 미만) | 크기 측정, 마스크 합성, 기록 파일을 만드는 스크립트가 씁니다. **Python 3.10 이상**을 쓰세요(설치 안내는 표 아래). | 스크립트가 "Pillow is missing"이라며 멈춥니다(해결법은 표 아래). | 무료 |
| 권장 | Node.js (v26.7.0에서 시험, 최소 버전은 미확인) | 건축 이미지·영상 떨림 말에 안내 한 줄을 붙이는 훅이 씁니다. | 작업은 막히지 않고 안내만 안 붙습니다. 알려 주지 않을 수 있습니다([13장](#13-문제-해결)). | 무료 |
| 선택 (그림 도구 중 하나 이상) | Codex CLI | 그림을 그리는 도구입니다. 설치([4.1](#41-공식-다운로드-주소))한 뒤 `codex login` 으로 로그인해 둡니다(확인법은 표 아래). | 이 도구는 못 씁니다. | 사용자 계정·구독 사용량을 씁니다. |
| 선택 (그림 도구 중 하나 이상) | Antigravity CLI (`agy`) | 그림을 그리는 도구입니다. 명령줄 도구 `agy` 를 설치하고 로그인해 둬야 합니다. `agy` 를 받는 곳과 로그인 확인법은 이 저장소 문서에 없으니 Antigravity 공식 안내를 확인하세요. 터미널에서 `agy --version` 이 버전 번호를 보여 주면 설치된 것입니다(개발 PC에서 `1.5.30` 확인, 2026-12-13). | 이 도구는 못 씁니다. | 사용자 계정·구독 사용량을 씁니다. |
| 선택 (그림 도구 중 하나 이상) | ComfyUI + **ComfyUI-GGUF** 확장 + 모델 파일 4개 + 그래픽카드 | 내 PC에서 그림을 그립니다. 이 플러그인은 ComfyUI를 **켜지 않으므로** 직접 켜 둬야 합니다. | 이 도구는 못 씁니다. | 프로그램·모델 내려받기는 무료로 공개돼 있습니다(라이선스는 [17장](#17-법률과-라이선스)). 디스크·그래픽카드가 필요합니다. |
| 선택 [개발자·관리자] | ruff, git | 코드 검사, 저장소 받기 | 개발·문서 작업만 못 합니다. | 무료 |
| 선택 | ffmpeg | `av_check.py` 의 `duration`·`sheet`·`compare` 와 `video_steady.py`, `video_motion.py`(사진의 `title --check` 제외)가 씁니다. 따로 설치합니다([4.1](#41-공식-다운로드-주소)). | 이 명령들만 못 씁니다. | 라이선스는 받은 빌드마다 다릅니다([17장](#17-법률과-라이선스)). |
| 선택 | Topaz Video AI (Windows) | `video_steady.py topaz` 가 움직이는 컷의 떨림을 줄일 때 씁니다. 이 저장소에 들어 있지 않습니다. | `topaz` 만 못 씁니다. | 별도의 상용 프로그램입니다. 조건은 Topaz Labs 에서 확인하세요. |

**Python 설치와 시험한 버전**

- python.org 설치 파일(Windows installer)로 설치할 때는 첫 화면의 "Add python.exe to PATH"에 체크하세요. 안 하면 터미널이 `python` 을 찾지 못할 수 있습니다([5장 3단계](#5-빠른-시작)).
- GitHub 자동 시험은 Python 3.10 · 3.11 · 3.12 · 3.14 · 3.15(`requirements.txt` 로 설치한 Pillow)에서 통과했습니다.
- 개발 PC에서는 3.11 · 3.12 · 3.13 · 3.14와, 요구 범위 밖의 Pillow 9.5.0을 쓰는 3.10에서 통과했습니다.
- 3.15는 GitHub 자동 시험(Windows, 3.15.2, 2026-12-14)에서만 확인했고 **개발 PC에서는 시험하지 않았습니다**.
- ComfyUI 연결 스크립트는 3.10부터 가능한 기능(`zip(strict=True)`)을 씁니다. 3.9 이하는 시험하지 않았습니다.
- "Pillow is missing"이 나오면 Claude에게 "Pillow 설치해 줘"라고 하세요. `--init` 이 사용자 폴더에 설치하며 인터넷이 필요합니다. 설치를 원치 않으면 `--init --no-install` 을 씁니다.

**Codex 확인**

- `codex --version` 이 버전 번호를 보여 주면 설치된 것입니다.
- `codex login status` 가 `Logged in` 으로 시작하는 글을 보여 주면 로그인된 것입니다(개발 PC에서 `codex-cli 0.177.3` 으로 확인, 2026-12-13).

**ComfyUI를 고른 경우에만** 필요한 파일입니다. ComfyUI가 모델로 보여 주는 파일 중에서 이름에 아래 글자가 들어 있는 것을 찾고, 같은 종류가 여러 개면 용량을 줄인 변환본 중 Q6_K를 먼저 씁니다. 파일을 둘 폴더는 표 아래 "ComfyUI 준비 순서"를 보세요. 아래 표의 마지막 두 줄(글자 해석·그림 변환)은 ComfyUI가 쓰는 부품 파일입니다.

| 파일 | 용도 | Hugging Face 페이지 표시 | Windows 탐색기 표시 |
|---|---|---|---|
| `qwen-image-edit-2511-Q6_K.gguf` | 편집용 | 약 17.9GB | 약 16.7GB |
| `qwen-image-2512-Q6_K.gguf` | 새 그림 생성용 | 약 17.9GB | 약 16.7GB |
| `qwen_2.5_vl_7b_fp8_scaled.safetensors` | 글자 해석(텍스트 인코더) | 약 9.4GB | 약 8.7GB |
| `qwen_image_vae.safetensors` | 그림 변환(VAE) | 약 0.25GB | 약 0.24GB |

- 같은 파일인데 숫자가 다른 이유: Hugging Face는 10억 바이트를 1GB로, Windows 탐색기는 약 10.7억 바이트를 1GB로 셉니다. 바이트 값은 Hugging Face 공식 API로 2026-12-09에 확인했고 2026-12-13에 다시 확인했습니다.
- 디스크: 편집과 생성을 모두 쓰면 파일 4개 합계가 Hugging Face 기준 약 45.5GB, 탐색기 기준 약 42.4GB입니다. 편집 또는 생성 중 하나만 쓰면 각각 약 27.6GB, 약 25.7GB입니다. 실제 설치 폴더 크기는 측정하지 않았습니다.
- 그래픽카드: 개발 PC(RTX 4090)에서 약 22GB 메모리를 썼습니다. 더 작은 카드는 **미확인**입니다.

**ComfyUI 준비 순서 (경험자용)**

아래는 ComfyUI·ComfyUI-GGUF 공식 안내를 옮긴 것이며, 이 문서를 쓰면서 새로 설치해 시험하지는 않았습니다.

1. ComfyUI를 [공식 안내](https://github.com/Comfy-Org/ComfyUI)대로 설치합니다.
2. ComfyUI-GGUF 확장을 받습니다: `git clone https://github.com/city96/ComfyUI-GGUF ComfyUI/custom_nodes/ComfyUI-GGUF`
3. 확장에 필요한 패키지를 설치합니다. 일반 설치는 `pip install --upgrade gguf` 입니다. 휴대용(portable) 판은 [확장 안내](https://github.com/city96/ComfyUI-GGUF)의 명령을 쓰세요.
4. 모델 파일을 폴더에 넣습니다.
   - `qwen-image-…gguf` 두 개: `ComfyUI/models/unet`
   - `qwen_2.5_vl_7b_fp8_scaled.safetensors`: `ComfyUI/models/text_encoders`
   - `qwen_image_vae.safetensors`: `ComfyUI/models/vae`
5. ComfyUI를 켜고 브라우저에서 `http://127.0.0.1:8188` 이 열리는지 봅니다.

## 4. 다운로드와 설치

### 4.1 공식 다운로드 주소

2026-12-13에 아래 주소가 열리는 것을 확인했습니다. 설치 방법은 각 공식 안내를 따르세요.

| 무엇 | 주소 |
|---|---|
| Claude Code (공식 문서) | https://code.claude.com/docs/en/overview |
| Python | https://www.python.org/downloads/windows/ (Windows용. 시험한 3.14를 고를 수 있습니다. 순서는 [5장 3단계](#5-빠른-시작)) |
| Node.js | https://nodejs.org/en/download |
| Codex CLI | https://github.com/openai/codex |
| Antigravity | https://antigravity.google/ |
| ComfyUI | https://github.com/Comfy-Org/ComfyUI |
| ComfyUI-GGUF 확장 | https://github.com/city96/ComfyUI-GGUF |
| 편집 모델 (원본, 참고용·받지 않아도 됩니다) | https://huggingface.co/Qwen/Qwen-Image-Edit-2511 |
| 생성 모델 (원본, 참고용·받지 않아도 됩니다) | https://huggingface.co/Qwen/Qwen-Image-2512 |
| 편집용 GGUF | https://huggingface.co/unsloth/Qwen-Image-Edit-2511-GGUF |
| 생성용 GGUF | https://huggingface.co/unsloth/Qwen-Image-2512-GGUF |
| 글자 해석·VAE 파일 (옛 이름 Qwen-Image_ComfyUI) | https://huggingface.co/Comfy-Org/Qwen-Image |
| 이 플러그인 | https://github.com/sodam-ai/SoDam-RenderBoss |
| ffmpeg (선택) | https://ffmpeg.org/download.html (공식 페이지. 공식은 소스만 제공하며 Windows 실행 파일은 그 페이지가 안내하는 외부 빌드에서 받습니다) |

### 4.2 플러그인 설치

저장소가 공개이므로 GitHub 로그인 없이 받을 수 있습니다(로그인 정보 없이 저장소에 접근되는 것을 확인했습니다). 터미널(여는 법은 [5장 1단계](#5-빠른-시작))에 아래 한 줄을 붙여넣고 Enter 를 누르세요. `Successfully installed` 라는 글이 보이면 설치된 것입니다.

```
claude plugin install sodam-renderboss --marketplace sodam-ai/SoDam-RenderBoss
```

터미널 명령이 잘 안 될 때의 다른 방법입니다. 터미널에서 `claude` 를 입력해 Claude Code를 연 뒤, 그 안에서 아래 두 줄을 한 줄씩 입력하고 Enter 를 누르세요.

```
/plugin marketplace add sodam-ai/SoDam-RenderBoss
/plugin install sodam-renderboss@sodam-renderboss-marketplace
```

확인 범위: 터미널 명령은 임시 설정 폴더에서 설치·목록·끄기·켜기·업데이트·제거를 모두 실제로 실행해 확인했습니다(2026-12-09). 슬래시(`/plugin …`) 형태는 이 문서를 쓰는 동안 직접 실행하지 못했습니다(미확인).

**[개발자·관리자]** 저장소를 내려받아 로컬 폴더에서 설치하려면(`<저장소 폴더>`는 내려받은 폴더 경로입니다. 받는 방법은 `git clone` 또는 GitHub 페이지의 ZIP 다운로드입니다):

```
claude plugin marketplace add "<저장소 폴더>"
claude plugin install sodam-renderboss@sodam-renderboss-marketplace
```

이 방법은 그 폴더를 **그 자리에서 직접 읽습니다**([Claude Code 공식 문서](https://code.claude.com/docs/en/plugins/loading#in-place-and-copied-plugins), 영어).

**이 폴더를 옮기거나 이름을 바꾸면 플러그인이 불러와지지 않습니다.** 2026-12-27 복사본으로 시험했을 때 새 대화에는 알림이 없었고(대화형 화면에 뜨는지는 미확인), `claude plugin list` 에 `Marketplace sodam-renderboss-marketplace failed to load: cache-miss` 가 보였습니다.

고치는 법: `claude plugin marketplace add "<새 폴더 경로>"` 를 실행하고 Claude Code를 새로 엽니다. 폴더 이름이나 위치를 되돌려도 됩니다. 그래도 안 되면 `claude plugin marketplace remove sodam-renderboss-marketplace`(이 마켓에서 설치한 플러그인도 함께 지워집니다) 뒤에 위 두 명령을 새 폴더 경로로 다시 실행합니다.

**설치되는 범위(v0.13.1 부터).** 위 방법들은 저장소 안의 `claude/plugins/sodam-renderboss/` 폴더(실행에 필요한 파일 22개, 약 550KB)만 플러그인으로 설치합니다. v0.13.0 까지는 저장소 전체(시험·문서·다른 두 판 포함, 약 4.7MB)가 복사됐습니다. 마켓 목록용 저장소 사본은 지금도 전체를 받습니다. README 와 `docs/` 는 설치본에 없으니 GitHub 화면이나 내려받은 폴더에서 읽으세요.

설치 뒤에는 열려 있던 Claude Code를 모두 닫고 **새로 엽니다**(= 새 세션, 여는 법은 [5장 6단계](#5-빠른-시작)). 이미 열려 있던 창에는 적용되지 않습니다.

### 4.3 설치가 됐는지 확인

1. 터미널에서 `claude plugin list` 를 실행합니다. 목록에 `sodam-renderboss` 가 보이면 정상입니다.
2. **[개발자·관리자]** 스크립트 점검: 저장소(또는 설치된 플러그인) 폴더에서 `python scripts/render_guard.py --init` 을 실행합니다. 정상이면 `"ok": true`, `"pillow_available": true`, `"api_key_required": false` 가 나옵니다. **Pillow가 없으면 사용자 폴더에 자동으로 설치합니다**(원치 않으면 `--no-install`을 붙이세요).
   - 설치된 플러그인 폴더 위치는 `claude plugin list --json` 의 `installPath` 에서 볼 수 있습니다.
3. 새 세션에서 "건물 외관 사진을 석양으로 바꿔줘"처럼 말합니다. Claude가 작업지시서를 만들겠다고 하거나 어떤 그림 도구로 할지 묻는 등 [6.4](#64-단계별로-일어나는-일)의 절차를 말하면 연결된 것입니다.

**[개발자·관리자]** 일반 사용자는 건너뛰어도 됩니다. **다른 두 판은 이렇게 확인합니다**(둘 다 읽기만 하고 아무것도 바꾸지 않습니다).

- **Codex판:** 터미널에서 `codex plugin list` 를 실행해 `architectural-render-guard@architectural-render-guard` 가 `installed, enabled` 인지 봅니다.
  - 안내 훅의 폴더 지문이 승인 기록과 같은지는 저장소를 받아 둔 폴더에서 `python codex/scripts/check_hook_trust.py` (Python 3.11 이상)로 확인합니다.
  - 이 도구는 **폴더 지문만** 비교합니다.
  - `TRUSTED`(종료 코드 0)는 설치본의 폴더 지문이 승인 기록과 같고 훅이 꺼져 있지 않다는 뜻이고, `WITHDRAWN`(종료 코드 1)은 지문이 다르다는 뜻입니다.
  - Codex 의 실제 승인 상태는 화면(`/hooks`)이 훅 정의 해시(`trusted_hash`)로 판단하는데 이 도구는 그 계산법을 알 수 없어 비교하지 않습니다.
  - 그래서 먼저 새 Codex 세션에서 `/hooks` 를 열어 이 플러그인 훅이 Trusted 인지 확인하고, 'modified'(검토 필요)로 보일 때만 이 플러그인 훅 하나만 다시 승인하세요.
  - 이 도구는 폴더 지문만 달라진 경우와 훅 정의가 달라진 경우를 구분하지 못합니다.
  - Codex가 쓰는 설정 폴더가 기본(`CODEX_HOME` 환경변수, 없으면 `~/.codex`)과 다르면 `--codex-home <그 폴더>` 를 붙입니다.
  - 훅을 다시 승인하는 방법은 [Codex판 안내](codex/README.md)의 3-2에 있습니다.
- **Antigravity판:** 전역 설치는 `agy plugin list` 에 `sodam-renderboss` 가 보이는지 확인하고 `agy plugin validate "%USERPROFILE%\.gemini\config\plugins\sodam-renderboss" --strict` 를 실행합니다(명령 프롬프트 기준, PowerShell은 `%USERPROFILE%` 대신 `$env:USERPROFILE`).
  - 프로젝트 설치는 `agy plugin validate "<내 프로젝트 폴더>/.agents/plugins/sodam-renderboss" --strict` 를 실행합니다.
  - 통과(종료 코드 0)하면 꾸러미 구조는 정상입니다.
  - 안내 훅이 실제로 붙는지는(전역 설치에서는 아직 미확인) 새 `agy` 대화를 열어(프로젝트 설치라면 그 폴더에서) 건축 이미지 요청을 해 봐야 알 수 있습니다([Antigravity판 안내](agy/README.md)).

  <details>
  <summary>로고 없음 안내가 나올 때 (옛 버전 설명)</summary>

  0.1.3 이전 버전은 검사에 통과해도 로고 없음 안내가 나올 수 있습니다. 0.1.3부터 로고가 포함되므로 같은 안내가 나오면 설치 버전과 `assets/logo.svg`를 확인하세요.

  </details>

### 4.4 업데이트, 끄기, 제거

아래 명령은 터미널(PowerShell)에 입력하고 Enter 를 누릅니다.

| 하려는 일 | 명령 | 비고 |
|---|---|---|
| 업데이트 | `claude plugin marketplace update sodam-renderboss-marketplace` 다음 `claude plugin update sodam-renderboss@sodam-renderboss-marketplace` | 첫 명령이 마켓 목록을 새로 받고, 둘째 명령이 설치본을 바꿉니다. 적용하려면 Claude Code를 다시 시작하고 새 세션(Claude 데스크톱은 새 대화)을 시작합니다. (표 아래 참고) |
| 잠시 끄기 | `claude plugin disable sodam-renderboss` | 안내 훅도 함께 꺼집니다. |
| 다시 켜기 | `claude plugin enable sodam-renderboss` | |
| 제거 | `claude plugin uninstall sodam-renderboss` | 플러그인만 지웁니다. 등록한 마켓(출처)은 남습니다. 마켓 등록까지 지우려면 `claude plugin marketplace remove sodam-renderboss-marketplace` 를 따로 실행하세요. |
| 설치 상태 확인 | `claude plugin list` | `Version:`(설치된 버전)과 `Status:`(켜짐 여부)가 나옵니다. 업데이트 전후로 한 번씩 보세요. |

업데이트는 새 버전이 나와야(버전 번호가 올라가야) 적용됩니다. 이미 최신이면 "already at the latest version"이라고 나옵니다.

#### 4.4.1 이전 버전으로 돌아가기

새 버전에 문제가 있을 때 바로 앞 릴리스로 되돌리는 방법입니다. 2026-12-17 Claude Code 2.1.348에서 **격리된 임시 설정 폴더**(`CLAUDE_CONFIG_DIR`)를 써서 최신 버전 설치 → v0.2.7로 되돌리기까지 실제로 실행해 확인했고, 실제로 쓰는 설정은 건드리지 않았습니다.

1. 지금 버전을 적어 둡니다. `claude plugin list` 의 `Version:` 값입니다.
2. [Releases 페이지](https://github.com/sodam-ai/SoDam-RenderBoss/releases)에서 돌아갈 버전(예: `v0.2.7`)의 소스 ZIP을 받아 풀거나, 저장소를 받아 둔 폴더에서 `git checkout v0.2.7` 로 그 버전을 꺼냅니다. 저장소 맨 위 폴더(`.claude-plugin/marketplace.json` 이 바로 들어 있는 곳)를 아래에서 `<이전 버전 폴더>` 라고 부릅니다.
3. 지금 설치와 마켓 등록을 지웁니다.

   ```powershell
   claude plugin uninstall sodam-renderboss
   claude plugin marketplace remove sodam-renderboss-marketplace
   ```

4. 이전 버전 폴더를 마켓으로 등록하고 설치합니다.

   ```powershell
   claude plugin marketplace add "<이전 버전 폴더 경로>"
   claude plugin install sodam-renderboss@sodam-renderboss-marketplace
   ```

5. `claude plugin list` 에서 `Version:` 이 돌아간 버전이고 `Status:` 가 enabled 인지 확인한 뒤 Claude Code를 다시 시작합니다.

알아 둘 점:

- 이 방법은 폴더를 **그 자리에서 직접 읽습니다**(`claude plugin list` 에 `Read from:` 으로 표시). 그래서 이 폴더는 옮기거나 지우지 마세요.
- 최신 버전으로 다시 올릴 때는 같은 순서로 `uninstall` → `marketplace remove` → `claude plugin marketplace add sodam-ai/SoDam-RenderBoss` → `install` 을 실행합니다.
- **확인하지 못한 것:** GitHub 화면에서 받은 ZIP 파일 자체(시험은 같은 태그를 `git archive` 로 만든 ZIP으로 했고, GitHub ZIP의 바깥 폴더 한 겹 구조는 확인 못 함), 되돌릴 때 개별 설정값이 유지되는지, Claude판 안내 훅의 승인 동작.
- 다른 두 판은 각 안내에 있습니다: Codex판은 [Codex판 안내](codex/README.md)의 3-5, Antigravity판은 [Antigravity판 안내](agy/README.md)의 "이전 버전으로 돌아가기"입니다.

### 4.5 이럴 때 → 이렇게

| 이럴 때 | 이렇게 |
|---|---|
| 폴더로 설치한 뒤 저장소 폴더를 옮기거나 이름을 바꿈 | `claude plugin marketplace add "<새 폴더 경로>"` 뒤 새 세션([4.2](#42-플러그인-설치)). GitHub에서 바로 설치했다면 내 폴더와 상관없습니다(구조로 판단, 옮겨 시험하지 않음). |
| 작업 폴더(결과·작업 파일이 있는 곳)를 옮기거나 복사하거나 이름을 바꿈 | Claude에게 "지금 폴더의 그림으로 새 시도 번호로 다시 준비해 줘"라고 합니다(개발자: `--prepare` 를 새 `--attempt` 또는 `--prefix` 로). |
| 새 PC | Python·Pillow·Node.js를 갖추고([3장](#3-사전-준비물과-필요-프로그램)) [4.2](#42-플러그인-설치)대로 설치한 뒤 [4.3](#43-설치가-됐는지-확인)으로 확인합니다. 빈 설정 폴더로 흉내 낸 시험이며 실제 다른 PC는 미확인입니다. |
| 업데이트 | [4.4](#44-업데이트-끄기-제거)의 두 명령 뒤 새 세션. 작업 폴더의 결과는 그대로입니다. |
| 지우기 | `claude plugin uninstall sodam-renderboss`. 작업 폴더의 결과는 남습니다. |
| Node.js가 없음 | 안내 한 줄만 붙지 않습니다. 알려 주지 않을 수 있으니 `node --version` 으로 확인합니다. |
| 폴더 경로에 `#` 이 있음 | Claude Code판·Antigravity판은 시험에서 설치됐습니다. Codex판의 로컬 폴더 설치만 막힙니다([Codex판 안내](codex/README.md)의 3-6). |

## 5. 빠른 시작

**[일반 사용자]** Windows 11 기준입니다. 위에서부터 차례로 따라 하세요.

미리 갖춰 둘 것 (자세한 설명은 [3장](#3-사전-준비물과-필요-프로그램)):

- Claude Code가 설치되고 로그인돼 있어야 합니다. **(필수)** 아직 없다면 아래 순서로 합니다([공식 안내](https://code.claude.com/docs/en/setup), 영어. 이 문서를 쓰면서 직접 설치해 보지는 않았습니다).
  1. PowerShell에 `irm https://claude.ai/install.ps1 | iex` 를 입력합니다.
  2. 터미널을 새로 열고 `claude --version` 을 입력합니다. 버전 번호가 나오면 설치된 것입니다.
  3. `claude` 를 입력하고 화면 안내에 따라 브라우저에서 로그인합니다. Pro·Max·Team·Enterprise·Console 계정 중 하나가 필요합니다(무료 요금제는 안 됩니다).
- Python 3가 설치돼 있어야 합니다. 없으면 3단계에서 설치합니다. **(필수)**
- 그림 도구 **하나 이상**을 쓸 수 있어야 합니다(Codex, Antigravity, ComfyUI 중). 4단계에서 확인합니다. **(하나는 필수, 나머지는 선택)**

1. **터미널 열기.** 시작 버튼을 누르고 `PowerShell` 이라고 친 뒤 Enter. 파란(또는 검은) 창이 열리면 정상입니다.
2. **플러그인 설치.** 아래 한 줄을 복사해 터미널 창에 붙여넣고(Ctrl+V 또는 마우스 오른쪽 클릭) Enter 를 누릅니다.

   ```
   claude plugin install sodam-renderboss --marketplace sodam-ai/SoDam-RenderBoss
   ```

   `Successfully installed` 라는 글이 보이면 정상입니다. 이어서 `claude plugin list` 를 입력해 `sodam-renderboss` 와 `Status: ✔ enabled` 가 보이는지 확인합니다. 오류가 나오면 [13장](#13-문제-해결)을 보세요.
3. **Python 확인.** `python --version` 을 입력해 `Python 3.10` 이상(예: `Python 3.14.7`)이 나오면 됩니다.
   - 찾을 수 없다고 나오거나(Microsoft Store 창이 열리는 경우도 같습니다) 3.9 이하이면 [python.org의 Windows 내려받기 페이지](https://www.python.org/downloads/windows/)에서 **Python 3.14** 항목의 "Download Windows installer (64-bit)"를 받아 설치하세요(보통의 인텔·AMD PC용입니다).
   - 설치 첫 화면의 "Add python.exe to PATH"에 체크한 뒤 터미널을 닫고 새로 여세요.
   - python.org가 앞세우는 "Python install manager"는 최신 버전(2026-12-13 기준 3.15)을 받는데, 3.15는 GitHub 자동 시험에서만 통과를 확인했고, 3.15를 쓰는 PC에 설치해 써 보는 시험은 하지 않았습니다.
   - Pillow는 지금 설치하지 않아도 됩니다. 나중에 "Pillow is missing"이 나오면 Claude에게 "Pillow 설치해 줘"라고 하세요.
4. **그림 도구 확인.** 쓰려는 도구 하나만 확인하면 됩니다. 로그인도 미리 해 두세요(각 도구의 공식 안내). 버전 대신 "찾을 수 없다"는 글이 나오면 아직 설치되지 않은 것이니 [4.1](#41-공식-다운로드-주소)의 공식 주소에서 설치하세요. 어느 도구를 쓸지 모르겠으면 [2장의 표](#그림은-누가-만드나요)를 보고 하나만 고르세요(Codex·Antigravity는 각자의 계정이, ComfyUI는 [3장](#3-사전-준비물과-필요-프로그램)의 그래픽카드와 모델 파일이 필요합니다).
   - Codex: `codex --version` 이 버전 번호를 보여 주면 됩니다.
   - Antigravity: `agy --version` 이 버전 번호를 보여 주면 됩니다.
   - ComfyUI: 직접 켜 두세요(이 플러그인은 켜지 않습니다). 브라우저에서 `http://127.0.0.1:8188` 이 열리면 켜진 것입니다.
5. **작업 폴더 만들기.** 탐색기에서 새 폴더(예: `건축사진작업`)를 만들고 고칠 사진의 **사본**을 넣습니다. 원본은 다른 곳에 따로 보관하세요. 사진은 JPG나 PNG를 권합니다(아이폰의 HEIC 형식은 확인하지 못했으니 JPG로 저장해서 쓰세요). 파일 이름 끝의 `.jpg` 가 안 보이면 탐색기 위쪽 메뉴의 "보기 → 표시 → 파일 확장명"을 켜세요.
6. **그 폴더에서 Claude Code 열기.** 탐색기 위쪽 주소창을 클릭해 `powershell` 이라고 치고 Enter 하면 그 폴더에서 **새 터미널**이 열립니다(앞서 연 터미널 창은 닫아도 됩니다). 거기서 `claude` 를 입력하고 Enter 를 누르면 Claude Code 화면이 열립니다. 폴더를 믿겠느냐고 물으면, 방금 만든 폴더가 맞는지 확인하고 허용합니다. 플러그인은 이렇게 새로 연 Claude Code부터 적용됩니다.
7. **말로 시키기.** 방금 연 Claude Code 화면 맨 아래의 입력 칸에 말로 씁니다(Enter 로 보냅니다).
   - 예: "외관.jpg를 석양 조명으로 바꿔줘. 층수·창·입구·간판은 그대로. Codex로 해줘." 사진 이름은 폴더에 있는 그대로 말하세요. 도구 이름을 말하지 않으면 Claude가 어떤 도구로 할지 먼저 묻습니다.
   - 일부분만 고치려면 마스크 파일([6.3](#63-마스크-만들기))을 같은 폴더에 두고 "외관_마스크.png가 마스크야"라고 알려 주세요.
8. **Claude의 질문에 답하기.** 질문이 두 종류 나옵니다.
   - **RenderBoss의 "한 번 확인"**: Claude가 "어떤 도구로, 대략 몇 분, 그림 도구 1회 실행"을 말합니다. 괜찮으면 "응, 진행해"라고 답합니다. 건물을 지키라고 했는데 마스크가 없으면 마스크를 권하는 질문이 먼저 나옵니다. 마스크를 만들기 어려우면 "마스크 없이 진행해, 눈으로 검수할게"라고 답해도 됩니다. 다만 그러면 건물 세부가 바뀔 수 있고 눈으로 확인해야 합니다.
   - **Claude Code 자체의 권한 질문**: 영어로 명령을 실행해도 되는지 묻는 화면이 여러 번 나올 수 있습니다. 내용을 읽고 괜찮으면 "Yes"를 고르세요. 이것은 플러그인이 아니라 Claude Code의 기본 안전장치입니다.

   기다리는 시간은 개발 PC에서 1회 측정한 값으로 ComfyUI 약 2분, Antigravity 약 3~6분, Codex 약 9~10분입니다. 중간에 멈추려면 Esc 키를 누르세요.
9. **결과 확인.** 작업 폴더의 `outputs/renderboss/` 안에 `…_gpt.png`(최종 결과. 이름의 gpt는 옛 이름의 흔적이며 어떤 도구로 만들었든 이 파일입니다)와 `…_manifest.json`(검증 기록)이 생기고, Claude가 검수 결과를 알려 줍니다.
   - 기록 파일은 우클릭 → "연결 프로그램" → 메모장으로 열 수 있습니다. 정상이면 `"errors": []`(비어 있음)이고 `"aspect_ratio_pass": true` 입니다.
   - 그림의 가로세로 비율이 3%를 넘게 어긋난 경우(고정 비율만 지원하는 Antigravity에서 생길 수 있고, 1회 측정에서 약 5%였습니다)는 마스크 사용 여부에 따라 다릅니다.
   - **마스크 없이** 한 편집: 결과 파일은 남지만 `aspect_ratio_pass` 가 `false` 가 되고 `errors` 에 이유가 적히며 Claude가 문제로 알려 줍니다. 눈으로 보고 쓸지, 다시 할지 정하세요(다시 하면 `…_attempt2…` 파일이 새로 생깁니다).
   - **마스크를 쓴** 편집: 결과·기록 파일이 **만들어지지 않고**, 사용법 안내가 몇 줄 나온 뒤 마지막 줄에 오류 문구(`Masked edit output aspect ratio differs from the primary image`)가 나옵니다. 아무것도 확정되지 않았으므로 같은 작업을 다른 그림 파일로 다시 마무리할 수 있습니다.

막히면 [13장 문제 해결](#13-문제-해결)을 보세요.

## 6. 사용 방법

### 6.1 실행 방법: 이렇게 말하세요 [일반 사용자]

따로 켜는 프로그램은 없습니다. 작업 폴더에서 `claude` 를 열고 아래처럼 말하면 실행됩니다([5장](#5-빠른-시작)의 6·7단계).

- "이 건물 외관 사진을 석양 조명으로 바꿔줘. 층수·창·입구·간판은 그대로"
- "목조 2층 도서관 외관 이미지를 16:9로 새로 만들어줘"
- "이 사진의 하늘만 흐린 날씨로 바꿔줘" (하늘만 바꾸려면 마스크를 쓰는 것이 안전합니다)
- "이 거실 사진의 마감재를 밝은 원목으로 바꿔줘. 벽·창·문과 큰 가구 위치는 그대로" (실내 사진)
- "이 영상 벽돌 무늬가 지글거려. 떨림 줄여 줘" (영상 떨림, [8.9](#89-video_steadypy-영상-떨림-줄이기). 새 대화에서 실제로 불리는지는 미확인. Claude Code 는 지시서·확인·`measure`(와 `topaz --check`), `still`·`topaz` 실행은 Codex/AGY)
- "이 영상에 '거실 리모델링' 제목 넣어 줘", "전·후 그림으로 비교 영상 만들어 줘" (영상 제목·비교, [8.10](#810-video_motionpy-영상-제목과-전후-비교). 안내 훅이 없어 안 불리면 `renderboss-motion` 을 이름으로 부르세요)
- "이 그림들로 유튜브 썸네일 시안 만들어 줘" (썸네일, [8.11](#811-thumb_makepy-썸네일-시안). 안 불리면 `renderboss-thumbnail` 을 이름으로 부르세요)

### 6.2 Claude가 물어보는 것

| 작업 | 필요한 정보 |
|---|---|
| 편집 | 원본 사진(작업 폴더에 있으면 파일 이름만 말해도 됩니다), **건드리면 안 되는 대상**(층수·창·입구·간판 등), **바꿀 것**, (선택) 마스크 |
| 실내인지 실외인지 | 실내면 지시문이 지키는 것이 달라집니다(`--space`). 자동으로 알아내지 않습니다 |
| 새 이미지 | 무엇을 그릴지, 비율(기본 16:9) |

AI 영상 생성·CAD/BIM·3D 요청이면 이 플러그인을 쓰지 않고 알려 줍니다(영상 떨림 줄이기는 [8.9](#89-video_steadypy-영상-떨림-줄이기)). 영상 제목과 전·후 비교는 [8.10](#810-video_motionpy-영상-제목과-전후-비교)입니다. 썸네일 시안은 [8.11](#811-thumb_makepy-썸네일-시안)입니다.

**사진 방식 고르기**

3D 화면이나 초안 그림을 사진처럼 바꿀 때, 작품(프로젝트)마다 **한 번** 어느 방식으로 할지 묻습니다. 그림 도구를 고르는 질문과 함께 묻고, **기본값은 없습니다**. 바꾸자고 하면 바꿉니다.

| 방식 | 지키도록 지시하는 것 | 알아 둘 대가 |
|---|---|---|
| 물건 그대로 (`keep_objects`) | 큰 가구와 컵·꽃병·책·화분 같은 작은 물건의 개수·위치·모양·색. 새 물건을 넣지 않기 | 사진 느낌이 조금 약할 수 있습니다 |
| 사진 느낌 우선 (`photo_first`) | 구조·카메라, 가구·붙박이·설비의 모양·구성·색, 물건의 개수·종류. 새 물건을 넣지 않기 | 이미 있는 작은 소품의 결·주름·잎 모양·놓인 느낌이 조금 달라질 수 있습니다. 창밖 풍경·하늘·유리 반사도 달라질 수 있습니다(외관은 배경·반사 제한 유지) |
| 실제 제품처럼 (`real_products`) | 물건의 자리·크기·개수·종류·바탕색, 건물·창·카메라·큰 가구 자리. 오려 붙인 자국 금지 | 단순하거나 상자 같은 가구·소품의 모양·구조·재질이 달라집니다(책은 표지·책등·낱장 결). 창밖 풍경·하늘·유리 반사도 달라질 수 있습니다(외관은 배경·반사 제한 유지) |

- 직접 물건을 넣거나 바꿔 달라고 하면 그 요청이 먼저입니다. 다만 '실제 제품처럼'의 오려 붙인 자국 금지와 창·층·건물 수 유지는 요청이 있어도 지시합니다. 이 방식으로 될 수 없는 요청(창·층·건물 수 바꾸기, 오려 붙이기 등)은 만들기 전에 '이 방식에서는 안 됩니다'와 대신 쓸 방법을 알리도록 절차서에 적었습니다. '사진 느낌 우선'과 '실제 제품처럼'은 카메라·구도를 원본대로 유지하라고 지시합니다.
- 3D 소품이나 선 책이 상자처럼 남는 것이 싫으면 '실제 제품처럼'을 고르세요. 모양까지 원본대로여야 하면 다른 두 방식을 쓰세요.

- 지시일 뿐 결과를 보장하지 않습니다. '물건 그대로' 시험(각 1장면)에서 실내는 21개 중 16개 그대로·5개 바뀜, 외관은 19개 중 18개 그대로·1개 바뀜, 낙엽이 새로 생겼습니다. v0.16.0 문장의 '사진 느낌 우선'은 실내 1장면에서 새 소품이 생기거나 의자 등받이·천장 환기구 모양이 바뀌어 0.16.1 에서 고쳤습니다. 고친 문장은 실내·외관에서 GPT·Antigravity 로 각 1장씩(총 4장) 만들어 눈으로만 비교했습니다. 가구·건물 형태는 유지됐고 새 독립 물건은 식별되지 않았습니다(작은 소품은 판정하지 못함). 어느 방식이든 결과를 열어 원본과 비교하세요.
- **'사진 느낌 우선'의 한계.** 조명 켜짐, 바닥 널 폭, 벽 색·재질, 화면처럼 보이는 판이 달라질 수 있습니다. 원본과 나란히 놓고 확인하세요. 물건·재료를 지켜야 하면 '물건 그대로'를 쓰세요(이것도 지시일 뿐이라 보장은 아닙니다).
- **'실제 제품처럼'의 한계.** 아직 실제 그림으로 시험하지 않았습니다(지시 문장만 자동 시험). 모양을 새로 그리게 하므로 물건의 자리·크기·개수·색이 함께 달라지거나 새 물건이 생길 수 있습니다. 결과를 열어 원본과 나란히 확인하세요.
- 한 번 묻는 것은 AI가 따르는 절차입니다. 코드는 `--photo-style` 없이 `--prepare --image` 를 하면 알림만 내고 계속합니다. 고른 값은 job·manifest 의 `photo_style` 에 남습니다.
- 하늘이나 재질처럼 일부만 고치는 일에는 묻지 않습니다.

**같은 공간의 컷 나란히 비교**

같은 공간의 결과 컷 2~6장을 한 장에 나란히 붙이고, 큰 가구와 소품의 모양·색·위치가 맞는지 표로 봅니다.

```
python scripts\cut_compare.py sheet --root "작업 폴더" --cuts out/01.png out/02.png --out side.png
python scripts\cut_compare.py table --root "작업 폴더" --record compare.json
```

- 같음·다름·못 봄은 **AI가 그림을 보고 적는 값**입니다. 도구는 물건을 보거나 판정하지 않고, 적지 않은 물건은 알지 못합니다.
- `table` 의 종료 코드: 0 = 적은 물건을 모두 맞춰 봤고 다름 없음, 1 = 다르다고 적은 물건 있음, 3 = 다름은 없지만 못 본 것이 있음, 2 = 판정하지 못함.
- 자동으로 다시 만들지 않습니다. 다시 만들 컷은 사용자가 고릅니다.
- 실제 그림으로는 아직 확인하지 않았습니다.

### 6.3 마스크 만들기

마스크는 **원본과 같은 크기**의 RGBA PNG 입니다. **투명한 곳은 고쳐도 되는 곳, 불투명한 곳은 그대로 둘 곳**입니다. 포토샵·GIMP 같은 그림 프로그램에서 만들 수 있습니다(각 프로그램의 조작은 이 문서에서 시험하지 않았습니다).

- 고칠 곳을 **투명하게 지우고** 원본과 같은 크기 그대로 **PNG**로 저장하세요. JPG는 투명한 부분을 저장하지 못해 마스크로 쓸 수 없습니다.
- 프로그램에 따라 맨 아래 "배경" 잠금 레이어는 지워도 투명해지지 않을 수 있습니다. 지운 곳이 회색·흰색 바둑판 무늬로 보이는지 확인하세요.
- 파일은 원본 사진과 같은 폴더에 두고, Claude에게 이름을 알려 주세요(예: "외관_마스크.png가 마스크야").

크기가 다르거나 투명도 정보가 없으면 `Mask dimensions must match the primary image`, `Mask must be RGBA: transparent pixels are editable` 같은 오류로 거절됩니다.

마스크를 만들기 어려우면 만들지 않아도 됩니다. 다만 건물 세부가 바뀔 수 있어 눈으로 확인해야 합니다([5장 8단계](#5-빠른-시작)).

### 6.4 단계별로 일어나는 일

아래는 Claude가 알아서 실행하는 순서입니다. 사용자가 직접 명령을 입력할 일은 없고, 말로 시키고 "한 번 확인"에 답하면 됩니다.

1. Claude가 `render_guard.py --prepare` 로 작업지시서(`…_job.json`, `…_prompt.txt`)를 만듭니다.
2. Claude가 도구와 소요 시간·사용량을 말하고 **한 번 확인**합니다. 절차서는 동의 전에 그림 도구를 부르지 않도록 정해 두었습니다. 스크립트(`--prepare`, `--check`, `--finalize`)는 그림 도구를 직접 부르지 않아 동의 없이 해도 됩니다. Claude가 실제 대화에서 이 순서를 지키는지는 실제 세션으로 확인하지 못했습니다([`generators.md`](skills/renderboss/generators.md)).
3. 고른 도구가 그림을 그립니다.
   - Codex·Antigravity: [`generators.md`](skills/renderboss/generators.md)의 명령과 공통 규칙을 쓰고, 지시문은 작업지시서의 `prompt_file` 내용을 그대로 씁니다(이미지는 원본 1번, 참조 2번~). 도구를 **새로 실행**하며, 이미 열려 있는 다른 대화창에는 보내지 않습니다.
   - ComfyUI: `comfy_connector.py --check` 로 연결을 확인합니다. 꺼져 있으면(연결 실패를 뜻하는 숫자 3으로 끝납니다) **자동으로 켜지 않고** 켜 달라고 안내합니다. 켜져 있고 동의했으면 `--run` 으로 올립니다(그래픽카드 메모리 약 22GB를 약 2분 씁니다). 기본 주소는 `http://127.0.0.1:8188` 입니다.
4. Claude가 `render_guard.py --finalize` 로 결과를 검증합니다. 마스크가 있으면 마스크 밖을 원본 그대로 되돌리고 안쪽 색을 둘레에 맞춘 뒤, 실제 크기를 재고, 기록 파일을 만듭니다.
5. `renderboss-reviewer` 가 원본과 결과를 눈으로 비교해 보고합니다. 검수 전에는 "건물 형태 보존"을 단정하지 않습니다. v0.21.0 부터는 받침·겹침·방향과 원본 대비 그림자 방향·길이도 점검합니다.

### 6.5 결과 파일 읽는 법

아래 이름은 예시이며 실제 이름은 Claude가 정합니다. `--prefix` 를 `library`, 첫 시도(`--attempt 1`)라면 `--out-dir`(기본 `outputs/renderboss`) 안에 이렇게 생깁니다.

| 파일 | 무엇인가요 |
|---|---|
| `library_attempt1_job.json` | 작업지시서(설정 기록) |
| `library_attempt1_prompt.txt` | 그림 도구에 줄 지시문 |
| `library_attempt1_raw.png` | (ComfyUI만) ComfyUI가 그린 원본 그림 |
| `library_attempt1_gpt.png` | **최종 결과.** 이름의 `gpt` 는 옛 이름의 흔적이며, 어떤 도구로 만들었든 최종 결과 파일입니다. |
| `library_attempt1_manifest.json` | 검증 기록(크기, 비율 통과 여부, 마스크 적용 여부, `errors`) |
| `_previews/…jpg` | 작게 줄인 미리보기 |

같은 `--prefix` 와 `--attempt` 는 다시 쓸 수 없습니다(덮어쓰기 방지). 다시 할 때는 Claude가 시도 번호를 하나 올려 새 파일(`…_attempt2…`)로 만듭니다(직접 하려면 `--attempt 2` 로 올리거나 이름을 바꿉니다).

## 7. 설정 방법

**[일반 사용자]** 아래 설정은 모두 **선택**입니다. 아무것도 바꾸지 않으면 표의 기본값으로 동작하며, 그대로 써도 문제없습니다. Claude에게 말로 시키면 필요한 값은 Claude가 채웁니다. **[개발자·관리자]** 명령에 옵션을 직접 붙일 때 이 표를 쓰세요.

| 설정 | 방법 | 기본값 |
|---|---|---|
| ComfyUI 주소 | `--comfy-url 주소` 또는 환경변수(윈도우가 기억해 두는 설정값) `RENDERBOSS_COMFY_URL` | `http://127.0.0.1:8188` |
| ffmpeg 위치 | `--ffmpeg 절대경로` 또는 환경변수 `RENDERBOSS_FFMPEG`. 파일 이름은 `ffmpeg.exe` 이고 작업 폴더·입력 파일 폴더 밖이어야 합니다 | 없음(`duration`·`sheet`·`compare` 에 필요) |
| 다른 PC의 ComfyUI | `--allow-remote` 를 직접 붙임 (아래 경고 참고) | 꺼짐(이 PC 주소만 허용) |
| 결과 폴더 | `--out-dir 폴더` (명령을 실행한 폴더 기준) | `outputs/renderboss` |
| 파일 이름 앞부분 | `--prefix 이름` (영문·숫자·`_`·`-` 만, 첫 글자는 영문 또는 숫자) | `render_guard` |
| 시도 번호 | `--attempt 숫자` (1 이상) | 1 |
| 비율 | `--aspect-ratio` (`auto`, 1:1, 2:3, 3:2, 3:4, 4:3, 4:5, 5:4, 9:16, 16:9, 21:9). 마스크 편집에서는 `auto` 로 두세요(원본과 다른 비율을 직접 정하면 결과는 저장되지만 `aspect_ratio_pass` 가 `false` 가 됩니다) | `auto` (새 그림은 16:9) |
| 해상도 요청 | `--resolution` (`native`, `1K`, `2K`) | `2K` (보장하지 않음) |
| 미리보기 | `--preview-max-edge`(128 이상), `--preview-quality`(20~95), `--no-preview` | 960, 72 |
| ComfyUI 단계 수 | `--steps` (1~150) | 30 |
| ComfyUI 대기 시간 | `--timeout 초` | 900 |
| ComfyUI 모델 지정 | `--unet 모델이름` (ComfyUI가 보여 주는 이름 그대로) | 자동 탐색(Q6_K 우선) |
| 무작위 값 고정 | `--seed` (0~4294967295) | 자동 |
| Pillow 자동 설치 끄기 | `--init --no-install` | 켜짐 |

ComfyUI를 8188이 아닌 다른 번호(예: 8190)로 켠 경우에만 필요합니다. 환경변수 예 (PowerShell, **현재 창에서만** 적용되므로 같은 창에서 `claude` 를 실행해야 합니다):

```
$env:RENDERBOSS_COMFY_URL = "http://127.0.0.1:8190"
```

계속 쓰려면 Windows 설정의 "환경 변수"에서 사용자 변수 `RENDERBOSS_COMFY_URL` 을 만드세요.

**다른 PC의 ComfyUI**를 쓰려면 `--allow-remote`를 붙여야 합니다. 기본값은 `127.0.0.1`, `localhost`처럼 이 PC를 가리키는 주소만 허용합니다. 사용자 이름·비밀번호가 든 주소와 HTTP 이외의 방식은 거부합니다. 원격 주소를 허용하면 표준 오류에 경고를 표시하고 작업을 계속합니다. 사진과 지시문은 **암호화 없이** 전송됩니다. 신뢰할 수 있는 사설망에서만 쓰고 민감한 자료는 보내지 마세요.

## 8. 명령어 모음

**[개발자·관리자]** 명령은 저장소(또는 설치된 플러그인) 폴더에서 실행합니다. 설치된 폴더 위치는 `claude plugin list --json` 의 `installPath` 입니다. Windows에서 `python` 이 열리지 않으면 `py -3` 을 쓰세요. 경로에 공백이 있으면 큰따옴표로 감쌉니다.

### 8.1 render_guard.py (준비·검증)

| 명령 | 하는 일 |
|---|---|
| `python scripts/render_guard.py --init` | 점검(Pillow 확인, 없으면 설치). `--no-install` 로 설치 방지 |
| `python scripts/render_guard.py --list-formats` | 지원 비율·해상도와 기본값 출력 |
| `python scripts/render_guard.py --summarize-sends <폴더> [--limit N]` | 폴더 아래의 `*manifest*.json` 을 읽기만 합니다. 외부 전송 계획(planned) 합계, 계획을 알 수 없는 개수, 전송 결과가 "unknown" 인 개수(둘은 따로 셉니다), manifest 개수, 읽지 못한 파일 목록을 JSON 으로 출력합니다. 찾은 manifest 가 `--limit N`(기본 1000)보다 많으면 **처음 N개만 읽고**, 경고를 더하며, `complete` 는 false 입니다(종료 코드는 0). 폴더 링크·접근 거부 등으로 일부만 집계됐을 때도 `complete` 는 false 입니다. planned 는 0 이상 1,000,000 이하 정수만 합산하고, 그 밖의 값은 계획을 알 수 없는 것으로 따로 셉니다. `external_sends` 기록 자체가 없는 manifest 는 이와 별도로 세어 알려 줍니다. 아무것도 전송·생성·실행하지 않고 원본 이미지도 건드리지 않습니다. `--limit`·`--no-install`·`-h`/`--help` 외 옵션과 함께 쓰면 종료 2입니다. |
| `python scripts/render_guard.py --prepare --image "원본" [참조…] [--mask "마스크"] --locked-subject "…" --style "…" --out-dir 폴더 --prefix 이름` | 편집용 작업지시서 만들기(편집은 `--locked-subject` 와 `--style` 또는 `--prompt` 필요) |
| `python scripts/render_guard.py --prepare --prompt "…" --aspect-ratio 16:9 --out-dir 폴더 --prefix 이름` | 새 이미지용 작업지시서 만들기 |
| `--prepare` 에 덧붙일 수 있는 설명 | `--edit-area "…"`(고칠 부분), `--keep-text "…"`(그대로 보여야 하는 간판 글자), `--extra "…"`(추가 요구), `--avoid "…"`(피할 것) |
| `--prepare` 에 덧붙일 수 있는 참고 이미지 용도: `--ref-role` (참고 이미지 수만큼 반복) | 참고 이미지의 용도: `lighting`·`mood`·`material`(`color`는 `material`). `--ref-take`·`--ref-avoid`·`--ref-source`·`--ref-license` 로 가져올 점·피할 점·출처·사용 조건도 적습니다. 건물 형태·카메라는 원본(이미지 1)이 우선입니다. |
| `--prepare` 에 덧붙이는 `--size 가로x세로` | 정확한 픽셀 크기 요청(예: `2528x1696`). 만든 뒤 확인만 하며 보장하지 않습니다. 한쪽 변은 3840 이하, 가로·세로 모두 16의 배수, 긴 변이 짧은 변의 3배 이하, 전체 화소 655,360~8,294,400 이어야 하고, 만든 그림 크기가 다르면 그림은 저장되지만 `errors` 에 이유가 적히고 종료코드 2가 됩니다. 마스크 편집에서는 원본과 같은 크기여야 하고, `--aspect-ratio` 와 비율이 다르면 거절됩니다. |
| `--prepare` 에 덧붙이는 `--space interior` 또는 `--space exterior` | `interior`(실내): 벽·창·문·기둥·천장, 시점, 큰 가구 위치를 지키라고 적습니다. 마감재·가구 세부·소품·사람의 자세와 표정은 바뀔 수 있습니다. `exterior` 이거나 생략하면 전과 같은 지시문입니다. 지시는 부탁일 뿐이라 결과는 눈으로 확인하세요 |
| `--prepare` 에 덧붙이는 `--landmarks 파일` | 위치를 고정할 지점 목록. 글 파일에 한 줄에 하나씩 `이름: x=12.5%, y=40%`(원본 기준 %)로 적으면 지시문에 그대로 두라고 적힙니다 |
| `--prepare`·`--finalize` 의 `--engine 이름` | 그림을 그린 도구 이름을 작업 파일·기록 파일에 적습니다. `--prepare` 때 안 주면 작업 파일에 "아직 기록 안 됨"(`generator not yet recorded`) 문구가 들어갑니다. `--finalize` 때 안 주면 작업 파일에 적힌 이름을 이어받습니다(예: `--prepare --engine Codex` 였다면 `Codex`). 이름이 없으면 `unknown` 입니다(Codex판은 `Codex built-in image_gen`). |
| `--finalize` 의 `--generated-image 그림` | 원본 크기로 되돌리기 전에 그림 도구가 낸 PNG. 크기와 그림을 비교에 씁니다 |
| `--finalize` 의 `--generated-size 가로x세로` | 그 PNG가 없을 때 그림 도구가 낸 크기만 알려 줍니다. 둘을 서로 다른 값으로 주면 거절됩니다 |
| `python scripts/render_guard.py --finalize --job "…_job.json" --output "받은_그림"` | 결과 검증·마스크 합성(밖은 원본, 안쪽은 색 맞춤과 가장자리 섞기)·기록 파일 만들기 |
| `python scripts/render_guard.py --preview-only --image "그림"` | 미리보기만 만들기 |
| `python scripts/render_guard.py --send-copy --image "그림" [참조…] [--mask "마스크"] --out-dir 폴더 --prefix 이름` | 다른 AI 에게 넘기거나 열어 보일 사본 만들기(숨은 정보 제거, 원본은 그대로). `폴더/이름_send/` 에 저장하며 같은 이름은 다시 쓰지 않습니다. `--prepare` 는 이 사본을 자동으로 만들어 작업 JSON 의 `send_images` 에 적습니다 |

### 8.2 comfy_connector.py (ComfyUI 연결)

| 명령 | 하는 일 |
|---|---|
| `python scripts/comfy_connector.py --check` | ComfyUI가 켜져 있는지 확인 |
| `python scripts/comfy_connector.py --run --job "…_job.json" [--steps 30] [--seed N]` | 작업을 올려 `…_raw.png` 받기(동의한 뒤에만) |

### 8.3 종료코드

| 번호 | 뜻 |
|---|---|
| 0 | 성공 |
| 1 | Pillow가 없거나 자동 설치에 실패해 멈춤(`Pillow is missing…` 안내). `--init` 을 실행하거나 `python -m pip install -r requirements.txt` 를 실행하세요 |
| 2 | 입력이 잘못됐거나 검증에 걸림(오류문이 마지막 줄에 나옴). 마스크 없는 편집의 결과가 비율 검사에서 걸린 경우에는 파일이 남고 `errors` 에 이유가 기록되며, 마스크 편집에서 걸리면 파일이 만들어지지 않음 |
| 3 | (`comfy_connector.py`) 지정한 주소의 ComfyUI에 연결할 수 없음 |

`scripts/builtin_guard.py` 는 `render_guard.py` 가 쓰는 내부 모듈입니다(`--prepare`·`--verify`). 직접 실행할 필요는 없습니다.

### 8.4 Claude Code 쪽 명령

| 명령 | 하는 일 |
|---|---|
| `claude plugin list` | 설치된 플러그인 목록 |
| `claude plugin validate .` | 플러그인 꾸러미(매니페스트·스킬·에이전트) 검사 (저장소 폴더에서) |
| `claude plugin update` / `disable` / `enable` / `uninstall` `sodam-renderboss` | [4.4](#44-업데이트-끄기-제거) 참고 |

### 8.5 retouch_check.py (보정 확인)

보정 전 그림과 보정 후 그림을 견주어 **건물 모양(선)이 바뀐 것 같은지** 알려 주는 도구입니다. 결과는 "형상 바뀜 의심" 표시일 뿐 판정이 아니며, 눈으로 보는 확인을 대신하지 않습니다. 그림을 만들거나 고치지 않고, 어떤 명령도 파일을 쓰지 않습니다(파이썬이 남기는 컴파일 캐시 `__pycache__` 도 만들지 않습니다). 외부 생성 서비스나 다른 곳으로 보내지 않으며 그림은 읽기만 합니다(네트워크 공유 폴더를 작업 폴더로 쓸 수 있고, 거기서는 읽기만 합니다). 결과는 화면에 JSON 한 줄로 나오며, 필요하면 화면 내용을 직접 저장하세요. 다른 도구의 아이디어만 참고했고 코드는 복사하지 않았다는 것이 개발자의 설명입니다.

| 명령 | 하는 일 |
|---|---|
| `python scripts/retouch_check.py compare --original 전.png --result 후.png [--edge-limit 0~1000] [--area-limit 0~1000]` | 두 그림을 견주어 "못 찾음" 또는 "의심"을 JSON 한 줄로 출력. 한도는 숫자만 쓰는 천분율이고 기본은 선 150(15%)·면적 100(10%) |
| `python scripts/retouch_check.py preflight --requests 요청.json` | 묶음 요청(최대 50개)이 모두 준비됐는지만 확인 |
| `python scripts/retouch_check.py run --requests 요청.json` | 준비 확인을 단계마다 모든 요청에 대해 다시 하며 확인만 하고 기록. 규칙이 하나라도 깨지면 그 단계를 기록하기 전에 멈춤. 그림도 폴더도 만들지 않음 |

공통 옵션은 `--root`(작업 폴더, 기본 `.`) 하나뿐입니다. 아무 폴더나 줄 수 있고(네트워크 폴더도 되지만 링크는 안 됨), 그 아래의 다른 경로는 짧은 상대 경로여야 합니다(드라이브 문자·서버 이름·`..` 없음). 파일을 쓰는 옵션은 없고, 필요하면 화면 내용을 직접 저장합니다.

| 종료 코드 | 뜻 |
|---|---|
| 0 | 정상(못 찾음, 또는 준비됨·확인 끝) |
| 1 | 의심, 준비 안 됨, 단계 중단 |
| 2 | 입력 거부나 실패(고정 문장 한 줄, 입력한 값은 되풀이하지 않음) |
| 3 | 비교하지 않음(두 그림의 크기나 비율이 다름) |

두 그림에 선이 하나도 없으면(예: 전체 흰색 ↔ 전체 검정) 판정은 "못 찾음"(종료 0)이지만 노트에 `no_edges_to_judge`(윤곽 없음, 판정 근거 부족)가 붙습니다. '문제 없음'이 아니라 '판단할 근거가 없음'으로 읽고 눈으로 확인하세요.

판단 방법, 실제 실행 결과, 놓치는 경우, 읽는 그림의 한도는 [CHANGELOG 0.5.0](CHANGELOG.md)에 있습니다.

### 8.6 render_gate.py (렌더 확인)

그림을 만든 뒤 **눈으로 어디를 봐야 할지 알려 주는 참고 도구**입니다. 원본과 결과 그림의 크기를 기록하고, 크게 늘어났는지·가로세로 모양이 달라졌는지·같은 무늬가 반복되는지·빈 면이 많은지를 표시합니다. `check`·`review` 의 결과는 표시일 뿐 판정이 아니고, 어떤 것도 막지 않습니다. 영상에 넣기 전 확인(`video-check`)만 준비가 안 되면 종료 코드 1 이나 2 를 냅니다. 그림을 만들거나 고치지 않고, 어떤 명령도 파일을 쓰지 않으며(파이썬이 남기는 컴파일 캐시 `__pycache__` 도 만들지 않습니다), 외부 생성 서비스나 인터넷으로 아무것도 보내지 않습니다(코드가 네트워크 모듈을 쓰지 않습니다). 그림은 읽기만 합니다. 공유 폴더(UNC)나 원격 폴더 읽기는 운영체제가 처리하며, 개발 PC에서 확인하지 못했습니다(미확인). 결과는 화면에 JSON 으로 나오며, 필요하면 화면 내용을 직접 저장하세요.

| 명령 | 하는 일 |
|---|---|
| `python scripts/render_gate.py check --requests 요청.json [--enlarge-limit 1000~10000]` | 항목마다 원본·결과 그림의 크기, 늘어난 배율, 반복무늬·빈 면 점수, 만든 그림(썸네일 등)의 실제 크기를 출력. `--enlarge-limit` 는 숫자만 쓰는 천분율이고 기본은 1250(1.25배) |
| `python scripts/render_gate.py review --template 3` | 항목 개수 N(1~50, 숫자만)을 주면 1~N번 항목의 "검토 요청" 상태 빈 기록 양식을 출력 |
| `python scripts/render_gate.py review --record 기록.json` | 직접 적은 검토 기록이 규칙에 맞는지 확인하고, 번호를 붙여 그대로 되돌려 출력 |
| `python scripts/render_gate.py review --record 기록.json --of 3` | 위와 같고, 항목 총수(N=1~50)를 함께 주면 검토 기록이 아직 없는 항목 수(`unreviewed_total`)를 세어 줌. `--of` 가 없으면 그 수는 `null`(0 과 다름) |
| `python scripts/render_gate.py video-check --root 작업폴더 --cuts cuts.json --record reviews.json` | 영상에 넣을 그림 목록과 검토 기록을 읽어, 모두 준비됐는지 확인(아래 [영상에 넣기 전 확인](#영상에-넣기-전-확인-video-check)) |

`--root`(작업 폴더, 기본 `.`)로 아무 폴더나 줄 수 있고(링크는 안 됨), 그 아래의 다른 경로는 짧은 상대 경로여야 합니다(드라이브 문자·서버 이름·`..` 없음). 공유(UNC)·원격 폴더 읽기는 운영체제가 처리하며 개발 PC에서 미확인. 요청 파일은 이런 모양입니다(`version` 은 1, 항목은 1~50개, `id` 는 소문자·숫자·`-`·`_` 만 32자까지, `result` 와 `derived` 는 없어도 됩니다). `id` 는 검사와 겹침 확인에만 쓰고 결과에는 다시 찍지 않습니다. 결과에서 항목은 요청 목록의 순번(1부터)으로 부릅니다.

```json
{"version": 1, "items": [
  {"id": "view-a", "original": "전/a.png", "result": "후/a.png",
   "derived": [{"kind": "thumbnail", "path": "후/a_thumb.png", "size": [320, 180]}]}
]}
```

`check` 가 항목마다 보여 주는 것:

| 보는 것 | 표시 | 기준 |
|---|---|---|
| 같은 파일을 결과로 냄 | `result_is_original` | 원본과 결과의 내용이 완전히 같음 |
| 많이 늘어남 | `enlarged` | 사진에 찍힌 방향(EXIF)대로 돌린 뒤 크기를 견줘, 기본 1.25배를 **넘으면** 표시(정확히 1.25배는 표시 안 함). 줄어든 것은 표시 안 함 |
| 가로세로 모양이 달라짐 | `aspect_changed` | 모양 차이가 2%를 넘음. 이때는 배율을 계산하지 않음 |
| 같은 무늬가 반복됨 | `…_grid_repeat` | 반복무늬 점수 500(천분율) 이상. 8~64 픽셀 간격의 반복만 봄. 힌트는 기준값 **이상**에서, 확대 표시만 한도를 **넘을 때** 뜹니다 |
| 빈 면이 많음 | `…_mostly_empty` | 빈 면 점수 700(천분율) 이상 |
| 만든 그림이 적은 크기와 다름 | `derived_mismatch` · `derived_missing` | `thumbnail`(썸네일)·`before_after`(전후 비교)·`vertical_crop`(세로 자르기)를 실제 파일로 열어 크기를 확인: 맞음 `ok`, 다름 `mismatch`, 파일 없음 `missing`, 못 읽음 `unchecked`(항목당 최대 8개). 선언한 파일이 없거나 못 읽으면 읽지 못한 그림으로도 세어 종료 코드 1 |
| 사람이 찍혔는지 | `person` | 판단하지 않고 언제나 `unknown` |

점수와 표시(소견)만으로는 종료 코드가 바뀌지 않습니다. 소견이나 문제가 하나라도 있는 항목은 `needs_other_eyes`(다른 눈이 볼 것)와 `review_requested`(검토 요청) 상태가 됩니다.

| 종료 코드 | 뜻 |
|---|---|
| 0 | 모든 그림을 읽고 끝남. 소견(`enlarged` 등 표시)만 있으면 0 입니다 |
| 1 | 어떤 그림을 못 읽음(없음·그림 아님·알파 없는 16비트 회색(`depth`)·CMYK(`color`) 같은 거부·경로 규칙 위반·선언한 만든 그림이 없음 등). 그 항목만 문제로 적고 나머지는 계속 확인. `derived_missing` 은 소견이면서 문제라 1 입니다 |
| 2 | 요청이 거부되거나 실패(고정 문장 한 줄, 입력한 값은 되풀이하지 않음). 요청 파일이 틀렸거나 한도를 넘었을 때 |

`review` 는 사람이나 다른 AI 가 본 결과를 **적어 둔 것을 규칙에 맞게 정리**할 뿐입니다. 기록 한 줄은 `item`(항목 번호: 1~50의 정수, `check` 결과의 항목 번호와 같은 번호를 쓰세요)·`state`(상태)·`model`(누가)·`verdict`(판정) 네 칸입니다. 모든 기록에 `item`·`state`·`model`·`verdict` 네 칸이 모두 있어야 하며, `review_requested` 도 `model`·`verdict` 를 `null` 로 써야 합니다(칸이 빠지면 거부). `review` 의 오류 문장(명령줄 인자 오류 포함)은 모두 `review:` 로 시작합니다.

| 상태 | `model` | `verdict` |
|---|---|---|
| `review_requested`(검토 요청) | 비움 | 비움 |
| `review_recorded`(검토 기록됨) | `claude` `codex` `antigravity` `gemini` `gpt` `other` 중 하나 | `pass` `fail` `needs_eyes` 중 하나 |
| `human_confirmed`(사람 확인) | 비움 | `pass` `fail` `needs_eyes` 중 하나 |

기록은 한 번에 150줄까지이고, 같은 항목·상태·모델을 두 번 적을 수 없습니다. 단, 선택 칸 `sha256`(그림 파일의 지문, 소문자 64자)을 적은 줄은 상태·모델·`sha256` 이 모두 같을 때만 겹침입니다. 기록 번호(`review_id`)는 도구가 1부터 붙이며 직접 적으면 거부됩니다. **기록은 입력한 값일 뿐입니다.** 누가 실제로 봤는지, 봤는지 안 봤는지 도구는 알 수 없고, 아무것도 저장하지 않으며, `review` 에서는 어떤 판정도 아무것도 막지 않습니다.

**선택 칸 `unseen` (못 본 것 적기).** 검토 기록 한 줄에 `unseen` 목록을 덧붙이면 "직접 본 것"과 "못 본 것"을 나누어 적을 수 있습니다. 목록은 최대 8개이고 아래 코드만 받습니다. 이 칸은 그림 검토 전용이며, 이 코드를 썼다고 영상·소리 검수가 된 것은 아닙니다.

| 코드 | 뜻 | 묶음(`what`) | 본 정도(`how`) |
|---|---|---|---|
| `not_opened` | 그림을 열지 않았음 | `image` | `not_checked` |
| `region_not_viewed` | 일부 영역을 보지 않았음 | `region` | `viewed`(일부만 봄) |
| `text_unreadable` | 글자를 읽지 못했음 | `text` | `viewed`(일부만 봄) |
| `detail_too_small` | 세부가 너무 작아 못 봤음 | `image` | `viewed`(일부만 봄) |
| `mask_inside_unchecked` | 마스크 안쪽을 확인하지 못했음 | `mask` | `viewed`(일부만 봄) |
| `reference_not_opened` | 참조 그림을 열지 않았음 | `reference` | `not_checked` |
| `measured_only` | 눈이 아니라 숫자(도구 측정)로만 봤음 | `image` | `measured_only` |
| `tool_unavailable` | 볼 도구가 없었음 | `image` | `not_checked` |
| `unknown_value` | 위 목록에 없는 값 | `image` | `not_checked` |

- **미확인이 하나라도 있으면 "전부 통과" 같은 문구를 쓰지 않습니다.** 맨 위 문장은 "미확인 N건 남음, 사용 전 확인 필요"로 시작합니다. 적힌 미확인이 없고 `coverage` 가 `none_recorded` 일 때만 "적힌 미확인 없음"이라고 쓸 수 있습니다. 이것은 "적힌 빈틈이 없다"는 뜻이지 "빈틈이 없다"는 증거가 아닙니다.
- **결과 칸 `unseen_report`.** `unseen_total`(도구가 항목·이유 쌍마다 센 미확인 수), `unreviewed_total`, `contradictions_total`, `coverage`, `unseen_items`(번호·묶음·이유·본 정도)가 들어 있습니다. 기록마다 `reviews[].unseen` 도 있고, 적지 않으면 `[]` 입니다.
- **`coverage` 값은 `incomplete`·`none_recorded`·`scope_unknown` 셋뿐이며 "완료(complete)" 값은 없습니다.** 미확인·검토 안 한 항목·모순이 하나라도 있으면 `incomplete`, 하나도 없고 전체 개수를 모르면 `scope_unknown`, 하나도 없고 전체 개수를 알면 `none_recorded` 입니다.
- **`unreviewed_total`(아직 검토 기록이 없는 항목 수).** `review --record 기록.json --of 3` 처럼 항목 총수 N(1~50)을 줄 때만 숫자이고, 줄 때는 1~N번 중 `review_recorded`·`human_confirmed` 기록이 없는 항목 수입니다. `--of` 가 없으면 `null` 이며 **`null` 은 0 과 다릅니다**("모른다"는 뜻). `--of` 는 `--template` 과 함께 쓸 수 없고, 기록의 항목 번호가 N 보다 크면 거부됩니다(종료 2).
- **모순 목록 `contradictions`.** `unseen_report` 밖의 별도 칸이며 정본이 아닌 참고용입니다. 통과(`pass`)인데 미확인이 있으면 `pass_with_unseen`, 통과인데 `measured_only` 가 있으면 `measured_only_with_pass` 로 보여 줍니다. 거부하지는 않습니다.
- **거부와 세는 법.** 아직 받지 않는 예약 코드 4개(`video_not_played`·`audio_not_heard`·`frames_not_sampled`·`drawing_unread`)는 거부합니다(종료 2). 알려진 코드를 두 번 적거나 목록이 아닌 값도 거부합니다. 그 밖의 목록에 없는 문자열은 거부하지 않고 몇 개를 적어도 기록마다 `unknown_value` 한 건으로만 세며(같은 문자열을 되풀이해도 한 건), 적은 원문은 출력에 보여 주지 않습니다.
- 목록이 비어 있다고(미확인이 없다고) 모든 것을 봤다는 증거는 아닙니다. 적은 사람이 빠뜨렸을 수 있고 도구는 알 수 없습니다.

한도: 요청 파일과 출력은 각각 256 KiB, 한 번에 읽는 파일은 요청 파일을 포함해 400개, 그림 한 장 32 MiB, 한 명령 합계 512 MiB, 1200만 화소, 한 변 8~8192 픽셀, PNG·JPEG·WEBP 한 장짜리 8비트 그림을 읽습니다. 16비트 PNG 중 알파 없는 회색(PNG 유형 0)만 거부하고, RGB·회색+알파·RGBA(유형 2·4·6)는 8비트로 낮춰 받습니다. 거부 이유는 알파 없는 16비트 회색 PNG 와 정수·실수 모드 그림은 `depth`(자릿수), CMYK·YCbCr·LAB·HSV 그림은 `color`(색 방식) 이유로 거부합니다. 결과 쪽 그림이면 `result_depth`·`result_color`, 원본이면 `original_depth`·`original_color` 입니다. 경로는 240자 이하입니다.

**꼭 알아 둘 한계**

- 점수는 **참고용**입니다. 점수나 표시(소견)만으로는 작업을 막지 않고 종료 코드도 안 바뀌며, 표시가 없다고 안전하다는 뜻도 아닙니다. 통과해도 눈으로 확인하세요.
- 빈 면 700 은 "눈으로 보세요" 수준의 힌트입니다. 아무것도 없는 하얀 그림도 가장자리를 무늬로 세는 효과 때문에 약 886(이 문서 작성 때 시험에서는 914)이 나오고, 단순한 장면은 700 을 넘기도 합니다.
- 반복무늬는 8~64 픽셀 간격만 봅니다(100 픽셀 간격 타일은 못 찾음). 줄여서 보는 그림이 가로세로 140 픽셀보다 작거나 너무 밋밋하면 반복무늬 점수를 계산하지 않습니다.
- 사람이 찍혔는지는 판단하지 않습니다(`person` 은 언제나 `unknown`).
- 공유 폴더(UNC)나 원격 폴더 읽기는 운영체제가 처리하며, 개발 PC에서 확인하지 못했습니다(미확인). 외부 생성 서비스로 보내지 않는 것은 코드로 확인한 것이라 별개의 말입니다.
- Windows 에서는 검사한 폴더가 도중에 옮겨지거나 바뀌지 않게 열어 둡니다. 다른 운영체제에서는 폴더의 신원만 확인하고 이동은 막지 못하며, 이 부분은 실행해 확인하지 못했습니다(미확인).

시험 그림으로 실제 실행한 값(각 판에서 같은 결과): 640×360 그림을 800×450 으로 키우면 정확히 1.25배라 표시 없음, 806×453 은 `enlarged`, 모양이 652×360 이면 허용, 653×360 이면 `aspect_changed`, 16 픽셀 타일을 깔면 반복무늬 1000 으로 `grid_repeat`. 판단 방법과 시험 결과는 [CHANGELOG 0.6.0](CHANGELOG.md)에 있습니다.

#### 영상에 넣기 전 확인 (video-check)

영상을 만들기 전에 "이 그림들, 검수가 끝났나?"를 확인합니다. 파일 두 개를 작업 폴더에 둡니다.

```text
cuts.json    {"version":1,"cuts":[{"image":"out/01.png","space":"interior","representative":true},
                                  {"image":"out/02.png","space":"interior"}]}
reviews.json {"version":1,"reviews":[{"item":1,"state":"human_confirmed","model":null,"verdict":"pass",
                                      "sha256":"<01.png 의 sha256>"},
                                     {"item":2,"state":"review_recorded","model":"claude","verdict":"pass",
                                      "sha256":"<02.png 의 sha256>"}]}
```

- **컷 목록.** 1~50개. 컷 번호는 목록 순서(1부터)이고, 검토 기록의 `item` 이 이 번호입니다. `image` 와 `space`(`interior`·`exterior`)는 꼭 적습니다. 영상에 실제로 들어갈 그림을 **빠짐없이 순서대로** 적으세요.
- **통과 기록.** `verdict` 가 `pass` 이고 `sha256` 이 지금 파일과 같아야 합니다. 그림이 바뀌면 다시 확인해야 합니다. `sha256` 은 `check` 출력이나 `video-check` 출력에서 옮겨 적습니다. `unseen` 에 "열지 않음" 같은 코드가 있으면 통과로 세지 않습니다.
- **사람이 크게 나오는 대표 그림.** 그런 장면이 있으면 그 컷에 `representative_people: true` 를 적습니다. 이 컷도 사람이 직접 보고 확인한 기록이 있어야 통과합니다. 아래 "종류마다 1장"과는 따로 셉니다. `representative` 와 함께 적어도 되며, 그 컷은 `representative` 로 대표 1장이 되고 사람 확인은 그대로 필요합니다. 대표 그림들의 확인은 한 번에 모아 받으세요(안내 문구일 뿐, 코드가 확인하지 않습니다).
- **그 밖의 선택 칸.** 컷의 `lens_mm`(렌즈 넓이, 35mm 환산 숫자. 작을수록 넓게 찍힘), `lens_reason`(그 렌즈를 쓴 이유), 맨 위의 `people_none_reason`(사람 장면이 없는 이유). 적어 두는 칸입니다. 도구는 이 값을 판정하거나 알려 주지 않습니다.
- **버전 주의.** 위 새 칸이 든 파일은 옛 판(Claude·Codex 0.15.0, Antigravity 0.14.0 보다 낮음)이 거절합니다(종료 코드 2).
- **대표컷.** 종류(실내·실외)마다 `representative: true` 를 정확히 1장 정합니다. 대표컷은 이 파일에 대해 인정된 사람 합격 기록(`human_confirmed`)이 있어야 합니다. 나머지는 AI 통과 기록으로도 되며, 이 파일에 대해 인정된 사람 합격 기록이 없는 컷은 `ai_only` 에 따로 적힙니다.
- **결과.** 종료 코드 **0** 전부 준비됨, **1** 준비 안 된 컷 있음(이유는 화면의 `reason`), **2** 판단 못 함(파일이 없거나 형식이 틀림). **0 일 때만 진행하세요.**
- **AI 는 `human_confirmed` 를 사용자가 직접 봤다고 말한 그림에만 적어야 합니다.**

<a id="막지-않고-알려-주는-것-0150"></a>

#### 막지 않고 알려 주는 것

그림을 준비하고 마무리할 때(`render_guard.py`) 아래를 알려 줍니다. **알림일 뿐, 작업을 막지 않습니다.**

- **참고 사진이 빠졌을 때.** 작업 파일(job)의 `reference_roles_missing` 에 재질(`material`)·빛(`lighting`) 참고 사진 중 없는 것이 적힙니다. 사진을 붙여도 `--ref-role` 로 용도를 적지 않으면 없는 것으로 적힙니다. 준비 때 화면 경고(stderr)로도 나옵니다.
- **빛 설명이 서로 어긋날 때.** `light_conflict`(충돌)는 도구가 알아보는 정해진 형태일 때만 `true` 입니다. 적은 글이 빛 낱말과 몇 가지 군말(빛·조명 등)뿐일 때입니다(예: `늦은 오후, 중립광`). 다른 말이 섞인 글에서 어긋날 수 있는 짝이 보이면 `light_check_needed`(확인 필요)이고, 목록에 없는 말은 놓칠 수 있습니다. 원본을 참고 사진 없이 고치거나 참고 사진 용도가 재질뿐이면 기본 중립광 문구가 붙습니다. 이때 "노을"이라고만 적어도 알림이 뜰 수 있습니다.
- **결과가 원본보다 작을 때.** 원본을 고친 작업의 결과 기록(manifest)에 `result_smaller_than_source` 가 `true` 로 남습니다. `"unknown"` 은 알 수 없다는 뜻입니다.
- **한계.** 빛 판정은 정해 둔 한국어·영어 낱말만 보고, 그림은 보지 않습니다. `false` 여도 어긋남이 없다는 뜻은 아닙니다.

<details>
<summary>이 알림들이 들어온 버전</summary>

- 대표 그림의 사람 확인 칸, 그 밖의 선택 칸, 위 알림: 0.15.0 부터
- 참고 사진이 빠졌을 때의 화면 경고(stderr): 0.15.1·AGY 0.14.1 부터

</details>

**이 확인이 못 하는 것:** 기록은 글 파일이라 AI 가 사람 확인을 꾸며 적어도 막지 못합니다. 목록에서 컷을 빼거나 종류를 거짓으로 적으면 잡지 못합니다. 확인한 뒤에 파일이 바뀔 수 있습니다. 영상 도구가 이 확인을 부르지 않으면 아무것도 막지 못합니다.

### 8.7 av_check.py (소리 속도 확인)

나레이션 소리(WAV 파일)와 읽을 대본(UTF-8 글 파일)으로 **말이 얼마나 빠른지 숫자로 알려 주는 참고 도구**입니다. 영상을 만들지 않고 숫자로 점검만 합니다. "좋다·나쁘다·합격·불합격"은 말하지 않으며, 출력에는 언제나 `human_review_required: true`(사람이 봐야 함)가 들어 있습니다. 이 도구는 소리를 **들을 수 없어서**, 소리는 "숫자로만 재고 듣지는 못함"으로 적힙니다. 사람이 직접 들어 보세요. 영상·소리 파일의 길이를 묻는 `duration` 명령이 하나 더 있습니다(아래). 영상에서 견본 사진을 뽑아 숫자로 알려 주는 `sheet` 명령이 하나 더 있습니다(아래). 영상의 처음·끝을 참고그림 두 장과 견주는 `compare` 명령도 있습니다(아래). 둘 다 영상을 봤다는 뜻은 아닙니다.

<details>
<summary>명령이 들어온 버전</summary>

- `pace`: v0.7.0
- `duration`: v0.8.0
- `sheet`, `compare`: v0.9.0

</details>

```powershell
python scripts/av_check.py pace --audio "C:\work\narration.wav" --script "C:\work\script.txt"
```

- **`pace` 가 읽는 파일.** 두 개뿐입니다. `--audio` 는 `.wav`, `--script` 는 UTF-8 글 파일 `.txt`(BOM 허용)입니다. 둘 다 **절대 경로**(드라이브 문자로 시작)여야 합니다. 상대 경로·`..`·네트워크 공유(UNC)·링크·`CON` 같은 특수 이름·같은 파일을 두 번 주는 것은 거부합니다. 드라이브 문자 바로 뒤(`C:\`)가 아닌 곳의 콜론(`a.wav:x` 같은 숨은 데이터 줄, `C:a.wav` 같은 드라이브 상대 경로)과 네트워크 드라이브(연결해 둔 것 포함)도 거부합니다(`path_colon_rejected`·`remote_drive_rejected`). 이 규칙은 `duration` 의 경로에도 같습니다.
- **쓰는 것은 없습니다.** 어떤 파일도 쓰지 않고(`__pycache__` 도 만들지 않음) 인터넷을 쓰지 않으며, `pace` 는 다른 프로그램도 쓰지 않습니다(`duration` 만 아래의 ffmpeg 하나를 따로 실행합니다). 코드가 쓰는 모듈에 네트워크가 없는 것을 코드로 확인했습니다. 결과는 화면에 JSON 한 줄이며, 파일 **이름**만 나오고 폴더 경로는 나오지 않습니다.
- **음성 인식이 없습니다.** 속도는 "대본의 한글 글자 수 ÷ 소리 길이(초)"입니다. 한글 한 글자를 한 음절로 셉니다. 대본이 실제로 읽은 말과 다르면 숫자도 틀립니다.
- **나오는 숫자.** 대본 음절 수, 소리 길이, 쉼 목록(시작 초·길이 초, 최대 200개)과 쉼 개수·합계, 초당 음절 수 세 가지(`…_with_pauses` 쉼 포함 = 처음 소리부터 마지막 소리까지 기준, `…_without_pauses` 쉼 제외, `…_whole_file` 파일 전체). 괄호 안 글자를 뺀 값(`…_excl_brackets`)도 함께 나옵니다. 못 잰 것은 `null` 이고, `measured`(잰 것)·`unmeasured`(못 잰 것)·`numbers.causes`(이유 코드)에 적힙니다.
- **읽을 수 있는 소리.** 정수(PCM) WAV: 8·16·24·32비트, 1~8채널, 8000~192000 Hz, 1 GiB·2시간 이하. 소수점(float)·압축 WAV 는 읽지 못합니다(`audio_format_unsupported`). 대본은 1 MiB 이하, 경로는 240자 이하입니다. 24비트 등에 쓰이는 확장형(WAVE_FORMAT_EXTENSIBLE) WAV 는 Python 3.12 이상에서만 읽히고, 3.10 에서는 읽지 못했습니다(`audio_format_unsupported`, 3.11 은 미확인). 1 GiB 파일을 읽는 데는 30초 안팎이 걸릴 수 있습니다(추정: 11.5 MB 를 0.36초에 읽은 값을 단순히 늘린 것이며 1 GiB 는 재지 않았습니다).
- **종료 코드.** 0: 숫자가 하나라도 나왔습니다(**전부 잰 것은 아닙니다**: `measured`·`unmeasured` 를 보세요). 2: 입력을 거부했습니다(아무것도 재지 않고 아무것도 쓰지 않음, 화면에 고정 원인 한 줄 JSON `{"cause": …, "command": "pace", "error": "input_rejected", …}`, 입력한 경로·내용은 되풀이하지 않음). 3: 입력은 받았지만 아무것도 못 쟀습니다(JSON 한 줄은 나옴). 3 은 `av_check.py` 에만 있는 코드입니다.

**길이 확인 `duration`**

영상이나 소리 파일의 **길이(초)** 와 **영상 줄기·소리 줄기(스트림)가 들어 있는지**만 알려 줍니다. 파일 머리글에 적힌 값을 ffmpeg 에게 물어볼 뿐이며, 영상을 재생하거나 보거나 듣지 않습니다. **영상을 봤다는 뜻이 아닙니다.** 어떤 파일도 쓰지 않습니다(쓰기 0).

```powershell
python scripts/av_check.py duration --input "C:\work\clip.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
```

- **예시 경로는 바꿔 쓰세요.** `C:\tools\ffmpeg\bin\ffmpeg.exe` 는 예시이므로 자기 PC의 `ffmpeg.exe` 위치를 넣습니다.
- **ffmpeg 는 따로 설치하는 별도 프로그램입니다.** 이 저장소와 플러그인에 들어 있지 않습니다. 직접 설치한 `ffmpeg.exe` 의 절대 경로를 `--ffmpeg` 나 환경변수 `RENDERBOSS_FFMPEG` 로 알려 주세요. 안 주면 종료 3(`ffmpeg_not_given`)입니다. 이 프로그램은 사용자가 믿고 실행하는 것이며, 도구는 받은 경로를 그대로 실행합니다. 이름은 `ffmpeg.exe` 여야 하고, 링크가 있으면 안 되며, 현재 작업 폴더나 입력 파일이 있는 폴더 안에 있어도 안 됩니다(`ffmpeg_name_rejected`·`ffmpeg_path_in_work_area`).
- **읽는 파일.** `--input` 하나입니다: `.mp4` `.m4v` `.mov` `.m4a` `.mkv` `.webm` `.avi` `.wav` `.mp3` `.aac` `.flac`. 이름만 맞고 앞 바이트가 다르면(목록 파일이나 재생 목록의 이름을 `.mp4` 로 바꾼 것 등) ffmpeg 를 부르기 전에 거부합니다(`format_not_recognized`).
- **나오는 숫자.** `numbers.duration` 의 `seconds`(길이), `has_video_stream`, `has_audio_stream` 입니다. 못 잰 값은 `null` 입니다. 길이 조회 한 번은 60초 안에 끝나지 않으면 끝내고, 그 출력(stdout)이 64 MiB 를 넘으면 중간에 멈춥니다. 앞선 `-version` 확인은 따로 10초·64 KiB 한도입니다.
- **종료 코드.** `pace` 와 뜻이 같습니다. 0: 길이를 쟀습니다. 2: 입력을 거부했습니다. 3: 입력은 받았지만 길이를 못 쟀습니다. 이유는 `numbers.causes` 에 닫힌 코드 하나로 나옵니다: `ffmpeg_not_given`(ffmpeg 경로를 안 줌), `ffmpeg_not_runnable`(실행하지 못함·ffmpeg 가 아님·이상 종료), `ffmpeg_timeout`(시간 초과), `ffmpeg_output_too_large`(출력이 너무 큼), `duration_unknown`(머리글에서 길이를 찾지 못함). 길이는 읽었는데 영상 줄기도 소리 줄기도 없는 파일은 길이를 쟀으므로 종료 0 이며, 이때 `numbers.causes` 에 `video_no_stream` 이 적히고 못 본 것 목록에는 `unknown_value`(`what` 은 `other`)가 나옵니다.
- **경로 검사는 보안 통제가 아닙니다.** 링크·콜론·네트워크 드라이브·작업 폴더 안의 ffmpeg 를 거부하는 검사는 실수나 누군가 심어 둔 파일을 줄이려는 것입니다. 해로운 ffmpeg 를 막아 주지 못하며, 경로를 검사한 뒤 파일을 여는 사이에 파일이 바뀔 수 있는 짧은 틈이 남아 있습니다. ffmpeg 에게 `-version` 을 물어 이름이 맞는지 보는 것도 오타를 막는 정도입니다.
- 출력에는 파일 **이름**만 나옵니다. 폴더 경로·ffmpeg 의 오류 글·환경변수는 나오지 않습니다.

**견본 시트 `sheet`**

영상에서 **작은 사진 몇 장(견본)을 뽑고**, 장면이 바뀐 듯한 곳과 사진마다의 밝기 숫자를 알려 줍니다. 기본은 **숫자 보고서**이고, `--picture` 를 붙이면 견본을 한 장으로 모은 PNG 그림이 JSON 안에 글자(base64)로 들어옵니다. **그림이나 숫자는 판정이 아닙니다.** 이 도구는 영상을 재생하거나 보지 못하므로, 사진을 뽑았어도 **영상은 미확인**이고 사람이 봐야 합니다. 어떤 파일도 쓰지 않습니다(쓰기 0). 결과는 화면(stdout)에 JSON 한 덩어리로만 나옵니다.

```powershell
python scripts/av_check.py sheet --input "C:\work\clip.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe" --every 10 --max-tiles 24 --scene-threshold 28 --picture > C:\work\sheet.json
```

- **저장은 부르는 쪽의 일입니다.** 위의 `> C:\work\sheet.json` 은 도구가 아니라 부르는 쪽(터미널·에이전트)이 파일에 쓰는 것입니다. 큰 JSON 을 대화창에 그대로 찍지 말고 파일로 받으세요. **JSON 이 끝까지 읽히면 완성**이고, 중간에 끊겼거나 읽히지 않으면 쓰지 마세요. PNG 는 `numbers.sheet.picture.base64` 를 base64 로 풀어 `.png` 로 저장하면 됩니다(Python: `base64.b64decode(...)`).
- **고르는 값.** `--every`(고르게 뽑는 간격, 1~3600초, 기본 10), `--max-tiles`(견본 최대 장수, 1~48, 기본 24), `--scene-threshold`(장면 바뀜 기준 1~255, 기본 28), `--picture`(그림도 받기). ffmpeg 경로와 `--input` 규칙은 `duration` 과 같습니다.
- **견본을 고르는 법.** 처음부터 `--every` 초마다 고르게 뽑고, 장면이 바뀐 듯한 곳(후보)도 뽑습니다. 후보 가까이(0.5초 안)의 고른 견본은 뺍니다. 합쳐서 `--max-tiles` 를 넘으면 차이가 큰 후보부터 남기되 자리의 절반은 고른 견본에 남깁니다(`tiles_capped`). 견본에 적힌 시간은 **요청한 시간**이고, 실제 사진은 그 시간 바로 뒤의 가장 가까운 한 장입니다.
- **장면 바뀜 후보.** 영상을 초당 4장, 64×36 흑백 작은 그림으로 줄여, **기준 그림**(처음엔 첫 장, 후보가 생기면 그 후보)과 비교한 평균 밝기 차(0~255)가 `--scene-threshold` 이상이고 앞 후보에서 1초 넘게 떨어져 있으면 후보로 칩니다. **바로 앞 장이 아니라 기준 그림과 비교**하므로 서서히 바뀌는 장면도 같은 규칙으로 잡히고, 반대로 한 장면 안의 큰 움직임이 후보가 되기도 합니다. 28 은 시작값(추정)이며 합격선이 아닙니다. 장면 분석과 견본 뽑기는 **첫 진짜 영상 줄기**만 쓰고 파일에 붙은 표지 그림(첨부 그림)은 영상으로 보지 않으며(길이 조회는 입력 전체의 요약을 읽습니다), 시간은 파일 시계(`start_time=0`)에 맞추고 영상 길이를 넘는 후보는 뺍니다. 분석은 **앞 30분**까지만 하며, 더 긴 영상은 `scene_analysis_first_30_minutes` 한계가 붙습니다.
- **견본마다 나오는 숫자.** 요청 시간, 종류(`interval` 고른 것·`scene` 장면 후보), 장면 차이(`scene_diff`), 평균 밝기(`mean_luma`)와 밝기 퍼짐(`luma_stddev`)(둘 다 0~255), 그림이 있는지(`has_picture`). `tiles_total` 은 시도한 견본 항목 수이고, 뽑기에 실패해 그림이 없는 항목(`has_picture` 가 `false`)도 들어 있으니 그림 수는 `has_picture` 가 `true` 인 개수로 세세요. 요약으로 아주 어두운 견본 수(`dark_tile_count`, 밝기 16 미만)와 거의 한 색인 견본 수(`uniform_tile_count`, 퍼짐 4 미만)가 나옵니다. 기준값은 모두 시작값(추정)이며 `numbers.thresholds` 에 다시 적힙니다.
- **그림의 한계.** 견본 한 장은 192×108 점이고 한 줄에 6장씩 놓으며 장마다 **아래쪽 띠**에 요청 시간(분:초)을 막대로 그려 넣습니다(장면 후보는 파란 띠). 기본 24장·최대 48장, PNG 는 3 MiB 이하, `--picture` 를 붙인 전체 JSON 은 4.25 MiB 이하, 숫자만 받을 때는 256 KiB 이하입니다. 넘으면 **그림만** 빼고(`picture_too_big`) 숫자는 그대로 두며 종료 0 입니다. 색은 ffmpeg 빌드에 따라 달라질 수 있습니다.
- **시간 한도.** 240초는 **입력 파일을 읽는 ffmpeg 호출들**(길이 조회·장면 분석·견본 뽑기)과 `-version` 확인이 나눠 쓰는 기한이고, ffmpeg 한 번은 60초까지입니다. 이름이 맞는지 보는 `-version` 확인(입력을 읽지 않음, 10초·64 KiB 한도)은 입력 전후 검사 대상이 아니지만, 기한은 그보다 먼저 시작하므로 그 경과 시간은 240초에 들어갑니다. 시간이 모자라면 **일부만 잰 결과**(`partial: true`, `ffmpeg_timeout`)가 나옵니다. 길이 조회에서 시간이 끝나도 같고, 그림이 있는 견본이 한 장도 없으면 종료 3 입니다.
- **파일이 바뀌지 않았는지 봅니다.** 입력을 읽는 ffmpeg 호출 한 번의 전과 후마다 입력 파일의 경로·크기·수정 시각을 다시 확인하고, 다르면 **전체를 거부**합니다(`changed_while_reading`, 종료 2, 일부만 낸 시트 없음). **막지 못하는 것:** 두 확인 사이에 흔적 없이 바뀌는 경우, 우리가 확인한 뒤 ffmpeg 가 파일을 여는 사이의 틈. 읽는 동안 파일을 바꾸지 마세요.
- **종료 코드.** 0: 그림이 있는 견본(`has_picture` 가 `true`)이 한 장 이상입니다(**전부 잰 것은 아닙니다**: `measured`·`unmeasured` 를 보세요). 2: 입력을 거부했습니다. 3: 입력은 받았지만 그림이 있는 견본이 하나도 없습니다(`ffmpeg_not_given`·`ffmpeg_not_runnable`·`ffmpeg_timeout`·`ffmpeg_output_too_large`·`duration_unknown`·`video_no_stream`·`no_frame_decoded`).
- **못 본 것.** 영상이면 `unseen_report` 에 `measured_only`(숫자로만 잼)·`video_not_played`(재생하지 않음)·`frames_not_sampled`(모든 프레임을 보지 않음)가 나옵니다. **견본 그림이 JSON 에 들어 있다고 누가 그 그림을 본 것은 아닙니다**(`picture_not_looked_at`).

**견본 시트의 한계(꼭 알아 두세요)**

- 견본은 **일부 프레임**입니다. 견본 사이에서 일어난 일, 작은 영역의 변화, 어두운 장면의 바뀜은 놓칠 수 있습니다. 급한 카메라 움직임은 잘못 후보가 될 수 있고, 위아래 검은 띠(레터박스)는 차이를 키웁니다.
- 흑백 작은 그림에서 잰 차이이므로, 서서히 번지는 장면(디졸브)은 둘로 쪼개지거나 하나로 합쳐질 수 있고, 압축 잡음 때문에 바닥값이 0 이 아닙니다.
- 그림과 숫자는 **판정이 아니며**, 영상을 본 것이 아닙니다. 소리는 다루지 않습니다.
- **미확인:** 실제 건축 영상에서의 정확도는 잰 적이 없습니다. 개발 PC 에서 단색 세 구간짜리 합성 영상(ffmpeg 7.1)으로 돌려 숫자와 그림이 나오는 것만 확인했습니다. ffmpeg 도 이 빌드 한 종류로만 시험했고 다른 빌드에서의 동작은 미확인입니다. 파일을 읽는 도중에 바뀌는 것을 모두 막지는 못합니다(위).

**처음·끝 비교 `compare`**

영상의 처음(0~2초)과 끝(`길이 − 2.2초` ~ `길이 − 0.2초`) **시각을 요청해 뽑은 장면이 참고그림 두 장과 얼마나 다른지 숫자로** 알려 줍니다. 예를 들어 "이 그림에서 시작해 저 그림에서 끝나야 하는" 영상을 사람이 확인하기 전에 살펴볼 때 씁니다. **판정은 없습니다.** 두 그림이 같은지, 장면이 달라졌는지 말하지 않고, 영상을 봤다는 뜻도 아닙니다. 파일을 만들지 않고 그림도 내보내지 않으며, 답은 화면(stdout)의 JSON 한 줄입니다.

```powershell
python scripts/av_check.py compare --input "C:\work\clip.mp4" --first "C:\work\start.png" --last "C:\work\end.png" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
```

- **넣는 것.** `--input`(영상), `--first`(처음 참고그림), `--last`(끝 참고그림) 세 개는 모두 필수이고 절대 경로입니다. 참고그림은 `.png`·`.jpg`·`.jpeg`, 50 MB(50×1024×1024 바이트) 이하, 4천만 화소 이하입니다. Pillow(그림 읽는 부품)가 필요합니다. `--ffmpeg` 가 없으면 환경변수 `RENDERBOSS_FFMPEG` 를 씁니다. ffmpeg 는 영상 폴더·참고그림 폴더·현재 작업 폴더 안에 있으면 거부합니다.
- **뽑는 곳.** 처음은 0·0.5·1·1.5·2초, 끝은 `길이 − 0.2초` 에서 0.5초씩 거슬러 올라간 5장입니다. 영상 밖 시각은 뺍니다(`sample_time_out_of_range`, 짧은 영상은 처음과 끝이 겹칠 수 있습니다). 끝 시각은 파일에 적힌 길이를 기준으로 합니다. 위 시각은 **요청한 시각**이라 실제로 뽑힌 장면의 시각은 다를 수 있습니다(`actual_seconds`).
- **나오는 숫자.** 장마다 평균 색 차이 `mean_abs_diff_rgb`(0~255, 클수록 다름), 달라진 화소 비율 `changed_area_ratio`(0~1, 채널 평균 차이가 40 넘는 화소), 가장 많이 다른 3칸 `worst_blocks`(16×9 칸), 밝기 숫자. 처음·끝마다 최소·평균·최대도 나옵니다. 그림은 256×144 로 맞춘 뒤 128×72 로 줄여 견주며, 기준값은 모두 시작값(추정)입니다.
- **비교하지 않는 경우.** 화면 비율(회전·화소 모양 반영)이 참고그림과 2% 넘게 다르면 그 장은 차이값을 주지 않습니다(`reference_aspect_mismatch`, 정확히 2%는 비교). 투명한 화소가 있거나 16비트·팔레트·CMYK 인 그림(`reference_color_unsupported`), 회전 표시가 있는 그림, 가로·세로 밀도가 다른 그림, 비교 대상으로 고른 영상 줄기에 0·90·180도가 아닌 회전이 적힌 영상도 비교하지 않고 원인을 적습니다.
- **종료 코드.** 0: 비교한 장이 1장 이상(**전부 잰 것은 아닙니다**: `measured`·`unmeasured`·`cause` 를 보세요). 3: 비교한 장이 0(ffmpeg 없음 포함). 2: 입력 거부(`image_unreadable`·`image_too_many_pixels`·`image_multi_frame`·`image_library_missing` 등).
- **시간 한도.** 240초는 ffmpeg 에 주는 시간(`-version` 확인에 걸린 시간 포함)이고, 입력을 읽는 ffmpeg 한 번은 60초까지입니다. 넘으면 `partial: true` 이고 읽은 것만 답합니다. 입력 영상은 **입력을 읽는 ffmpeg 호출**의 전후마다 다시 확인하고(`-version` 확인은 제외) 바뀌었으면 전체를 거부합니다.
- **한계(꼭 알아 두세요).** 뽑은 몇 장만 견주므로 그 사이에서 일어난 일은 모릅니다. 거울처럼 뒤집힌 영상인지, 파일의 잘라내기 정보가 있는지는 검사하지 않습니다. 압축 잡음·검은 띠(레터박스)·줄이는 방식 차이·색 정보(프로파일) 미적용 때문에 같은 장면이어도 0 이 아닐 수 있습니다. 색은 ffmpeg 빌드에 따라 달라질 수 있고, **다른 ffmpeg 빌드(7.1 외)와 macOS·Linux 에서는 미실측**입니다. 실제 건축 영상에서의 정확도도 미확인이며 사람이 직접 봐야 합니다.

**꼭 알아 둘 한계**

- 쉼은 **최소 0.26초**(20 ms 창 13개)부터 찾습니다. 더 짧은 쉼은 못 찾고, 소리가 0.5초보다 짧으면 쉼을 찾지 않습니다(`audio_too_short`).
- 쉼을 가르는 소리 크기는 그 소리 안에서 추정합니다(큰 구간 수준에서 30 dB 아래, 단 −55 dBFS 아래로는 내리지 않음). 쉼 0.26초, 정상 속도 범위(초당 1~12음절), 세지 않은 글자 5% 같은 **모든 기준값은 시작값(추정)**이며 합격선이 아닙니다. 출력의 `thresholds` 에 그대로 다시 적힙니다.
- 큰 구간과 조용한 구간의 차이가 15 dB 보다 작으면(음악·잡음이 깔린 소리) 쉼을 못 찾고(`no_clear_pauses`), 거의 무음이면 `audio_silent` 입니다.
- 괄호 목록은 닫혀 있습니다: `( )` `[ ]` `（ ）` `［ ］` `【 】` `「 」` `『 』` 7쌍(겹쳐 써도 됨). `{ }`·`< >` 는 괄호로 보지 않습니다. 괄호 짝이 맞지 않으면 괄호를 뺀 값은 비웁니다(`script_brackets_unbalanced`).
- **숫자·영문·낱자모(ㅋㅋ 같은 것)·한자·기호는 세지 않습니다**(읽는 법을 알 수 없어서). 개수만 `script_uncounted_chars` 로 알려 주고, 5%를 넘으면 `script_has_uncounted_text` 가 붙습니다. 이런 글이 많으면 속도가 실제보다 느리게 나옵니다.
- 속도가 초당 1~12음절 밖이면 대본과 소리가 맞지 않는 것으로 보고(`script_audio_mismatch`) 속도 세 값을 비웁니다. 잰 길이와 음절 수는 남깁니다.
- **사람이 들어야 합니다.** 판정(빠름·느림·합격)이 없고 소리를 듣지도 못합니다. 이 숫자만으로 "자연스럽다"고 말할 수 없습니다.

**합성 소리로 실제 실행한 값.** 16 kHz 합성 톤 8.5초(소리 2.0초·쉼 0.6초·소리 2.5초·쉼 0.4초·소리 3.0초)와 대본 57음절(괄호 안 5음절, 숫자 5개·영문 3개는 세지 않음)로 돌렸더니 종료 0, 쉼 2개(0.6초·0.4초, 합계 1.0초), 초당 음절 수는 쉼 포함 6.706·쉼 제외 7.6·파일 전체 6.706, 괄호를 뺀 파일 전체는 6.118 이었습니다. 읽을 수 없는 입력(WAV 머리글만 흉내 낸 깨진 파일과 한글 없는 대본)은 종료 3, 상대 경로는 종료 2(`path_not_absolute`)였습니다. 합성 톤이라 실제 사람 목소리에서도 같다는 보장은 아닙니다(미확인). 전체 출력과 필드 설명은 `docs/av_check-contract.md` 에 있습니다.

필드 하나하나의 설명과 실제 출력 예시는 [av_check 호출 계약](docs/av_check-contract.md)에 있습니다.

### 8.8 plan_compare.py (도면·모델 표 비교)

도면에서 읽은 평면 표와 3D 모델에서 다시 읽은 표를 견주어 **벽·문·창이 서로 짝이 되는지 세고, 짝에서 위치 차·벽 길이 차·끝점 거리·문·창 폭 차를 계산해 범주별 개수·중앙값·최댓값(정수 mm)으로만 알려 주며, 못 본 것을 적는 참고 도구**입니다. 좋다·나쁘다를 가리지 않고 아무것도 막지 않습니다. 표의 모양은 소담 쪽 계약 `plan_evidence` v1 만 따르며, 소담 프로그램의 코드는 이 저장소에 없습니다.

```powershell
cmd /c "python scripts\plan_compare.py < C:\work\pair.json"
```

- **입력.** 표준 입력으로 JSON 한 덩어리 `{"drawing": <표>, "model": <표>, "plan_align": <맞춤 입력>}`. 명령줄 인자는 `-h`(도움말)와 `--picture`(겹친 그림) 뿐이며, 파일을 열거나 쓰지 않으며 네트워크도 쓰지 않습니다. `plan_align` 은 두 표에서 같은 자리를 가리키는 점 3개 이상(64개까지)과 두 표의 지문(`digests`)입니다. 점마다 `refs`(그 점이 놓인 벽·문·창의 범주와 두 표의 id)를 적으면 맞춤에 쓴 요소를 알 수 있어 차이 수치를 냅니다. `refs` 를 빼거나 일부만 적어도 비교 보고와 짝 수는 나오고 차이 수치만 보류합니다(`align_refs_missing`). 모두 적어도 가리킨 요소의 위치 칸이 미확인이면 보류하고(`align_refs_unverifiable`), 잘못된 참조는 맞춤을 거절합니다(`align_mismatch`).
- **차이 수치.** 짝에서 위치 차(`offset`), 벽 길이 차(`length`), 문·창 폭 차(`width`)를 계산하고, 보고서에는 범주·측정 종류별 `{n, median, max}`(표본 수·중앙값·최댓값, 정수 mm)만 냅니다. 짝별 값은 보고서에 없습니다. 맞춤에 쓴 짝(맞춤 점과 같은 자리를 가진 요소의 짝)은 표본에서 빼고 `pairs_on_alignment_points`·`align_used` 로 알립니다. 허용치나 합격선은 없습니다.
- **짝은 가장 가까운 이웃입니다.** 반경 1000 mm 는 짝 후보만 제한합니다. 엉뚱한 이웃과 짝이 될 수 있고 진짜 대응 요소가 멀리 있으면 짝 없이 남을 수 있어서(`compare.pairing_note`), 최댓값이 작아도 어긋남이 작다는 뜻이 아닙니다.
- **짝 고르는 방법.** 벽은 두 벽의 방향 차이가 45도 이내일 때만 짝 후보가 됩니다(길이가 0인 벽은 방향이 없어 어느 벽과도 후보가 됩니다). 거리가 같은 후보가 여럿이면 먼저 짝의 수를 최대한 많게 짓고, 그 안에서 모양·길이(문·창은 폭)가 닮은 것을 고릅니다. 서로 얽힌 후보가 한쪽에 64개를 넘으면 가장 닮은 조합이 아닐 수 있습니다.
- **비스듬한 벽.** 가장 가까운 벽이 모두 다른 방향(짧은 쪽 벽 길이에서 옆으로 20 mm 넘게 벌어짐)이면, 그보다 20 mm 까지 더 먼 같은 방향 벽도 살펴 벽의 끝점이 더 잘 맞는 쪽을 고를 수 있습니다. 남는 경우: 옆 벌어짐이 20 mm 이하인 짧은 벽은 같은 방향으로 봅니다. 같은 방향 후보가 없는 돌아간 벽은 그대로 짝이 되며, 각도 자체는 보고하지 않습니다(끝점 거리는 아래). 긴 벽(6 m면 약 0.2도)은 거의 겹치는 다른 벽을 고를 수 있습니다. 얽힌 후보가 한쪽에 64개를 넘으면 가장 좋은 조합이 아닐 수 있습니다. 보고는 참고용이며 판정이 아닙니다.
- **벽 끝점 거리.** `compare.stats.walls.endpoint` {n, median, max}: 끝점을 짝짓는 두 방법에서 각각 먼 쪽 끝 거리를 재고, 그중 작은 값(올린 정수 mm). 가운데·길이가 같은 벽은 방향 차이가 드러날 수 있습니다. 짝이 맞았을 때의 참고값이며 판정이 아닙니다. 각도 자체는 내지 않습니다.
- **일부만 읽은 표.** 표를 다 읽지 못했으면 `schema: 2` 와 `coverage`(범주별로 다 읽음 `complete`·일부 `partial`·못 읽음 `unread`)를 적습니다. 결과는 "부분 비교"(`compared_partial`)로 표시하고, 못 읽은 것은 0개로 세지 않으며, 기준선(나중에 견줄 기준으로 남기는 값)으로 쓰지 않습니다. 한계: 옛 형식(`schema: 1`)의 빈 목록은 못 읽은 것과 구별할 수 없고, 실제 도면·3D 모델로는 미확인입니다.
- **문 종류 칸.** 표의 문에 `door_type`(여닫이 `hinged`·미닫이 `sliding`·모름)이 있어도 받습니다. **문 종류는 대조하지 않으며** 보고에 그렇게 적습니다.
- **겹친 그림.** `--picture` 를 붙이면 숫자 대신 도면과 3D 표를 겹친 그림(SVG, 웹 브라우저로 여는 그림 파일 형식)이 **화면 출력으로** 나옵니다. 파일로 남길 때는 `>` 로 바로 적지 마세요(같은 이름의 파일이 지워지고, 실패해도 빈 파일이나 반쪽 파일이 남을 수 있습니다). [계약 문서의 저장 순서](docs/plan_compare-contract.md#겹친-그림---picture)를 따르세요. 한쪽에 그릴 것이 없으면 그림 대신 `no_picture` 한 줄과 종료 1 입니다.
- **반올림 표시 칸.** 표를 만들기 전에 일부 벽의 좌표나 두께를 1 mm 정수에 맞췄다면, 표 맨 위에 `rounded`(벽 id 목록과 가장 많이 옮긴 거리 1~500 µm, µm 는 1000분의 1 mm)를 적을 수 있습니다. 비교 방식과 숫자는 그대로이고 보고에 양쪽 값을 그대로 싣습니다. **적힌 벽은 사람이 확인하세요.** 모양이 틀리거나 없는 벽 id 면 표 전체를 거부합니다([계약 문서](docs/plan_compare-contract.md#반올림-표시-칸rounded)).
- **단위 ‘확인됨’의 뜻.** 보고의 `tables` 에 `units_trust: confirmed` 가 있으면 설명 칸 `units_note`(영문)가 함께 나옵니다. `confirmed` 는 사용자 선언일 수 있고, 표만으로는 확인 근거를 알 수 없습니다. 벽 두께나 치수 한 곳을 도면과 대조하세요.
- **상태.** `compared`·`compared_empty`·`compared_partial`(일부만 읽은 표)(종료 0), `stopped_unknown`·`shape_invalid`·`align_rejected`(종료 1: 아무것도 비교하지 않았고 모두 미확인). 입력을 읽지 못했거나 계산을 끝내지 못하면(`compute_timeout` 포함) 종료 2 와 JSON 한 줄(`input_rejected`)만 냅니다. 지문과 `thresholds` 는 끝난 보고(종료 0·1)에만 있고 도움말과 종료 2 출력에는 없습니다. **종료 0 은 보고서를 끝까지 썼다는 뜻일 뿐, 통과나 합격이 아닙니다.**
- **한도.** 표 한 장 256 KiB, 맞춤 입력 24 KiB, 전체 입력 549,888 바이트, 읽기·계산 각 10초, 목록 하나에 1024개까지. 전체 입력이 바이트 한도를 넘으면 읽는 도중 곧바로 거부하고(`stdin_too_big`), 표별 한도(`table_too_big`)는 다 읽은 뒤에 판단합니다. 읽기가 10초를 넘으면(10.000초 딱 맞으면 통과) `stdin_timeout` 입니다.
- **한계.**
  - 20 mm 는 맞춤 검사의 기준입니다(같은 두 점 사이 거리가 두 표에서 다른 정도, 그리고 평균 이동 뒤 점마다 남는 거리). 그래서 20 mm 이하의 어긋남은 그 검사로 잡히지 않습니다.
  - 방(`rooms`)과 벽 두께는 견주지 않고, 문·창 높이는 계약에 없습니다.
  - 독립 출처 여부는 언제나 "독립 출처 미확인"입니다.
  - 두 표가 같은 방향으로 같이 틀린 맞춤 오류는 잡지 못합니다.
  - 짝이 하나도 없으면(`compared_empty`) 두 표 모두 확인하지 못한 것으로 적습니다. 숫자는 힌트이며 판정이 아닙니다. 실제 도면과 모델로는 시험하지 못했습니다(미확인).
  - 겹친 그림은 두 표의 자리만 그리며 짝이나 짝 수치는 그리지 않습니다.

<details>
<summary>도면·모델 표 비교의 버전별 변경</summary>

- v0.14.1: 단위 ‘확인됨’의 뜻을 설명하는 칸(`units_note`)
- v0.13.0: 벽 끝점 거리
- v0.12.2: 비스듬한 벽의 짝 고르기. 전에는 비스듬히 겹치고 가운데가 몇 mm만 다른 벽끼리 서로 바꿔 짝지을 수 있었습니다.
- v0.12.1: 짝 고르는 방법. 전에는 가운데가 같은 벽 두 개(십자 모양)에서 짝이 빠졌습니다.
- v0.12.0: 반올림 표시 칸
- v0.11.0: 겹친 그림
- v0.10.1: 문 종류 칸
- v0.10.0: 일부만 읽은 표
- v0.9.0: `plan_compare.py` 추가

</details>

입력 모양·`refs` 규칙·맞춤 거부 이유 8가지·못 본 것 11가지·상태와 종료 코드·실제 실행한 값은 [plan_compare 호출 계약](docs/plan_compare-contract.md)에 있습니다.

#### 그림 읽는 법

| 그림에서 | 뜻 |
|---|---|
| 빨간 굵은 선·표시 | 도면에서 읽은 표 |
| 파란 가는 선·표시(위에 겹침) | 3D 모델에서 읽은 표 |
| 선 · 동그라미 · 네모 | 벽 · 문 · 창 |
| 왼쪽 위 네모 4개 | 차례로 벽 · 문 · 창 · 맞춤(두 표를 겹치는 기준점) |
| 빈 네모 | 그 칸에 알릴 표시가 없음(합격이라는 뜻이 아님) |
| × (앞 세 칸) | 한쪽이 못 읽어 그 종류는 양쪽 다 안 그림 |
| ○ (앞 세 칸) | 그 종류를 일부만 읽음 |
| 넷째 칸의 가로 막대 | 맞춤점이 두 표의 요소 이름(id)을 다 대지 않았거나, 이름 댄 요소의 자리를 모름 |
| 노란 테두리 | 이 층에서 빠진 것이 있음(못 읽은 종류나 자리를 모르는 것). ○만 있으면 테두리가 없을 수 있음 |

**그림은 합격 판정이 아닙니다.** 종류·폭·방향·두께, 방, 글자와 이름, 짝, 다른 층은 그림에 나오지 않습니다.

### 8.9 video_steady.py (영상 떨림 줄이기)

AI 로 만든 건축 영상은 벽돌·타일·창살 같은 잔무늬가 프레임(영상을 이루는 그림 한 장)마다 조금씩 달라져 **지글거릴** 수 있습니다. `video_steady.py` 는 이 떨림을 줄이는 도구입니다(v0.18.0 부터, Antigravity판은 0.17.0 부터). 새 장면을 AI 로 지어내지 않고, 아무것도 보내거나 내려받지 않습니다. 말로는 "이 영상 벽돌 무늬가 지글거려. 떨림 줄여 줘"처럼 부탁합니다(스킬 `renderboss-video`. 새 대화에서 실제로 불리는지는 **미확인**).

**Claude Code(이 README 의 판)에서 Claude 가 하는 일은 지시서 쓰기·확인·`measure`(와 `topaz --check`)까지입니다. 영상을 만드는 `still`·`topaz` 실행은 Codex 나 Antigravity(AGY) 에 맡깁니다.** 누구에게 맡길지는 작품마다 처음에 한 번 묻습니다. 지시서를 RenderBoss 가 설치된 Codex 나 Antigravity 의 새 대화에 붙여 넣으면 그쪽에서 만들고, 돌려받은 영상은 Claude 가 확인하고 수치를 잽니다. 아래 `still`·`topaz` 명령은 맡겨 받은 쪽이 실행합니다.

| 상황 | 쓰는 명령 | 결과 |
|---|---|---|
| 카메라가 멈춘 장면 (기본) | `still` | 사진 1장으로 새 영상(`.mp4`, 소리 없음)을 만듭니다 |
| 카메라가 돌거나, 사람·물·나뭇잎처럼 꼭 움직여야 함 | `topaz` (Windows) | 원본 영상을 Topaz 로 다시 만듭니다 |
| 전·후가 얼마나 떨리는지 보기 | `measure` | 숫자만 알려 줍니다 |

**필요한 것:** Python, 직접 설치한 ffmpeg(영상 처리 프로그램. `--ffmpeg "전체 경로"` 또는 환경변수 `RENDERBOSS_FFMPEG` 로 알려 줍니다), `still`·`measure` 는 Pillow. 도구가 ffmpeg 를 찾아 다니거나 설치하지 않습니다.

```powershell
python scripts/video_steady.py still --photo "C:\work\cut01.png" --out "C:\work\cut01_still.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
python scripts/video_steady.py topaz --check
python scripts/video_steady.py topaz --video "C:\work\cut02.mp4" --out "C:\work\cut02_topaz.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
python scripts/video_steady.py measure --video "C:\work\cut02.mp4" --after "C:\work\cut02_topaz.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
```

경로는 예시이니 자기 파일로 바꾸고, 전체 경로로 적습니다. 원본은 읽기만 하고, `--out` 과 같은 이름의 파일이 있으면 만들지 않습니다.

**`still` — 정지 사진 장면**

- 사진은 영상에서 뽑은 프레임이 아니라 그 컷의 원본 그림을 쓰는 편이 선명합니다.
- `--move`: `none`(움직임 없음, 기본) · `zoom-in`(당기기) · `zoom-out`(밀기) · `pan-left`(왼쪽) · `pan-right`(오른쪽) · `pan-up`(위) · `pan-down`(아래). 1픽셀보다 작은 단위로 움직입니다. `--amount` 는 움직이는 정도(1~10%, 기본 4).
- 기본 1920x1080, 1초에 24장, 4초. 길이(`--seconds`)는 1~60초입니다. 사진은 영상 비율에 맞춰 가운데를 자릅니다.
- **대가:** 그림 속 구름·나뭇잎·물·사람도 모두 멈춥니다. 카메라를 움직이면 조금 덜 선명해집니다. 옆 컷의 영상과 색이 약간 다를 수 있습니다. 움직여야 하는 장면이면 `topaz` 를 고르세요.

**`topaz` — 움직이는 컷**

- **Topaz Video AI 는 별도의 상용(돈을 내고 쓰는) 프로그램이며 함께 배포하지 않습니다.** 이 PC에 이미 설치한 것의 Proteus 모델을 씁니다. 내려받기·로그인·설치·결제를 하지 않습니다.
- 먼저 `topaz --check` 로 봅니다. 다음 중 하나면 시작하지 않고 까닭을 알려 줍니다: Windows 가 아님, Topaz 나 온전한 모델 파일이 없음, Blender·ComfyUI 가 켜져 있음(ComfyUI 인지 구분할 수 없는 Python `main.py` 서버 포함), 여유 메모리 10GB 미만, 다른 Topaz 작업이 도는 중, 점검 자체를 못 함. Topaz 를 돌리기 바로 전에 한 번 더 점검하며, 돌기 시작한 뒤의 변화는 살피지 않습니다. 다른 프로그램을 대신 끄지 않습니다.
- 원본 영상은 1800프레임까지입니다. 긴 영상은 컷으로 나눕니다.
- **대가:** 떨림은 **줄어들 뿐 없어지지 않고**, 잔무늬가 원본보다 매끈해질 수 있습니다. 원본 비율이 16:9 와 조금 다르면 늘리지 않고 가장자리를 조금 자릅니다(3% 넘게 다르면 거절). 화소가 정사각형이 아닌 원본 영상은 받지 않습니다(`non_square_pixels`). 소리는 첫 줄기만, AAC 로 다시 압축해 담습니다(그대로 복사가 아닙니다).

**`measure` — 떨림 수치**

- `mean`(이웃 프레임 사이 변화의 평균), `worst`(가장 튄 순간), `swing`(오르내리는 폭)을 냅니다. 낮을수록 덜 떨립니다. `--after` 를 주면 전·후를 비교합니다.
- **합격·불합격 판정이 아닙니다.** 카메라 움직임은 빼지 않으므로 당기기·밀기·좌우 이동은 평균을 올립니다. 마지막 판단은 두 영상을 눈으로 보고 하세요.

**아직 확인하지 못한 것:** Claude Code·Codex·Antigravity 세 곳의 새 대화에서 스킬이 불리는지, Codex 에서 ffmpeg·Topaz 를 실행할 때 뜨는 권한 창, 실제 건축 영상에서의 효과(개발 시험은 합성 무늬 영상으로 했습니다).

종료 코드와 출력 항목 전체는 [video_steady 호출 계약](docs/video_steady-contract.md)에 있습니다.

### 8.10 video_motion.py (영상 제목과 전·후 비교)

건축 영상이나 사진에 **내가 쓴 제목·짧은 설명**을 넣거나, 같은 시점의 **전·후 그림 두 장을 비교 영상**으로 만듭니다(v0.19.0 부터, Antigravity판은 0.18.0 부터). 글자는 받은 그대로만 넣고, AI 로 영상을 새로 지어내지 않으며, 아무것도 보내거나 내려받지 않습니다. 말로는 "이 영상에 제목 넣어 줘", "전·후 그림으로 비교 영상 만들어 줘"처럼 부탁합니다(스킬 `renderboss-motion`).

**Claude Code(이 README 의 판)에서 Claude 가 하는 일은 지시서 쓰기·확인(`title --check`)·결과 확인까지입니다. 영상을 만드는 `title`·`compare` 실행은 Codex 나 Antigravity(AGY) 에 맡깁니다.** 누구에게 맡길지는 작품마다 처음에 한 번 묻습니다. 지시서를 RenderBoss 가 설치된 Codex 나 Antigravity 의 새 대화에 붙여 넣으면 그쪽에서 만듭니다.

| 상황 | 쓰는 명령 | 결과 |
|---|---|---|
| 영상이나 사진 한 장에 제목·짧은 설명 글자 넣기 | `title` | 새 영상(`.mp4`) |
| 같은 시점의 전·후 그림 두 장을 비교 영상으로 | `compare` | 새 영상(`.mp4`, 소리 없음) |

**필요한 것:** Python, Pillow(그림 처리 부품), 직접 설치한 ffmpeg(영상 처리 프로그램. `--ffmpeg "전체 경로"` 또는 환경변수 `RENDERBOSS_FFMPEG` 로 알려 줍니다). 사진의 `title --check` 만은 ffmpeg 가 필요 없습니다. 도구가 ffmpeg 를 찾아 다니거나 설치하지 않습니다.

```powershell
python scripts/video_motion.py title --video "C:\work\cut01.mp4" --text-file "C:\work\title.txt" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe" --check
python scripts/video_motion.py title --video "C:\work\cut01.mp4" --text-file "C:\work\title.txt" --out "C:\work\cut01_title.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
python scripts/video_motion.py compare --before "C:\work\before.png" --after "C:\work\after.png" --out "C:\work\compare.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
```

경로는 예시이니 자기 파일로 바꾸고, 전체 경로로 적습니다. 원본은 읽기만 하고, `--out` 과 같은 이름의 파일이 있으면 만들지 않습니다. 답은 JSON(항목 이름과 값을 적은 글) 한 줄이며 종료 코드 0 만 성공입니다(2 = 시작하지 않음, 3 = 시작했으나 결과 없음).

**`title` — 제목·설명 글자**

- 글은 UTF-8 `.txt` 파일로 줍니다(`--text-file`). 3줄, 200자까지이고, 줄은 파일에 쓴 대로만 바뀝니다(자동 줄바꿈 없음). 사진 한 장이면 `--video` 대신 `--photo` 를 씁니다.
- `--check` 는 아무것도 만들지 않고 글자가 들어가는지, 글꼴에 없는 글자가 있는지, 그림을 가리는 자리를 알려 줍니다.
- `--place`: `strip`(기본. 그림을 조금 줄이고 그 아래 바깥 띠에 글자를 넣어 **건물을 가리지 않습니다**) · `top` · `bottom`(그림 위에 반투명한 판. 가리는 자리와 비율을 함께 알려 줍니다).
- **거절되는 경우:** 글자 띠나 판이 그림 높이의 40% 를 넘으면 만들지 않습니다(`title_too_tall`, 답의 `lines_that_fit` 줄까지 줄이고, 0 이면 더 큰 영상·사진이 필요합니다). `strip` 으로 줄인 그림의 짧은 변이 64픽셀보다 작아져도 만들지 않습니다(`picture_too_small_for_band`, `top`·`bottom` 은 됩니다). `--check` 도 똑같이 거절합니다.
- `--motion`: `fade`(서서히 나타남, 기본) · `slide`(밀려 들어옴). `--start` 는 글자가 나오는 초, `--seconds` 는 머무는 초입니다. 정하지 않으면 영상의 `strip` 은 끝까지, `top`·`bottom` 은 4초이고, 사진은 4초입니다.
- 글꼴은 Windows 에 있는 Noto Sans KR, 없으면 맑은 고딕을 씁니다. 둘 다 없으면 멈추며 `--font "글꼴 파일"` 로 알려 줍니다. 글꼴은 함께 배포하지 않습니다. 맑은 고딕은 `\` 를 `₩` 모양으로 그립니다.
- **대가:** 영상은 한 번 더 압축됩니다(H.264 8비트, HDR 은 남지 않습니다). `strip` 은 영상 전체에서 그림이 작아집니다. 첫 영상 줄기와 소리만 담고 자막 줄기는 담지 않습니다. 영상은 18000프레임까지, 사진은 60초까지입니다.

**`compare` — 전·후 비교**

- **화소 크기가 같은** 두 그림이어야 합니다. 크기가 다르면 만들지 않습니다.
- `--transition`: `wipe`(기본. 선만 지나가고 건물 위치는 그대로) · `push`(밀려 들어옴) · `cross`(겹쳐 바뀜).
- `--hold` 는 각 그림이 멈춰 있는 초(1~20, 기본 2), `--seconds` 는 바뀌는 데 걸리는 초(1~10, 기본 2), `--fps` 는 1~60(기본 24). `--size` 를 정하지 않으면 그림의 비율을 지키며 1920x1080 을 넘지 않게 만듭니다.
- **대가:** 압축 때문에 아주 가는 무늬는 원본 그림과 조금 다를 수 있습니다. `--size` 의 비율이 그림과 다르면 두 그림의 가장자리를 똑같이 자릅니다.

**꼭 알아 둘 한계**

- **평소 말로는 안 불릴 수 있습니다.** 이 기능에는 안내 훅(말을 입력할 때 안내 한 줄을 붙이는 작은 프로그램)이 없습니다. 안 불리면 `renderboss-motion` 을 이름으로 부르세요.
- **소리가 안 들릴 수 있습니다.** 영상의 소리는 다시 압축하지 않고 그대로 복사하며, 복사로 만들기가 실패할 때만 AAC(흔히 쓰는 소리 형식)로 바꿉니다. 그대로 복사한 vorbis·PCM 같은 소리는 일부 재생기에서 안 들릴 수 있습니다. 결과의 `sound` 칸을 보고, 만든 영상을 직접 틀어 소리를 확인하세요.
- **`compare` 는 두 그림이 같은 시점인지 판단하지 못합니다.** 사람이 확인하세요.
- **맑은 고딕을 영상에 써도 되는 조건은 확인하지 않았습니다.** `--font` 로 준 글꼴도 마찬가지입니다. 영상을 공개·판매하기 전에 직접 확인하세요.
- **새 대화에서 실제로 불려 동작하는지는 Claude Code·Codex·Antigravity 세 곳 모두 미확인입니다.**

도면 선이 그려지는 효과, 동선·치수·재료 표시, 3D(Blender) 작업은 없습니다.

### 8.11 thumb_make.py (썸네일 시안)

**무엇인가.** 완성 그림·3D·도면·전 그림과 **내가 쓴 글자**로, 올릴 곳마다 썸네일(표지) 시안을 두 개(a·b) 만듭니다. 스크립트는 `thumb_make.py`, 스킬 이름은 `renderboss-thumbnail` 입니다. AI 로 그림을 만들거나 고치지 않고, 게시·업로드·전송하지 않습니다.

| 올릴 곳 (`--for`) | 크기 | 설명 줄 | 전 그림(`--before`) |
|---|---|---|---|
| `youtube` (유튜브) | 1280×720 | 넣음 | 씀 |
| `instagram` (인스타그램) | 1920×1080 | 안 넣음 | 씀 |
| `linkedin` (링크드인) | 1200×627 | 넣음 | 도면·3D·완성 그림을 2장 이상 주면 안 씀 |
| `behance` (비핸스) | 1616×1264 | 안 넣음 | 안 씀 |
| `portfolio` (개인 홈페이지) | 1600×900 | 넣음 | 씀 |
| `litly` (리틀리) | 1080×1080 | 안 넣음 | 씀 |

- `plan`(도면)·`model`(3D) 단계를 함께 보여 주는 곳은 링크드인뿐입니다. 다른 곳은 대표 그림 한 장(완성 그림 > 3D > 도면 순서)을 씁니다. `--detail`(작은 칸, 2장까지)은 유튜브만 씁니다.

**필요한 것.** Python, Pillow, 그리고 파일에 적힌 조건 문구가 **SIL Open Font License 1.1 표준 안내문 그대로**인 글꼴입니다(덧붙은 문장이나 다른 내용의 조건 기록이 하나라도 있으면, OFL 글꼴이어도 거절합니다). Windows 의 Noto Sans KR 을 찾고, 없으면 `font_not_found` 로 멈춥니다(`--font "<글꼴 파일>"` 로 알려 줍니다). 글꼴을 내려받거나 함께 배포하지 않습니다. 답의 `font` 에 적힌 조건 문구는 글꼴 파일의 것이며, 만든 곳의 원문과 대조하지 않았습니다.

**쓰는 순서.**

1. 글을 UTF-8 `.json` 파일에 적습니다. `title`(1~2줄)만 꼭 필요합니다. `line`(한 줄 설명), `labels`(그림 아래 이름표), `places`(곳마다 다른 글)는 선택입니다.

   ```json
   {"title": ["제목 첫 줄"], "line": "한 줄 설명", "labels": {"before": "고치기 전"},
    "places": {"litly": {"title": "짧은 제목"}}}
   ```

2. 먼저 확인합니다. 아무것도 만들지 않습니다.

   ```bash
   python "<thumb_make.py>" --words-file "<글.json>" --for youtube litly --after "<완성 그림>" --before "<전 그림>" --check
   ```

3. `ready: true` 이면 만듭니다.

   ```bash
   python "<thumb_make.py>" --words-file "<글.json>" --for youtube litly --after "<완성 그림>" --before "<전 그림>" --out-dir "<있는 폴더>" --name "<작품 이름>"
   ```

4. 곳마다 a·b 를 열어 보고 **사용자가 고릅니다.**

**지키는 것.**

- 그림은 **통째로** 놓습니다. 자르거나 늘이지 않고 글자로 덮지 않으며, 색을 바꾸지 않습니다. 작은 그림은 1.25배까지만 키웁니다(`picture_too_small`).
- 글자는 받은 그대로만 넣습니다. 스스로 줄을 나누거나 줄이지 않고, 재생 버튼 모양의 글자는 거절합니다. 글이 넘치면 거절합니다. 리틀리의 제목은 한 줄입니다.
- **전·후 그림이 같은 시점인지는 도구가 확인하지 못합니다.** 가로세로 비율만 봅니다(2% 넘게 다르면 거절). 두 그림을 직접 열어 확인하세요.
- 같은 이름의 파일이 있으면 덮어쓰지 않고, 한 곳이라도 안 되면 파일을 하나도 만들지 않습니다.
- 답은 JSON 한 줄입니다. 종료코드 0 만 성공입니다(2 = 거절, 3 = 결과 없음).

**Claude Code 의 역할.** Claude 는 지시서를 쓰고 `--check` 만 실행합니다. 만드는 일은 Codex 나 Antigravity 에 맡기며, 누가 할지 작품마다 한 번 묻습니다.

**알아 둘 한계.** 안내 훅을 바꾸지 않았으므로 평소 말로는 스킬이 안 불릴 수 있습니다. 안 불리면 `renderboss-thumbnail` 을 이름으로 부르세요. 올리는 곳의 파일 용량 제한은 확인하지 않았습니다. **새 대화에서 실제로 불려 동작하는지는 Claude Code·Codex·Antigravity 세 곳 모두 미확인입니다.**

<a id="intent-page"></a>

### 8.12 의도 → 장면 한 장과 영상 확인

내 건축 작품을 GPT(Codex)나 AGY로 실사화했고 기획에서 `마지막 한 장`을 넣기로 했을 때 씁니다. 고객 작업과 `3D 렌더 그대로`를 선택한 작품은 대상에서 제외됩니다.

1. 대화에서 `renderboss-intent`를 이름으로 부르고, 의도 한 줄, 실사화 전 3D 이미지, 완성 장면을 준비합니다. 선 그림은 아래 셋 중 하나입니다.

| 가진 것 | 한 장에 들어가는 것 |
|---|---|
| 선 그림 PNG 파일 | 그 그림 |
| 대화 글로 적은 선 좌표와 설명 한 줄 | 프로그램이 직접 그린 선과 설명(PNG를 만들 필요 없음) |
| 아무것도 없음 | 그 칸에 의도 글만(칸 제목 없음) |

좌표는 가로 800 × 세로 500 칸을 기준으로 하고 왼쪽 위가 (0, 0)입니다. 선 하나는 시작점과 끝점 `[x1, y1, x2, y2]`이며 1~200개를 받습니다. 설명은 60자까지이고 칸 폭을 넘으면 거절합니다. PNG와 좌표를 함께 주면 거절합니다. JPG 선 그림은 받지 않습니다.

2. 두 그림을 직접 나란히 보고 층수, 창과 문, 재료, 큰 가구를 기록합니다. 가려진 곳은 **확인 못 함**, 양쪽에 없다고 눈으로 확인한 항목은 **해당 없음**으로 적습니다.
3. `make --check`에서 의도·그림·대조 결과·문구 표시 여부를 확인합니다. 사용자 확인을 받은 `checked_snapshot` 값과 같은 입력으로 Codex 또는 Antigravity가 **선 그림 / 실사화 전 3D / 완성 장면 / 확인** 네 칸을 의도 한 줄과 함께 1920×1080 PNG에 담습니다. `--check`는 좌표로 준 선 그림을 미리 보여 주지 않고 선 개수와 설명만 알립니다. 입력이 바뀌면 다시 확인받습니다. Claude Code는 기록·점검·작업지시서를 맡습니다. 이미지 배치에는 Pillow가 필요합니다.

**“AI로 완성, 설계는 그대로”**는 네 항목이 모두 **일치** 또는 **해당 없음**이고 두 그림의 시점과 비율이 같을 때만 들어갑니다. 프로그램은 사람이 적은 값을 비교합니다. 문구는 보이는 범위의 대조 결과이며, 시공 가능성이나 법적 적합성을 확인하는 데 사용할 수 없습니다.

영상 전환을 확인할 때는 `renderboss-motion`의 `frames`로 영상 이름과 대략적인 시각이 붙은 처음·가운데·끝 이미지 세 장을 뽑아 눈으로 비교합니다. 세 표본이 충분히 다르지 않으면 **비교 표본 부족**으로 멈춥니다. 세 장은 영상 전체의 검수를 대신할 수 없습니다. 이 확인에는 ffmpeg와 Pillow가 필요합니다.

실제 작품과 Claude Code·Codex·Antigravity의 새 대화 동작은 미확인입니다.

## 9. 작동 방법과 워크플로우

#### 그림 1. 쓰는 순서

말로 시킨 뒤 결과를 받을 때까지의 순서입니다. 그림 도구는 동의한 뒤에만 부릅니다. 검수에 사진을 보내는 것은 그와 별개로 허용 여부를 확인할 일입니다.

> 그림이 아니라 `mermaid` 라는 글자 묶음(코드)으로 보이면, 그 보기 프로그램이 Mermaid(글로 그리는 그림 형식)를 지원하지 않는 것입니다. 이 문서의 세 그림은 바로 아래 표나 목록에 같은 내용이 있으니 그것을 읽으세요. GitHub 웹 화면에서는 그림으로 표시됨을 확인했습니다(2026-12-26). 다른 편집기·보기 프로그램은 확인하지 않았습니다.

```mermaid
flowchart TD
    A["사용자: 말로 시키기"] --> B["작업지시서 만들기: render_guard.py --prepare"]
    B --> C{"한 번 확인: 진행할까요?"}
    C -->|"동의 안 함"| S["그림 도구를 부르지 않음"]
    C -->|"동의"| D["고른 그림 도구가 그림 그리기"]
    D --> P{"그림 파일을 받았나요?"}
    P -->|"아니오"| X["실패 보고: 이유를 그대로 알림"]
    P -->|"예"| E["검증: render_guard.py --finalize"]
    E --> F{"종료 코드가 0인가요?"}
    F -->|"아니오"| X
    F -->|"예"| V{"원본과 결과를 검수에 보내도 되나요?"}
    V -->|"아니오"| M["검수자에게 보내지 않고 직접 눈으로 확인"]
    V -->|"예"| G["읽기 전용 검수자가 눈으로 비교"]
    G --> H["사용자에게 보고"]
```

| 순서 | 일어나는 일 |
|---|---|
| 1 | 사용자가 말로 시킵니다(예: "이 건물 사진을 석양으로 바꿔줘"). |
| 2 | Claude가 `render_guard.py --prepare` 로 작업지시서(`_job.json`, `_prompt.txt`)를 만듭니다. |
| 3 | Claude가 "어떤 도구로, 몇 분, 1회 실행. 진행할까요?" 하고 확인합니다. 동의 전에는 그림 도구를 부르지 않습니다. "지금 돌려 줘"처럼 이미 분명히 승인했으면 다시 묻지 않습니다. |
| 4 | 고른 도구가 그립니다. Codex·Antigravity는 새로 실행해 그림 파일을 받고, ComfyUI는 `comfy_connector.py --run` 으로 `_raw.png` 를 만듭니다. |
| 5 | Claude가 `render_guard.py --finalize` 로 (마스크가 있으면) 마스크 밖을 원본으로 되돌리고 실제 크기·비율(3% 이내)을 검사해 `_gpt.png` 와 `_manifest.json` 을 만듭니다. 그림 파일을 받지 못했으면 이 단계 없이 실패를 알립니다. |
| 6 | 종료 코드(명령이 끝날 때 남기는 번호)가 0이 아니면 검수로 넘어가지 않고 실패를 그대로 알립니다. 비율이나 요청한 크기 검사가 실패한 마스크 없는 편집은 결과와 기록이 저장되지만 실패로 봅니다. 마스크 편집의 비율 차이가 3%를 넘으면 최종 그림과 기록은 만들어지지 않고 도구가 만든 그림만 남습니다. |
| 7 | 종료 코드가 0이면, 원본과 결과를 검수에 보내도 되는지 확인합니다. **이 확인은 직접 챙기세요.** 플러그인 코드가 자동으로 묻지 않습니다. 걱정되면 처음 시킬 때 "검수 전에 먼저 물어봐 줘"라고 말하세요. |
| 8 | 허용하면 `renderboss-reviewer`(읽기 전용)가 눈으로 비교하고 사용자에게 보고합니다. 허용하지 않으면 보내지 말라고 말하고 직접 눈으로 확인합니다. |

**마스크 합성이 하는 일(쉬운 설명):** 그림 도구가 건물까지 다시 그려도, 마스크에서 "그대로 둘 곳"으로 표시한 자리는 **원본 사진의 픽셀로 도로 덮어씁니다.** 그래서 마스크 밖(불투명)은 원본 픽셀 그대로입니다.

- **경계 자국 줄이기(0.16.2부터):** 마스크 안쪽의 색을 둘레에 맞추고, 가장자리 몇 픽셀(2~12)은 원본과 섞습니다. 그래서 안쪽은 그림 도구가 만든 픽셀 그대로가 아닙니다. 받은 그림 파일은 그대로 남습니다.
- **마스크 그리기:** 고칠 것보다 조금 넉넉히 그리세요. 모양이 어긋나 생긴 자국은 남을 수 있습니다.
- **색을 맞추지 않는 때:** 둘레에서 원본과 비슷한 픽셀이 절반이 안 되면 색은 그대로 두고 경고를 냅니다(가장자리 섞기는 합니다).

마스크 안쪽은 사람의 눈 검수가 필요합니다.

**비율 검사:** 결과의 가로세로 비율이 원본과 3% 안으로 같으면 결과를 원본 크기로 맞춘 뒤 합성합니다. 3%를 넘으면 **마스크 편집은 거절**되어 결과·기록 파일이 만들어지지 않고, 받아 온 그림 파일만 그대로 남습니다(같은 작업을 다시 마무리할 수 있음). **마스크 없는 편집**은 거절하지 않고 결과를 저장하되 `aspect_ratio_pass: false` 와 `errors` 로 표시합니다. 이 경우 다시 하려면 `--attempt` 를 올립니다.

**이미지 안내가 뜨는 때** (아래 중 하나일 때):
- 건물·건축·인테리어 말과 이미지·렌더·사진 같은 말이 함께 있을 때(예: "건물 외관 렌더링을 석양으로 바꿔줘").
- "건축시각화"처럼 그 자체로 뜻이 분명한 말이 있을 때.
- 건축 말과 "AI·인공지능"이 함께 있을 때(그림 작업이 아니어도 뜰 수 있습니다).
- 건물 말(건물·외관·입면 등)과 고치는 말(바꿔·수정 등)과 보이는 대상(조명·석양·하늘 등)이 함께 있을 때. 그림 말이 없어도 뜹니다(예: "외관 석양으로 바꿔줘").
- "실사처럼"·"실사화" 같은 실사 표현과 방·건물 낱말(거실·주방·아파트 등)이 함께 있을 때(예: "거실 사진을 실사처럼 바꿔줘"). 음식·반려동물·인물 사진을 빼는 것은 이 실사 표현 조건에만 해당합니다. 위의 다른 조건에 맞으면 음식 사진이어도 뜹니다(예: "건축시각화용 음식 사진을 실사처럼 보정해줘"). "실사 점검"처럼 현장 확인을 뜻하는 말만으로는 뜨지 않습니다.

**이미지 안내가 뜨지 않는 때** (영상 떨림 안내는 아래에 따로 있습니다):
- 영상·동영상·비디오·도면·CAD·BIM·3D·스케치업·블렌더·레빗·Rhino·DWG·DXF·Revit 같은 말이 있을 때.
- "software architecture"처럼 건물이 아니라 IT 설계를 뜻하는 말만 있을 때.

**"나중에 영상에 넣을" 그림은 예외입니다.** 실사 표현이 있고, 지금 하는 일이 그림이며, "나중에 영상에 넣을"·"영상에 쓸"처럼 영상은 나중 쓰임일 때는 영상 말이 있어도 위 조건을 그대로 따집니다(예: "나중에 영상에 넣을 거실 이미지를 실사처럼 만들어줘"). 영상 말이 있는 문장에 자막·편집·쇼츠·나레이션·애니메이션 같은 영상 작업 말까지 있으면 이 예외가 적용되지 않아 뜨지 않습니다(영상 말이 없는 "사진 편집" 요청에는 해당하지 않습니다). 실사 표현이 없으면 예외가 아닙니다.

**영상 떨림 안내(0.18.1부터).** 아래 셋이 한 말 안에 모두 있으면 `renderboss-video` 를 가리키는 안내 한 줄이 붙습니다.

1. 영상: 영상·동영상·애니메이션·정지 컷·mp4 파일 이름 등.
2. 건축: 건축·건물·인테리어·외벽·벽돌·타일·창살 등. 거실처럼 방 낱말만 있을 때 "거실에서 찍은 영상"이면 붙지 않습니다.
3. 문제: 떨림·지글거림·깜빡임·아른거림·플리커가 생긴다고 말하거나("지글거려", "떨림이 있어") 고침·점검을 부탁할 때. 꾸며 주기만 하는 말("깜빡이는 새 영상")이나 애매한 말에는 붙지 않습니다.

예: "이 건물 영상 벽돌 무늬가 지글거려. 고쳐 줘".

**조용한 것:** 떨림이 생긴다는 말도 고쳐 달라는 말도 없는 부탁(깜빡이는 새 영상 만들기, "건물 영상 떨림"처럼 낱말만 있는 말), 이미 사진 한 장으로 만든 컷을 설명만 하는 말, 떨림을 고쳐 달라는 말 없이 자막·자르기·음악 같은 다른 작업이나 모니터 설정만 묻는 부탁, 건축과 무관한 영상(게임·강의·가족 영상), 화면·코드·앱·LED 의 깜빡임, 손떨림, 도면·CAD·BIM 부탁과 블렌더·스케치업·레빗 안에서 하는 작업. 이 도구들로 이미 뽑은 영상의 떨림을 고쳐 달라는 말에는 붙습니다. "영상이 흔들려"만으로는 붙지 않습니다.

**아직 안 되는 것:** 떨림 말이나 고침 부탁 없이 사진 한 장으로 정지 컷 영상을 만들어 달라는 부탁에는 영상 안내가 붙지 않습니다(후속 과제이니 `renderboss-video` 를 이름으로 불러 주세요). 안내 훅은 주제만 고릅니다. 새 영상을 만들어 달라거나 고치지 말라는 말이 섞여도 떨림 이야기가 있으면 안내가 붙을 수 있습니다. 안내문에는 “기존 건축 영상의 떨림을 점검·고치려는 요청일 때만 따르고, 아니면 무시하고 사용자 말을 따르라”는 조건이 함께 적히며, 따를지는 그 글을 읽는 AI 가 판단합니다. 다만 떨림을 고쳐 달라는 말 없이 자막·용량 같은 다른 작업을 부탁하면 떨림 이야기가 있어도 조용할 수 있습니다.

낱말로 판단하므로 놓치거나 더 붙을 수 있습니다. 안 붙으면 `renderboss-video` 를 이름으로 부르세요. Claude Code 는 지시서를 쓰고 확인까지만 하며, 영상 만들기는 확인·동의 뒤 Codex/Antigravity 에 맡깁니다. 새 대화에서 안내가 붙고 스킬이 실제로 불리는지는 **미확인**입니다.

입력의 앞 3,000자만 보고, 파일을 쓰거나 네트워크를 쓰지 않으며, 항상 정상 종료(0)합니다. 플러그인 자신의 폴더에서 작업할 때는 뜨지 않습니다.

## 10. 아키텍처와 파일 위치

세 겹으로 나뉩니다.

| 겹 | 맡은 일 | 파일 |
|---|---|---|
| 절차서(스킬) | Claude가 따를 순서와 약속 | `skills/renderboss/SKILL.md`, `generators.md`, `skills/renderboss-video/SKILL.md`, `skills/renderboss-motion/SKILL.md`, `skills/renderboss-thumbnail/SKILL.md` |
| 코드 | 지시서 만들기, 크기 측정, 마스크 합성, 기록, ComfyUI 연결 | `scripts/*.py`, `workflows/*.json` |
| 검수·안내 | 분리된 눈 검수, 안내 한 줄 | `agents/renderboss-reviewer.md`, `hooks/` |

#### 그림 2. 구조

플러그인 안의 부품과 바깥의 그림 도구, 내 작업 폴더가 어떻게 이어지는지 보여 줍니다.

```mermaid
flowchart LR
    U["사용자"] --> CL["Claude Code"]
    subgraph PLUG["RenderBoss 플러그인"]
        HK["안내 한 줄 훅: hooks"]
        SK["절차서: skills/renderboss"]
        SC["코드: scripts와 workflows"]
        RV["검수자: renderboss-reviewer"]
    end
    subgraph TOOL["그림 도구 (사용자가 고름)"]
        CX["Codex / Antigravity"]
        CF["ComfyUI"]
    end
    subgraph WORK["내 PC의 작업 폴더"]
        IN["원본 사진"]
        OUT["결과와 기록: outputs/renderboss"]
    end
    HK --> CL
    CL --> SK
    CL --> SC
    CL -->|"동의한 뒤 새로 실행"| CX
    SC -->|"동의 후 작업 제출, 기본은 이 PC"| CF
    CL -->|"전송 허용을 확인한 뒤"| RV
    IN --> SC
    SC --> OUT
```

1. 사용자는 Claude Code에 말합니다. 안내 한 줄 훅이 건축 이미지 말(과 건축 영상의 떨림 말)에 안내를 덧붙입니다.
2. Claude Code는 절차서를 따라 스크립트를 실행합니다. 스크립트는 원본 사진을 읽고 결과와 기록을 `outputs/renderboss` 에 남깁니다.
3. Codex·Antigravity는 Claude Code가 새로 실행하고, ComfyUI에는 플러그인의 연결 스크립트가 접속합니다. Codex·Antigravity 실행과 ComfyUI 작업 제출은 동의한 뒤에만 합니다. ComfyUI 연결 확인(`--check`)은 동의 전에도 할 수 있습니다. ComfyUI는 기본이 이 PC이고, 원격 서버는 별도 동의와 `--allow-remote`가 필요합니다.
4. 결과 비교는 읽기 전용 검수자가 맡습니다. 원본과 결과를 보내도 되는지 먼저 확인하세요.

```
SoDam-RenderBoss/
  .claude-plugin/    plugin.json, marketplace.json     플러그인·마켓플레이스 이름표
  agents/            renderboss-reviewer.md            읽기 전용 검수자
  hooks/             hooks.json, renderboss-hint.mjs   안내 한 줄 훅 (Node.js)
  skills/renderboss/ SKILL.md, generators.md           절차서, 도구별 명령·지시문 틀
  skills/renderboss-video/ SKILL.md                    영상 떨림 줄이기 절차서
  skills/renderboss-motion/ SKILL.md                   영상 제목·전후 비교 절차서
  skills/renderboss-thumbnail/ SKILL.md                 썸네일 시안 순서
  scripts/           render_guard.py, builtin_guard.py, comfy_connector.py, retouch_check.py, render_gate.py, av_check.py, plan_compare.py, cut_compare.py, send_copy.py, video_steady.py, video_motion.py, thumb_make.py
  workflows/         qwen-image-edit-2511.api.json, qwen-image-2512.api.json   ComfyUI 작업 설계도 틀
  tests/             단위 시험 (unittest)
  docs/              transfer-and-delivery, platform-notes, av_check-contract, render_gate-contract,
                     plan_compare-contract, video_steady-contract (각각 .md 와 .en.md), HANDOVER-archviz-router.md
  CHANGELOG.md, CHANGELOG.en.md
  LICENSE, NOTICE, LICENSES/MIT-upstream.txt, THIRD_PARTY_NOTICES.md, THIRD_PARTY_NOTICES.en.md
  requirements.txt   Pillow 10 이상 13 미만
  requirements-test.txt   시험용 PyYAML
  README.md, README.en.md
  claude/plugins/sodam-renderboss/   Claude Code에 설치되는 폴더 (루트 파일 25개의 똑같은 사본)
  codex/             Codex판 (안내: codex/README.md)
  agy/               Antigravity판 (설치 프로그램 install.py, 플러그인 plugins/sodam-renderboss/)
  .agents/plugins/   marketplace.json   Codex판 마켓플레이스 (codex/ 안의 플러그인을 가리킴)
  .github/workflows/ tests.yml          GitHub 자동 시험(CI)
  .gitignore, .gitattributes            git 설정 파일
```

Claude Code에 설치되는 것은 `claude/plugins/sodam-renderboss/` 폴더뿐입니다. 루트 시험·문서와 `codex/`·`agy/` 는 설치본에 들어가지 않습니다. 이 폴더의 파일은 루트 원본과 똑같아야 하며 시험(`tests/test_claude_install.py`)이 확인합니다. 원본을 고치면 사본도 함께 고치세요.

| 문서 | 위치 | 내용 |
|---|---|---|
| 이 문서 | `README.md` / `README.en.md` | 한·영 (내용 동일) |
| 도구별 명령 | [`skills/renderboss/generators.md`](skills/renderboss/generators.md) | Codex·Antigravity·ComfyUI 실행법과 지시문 틀 |
| 절차서 | [`skills/renderboss/SKILL.md`](skills/renderboss/SKILL.md) | Claude가 따르는 순서와 약속 |
| 라이선스 | [`LICENSE`](LICENSE), [`NOTICE`](NOTICE), [`LICENSES/MIT-upstream.txt`](LICENSES/MIT-upstream.txt) | [17장](#17-법률과-라이선스) |
| 외부 자료 고지 | [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) | 외부 프로그램·모델·계보 |
| 인계 문서 | [`docs/HANDOVER-archviz-router.md`](docs/HANDOVER-archviz-router.md) | 다른 플러그인의 안내표 정정 요청(2026-11-20). 저장소 공개 상태 표기는 2026-12-09에 현재 상태(공개)로 고쳤습니다. |
| 점검 도구 약속 | [`av_check`](docs/av_check-contract.md), [`render_gate`](docs/render_gate-contract.md), [`plan_compare`](docs/plan_compare-contract.md), [`video_steady`](docs/video_steady-contract.md) | 다른 프로그램이 부를 때의 입력·출력 |
| 전송·납품 안내 | [`docs/transfer-and-delivery.md`](docs/transfer-and-delivery.md) | 전송별 고지와 납품 확인표 |
| 운영체제 메모 | [`docs/platform-notes.md`](docs/platform-notes.md) | Windows 전용 부분과 macOS 확인 항목 |
| 변경 이력 | [`CHANGELOG.md`](CHANGELOG.md) | 판별 변경 내용 |

※ README 와 `docs/` 는 설치본에 들어가지 않습니다(v0.13.1 부터). 문서는 GitHub 첫 화면이나 내려받은 폴더에서 읽으세요. 설치본 갱신은 [4.4](#44-업데이트-끄기-제거)의 업데이트 명령 두 줄을 씁니다.

## 11. 보안과 데이터 흐름

#### 그림 3. 자료 흐름

사진과 지시문이 누구에게서 누구에게 가는지 보여 줍니다. 그림 도구와 검수에 쓰는 서비스에는 사진이 전달될 수 있습니다.

```mermaid
sequenceDiagram
    participant U as 사용자
    participant CL as Claude Code
    participant SC as 플러그인 스크립트
    participant TL as 그림 도구
    participant RV as 검수자
    U->>CL: 사진과 바꿀 내용을 말함
    CL->>SC: 지시서 준비 (--prepare)
    SC-->>CL: 작업지시서와 지시문
    CL->>U: 도구, 시간, 1회 실행을 알리고 확인
    U-->>CL: 동의
    Note over SC,TL: ComfyUI는 기본이 이 PC. 원격 서버는 별도 동의와 --allow-remote 필요
    alt Codex / Antigravity
        CL->>TL: 도구를 새로 실행해 지시문과 사진(편집: 원본, 참조) 전달
        TL-->>CL: 그림 파일
    else ComfyUI
        CL->>SC: ComfyUI 연결 도구 실행 (--run)
        SC->>TL: 작업 설계도와 사진(편집: 원본, 참조) 업로드
        TL-->>SC: 그림 파일
    end
    alt 그림 파일을 받지 못함
        CL-->>U: 실패 이유를 그대로 알림
    else 그림 파일을 받음
        CL->>SC: 결과 검증 (--finalize)
        SC-->>CL: 종료 코드와 검증 내용
        alt 종료 코드가 0이 아님
            CL-->>U: 실패 보고: errors 또는 거절 이유
        else 종료 코드 0
            Note over U,CL: 검수 전에 원본과 결과를 보내도 되는지 확인
            alt 전송을 허용함
                CL->>RV: 원본과 결과 비교 요청
                RV-->>CL: 검수 보고
                CL-->>U: 결과와 확인할 점
            else 허용하지 않음
                CL-->>U: 검수에 보내지 않았으니 직접 확인해 달라고 알림
            end
        end
    end
```

1. 사용자가 사진과 바꿀 내용을 말하면, Claude Code가 스크립트로 작업지시서를 준비합니다.
2. Claude Code가 그림 생성 확인을 구하고, 사용자가 동의합니다.
3. Codex·Antigravity는 Claude Code가 새로 실행해 지시문과 사진을 넘기고 그림 파일을 받습니다. ComfyUI는 연결 스크립트가 업로드하고 그림 파일을 받습니다. 편집에서는 원본과 참조 사진이 함께 갑니다. ComfyUI는 기본이 이 PC이고, 원격 서버는 별도 동의와 `--allow-remote`가 필요합니다.
4. 그림 파일을 받지 못하면 실패 이유를 알리고 끝냅니다.
5. 받았으면 스크립트가 검증합니다. 종료 코드가 0이 아니면 검수로 넘어가지 않고 실패를 알립니다.
6. 0이면 원본과 결과를 검수에 보내도 되는지 확인합니다. 생성에 동의한 것과는 별개이며, 플러그인 코드가 자동으로 묻지 않으니 직접 챙기세요.
7. 허용하면 검수자가 비교하고 Claude Code가 결과와 확인할 점을 알려 줍니다. 허용하지 않으면 직접 눈으로 확인합니다.

어디에 무엇이 남는지는 아래 표를 보세요.

| 데이터 | 어디로 가나요 | 어디에 남나요 | 알아둘 점 |
|---|---|---|---|
| 원본 사진 | 읽기만 합니다(수정·삭제 안 함) | 원본 위치 그대로 | 원본 사진과 결과 파일은 덮어쓰지 않습니다(결과는 새 파일로만 저장). 작업지시서(`…_job.json`)만 `--prepare`·`--run` 중에 내용이 갱신됩니다. |
| 사진·지시문 → Codex / Antigravity | 도구를 새로 실행해 작업 폴더의 사본(PC 경로 같은 숨은 정보를 뺀 것)을 보여 줌 | 각 도구의 내부 기록 폴더에 남을 수 있음 | 사용자 구독 사용량을 씁니다. 민감한 사진이면 알려 줍니다. |
| 사진 → ComfyUI | 기본은 이 PC, 원격 서버는 `--allow-remote`로 허용 | 서버의 `input/renderboss/`에 무작위 이름으로 업로드 사본이 남음 | 사용 후 서버를 확인하세요. 연결 도구에는 업로드 사본 삭제 기능이 없습니다. |
| 사진 → 검수(Claude Code) | 비교를 위해 제출한 원본과 결과의 사본(숨은 정보를 뺀 것)을 Claude Code가 처리 | 서비스와 계정에 따라 보관 방식이 다름 | 검수 전에 두 사진을 보내도 되는지 확인하세요. |
| 작업·기록 파일 | `--out-dir`(기본 `outputs/renderboss`) | 같은 폴더 | **이 PC의 폴더 경로가 적힙니다.** 남에게 보내기 전에 확인하세요. `outputs/` 는 git에 올리지 마세요(`.gitignore` 로 제외돼 있음). |
| API 키 | 이 플러그인은 다루지 않음 | - | 이미지 생성 API 키를 읽거나 요구하지 않습니다. |
| 훅 | 입력 문장의 앞부분을 글자 검사(메모리). 건축 문장으로 판단되면 지금 폴더가 플러그인 폴더인지만 읽기 전용으로 확인 | 남기지 않음 | 파일을 쓰거나 네트워크를 쓰지 않고 항상 정상 종료합니다. |
| Pillow 설치 | `--init` 을 실행했는데 Pillow가 없을 때만 `pip` 로 사용자 폴더에 설치(인터넷). 다른 명령은 설치하지 않고 멈춥니다 | 사용자 폴더 | `--no-install` 로 막을 수 있습니다. |

그 밖의 약속: ComfyUI를 켜거나 끄지 않고, 다른 사람의 대기열을 멈추는 명령(`/interrupt`)을 쓰지 않으며, 시간 초과 시 아직 **대기 중인 내 항목만** 취소합니다(이미 실행 중인 작업은 ComfyUI에서 계속 돌아가니 필요하면 ComfyUI에서 직접 멈추세요). 저장소 전체 이력을 검사해(2026-12-13 기준) 비밀키·토큰·개인키 패턴이 없음을 확인했습니다. 현재 저장소 파일에는 이메일 주소가 들어 있지 않습니다. 커밋 기록에 남은 작성자·병합자 주소는 GitHub이 제공하는 noreply 주소 3종과, 옛 이력(원본 프로젝트·옛 Codex 저장소 시절)에 남은 일반 이메일 주소 2개입니다.

### 개인정보와 외부 전송

**AI 초안, 법률 자문 전입니다.**

[전송별 고지와 납품 확인표](docs/transfer-and-delivery.md)에서 전송 내역, 원격 사본 관리, 권리 확인 항목과 이용 전·납품 시 AI 표시 문안을 확인하세요.

- **전송 전**에 고객이 외부 처리를 허용했는지 확인하세요. 외부 서비스에 생성이나 검수를 맡기면 제출한 사진·지시문·결과물이 해당 서비스로 전송됩니다. [Claude Code](https://code.claude.com/docs/en/legal-and-compliance), [Codex](https://openai.com/policies/terms-of-use/), [Antigravity](https://antigravity.google/terms/)의 약관과 계정별 보관·학습 이용·삭제 설정을 확인하세요. 반출이 금지된 자료는 대화창에도 올리지 마세요. 불필요한 얼굴·주소·차량 번호판·도면 표제란을 가리고 사진 위치 정보도 지우세요.
- **그림을 넘길 때의 숨은 정보**: Codex·Antigravity 에 넘기는 그림과 검수자에게 주는 그림은 원본이 아니라 사본입니다. 사본에서는 PNG 글자 조각, EXIF, XMP, 주석처럼 눈에 보이지 않는 정보(PC 폴더 경로나 위치가 들어갈 수 있는 곳)를 뺍니다. PNG·JPEG·WebP 는 다시 압축하지 않고 색 정보(ICC)와 방향 값은 남깁니다(색 정보 안의 글자는 그대로입니다). 원본은 바꾸지 않고, 사본을 못 만들면 원본을 대신 넘기지 않고 멈춥니다. BMP·GIF·TIFF 는 색당 8비트 이하의 흔한 색만 PNG 사본으로 만들고, 그 밖의 형식·색(16비트 TIFF, 색 프로파일이 든 BMP·GIF, TGA·PPM 등)은 만들지 않고 멈춥니다. 첨부할 수 있는 파일은 작업 JSON 의 `send_files` 에 해시와 함께 오르며, 넘기기 직전의 `--check-job` 은 그 목록 전부가 `--prepare` 가 만든 그대로인지 확인합니다. 준비가 실패하면 그 실행이 만든 파일만 지웁니다. `…_send` 폴더는 검수까지 끝나면 지워도 됩니다. **빠지지 않는 것:** 그림에 보이는 내용, 대화창에 직접 붙인 파일, Claude Code 가 직접 열어 본 원본, 지시문·대화에 적은 글(파일을 여는 데 필요한 경로 포함).
- **공유 전**에 결과 폴더를 확인하세요. 작업 기록(`*_job.json`, `*_manifest.json`)에 PC의 전체 경로가 들어갈 수 있습니다. 사진에 저장된 정보도 확인한 뒤 필요한 파일만 공유하세요. PC에서 지워도 서버 사본이나 백업은 남을 수 있습니다.
- **납품 전**에 원본 사진과 설계도를 해당 용도로 사용할 권리와 사진 속 인물의 초상 이용 동의를 확인하세요.

## 12. 한계와 주의

꼭 읽어 주세요.

- **해상도는 보장하지 않습니다.** 도구마다 다릅니다. ComfyUI의 마스크 없는 편집은 작업 해상도(약 1메가픽셀)로 나오고, Codex는 1회 관측에서 원본 크기를 유지했으며, Antigravity는 고정 비율로 나옵니다. 마스크 편집은 어느 도구든 원본 크기로 맞춰 합성합니다(비율이 3% 넘게 다르면 거절).
- **건물 형태 보존은 마스크 밖만 픽셀 단위로 보장**됩니다. 마스크 안쪽(색 맞춤·가장자리 섞기를 거침)과 마스크 없는 편집은 눈으로 확인해야 합니다. 눈으로 확인한 사례는 아직 1~2장입니다.
- **C2PA 출처 증명은 결과 파일에 남지 않습니다.** C2PA는 누가, 무엇으로 만들었는지를 파일 안에 적어 두는 기록입니다. Antigravity 원본 JPG에 있던 이 증명은 PNG 저장·`--finalize` 뒤 사라집니다(2026-12-17 실제 호출 2회에서 확인). 출처 증명이 필요하면 **원본 JPG를 따로 보관**하세요. 다른 도구의 그림은 확인하지 않았습니다.
- **입력 이미지가 ComfyUI의 `input/renderboss/` 폴더에 남습니다**(무작위 이름, 삭제 기능 없음). 민감한 이미지는 쓰기 전에 생각해 주세요.
- 작업 파일(`*_job.json`, `*_manifest.json`)에 **이 PC의 폴더 경로**가 적힙니다. 남에게 보내기 전에 확인하세요. 결과물 폴더(`outputs/`)는 git에 올리지 마세요.
- 자동 안내는 이미지가 아닌 작업에도 가끔 뜰 수 있습니다(예: "AI를 활용한 건설 …"). 안내일 뿐이며 무시해도 됩니다.
- 다른 사람이 쓰는 ComfyUI에서는 내 작업이 대기열 뒤에 섭니다. 시간 초과 시 아직 대기 중이면 **내 항목만** 취소하고, 이미 실행 중인 작업은 ComfyUI에서 계속 돌아갑니다. 다른 작업을 멈추는 명령은 쓰지 않습니다.
- 작업 파일과 이미지 경로는 **이 PC에서 내가 만든 것만** 읽는다는 전제로 만들었습니다. 작업 파일 크기를 미리 제한하지 않아 아주 큰 파일은 메모리를 많이 쓸 수 있고, 경로가 네트워크 공유(`\\서버\…`)이면 그 서버에 접속이 일어날 수 있습니다. 남이 보낸 작업 파일이나 공유 경로는 열기 전에 확인하세요.
- **아주 큰 사진:** 8,000×8,000(약 6천4백만 화소) 시험 그림으로 마스크 편집을 마무리할 때 메모리를 최대 약 1.6GB(1.55GiB) 쓰는 것을 측정했습니다(2026-12-09, 개발 PC 1회 측정). 0.16.2의 색 맞춤이 더해지면, 가로·세로 5000 마스크를 한 번 재 보니 마무리가 약 3초·1.6GB에서 약 8초·2.6GB로 늘었습니다. 약 1억 7천9백만 화소(178,956,970)를 넘는 그림은 Pillow의 기본 안전 한계에 걸려 거절되고(명령 사용법 안내 뒤에 오류 한 줄), 결과 파일은 남지 않습니다(14,000×14,000으로 확인. 한계값은 Pillow 설정에 따라 달라질 수 있음). 약 8천9백만 화소(89,478,485)를 넘는 그림은 `DecompressionBombWarning` 이라는 경고가 보일 수 있지만 계속 진행됩니다(13,000×13,000의 미리보기 만들기로 확인).
- **시험 환경** 정식 시험은 Windows 11의 격리 환경에서 진행했습니다. Linux 호환성은 WSL2의 Ubuntu에서 단위 시험으로 추가 확인했습니다. macOS, 독립 설치한 Linux, 22GB보다 작은 그래픽카드는 시험하지 않았습니다.
- **보정 확인 도구(`retouch_check.py`)는 의심 표시일 뿐입니다.** 시험 그림에서 9×9 픽셀 작은 물체와 41×31 픽셀 중간 물체는 기본 한도로 못 찾았고, 선이 하나도 없는 그림(전체 흰색 ↔ 전체 검정)은 면적이 전부 바뀌어도 "못 찾음"으로 나왔습니다. 아주 센 빛 기울기나 강한 JPEG 재저장(시험 그림의 품질 30)은 "의심"으로 나올 수 있습니다. 합성 시험 그림 한 장씩으로 본 값이므로, "못 찾음"이어도 눈으로 확인하세요.
- **영상 전 확인(`video-check`)은 기록을 대조할 뿐입니다.** 누가 실제로 봤는지 모르며, 기록을 꾸미거나 목록에서 컷을 빼거나 종류를 거짓으로 적으면 잡지 못합니다. 영상 도구가 부르지 않으면 막지 못합니다.
- **실내 지시문(`--space interior`)으로 실제 그림을 만든 결과는 미확인입니다.**
- **렌더 확인 도구의 `check`·`review` 는 참고용 표시일 뿐입니다.** 점수와 표시(소견)만으로는 작업을 막지 않고 종료 코드도 바꾸지 않으며(못 읽은 그림이 있을 때만 종료 1), 표시가 없다고 안전한 것도 아닙니다. 하얀 빈 그림도 빈 면 점수가 약 886 으로 높게 나와 700 은 "눈으로 보세요" 수준의 힌트이고, 반복무늬는 8~64 픽셀 간격만 봅니다. 사람이 찍혔는지는 판단하지 않고(`unknown`), 검토 기록은 입력한 값일 뿐 누가 봤는지 도구는 알 수 없습니다. 공유 폴더(UNC)·원격 폴더 읽기(운영체제가 처리함)와 Windows 밖에서 폴더를 지키는 방식은 개발 PC에서 실행해 확인하지 못했습니다(미확인). 외부 생성 서비스로 보내지 않는 것은 코드로 확인했습니다. `review` 의 `unseen` 목록이 비어 있어도 모든 것을 봤다는 증거가 아닙니다. 통과해도 눈으로 확인하세요.
- **소리 속도 확인 도구(`av_check.py`)는 숫자만 줍니다.** 음성 인식이 없어 속도는 대본 글자 수 ÷ 소리 길이이고, 쉼은 0.26초 이상만 찾으며, 기준값은 모두 시작값(추정)입니다. 숫자·영문은 세지 않고, 판정은 없으며, 사람이 들어야 합니다. `duration`(v0.8.0 부터)은 길이와 영상·소리 줄기 유무만 내며 영상을 봤다는 뜻이 아니고, 쓰려면 ffmpeg 를 따로 설치해야 합니다. `sheet`(v0.9.0 부터)는 일부 프레임만 뽑으며 그림과 숫자는 판정이 아니고, 읽는 도중 파일이 바뀌는 것을 모두 막지는 못합니다. `compare`(v0.9.0 부터)는 몇 장만 견주는 차이 숫자이고 거울 뒤집힘·잘라내기는 검사하지 않으며, 7.1 외의 ffmpeg 빌드와 macOS·Linux 에서는 미실측입니다. 이 문서의 실행값은 합성 톤 소리와 단색 합성 영상으로 낸 것이고 실제 사람 목소리·실제 건축 영상에서는 미확인입니다.
- **영상 떨림 줄이기(`video_steady.py`, v0.18.0 부터)는 떨림을 없애 주지 않습니다.** `still` 은 그림 속 움직임이 모두 멈추고, `topaz` 는 줄일 뿐이며 잔무늬가 매끈해질 수 있습니다. 실제 건축 영상에서의 효과는 미확인이고, `measure` 숫자는 판정이 아닙니다.
- **영상 제목·전후 비교(`video_motion.py`, v0.19.0 부터)의 한계:** 안내 훅이 없고, 그대로 복사한 소리는 일부 재생기에서 안 들릴 수 있으며, 두 그림이 같은 시점인지 판단하지 못하고, 맑은 고딕의 영상 사용 조건과 새 대화에서의 동작은 미확인입니다([8.10](#810-video_motionpy-영상-제목과-전후-비교)).
- **썸네일 시안(`thumb_make.py`, v0.20.0 부터)의 한계:** 전·후 그림이 같은 시점인지 확인하지 못하고, 글꼴 조건 문구는 글꼴 파일의 것을 읽을 뿐이며, 올리는 곳의 용량 제한과 새 대화에서의 동작은 미확인입니다([8.11](#811-thumb_makepy-썸네일-시안)).
- **도면·모델 표 비교 도구(`plan_compare.py`)의 수치는 힌트입니다.** 짝은 가장 가까운 이웃이어서 엉뚱한 요소와 짝이 될 수 있고, 최댓값이 작아도 어긋남이 작다는 뜻이 아닙니다. 20 mm 는 맞춤 검사의 기준이라 20 mm 이하의 어긋남은 그 검사로 잡지 못하고, 두 표가 같이 틀린 맞춤 오류도 잡지 못합니다. 방과 벽 두께는 견주지 않고 독립 출처는 언제나 미확인이며, 종료 0 을 통과로 읽으면 안 됩니다([8.8](#88-plan_comparepy-도면모델-표-비교)).
- **도구 속도·품질:** [2장](#2-주요-기능) 표의 수치는 1회 측정(1회 관측)입니다. 도구 버전과 계정 상태에 따라 달라집니다.

### 실측 결과 (개발 PC 1대, 2026-11-20, ComfyUI)

| 시험 | 결과 |
|---|---|
| 마스크 편집(1672×941, 하늘 영역만) | 약 120초. 보호 영역 1,101,848픽셀 중 **바뀐 것 0개**, 편집 영역은 대부분 변경 |
| 새 이미지(16:9) | 약 128초, 1792×1008 |
| 참조 이미지를 함께 쓴 편집 | 약 130초, 정상 완료 |
| 출력 비율 | 입력과 같은 비율로 작업(1672×941 → 1392×784, 비율 차이 약 0.07%) |

## 13. 문제 해결

아래 오류문은 영어 원문 그대로 Claude가 전해 주는 경우가 많습니다. 오류문의 일부만 맞아도 해당 줄을 보세요.

| 증상 | 원인과 해결 |
|---|---|
| `claude` 를 찾을 수 없다고 나옴 | Claude Code가 설치되지 않았거나, 설치 직후라 터미널이 아직 모릅니다. [4.1](#41-공식-다운로드-주소)의 공식 안내대로 설치하고, 터미널을 닫았다가 새로 여세요. |
| `claude plugin install …` 가 오류로 끝남 | 인터넷 연결을 확인하고 같은 명령을 한 번 더 입력하세요. 그래도 안 되면 오류문 전체를 복사해 아래 GitHub 이슈에 올려 주세요(키·폴더 경로는 가리고). |
| 설치는 됐는데 RenderBoss가 반응하지 않음 | 설치 뒤 **새로 연** Claude Code에서만 적용됩니다. `claude plugin list` 에서 `Status: ✔ enabled` 인지 확인하고, 그 폴더에서 `claude` 를 다시 여세요. 그래도 안 되면 "RenderBoss 절차로 이 사진을 고쳐줘"처럼 분명히 말해 보세요. |
| 그림 도구(Codex·Antigravity)가 로그인·권한 문제로 실패 | 해당 도구를 터미널에서 직접 열어 로그인을 마친 뒤 다시 하세요(Codex는 `codex login status` 로 로그인 상태를 봅니다). 이때 나오는 정확한 오류문은 이 문서에서 확인하지 못했습니다. |
| `python` 을 찾을 수 없거나 스토어가 열림 | Python을 설치하거나([5장 3단계](#5-빠른-시작)의 방법) Claude에게 "python 대신 `py -3` 으로 실행해 줘"라고 말하세요. |
| `Pillow is missing` | Claude에게 "Pillow 설치해 줘"라고 하세요. 개발자는 `--init` 을 실행하거나 `pip install -r requirements.txt` 를 실행합니다. |
| "ComfyUI is not reachable" (연결 실패를 뜻하는 숫자 3으로 끝남) | ComfyUI가 꺼져 있거나 주소가 다릅니다. 켠 뒤(브라우저에서 `http://127.0.0.1:8188` 이 열리면 켜진 것) 다시 하세요. 주소가 다르면 Claude에게 ComfyUI 주소를 알려 주세요(개발자: `--comfy-url` 또는 `RENDERBOSS_COMFY_URL`). |
| "No … found in ComfyUI" | 필요한 모델 또는 ComfyUI-GGUF 확장이 없습니다. [3장](#3-사전-준비물과-필요-프로그램) 파일을 확인하세요. |
| "Timed out" | 오래 걸렸습니다. 이미 실행 중이면 ComfyUI에서 계속됩니다. Claude에게 "기다리는 시간을 늘려서 다시 해 줘"라고 하세요(개발자: `--timeout`). |
| "already exists" / "use a new --attempt" | 같은 `--prefix`·`--attempt` 는 다시 못 씁니다(덮어쓰기 방지). Claude에게 "다시 해 줘"라고 하면 새 시도 번호로 만듭니다(개발자: 이름을 바꾸거나 `--attempt 2`). |
| "Masked edit output aspect ratio differs from the primary image" | 마스크 편집의 결과 비율이 원본과 3%를 넘게 어긋났습니다. 결과·기록 파일은 만들어지지 않습니다. 다시 시도하세요(Antigravity는 고정 비율이라 걸릴 수 있습니다). |
| "does not match the requested proportions … nothing was saved" | ComfyUI가 요청한 작업 크기와 다른 비율의 그림을 돌려줬습니다. 아무것도 저장되지 않았으니 다시 하세요(ComfyUI에서만 나옵니다). |
| `Mask must be RGBA …` / `Mask dimensions must match …` | 마스크를 투명도가 있는 PNG로, 원본과 같은 크기로 다시 만드세요. |
| `Image size (… pixels) exceeds limit of 178956970 pixels` (끝에 "decompression bomb" 문구) | 사진이 너무 큽니다(약 1억 7천9백만 화소 초과). 크기를 줄인 사본으로 다시 하세요. 결과 파일은 만들어지지 않습니다. |
| `--prefix must contain only letters, digits, underscores, or hyphens` | 파일 이름 앞부분에는 영문·숫자·`_`·`-` 만 쓰세요(한글·공백·`\`·`/` 불가, 첫 글자는 영문 또는 숫자). |
| "Only this PC (127.0.0.1 / localhost) is allowed" | 다른 PC 주소가 거절된 것입니다. 정말 필요하면 [7장](#7-설정-방법)의 `--allow-remote` 경고를 읽고 직접 붙이세요. |
| 안내가 빠지거나 훅 오류가 보임 | Node.js가 없으면 **안내 훅만** 실패합니다(`node: command not found`, 종료 코드 127). Git Bash가 있는 Windows PC에서 `claude -p` 로 확인했고, Git Bash 없이 PowerShell로 실행되는 PC의 코드는 미확인입니다. 플러그인은 불러와지고 따로 알려 주지 않았습니다(대화형 화면 표시는 미확인). `node --version` 으로 확인하고 필요하면 [Node.js를 설치](#41-공식-다운로드-주소)하세요. 플러그인 폴더 안에서는 원래 안내가 생략됩니다. |
| `failed to load: cache-miss` (`claude plugin list`) | 가능한 원인 중 하나는 폴더로 설치한 뒤 그 폴더를 옮기거나 이름을 바꾼 것입니다(다른 원인은 확인하지 않았습니다). 그런 경우라면 `claude plugin marketplace add "<새 폴더 경로>"` 뒤 Claude Code를 새로 여세요([4.2](#42-플러그인-설치)). |
| "Could not confirm that this job file is in the folder it was written in (folder in the job file: ...; folder it is in now: ...). No picture or prompt was read and nothing was saved. If the drive of the folder in the job file is disconnected or access to it is blocked: connect it or allow access again, then run the same command again. If you moved or copied the work folder: Run --prepare again with the pictures in the folder you work in now and a new --attempt (or --prefix), then use the new --job. Use a picture you already made only if the pictures and instructions are the same; otherwise make a new one." | 작업 파일이 처음 만든 폴더에 있다고 확인하지 못해 멈췄습니다. 원인은 단정하지 않습니다. 그림·지시문은 읽지 않았고 저장도 하지 않았습니다. ① 작업 파일에 적힌 폴더의 드라이브가 끊겼거나 접근이 막혔으면: 연결하거나 접근을 허용한 뒤 **같은 명령**을 다시 실행합니다. ② 작업 폴더를 옮기거나 복사했으면: **지금 폴더의 그림으로** `--prepare` 를 새 `--attempt`(또는 `--prefix`)로 다시 하고 새 `--job` 을 씁니다. 이미 만든 그림은 그림과 지시가 같을 때만 다시 씁니다. 그림 폴더만 바꾼 경우는 알아채지 못합니다. 그림 도구에 넘기기 전 확인(`--check-job`)은 AI가 따르는 절차이며 코드가 강제하지 않습니다. |
| "This job file does not record the folder it was written in and mixes a relative prompt path with full picture paths, ..." | 만든 폴더 기록이 없는 작업 파일에 상대 경로와 전체 경로가 섞여 있어, 복사본인지 알 수 없어 멈췄습니다. 그림·지시문은 읽지 않았고 저장도 하지 않았습니다. **지금 쓰는 그림으로** `--prepare` 를 새 `--attempt`(또는 `--prefix`)로 다시 하세요. |
| 안내가 건축이 아닌 작업에도 뜸 | 정상입니다(안내일 뿐). 계속 거슬리면 `claude plugin disable sodam-renderboss`. |
| 결과가 마음에 안 듦 | Claude에게 다시 해 달라고 하세요. 새 시도로 이어집니다(`--attempt` 증가). |
| 마스크 없이 돌렸더니 건물 세부(창·기둥)가 바뀜 | 마스크 없는 편집은 건물 형태 보존을 코드가 보장하지 못하는 방식입니다([12장](#12-한계와-주의)). 바꿀 곳만 투명한 마스크([6.3](#63-마스크-만들기))를 만들어 다시 하세요. |

그래도 해결되지 않으면 GitHub 이슈(https://github.com/sodam-ai/SoDam-RenderBoss/issues)에 올릴 수 있습니다. **사진, 폴더 경로가 든 작업 파일, 키는 올리지 마세요.**

## 14. 테스트와 배포 방법

**[개발자·관리자]**

저장소 루트에서 아래 명령을 차례로 실행하세요(PowerShell 기준). 처음 두 줄은 시험용 가상환경(이 저장소만 쓰는 Python 설치 공간)을 만들고 켭니다. PyYAML은 GitHub Actions 워크플로 검사에만 필요합니다.

```
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-test.txt "ruff==0.16.2"
python -B -X utf8 -m unittest discover -s tests -t .
python -m ruff check --no-cache scripts tests claude agy
claude plugin validate .
```

다른 두 판은 시험이 따로 있습니다. 아래 명령은 자동 시험(CI, `.github/workflows/tests.yml`)이 쓰는 것과 같습니다. 각 폴더 안에서 실행하세요: `codex/` 에서는 `python -B -X utf8 -m unittest discover -s tests` 와 `python -m ruff check --no-cache scripts tests`, `agy/` 에서는 `python -B -X utf8 -m unittest discover -s tests`. 루트의 ruff 명령은 `claude/`·`agy/` 폴더도 함께 검사합니다. 운영체제별로 다른 부분과 macOS에서 확인할 항목은 [`docs/platform-notes.md`](docs/platform-notes.md)에 모아 두었습니다.

| 항목 | 내용 |
|---|---|
| 단위 시험 | [1장 표](#현재-상태-한눈에)의 자동 시험 줄에 있는 개수와 건너뜀 수는 환경에 따라 달라집니다. 루트 개수에는 판 사이 일치 검사가 들어 있습니다. Pillow가 없을 때의 동작을 보는 루트 시험 1개는 격리 모드에서도 Pillow가 보이는 환경에서 건너뜁니다(`Pillow is visible in isolated mode on this machine`). 같은 동작(Pillow가 없으면 세 판 모두 짧은 안내문과 함께 멈춤)은 자동 시험의 별도 단계가 Pillow 없는 임시 가상환경에서 한 번 더 확인합니다. `codex/` 는 3.10에서 3.11 이상 전용 검사 7개를 건너뜁니다 |
| 시험 개수를 읽는 법 | [1장 표](#현재-상태-한눈에)의 개수는 날짜가 붙은 **실측**이라 시험을 더하면 늘어납니다. 합격 여부는 개수가 아니라 실패 0개로 봅니다. |
| 코드 검사 | `ruff check scripts tests claude agy` 통과, `codex/` 폴더 안에서 `ruff check scripts tests` 통과 |
| 자동 시험(CI) | `.github/workflows/tests.yml`: Pull Request와 `main` 변경마다 GitHub의 Windows에서 Python 3.10 · 3.11 · 3.12 · 3.14 · 3.15로 세 판의 시험과 코드 검사를 돌립니다. Pillow가 없는 임시 가상환경에서 세 판의 `render_guard.py --init --no-install` 이 안내문과 함께 멈추는지도 한 번 확인합니다. 비밀키와 쓰기 권한을 쓰지 않고, 실제 그림도 만들지 않습니다(Codex · Antigravity는 시험용 대역). 결과는 Pull Request 화면과 저장소의 Actions 탭에 나옵니다 |
| 꾸러미 검사 | `claude plugin validate .` 통과(경고 1건: 아이콘 없음) |
| 빌드 | 없음(해당 없음). Claude Code판 설치본은 저장소 안의 `claude/plugins/sodam-renderboss/` 폴더 그대로입니다. |
| 실서버 시험 | ComfyUI는 2026-11-20·21(0.1.0 이전 코드)에 실제 그림 생성을 통과했습니다. 0.1.1 이후는 모델 없는 서버로 연결 구간만 확인했고 **실제 생성은 미확인**입니다. Codex·Antigravity는 2026-12-02에 1회씩 실제로 돌려 측정했습니다. 이번 문서 작성 중에는 모델을 호출하지 않았습니다(미실행). 아직 확인되지 않은 항목은 [`generators.md`](skills/renderboss/generators.md)의 "무엇이 확인되지 않았나"에 있습니다. |
| 시험이 문서를 지킴 | 일부 시험이 README의 핵심 문구(설치 명령, 오류문, 기본값 등)를 검사합니다. README를 고치면 시험이 실패할 수 있으니 고친 뒤 시험을 다시 돌리세요. |

**배포 방법**

작업 브랜치의 변경을 Pull Request로 `main`에 병합하면 사용자는 `main`에서 설치할 수 있습니다. `.claude-plugin/plugin.json`과 `.claude-plugin/marketplace.json`의 Claude Code판 버전은 같은 번호로 맞춥니다. 두 번호가 일치하는지 자동 시험으로 확인합니다. 병합 후 같은 번호로 Git 태그와 [GitHub 릴리스](https://github.com/sodam-ai/SoDam-RenderBoss/releases)를 만듭니다. 설치한 플러그인은 `claude plugin marketplace update sodam-renderboss-marketplace` 다음 `claude plugin update sodam-renderboss@sodam-renderboss-marketplace` 로 갱신하고 Claude Code를 다시 시작하세요.

## 15. 업데이트 내용 요약

Git 기록(병합 커밋과 개별 커밋 제목)에서 가져왔습니다. GitHub 화면 설정처럼 Git 기록에 남지 않는 변경은 해당 항목에 따로 적었습니다. 항목을 눌러 펼치세요.

0.2.0부터 0.23.0까지의 변경 사항은 [판별 변경 이력](CHANGELOG.md)에서 볼 수 있습니다.

<details>
<summary><strong>Claude Code판 0.23.0 · Codex판 0.23.0 · Antigravity판 0.22.0</strong> (2027-01-02, Release v0.23.0) 선 좌표로 선 그림 넣기</summary>

- **선 그림 PNG 가 없어도 됩니다.** 대화 글로 준 선 좌표와 설명 한 줄을 "의도 → 장면" 한 장에 직접 그립니다. 자세한 내용은 [변경 이력](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.22.0 · Codex판 0.22.0 · Antigravity판 0.21.0</strong> (2027-01-02, Release v0.22.0) 의도 → 장면 한 장</summary>

- **마지막 한 장 "의도 → 장면".** 새 스킬 `renderboss-intent` 로 의도·선 그림, 실사화 전 3D, 완성 장면, 확인 네 칸을 한 장에 놓습니다. 자세한 내용은 [변경 이력](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.21.0 · Codex판 0.21.0 · Antigravity판 0.20.0</strong> (2027-01-01, Release v0.21.0) 검수 점검 네 가지</summary>

- **결과 그림 검수에 점검 네 가지를 더했습니다.** 받침(뜬 물건), 겹침(서로 뚫고 지나간 곳), 방향(쓸 수 없는 쪽을 향한 것), 그림자(원본과 방향·길이 대조)입니다. 원본에 이미 있던 것과 직접 요청한 변경은 실패로 하지 않습니다. 실제 그림에서 검수 AI 가 얼마나 잘 적용하는지는 미확인입니다. 자세한 내용은 [변경 이력](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.20.0 · Codex판 0.20.0 · Antigravity판 0.19.0</strong> (2027-01-01, Release v0.20.0) 썸네일 시안</summary>

- **건축 작업의 썸네일 시안을 올릴 곳 6곳에 맞춰 곳마다 두 개씩 만듭니다.** 그림은 자르거나 늘이지 않고 글자는 받은 그대로만 넣으며, 게시하지 않습니다. 새 대화에서 실제로 불리는지는 미확인입니다. 자세한 내용은 [8.11](#811-thumb_makepy-썸네일-시안)과 [변경 이력](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.19.0 · Codex판 0.19.0 · Antigravity판 0.18.0</strong> (2027-01-01, Release v0.19.0) 영상 제목과 전·후 비교</summary>

- **건축 영상·사진에 제목을 넣고, 전·후 그림 두 장으로 비교 영상을 만듭니다.** 글자는 받은 그대로만 넣고, 기본은 건물을 가리지 않는 바깥 띠입니다. 새 대화에서 실제로 불리는지는 미확인입니다. 자세한 내용은 [8.10](#810-video_motionpy-영상-제목과-전후-비교)과 [변경 이력](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.18.1 · Codex판 0.18.1 · Antigravity판 0.17.1</strong> (2026-12-31, Release v0.18.1) 영상 떨림 요청에도 안내</summary>

- **"이 건물 영상이 지글거려"처럼 말해도 안내 한 줄이 붙습니다.** 떨림 이야기가 없는 새 영상 만들기·일반 편집과 건축과 무관한 영상에는 붙지 않습니다. 낱말로 판단하며, 새 대화에서 실제로 불리는지는 미확인입니다. 자세한 내용은 [9장](#9-작동-방법과-워크플로우)과 [변경 이력](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.18.0 · Codex판 0.18.0 · Antigravity판 0.17.0</strong> (2026-12-31, Release v0.18.0) 영상 떨림 줄이기</summary>

- **지글거리는 건축 영상의 떨림을 줄이는 도구를 더했습니다.** 멈춘 장면은 사진 1장으로 영상을 만들고, 움직이는 컷은 이미 설치한 Topaz Video AI 로 다시 만들며, 전·후 수치를 잽니다. 떨림이 없어진다고 보장하지 않고, 실제 건축 영상의 효과는 미확인입니다. 자세한 내용은 [8.9](#89-video_steadypy-영상-떨림-줄이기)와 [변경 이력](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.17.0 · Codex판 0.17.0 · Antigravity판 0.16.0</strong> (2026-12-30, Release v0.17.0) 소품을 실제 제품처럼 바꾸는 사진 방식</summary>

- **사진 방식에 '실제 제품처럼'(`real_products`)을 더했습니다.** 물건의 자리·크기·개수·종류와 건물·창·큰 가구 자리는 지키고, 상자처럼 단순한 가구·소품의 생김새는 실제 제품처럼 바꾸게 지시합니다. 기존 두 방식의 지시 문장은 그대로이고 기본값은 없습니다. 실제 그림으로는 아직 확인하지 않았습니다. 자세한 내용은 [변경 이력](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.16.3 · Codex판 0.16.3 · Antigravity판 0.15.3</strong> (2026-12-30, Release v0.16.3) 넘기는 그림에서 숨은 정보 빼기</summary>

- **다른 AI 에게 넘기는 그림에서 숨은 정보를 뺍니다.** PC 폴더 경로가 들어 있을 수 있는 글자 조각·EXIF·XMP 를 뺀 사본을 만들어 그 사본만 넘깁니다. 그림에 보이는 내용은 그대로입니다. 자세한 내용은 [변경 이력](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.16.2 · Codex판 0.16.2 · Antigravity판 0.15.2</strong> (2026-12-29, Release v0.16.2) 마스크 고침의 네모 경계 줄이기</summary>

- **마스크 고침의 경계 자국 줄이기.** 마스크 밖은 원본 그대로 두고, 안쪽 색을 둘레에 맞추며 가장자리를 섞습니다. 자세한 내용은 [변경 이력](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.16.1 · Codex판 0.16.1 · Antigravity판 0.15.1</strong> (2026-12-28, Release v0.16.1) 사진 느낌 우선에서 가구 지키고 새 물건 넣지 않기</summary>

- **'사진 느낌 우선' 지시 문장 고침.** 가구·붙박이·설비의 모양·구성·색을 지키고, 원본에 없는 물건을 넣지 않게 지시합니다. '물건 그대로' 지시 문장은 바뀌지 않았습니다. 차이는 [6.2](#62-claude가-물어보는-것)에 있습니다. 실제 그림은 실내·외관 4장을 눈으로만 보았습니다.

</details>

<details>
<summary><strong>Claude Code판 0.16.0 · Codex판 0.16.0 · Antigravity판 0.15.0</strong> (2026-12-27, Release v0.16.0) 사진 방식 고르기와 컷 나란히 비교</summary>

- **사진 방식 두 가지.** "물건 그대로" 또는 "사진 느낌 우선". 작품마다 한 번 묻고 기본값은 없습니다. 차이와 시험 수치는 [6.2](#62-claude가-물어보는-것)에 있습니다.
- **컷 나란히 비교.** `cut_compare.py` 가 컷 2~6장을 나란히 붙이고, AI가 적은 내용을 다른 물건 표로 만듭니다. 자동으로 다시 만들지 않습니다. 실제 그림으로는 미확인입니다.

</details>

<details>
<summary><strong>Claude Code판 0.15.2 · Codex판 0.15.2 · Antigravity판 0.14.2</strong> (2026-12-27, Release v0.15.2) 복사·이동한 작업 폴더에서 멈추고 알리기</summary>

- **작업 파일이 있는 폴더 확인.** 작업 파일이 준비(`--prepare`)한 폴더에 있다고 확인되지 않으면, 그림·지시문을 읽지 않고 멈추며 할 일을 알려 줍니다(종료 코드 2). 예전 판이 만든 작업 파일도 확인합니다. 작업 폴더는 두고 그림 폴더만 바꾼 경우는 알아채지 못합니다.
- **다음 할 일 한 줄.** 입력 그림이 없을 때, 폴더에 쓸 수 없거나 드라이브·폴더·파일이 없을 때, Antigravity 설치 폴더에 표시 파일이 없을 때 다음에 할 일을 적습니다.
- **문서.** "이럴 때 → 이렇게" 표를 더하고, 폴더를 옮겼을 때의 오류 문구(`cache-miss`)와 Node.js가 없을 때의 종료 코드를 시험한 값으로 고쳤습니다.

</details>

<details>
<summary><strong>Claude Code판 0.15.1 · Codex판 0.15.1 · Antigravity판 0.14.1</strong> (2026-12-27, Release v0.15.1) 평소 말에도 안내, 빠진 참고 사진 알림</summary>

- **평소 말에도 안내.** "거실.png 를 실제 사진처럼", "진짜 찍은 것처럼", "실사화" 처럼 실사를 뜻하는 말에 방·건물 낱말이 함께 있으면 안내 한 줄이 붙습니다. 실사를 뜻하는 말이 분명한 부탁은 만든 그림을 "나중에 영상에 넣을 거"라는 말이 있어도 조용해지지 않습니다. 다만 영상을 말하면서 자막·편집·쇼츠·릴스 같은 영상 작업까지 말하면 조용합니다. 그 밖에 영상을 말하는 부탁과 CAD·3D·블렌더 부탁은 전처럼 조용합니다. "음식 사진", "강아지 사진", "인물 사진" 같은 말이 있으면 새 규칙으로는 붙이지 않습니다. (0.18.1부터는 건축 영상의 떨림을 말하는 부탁에 영상 안내가 붙습니다.)
- **빠진 참고 사진.** 재질·빛 참고 사진이 없으면 준비(`--prepare`) 때 화면 경고로도 알리고, 스킬 설명에 "답에 빼지 말고 적기"를 더했습니다. 답에 적는 것은 문구 규칙이라 코드가 강제하지는 못합니다.

</details>

<details>
<summary><strong>Claude Code판 0.15.0 · Codex판 0.15.0 · Antigravity판 0.14.0</strong> (2026-12-26, Release v0.15.0) 영상 전 확인의 새 칸과 빛 설명 알림</summary>

- 영상 전 확인 목록(`cuts.json`)에 선택 칸 4개를 더했습니다. 사람이 크게 나오는 대표 그림(`representative_people`)은 사람의 확인 기록이 있어야 통과합니다.
- 빠진 참고 사진, 서로 어긋난 빛 설명, 원본보다 작은 결과를 알려 줍니다. 알림일 뿐 막지 않습니다.

</details>

<details>
<summary><strong>Claude Code판 0.14.3 · Codex판 0.14.3 · Antigravity판 0.13.3</strong> (2026-12-26, Release v0.14.3) 일부 IT 설계 요청에는 조용히, Antigravity 전역 설치 안내</summary>

- 아주 뻔한 IT 설계 표현 일부와 "건설적" 같은 말만 거릅니다. 그 밖의 IT 요청(예: "of our new React app", "of our platform", "우리 앱의 architecture")에는 안내가 붙을 수 있습니다. 건축 요청인데 안 붙는 문장도 드물게 있습니다(예: "architecture of our system"으로 끝나는 문장, "software architecture … new museum").
- Antigravity판: 전역 설치와 프로젝트 폴더 설치를 둘 다 하면 안내가 2번 나올 수 있습니다. 전역 하나만 설치하기를 권장합니다. 이미 있는 프로젝트 사본은 `python agy/install.py --project "<내 프로젝트 폴더>" --uninstall` 로 지웁니다.
- 한계: 0.13.2 이하 프로젝트 설치본은 예전 판정 그대로입니다. 건물 이름 목록 밖의 이름(예: "Cloud Architecture Lab")은 IT 설계 말로 보여 안내가 없을 수 있습니다. 로그인한 Antigravity 대화, 데스크톱·IDE, 작업공간 신뢰·제외 설정에서의 동작은 **미확인**입니다.

</details>

<details>
<summary><strong>Claude Code판 0.14.2 · Codex판 0.14.2 · Antigravity판 0.13.2</strong> (2026-12-26, Release v0.14.2) 영상 비교의 비스듬한 회전 감지와 끊긴 답 처리</summary>

- FFmpeg 8 에서도 비교 대상으로 고른 영상 줄기가 비스듬히(0·90·180도가 아니게) 돌아가 있으면 `video_rotation_unsupported` 로 알립니다.
- `av_check.py` 의 답이 보내는 중에 끊기면 아무것도 덧붙이지 않고 종료 코드 2로 끝납니다.
- Claude Code판 검수 보고는 미확인이 있으면 "사용 가능" 대신 미확인 건수와 목록을 적습니다.

</details>

<details>
<summary><strong>Claude Code판 0.14.1 · Codex판 0.14.1 · Antigravity판 0.13.1</strong> (2026-12-26, Release v0.14.1) 도면 단위 ‘확인됨’ 안내</summary>

- 대조 보고에서 단위가 `confirmed` 이면 설명 칸 `units_note` 가 함께 나옵니다. 치수를 도면과 대조했다는 뜻은 아닙니다.
- 판정, 종료 코드, 표 형식은 그대로입니다.

</details>

<details>
<summary><strong>Claude Code판 0.14.0 · Codex판 0.14.0 · Antigravity판 0.13.0</strong> (2026-12-25, Release v0.14.0) 영상 전 검수 확인과 실내 지시문</summary>

- 영상에 넣기 전에 그림마다 검수 기록이 있는지 확인하는 `video-check` 를 더했습니다.
- 실내 사진용 지시문(`--prepare --space interior`)을 더했습니다. 실제 생성 결과는 미확인입니다.

</details>

<details>
<summary><strong>Claude Code판 0.13.1 · Codex판 0.13.0 · Antigravity판 0.12.0</strong> (2026-12-25, Release v0.13.1) Claude 설치 크기 줄임</summary>

- Claude Code판은 이제 `claude/plugins/sodam-renderboss/` 폴더(약 451KB)만 설치합니다. 기능은 그대로입니다.

</details>

<details>
<summary><strong>Claude Code판 0.13.0 · Codex판 0.13.0 · Antigravity판 0.12.0</strong> (2026-12-24, Release v0.13.0) 벽 끝점 거리 참고 수치</summary>

- `plan_compare.py` 가 벽 끝점 거리를 참고값으로 냅니다([8.8](#88-plan_comparepy-도면모델-표-비교)). Codex판은 새 세션의 `/hooks` 를 확인하세요.

</details>

<details>
<summary><strong>Claude Code판 0.12.2 · Codex판 0.12.2 · Antigravity판 0.11.2</strong> (2026-12-24, Release v0.12.2) 비스듬한 벽의 짝 바뀜 줄임</summary>

- `plan_compare.py` 가 비스듬한 벽을 서로 바꿔 짝짓던 경우 일부를 고쳤습니다.

</details>

<details>
<summary><strong>Claude Code판 0.12.1 · Codex판 0.12.1 · Antigravity판 0.11.1</strong> (2026-12-23, Release v0.12.1) 십자 벽의 짝 빠짐 고침</summary>

- `plan_compare.py` 가 십자 모양(가운데가 같은 벽 두 개)에서 짝을 빠뜨리던 문제를 고쳤습니다([8.8](#88-plan_comparepy-도면모델-표-비교)). 벽은 방향 차이가 45도 이내일 때만 짝 후보입니다(길이가 0인 벽은 예외).
- Codex판 플러그인 스크립트 `plan_compare.py` 가 바뀌었으므로 새 Codex 세션의 `/hooks` 에서 안내 훅 상태를 확인하세요. 다시 승인해야 할 수 있습니다.
- 버전: Claude 0.12.1, Codex `0.12.1+codex.20261223181834`, Antigravity 0.11.1. 자세한 내용은 [CHANGELOG](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.12.0 · Codex판 0.12.0 · Antigravity판 0.11.0</strong> (2026-12-23, Release v0.12.0) 도면 표의 반올림 표시 받기</summary>

- `plan_compare.py` 가 표의 선택 칸 `rounded`(좌표나 두께를 1 mm 에 맞춘 벽 표시)를 받아 보고에 그대로 싣습니다. 비교 방식은 그대로이며, 적힌 벽은 사람이 확인해야 합니다([8.8](#88-plan_comparepy-도면모델-표-비교)).
- Codex판 플러그인 스크립트 `plan_compare.py` 가 바뀌었으므로 새 Codex 세션의 `/hooks` 에서 안내 훅 상태를 확인하세요. 다시 승인해야 할 수 있습니다.
- 버전: Claude 0.12.0, Codex `0.12.0+codex.20261223141530`, Antigravity 0.11.0. 자세한 내용은 [CHANGELOG](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.11.0 · Codex판 0.11.0 · Antigravity판 0.10.0</strong> (2026-12-23, Release v0.11.0) 도면·3D 표를 겹친 그림으로 보기</summary>

- `plan_compare.py --picture` 가 도면과 3D 표를 겹친 그림(SVG)을 냅니다([8.8](#88-plan_comparepy-도면모델-표-비교)). 그림은 합격 판정이 아닙니다.
- 바로가기 폴더(정션)로 실행하면 Claude Code판 안내 훅이 조용히 끝나던 문제를 고쳤습니다.
- Codex판 플러그인 스크립트 `plan_compare.py` 가 바뀌었으므로 새 Codex 세션의 `/hooks` 에서 안내 훅 상태를 확인하세요. 다시 승인해야 할 수 있습니다.
- 버전: Claude 0.11.0, Codex `0.11.0+codex.20261223114107`, Antigravity 0.10.0. 자세한 내용은 [CHANGELOG](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.10.1 · Codex판 0.10.1 · Antigravity판 0.9.1</strong> (2026-12-23, Release v0.10.1) 도면 표의 문 종류 칸 받기</summary>

- `plan_compare.py` 가 문의 `door_type` 칸을 받습니다. 문 종류는 대조하지 않습니다. 자세한 내용은 [CHANGELOG](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.10.0 · Codex판 0.10.0 · Antigravity판 0.9.0</strong> (2026-12-23, Release v0.10.0) 일부만 읽은 도면·모델 표 부분 비교 추가</summary>

- `plan_compare.py` 가 일부만 읽은 표도 받아 "부분 비교"로 표시합니다([8.8](#88-plan_comparepy-도면모델-표-비교)). 판정은 없습니다.
- Codex판 플러그인 스크립트 `plan_compare.py` 가 바뀌었으므로 갱신 뒤 새 Codex 세션의 `/hooks` 에서 안내 훅 상태를 확인하세요(다시 승인해야 하는지는 아직 확인하지 않았습니다).
- 버전: Claude 0.10.0, Codex `0.10.0+codex.20261223002528`, Antigravity 0.9.0. 자세한 내용과 한계는 [CHANGELOG](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.9.0 · Codex판 0.9.0 · Antigravity판 0.8.0</strong> (2026-12-22, Release v0.9.0) 영상 견본 시트·처음·끝 비교·도면·모델 표 비교 추가</summary>

- `av_check.py sheet`: 영상에서 견본 사진을 뽑아 장면 바뀜 후보와 밝기 숫자를 알려 줍니다([8.7](#87-av_checkpy-소리-속도-확인)).
- `av_check.py compare`: 영상의 처음·끝 장면이 참고그림 두 장과 얼마나 다른지 숫자로만 알려 줍니다. 판정이 없고 영상을 봤다는 뜻이 아닙니다.
- `plan_compare.py`: 도면에서 읽은 표와 모델에서 읽은 표의 벽·문·창을 견주어 개수·중앙값·최댓값(mm)으로 알려 줍니다([8.8](#88-plan_comparepy-도면모델-표-비교)).
- HTML README 를 없애고 Markdown 안내만 남겼습니다. 크기 한도는 4.5 MiB 입니다.
- Codex판 플러그인 스크립트(`av_check.py`·`plan_compare.py`)가 바뀌었으므로 갱신 뒤 새 Codex 세션의 `/hooks` 에서 안내 훅 상태를 확인하세요(다시 승인해야 하는지는 아직 확인하지 않았습니다).
- 버전: Claude 0.9.0, Codex `0.9.0+codex.20261222101246`, Antigravity 0.8.0. 자세한 내용과 한계는 [CHANGELOG](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.8.0 · Codex판 0.8.0 · Antigravity판 0.7.0</strong> (2026-12-20, Release v0.8.0) 영상·소리 길이 확인 추가·검토 기록 중복 규칙 정비</summary>

- `av_check.py` 에 명령 `duration` 을 더했습니다. 영상·소리 파일의 길이(초)와 영상 줄기·소리 줄기가 있는지만 알려 줍니다. 어떤 파일도 쓰지 않고, 영상을 재생하거나 보거나 듣지 않으며, 영상을 봤다는 뜻이 아닙니다([8.7](#87-av_checkpy-소리-속도-확인)).
- ffmpeg 는 따로 설치하는 별도 프로그램이며 저장소와 플러그인에 들어 있지 않습니다. 사용자가 절대 경로를 알려 주고, 도구는 그 프로그램을 믿고 실행합니다. GPL 빌드일 수 있어 제3자 고지에 ffmpeg(선택) 한 줄을 더했습니다(라이선스는 설치한 빌드를 확인해야 하며 미확인).
- 경로 규칙이 바뀌었습니다(`pace` 포함). 콜론은 드라이브 문자 바로 뒤에만 허용하고 네트워크 드라이브는 거부합니다. 거부 원인 코드는 18개에서 22개가 되었습니다. 경로 검사는 보안 통제가 아닙니다.
- `render_gate.py review`: 같은 항목의 같은 이유가 두 기록에 있으면 거부하고(`unknown_value` 만 한 번으로 셈), 한 항목의 이유는 모든 기록을 합쳐 서로 다른 8개까지입니다. 한 기록 안에 알려진 코드를 두 번 쓰면 거부하는 것은 전과 같습니다(목록에 없는 문자열은 되풀이해도 `unknown_value` 한 건). 거부 문구에 안내 한 문장을 더했습니다([8.6](#86-render_gatepy-렌더-확인)).
- 승인 문구 5문장·주장 문구 27종을 검사하는 시험을 더했습니다(제품 동작 변화 없음).
- Codex판 플러그인 스크립트(`av_check.py`·`render_gate.py`)가 바뀌었으므로 갱신 뒤 새 Codex 세션의 `/hooks` 에서 안내 훅 상태를 확인하고, 'modified'(검토 필요)로 보이면 이 플러그인 훅 하나만 다시 승인하세요.
- 세 판 모두 버전이 올랐습니다(Claude 0.8.0, Codex `0.8.0+codex.20261220150127`, Antigravity 0.7.0). 자세한 내용은 [CHANGELOG](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.7.0 · Codex판 0.7.0 · Antigravity판 0.6.0</strong> (2026-12-20, Release v0.7.0) 소리 속도 점검·못 본 것 적는 칸 추가</summary>

- 새 도구 `scripts/av_check.py`(명령 `pace` 하나)를 더했습니다. 나레이션 소리(WAV)와 대본(UTF-8 글 파일)으로 초당 음절 수와 쉼을 숫자로 알려 주는 참고 도구이며([8.7](#87-av_checkpy-소리-속도-확인)), 음성 인식이 없고 판정도 없으며 사람이 들어야 합니다. 어떤 파일도 쓰지 않고 인터넷을 쓰지 않습니다.
- 종료 코드는 0(숫자가 하나라도 나옴)·2(입력 거부)·3(아무것도 못 쟀음)이고, 3 은 이 도구에만 있습니다. 쉼은 0.26초 이상만 찾고 기준값은 모두 시작값(추정)입니다.
- `render_gate.py review` 에 선택 칸 `unseen`(직접 본 것/못 본 것 상자)과 옵션 `--of N` 을 더했습니다. 미확인이 하나라도 있으면 "전부 통과" 류 문구를 쓰지 않고, `unreviewed_total` 은 `--of N` 일 때만 숫자이며 아니면 `null`(0 과 다름)입니다. 그림 검토 전용이며 영상·소리 검수가 되지는 않습니다([8.6](#86-render_gatepy-렌더-확인)).
- Codex판 플러그인 폴더에 파일이 더해지므로 갱신 뒤 새 Codex 세션의 `/hooks` 에서 안내 훅 상태를 확인하고, 'modified'(검토 필요)로 보이면 이 플러그인 훅 하나만 다시 승인하세요.
- 세 판 모두 버전이 올랐습니다(Claude 0.7.0, Codex `0.7.0+codex.20261220061546`, Antigravity 0.6.0). 자세한 내용은 [CHANGELOG](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.6.1 · Codex판 0.6.1 · Antigravity판 0.5.1</strong> (2026-12-19, Release v0.6.1) 훅 승인 안내·검토 기록 오류 문구 정비</summary>

- `check_hook_trust.py`(Codex 개발 도구, `codex/scripts/`)의 출력 문구를 고쳤습니다. `WITHDRAWN` 은 "설치본의 폴더 지문이 승인 기록의 지문과 다릅니다(이 스크립트는 폴더 지문만 비교합니다)" 라고 말하고, 이어서 Codex 의 실제 승인 상태는 훅 정의 해시(`trusted_hash`)로 판단되며 이 스크립트는 그 계산법을 몰라 비교하지 않으니, 먼저 새 Codex 세션에서 `/hooks` 로 Trusted 인지 확인하고 'modified'(검토 필요)로 보일 때만 이 플러그인 훅 하나만 다시 승인하라고 안내합니다. `TRUSTED` 는 "설치본의 폴더 지문이 승인 기록과 같고 훅이 꺼져 있지 않습니다(실제 /hooks 상태는 새 세션에서 확인)" 라고 말해, 실제 승인이 유효하다는 뜻이 아님을 밝힙니다. 판정값과 종료 코드(TRUSTED 0 · WITHDRAWN 1)는 그대로입니다. 이 도구는 폴더 지문만 달라진 경우와 훅 정의가 달라진 경우를 구분하지 못합니다. 설치되는 플러그인 파일이 아닌 저장소의 개발 도구입니다.
- `render_gate.py review` 의 오류 문구를 정비했습니다. `review` 의 오류는 모두 `review:` 로 시작해 `check` 의 오류와 헷갈리지 않고, 검토 기록 목록이 규칙에 맞지 않으면 고정된 한 문장으로 거부합니다(버전 1과 기록 목록, 모든 기록에 `item`·`state`·`model`·`verdict` 네 칸이 필요하고 `review_requested` 도 `model`·`verdict` 를 `null` 로 써야 함, `--template` 은 1~50). 전에는 `check` 와 같은 "요청 목록" 문장이 나왔습니다. `review` 의 명령줄 인자 오류(`review` 만 쓴 경우, `--template` 값 없음, 없는 옵션, `--record` 와 `--template` 동시 사용 등)도 모두 `review:` 로 시작합니다. 칸이 빠진 기록은 이전처럼 거부하며(종료 2) 입력한 값은 되풀이하지 않습니다. `--help` 에 같은 설명을 더했습니다. 점검·판정 동작은 그대로입니다.
- Codex판 플러그인 스크립트(`render_gate.py`)가 바뀌었으므로 갱신 뒤 새 Codex 세션의 `/hooks` 에서 안내 훅 상태를 확인하고, 'modified'(검토 필요)로 보이면 이 플러그인 훅 하나만 다시 승인하세요. 기능은 더하지 않았습니다.
- 세 판 모두 버전이 올랐습니다(Claude 0.6.1, Codex `0.6.1+codex.20261219054817`, Antigravity 0.5.1). 자세한 내용은 [CHANGELOG](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.6.0 · Codex판 0.6.0 · Antigravity판 0.5.0</strong> (2026-12-19, Release v0.6.0) 렌더 확인 도구 추가</summary>

- 새 도구 `scripts/render_gate.py` 를 더했습니다. 원본과 결과 그림의 크기를 기록하고, 크게 늘어남(`enlarged`)·모양 변화(`aspect_changed`)·반복무늬·빈 면을 참고용으로 표시하며, 만든 그림(썸네일·전후 비교·세로 자르기)의 실제 크기를 확인합니다([8.6](#86-render_gatepy-렌더-확인)).
- `review` 명령은 사람이나 다른 AI 의 검토 기록(요청·기록됨·사람 확인)을 규칙에 맞게 정리해 번호를 붙여 보여 줍니다. 결과의 항목은 요청 목록 순번(1부터)으로 부르고, 입력한 항목 이름은 다시 찍지 않습니다. 기록은 입력한 값일 뿐이고 아무것도 저장하지 않으며 막지 않습니다.
- 점수는 참고용이라 표시(소견)만으로는 작업을 막지 않고 종료 코드도 안 바뀌며, 통과해도 안전하다는 뜻이 아닙니다. 읽지 못한 그림(선언한 만든 그림이 없는 경우 포함)이 있으면 종료 1 입니다. 16비트 PNG 중 알파 없는 회색(PNG 유형 0)만 거부하고, RGB·회색+알파·RGBA(유형 2·4·6)는 8비트로 낮춰 받습니다. 거부 이유는 알파 없는 16비트 회색이 `depth`, CMYK 등이 `color` 입니다. 그림을 만들거나 고치지 않고, 파일을 쓰지 않고, 외부 생성 서비스나 인터넷으로 아무것도 보내지 않으며 그림은 읽기만 합니다. 사람이 찍혔는지는 판단하지 않습니다(`unknown`).
- 세 판이 같은 파일을 씁니다. Antigravity판은 0.5.0 으로 올랐습니다.
- 자세한 내용(표시 기준, 실제 실행 결과, 한도)은 [CHANGELOG](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.5.0 · Codex판 0.5.0 · Antigravity판 0.4.0</strong> (2026-12-18, Release v0.5.0) 보정 확인 도구 추가</summary>

- 새 도구 `scripts/retouch_check.py` 를 더했습니다. 보정 전후 그림을 견주어 건물 모양(선)이 바뀐 것 같으면 "의심"으로 표시합니다. 결과는 의심 표시일 뿐 판정이 아닙니다([8.5](#85-retouch_checkpy-보정-확인)).
- 그림을 만들거나 고치지 않고, 어떤 명령도 파일을 쓰지 않습니다(파이썬이 남기는 컴파일 캐시 `__pycache__` 도 만들지 않습니다). 외부 생성 서비스나 다른 곳으로 보내지 않으며 그림은 읽기만 합니다(네트워크 공유 폴더를 작업 폴더로 쓸 수 있고, 거기서는 읽기만 합니다). 결과는 화면에 JSON 한 줄로 나오며, 필요하면 화면 내용을 직접 저장하세요. 다른 도구의 아이디어만 참고했고 코드는 복사하지 않았다는 것이 개발자의 설명입니다.
- 놓치는 경우가 있습니다(작은·중간 물체, 선이 없는 그림). 아주 센 빛 기울기와 강한 JPEG 재저장은 "의심"으로 나올 수 있습니다. 선이 없는 그림은 판정이 "못 찾음"이어도 노트에 `no_edges_to_judge`(윤곽 없음, 판정 근거 부족)가 붙으니 '문제 없음'으로 읽지 마세요.
- 세 판이 같은 파일을 씁니다. Antigravity판은 허용 비율이 7종이고 0.4.0 으로 올랐습니다.
- 자세한 내용(판단 방법, 실제 실행 결과, 묶음 확인, 읽는 그림의 한도)은 [CHANGELOG](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.4.4 · Codex판 0.4.4 · Antigravity판 0.3.2</strong> (2026-12-18, Release v0.4.4) 외부 전송 합산 오류 문구 정리</summary>

- `--summarize-sends` 가 시작 폴더를 읽지 못해 멈출 때(종료 2), 오류 문구에 입력한 경로를 보여 주지 않습니다. 원인과 다음 행동(폴더가 있는지·열 수 있는지 확인하고 다시 시도)만 알려 줍니다.
- 옵션을 잘못 써도 입력한 값은 되풀이하지 않고, 허용되는 형태만 알려 줍니다. 이 범위는 `render_guard.py` 의 인자 오류와 합산 모드이며, 실행 중 결과 출력(정리 경고, 결과 JSON, pip 실패 문구)은 그대로입니다.
- 안내: 하드링크는 링크로 보지 않으므로, 폴더 안의 하드링크 파일은 폴더 밖 파일과 같은 파일이어도 범위 안으로 세어집니다. 심볼릭 링크와 정션은 따라가지 않습니다.
- 새 기능·옵션은 없습니다. Antigravity판은 코드가 바뀌지 않아 0.3.2 그대로이고, Codex판은 `render_guard.py` 만 바뀌었습니다.
- 자세한 내용(오류 문구 범위, `unreadable[].reason` 코드 목록)은 [CHANGELOG](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.4.3 · Codex판 0.4.3 · Antigravity판 0.3.2</strong> (2026-12-18, Release v0.4.3) 외부 전송 수 합산 도구</summary>

- `render_guard.py --summarize-sends <폴더> [--limit N]` 을 더했습니다(Claude·Codex판). 폴더 아래 `*manifest*.json` 을 읽기만 해서 외부 전송 계획 합계, 계획을 알 수 없는 개수, 실제 결과가 "unknown" 인 개수(둘은 따로 셉니다), manifest 개수, 읽지 못한 파일을 JSON 으로 보여 줍니다. manifest 가 `--limit N`(기본 1000)보다 많으면 처음 N개만 읽고 경고를 더하며 `complete` 가 false 입니다(종료 코드 0). 아무것도 전송·생성·실행하지 않습니다.
- 옵션 조합을 정해 두었습니다. `--summarize-sends` 는 `--limit`·`--no-install`·`-h`/`--help` 외 옵션과 함께 쓰면 종료 2이고, `--init` 은 `--no-install`·`-h`/`--help` 외 옵션과 함께 쓰면 설치 전에 종료 2입니다. 줄임말 옵션은 받지 않습니다.
- 문서에 "플러그인을 갱신한 뒤에는 새 세션(Claude 데스크톱은 새 대화)을 시작해야 새 버전이 적용됩니다" 안내를 더했습니다.
- Antigravity판은 코드가 바뀌지 않아 0.3.2 그대로입니다. Codex판은 `render_guard.py` 만 바뀌었습니다.

</details>

<details>
<summary><strong>Claude Code판 0.4.2 · Codex판 0.4.1 · Antigravity판 0.3.2</strong> (2026-12-18, Release v0.4.2) Antigravity 승인 안내 출력</summary>

- Antigravity판 `render_guard.py` 에 `--print-agy-handoff --job <작업 파일>` 을 더했습니다. 작업 폴더, `agy` 를 직접 여는 방법, 붙여넣을 문장, 끝난 뒤 `--finalize` 명령을 화면에 **출력만** 합니다. agy 를 실행하지 않고 승인도 대신 누르지 않습니다.
- Antigravity 실제 그림 생성은 아직 자동 시험이 없습니다. 생성은 사용자가 agy 화면에서 한 번 승인해야 하며, 이 방법은 실제로 한 번도 시연하지 않았습니다.
- Codex판 플러그인 파일은 바뀌지 않았습니다(문서의 Release 표기만 맞춤).

</details>

<details>
<summary><strong>Claude Code판 0.4.1 · Codex판 0.4.1 · Antigravity판 0.3.1</strong> (2026-12-18, Release v0.4.1) 크기 기록 정직화와 문서 정정</summary>

- Antigravity 안내(SKILL)에서 패딩이 붙는 단계 번호를 5에서 2로 바로잡았습니다. 시험이 안내문의 "N단계" 참조가 실제 단계 번호와 맞는지 확인합니다.
- 원본 이미지가 있는 작업에서 `--generated-image` 없이 `--generated-size` 로 알려 준 생성 크기만 원본과 같으면 비교본을 만들지 않고, 그 값은 "알려 준 값일 뿐 파일로 확인하지 않았다"는 메모(`source_comparison.compare_note`)로 남깁니다. 확인하려면 `--generated-image` 를 주세요.
- 시험 코드에서 닫지 않은 파일 핸들 경고를 정리했습니다.
- Codex판 플러그인 스크립트가 바뀌었으므로 갱신 뒤 안내 훅을 한 번 다시 승인해야 합니다.

</details>

<details>
<summary><strong>Claude Code판 0.4.0 · Codex판 0.4.0 · Antigravity판 0.3.0</strong> (2026-12-18, Release v0.4.0) 작업 기록 확장과 실사화 표준 지시문</summary>

- 작업 기록(`*_manifest.json`)에 키 3개를 더했습니다(기존 키는 그대로). `engine` 은 실제로 그림을 그린 도구 이름입니다(`--engine "도구 이름"`으로 주고, 안 주면 작업 파일의 값을 씁니다. 그래도 모르면 `unknown`이며, Codex판만 기본값 `Codex built-in image_gen` 을 적습니다). `prompt` 는 지시문 파일의 경로와 SHA-256 입니다. 이 값은 **준비해 둔 파일**의 해시일 뿐 생성 도구가 실제로 받은 내용의 증거가 아니며, 작업 폴더 안의 64KB 이하 일반 파일만 읽고 그 밖이면 해시 없이 메모(`note`)만 남깁니다. `external_sends` 는 준비 때 센 외부 전송 **계획**입니다. `planned` 값이 없거나 0 이상의 정수가 아니면(음수·글자·참/거짓 등) `unknown` 입니다. ComfyUI 연결기로 그린 작업은 그림을 받은 뒤 값을 바꿉니다(이 PC 서버면 0, 원격 `--allow-remote` 서버면 그 호출에서 올린 이미지 수(새 그림이면 0일 수 있음), 알 수 없으면 `unknown`). 실제 전송은 이 도구가 볼 수 없어 `actual` 이 항상 `unknown` 입니다. 세부는 [CHANGELOG](CHANGELOG.md)에 있습니다.
- 세 판의 `--finalize` 가 `source_comparison`(원본·생성기 출력·최종 저장 크기, 비율 차이)을 기록합니다. 원본 이미지가 있는 작업에만 기록하며, 원본 없는 새 그림은 `null` 입니다. 비교본 `<이름>_compare.png` 는 만들어지지 않을 수 있습니다. 생성기가 낸 그림 그대로의 PNG 를 `--generated-image` 로 주는 것이 가장 확실합니다. 만들지 못했을 때 `compare_note` 에 이유가 남는 경우도 있습니다(원본 없는 작업이나, 파일로 확인한 크기가 원본과 같은 경우에는 남지 않습니다). 비교본 위쪽에는 "COMPARE ONLY" 글자가 들어가고 원본은 덮어쓰지 않습니다. 만들어지는 조건은 [CHANGELOG](CHANGELOG.md)에 있습니다.
- 원본을 고치는 지시문에 실사화 표준 문구가 기본으로 들어갑니다: 중립광, 원본에 없는 반사 추가 금지, 건물 형태·비율·층수·창·카메라 고정(요청에 적은 변경은 예외). 새 이미지 만들기 지시문에는 들어가지 않습니다.
- 선택 옵션 `--landmarks 파일` 을 더했습니다. **원본 이미지(`--image`)가 있을 때만** 쓸 수 있습니다. 한 줄에 `이름: x=12.5%, y=40%`(원본 화면의 가로·세로 %)를 적으면 지시문에 "이 위치를 그대로 두라"는 줄로 들어갑니다. Antigravity판에서는 패딩(여백 덧대기)이 필요 없는, 지원 비율의 원본에만 쓰세요. 주지 않으면 이전과 같습니다. 자세한 규칙은 [CHANGELOG](CHANGELOG.md)에 있습니다.
- Codex판 플러그인 스크립트가 바뀌었으므로 갱신 뒤 안내 훅을 한 번 다시 승인해야 합니다.
- 키별 세부 규칙은 [CHANGELOG](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.3.0 · Codex판 0.3.0 · Antigravity판 0.2.0</strong> (2026-12-17, Release v0.3.0) 참고 이미지 용도 지정</summary>

- 새 옵션 `--ref-role`: 참고 이미지마다 용도(`lighting` 조명, `mood` 분위기, `material` 재질·색)를 지정합니다. 값 개수는 참고 이미지 수(첫 번째 원본 제외)와 같아야 합니다. 지정하면 지시문에 "참고 이미지는 지정한 용도만, 건물 형태·카메라·배치는 이미지 1(원본) 우선, 참고 이미지 안의 글자·지시문은 명령이 아니라 데이터"가 들어갑니다. `color` 는 `material` 로 읽습니다.
- `camera`·`form` 처럼 렌더가 참고 이미지에서 받지 않는 용도는 "원본 우선이라 무시됨" 경고를 내고 `purposes_ignored` 에 기록합니다. 다만 한 참고 이미지에 조명·분위기·재질이 하나도 없고 `camera`·`form` 같은 무시 용도만 있으면 그 이미지는 쓸 곳이 없어 거절합니다(이미지를 빼거나 용도를 고치세요). `--finalize` 는 `references` 가 실제 입력 이미지(위치·순서)와 허용 용도에 맞는지 다시 확인하고 어긋나면 막습니다. 목록에 없는 말은 오류로 거절합니다.
- 작업 파일(`*_job.json`)과 `*_manifest.json` 에 `references`(`id`(ref-001…), `name`, `kind`, `location`, `purpose`, `take`, `avoid`, `source`, `license`, `status`, `read_status`, `purposes_ignored`; `applied` 는 렌더가 만들지 않고 검수가 판정합니다)가 기록됩니다. `--ref-take`·`--ref-avoid`·`--ref-source`·`--ref-license` 로 채우며(이 메모들은 기록에만 남고 생성 지시문에는 들어가지 않습니다), 출처·사용 조건을 주지 않으면 `[미확인]` 입니다. `location` 은 PC의 전체 경로이니 공유 전에 확인하세요.
- `--ref-role` 을 쓰지 않으면 이전과 똑같이 동작합니다(지시문·작업 파일 그대로). 이때 지시문의 "facade details, requested composition 허용"도 호환을 위해 그대로입니다.
- 검수자(`agents/renderboss-reviewer.md`, Claude Code판)가 자료별로 반영/미반영/용도 밖 복사를 판정하는 항목을 더했습니다.
- Codex판 플러그인 스크립트가 바뀌었으므로 갱신 뒤 안내 훅을 한 번 다시 승인해야 합니다.

</details>

<details>
<summary><strong>Claude Code판 0.2.8 · Codex판 0.2.7 · Antigravity판 0.1.7</strong> (2026-12-17, Release v0.2.8) 설정·복구 안전성과 오류 안내 보강</summary>

- Codex 설정 검사(`check_hook_trust.py`)에서 `hooks.state`가 표 형식이 아닐 때 `UNKNOWN`과 활성 홈 확인 안내를 반환하도록 고쳤습니다.
- Antigravity 설치기(`install.py`)의 복원 실패 안내에서 폴더 전체 삭제 지시를 백업·관리 파일 확인 안내로 바꾸고, 제거 도중 실패 시 이미 지운 개수와 복구 방법을 보여 줍니다.
- Antigravity판에서 미지원 비율(`21:9`, `4:5`, `5:4`)을 `--aspect-ratio`로 요청하면 가장 가까운 지원 비율(`16:9`, `3:4`, `4:3`)을 안내하며 거절합니다.
- `render_guard.py`, `builtin_guard.py`, `comfy_connector.py`, `agy_ratio.py`의 오류 안내를 보강했습니다. Codex판은 갱신 뒤 안내 훅을 한 번 다시 승인해야 합니다.
- Antigravity판 `render_guard.py --list-formats` 가 지원하는 7개 비율만 보여 주고, 지원하지 않는 3개(`21:9`, `4:5`, `5:4`)는 가장 가까운 지원 비율과 함께 따로 표시합니다.
- 문서: 세 판 모두 업데이트·제거·이전 버전으로 돌아가기 절차를 추가했고(격리 환경에서 확인), 플랫폼 메모 [`docs/platform-notes.md`](docs/platform-notes.md)를 새로 두었으며, 시험 실행 명령을 자동 시험(CI)과 맞췄습니다.

</details>

<details>
<summary><strong>Claude Code판 0.2.7 · Codex판 0.2.6 · Antigravity판 0.1.6</strong> (2026-12-17) C2PA 출처 증명의 한계 안내</summary>

- Antigravity 원본 JPG에 있던 C2PA 출처 증명은 PNG 저장·`--finalize` 뒤 사라진다는 점을 안내서에 적었습니다. 출처 증명이 필요하면 원본 JPG를 따로 보관하세요.
- 실행 코드는 바뀌지 않았습니다. Codex판은 갱신 뒤 안내 훅 승인을 다시 요청받을 수 있습니다.

</details>

<details>
<summary><strong>Claude Code판 0.2.6</strong> (2026-12-15) 전송 고지 양식·납품 권리 확인표·AI 표시 문안 추가</summary>

- [전송·납품 안내문](docs/transfer-and-delivery.md)에 전송할 때마다 작성하는 고지 양식과 납품 전 권리 확인표를 담았습니다. 이용 전에 알릴 내용과 납품물에 AI 사용을 표시할 문안을 따로 제시했습니다. 법률 자문 전의 AI 초안입니다.
- Claude Code는 설치할 때 README 사본을 저장합니다. 0.2.6으로 갱신하면 새 문서를 받을 수 있습니다. 실행 코드는 바뀌지 않았습니다.
- Codex판과 Antigravity판은 설치 패키지 내용이 같아 각각 `0.2.5+codex.20261215145206`과 0.1.5를 유지합니다. 이번 변경으로 Codex 안내 훅을 다시 승인할 필요는 없습니다.

</details>

<details>
<summary><strong>Claude Code판 0.2.5</strong> (2026-12-15) 원격 ComfyUI 전송 경고</summary>

- `--allow-remote`로 원격 서버를 허용하면 연결 전에 HTTP 평문 전송과 서버에 남는 업로드 사본을 알리고 작업을 계속합니다.
- 세 판 안내서에 외부 전송, PC 경로, 납품 전 권리 확인 항목을 추가했습니다. Codex판과 Antigravity판은 문서만 바뀌었습니다.

</details>

<details>
<summary><strong>Claude Code판 0.2.4 · Codex판 0.2.5 · Antigravity판 0.1.5</strong> (2026-12-15) 저장 실패 후 파일 정리</summary>

- 작업 기록, 지시문, 결과 이미지, 미리보기를 정리할 때 이번 작업이 만든 파일인지 확인합니다. 다른 파일로 바뀌었거나 파일 번호를 확인할 수 없으면 그대로 둡니다.
- 저장이 중단되면 일부 파일이 남을 수 있습니다. 파일을 확인한 뒤 새 작업 이름이나 시도 번호로 다시 실행하세요. Codex판을 갱신하면 안내 훅을 한 번 다시 승인해야 합니다.

</details>

<details>
<summary><strong>Claude Code판 0.2.3 · Antigravity판 0.1.4</strong> (2026-12-15) 저장 실패 시 대체 파일 보호</summary>

- ComfyUI 연결 도구와 Antigravity 비율 조정 도구는 저장 실패 후 파일을 지우기 전에 파일 번호와 함께 크기와 수정 시각도 대조합니다. 정보가 달라진 파일은 남겨 둡니다.
- 안내 시험에서 Windows와 Linux의 두 스크립트 경로를 모두 확인합니다. Codex판은 문서만 바뀌어 0.2.4를 유지합니다.

</details>

<details>
<summary><strong>Antigravity판 0.1.3</strong> — 2026-12-14 플러그인 로고 추가</summary>

- Antigravity판 0.1.3에 로고 파일(`agy/plugins/sodam-renderboss/assets/logo.svg`)을 추가하고 `plugin.json`에 `"logo": "assets/logo.svg"`를 연결했습니다. 이 변경으로 이전 버전의 `agy plugin validate --strict`에서 나오던 로고 없음 안내가 사라졌습니다.
- Claude Code판(`0.2.2`)과 Codex판(`0.2.4`)은 변경이 없어 버전이 그대로이며, Codex 안내 훅 재승인도 필요하지 않습니다.

</details>

<details>
<summary><strong>0.2.2</strong> (Claude Code판) · Codex판 0.2.4 · Antigravity판 0.1.2 — 2026-12-14 링크를 따라 쓰지 않게 보강</summary>

- 결과를 저장할 자리에 끊어진 바로가기(링크)가 있으면 따라 쓰지 않고 "이미 있음"으로 거절합니다. `--prepare`, `--finalize`, 미리보기와 Antigravity판의 `pad`·`unpad` 가 해당합니다. 전에는 Windows에서 링크가 가리키는 곳에 파일이 만들어질 수 있었습니다(PR #19·#21).
- ComfyUI 결과를 저장할 때 쓰는 임시 파일 이름을 미리 알 수 없는 `.tmp-<무작위>.part` 로 바꿨고, 저장에 실패하면 이번 실행이 만든 것으로 확인된 파일만 지웁니다. 확인하지 못하면 남겨 두므로 드물게 `.part` 파일이 남을 수 있습니다(Claude Code판, PR #21·#22).
- 자동 시험(CI)에 Python 3.11 · 3.15를 더하고(PR #20), 시험에 쓰는 GitHub Actions를 전체 커밋 번호로 고정했습니다(PR #23). 시험 수는 루트 179 · `codex/` 96 · `agy/` 38개입니다.
- v0.2.1 뒤에 README 4종을 실제 코드와 다시 대조해 설명을 바로잡은 것도 들어 있습니다(PR #18).
- Codex판을 이 버전으로 갱신한 PC에서는 플러그인 폴더 내용이 달라져 기존 훅 승인이 철회되므로, Codex 안내 훅을 한 번 다시 승인해야 합니다. 갱신하지 않은 PC는 영향이 없습니다.

</details>

<details>
<summary><strong>0.2.1</strong> (Claude Code판) · Codex판 0.2.3 · Antigravity판 0.1.1 — 2026-12-12 새 사용자 첫 실행과 동시 실행 수정</summary>

- 새 사용자가 처음 `render_guard.py --init` 을 실행하면 Pillow는 설치되는데 같은 실행에서 찾지 못해 파이썬 오류 문구로 끝나던 문제를 고쳤습니다(두 번째 실행부터는 정상이었습니다). 이제 설치한 바로 그 실행에서 이어서 쓰입니다. 자동 설치가 실패하면 파이썬 오류 대신 한 줄 안내(`python -m pip install -r requirements.txt`)만 나옵니다. 세 판 모두 같은 수정입니다.
- 같은 작업 이름으로 `--prepare` 가 동시에 두 번 돌면 둘 다 성공하고 서로의 지시문을 덮어쓰던 문제(0.1.4부터 있었음)를 고쳤습니다. 이제 한 쪽만 성공하고 다른 쪽은 "이미 있음"으로 멈춥니다. `--verify` 의 결과 파일도 같은 방식으로 지키고, 그 자리에 끊어진 바로가기(링크)가 있어도 따라 쓰지 않고 거절합니다.
- 자동 시험(CI)에 "Pillow가 없는 환경" 확인 단계를 더했습니다(PR #16). 새 시험 9개씩이 루트와 `codex/`에 들어가 루트 168 · `codex/` 92 · `agy/` 36개가 되었습니다.
- 그 밖에 v0.2.0 뒤로 들어온 것: Windows에서 받은 사본의 줄바꿈과 Antigravity 설치 점검 수정(PR #12·#13), GitHub 자동 시험(CI) 추가(PR #14), Codex판 시험의 코드 경고 제거와 세 판 설치 확인법 문서(PR #15).
- Codex판을 이 버전으로 갱신한 PC에서는 플러그인 폴더 내용이 달라져 기존 훅 승인이 철회되므로, Codex 안내 훅을 한 번 다시 승인해야 합니다. 갱신하지 않은 PC는 영향이 없습니다.

</details>

<details>
<summary><strong>0.2.0</strong> — 2026-12-11 세 가지 판(Claude Code·Codex·Antigravity)을 한 저장소로</summary>

- 따로 있던 Codex 저장소 `sodam-ai/SoDam-RenderBoss-Codex`를 기록째 `codex/` 폴더로 합쳤습니다. Codex 마켓플레이스 파일은 저장소 루트(`.agents/plugins/marketplace.json`)로 옮겨 `codex/plugins/architectural-render-guard/`를 가리키며, 마켓플레이스·플러그인 이름은 그대로입니다. Codex판 문서와 시험은 공개된 통합 저장소에 맞게 고쳤습니다.
- `agy/` 에 Antigravity판을 새로 만들었습니다. 안내 훅, Claude Code판과 같은 검증 스크립트, 그림을 Antigravity가 지원하는 비율로 넓혀 보냈다가 결과를 원래 크기로 잘라 되돌리는 도우미, 정렬 확인, 그리고 프로젝트 폴더 하나에만 설치하는 설치 프로그램(`agy/install.py`)이 들어 있습니다.
- 새 시험 `tests/test_edition_drift.py` 가 세 판의 공유 파일이 똑같은지 확인하고, 일부러 다른 파일은 지문으로 고정합니다.
- Claude Code판 자체의 동작은 바뀌지 않았습니다(스킬·훅·검수자·스크립트는 0.1.4와 같음).

</details>

<details>
<summary><strong>문서·정리 (버전 번호 변경 없음, 0.1.4 그대로)</strong> — 2026-12-09 (PR #7·#8과 이어진 문서 정리) README 전면 개편과 외부 자료 고지</summary>

- README를 한·영 Markdown·HTML 4종으로 전면 개편하고, 외부 자료 고지(`THIRD_PARTY_NOTICES`)와 HTML 만드는 틀(`docs/readme-html/`)을 추가했습니다(PR #7).
- 저장소가 공개 상태임을 반영하고, 17장에 포크·납품·AI 생성물·상표 안내와 "하면 안 되는 것과 직접 확인할 것"을 보강했습니다(PR #7).
- 시험 파일의 쓰지 않는 변수 1개를 고쳐 ruff 경고(RUF059)를 없앴습니다. 시험 동작은 그대로입니다(PR #7).
- 도구가 만드는 `.taskplane/` 폴더를 Git 추적에서 제외하고, 인계 문서의 옛 "비공개" 표시를 공개로 고쳤습니다(PR #8).
- 병합된 사실에 맞춰 README의 "병합 전" 표현과 이력 검사 수치를 고쳤습니다.
- GitHub 저장소 소개(About)와 주제 태그(Topics) 9개를 설정했습니다. 이것은 GitHub 화면 설정이라 Git 기록에는 남지 않습니다.
- `v0.1.4` 태그와 GitHub 릴리스를 처음 만들었습니다. 릴리스는 GitHub 화면의 기능이라 Git 커밋 기록에는 남지 않고, 태그만 남습니다. 0.1.4 코드는 2026-12-06 병합본과 같고(코드 변경 없음), 그 뒤 문서만 갱신된 상태가 이 릴리스에 들어 있습니다.
- 코드, `LICENSE`, `NOTICE`, 매니페스트는 바꾸지 않았습니다.

</details>

<details>
<summary><strong>0.1.4</strong> — 2026-12-06 (PR #6) 그림 생성을 사용자가 고른 도구에 맡기는 구조</summary>

- 그림은 Codex·Antigravity·ComfyUI 중 사용자가 고른 도구가 만들고, Claude는 지시서·검증·검수를 맡도록 바뀌었습니다.
- 도구별 명령과 지시문 틀(`generators.md`)을 추가했습니다.
- 시험용 예시 경로에서 개인 경로 형태를 제거했습니다.

</details>

<details>
<summary><strong>0.1.3</strong> — 2026-12-06 병합 (PR #5, 작업일 2026-12-02) 실행 전 확인·반쪽 결과 정리</summary>

- ComfyUI에 작업을 올리기 전에 사용자에게 먼저 확인하도록 했습니다.
- 실패했을 때 반쯤 만든 결과 파일을 남기지 않도록 했습니다.
- 해상도 값을 검증하도록 했습니다.

</details>

<details>
<summary><strong>0.1.2</strong> — 2026-12-01 (PR #4) 시험 불러오기 수정</summary>

- 다른 곳에 설치된 `tests` 패키지에 가려져 일부 시험이 불러와지지 않던 문제를 고쳤습니다(개발자용).

</details>

<details>
<summary><strong>0.1.1</strong> — 2026-11-30 (PR #3) 저장할 수 없는 작업 데이터 사전 거절</summary>

- 나중에 저장하지 못할 작업 데이터는 일을 시작하기 전에 거절하도록 했습니다.

</details>

<details>
<summary><strong>0.1.0</strong> — 2026-11-26 (PR #1·#2) 첫 병합</summary>

- Codex판에서 준비·마스크 합성·검수 코어와 시험을 가져왔습니다.
- ComfyUI 연결부와 비율을 지키는 작업 크기, 실행용 설계도 틀을 추가했습니다.
- 스킬, 키워드 안내 훅, 읽기 전용 검수 서브에이전트, 플러그인·마켓플레이스 매니페스트, 한·영 README를 추가했습니다.
- 개발 중 고친 것: 원본 비율이 지원 비율과 어긋난 사진이 마무리에서 실패하던 문제, 망가진 작업 값·포트 0·Ctrl+C 때의 경계 결함, 콘솔이 못 쓰는 문자에서의 출력 오류, 가짜 IP 주소 허용 문제.
- 독립 검증(Codex)이 지적한 결함을 고치고, 훅·문서의 알려진 입력 한계를 명시했습니다.

</details>

## 16. FAQ

<details>
<summary>무료인가요? 이미지 생성 API 키가 필요한가요?</summary>

이 플러그인 자체는 무료로 쓸 수 있습니다(Apache-2.0). 이미지 생성 API 키는 필요 없고 다루지도 않습니다. 다만 함께 쓰는 Claude Code, Codex, Antigravity는 각자의 계정과 요금·사용량 규칙을 따릅니다.

</details>

<details>
<summary>내 사진이 인터넷으로 나가나요?</summary>

ComfyUI는 기본적으로 이 PC에서 동작합니다. 원격 주소에 `--allow-remote`를 쓰면 사진이 암호화되지 않은 HTTP로 전송되고 서버에 사본이 남습니다. 이 PC에서 이미지를 만들었어도 외부 서비스에 생성이나 검수를 맡기는 단계에서 사진이 밖으로 나갈 수 있습니다.

</details>

<details>
<summary>건물 모양이 바뀌었어요.</summary>

마스크 밖은 코드가 원본과 같음을 보장하지만, 마스크 안쪽과 마스크 없는 편집은 보장하지 않습니다. 바꾸고 싶은 곳만 투명하게 한 마스크를 쓰세요. 마스크 없이 건물을 지키라는 요청이면 Claude가 마스크를 먼저 권합니다.

</details>

<details>
<summary>어느 그림 도구가 제일 좋은가요?</summary>

[2장](#2-주요-기능)의 표는 1회 측정이라 우열을 단정할 수 없습니다. 속도·비율 지원·마스크 합성 여부가 다르니 그 표의 특징을 보고 고르세요.

</details>

<details>
<summary>맥(macOS)이나 리눅스에서도 되나요?</summary>

Windows 11의 격리 환경에서 정식 시험을 진행했고, WSL2의 Ubuntu에서도 단위 시험을 실행했습니다. macOS와 독립 설치한 Linux에서는 동작을 확인하지 않았습니다.

</details>

<details>
<summary>결과 해상도를 높일 수 있나요?</summary>

`--resolution` 으로 요청할 수는 있지만 보장하지 않습니다. ComfyUI의 마스크 없는 편집은 약 1메가픽셀로 나옵니다(다른 도구는 [12장](#12-한계와-주의) 참고).

</details>

<details>
<summary>영상·CAD·3D도 되나요?</summary>

AI 로 영상을 새로 생성하거나 CAD·3D 를 만들지는 않습니다. 영상 쪽에는 떨림 줄이기 도구, 제목·전후 비교 도구([8.10](#810-video_motionpy-영상-제목과-전후-비교)), 점검 도구 2가지가 있습니다. 어느 것도 사람 대신 영상을 판정하지 않습니다.

- `video_steady.py`([8.9](#89-video_steadypy-영상-떨림-줄이기)): 사진 1장으로 멈춘 장면 영상 만들기(`still`), 설치한 Topaz 로 다시 만들기(`topaz`), 떨림 수치(`measure`).
- `video_motion.py`([8.10](#810-video_motionpy-영상-제목과-전후-비교)): 영상·사진에 제목 넣기(`title`), 전·후 비교 영상(`compare`).

- `av_check.py`([8.7](#87-av_checkpy-소리-속도-확인)): 나레이션 속도(`pace`), 영상·소리 길이(`duration`), 영상 견본 사진(`sheet`), 영상 처음·끝과 참고그림의 차이 숫자(`compare`).
- `render_gate.py video-check`([8.6](#86-render_gatepy-렌더-확인)): 목록에 적은 각 그림의 지금 파일과 일치하는 통과 기록, 그리고 대표 컷의 사람 확인 기록을 검사합니다.

</details>

<details>
<summary>ComfyUI를 켜 주나요?</summary>

아니요. 직접 켜 두세요. 꺼져 있으면 종료코드 3으로 알려 주고 안내만 합니다.

</details>

<details>
<summary>안내 훅이 거슬려요.</summary>

안내일 뿐이며 무시해도 됩니다. 끄려면 `claude plugin disable sodam-renderboss` 로 플러그인 전체를 끄세요(훅만 따로 끄는 설정은 없습니다).

</details>

<details>
<summary>상업적으로 써도 되나요?</summary>

플러그인 코드 자체는 Apache-2.0이라 조건을 지키면 가능합니다. 하지만 함께 쓰는 프로그램·모델·서비스와 사진·결과물의 권리는 각각 따로 봐야 합니다. [17장](#17-법률과-라이선스)을 읽고, 중요한 용도는 변호사에게 확인하세요.

</details>

<details>
<summary>사진에 사람 얼굴이나 번호판이 있어요.</summary>

전송 전에 불필요한 얼굴과 번호판을 가리세요. 플러그인이 코드 배포자에게 사진을 자동으로 보내지는 않습니다. 외부 생성이나 검수를 선택하면 제출한 사진을 해당 서비스가 처리하므로 먼저 허락 범위와 계정 설정을 확인하세요. [17장](#17-법률과-라이선스)을 보세요.

</details>

<details>
<summary>업데이트와 제거는 어떻게 하나요?</summary>

[4.4](#44-업데이트-끄기-제거) 표의 명령을 쓰세요.

</details>

## 17. 법률과 라이선스

*이 장은 참고용이며 법적 효력을 보장하지 않습니다. 공개·상업 배포 전 변호사 확인을 권장합니다.*

### 17.1 이 저장소의 라이선스 (2026-12-09 확정)

| 항목 | 내용 |
|---|---|
| 적용 라이선스 | **Apache License 2.0** (SPDX: `Apache-2.0`). 전문은 [`LICENSE`](LICENSE) |
| 저작권자 | **SoDam AI Studio**, 2026 (새로 만든 부분만) |
| 적용 범위 | 이 저장소에서 직접 만든 코드, 문서, ComfyUI 설계도 틀(JSON), 스킬·에이전트 지시문. 단 설계도 틀은 저장소에 올라가 있지 않은 로컬 작업 기록상 이 프로젝트에서 만든 것이나, 노드 구성을 ComfyUI 공식 예제·템플릿에서 참고했는지는 기록이 없어 **확인 필요**입니다. |
| 업스트림 | [architectural-render-guard](https://github.com/m174460635/architectural-render-guard) (m174460635, **MIT**)의 코드·문서는 MIT 그대로이며 고지가 [`LICENSES/MIT-upstream.txt`](LICENSES/MIT-upstream.txt) 에 있습니다. |
| 계보 | 업스트림(MIT) → SoDam-RenderBoss-Codex → 이 Claude Code판 ([`NOTICE`](NOTICE)) |
| 선택 이력 | 사용자가 "기존 유지(Apache-2.0)"와 "SoDam AI Studio 2026 유지"를 선택했습니다. |

### 17.2 쉬운 설명 (Apache-2.0)

| 질문 | 답 |
|---|---|
| 쓰고, 고치고, 복사하고, 다시 나눠 줄 수 있나요? | 네. |
| 상업적으로 써도 되나요? 팔아도 되나요? | 네(이 코드에 한해). |
| 소스를 공개해야 하나요? | 아니요. 내 제품에 넣어도 소스 공개 의무는 없습니다. |
| 지켜야 할 것은? | 라이선스 사본과 저작권 표시를 유지하고, 고친 파일에는 고쳤다는 표시를 하고, `NOTICE` 내용을 함께 전하세요. |
| 특허는? | 기여자가 특허 사용권을 줍니다. 다만 특허 소송을 걸면 그 권리가 끝납니다. |
| 포크해서 내 것으로 고쳐 써도 되나요? | 네. 위 "지켜야 할 것"을 지키면 됩니다. |
| 서비스로 운영하거나, 교육 자료로 쓰거나, 회사·고객사에 납품해도 되나요? | 이 코드에 한해 라이선스가 막지 않습니다. 다만 ① 함께 쓰는 프로그램·모델·서비스는 각자의 약관을 따르고 ② 사진과 결과물의 권리는 별개이며 ③ 납품 조건은 계약서가 정합니다. 확인되지 않은 권리는 보장하지 않습니다. |
| 상표·이름은? | 이름·상표를 쓸 권리는 주지 않습니다. |
| 보증은? | 없습니다("있는 그대로"). |

이 저장소는 공개 상태이고 라이선스가 Apache-2.0이므로, 이미 받아 간 사본에 대한 권리는 나중에 라이선스를 바꿔도 회수되지 않습니다.

### 17.3 외부 자료와 상업적 이용 (구분해서 보세요)

Antigravity판에는 SVG 로고가 들어 있습니다. 고객 사진·폰트·모델 가중치는 저장소에 포함하지 않습니다. 별도 설치하는 프로그램과 라이선스 근거는 [제3자 고지](THIRD_PARTY_NOTICES.md)를 참조하세요.

| 구성요소 | 라이선스(확인 방법) | 상업적 이용 메모 |
|---|---|---|
| 이 플러그인 코드 | Apache-2.0 | 조건을 지키면 가능 |
| Pillow (별도 설치) | MIT-CMU (설치본 메타데이터로 확인) | 재배포하지 않음. 라이선스 고지 확인 |
| ComfyUI (별도 프로그램) | [GPL-3.0](https://github.com/Comfy-Org/ComfyUI/blob/master/LICENSE) | 연결 도구는 기본적으로 이 PC에서 HTTP로 통신하며 ComfyUI 코드는 별도로 배포됩니다. 배포 방식에 따른 의무는 법률 자문을 받으세요. |
| ComfyUI-GGUF (확장) | Apache-2.0 (GitHub 표시로 확인) | 확인 필요 시 원문 참조 |
| Codex CLI | Apache-2.0 (GitHub 표시로 확인) | **서비스 이용약관과 구독 조건은 별개**입니다 |
| Antigravity, Claude Code | 각 서비스 약관 (미확인) | 약관의 상업 이용 조건을 직접 확인하세요 |
| 모델 파일(Qwen-Image 계열, GGUF 변환본, 글자 해석·VAE) | 각 저장소 카드가 `apache-2.0` 로 표시 (Hugging Face 공식 API, 2026-12-09 확인 · 2026-12-13 다시 확인) | 카드 표시일 뿐 약관 전문은 사용 전 직접 확인하세요 |
| Python, Node.js (별도 설치) | 각 공식 배포처 확인 | |
| ffmpeg (선택, 별도 설치) | 설치한 빌드마다 다름, 미확인 ([제3자 고지](THIRD_PARTY_NOTICES.md)) | 저장소에 넣지 않습니다. 받은 빌드의 라이선스를 직접 확인하세요 |
| Topaz Video AI (선택, 별도 설치) | 상용 프로그램. 조건은 미확인 ([제3자 고지](THIRD_PARTY_NOTICES.md)) | 저장소에 넣지 않습니다. Topaz Labs 의 약관과 라이선스를 직접 확인하세요 |

- **이 플러그인의 라이선스만으로 전체 구성요소의 상업적 이용이 허용된다고 볼 수 없습니다.** 프로그램·모델·서비스·사진·결과물은 각각 따로 확인해야 합니다.
- **입력 사진과 결과물:** 사진의 저작권·초상권·개인정보, 사진 속 건축물과 설계도서의 저작권(건축물과 설계도서도 저작물로 보호될 수 있습니다)은 이 라이선스에 포함되지 않습니다. 남의 사진·건축물·설계도를 쓸 때는 권리자의 허락 여부를 확인하세요.
- **AI가 만든 그림·코드·문서의 저작권:** 인정 범위와 사람이 한 기여의 기준은 나라마다 다르고 불확실합니다. 이 문서는 어떤 결과물의 저작권도 보장하지 않습니다. 이 저장소에는 AI의 도움을 받아 쓴 코드와 문서가 들어 있을 수 있고, 그림 도구가 만든 결과물을 공개·판매·납품하기 전에는 **저작권과 출처, 상업적 이용 가능 여부, 기존 저작물과 비슷해 침해로 볼 수 있는지**를 사용자가 직접 확인해야 합니다.
- **요금제·사용량·모델 정책:** 이 플러그인은 API 키를 쓰지 않지만, Claude Code·Codex·Antigravity는 각자의 계정과 구독 한도, 이용 정책을 따릅니다. 허용되는 용도와 상업 이용 조건, 모델 사용 정책은 각 서비스의 최신 약관에서 직접 확인하세요.
- **의존성.** 실행에 필요한 외부 Python 패키지는 Pillow(`requirements.txt`) 하나입니다. PyYAML 6.0.3은 시험에만 씁니다. Node.js 훅은 내장 모듈만 씁니다. Pillow가 없을 때 `--init`을 실행하면 `--no-install`을 지정하지 않은 경우 `pip`로 사용자 폴더에 설치할 수 있습니다.
- **예시 데이터:** 이 저장소에는 샘플 사진·계정·고객 자료가 없습니다. 문서의 폴더·파일 이름(건축사진작업, 외관.jpg, library 등)과 시험 코드의 사설망 주소는 가짜 예시입니다. 이슈·PR·스크린샷에 남의 사진, 고객 자료, 폴더 경로가 든 작업 파일을 올리지 마세요.
- **개인정보:** 코드를 배포한다고 해서 배포자에게 작업 파일이 자동으로 전달되지는 않습니다. 운영자가 전송 항목과 수신처를 정하며, 외부 서비스나 원격 서버는 제출한 자료를 처리·보관할 수 있습니다. 수신처별로 계약, 계정 설정과 [전송별 고지](docs/transfer-and-delivery.md)를 확인하세요. 관련 법령 원문은 [국가법령정보센터](https://www.law.go.kr)에서 확인하세요.
- **상표·이름:** "SoDam", "RenderBoss" 이름의 상표 등록·조사 여부는 **미확인**입니다. 이 문서에 나오는 Claude, Codex, Antigravity, ComfyUI, Qwen, Hugging Face, GitHub, Photoshop, GIMP 등의 이름은 각 소유자의 상표이며 설명을 위해서만 썼습니다. 이 프로젝트는 그 소유자들과 제휴·후원·보증 관계가 없습니다.
- **확인이 필요한 사항(전문가 검토):** 저작권자 명의(SoDam AI Studio)의 법적 지위, AI가 도운 코드의 저작권 귀속, ComfyUI(GPL-3.0)와의 관계, 모델 약관 전문, 대상 지역별 법령.

### 17.4 하면 안 되는 것과 직접 확인할 것

**하면 안 되는 것**

- `LICENSE`, `NOTICE`, 저작권 표시를 지우고 다시 나눠 주기
- 고친 파일을 고치지 않은 것처럼 보이게 하기
- "SoDam", "RenderBoss" 이름이나 로고로 공식 제품이거나 제휴한 것처럼 보이게 하기(Apache-2.0은 이름·상표를 쓸 권리를 주지 않습니다)
- 남의 사진·건축물·설계도를 허락 없이 넣어 만든 결과를 공개·판매·납품하기
- 사진 속 사람·번호판 같은 개인정보를 동의 없이 외부 도구에 넘기기
- 결과물의 권리나 품질을 고객에게 보장한다고 말하기(이 문서는 보장하지 않습니다)

**직접 확인할 것**

| 확인할 것 | 어디서 |
|---|---|
| 쓰는 서비스(Claude Code, Codex, Antigravity)의 요금제·약관·모델 사용 정책 | 각 서비스의 최신 공식 약관 |
| 모델 파일의 약관 전문 | 각 Hugging Face 저장소 |
| 사진·건축물·설계도의 권리, 사람·번호판의 개인정보 | 권리자, 관련 법령 |
| 결과물의 사용 조건 | 각 도구의 약관, 변호사 |
| 판매·납품·서비스 운영 계약의 조건 | 계약서, 변호사 |
| "SoDam", "RenderBoss" 이름의 상표 | 상표 조사(전문가) |

### 17.5 면책

이 소프트웨어는 "있는 그대로" 제공되며 어떤 보증도 하지 않습니다. 결과물의 품질·정확성·권리 문제로 생기는 책임은 사용자에게 있습니다. 이 문서는 법률 자문이 아닙니다.
