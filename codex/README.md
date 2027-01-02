# SoDam RenderBoss Codex판

[English](README.en.md)

## 목차

0. [먼저 읽어 주세요](#read-first) (API 키·로그인 조건) · [현재 Release](#release-status) · [저장소 안내](#repository)
1. [무엇을 할 수 있나요?](#features)
2. [준비물과 다운로드](#prerequisites)
3. [설치](#installation)
4. [빠른 시작](#quick-start)
5. [사용 방법과 명령어](#usage)
6. [작동 원리·워크플로우·아키텍처](#workflow)
7. [파일 위치](#files)
8. [보안과 데이터 흐름](#security)
9. [문제 해결](#troubleshooting)
10. [자주 묻는 질문](#faq)
11. [업데이트 요약](#updates)
12. [저작권·라이선스·상업적 사용](#legal)

<a id="read-first"></a>
## 먼저 읽어 주세요

<a id="release-status"></a>

> 문서 기준: 2027-01-02 · 현재 Release: `v0.22.0 — 마지막 한 장 '의도 → 장면'과 네 칸 확인 (Claude 0.22.0 · Codex 0.22.0 · Antigravity 0.21.0)` (플러그인 버전 `0.22.0+codex.20270102022103`) · `sodam-ai/SoDam-RenderBoss`의 `codex/` 폴더

이 플러그인은 **Codex의 내장 이미지 생성 도구**로 건축 이미지를 새로 만들거나 기존 이미지를 편집할 때, 건물의 형태와 출입 요소를 지키도록 작업을 준비하고 결과를 점검합니다. **사용자 API 키와 Gemini는 필요하지 않습니다.** 단, Codex 로그인과 해당 작업에서 내장 이미지 생성 도구를 사용할 수 있는 권한·연결은 필요합니다. Python 명령만 실행해서 이미지를 생성하는 프로그램은 아닙니다.

<a id="repository"></a>

**저장소:** 이 무키 버전의 배포 대상은 공개 저장소 [`sodam-ai/SoDam-RenderBoss`](https://github.com/sodam-ai/SoDam-RenderBoss)입니다. Codex판은 codex/ 폴더에 있습니다. 이전 원본 프로젝트 [m174460635/architectural-render-guard](https://github.com/m174460635/architectural-render-guard)는 API 키가 필요한 다른 판입니다.

<a id="features"></a>
## 1. 무엇을 할 수 있나요?

- **새 이미지:** 글로 건물 종류·분위기를 설명하면 Codex가 내장 도구로 이미지를 생성합니다.
- **기존 이미지 편집:** 첫 번째 이미지를 원본으로 사용하고, 두 번째 이후 이미지는 재료·색감·환경 등의 참고용으로 사용합니다.
- **보존 지시:** 매스, 층수, 지붕선, 카메라 시점, 창·문 위치와 수, 출입구, 계단, 램프, 난간, 간판 등을 바꾸지 않도록 프롬프트에 명시합니다.
- **부분 편집:** 원본과 크기가 같은 RGBA PNG 마스크의 **투명한 곳만 편집**하고, 불투명한 곳은 마지막에 원본 픽셀을 되돌립니다. 경계의 이음새는 눈으로 확인해야 합니다.
- **검수 자료:** 입력·출력 미리보기, 실제 출력 크기, 가로세로 비율 검사, 오류 목록을 남깁니다. 건물 형태가 정확히 유지됐는지는 사람이 원본과 비교해야 합니다. v0.21.0 부터는 받침·겹침·방향과 원본 대비 그림자 방향·길이도 점검합니다.
- **영상 떨림 줄이기(v0.18.0 부터):** 지글거리는 건축 영상은 사진 1장으로 다시 만들거나, 이미 설치한 Topaz Video AI 로 다시 만들고, 떨림 수치를 잽니다. AI 영상 생성은 아닙니다([자세히](#video-steady)).
- **영상 제목·전후 비교(v0.19.0 부터):** 영상이나 사진에 내가 쓴 제목을 넣고, 전·후 그림 두 장으로 비교 영상을 만듭니다. Codex 가 직접 실행합니다([자세히](#video-motion)).
- **썸네일 시안(v0.20.0 부터):** 내 그림과 내가 쓴 글자로 올릴 곳마다 시안을 두 개 만듭니다. Codex 가 직접 실행합니다([자세히](#thumbnail)).
- **의도 → 장면 한 장(v0.22.0 부터):** 내 작품을 AI로 실사화한 뒤 `renderboss-intent`를 이름으로 불러 마지막 한 장을 만듭니다. 사람의 대조 결과를 기록합니다. [준비물·문구 조건·영상 확인](../README.md#intent-page)

**한계:** 기본값 `2K`는 생성 요청이지 출력 보장이 아닙니다. 실제 내장 도구 출력은 별도로 측정합니다. 2026-09-27 실제 생성·편집 점검에서 각각 `1672×941`이 나왔습니다. 정확한 픽셀 크기, 건축 요소의 완전한 동일성, 스트리밍 중간 이미지는 보장되지 않습니다. 필요하면 검수 후 별도 도구에서 업스케일할 수 있습니다.

<a id="prerequisites"></a>
## 2. 준비물과 다운로드

| 준비물 | 왜 필요한가 | 확인 또는 받는 곳 |
| --- | --- | --- |
| Windows PC와 파일 저장 공간 | 아래 명령은 Windows PowerShell 기준입니다. | 이미지와 결과를 저장할 폴더를 준비하세요. |
| Codex 계정·로그인 | 내장 이미지 도구를 사용합니다. API 키를 입력하지 않습니다. | [OpenAI Codex](https://openai.com/codex/)에서 시작하세요. 도구 접근은 계정·작업 환경에 따라 다릅니다. |
| Codex CLI | 아래 `codex plugin` 설치 명령을 실행합니다. 설치 후 데스크톱 앱에서 작업할 수 있습니다. | [공식 Codex CLI 안내](https://learn.chatgpt.com/docs/codex/cli)의 Windows 절차를 따르세요. |
| Python과 pip | 로컬 이미지 준비·검수 스크립트를 실행합니다. | [Python 공식 다운로드](https://www.python.org/downloads/)에서 설치하고, 설치 중 PATH 추가 옵션을 확인하세요. |
| Pillow | 이미지를 읽고 미리보기·마스크·PNG를 만듭니다. | 아래 `requirements.txt` 명령으로 설치합니다. |
| Git | GitHub 마켓플레이스를 등록하거나 공개 저장소를 내려받습니다. | [Git for Windows](https://git-scm.com/download/win)에서 설치하세요. GitHub에서 바로 설치할 때 필요합니다. |
| 사용할 이미지 | 기존 건물을 편집할 때만 필요합니다. | 본인 또는 사용 허가를 받은 PNG/JPEG 등의 이미지 파일을 준비하세요. |
| ffmpeg (선택) | 영상 점검과 떨림 줄이기에 씁니다. | [ffmpeg 공식 내려받기](https://ffmpeg.org/download.html). 라이선스는 받은 빌드마다 다릅니다. |
| Topaz Video AI (선택, Windows) | 움직이는 컷의 떨림 줄이기에만 씁니다. 별도의 상용 프로그램이며 함께 배포하지 않습니다. | [Topaz Labs](https://www.topazlabs.com/) |

**무키 프로젝트를 받는 방법:** 이 로컬 폴더를 사용하거나 `git clone https://github.com/sodam-ai/SoDam-RenderBoss.git`을 실행하세요. GitHub 저장소의 Code → Download ZIP으로 받을 수도 있습니다. 내려받은 뒤 codex/ 폴더에서 작업하세요. 공개 원본을 무키 버전의 다운로드처로 쓰지 마세요. 패키지의 `codex/plugins/architectural-render-guard/.codex-plugin/plugin.json` 설명에 `Keyless`와 `Codex built-in`이 있는지 확인하고, 출처를 모르는 설치 스크립트는 실행하지 마세요.

PowerShell은 Windows의 명령 입력 창입니다. 시작 메뉴에서 **PowerShell**을 열고, 아래 코드 블록의 명령을 한 줄씩 붙여 넣으세요. 경로에 공백이 있으면 큰따옴표를 유지하세요.

<a id="installation"></a>
## 3. 설치

### 3-1. 마켓플레이스 설치에 필요한 프로그램 확인

```powershell
codex --version
git --version
```

`codex`나 `git`을 찾지 못하면 먼저 설치하고 PowerShell을 새로 여세요. **마켓플레이스 등록·설치 자체**에는 Python과 Pillow가 필요하지 않습니다. 그러나 **설치한 플러그인으로 실제 이미지를 작업할 때**는 준비·마무리 스크립트에 Python과 Pillow가 필요하므로 3-3단계도 완료하세요.

### 3-2. GitHub 마켓플레이스에서 플러그인 설치

Git과 Codex CLI가 필요합니다. 다음 명령은 저장소의 마켓플레이스를 등록하고 그 안의 플러그인을 설치합니다. **일반 설치에 Python 빌드 명령은 필요하지 않습니다.**

```powershell
codex plugin marketplace add https://github.com/sodam-ai/SoDam-RenderBoss.git --ref main
codex plugin add architectural-render-guard@architectural-render-guard
codex plugin list
```

목록에서 `architectural-render-guard@architectural-render-guard`가 `installed, enabled`인지 확인하세요. 플러그인은 GitHub의 `codex/plugins/architectural-render-guard/`에서 설치됩니다. 이전 마켓플레이스를 등록했다면 `codex plugin marketplace remove architectural-render-guard`로 제거하고 위 명령으로 새 마켓플레이스를 등록한 뒤 훅을 한 번 다시 승인하세요. 설치 후 Codex에서 **새 작업**을 시작하세요. ZIP으로 받았거나 오프라인으로 전달받았다면 `python scripts/build_local_marketplace.py --out-dir "<새 폴더>"`로 로컬 패키지를 만든 뒤 출력된 폴더를 `codex plugin marketplace add "<출력 폴더>"`로 등록하고 `codex plugin add architectural-render-guard@architectural-render-guard-keyless-local`로 설치하세요.

**안내 훅 신뢰 승인(0.2.2 이상).** 이 플러그인은 건축 이미지 작업으로 보이는 요청에 한 줄 안내(스킬 파일 위치·사용자 확인 뒤 생성·원본 보존)를 더하는 `UserPromptSubmit` 훅을 포함합니다. 판별은 단어 기준이라 이미지와 무관한 건축 관련 질문에도 안내가 붙을 수 있고, 안내문에는 이미지 작업이 아니면 무시하라고 적혀 있습니다. 0.18.1부터는 건축 영상의 떨림·지글거림·깜빡임이 생긴다고 말하거나 고쳐 달라면 `renderboss-video` 를 가리키는 안내가 대신 붙습니다. 영상 안내가 조용한 것: 떨림이 생긴다는 말도 고쳐 달라는 말도 없는 부탁(깜빡이는 새 영상 만들기, "건물 영상 떨림"처럼 낱말만 있는 말), 이미 사진 한 장으로 만든 컷을 설명만 하는 말, 떨림을 고쳐 달라는 말 없이 자막·자르기·음악 같은 다른 작업이나 모니터 설정만 묻는 부탁, 건축과 무관한 영상(게임·강의·가족 영상), 화면·코드·앱·LED 의 깜빡임, 손떨림, 도면·CAD·BIM 부탁과 블렌더·스케치업·레빗 안에서 하는 작업. 이 도구들로 이미 뽑은 영상의 떨림을 고쳐 달라는 말에는 붙습니다. 아직 안 되는 것: 떨림 말이나 고침 부탁 없이 사진 한 장으로 정지 컷 영상을 만들어 달라는 부탁에는 영상 안내가 붙지 않습니다(후속 과제이니 `renderboss-video` 를 이름으로 불러 주세요). 안내 훅은 주제만 고릅니다. 새 영상을 만들어 달라거나 고치지 말라는 말이 섞여도 떨림 이야기가 있으면 안내가 붙을 수 있습니다. 안내문에는 “기존 건축 영상의 떨림을 점검·고치려는 요청일 때만 따르고, 아니면 무시하고 사용자 말을 따르라”는 조건이 함께 적히며, 따를지는 그 글을 읽는 AI 가 판단합니다. 다만 떨림을 고쳐 달라는 말 없이 자막·용량 같은 다른 작업을 부탁하면 떨림 이야기가 있어도 조용할 수 있습니다. 낱말로 판단하므로 놓치거나 더 붙을 수 있고, 새 대화에서 스킬이 실제로 불리는지는 미확인입니다. 훅은 안내만 하며 차단·파일 쓰기·네트워크가 없습니다. Codex는 새 훅을 신뢰 승인 전에는 실행하지 않으므로, 설치·갱신 뒤 새 Codex 세션을 열면 나오는 `Hooks need review` 화면에서 `1. Review hooks`를 고르고, 출처가 `architectural-render-guard@architectural-render-guard`인 훅(명령이 `renderboss-hint-codex.mjs`를 읽음)을 확인한 뒤 `t`로 **그 훅만** 신뢰하세요(`2. Trust all and continue`는 검토 대기 중인 모든 훅을 한꺼번에 신뢰하므로 먼저 내용을 확인하세요). Codex 공식 문서는 같은 검토를 `/hooks`로도 할 수 있다고 안내합니다. 승인하지 않아도 플러그인과 스킬은 설치된 그대로 있지만 이 안내는 붙지 않습니다. 2026-12-08 이 PC에서 GitHub `main`이 갱신된 뒤 Codex가 설치본을 새로 받아 오자(폴더 지문이 달라진 뒤) 안내가 도착하지 않는 것을 관찰했습니다. 이는 그 시점 이 PC에서 본 동작이며(그때의 Codex 버전은 미확인), 모든 버전과 상황에 대한 보장은 아닙니다. 폴더 지문이 달라졌을 때 실제 승인 상태(`/hooks` 의 Trusted)가 어떻게 되는지는 이 문서가 보장하지 않으니, 설치·갱신 뒤에는 새 Codex 세션의 `/hooks` 에서 확인하고 'modified'(검토 필요)로 보일 때 같은 방법으로 다시 승인하세요. 이 문서는 그 폴더 밖(codex/)에 있어 문서만 고쳐도 폴더 지문은 달라지지 않습니다. 신뢰 항목이 추가된 뒤 같은 요청에서 안내가 모델 입력에 도착하는 것까지 2026-12-08 Codex CLI 0.174.0에서 확인했습니다. 같은 날 Codex 데스크톱 앱(0.174.0-alpha.17)의 새 대화에서도 승인이 유효한 상태에서 같은 안내가 도착했습니다(앱에서의 첫 시험은 설치본이 바뀐 뒤라 도착하지 않았습니다. 그때의 `/hooks` 상태는 미확인입니다).

### 3-3. 실제 이미지 작업에 필요한 Python·Pillow 준비

마켓플레이스로 설치한 플러그인을 **Codex 대화에서 사용할 때도** Python과 Pillow가 필요합니다. Python과 pip를 설치하고 아래 명령을 실행하세요. `requirements.txt` 명령과 뒤의 수동 점검 명령은 공개 저장소를 별도로 내려받아 그 **codex/ 폴더**에서 실행하는 방법입니다. 저장소를 따로 받지 않고 플러그인만 설치했다면 `python -m pip install "Pillow>=10,<13"`로 같은 의존성을 설치한 뒤 Codex에서 사용하세요.

```powershell
python --version
python -m pip --version
python -m pip install -r requirements.txt
python scripts/render_guard.py --init --no-install
python scripts/render_guard.py --list-formats
```

`--init`은 스킬 파일과 Pillow의 로컬 상태를 확인합니다. **내장 이미지 도구 사용 가능 여부는 확인하지 않습니다.** Codex의 새 작업에서 실제 이미지 생성 요청을 해야 그 부분을 확인할 수 있습니다. 인터넷 또는 계정 접근이 없는 상태에서 이 플러그인만으로 이미지를 만들 수는 없습니다.

### 3-4. 개발자가 테스트하고 공개 저장소에 반영하기

```powershell
python -B -X utf8 -m unittest discover -s tests
python -m ruff check --no-cache scripts tests
python -m compileall -q scripts tests
python scripts/build_local_marketplace.py --out-dir outputs/release-check
git status --short
```

Ruff는 개발자용 검사 도구입니다. 없으면 `python -m pip install ruff`로 설치하세요. 일반 사용자에게는 필요하지 않습니다. 테스트가 실패하면 배포하지 말고 원인을 고치세요. 빌드 폴더가 이미 있으면 다른 이름을 쓰세요. 개발자는 검수·커밋을 마친 **현재 작업 브랜치**만 원격에 push하고, 그 브랜치에서 `main`으로 향하는 PR을 열어 변경 파일과 테스트를 확인하세요. **`main`에 직접 push하거나 `scripts/publish.ps1`을 일반 사용자가 실행하지 마세요.** 이 프로젝트에는 사용자 API 키 환경 변수가 필요하지 않습니다. 설치 시 로그인은 Codex가 처리합니다.

`codex plugin marketplace add`/`codex plugin add`는 이 PC의 CLI `0.156.1` 도움말과 설치 상태에서 확인한 명령입니다. 다른 버전에서는 `codex plugin --help`를 확인하세요. 이 문서의 설치 절차는 CLI를 사용합니다. 데스크톱 앱만으로 설치하는 별도 절차는 검증하지 않았습니다. 위 시험 명령은 자동 시험(CI)이 쓰는 것과 같습니다. 이 폴더(`codex/`) 안에서 실행하며, 운영체제별로 다른 부분과 macOS에서 확인할 항목은 [`docs/platform-notes.md`](../docs/platform-notes.md)에 있습니다.

### 3-5. 갱신·제거·이전 버전으로 돌아가기

아래 명령은 Codex CLI 0.177.4(2026-12-17)의 도움말(`codex plugin --help` 등, 읽기만 함)에서 이름과 인자를 확인했고, 설치·제거·돌아가기는 **격리된 임시 설정 폴더**(`CODEX_HOME`)에서 실제로 실행해 확인했습니다. 내가 실제로 쓰는 `~/.codex`는 건드리지 않았습니다. 확인하지 못한 부분은 "확인 못 함"으로 적었습니다.

**먼저 구분하세요.** *마켓플레이스*는 플러그인 목록을 가져오는 출처(등록한 곳)이고, *플러그인*은 그 출처에서 설치한 프로그램입니다. 둘은 따로 지웁니다.

| 하려는 일 | 명령 | 확인한 내용 |
|---|---|---|
| 설치 상태 확인 | `codex plugin list -m architectural-render-guard` | `installed, enabled`와 버전(예: `0.22.0+codex.20270102022103`)이 나옵니다. |
| 등록된 마켓 보기 | `codex plugin marketplace list` | 등록 이름과 위치가 나옵니다. |
| 마켓 목록 새로 받기(갱신 1단계) | `codex plugin marketplace upgrade architectural-render-guard` | **Git으로 등록한 마켓에만** 적용됩니다. 로컬 폴더로 등록한 마켓에는 "not configured as a Git marketplace" 오류가 납니다. |
| 플러그인 제거 | `codex plugin remove architectural-render-guard@architectural-render-guard` | 플러그인을 지우고 로컬 캐시를 정리합니다. 마켓 등록은 그대로 남습니다. |
| 마켓 등록 제거 | `codex plugin marketplace remove architectural-render-guard` | 등록(출처)과 내려받은 마켓 폴더를 지웁니다. 설치한 플러그인은 위 명령으로 따로 지웁니다. |

**갱신.** 위의 `marketplace upgrade`로 목록을 새로 받은 뒤 `codex plugin list -m architectural-render-guard`로 새 버전이 보이는지 확인하세요. 이미 설치한 플러그인을 새 버전으로 바꾸는 별도 `update` 명령은 이 CLI 도움말에 없습니다. 같은 플러그인에 `codex plugin add`를 다시 실행하면 같은 이름으로 다시 설치됩니다(로컬 마켓으로 확인). 다만 GitHub에서 새 버전이 나온 뒤 `upgrade`와 `add`로 설치본이 실제로 새 버전으로 바뀌는지는 격리 시험에서 새 버전이 없어 **확인하지 못했습니다**. 갱신 뒤에는 3-2의 설명대로 안내 훅을 다시 승인해야 할 수 있습니다. 플러그인을 갱신한 뒤에는 새 세션(Claude 데스크톱은 새 대화)을 시작해야 새 버전이 적용됩니다.

**완전히 지우기.** 플러그인 제거 → 마켓 등록 제거 순서로 실행하고(이 순서로 확인), `codex plugin list -m architectural-render-guard`로 목록을 다시 확인하세요.

```powershell
codex plugin remove architectural-render-guard@architectural-render-guard
codex plugin marketplace remove architectural-render-guard
```

**이전 버전으로 돌아가기.** GitHub 마켓의 플러그인 항목은 `main` 브랜치를 가리킵니다(`codex plugin list`의 SOURCE에 `ref main`으로 표시). 그래서 마켓을 등록할 때 `--ref`를 바꿔도 플러그인은 `main`의 최신 내용으로 설치됩니다. 이전 버전은 그 릴리스를 받아 **로컬 패키지**로 설치합니다.

1. 지금 버전을 적어 둡니다: `codex plugin list -m architectural-render-guard`.
2. 위의 두 명령으로 지금 설치와 마켓 등록을 지웁니다.
3. [Releases 페이지](https://github.com/sodam-ai/SoDam-RenderBoss/releases)에서 돌아갈 릴리스(예: `v0.2.6`)의 소스 ZIP을 받아 풀거나 `git checkout v0.2.6`로 꺼낸 뒤, 그 안의 `codex/` 폴더에서 로컬 패키지를 만듭니다.

   ```powershell
   python scripts/build_local_marketplace.py --out-dir "<새 폴더>"
   ```

4. 만든 폴더를 등록하고 설치합니다.

   ```powershell
   codex plugin marketplace add "<새 폴더>"
   codex plugin add architectural-render-guard@architectural-render-guard-keyless-local
   ```

5. `codex plugin list -m architectural-render-guard-keyless-local`에서 `installed, enabled`와 돌아간 버전(v0.2.6 릴리스는 `0.2.5+codex.20261215145206`)을 확인하고 Codex에서 **새 작업**을 시작하세요.

**훅 재승인.** 3-2에서 설명했듯 2026-12-08 이 PC에서는 설치본이 바뀐 뒤 안내가 도착하지 않는 것을 관찰했습니다(그때의 Codex 버전은 미확인이며, 모든 버전·상황에 대한 보장은 아닙니다). 다른 버전으로 바꾸면 폴더 내용이 달라지고, 로컬 패키지는 마켓 이름이 `architectural-render-guard-keyless-local`로 달라 훅의 출처 표시도 `architectural-render-guard@architectural-render-guard-keyless-local`로 바뀝니다. 따라서 돌아간 뒤 새 Codex 세션의 `/hooks` 에서 확인하고 **훅을 다시 승인해야 할 수 있습니다**. 승인 화면 자체는 격리 시험에서 열어 보지 못했으므로 **확인 못 함**입니다. 승인하지 않아도 플러그인과 스킬은 그대로 동작하고 안내 한 줄만 붙지 않습니다.

**확인하지 못한 것:** GitHub에서 받은 ZIP 파일 자체(시험은 같은 태그를 `git archive`로 만든 ZIP으로 함), 돌아간 뒤 실제 이미지 작업, Codex 데스크톱 앱에서의 같은 절차.

### 3-6. 이럴 때 → 이렇게

| 이럴 때 | 이렇게 |
|---|---|
| 로컬 패키지 폴더를 옮기거나 이름을 바꿈 | 아래 네 명령(제거 → 새 경로 등록 → 설치). `codex plugin list` 는 `does not contain a supported manifest` 라고만 알려 줍니다. GitHub에서 설치했다면 내 폴더와 상관없습니다. |
| 작업 폴더를 옮기거나 복사하거나 이름을 바꿈 | 지금 폴더의 그림으로 `--prepare` 를 새 `--attempt`(또는 `--prefix`)로 다시 합니다. |
| 새 PC | [2장](#prerequisites) 준비 → [3-2](#installation) 설치 → 훅 승인 → 새 작업. 승인 뒤의 실제 대화는 미확인입니다. |
| 업데이트 | [3-5](#installation)를 따릅니다. 로컬 패키지를 새 폴더로 바꿀 때는 먼저 제거해야 합니다(`already added from a different source`). GitHub 설치의 갱신은 새 버전으로 시험하지 못했습니다. |
| 지우기 | [3-5](#installation)의 두 명령. 작업 폴더의 결과는 남습니다. |
| 로컬 폴더 경로에 `#` 이 있음 | `--ref is only supported for git marketplace sources` 로 멈춥니다. `#` 없는 경로로 옮기거나 [3-2](#installation)의 GitHub 설치를 씁니다. |

로컬 패키지 폴더를 옮겼을 때:

```powershell
codex plugin remove architectural-render-guard@architectural-render-guard-keyless-local
codex plugin marketplace remove architectural-render-guard-keyless-local
codex plugin marketplace add "<새 폴더>"
codex plugin add architectural-render-guard@architectural-render-guard-keyless-local
```

<a id="quick-start"></a>
## 4. 빠른 시작: 처음 사용하는 사람

1. 위 설치를 끝내고 Codex에 로그인한 뒤 새 작업을 엽니다.
2. 기존 건물을 편집하려면 원본 이미지 파일을 첨부합니다. 새 건물 이미지를 만들려면 첨부하지 않아도 됩니다.
3. 아래 문장을 그대로 입력하고 `[ ]` 부분만 바꿉니다. 편집할 때는 층수·창문·문·계단·램프·간판 글자처럼 지켜야 할 요소를 구체적으로 적습니다.

> Architectural Render Guard로 이 건물 이미지를 실사화해 줘. [2층, 현재 창문과 문 수·위치, 중앙 출입구, 앞 계단, 오른쪽 램프, 간판 글자]는 그대로 유지하고, [맑은 낮의 자연스러운 재질과 조명]만 바꿔 줘. Codex 내장 이미지 생성만 사용하고 API 키나 Gemini는 사용하지 마. 결과의 실제 픽셀 크기와 바뀐 부분을 원본과 비교해 알려 줘.

4. Codex가 만든 이미지를 원본과 나란히 확인합니다. 창·문·계단·램프·간판이 바뀌었다면 **어느 부분이 다른지** 말하고 새 시도를 요청하세요. 새 이미지 생성이라면 건물 종류·층수·시점·재질을 설명하면 됩니다.
5. 검수된 이미지만 최종 사용하세요. `2K`로 요청했더라도 실제 크기는 결과 파일에서 확인합니다.

명령어를 직접 입력하지 않아도 Codex가 스킬을 따라 준비·생성·검수 절차를 수행할 수 있습니다. 아래 명령어는 수동 점검과 고급 사용을 위한 것입니다.

<a id="usage"></a>
## 5. 실행·사용 방법과 명령어

모든 예시는 Codex판 폴더(codex/)에서 PowerShell로 실행합니다. `--out-dir`의 결과는 프로젝트의 `outputs/`에 저장되며 Git 커밋 대상에서 제외됩니다. 이미지 경로는 자신의 파일 경로로 바꾸세요.

### 새 건물 이미지 만들기

```powershell
python scripts/render_guard.py --prepare --prompt '2층 동네 도서관, 정면 시점, 명확한 출입구와 계단 및 접근 램프, 실사, 낮의 자연광' --out-dir outputs/my-first-render --prefix library
```

위 명령은 **작업 JSON과 프롬프트만 준비**합니다. 출력된 `prompt_file`을 Codex에게 읽히고 내장 이미지 도구로 한 장을 생성하게 하세요. 내장 도구가 저장한 이미지 파일의 실제 경로를 확인한 후 다음처럼 마무리합니다.

```powershell
python scripts/render_guard.py --finalize --job outputs/my-first-render/library_attempt1_job.json --output 'outputs/codex-generated.png'
```

### 기존 건물 편집하기

```powershell
python scripts/render_guard.py --prepare --image 'images/building.png' --locked-subject '2층, 창문·문·중앙 출입구·앞 계단·오른쪽 램프·간판 유지' --style '실사, 밝은 낮, 석재와 목재 질감' --out-dir outputs/my-edit --prefix facade
```

첫 번째 `--image`가 편집 대상입니다. 참고 이미지를 더 주려면 같은 옵션 뒤에 경로를 이어 적습니다: `--image 'images/building.png' 'images/material.jpg'`. Codex에 **첫 번째 이미지만 건물 원본, 나머지는 스타일 참고**라고 알려 주세요. 첨부파일에 로컬 경로가 없다면 Codex 스킬이 대화의 이미지를 직접 참조할 수 있지만, `--prepare --image`는 실제 로컬 경로가 필요합니다.

실내 사진이면 `--space interior` 를 붙입니다. 마감재·가구 세부·소품·사람의 자세와 표정은 바뀔 수 있습니다. 실내 값으로 실제 그림을 만든 결과는 **미확인**입니다. 결과는 눈으로 확인하세요.

### 부분 편집과 여러 번 시도하기

`--mask 'images/mask.png'`를 추가할 수 있습니다. 마스크는 **원본과 같은 가로·세로 크기의 RGBA PNG**여야 하며, 투명 영역은 편집 가능, 불투명 영역은 원본 픽셀을 유지합니다. 0.16.2부터는 경계 자국을 줄이려고 마스크 안쪽의 색을 둘레에 맞추고 가장자리 몇 픽셀(2~12)은 원본과 섞으므로, 안쪽은 생성된 그림의 픽셀 그대로가 아닙니다(받은 그림 파일은 남음). 고칠 것보다 마스크를 조금 넉넉히 그리세요. 모양이 어긋나 생긴 자국은 남을 수 있습니다. 둘레에서 원본과 비슷한 픽셀이 절반이 안 되면 색 맞춤은 건너뛰고 경고합니다. 반투명 영역의 결과와 경계 이음새는 직접 확인하세요. 기존 시도를 덮어쓰지 않고 다시 만들려면 `--attempt 2`, 다음은 `--attempt 3`을 지정합니다. 생성된 결과를 마무리할 때는 해당 시도의 `*_job.json`을 사용합니다.

### 주요 옵션

| 옵션 | 의미와 주의점 |
| --- | --- |
| `--prepare` / `--finalize` | 작업 준비 / Codex가 저장한 이미지의 마무리. 둘 중 한 동작을 선택합니다. |
| `--image PATH [PATH ...]` | 원본 1장과 선택적 참고 이미지. 편집에는 `--locked-subject`와 `--style` 또는 `--prompt`가 필요합니다. |
| `--space interior\|exterior` | `--prepare` 와 함께만 씁니다. 실내 사진은 `interior`: 벽·창·문·기둥·천장, 시점, 큰 가구 위치를 지키라고 적습니다. `exterior` 이거나 생략하면 전과 같은 지시문입니다. 자동으로 알아내지 않습니다. |
| `--prompt`, `--style`, `--locked-subject` | 만들 내용·바꿀 스타일·반드시 유지할 건물 요소를 설명합니다. |
| `--edit-area`, `--keep-text`, `--extra`, `--avoid` | 편집 영역, 그대로 남길 글자, 추가 요구, 피할 결과를 적습니다. |
| `--ref-role`, `--ref-take`, `--ref-avoid`, `--ref-source`, `--ref-license` | 참고 이미지마다 한 번씩 반복합니다. 용도는 `lighting`·`mood`·`material`(`color`는 `material`), 나머지는 가져올 점·피할 점·출처·사용 조건입니다. 용도 개수는 참고 이미지 수와 같아야 합니다. |
| `--mask PATH` | 원본과 같은 크기의 RGBA PNG 부분 편집 마스크. |
| `--aspect-ratio` | 기본 `auto`; 지원값은 `--list-formats`에서 확인합니다. 새 이미지는 기본 `16:9`, 편집은 원본에 가장 가까운 지원 비율을 표기로만 기록하고, 생성 지시와 검사는 원본의 가로세로 비율을 씁니다. |
| `--resolution` | `native`, `1K`, `2K` 중 요청값. 기본 `2K`; 실제 크기는 보장하지 않습니다. |
| `--size WIDTHxHEIGHT` | 명시 크기를 **생성 후 실제 원본 출력과 대조**합니다. 도구가 그 크기로 생성하도록 강제하지 않습니다. 다르면 실패 상태로 기록합니다. |
| `--out-dir`, `--prefix`, `--attempt` | 결과 폴더·파일 앞부분·시도 번호. `prefix`는 영문/숫자로 시작하고 영문/숫자/`_`/`-`만 허용합니다. |
| `--preview-only --image PATH` | 생성 없이 입력 JPEG 미리보기만 만듭니다. |
| `--send-copy --image PATH [PATH ...]` (`--mask` 선택) | 그림 도구에 넘기거나 열어 볼 사본만 만듭니다. PC 경로 같은 숨은 정보를 빼고 `<out-dir>/<prefix>_send/` 에 저장하며 원본은 그대로입니다. `--prepare` 는 이 사본을 자동으로 만들어 `send_images` 에 적습니다. |
| `--preview-max-edge`, `--preview-quality`, `--no-preview` | 미리보기 크기·품질 조정 또는 생략. |
| `--init --no-install`, `--list-formats` | 로컬 준비 상태 / 지원 비율과 참고 크기 확인. |
| `--summarize-sends <폴더> [--limit N]` | 폴더 아래의 `*manifest*.json` 을 재귀로 읽기만 해 외부 전송 계획(planned) 합계, 전송 결과가 "unknown" 인 개수, manifest 개수, 읽지 못한 파일 목록을 JSON 으로 출력하고, 폴더 링크·접근 거부 등으로 일부만 집계됐으면 `complete` 가 false 입니다(`--limit N` 기본 1000, 넘으면 경고 필드만 더하고 종료 코드는 0). planned 는 0 이상 1,000,000 이하 정수만 합산하고 그 밖의 값은 미확인 수로 셉니다. 아무것도 전송·생성·실행하지 않고 원본 이미지도 건드리지 않으며, `--limit`·`--no-install` 외 옵션과 함께 쓰면 종료 2입니다. |

`--list-formats`의 원래 GPT 참고 크기(`2K 16:9`는 `2752×1536`)는 **내장 도구의 출력 보증값이 아닙니다**. `--size 2752x1536`을 입력하면 실제 결과가 다를 때 실패를 알려줄 뿐입니다. 결과 JSON의 `raw_output_dimensions`, `aspect_ratio_pass`, `requested_size_pass`, `errors`, `semantic_review`를 확인하세요. `requested_size_pass: null`은 `--size`를 지정하지 않아 검사 대상이 없다는 뜻입니다.

### 사진 방식 고르기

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

### 같은 공간의 컷 나란히 비교

같은 공간의 결과 컷 2~6장을 한 장에 나란히 붙이고, 큰 가구와 소품의 모양·색·위치가 맞는지 표로 봅니다.

```
python scripts\cut_compare.py sheet --root "작업 폴더" --cuts out/01.png out/02.png --out side.png
python scripts\cut_compare.py table --root "작업 폴더" --record compare.json
```

- 같음·다름·못 봄은 **AI가 그림을 보고 적는 값**입니다. 도구는 물건을 보거나 판정하지 않고, 적지 않은 물건은 알지 못합니다.
- `table` 의 종료 코드: 0 = 적은 물건을 모두 맞춰 봤고 다름 없음, 1 = 다르다고 적은 물건 있음, 3 = 다름은 없지만 못 본 것이 있음, 2 = 판정하지 못함.
- 자동으로 다시 만들지 않습니다. 다시 만들 컷은 사용자가 고릅니다.
- 실제 그림으로는 아직 확인하지 않았습니다.

### 보정 확인 도구 (`scripts/retouch_check.py`)

보정 전 그림과 보정 후 그림을 견주어 건물 모양(선)이 바뀐 것 같은지 알려 줍니다. 결과는 "형상 바뀜 의심" 표시일 뿐 판정이 아니며 눈으로 보는 확인을 대신하지 않습니다. 그림을 만들거나 고치지 않고, 어떤 명령도 파일을 쓰지 않습니다(파이썬이 남기는 컴파일 캐시 `__pycache__` 도 만들지 않습니다). 외부 생성 서비스나 다른 곳으로 보내지 않으며 그림은 읽기만 합니다(네트워크 공유 폴더를 작업 폴더로 쓸 수 있고, 거기서는 읽기만 합니다). 결과는 화면에 JSON 한 줄로 나오며, 필요하면 화면 내용을 직접 저장하세요. 다른 도구의 아이디어만 참고했고 코드는 복사하지 않았다는 것이 개발자의 설명입니다.

```powershell
python scripts/retouch_check.py compare --original before.png --result after.png
python scripts/retouch_check.py preflight --requests requests.json
python scripts/retouch_check.py run --requests requests.json
```

- `compare` 는 `--edge-limit`·`--area-limit`(0~1000, 천분율 숫자만, 기본 150·100)을 받고, 결과를 JSON 한 줄로 냅니다. `preflight`·`run` 은 요청 최대 50개의 묶음을 확인만 하며 아무것도 만들지 않습니다. 공통 옵션은 `--root`(기본 `.`) 하나뿐입니다. 아무 폴더나 되고 네트워크 폴더도 되지만 링크는 안 되며, 그 아래의 다른 경로는 짧은 상대 경로여야 합니다. 어떤 명령도 파일을 쓰지 않으니, 필요하면 화면 내용을 직접 저장합니다.
- 종료 코드: 0 정상(못 찾음, 또는 준비됨·확인 끝), 1 의심·준비 안 됨·단계 중단, 2 입력 거부나 실패, 3 비교하지 않음(두 그림의 크기나 비율이 다름).
- 놓치는 경우가 있습니다(작은·중간 물체, 선이 없는 그림). 아주 센 빛 기울기와 강한 JPEG 재저장은 "의심"으로 나올 수 있습니다. 선이 없는 그림은 판정이 "못 찾음"이어도 노트에 `no_edges_to_judge`(윤곽 없음, 판정 근거 부족)가 붙으니 '문제 없음'으로 읽지 마세요. 판단 방법과 실제 실행 결과, 읽는 그림의 한도는 저장소 루트의 `CHANGELOG.md` 0.5.0 항목에 있습니다.

### 렌더 확인 도구 (`scripts/render_gate.py`)

만든 그림을 본 뒤 **눈으로 어디를 봐야 할지 알려 주는 참고 도구**입니다. 원본과 결과 그림의 크기를 기록하고, 크게 늘어났는지·가로세로 모양이 달라졌는지·같은 무늬가 반복되는지·빈 면이 많은지를 표시합니다. `check`·`review` 는 표시일 뿐 판정이 아니고 어떤 것도 막지 않습니다. `video-check` 만 준비가 안 되면 종료 코드 1 이나 2 를 냅니다. 그림을 만들거나 고치지 않고, 어떤 명령도 파일을 쓰지 않으며(`__pycache__` 도 만들지 않음), 외부 생성 서비스나 인터넷으로 아무것도 보내지 않고(코드가 네트워크 모듈을 쓰지 않음) 그림은 읽기만 합니다. 공유 폴더(UNC)나 원격 폴더 읽기는 운영체제가 처리하며, 이 PC에서 확인하지 못했습니다(미확인).

```powershell
python scripts/render_gate.py check --requests requests.json
python scripts/render_gate.py review --template 3
python scripts/render_gate.py review --record records.json
python scripts/render_gate.py video-check --root work --cuts cuts.json --record reviews.json
```

- `check` 는 요청 파일(`{"version": 1, "items": [{"id", "original", "result"(선택), "derived"(선택)}]}`, 항목 1~50개, `id` 는 검사에만 쓰고 결과에 다시 찍지 않으며 결과의 항목은 요청 목록 순번 1부터)의 항목마다 원본·결과 크기, 배율, 반복무늬·빈 면 점수, 만든 그림(`thumbnail`·`before_after`·`vertical_crop`, 항목당 최대 8개)의 실제 크기를 JSON 으로 냅니다. 표시는 `enlarged`(사진 방향 EXIF 대로 돌린 뒤 기본 1.25배를 **넘으면**, 정확히 1.25배는 표시 안 함, `--enlarge-limit` 1000~10000 숫자만), `aspect_changed`(모양 차이 2% 초과, 이때 배율은 계산 안 함), `result_is_original`(결과가 원본과 같은 내용), `…_grid_repeat`(반복무늬 500 이상, 8~64 픽셀 간격만 봄), `…_mostly_empty`(빈 면 700 이상; 힌트는 기준값 이상에서, 확대 표시만 한도를 넘을 때 뜸), `derived_mismatch`·`derived_missing`(만든 그림이 적은 크기와 다름·없음)입니다. 선언한 만든 그림이 없으면 읽지 못한 그림으로도 세어 종료 1 입니다. 사람이 찍혔는지는 판단하지 않고 `person` 은 언제나 `unknown` 입니다.
- `review` 는 사람이나 다른 AI 가 본 결과를 **적어 둔 것을 규칙에 맞게 정리해 번호를 붙여 되돌려 줄 뿐**입니다(`item` 은 1~50의 정수로 `check` 결과의 항목 번호와 같은 번호, `--template N` 은 1~N번 빈 양식, 상태 `review_requested`·`review_recorded`·`human_confirmed`, 모델은 `claude codex antigravity gemini gpt other`, 판정은 `pass fail needs_eyes`, 한 번에 150줄까지). 모든 기록에 `item`·`state`·`model`·`verdict` 네 칸이 모두 있어야 하며, `review_requested` 도 `model`·`verdict` 를 `null` 로 써야 합니다(칸이 빠지면 거부). `review` 의 오류 문장(명령줄 인자 오류 포함)은 모두 `review:` 로 시작합니다. 기록은 입력한 값일 뿐이라 누가 봤는지 도구는 알 수 없고, 아무것도 저장하지 않으며, 어떤 판정도 아무것도 막지 않습니다.
- `review` 는 선택 칸 `unseen`(직접 본 것/못 본 것)과 옵션 `--of N` 도 받습니다. 미확인 이유 코드 9개를 받고, 예약 코드 4개(`video_not_played`·`audio_not_heard`·`frames_not_sampled`·`drawing_unread`)는 거부(종료 2)하며, 그 밖의 모르는 문자열은 `unknown_value` 한 건으로만 세고 원문은 보여 주지 않습니다. 출력에 `unseen_report` 와 별도 칸 `contradictions`(정본 아님)가 늘고, `coverage` 에 "완료" 값은 없으며, `unreviewed_total` 은 `--of N` 일 때만 숫자이고 아니면 `null`(0 과 다름)입니다. 미확인이 하나라도 있으면 "전부 통과" 류 문구를 쓰지 않고 "미확인 N건 남음, 사용 전 확인 필요"로 시작하며, 빈 `unseen` 은 모두 봤다는 증거가 아닙니다. 그림 검토 전용이며 영상·소리 검수가 되지는 않습니다.
- 종료 코드: 0 모든 그림을 읽고 끝남(소견만 있으면 0), 1 어떤 그림을 못 읽음(없음·그림 아님·알파 없는 16비트 회색(`depth`)·CMYK(`color`) 거부·선언한 만든 그림이 없음 등, 그 항목만 문제로 적고 나머지는 계속 확인), 2 요청 거부나 실패(고정 문장 한 줄). 공통 옵션은 `--root`(작업 폴더, 기본 `.`, 그 아래 경로는 짧은 상대 경로)입니다. 공유(UNC)·원격 폴더 읽기는 운영체제가 처리하며 이 PC에서 미확인.
- 한도: 요청 파일·출력 각 256 KiB, 파일 400개(요청 파일 포함), 그림 한 장 32 MiB, 한 명령 합계 512 MiB, 1200만 화소, 한 변 8~8192 픽셀, PNG·JPEG·WEBP 8비트 한 장짜리(16비트 PNG 중 알파 없는 회색(PNG 유형 0)만 거부하고, RGB·회색+알파·RGBA(유형 2·4·6)는 8비트로 낮춰 받는다. 알파 없는 16비트 회색과 정수·실수 그림은 `depth`, CMYK·YCbCr·LAB·HSV 는 `color` 로 거부).
- `video-check` 는 영상에 넣기 전에 확인하는 명령입니다. 컷 목록 `cuts.json`(`{"version":1,"cuts":[{"image":"out/01.png","space":"interior","representative":true}]}`, 1~50개, 영상에 들어갈 그림을 빠짐없이 순서대로)과 검토 기록을 읽습니다. 컷마다 `verdict` 가 `pass` 이고 `sha256`(그림 파일의 지문, `check` 출력에서 옮겨 적음)이 지금 파일과 같은 기록이 있어야 합니다. 종류(`interior`·`exterior`)마다 대표컷 1장은 이 파일에 대해 인정된 사람 합격 기록(`human_confirmed`)이 필요하고, 나머지는 AI 기록도 됩니다(이 파일에 대해 인정된 사람 합격 기록이 없는 컷은 `ai_only` 에 표시). 종료 코드 0 전부 준비됨, 1 준비 안 된 컷 있음, 2 판단 못 함. **0 일 때만 진행하세요.** AI 는 `human_confirmed` 를 사용자가 직접 봤다고 말한 그림에만 적어야 합니다.
- `video-check` 의 한계: 기록은 글 파일이라 AI 가 사람 확인을 꾸며도 못 막습니다. 목록에서 컷을 빼거나 종류를 거짓으로 적으면 못 잡습니다. 영상 도구가 이 확인을 부르지 않으면 막지 못합니다. 아무것도 저장하지 않습니다.
- **사람이 크게 나오는 대표 그림 (0.15.0).** 그런 장면이 있으면 그 컷에 `representative_people: true` 를 적습니다. 이 컷도 사람이 직접 보고 확인한 기록이 있어야 통과합니다. "종류마다 대표 1장"과는 따로 셉니다. `representative` 와 함께 적어도 되며, 그 컷은 `representative` 로 대표 1장이 되고 사람 확인은 그대로 필요합니다. 대표 그림들의 확인은 한 번에 모아 받으세요(안내 문구일 뿐, 코드가 확인하지 않습니다).
- **그 밖의 선택 칸 (0.15.0).** 컷의 `lens_mm`(렌즈 넓이, 35mm 환산 숫자. 작을수록 넓게 찍힘), `lens_reason`(그 렌즈를 쓴 이유), 맨 위의 `people_none_reason`(사람 장면이 없는 이유). 적어 두는 칸입니다. 도구는 이 값을 판정하거나 알려 주지 않습니다.
- **버전 주의.** 위 새 칸이 든 파일은 옛 판(Claude·Codex 0.15.0, Antigravity 0.14.0 보다 낮음)이 거절합니다(종료 코드 2).
- **참고 사진이 빠졌을 때.** 작업 파일(job)의 `reference_roles_missing` 에 재질(`material`)·빛(`lighting`) 참고 사진 중 없는 것이 적힙니다. 사진을 붙여도 `--ref-role` 로 용도를 적지 않으면 없는 것으로 적힙니다. 0.15.1·AGY 0.14.1 부터는 준비 때 화면 경고(stderr)로도 나옵니다.
- **빛 설명이 서로 어긋날 때.** `light_conflict`(충돌)는 도구가 알아보는 정해진 형태일 때만 `true` 입니다. 적은 글이 빛 낱말과 몇 가지 군말(빛·조명 등)뿐일 때입니다(예: `늦은 오후, 중립광`). 다른 말이 섞인 글에서 어긋날 수 있는 짝이 보이면 `light_check_needed`(확인 필요)이고, 목록에 없는 말은 놓칠 수 있습니다. 원본을 참고 사진 없이 고치거나 참고 사진 용도가 재질뿐이면 기본 중립광 문구가 붙습니다. 이때 "노을"이라고만 적어도 알림이 뜰 수 있습니다.
- **결과가 원본보다 작을 때.** 원본을 고친 작업의 결과 기록(manifest)에 `result_smaller_than_source` 가 `true` 로 남습니다. `"unknown"` 은 알 수 없다는 뜻입니다.
- **알림의 한계.** 빛 판정은 정해 둔 한국어·영어 낱말만 보고, 그림은 보지 않습니다. `false` 여도 어긋남이 없다는 뜻은 아닙니다.
- 위 알림은 그림 준비·마무리(`render_guard.py`)에서 나오며 작업을 막지 않습니다.
- 점수는 **참고용**이고 통과해도 안전하다는 뜻이 아닙니다. 빈 면 700 은 "눈으로 보세요" 힌트입니다(하얀 빈 그림도 약 886 이 나옵니다). Windows 밖에서 폴더를 지키는 방식(신원만 확인, 이동은 못 막음)은 실행해 확인하지 못했습니다(미확인). 눈으로 확인하세요.

### 소리 속도 확인 도구 (`scripts/av_check.py`)

나레이션 소리(WAV 파일)와 읽을 대본(UTF-8 글 파일)으로 **말이 얼마나 빠른지 숫자로 알려 주는 참고 도구**입니다. 영상을 만들지 않고 숫자로 점검만 합니다. "좋다·나쁘다·합격·불합격"은 말하지 않으며, 출력에는 언제나 `human_review_required: true`(사람이 봐야 함)가 들어 있습니다. 이 도구는 소리를 **들을 수 없어서**, 소리는 "숫자로만 재고 듣지는 못함"으로 적힙니다. 사람이 직접 들어 보세요. 이 도구와 `pace` 명령은 v0.7.0 부터 들어 있습니다. 영상·소리 파일의 길이를 묻는 `duration` 명령이 하나 더 있습니다(v0.8.0 부터, 아래). 영상에서 견본 사진을 뽑아 숫자로 알려 주는 `sheet`, 영상의 처음·끝을 참고그림과 견주는 `compare` 명령도 있습니다(둘 다 v0.9.0 부터, 아래). 영상을 봤다는 뜻은 아닙니다.

```powershell
python scripts/av_check.py pace --audio "C:\work\narration.wav" --script "C:\work\script.txt"
```

- **`pace` 가 읽는 파일.** 두 개뿐입니다. `--audio` 는 `.wav`, `--script` 는 UTF-8 글 파일 `.txt`(BOM 허용)입니다. 둘 다 **절대 경로**(드라이브 문자로 시작)여야 합니다. 상대 경로·`..`·네트워크 공유(UNC)·링크·`CON` 같은 특수 이름·같은 파일을 두 번 주는 것은 거부합니다. 드라이브 문자 바로 뒤(`C:\`)가 아닌 곳의 콜론(`a.wav:x` 같은 숨은 데이터 줄, `C:a.wav` 같은 드라이브 상대 경로)과 네트워크 드라이브(연결해 둔 것 포함)도 거부합니다(`path_colon_rejected`·`remote_drive_rejected`). 이 규칙은 `duration` 의 경로에도 같습니다.
- **쓰는 것은 없습니다.** 어떤 파일도 쓰지 않고(`__pycache__` 도 만들지 않음) 인터넷을 쓰지 않으며, `pace` 는 다른 프로그램도 쓰지 않습니다(`duration` 만 아래의 ffmpeg 하나를 따로 실행합니다). 코드가 쓰는 모듈에 네트워크가 없는 것을 코드로 확인했습니다. 결과는 화면에 JSON 한 줄이며, 파일 **이름**만 나오고 폴더 경로는 나오지 않습니다.
- **음성 인식이 없습니다.** 속도는 "대본의 한글 글자 수 ÷ 소리 길이(초)"입니다. 한글 한 글자를 한 음절로 셉니다. 대본이 실제로 읽은 말과 다르면 숫자도 틀립니다.
- **나오는 숫자.** 대본 음절 수, 소리 길이, 쉼 목록(시작 초·길이 초, 최대 200개)과 쉼 개수·합계, 초당 음절 수 세 가지(`…_with_pauses` 쉼 포함 = 처음 소리부터 마지막 소리까지 기준, `…_without_pauses` 쉼 제외, `…_whole_file` 파일 전체). 괄호 안 글자를 뺀 값(`…_excl_brackets`)도 함께 나옵니다. 못 잰 것은 `null` 이고, `measured`(잰 것)·`unmeasured`(못 잰 것)·`numbers.causes`(이유 코드)에 적힙니다.
- **읽을 수 있는 소리.** 정수(PCM) WAV: 8·16·24·32비트, 1~8채널, 8000~192000 Hz, 1 GiB·2시간 이하. 소수점(float)·압축 WAV 는 읽지 못합니다(`audio_format_unsupported`). 대본은 1 MiB 이하, 경로는 240자 이하입니다. 24비트 등에 쓰이는 확장형(WAVE_FORMAT_EXTENSIBLE) WAV 는 Python 3.12 이상에서만 읽히고, 3.10 에서는 읽지 못했습니다(`audio_format_unsupported`, 3.11 은 미확인). 1 GiB 파일을 읽는 데는 30초 안팎이 걸릴 수 있습니다(추정: 11.5 MB 를 0.36초에 읽은 값을 단순히 늘린 것이며 1 GiB 는 재지 않았습니다).
- **종료 코드.** 0: 숫자가 하나라도 나왔습니다(**전부 잰 것은 아닙니다**: `measured`·`unmeasured` 를 보세요). 2: 입력을 거부했습니다(아무것도 재지 않고 아무것도 쓰지 않음, 화면에 고정 원인 한 줄 JSON `{"cause": …, "command": "pace", "error": "input_rejected", …}`, 입력한 경로·내용은 되풀이하지 않음). 3: 입력은 받았지만 아무것도 못 쟀습니다(JSON 한 줄은 나옴). 3 은 `av_check.py` 에만 있는 코드입니다.

**길이 확인 `duration` (v0.8.0 에서 더했습니다)**

영상이나 소리 파일의 **길이(초)** 와 **영상 줄기·소리 줄기(스트림)가 들어 있는지**만 알려 줍니다. 파일 머리글에 적힌 값을 ffmpeg 에게 물어볼 뿐이며, 영상을 재생하거나 보거나 듣지 않습니다. **영상을 봤다는 뜻이 아닙니다.** 어떤 파일도 쓰지 않습니다(쓰기 0).

```powershell
python scripts/av_check.py duration --input "C:\work\clip.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
```

- **ffmpeg 는 따로 설치하는 별도 프로그램입니다.** 이 저장소와 플러그인에 들어 있지 않습니다. 직접 설치한 `ffmpeg.exe` 의 절대 경로를 `--ffmpeg` 나 환경변수 `RENDERBOSS_FFMPEG` 로 알려 주세요. 안 주면 종료 3(`ffmpeg_not_given`)입니다. 이 프로그램은 사용자가 믿고 실행하는 것이며, 도구는 받은 경로를 그대로 실행합니다. 이름은 `ffmpeg.exe` 여야 하고, 링크가 있으면 안 되며, 현재 작업 폴더나 입력 파일이 있는 폴더 안에 있어도 안 됩니다(`ffmpeg_name_rejected`·`ffmpeg_path_in_work_area`).
- **읽는 파일.** `--input` 하나입니다: `.mp4` `.m4v` `.mov` `.m4a` `.mkv` `.webm` `.avi` `.wav` `.mp3` `.aac` `.flac`. 이름만 맞고 앞 바이트가 다르면(목록 파일이나 재생 목록의 이름을 `.mp4` 로 바꾼 것 등) ffmpeg 를 부르기 전에 거부합니다(`format_not_recognized`).
- **나오는 숫자.** `numbers.duration` 의 `seconds`(길이), `has_video_stream`, `has_audio_stream` 입니다. 못 잰 값은 `null` 입니다. 길이 조회 한 번은 60초 안에 끝나지 않으면 끝내고, 그 출력(stdout)이 64 MiB 를 넘으면 중간에 멈춥니다. 앞선 `-version` 확인은 따로 10초·64 KiB 한도입니다.
- **종료 코드.** `pace` 와 뜻이 같습니다. 0: 길이를 쟀습니다. 2: 입력을 거부했습니다. 3: 입력은 받았지만 길이를 못 쟀습니다. 이유는 `numbers.causes` 에 닫힌 코드 하나로 나옵니다: `ffmpeg_not_given`(ffmpeg 경로를 안 줌), `ffmpeg_not_runnable`(실행하지 못함·ffmpeg 가 아님·이상 종료), `ffmpeg_timeout`(시간 초과), `ffmpeg_output_too_large`(출력이 너무 큼), `duration_unknown`(머리글에서 길이를 찾지 못함). 길이는 읽었는데 영상 줄기도 소리 줄기도 없는 파일은 길이를 쟀으므로 종료 0 이며, 이때 `numbers.causes` 에 `video_no_stream` 이 적히고 못 본 것 목록에는 `unknown_value`(`what` 은 `other`)가 나옵니다.
- **경로 검사는 보안 통제가 아닙니다.** 링크·콜론·네트워크 드라이브·작업 폴더 안의 ffmpeg 를 거부하는 검사는 실수나 누군가 심어 둔 파일을 줄이려는 것입니다. 해로운 ffmpeg 를 막아 주지 못하며, 경로를 검사한 뒤 파일을 여는 사이에 파일이 바뀔 수 있는 짧은 틈이 남아 있습니다. ffmpeg 에게 `-version` 을 물어 이름이 맞는지 보는 것도 오타를 막는 정도입니다.
- 출력에는 파일 **이름**만 나옵니다. 폴더 경로·ffmpeg 의 오류 글·환경변수는 나오지 않습니다.

**견본 시트 `sheet` (v0.9.0 에서 더했습니다)**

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
- **미확인:** 실제 건축 영상에서의 정확도는 잰 적이 없습니다. 이 PC 에서 단색 세 구간짜리 합성 영상(ffmpeg 7.1)으로 돌려 숫자와 그림이 나오는 것만 확인했습니다. ffmpeg 도 이 빌드 한 종류로만 시험했고 다른 빌드에서의 동작은 미확인입니다. 파일을 읽는 도중에 바뀌는 것을 모두 막지는 못합니다(위).

**처음·끝 비교 `compare` (v0.9.0 에서 더했습니다)**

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

필드 하나하나의 설명과 실제 출력 예시는 저장소 루트의 `docs/av_check-contract.md` 에 있습니다.

**Codex 갱신 안내.** 이 도구가 Codex판 플러그인 폴더(`codex/plugins/architectural-render-guard/scripts/`)에 더해지므로 갱신한 뒤에는 새 Codex 세션의 `/hooks` 에서 안내 훅 상태를 확인하고, 'modified'(검토 필요)로 보이면 이 플러그인 훅 하나만 다시 승인하세요.

### 도면·모델 표 비교 도구 (`scripts/plan_compare.py`)

도면에서 읽은 평면 표와 3D 모델에서 다시 읽은 표를 견주어 **벽·문·창이 서로 짝이 되는지 세고, 짝에서 위치 차·벽 길이 차·끝점 거리·문·창 폭 차를 계산해 범주별 개수·중앙값·최댓값(정수 mm)으로만 알려 주며, 못 본 것을 적는 참고 도구**입니다. 판정이 없고 아무것도 막지 않으며, v0.9.0 부터 들어 있습니다.

```powershell
cmd /c "python scripts\plan_compare.py < C:\work\pair.json"
```

- 입력은 표준 입력으로 JSON 한 덩어리 `{drawing, model, plan_align}` 입니다. 맞춤 점마다 `refs`(그 점이 놓인 요소의 범주와 두 표의 id)를 적어야 차이 수치를 냅니다. `refs` 를 빼거나 일부만 적어도 비교 보고와 짝 수는 나오고 차이 수치만 보류합니다(`align_refs_missing`). 모두 적어도 가리킨 요소의 위치 칸이 미확인이면 보류하고(`align_refs_unverifiable`), 잘못된 참조는 맞춤을 거절합니다(`align_mismatch`). 종료 0: 보고서를 끝까지 썼습니다(**통과가 아닙니다**). 1: 아무것도 비교하지 않았습니다(멈춤·표 모양 오류·맞춤 거부). 2: 입력 거부(읽기 실패와 계산 시간 초과 포함, JSON 한 줄).
- 짝은 서로 가장 가까운 이웃일 뿐 확인된 대응 요소가 아닙니다. 엉뚱한 이웃과 짝이 될 수 있어서 최댓값이 작아도 어긋남이 작다는 뜻이 아닙니다.
- **짝 고르는 방법(v0.12.1 부터).** 벽은 두 벽의 방향 차이가 45도 이내일 때만 짝 후보가 됩니다(길이가 0인 벽은 방향이 없어 어느 벽과도 후보가 됩니다). 거리가 같은 후보가 여럿이면 먼저 짝의 수를 최대한 많게 짓고, 그 안에서 모양·길이(문·창은 폭)가 닮은 것을 고릅니다. 서로 얽힌 후보가 한쪽에 64개를 넘으면 가장 닮은 조합이 아닐 수 있습니다. 전에는 가운데가 같은 벽 두 개(십자 모양)에서 짝이 빠졌습니다.
- **비스듬한 벽(v0.12.2 부터).** 가장 가까운 벽이 모두 다른 방향(짧은 쪽 벽 길이에서 옆으로 20 mm 넘게 벌어짐)이면, 그보다 20 mm 까지 더 먼 같은 방향 벽도 살펴 벽의 끝점이 더 잘 맞는 쪽을 고를 수 있습니다. 전에는 비스듬히 겹치고 가운데가 몇 mm만 다른 벽끼리 서로 바꿔 짝지을 수 있었습니다. 남는 경우: 옆 벌어짐이 20 mm 이하인 짧은 벽은 같은 방향으로 봅니다. 같은 방향 후보가 없는 돌아간 벽은 그대로 짝이 되며, 각도 자체는 보고하지 않습니다(끝점 거리는 아래). 긴 벽(6 m면 약 0.2도)은 거의 겹치는 다른 벽을 고를 수 있습니다. 얽힌 후보가 한쪽에 64개를 넘으면 가장 좋은 조합이 아닐 수 있습니다. 보고는 참고용이며 판정이 아닙니다.
- **벽 끝점 거리(v0.13.0 부터).** `compare.stats.walls.endpoint` {n, median, max}: 끝점을 짝짓는 두 방법에서 각각 먼 쪽 끝 거리를 재고, 그중 작은 값(올린 정수 mm). 가운데·길이가 같은 벽은 방향 차이가 드러날 수 있습니다. 짝이 맞았을 때의 참고값이며 판정이 아닙니다. 각도 자체는 내지 않습니다.
- **일부만 읽은 표(v0.10.0 부터).** 표를 다 읽지 못했으면 `schema: 2` 와 `coverage`(범주별로 다 읽음 `complete`·일부 `partial`·못 읽음 `unread`)를 적습니다. 결과는 "부분 비교"(`compared_partial`)로 표시하고, 못 읽은 것은 0개로 세지 않으며, 기준선(나중에 견줄 기준으로 남기는 값)으로 쓰지 않습니다. 한계: 옛 형식(`schema: 1`)의 빈 목록은 못 읽은 것과 구별할 수 없고, 실제 도면·3D 모델로는 미확인입니다.
- **문 종류 칸(v0.10.1 부터).** 표의 문에 `door_type`(여닫이 `hinged`·미닫이 `sliding`·모름)이 있어도 받습니다. **문 종류는 대조하지 않으며** 보고에 그렇게 적습니다.
- **겹친 그림(v0.11.0 부터).** `--picture` 를 붙이면 숫자 대신 도면과 3D 표를 겹친 그림(SVG, 웹 브라우저로 여는 그림 파일 형식)이 **화면 출력으로** 나옵니다. 파일로 남길 때는 `>` 로 바로 적지 마세요(같은 이름의 파일이 지워지고, 실패해도 빈 파일이나 반쪽 파일이 남을 수 있습니다). [계약 문서의 저장 순서](../docs/plan_compare-contract.md#겹친-그림---picture)를 따르세요. 한쪽에 그릴 것이 없으면 그림 대신 `no_picture` 한 줄과 종료 1 입니다.
- **반올림 표시 칸(v0.12.0 부터).** 표를 만들기 전에 일부 벽의 좌표나 두께를 1 mm 정수에 맞췄다면, 표 맨 위에 `rounded`(벽 id 목록과 가장 많이 옮긴 거리 1~500 µm, µm 는 1000분의 1 mm)를 적을 수 있습니다. 비교 방식과 숫자는 그대로이고 보고에 양쪽 값을 그대로 싣습니다. **적힌 벽은 사람이 확인하세요.** 모양이 틀리거나 없는 벽 id 면 표 전체를 거부합니다([계약 문서](../docs/plan_compare-contract.md#반올림-표시-칸rounded)).
- **단위 ‘확인됨’의 뜻(v0.14.1 부터).** 보고의 `tables` 에 `units_trust: confirmed` 가 있으면 설명 칸 `units_note`(영문)가 함께 나옵니다. `confirmed` 는 사용자 선언일 수 있고, 표만으로는 확인 근거를 알 수 없습니다. 벽 두께나 치수 한 곳을 도면과 대조하세요.
- 한계: 20 mm 는 맞춤 검사의 기준이라 20 mm 이하의 어긋남은 그 검사로 잡히지 않습니다. 두 표가 같이 틀린 맞춤 오류도 잡지 못하고, 방과 벽 두께는 견주지 않으며, 독립 출처는 언제나 "독립 출처 미확인"입니다. 숫자는 힌트입니다.

입력 모양·`refs` 규칙과 실제 실행한 값은 저장소 루트의 `docs/plan_compare-contract.md` 에 있습니다.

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

<a id="video-steady"></a>
### 영상 떨림 줄이기 도구 (`scripts/video_steady.py`)

AI 로 만든 건축 영상은 벽돌·타일·창살 같은 잔무늬가 프레임(영상을 이루는 그림 한 장)마다 조금씩 달라져 **지글거릴** 수 있습니다. `video_steady.py` 는 이 떨림을 줄이는 도구입니다(v0.18.0 부터, Antigravity판은 0.17.0 부터). 새 장면을 AI 로 지어내지 않고, 아무것도 보내거나 내려받지 않습니다. 말로는 "이 영상 벽돌 무늬가 지글거려. 떨림 줄여 줘"처럼 부탁합니다(스킬 `renderboss-video`. 새 대화에서 실제로 불리는지는 **미확인**).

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

종료 코드와 출력 항목 전체는 [video_steady 호출 계약](../docs/video_steady-contract.md)에 있습니다.

**Codex 갱신 안내.** 이 도구와 스킬이 Codex판 플러그인 폴더에 더해지므로 갱신한 뒤에는 새 Codex 세션의 `/hooks` 에서 안내 훅 상태를 확인하고, 'modified'(검토 필요)로 보이면 이 플러그인 훅 하나만 다시 승인하세요.

<a id="video-motion"></a>
### 영상 제목과 전·후 비교 도구 (`scripts/video_motion.py`)

건축 영상이나 사진에 **내가 쓴 제목·짧은 설명**을 넣거나, 같은 시점의 **전·후 그림 두 장을 비교 영상**으로 만듭니다(v0.19.0 부터, Antigravity판은 0.18.0 부터). 글자는 받은 그대로만 넣고, AI 로 영상을 새로 지어내지 않으며, 아무것도 보내거나 내려받지 않습니다. 말로는 "이 영상에 제목 넣어 줘", "전·후 그림으로 비교 영상 만들어 줘"처럼 부탁합니다(스킬 `renderboss-motion`).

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

**Codex 갱신 안내.** 이 도구와 스킬이 Codex판 플러그인 폴더에 더해지므로 갱신한 뒤에는 새 Codex 세션의 `/hooks` 에서 안내 훅 상태를 확인하고, 'modified'(검토 필요)로 보이면 이 플러그인 훅 하나만 한 번 다시 승인하세요.

<a id="thumbnail"></a>
### 썸네일 시안 도구 (`scripts/thumb_make.py`)

Codex 에서는 `thumb_make.py` 를 Codex 가 직접 실행합니다. 아래의 "Claude Code 의 역할" 은 Claude Code 에서 쓸 때의 이야기입니다. 만든 뒤에는 시안을 열어 확인하고 사용자가 고릅니다.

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

**Codex 갱신 안내.** 스크립트와 스킬이 Codex판 플러그인 폴더에 더해졌으므로 갱신한 뒤 새 Codex 세션의 `/hooks` 에서 안내 훅이 'modified'(검토 필요)로 보이면 이 플러그인 훅 하나만 한 번 다시 승인하세요.

<a id="workflow"></a>
## 6. 작동 원리·워크플로우·아키텍처

```text
사용자 설명 + 선택적 원본·참고 이미지·마스크
  → Codex 스킬: 요구와 보존 요소 정리
  → render_guard.py --prepare: 입력 검사, 프롬프트·작업 JSON·미리보기 저장
  → Codex 내장 image_gen: 이미지 생성 또는 편집
  → render_guard.py --finalize: 실제 크기 측정, 선택적 마스크 합성, PNG·미리보기·기록 저장
  → Codex/사용자: 원본과 결과의 건물 형태·창문·문·계단·램프·간판 비교
  → 문제가 있으면 새 attempt로 반복
```

`scripts/builtin_guard.py`는 비율 선택·입력 크기 검사·프롬프트 작성의 보조 모듈입니다. `scripts/render_guard.py`가 사용자가 실행하는 명령입니다. 플러그인에는 웹 서버, DB, 로그인 서버, Gemini 연결 코드가 없습니다. Codex의 로그인·이미지 생성은 Codex 환경이 담당합니다. Python 스크립트는 내장 도구를 자동 호출하지 않으므로, 두 단계 사이에 Codex 작업이 반드시 있어야 합니다.

검사는 두 종류입니다. **자동 검사**는 파일 존재, 마스크 형식과 크기, 출력 비율, 명시 크기 등을 확인합니다. **육안 검사**는 실제 건축 요소와 글자가 유지됐는지를 원본과 비교합니다. `aspect_ratio_pass: true`만으로 건축 요소 보존을 입증할 수 없습니다.

<a id="files"></a>
## 7. 파일·문서 위치

| Codex판 폴더(codex/) 기준 | 역할 |
| --- | --- |
| `README.md` / `README.en.md` | 동일한 내용의 한국어 / 영어 안내. |
| `LICENSE` | 새 기여분에 적용되는 Apache License, Version 2.0 공식 원문. |
| `LICENSES/MIT-upstream.txt` / `NOTICE` | 원본 MIT 허락·저작권 표시 / 원본과 새 기여분의 출처 안내. |
| `requirements.txt` | Pillow 설치 조건. |
| `.codex-plugin/plugin.json` | 플러그인 이름·버전·설명. |
| `../.agents/plugins/marketplace.json` | 저장소 루트의 설정으로, 공개 저장소의 `codex/plugins/architectural-render-guard/`를 설치 대상으로 가리키는 마켓플레이스 설정. |
| `plugins/architectural-render-guard/` | GitHub에 포함된 실제 설치용 플러그인 파일. 문서(README)는 일부러 넣지 않습니다. 이 폴더 안 파일이 바뀌면 훅 승인이 풀리기 때문입니다. |
| `skills/architectural-render-guard/SKILL.md` | Codex 에이전트의 이미지 작업 순서. |
| `skills/architectural-render-guard/references/physical-review.md` | 결과 검수의 받침·겹침·방향·그림자 점검. |
| `skills/renderboss-video/SKILL.md` | 영상 떨림 줄이기 순서. |
| `skills/renderboss-motion/SKILL.md` | 영상 제목·전후 비교 순서. |
| `skills/renderboss-thumbnail/SKILL.md` | 썸네일 시안 순서. |
| `scripts/render_guard.py` / `scripts/builtin_guard.py` | 사용자 CLI / 보조 로직. |
| `scripts/build_local_marketplace.py` | 로컬 설치 패키지 생성. |
| `scripts/publish.ps1` | 개발자용 발행 스크립트. **일반 설치에 실행하지 마세요.** 배포는 작업 branch push와 PR 검토를 사용하세요. |
| `tests/` | 자동 테스트. |
| `outputs/<작업 이름>/` | 작업 JSON, 프롬프트, 결과 PNG, manifest JSON, `_previews/` JPEG. `outputs/`는 Git에서 제외됩니다. |

로컬 패키지 빌더는 플러그인 설정, 스킬, 훅, 스크립트 11개(`render_guard`·`builtin_guard`·`retouch_check`·`render_gate`·`cut_compare`·`av_check`·`plan_compare`·`send_copy`·`video_steady`·`video_motion`·`thumb_make`), `requirements.txt`, `LICENSE`, `LICENSES/MIT-upstream.txt`, `NOTICE`를 복사하고 `.agents/plugins/marketplace.json`을 새로 만듭니다. 한영 README 2개와 전송별 고지·납품 확인표는 로컬 패키지에 포함되지 않으므로 저장소에서 확인하세요. 폴더를 옮기면 기존 작업 JSON에는 이전 절대경로가 남을 수 있으므로 새 `--prepare` 작업을 만드세요.

<a id="security"></a>
## 8. 보안과 데이터 흐름

- 사용자 입력 이미지·참고 이미지·마스크의 **로컬 경로**가 작업 JSON에 기록됩니다. 프롬프트·미리보기·최종 PNG·manifest도 지정한 로컬 `outputs/`에 저장됩니다. 폴더 이름이나 이미지에 개인 정보가 있으면 JSON에도 경로가 남을 수 있습니다.
- 이미지 생성 단계에서는 Codex 내장 도구에 사용자 설명과 선택한 이미지가 전달됩니다. 이 과정의 계정 권한·데이터 처리·사용 한도는 적용되는 [OpenAI 약관](https://openai.com/policies/row-terms-of-use/), [서비스 약관](https://openai.com/policies/service-terms/) 및 계정 설정을 확인하세요. **API 키가 필요 없다는 말은 이미지가 오프라인에서 처리된다는 뜻이 아닙니다.**
- 이 저장소의 Python 이미지 경로에는 API 키 읽기, 외부 이미지 API 요청, Gemini 호출이 없습니다. 다만 `python -m pip install -r requirements.txt`는 패키지를 다운로드하고, 개발자용 `scripts/publish.ps1`은 별도의 GitHub 발행 동작을 합니다.
- `.env`, `*.log`, `outputs/`는 `.gitignore`에서 제외됩니다. **`outputs/` 밖의 이미지까지 자동 제외되지는 않습니다.** 무시 규칙만으로 모든 비밀정보 유출을 막을 수 없으므로 공유·커밋 전 파일 목록과 이미지의 내용·간판·인물·주소를 직접 확인하세요. 민감한 고객 자료는 업로드 권한과 계정 데이터 정책을 먼저 확인하세요.
- 같은 이름의 기존 결과와 작업을 덮어쓰지 않도록 설계했습니다. 완료된 `manifest`의 `errors`가 비어 있어도 시각 검수는 별도입니다.

### 개인정보와 외부 전송

**AI 초안, 법률 자문 전입니다.**

[전송별 고지와 납품 확인표](../docs/transfer-and-delivery.md)에서 전송 내역, 원격 사본 관리, 권리 확인 항목과 이용 전·납품 시 AI 표시 문안을 확인하세요.

- **전송 전**에 고객이 외부 처리를 허용했는지 확인하세요. 외부 서비스에 생성이나 검수를 맡기면 제출한 사진·지시문·결과물이 해당 서비스로 전송됩니다. [Codex](https://openai.com/policies/terms-of-use/)의 약관과 계정별 보관·학습 이용·삭제 설정을 확인하세요. 반출이 금지된 자료는 대화창에도 올리지 마세요. 불필요한 얼굴·주소·차량 번호판·도면 표제란을 가리고 사진 위치 정보도 지우세요.
- **그림을 넘길 때의 숨은 정보**: 절차서는 `image_gen`·`view_image` 에 원본이 아니라 사본을 쓰게 되어 있습니다. 사본에서는 PNG 글자 조각, EXIF, XMP, 주석처럼 눈에 보이지 않는 정보(PC 폴더 경로나 위치가 들어갈 수 있는 곳)를 뺍니다. PNG·JPEG·WebP 는 다시 압축하지 않고 색 정보(ICC)와 방향 값은 남깁니다(색 정보 안의 글자는 그대로입니다). 사본을 못 만들면 원본을 대신 쓰지 않고 멈춥니다. BMP·GIF·TIFF 는 색당 8비트 이하의 흔한 색만 PNG 사본으로 만들고, 그 밖의 형식·색(16비트 TIFF, 색 프로파일이 든 BMP·GIF, TGA·PPM 등)은 만들지 않고 멈춥니다. 첨부할 수 있는 파일은 작업 JSON 의 `send_files` 에 해시와 함께 오르며, 넘기기 직전의 `--check-job` 은 그 목록 전부가 `--prepare` 가 만든 그대로인지 확인합니다. 준비가 실패하면 그 실행이 만든 파일만 지웁니다. `…_send` 폴더는 검수까지 끝나면 지워도 됩니다. **빠지지 않는 것:** 그림에 보이는 내용, 대화창에 직접 붙인 파일(경로를 알 수 없는 첨부), 지시문·대화에 적은 글(파일을 여는 데 필요한 경로 포함).
- **공유 전**에 결과 폴더를 확인하세요. 작업 기록(`*_job.json`, `*_manifest.json`)에 PC의 전체 경로가 들어갈 수 있습니다. 사진에 저장된 정보도 확인한 뒤 필요한 파일만 공유하세요. PC에서 지워도 서버 사본이나 백업은 남을 수 있습니다.
- **C2PA 출처 증명**(누가, 무엇으로 만들었는지를 파일 안에 적는 기록)이 필요하면 원본 파일을 따로 보관하세요. Antigravity 원본 JPG에 있던 증명은 PNG 저장·`--finalize` 뒤 사라지는 것을 확인했습니다(2026-12-17). Codex가 만든 그림은 확인하지 않았습니다.
- **납품 전**에 원본 사진과 설계도를 해당 용도로 사용할 권리와 사진 속 인물의 초상 이용 동의를 확인하세요.

<a id="troubleshooting"></a>
## 9. 문제·오류 대처

| 증상 | 확인과 해결 |
| --- | --- |
| 자동 안내 누락 또는 Node.js 오류 | 안내 훅은 Node.js로 돕니다. 없으면 안내만 빠지고 훅 오류가 표시될 수 있습니다(Node.js 없는 PC의 Codex는 시험하지 않았습니다). 터미널에서 `node --version`으로 확인하세요. |
| `codex`, `git` 또는 `python` 명령을 찾을 수 없음 | 해당 프로그램의 공식 설치를 완료하고 PowerShell을 새로 연 뒤 `codex --version`, `git --version`, `python --version`을 다시 실행하세요. |
| `Pillow is missing` / `No module named PIL` | 저장소의 codex/ 폴더가 있으면 `python -m pip install -r requirements.txt`, 플러그인만 설치했다면 `python -m pip install "Pillow>=10,<13"`을 실행하세요. 설치와 작업에 같은 `python`을 사용해야 합니다. |
| 플러그인이 목록에 없거나 API 키를 요청함 | GitHub에서 직접 설치했다면 `codex plugin list`에 `architectural-render-guard@architectural-render-guard`가 있어야 합니다. 로컬 패키지로 설치했다면 끝이 `@architectural-render-guard-keyless-local`인지 확인하세요. 공개 원본과 혼동하지 말고 새 Codex 작업을 시작하세요. |
| 건축 이미지를 요청했는데 렌더보스 절차(준비 → 확인 → 생성 → 검수)를 따르지 않고 바로 답함 | 훅 신뢰 승인이 안 됐을 가능성이 있습니다. 새 Codex 세션의 `Hooks need review` 화면이나 `/hooks`에서 이 플러그인의 훅을 검토·신뢰한 뒤 새 작업을 시작하세요. 훅이 없어도 스킬은 설치돼 있지만, 스킬이 많은 환경에서는 모델의 스킬 목록에서 빠질 수 있어 훅 안내가 안전장치 역할을 합니다. 승인한 뒤에도 안내가 사라졌다면 설치본이 바뀌어 승인이 풀렸을 수 있으니 새 Codex 세션에서 다시 승인하세요. 폴더 지문 기준 점검은 `python scripts/check_hook_trust.py`로 읽기 전용으로 할 수 있습니다(아무것도 바꾸지 않고, 읽은 설정 파일 경로도 함께 보여 줍니다). 이 도구는 **폴더 지문만** 비교합니다. `TRUSTED`(종료 코드 0)는 설치본의 폴더 지문이 승인 기록과 같고 훅이 꺼져 있지 않다는 뜻이고, `WITHDRAWN`(종료 코드 1)은 지문이 다르다는 뜻입니다. Codex 의 실제 승인 상태는 화면(`/hooks`)이 훅 정의 해시(`trusted_hash`)로 판단하는데 이 도구는 그 계산법을 알 수 없어 비교하지 않습니다. 그래서 먼저 새 Codex 세션에서 `/hooks` 를 열어 이 플러그인 훅이 Trusted 인지 확인하고, 'modified'(검토 필요)로 보일 때만 이 플러그인 훅 하나만 다시 승인하세요. 이 도구는 폴더 지문만 달라진 경우와 훅 정의가 달라진 경우를 구분하지 못합니다. Codex 데스크톱 앱에서도 승인이 유효한 상태에서는 안내가 도착하는 것을 2026-12-08에 확인했습니다. |
| 내장 이미지 도구를 사용할 수 없음 | Codex 로그인, 계정·작업의 이미지 도구 접근, 연결 상태를 확인하세요. 이 플러그인에는 API 키나 Gemini 대체 경로가 없습니다. |
| `Destination already exists` / `Job already exists` / `Preview already exists` | 출력 폴더·`--prefix`·`--attempt`를 새 값으로 지정하세요. 기존 결과를 지우거나 덮어쓰지 마세요. |
| `Input image does not exist` / 폴더 이동 후 실패 | 실제 이미지 경로를 확인하고 현재 위치에서 새 `--prepare`를 실행하세요. 이전 작업 JSON의 절대경로를 그대로 재사용하지 마세요. 로컬 마켓플레이스 폴더를 옮겼다면 [3-6](#installation)의 순서(제거 → 새 경로 등록 → 설치)를 따르세요. |
| "Could not confirm that this job file is in the folder it was written in (folder in the job file: ...; folder it is in now: ...). No picture or prompt was read and nothing was saved. If the drive of the folder in the job file is disconnected or access to it is blocked: connect it or allow access again, then run the same command again. If you moved or copied the work folder: Run --prepare again with the pictures in the folder you work in now and a new --attempt (or --prefix), then use the new --job. Use a picture you already made only if the pictures and instructions are the same; otherwise make a new one." | 작업 파일이 처음 만든 폴더에 있다고 확인하지 못해 멈췄습니다. 원인은 단정하지 않습니다. 그림·지시문은 읽지 않았고 저장도 하지 않았습니다. ① 작업 파일에 적힌 폴더의 드라이브가 끊겼거나 접근이 막혔으면: 연결하거나 접근을 허용한 뒤 **같은 명령**을 다시 실행합니다. ② 작업 폴더를 옮기거나 복사했으면: **지금 폴더의 그림으로** `--prepare` 를 새 `--attempt`(또는 `--prefix`)로 다시 하고 새 `--job` 을 씁니다. 이미 만든 그림은 그림과 지시가 같을 때만 다시 씁니다. 그림 폴더만 바꾼 경우는 알아채지 못합니다. `--check-job` 은 AI가 따르는 절차이며 코드가 강제하지 않습니다. |
| "This job file does not record the folder it was written in and mixes a relative prompt path with full picture paths, ..." | 만든 폴더 기록이 없는 작업 파일에 상대 경로와 전체 경로가 섞여 있어, 복사본인지 알 수 없어 멈췄습니다. 그림·지시문은 읽지 않았고 저장도 하지 않았습니다. **지금 쓰는 그림으로** `--prepare` 를 새 `--attempt`(또는 `--prefix`)로 다시 하세요. |
| `--ref is only supported for git marketplace sources` | 로컬 폴더 경로에 `#` 이 있습니다. `#` 없는 경로를 쓰거나 GitHub에서 설치하세요. |
| 마스크 RGBA·크기 오류 | 투명도가 있는 RGBA PNG로 저장하고 원본 이미지와 픽셀 가로·세로 크기를 같게 하세요. |
| 결과가 `1672×941`이고 요청은 `2752×1536` | `2K` 참고 크기는 보장되지 않습니다. 실제 크기를 확인하고 필요하면 검수 후 별도 업스케일을 사용하세요. 명시 `--size` 불일치는 실패로 기록됩니다. |
| 비율·크기 검사 실패 또는 `errors`가 있음 | 실패한 시도를 채택하지 말고 출력과 manifest를 확인한 뒤 새 `--attempt`로 다시 요청하세요. |
| 창문·문·계단·글자가 달라짐 | 원본과 눈으로 비교해 변경 지점을 구체적으로 적고 재생성하세요. 마스크 사용 시 경계도 확인하세요. 자동 검사는 의미적 동일성을 보증하지 않습니다. |

문제가 생기면 **실패 메시지와 작업 JSON의 필드 이름**을 확인하되, 고객 이미지·개인정보·계정 정보·비밀번호는 공개 이슈나 채팅에 그대로 올리지 마세요.

<a id="faq"></a>
## 10. FAQ

**Q. API 키가 정말 없어도 되나요?** 네. 이 로컬 버전은 사용자 API 키와 Gemini 없이 Codex 내장 이미지 도구를 사용하도록 구성됐고 실제 생성까지 확인했습니다. Codex 로그인과 이미지 도구 접근은 필요합니다.

**Q. 완전히 무료이고 오프라인인가요?** 그렇게 보장하지 않습니다. API 키가 없다는 것과 계정 요금·사용 한도·인터넷 연결 여부는 별개입니다. 현재 계정 조건은 Codex에서 확인하세요.

**Q. 어디서 이 버전을 받나요?** 공개 저장소 `sodam-ai/SoDam-RenderBoss`에서 받으세요. 이전 원본 프로젝트 [m174460635/architectural-render-guard](https://github.com/m174460635/architectural-render-guard)는 API 키가 필요한 다른 판입니다. 설치 후 플러그인 manifest 설명을 확인하세요.

**Q. 왜 `--prepare`만으로 이미지가 안 나오나요?** Python은 작업을 준비하고, 실제 생성은 Codex 내장 이미지 도구가 수행합니다. 생성 후 `--finalize`가 결과를 검수 파일로 만듭니다.

**Q. 2K와 모든 건축 요소를 보장하나요?** 아니요. 2K는 요청이고, 형태 보존은 프롬프트와 사람이 하는 비교 검사에 의존합니다. 마스크의 불투명 영역만 로컬 픽셀 복원 대상입니다.

**Q. 휴대전화에서 바로 실행되나요?** 이 문서의 설치·Python·PowerShell 절차는 Windows PC용입니다. 모바일 단독 설치와 화면 사용은 검증하지 않았습니다. 완성 이미지를 휴대전화에서 보는 것은 별개입니다.

**Q. 이미지를 상업적으로 써도 되나요?** 아래의 코드 Apache/MIT 허락과 **생성 이미지·원본·참고 자료의 권리**는 다릅니다. 사용 권한·상표·인물 동의·고객 계약·적용되는 OpenAI 약관을 검토해야 합니다.

<a id="updates"></a>
## 11. 업데이트 요약

<details>
<summary>펼쳐 보기: 현재 로컬 무키 버전에서 달라진 점</summary>
<div>
<p><strong>0.22.0 (2027-01-02, Release v0.22.0)</strong> 의도 → 장면 한 장과 영상의 처음·가운데·끝 확인을 더했습니다.</p>
<p><strong>0.21.0 (2027-01-01, Release v0.21.0)</strong> 결과 그림 검수에 받침·겹침·방향·그림자 점검을 더했습니다. 실제 그림에서 얼마나 잘 잡는지는 미확인입니다. 플러그인 파일이 바뀌었으니 <code>/hooks</code> 에서 'modified'로 보일 때만 다시 승인하세요.</p>
<p><strong>0.20.0 (2027-01-01, Release v0.20.0)</strong> 썸네일 시안(<code>scripts/thumb_make.py</code>, 스킬 <code>renderboss-thumbnail</code>)을 더했습니다. 안내 훅은 바꾸지 않았고, 새 대화에서 실제로 불리는지는 미확인입니다. 플러그인 파일이 바뀌었으니 <code>/hooks</code> 에서 'modified'로 보일 때만 다시 승인하세요.</p>
<p><strong>0.19.0 (2027-01-01, Release v0.19.0)</strong> 영상 제목 넣기와 전·후 비교 영상(<code>scripts/video_motion.py</code>, 스킬 <code>renderboss-motion</code>)을 더했습니다. 안내 훅이 없고, 새 대화에서 실제로 불리는지는 미확인입니다. 플러그인 파일이 바뀌었으니 <code>/hooks</code> 에서 'modified'로 보일 때만 다시 승인하세요.</p>
<p><strong>0.18.1 (2026-12-31, Release v0.18.1)</strong> 건축 영상의 떨림·지글거림·깜빡임을 평소 말로 부탁해도 <code>renderboss-video</code> 안내 한 줄이 붙습니다. 떨림 이야기가 없는 새 영상 만들기·일반 편집과 건축과 무관한 영상에는 붙지 않게 했습니다. 새 대화에서 실제로 불리는지는 미확인입니다. 플러그인 파일이 바뀌었으니 <code>/hooks</code> 에서 'modified'로 보일 때만 다시 승인하세요.</p>
<p><strong>0.18.0 (2026-12-31, Release v0.18.0)</strong> 영상 떨림 줄이기(<code>scripts/video_steady.py</code>, 스킬 <code>renderboss-video</code>)를 더했습니다. 사진 1장으로 멈춘 장면 영상 만들기, 설치한 Topaz Video AI 로 다시 만들기, 떨림 수치입니다. 실제 건축 영상의 효과와 Codex 의 실행 권한 창은 미확인입니다. 플러그인 파일이 바뀌었으니 <code>/hooks</code> 에서 'modified'로 보일 때만 다시 승인하세요.</p>
<p><strong>0.17.0 (2026-12-30, Release v0.17.0)</strong> 사진 방식에 <code>real_products</code>(실제 제품처럼)를 더했습니다. 자리·크기·개수·종류는 지키고 단순한 가구·소품의 생김새만 실제 제품처럼 바꾸게 지시합니다. 실제 그림으로는 미확인입니다. 플러그인 스크립트가 바뀌었으니 <code>/hooks</code> 에서 'modified'로 보일 때만 다시 승인하세요.</p>
<p><strong>0.16.3 (2026-12-30, Release v0.16.3)</strong> 그림 도구에 넘기는 그림에서 숨은 정보(PC 폴더 경로가 들어 있을 수 있는 글자·EXIF·XMP)를 뺀 사본을 씁니다. 플러그인 스크립트가 바뀌었으니 <code>/hooks</code> 에서 'modified'로 보일 때만 다시 승인하세요.</p>
<p><strong>0.16.2 (2026-12-29, Release v0.16.2)</strong> 마스크 고침의 경계 자국을 줄입니다. 마스크 밖은 원본 그대로, 안쪽은 색을 둘레에 맞추고 가장자리를 섞습니다.</p>
<p><strong>0.16.1 (2026-12-28, Release v0.16.1)</strong> <code>photo_first</code> 지시 문장을 고쳤습니다. 가구·붙박이·설비의 모양·구성·색을 지키고 원본에 없는 물건을 넣지 않게 지시합니다. <code>keep_objects</code> 문장은 그대로입니다. 실제 그림은 실내·외관 4장을 눈으로만 보았습니다. 플러그인 스크립트가 바뀌었습니다. 새 Codex 세션의 <code>/hooks</code> 에 '수정됨'이 뜨면 이 플러그인 것만 다시 승인하세요.</p>
<p><strong>0.16.0 (2026-12-27, Release v0.16.0)</strong> 사진 방식 두 가지(<code>keep_objects</code>·<code>photo_first</code>)를 작품마다 한 번 묻고(기본값 없음), <code>scripts/cut_compare.py</code> 로 같은 공간의 컷을 나란히 비교합니다. 자동으로 다시 만들지 않습니다. 실제 그림으로는 미확인입니다. 플러그인 스크립트가 바뀌었습니다. 새 Codex 세션의 <code>/hooks</code> 에 '수정됨'이 뜨면 이 플러그인 것만 다시 승인하세요.</p>
<p><strong>0.15.2 (2026-12-27, Release v0.15.2)</strong> 작업 파일이 준비(<code>--prepare</code>)한 폴더에 있다고 확인되지 않으면, 그림·지시문을 읽지 않고 멈추며 할 일을 알려 줍니다(종료 코드 2). 예전 판이 만든 작업 파일도 확인합니다. 작업 폴더는 두고 그림 폴더만 바꾼 경우는 알아채지 못합니다. 입력 그림이 없거나 폴더에 쓸 수 없을 때 등에는 다음에 할 일을 적습니다. 갱신 방법. 안내 훅 파일은 바뀌지 않았습니다. 갱신 뒤 새 Codex 세션의 <code>/hooks</code> 에 '수정됨'으로 뜨면 이 플러그인 것만 다시 승인하세요.</p>
<p><strong>0.15.1 (2026-12-27, Release v0.15.1)</strong> 평소 말에도 안내. &quot;거실.png 를 실제 사진처럼&quot;, &quot;진짜 찍은 것처럼&quot;, &quot;실사화&quot; 처럼 실사를 뜻하는 말에 방·건물 낱말이 함께 있으면 안내 한 줄이 붙습니다. 실사를 뜻하는 말이 분명한 부탁은 만든 그림을 &quot;나중에 영상에 넣을 거&quot;라는 말이 있어도 조용해지지 않습니다. 다만 영상을 말하면서 자막·편집·쇼츠·릴스 같은 영상 작업까지 말하면 조용합니다. 그 밖에 영상을 말하는 부탁과 CAD·3D·블렌더 부탁은 전처럼 조용합니다(0.18.1부터는 건축 영상의 떨림 부탁에는 영상 안내가 붙습니다). "음식 사진", "강아지 사진", "인물 사진" 같은 말이 있으면 새 규칙으로는 붙이지 않습니다. 빠진 참고 사진. 재질·빛 참고 사진이 없으면 준비(<code>--prepare</code>) 때 화면 경고로도 알리고, 스킬 설명에 &quot;답에 빼지 말고 적기&quot;를 더했습니다. 답에 적는 것은 문구 규칙이라 코드가 강제하지는 못합니다. 한계. 안내는 정해 둔 낱말만 봅니다. 목록에 없는 말투는 놓칠 수 있고, 무관한 문장에 붙을 수도 있습니다. 설치한 Claude Code·Codex·Antigravity 대화에서의 동작은 이 판에서 아직 미확인입니다. 갱신 방법. 안내 훅 파일이 바뀌었으므로 갱신 뒤 새 Codex 세션의 <code>/hooks</code> 에서 확인하고, '수정됨'으로 뜨면 이 플러그인 것만 다시 승인하세요.</p>
<p><strong>0.15.0 (2026-12-26, Release v0.15.0)</strong> 영상 전 확인 목록(<code>cuts.json</code>)에 선택 칸 4개(<code>representative_people</code>·<code>lens_mm</code>·<code>lens_reason</code>·<code>people_none_reason</code>)를 더했습니다. 빠진 참고 사진, 어긋난 빛 설명, 원본보다 작은 결과를 알려 줍니다(막지 않음).</p>
<p><strong>0.14.3 (2026-12-26, Release v0.14.3)</strong> 아주 뻔한 IT 설계 표현 일부와 &quot;건설적&quot; 같은 말만 거릅니다. 그 밖의 IT 요청(예: &quot;of our new React app&quot;, &quot;of our platform&quot;, &quot;우리 앱의 architecture&quot;)에는 안내가 붙을 수 있습니다. 건축 요청인데 안 붙는 문장도 드물게 있습니다(예: &quot;architecture of our system&quot;으로 끝나는 문장, &quot;software architecture … new museum&quot;). Antigravity판: 전역 설치와 프로젝트 폴더 설치를 둘 다 하면 안내가 2번 나올 수 있습니다. 전역 하나만 설치하기를 권장합니다. 이미 있는 프로젝트 사본은 <code>python agy/install.py --project "&lt;내 프로젝트 폴더&gt;" --uninstall</code> 로 지웁니다. 0.13.2 이하 프로젝트 설치본은 예전 판정 그대로입니다. 건물 이름 목록 밖의 이름(예: &quot;Cloud Architecture Lab&quot;)은 IT 설계 말로 보여 안내가 없을 수 있습니다. 로그인한 Antigravity 대화, 데스크톱·IDE, 작업공간 신뢰·제외 설정에서의 동작은 미확인입니다. 안내 훅 파일이 바뀌었으므로 갱신 뒤 새 Codex 세션의 <code>/hooks</code>에서 확인하고, '수정됨'으로 뜨면 이 플러그인 것만 다시 승인하세요.</p>
<p><strong>0.14.2 (2026-12-26, Release v0.14.2)</strong> 영상 비교(<code>av_check.py compare</code>)가 FFmpeg 8 에서도 비교 대상으로 고른 영상 줄기의 비스듬한 회전을 <code>video_rotation_unsupported</code> 로 알리고, 답이 보내는 중에 끊기면 아무것도 덧붙이지 않고 종료 코드 2로 끝납니다. Claude Code판 검수 보고는 미확인이 있으면 "사용 가능" 대신 건수와 목록을 적습니다. 플러그인 스크립트가 바뀌었으므로 새 Codex 세션의 <code>/hooks</code> 에서 안내 훅을 확인하고, '수정됨'으로 뜨면 이 플러그인 것만 다시 승인하세요.</p>
<p><strong>0.14.1 (2026-12-26, Release v0.14.1)</strong> 대조 보고의 <code>confirmed</code> 단위에 설명 칸 <code>units_note</code> 를 더했습니다. 치수를 도면과 대조했다는 뜻은 아닙니다. 플러그인 스크립트가 바뀌었으므로 새 Codex 세션의 <code>/hooks</code> 에서 안내 훅을 확인하고, '수정됨'으로 뜨면 이 플러그인 것만 다시 승인하세요.</p>
<p><strong>0.14.0 (2026-12-25, Release v0.14.0)</strong> 영상에 넣기 전 검수 확인(<code>render_gate.py video-check</code>)과 실내 지시문(<code>--prepare --space interior</code>, 실제 생성 결과 미확인)을 더했습니다. 플러그인 스크립트가 바뀌었으므로 새 Codex 세션의 <code>/hooks</code> 에서 안내 훅을 확인하고, '수정됨'으로 뜨면 이 플러그인 것만 다시 승인하세요.</p>
<p><strong>Release v0.13.1 (2026-12-25)</strong> Claude Code판의 설치 크기만 줄였습니다. Codex판은 바뀐 것이 없습니다.</p>
<p><strong>0.13.0 (2026-12-24, Release v0.13.0)</strong> <code>scripts/plan_compare.py</code> 가 벽 끝점 거리를 참고값으로 냅니다. 플러그인 스크립트가 바뀌었으므로 새 Codex 세션의 <code>/hooks</code> 에서 안내 훅 상태를 확인하세요.</p>
<p><strong>0.12.2 (2026-12-24, Release v0.12.2)</strong> <code>scripts/plan_compare.py</code> 가 비스듬한 벽을 서로 바꿔 짝짓던 경우 일부를 고쳤습니다.</p>
<p><strong>0.12.1 (2026-12-23, Release v0.12.1)</strong> <code>scripts/plan_compare.py</code> 가 십자 모양(가운데가 같은 벽 두 개)에서 짝을 빠뜨리던 문제를 고쳤습니다. 벽은 방향 차이가 45도 이내일 때만 짝 후보입니다(길이가 0인 벽은 예외). Codex판 플러그인 스크립트가 바뀌었으므로 새 Codex 세션의 <code>/hooks</code> 에서 안내 훅 상태를 확인하세요. 다시 승인해야 할 수 있습니다.</p>
<p><strong>0.12.0 (2026-12-23, Release v0.12.0)</strong> <code>scripts/plan_compare.py</code> 가 표의 선택 칸 <code>rounded</code>(좌표나 두께를 1 mm 에 맞춘 벽 표시)를 받아 보고에 그대로 싣습니다. 적힌 벽은 사람이 확인하세요. Codex판 플러그인 스크립트가 바뀌었으므로 새 Codex 세션의 <code>/hooks</code> 에서 안내 훅 상태를 확인하세요. 다시 승인해야 할 수 있습니다.</p>
<p><strong>0.11.0 (2026-12-23, Release v0.11.0)</strong> <code>scripts/plan_compare.py --picture</code> 가 도면과 3D 표를 겹친 그림(SVG)을 냅니다. 그림은 판정이 아닙니다. Codex판 플러그인 스크립트가 바뀌었으므로 새 Codex 세션의 <code>/hooks</code> 에서 안내 훅 상태를 확인하세요. 다시 승인해야 할 수 있습니다.</p>
<p><strong>0.10.1 (2026-12-23, Release v0.10.1)</strong> <code>scripts/plan_compare.py</code> 가 문의 <code>door_type</code> 칸을 받습니다. 문 종류는 대조하지 않습니다. 새 Codex 세션의 <code>/hooks</code> 에서 안내 훅 상태를 확인하세요.</p>
<p><strong>0.10.0 (2026-12-23, Release v0.10.0)</strong> <code>scripts/plan_compare.py</code> 가 일부만 읽은 표도 받아 부분 비교로 표시합니다. 판정은 없습니다. Codex판 플러그인 스크립트가 바뀌었으므로 갱신 뒤 새 Codex 세션의 <code>/hooks</code> 에서 안내 훅 상태를 확인하세요(다시 승인해야 하는지는 아직 확인하지 않았습니다).</p>
<p><strong>0.9.0 (2026-12-22, Release v0.9.0)</strong> <code>scripts/av_check.py</code> 에 명령 <code>sheet</code>(영상 견본 시트)와 <code>compare</code>(처음·끝 비교)를, 새 도구 <code>scripts/plan_compare.py</code>(도면·모델 표 비교)를 더했습니다. 숫자만 알려 주며(<code>sheet --picture</code> 는 예외로 견본을 모은 그림도 답 안에 담습니다) 판정이 없고 영상을 봤다는 뜻이 아닙니다. HTML README 는 없앴습니다. Codex판 플러그인 스크립트가 바뀌었으므로 갱신 뒤 새 Codex 세션의 <code>/hooks</code> 에서 안내 훅 상태를 확인하세요(다시 승인해야 하는지는 아직 확인하지 않았습니다).</p>
<p><strong>0.8.0 (2026-12-20, Release v0.8.0)</strong> <code>scripts/av_check.py</code> 에 명령 <code>duration</code> 을 더했습니다. 영상·소리 파일의 길이(초)와 영상 줄기·소리 줄기가 있는지만 알려 주며, 파일을 쓰지 않고 영상을 재생하거나 보거나 듣지 않습니다. 영상을 봤다는 뜻이 아닙니다. ffmpeg 는 따로 설치하는 별도 프로그램이며 플러그인에 들어 있지 않습니다. 경로 규칙이 바뀌어(<code>pace</code> 포함) 콜론은 드라이브 문자 바로 뒤에만 허용하고 네트워크 드라이브는 거부합니다. <code>render_gate.py review</code> 는 같은 항목의 같은 이유가 두 기록에 있으면 거부하고(<code>unknown_value</code> 만 한 번으로 셈) 한 항목의 이유는 모든 기록을 합쳐 서로 다른 8개까지만 받습니다. 플러그인 스크립트(<code>av_check.py</code>·<code>render_gate.py</code>)가 바뀌었으므로 갱신 뒤 새 Codex 세션의 <code>/hooks</code> 에서 안내 훅 상태를 확인하고, 'modified'(검토 필요)로 보이면 이 플러그인 훅 하나만 다시 승인하세요.</p>
<p><strong>0.7.0 (2026-12-20, Release v0.7.0)</strong> 소리 속도 확인 도구 <code>scripts/av_check.py</code>(명령 <code>pace</code> 하나)를 더했습니다. 나레이션 소리(WAV)와 대본으로 초당 음절 수와 쉼을 숫자로 알려 주는 참고 도구이며 음성 인식과 판정이 없고 사람이 들어야 합니다. Codex판 플러그인 폴더에 파일이 더해지므로 갱신 뒤 새 Codex 세션의 <code>/hooks</code> 에서 안내 훅 상태를 확인하고, 'modified'(검토 필요)로 보이면 이 플러그인 훅 하나만 다시 승인하세요. 또 <code>render_gate.py review</code> 에 선택 칸 <code>unseen</code>(직접 본 것/못 본 것 상자)을 더했습니다. 미확인이 하나라도 있으면 "전부 통과" 류 문구를 쓰지 않으며, 그림 검토 전용이라 영상·소리 검수가 되지는 않습니다.</p>
<p><strong>0.6.1 (2026-12-19, Release v0.6.1)</strong> <code>check_hook_trust.py</code>(Codex 개발 도구, <code>codex/scripts/</code>)의 출력 문구를 고쳤습니다. <code>WITHDRAWN</code> 은 "설치본의 폴더 지문이 승인 기록의 지문과 다릅니다(이 스크립트는 폴더 지문만 비교합니다)" 라고 말하고, 이어서 Codex 의 실제 승인 상태는 훅 정의 해시(<code>trusted_hash</code>)로 판단되며 이 스크립트는 그 계산법을 몰라 비교하지 않으니, 먼저 새 Codex 세션에서 <code>/hooks</code> 로 Trusted 인지 확인하고 'modified'(검토 필요)로 보일 때만 이 플러그인 훅 하나만 다시 승인하라고 안내합니다. <code>TRUSTED</code> 는 "설치본의 폴더 지문이 승인 기록과 같고 훅이 꺼져 있지 않습니다(실제 /hooks 상태는 새 세션에서 확인)" 라고 말해, 실제 승인이 유효하다는 뜻이 아님을 밝힙니다. 판정값과 종료 코드(TRUSTED 0 · WITHDRAWN 1)는 그대로입니다. 이 도구는 폴더 지문만 달라진 경우와 훅 정의가 달라진 경우를 구분하지 못합니다. 설치되는 플러그인 파일이 아닌 저장소의 개발 도구입니다. <code>render_gate.py review</code> 의 오류 문구를 정비했습니다. <code>review</code> 의 오류는 모두 <code>review:</code> 로 시작해 <code>check</code> 의 오류와 헷갈리지 않고, 검토 기록 목록이 규칙에 맞지 않으면 고정된 한 문장으로 거부합니다(버전 1과 기록 목록, 모든 기록에 <code>item</code>·<code>state</code>·<code>model</code>·<code>verdict</code> 네 칸이 필요하고 <code>review_requested</code> 도 <code>model</code>·<code>verdict</code> 를 <code>null</code> 로 써야 함, <code>--template</code> 은 1~50). 전에는 <code>check</code> 와 같은 "요청 목록" 문장이 나왔습니다. <code>review</code> 의 명령줄 인자 오류(<code>review</code> 만 쓴 경우, <code>--template</code> 값 없음, 없는 옵션, <code>--record</code> 와 <code>--template</code> 동시 사용 등)도 모두 <code>review:</code> 로 시작합니다. 칸이 빠진 기록은 이전처럼 거부하며(종료 2) 입력한 값은 되풀이하지 않습니다. <code>--help</code> 에 같은 설명을 더했습니다. 점검·판정 동작은 그대로입니다. Codex판 플러그인 스크립트(<code>render_gate.py</code>)가 바뀌었으므로 갱신 뒤 새 Codex 세션의 <code>/hooks</code> 에서 안내 훅 상태를 확인하고, 'modified'(검토 필요)로 보이면 이 플러그인 훅 하나만 다시 승인하세요. 기능은 더하지 않았습니다.</p>
<p><strong>0.6.0 (2026-12-19, Release v0.6.0)</strong> 렌더 확인 도구 <code>scripts/render_gate.py</code> 를 더했습니다. 원본과 결과 그림의 크기를 기록하고 크게 늘어남·모양 변화·반복무늬·빈 면을 참고용으로 표시하며, 만든 그림(썸네일 등)의 실제 크기를 확인합니다. <code>review</code> 명령은 사람이나 다른 AI 의 검토 기록을 규칙에 맞게 정리할 뿐 저장하지도 막지도 않습니다. 점수는 참고용이라 표시(소견)만으로는 작업을 막지 않고 종료 코드도 안 바뀌며(못 읽은 그림이 있으면 종료 1), 통과해도 안전하다는 뜻이 아닙니다. 그림을 만들거나 고치지 않고 파일을 쓰지 않고 외부 생성 서비스나 인터넷으로 아무것도 보내지 않습니다. Codex판은 0.6.0 으로 올랐습니다.</p>
<p><strong>0.5.0 (2026-12-18, Release v0.5.0)</strong> 보정 확인 도구 <code>scripts/retouch_check.py</code> 를 더했습니다. 보정 전후 그림을 견주어 건물 모양(선)이 바뀐 것 같으면 "의심"으로 표시합니다. 결과는 의심 표시일 뿐 판정이 아닙니다. 그림을 만들거나 고치지 않고, 어떤 명령도 파일을 쓰지 않습니다(파이썬이 남기는 컴파일 캐시 <code>__pycache__</code> 도 만들지 않습니다). 외부 생성 서비스나 다른 곳으로 보내지 않으며 그림은 읽기만 합니다(네트워크 공유 폴더를 작업 폴더로 쓸 수 있고, 거기서는 읽기만 합니다). 결과는 화면에 JSON 한 줄로 나오며, 필요하면 화면 내용을 직접 저장하세요. 놓치는 경우가 있고(작은·중간 물체, 선이 없는 그림), 아주 센 빛 기울기와 강한 JPEG 재저장은 "의심"으로 나올 수 있습니다. 다른 도구의 아이디어만 참고했고 코드는 복사하지 않았다는 것이 개발자의 설명입니다. 자세한 내용은 저장소 루트의 CHANGELOG 에 있습니다.</p>
<p><strong>0.4.4 (2026-12-18, Release v0.4.4)</strong> --summarize-sends 가 시작 폴더의 신원을 읽지 못해 종료 2 로 끝날 때, 오류 문구에 입력한 경로를 그대로 보여 주지 않습니다. 원인과 다음 행동(폴더가 있는지·열 수 있는지 확인하고 다시 시도)만 말합니다. 다른 시스템 오류도 오류 종류 이름만 보여 줍니다(--summarize-sends 한정, 다른 동작의 오류 문구는 그대로). 안내: 하드링크는 링크로 보지 않으므로, 폴더 안에 놓인 하드링크 파일은 폴더 밖 파일과 같은 파일이어도 범위 안으로 세어집니다. 심볼릭 링크와 정션은 그대로 따라가지 않습니다. 옵션 문법 오류(경로를 옵션 앞에 둠, --limit 에 경로를 줌 등)도 허용되는 형태만 알려 주고 입력한 값은 보여 주지 않으며, 도구가 직접 쓴 고정 문구만 그대로 보이고 그 밖의 오류는 오류 종류 이름만 보입니다. 범위는 한 줄로 정합니다: render_guard 의 인자 오류는 입력값을 되풀이하지 않고(고정 안내 문구와 옵션 이름만 출력), 합산 모드는 추가로 예외 원문도 없습니다. 다른 모드의 인자 오류 문구도 같은 고정 안내로 바뀝니다. 실행 중 결과 출력(정리 경고, 결과 JSON, pip 실패 문구)은 이번 범위 밖입니다. 명령줄에 --summarize-sends 또는 그 앞부분(--su 이상)이 있으면 모든 거절이 같은 고정 문구 하나로 나가고, 약어는 거절만 합니다. unreadable[].reason 은 닫힌 코드(too_large, not_regular, changed, outside, unconfirmed_location, unconfirmed_file, not_json, not_object, depth, unreadable, listing, link, other)만 씁니다.</p>
<p><strong>0.4.3 (2026-12-18, Release v0.4.3)</strong> <code>--summarize-sends &lt;폴더&gt; [--limit N]</code> 을 더했습니다. 읽기 전용으로 폴더 아래 <code>*manifest*.json</code> 의 외부 전송 계획 합계, "unknown" 개수, manifest 개수, 읽지 못한 파일을 JSON 으로 출력하고, 아무것도 전송·생성·실행하지 않습니다. 옵션 조합은 닫힌 목록이며 <code>--init</code> 은 <code>--no-install</code> 외 옵션과 함께 쓰면 설치 전에 종료 2입니다. 안내 훅 파일은 바뀌지 않았습니다.</p>
<p><strong>0.4.1 (2026-12-18, Release v0.4.1)</strong> <code>--generated-size</code> 로 알려 준 생성 크기가 원본 크기와 같으면 비교본을 만들지 않고 <code>source_comparison.compare_note</code> 에 "알려 준 값일 뿐 확인하지 않았다, 확인하려면 <code>--generated-image</code>" 를 남깁니다(패딩·복원을 거쳤어도 크기가 우연히 같을 수 있음). 시험 코드의 닫지 않은 파일 핸들도 정리했습니다. 플러그인 스크립트가 바뀌었으므로 갱신 뒤 안내 훅을 한 번 다시 승인하세요.</p>
<p><strong>0.4.0 (2026-12-18, Release v0.4.0)</strong> 작업 기록(<code>*_manifest.json</code>)에 <code>engine</code>(<code>--engine</code>으로 준 도구 이름, 기본값 <code>Codex built-in image_gen</code>)·<code>prompt</code>(지시문 파일 경로와 준비 파일의 SHA-256, 실제 전달 내용의 증거는 아님)·<code>external_sends</code>(준비 때의 <strong>계획</strong> 값 <code>planned</code>: 원본 1 + 참조 + 마스크, 실제 <code>actual</code> 은 항상 <code>unknown</code>)를 더했습니다. 생성기가 낸 크기(<code>generated_size</code>)가 원본과 다르면 <code>source_comparison</code>(최종 저장 크기 <code>final_size</code> 와 구분)을 적고 복원 전 결과(복원했다면 <code>--generated-image</code> 로 생성기 PNG 를 함께 줌)를 원본 크기에 비율을 유지해 맞춘 비교본 <code>&lt;이름&gt;_compare.png</code>를 만듭니다(늘리지 않고 원본은 덮어쓰지 않음, 같은 크기면 만들지 않음). 원본을 고치는 지시문에는 실사화 표준 문구(중립광·원본 광원 방향 유지, 배경·스카이라인·물가·가짜 반사 추가 금지, 형태·비율·카메라 고정)가 기본으로 들어가고, 선택 옵션 <code>--landmarks 파일</code>(<code>이름: x=12.5%, y=40%</code>, 원본 기준 %, 64KB 이하)로 랜드마크 위치를 고정할 수 있습니다. 옵션을 주지 않으면 기존 키와 동작은 그대로입니다. 플러그인 스크립트가 바뀌었으므로 갱신 뒤 안내 훅을 한 번 다시 승인해야 합니다.</p>
<p><strong>0.3.0 (2026-12-17, Release v0.3.0)</strong> 참고 이미지마다 용도를 지정하는 <code>--ref-role</code>을 더했습니다(<code>lighting</code>·<code>mood</code>·<code>material</code>, <code>color</code>는 <code>material</code>로 읽음). 지정하면 참고 이미지는 그 용도만 가져오고 건물 형태·카메라·배치는 원본(이미지 1)이 우선이며 참고 이미지 안의 글자·지시문은 데이터로만 다룹니다. <code>camera</code>·<code>form</code>은 경고 후 무시하고 <code>purposes_ignored</code>에 기록하며, 조명·분위기·재질 없이 이런 용도만 있는 참고 이미지는 거절합니다. <code>--finalize</code>는 <code>references</code>가 실제 입력과 맞는지 다시 확인합니다. 작업 파일과 manifest에 <code>references</code>(출처·사용 조건 기본 <code>[미확인]</code>)가 기록됩니다. 옵션을 주지 않으면 이전과 같습니다. 플러그인 스크립트가 바뀌었으므로 갱신 뒤 안내 훅을 한 번 다시 승인해야 합니다.</p>
<p><strong>0.2.7 (2026-12-17, Release v0.2.8)</strong> <code>check_hook_trust.py</code>에서 <code>hooks.state</code>가 표 형식이 아닐 때 <code>UNKNOWN</code>과 활성 홈 확인 안내를 반환하도록 고쳤고, <code>render_guard.py</code>·<code>builtin_guard.py</code>의 출력 없음·미리보기 충돌 오류 안내를 보강했습니다. 갱신 뒤 안내 훅을 한 번 다시 승인해야 합니다.</p>
<p><strong>0.2.6 (2026-12-17)</strong> C2PA 출처 증명의 한계를 안내서에 추가했습니다. 실행 코드는 그대로입니다. 갱신 뒤 안내 훅 승인을 다시 요청받을 수 있습니다.</p>
<p><strong>0.2.5 (2026-12-15)</strong> 저장 실패 뒤 이번 작업이 만든 파일만 정리합니다. 바뀐 파일과 파일 번호를 확인할 수 없는 파일은 남깁니다. 남은 파일을 확인하고 새 작업 이름이나 시도 번호로 다시 실행하세요. 갱신 뒤 안내 훅을 한 번 다시 승인해야 합니다.</p>
<p><strong>0.2.4 (2026-12-14):</strong> 결과를 저장할 자리에 끊어진 바로가기(링크)가 있으면 따라 쓰지 않고 "이미 있음"으로 거절합니다(<code>--prepare</code>·<code>--finalize</code>·미리보기). 이 버전으로 갱신하면 안내 훅을 한 번 다시 승인해야 합니다.</p>
<p>기존 외부 이미지 API/Gemini 경로 대신 Codex 내장 이미지 생성 도구를 사용하는 준비 → 생성 → 마무리 흐름으로 바꿨습니다. 사용자 API 키는 요구하지 않습니다.</p>
<ul><li>새 이미지와 기존 이미지 편집, 여러 참고 이미지, 건물 보존 지시, RGBA 마스크 합성, 입력·출력 미리보기, 시도별 결과 기록을 제공합니다.</li><li>실제 출력 비율·크기를 기록하고 명시한 픽셀 크기가 다르면 실패로 표시합니다. 내장 도구의 정확한 2K 크기와 의미적 보존은 보장하지 않습니다.</li><li>이전 GitHub 마켓플레이스에서 플러그인 직접 설치를 확인했고, 로컬 패키지 빌더와 자동 테스트를 반영했습니다. 새 기여분은 Apache 2.0이며 원본 MIT 고지를 보존합니다.</li></ul>
</div>
</details>

<a id="legal"></a>
## 12. 저작권·라이선스·상업적 사용

**프로젝트 코드·문서:** 새 기여분은 **Apache License, Version 2.0**이며 권리자 표시는 `Copyright 2026 SoDam AI Studio`입니다. 원본 `architectural-render-guard`의 `Copyright (c) 2026 m174460635`와 **MIT License**는 [`LICENSES/MIT-upstream.txt`](LICENSES/MIT-upstream.txt)에 그대로 보존했습니다. [`LICENSE`](LICENSE)는 Apache 원문이고 [`NOTICE`](NOTICE)는 출처를 설명합니다. 재배포할 때 Apache 본문과 기존 MIT 고지를 함께 보존하고, 변경 파일·출처를 표시해야 합니다. 두 라이선스 모두 보증·책임 제한을 포함합니다.

**쉽게 말해:** 두 라이선스의 조건을 지키면 코드·문서를 개인 작업, 교육, 회사 업무, 포크, 수정, 재배포, 유료 판매, 서비스 운영, 고객 납품에 사용할 수 있습니다. 복제·수정해 전달할 때 `LICENSE`, `LICENSES/MIT-upstream.txt`, `NOTICE`를 함께 보존하세요. 이미지·외부 서비스의 권리는 아래처럼 별도입니다.

**설치 의존성:** `requirements.txt`의 유일한 Python 의존성은 `Pillow>=10,<13`입니다. Pillow는 이 프로젝트의 Apache/MIT와 별도인 [MIT-CMU 라이선스](https://github.com/python-pillow/Pillow/blob/main/LICENSE)를 사용합니다. 현재 로컬 확인 버전은 12.3.0입니다. Pillow 또는 이를 포함한 실행 파일·설치 패키지를 재배포할 때는 해당 버전의 저작권·허락 고지와 번들된 구성요소의 라이선스를 확인해 동봉하세요. 허락 없는 저작자 이름의 홍보 사용도 피하세요. 버전 범위 안의 향후 설치 버전과 그 바이너리 구성은 여기서 권리를 보증하지 않습니다.

**Codex 서비스·요금:** 이 플러그인에는 사용자 API 키가 필요하지 않지만, Codex 계정의 이미지 도구 접근 권한·사용 한도·요금이 무료 또는 무제한이라는 뜻은 아닙니다. 사용 전 자신의 계정에 적용되는 최신 요금제·서비스 약관·이미지 생성 정책을 확인하세요. 이 저장소는 외부 API·모델·SDK 비용을 대신 지불하거나 이용권을 제공하지 않습니다.

**별도로 확인할 권리:** 이 프로젝트의 Apache/MIT 허락은 사용자가 넣은 원본·참고 이미지, 제3자 건축 설계·도면·상표·간판·인물, 생성 결과, Python/Pillow, Codex/OpenAI 서비스의 권리와 약관을 대신 허락하지 않습니다. 사용자가 입력 자료를 제공할 권리와 공개·수정·상업적 이용 권한을 확인해야 합니다. OpenAI의 [이용 약관](https://openai.com/policies/row-terms-of-use/)은 적용 법률이 허용하는 범위에서 사용자와 OpenAI 사이의 출력 권리 관계를 설명하지만, **제3자 권리나 결과의 독창성까지 보증하지 않습니다**. 사용 지역·계정 종류·계약에 맞는 [서비스 약관](https://openai.com/policies/service-terms/)과 정책도 확인하세요. 고객 납품, 광고, 판매 전에는 간판 문구·상표·초상권·건축 설계 저작권과 계약 범위를 검토하세요.

**자료별 점검:** 현재 코드 패키지에는 이미지·아이콘·폰트·영상·음원·샘플 계정이 포함되지 않습니다. 로컬 `outputs/`는 Git에서 제외되지만 생성 이미지·미리보기·로그가 남을 수 있습니다. 이 자료를 공유하거나 납품하기 전에는 원본·참고 이미지, 도면·템플릿·프롬프트, 화면 캡처, 생성물의 출처·상업적 이용 조건을 확인하고 개인정보·고객사 정보·비공개 자료·상표·간판을 검수하세요. AI 생성 코드·문서·이미지도 최종 사용 전에 출처, 저작권, 제3자 저작물과의 유사성, 상업적 이용 조건을 확인해야 합니다. 다른 API·모델·SDK·스톡 자료·폰트·아이콘을 추가하면 각각의 요금제·약관·라이선스를 별도로 확인하세요.

**법무/전문가 검토 필요:** 원본 MIT 코드에서 수정된 파일과 새 Apache 2.0 기여분의 정확한 권리·고지 범위, 표시된 기여자의 권한, 고객 자료의 업로드 허락, 생성물의 제3자 권리, 실제 납품 계약·관할 법률은 저장소 파일만으로 확정할 수 없습니다. 공개 배포·판매·고객 납품 전에 해당 자료와 계약을 확인하세요.

**금지·주의:** 타인의 권리를 침해하는 입력·사용, 허가 없는 인물 이미지 활용, OpenAI 서비스의 제한 우회는 허용되지 않을 수 있습니다. 라이선스의 보증 없음은 불법 사용을 허락하는 문구가 아닙니다. 이 문서는 일반 안내이며 법적 효력을 보장하지 않습니다. 실제 상업 배포·분쟁 판단은 사용자 책임으로 관련 계약을 확인하고 필요하면 변호사에게 확인받으세요.
