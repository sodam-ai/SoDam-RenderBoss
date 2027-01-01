# 외부 자료 고지 (THIRD_PARTY_NOTICES)

[English](THIRD_PARTY_NOTICES.en.md) · [README](https://github.com/sodam-ai/SoDam-RenderBoss/blob/main/README.md)

**AI 초안, 법률 자문 전.** 2026-12-15에 저장소의 로고와 실행·시험 의존성, ComfyUI 전송 경로를 대조했습니다. 기존 모델·프로그램 표시는 2026-12-09 조사와 12-13 재확인 기록입니다. 서비스별 계약이나 실제 계정 설정은 별도 확인이 필요합니다.

## 1. 한눈에

| 구분 | 내용 |
|---|---|
| 이 저장소에 **들어 있는** 외부 저작물 | 업스트림 `architectural-render-guard` (MIT)에서 이어받은 코드와 문서 |
| 저장소의 이미지 자료 | Antigravity판의 [제품 로고 SVG 1개](https://github.com/sodam-ai/SoDam-RenderBoss/blob/main/agy/plugins/sodam-renderboss/assets/logo.svg). 로고의 권리 귀속은 별도 확인 대상입니다. |
| `plan_compare.py` 의 코드 | SoDam 코드 없음. 표 모양은 계약 `plan_evidence` v1 만 참조하고, 코드와 JSON 읽기는 표준 라이브러리로 이 저장소에서 새로 썼습니다 |
| 포함하지 않는 자료 | 고객·예시 사진, 외부 폰트, 모델 가중치, 데이터셋, 아래 별도 설치 프로그램의 소스 코드 |
| 별도로 설치·내려받는 것 | Python, Pillow, Node.js, Claude Code, Codex CLI, Antigravity, ComfyUI, ComfyUI-GGUF, ffmpeg(선택), Topaz Video AI(선택, 상용), 모델 파일 4종 (3장) |
| 시험 전용 | PyYAML 6.0.3 (`requirements-test.txt`) |
| 이 저장소 자체의 라이선스 | Apache-2.0 (새로 만든 부분) — [`LICENSE`](LICENSE), [`NOTICE`](NOTICE) |

## 2. 이 저장소에 들어 있는 외부 저작물

| 항목 | 내용 |
|---|---|
| 원저작물 | `architectural-render-guard` — https://github.com/m174460635/architectural-render-guard |
| 저작권 | Copyright (c) 2026 m174460635 |
| 라이선스 | MIT License. 원문과 고지는 [`LICENSES/MIT-upstream.txt`](LICENSES/MIT-upstream.txt) 에 그대로 보존되어 있습니다(수정하지 않음). |
| 계보 | 업스트림 → SoDam-RenderBoss-Codex (SoDam AI Studio가 수정) → 이 Claude Code판. 자세한 내용은 [`NOTICE`](NOTICE) 의 "Lineage" |
| 적용 규칙 | 업스트림에서 이어받은 코드·문서는 MIT를 유지합니다. SoDam AI Studio가 새로 만든 부분은 Apache-2.0입니다. 파일 단위로 어느 줄이 어느 쪽인지 나눈 표는 만들지 않았습니다(미확인). 정확히 가르려면 `NOTICE` 와 git 기록을 보세요. |

## 3. 별도로 설치하거나 내려받는 것

아래 항목의 코드는 플러그인 배포본에 포함되지 않습니다. 각 항목에는 해당 배포처의 이용 조건이 적용됩니다.

| 구성요소 | 이 플러그인과의 관계 | 라이선스 표기 | 확인 방법 | 주소 |
|---|---|---|---|---|
| Pillow | `requirements.txt` 에 `Pillow>=10,<13` 으로 명시. 없으면 `--init` 이 사용자 폴더에 `pip` 로 설치 | **MIT-CMU** (12.3.0에서 확인. 다른 버전은 그 버전의 고지를 확인하세요) | 설치본 메타데이터 | https://github.com/python-pillow/Pillow |
| ComfyUI | 따로 실행하는 서버. 기본은 이 PC이며 원격 주소와 `--allow-remote`를 함께 지정하면 이미지와 지시문이 평문 HTTP로 전송될 수 있습니다 | **GPL-3.0** | 서버의 라이선스 원문 | [ComfyUI](https://github.com/Comfy-Org/ComfyUI/blob/master/LICENSE) |
| ComfyUI-GGUF | ComfyUI 확장. 설계도 틀의 `UnetLoaderGGUF` 노드가 이 확장에서 옵니다 | **Apache-2.0** | GitHub 저장소의 라이선스 표시 | https://github.com/city96/ComfyUI-GGUF |
| Codex CLI (`openai/codex`) | 사용자가 고를 수 있는 그림 도구. 새 프로세스로 실행만 합니다 | **Apache-2.0** (프로그램 코드). 서비스 이용약관·구독 조건은 별개이며 **미확인** | GitHub 저장소의 라이선스 표시 | https://github.com/openai/codex |
| Antigravity | 사용자가 고를 수 있는 그림 도구 | **미확인** — 설치 때 보이는 약관을 직접 확인하세요 | (확인하지 않음) | https://antigravity.google/ |
| Claude Code | 이 플러그인이 올라타는 프로그램 | **미확인** — Anthropic의 약관을 직접 확인하세요 | (확인하지 않음) | https://code.claude.com/docs/en/overview |
| Python 및 pip | 스크립트 실행과 패키지 설치 | PSF 및 포함 구성요소별 고지, pip는 MIT | 배포처 고지 | [Python](https://docs.python.org/3/license.html) · [pip](https://github.com/pypa/pip/blob/main/LICENSE.txt) |
| ffmpeg | `av_check.py duration` 이 영상·소리 길이를 물을 때, `video_steady.py` 가 영상을 만들거나 잴 때 사용자가 `--ffmpeg` 로 알려 준 프로그램을 실행합니다. 이 저장소와 플러그인에 **들어 있지 않고**(번들 안 함) 사용자가 따로 설치하는 별도 프로그램이며, 설치한 빌드에 따라 **GPL 빌드일 수 있습니다** | 빌드마다 다름. **미확인** — 설치한 빌드의 라이선스 표시를 직접 확인하세요 | 설치한 빌드의 `ffmpeg -version` 과 라이선스 안내 | [FFmpeg](https://ffmpeg.org/legal.html) |
| Topaz Video AI (선택) | `video_steady.py topaz` 가 이 PC에 **이미 설치된** Topaz Video AI 의 프로그램과 모델 파일을 실행합니다. 이 저장소와 플러그인에 **들어 있지 않고**, 내려받기·로그인·설치·결제를 하지 않습니다 | **별도의 상용 프로그램**. 이용 조건은 Topaz Labs 의 약관이며 **미확인** | 설치 때의 약관과 Topaz Labs 계정의 라이선스 | [Topaz Labs](https://www.topazlabs.com/) |
| Node.js | 안내 훅에서 내장 모듈과 자체 코드 사용 | 22 계열 본체 MIT, 포함 구성요소별 별도 고지 | 배포처 고지 | [Node.js](https://github.com/nodejs/node/blob/v22.x/LICENSE) |
| PyYAML 6.0.3 | GitHub Actions 설정 시험 전용 | MIT | 패키지 표시 | [PyPI](https://pypi.org/project/PyYAML/6.0.3/) |

### 선택 구성요소와 시험·개발 도구

아래 항목은 플러그인 실행에 필요하지 않습니다. GitHub Actions 세 항목과 Ruff의 버전은 2026-12-15에 [자동 시험 설정](https://github.com/sodam-ai/SoDam-RenderBoss/blob/main/.github/workflows/tests.yml)과 대조했습니다.

| 항목 | 용도 | 라이선스 및 근거 |
|---|---|---|
| LibYAML | 시험용 PyYAML이 선택적으로 사용하는 YAML 처리 라이브러리 | [MIT](https://github.com/yaml/libyaml) |
| actions/checkout v5.1.0 | 자동 시험용 저장소 사본 준비 | [MIT](https://github.com/actions/checkout/blob/v5.1.0/LICENSE) |
| actions/setup-python v6.3.0 | 자동 시험용 Python 환경 준비 | [MIT](https://github.com/actions/setup-python/blob/v6.3.0/LICENSE) |
| actions/setup-node v5.0.0 | 자동 시험용 Node.js 환경 준비 | [MIT](https://github.com/actions/setup-node/blob/v5.0.0/LICENSE) |
| Ruff 0.16.2 | Python 코드 검사 | [MIT](https://raw.githubusercontent.com/astral-sh/ruff/main/LICENSE) |
| Git | 소스 버전 관리와 자동 시험용 사본 설정 | [GPLv2](https://git-scm.com/about) |
| PowerShell | 개발자용 발행 스크립트 실행 | [공개판은 MIT](https://raw.githubusercontent.com/PowerShell/PowerShell/master/LICENSE.txt). Windows 내장판인 [Windows PowerShell 5.1](https://learn.microsoft.com/en-us/powershell/scripting/windows-powershell/overview)은 Windows 이용 조건을 확인하세요. |

### 3.1 모델 파일 (ComfyUI를 고른 경우에만 필요)

저장소에는 모델 파일이 **없습니다.** 아래 표시는 Hugging Face 공식 API가 2026-12-09에 돌려준 저장소 카드의 `license` 값입니다. 카드의 표시일 뿐 약관 전문이 아니므로, 사용 전에 각 저장소의 LICENSE와 모델 카드를 직접 읽으세요.

| 파일(이름에 이 글자가 들어 있는 것) | 내려받는 곳 | 카드의 license 표시 |
|---|---|---|
| `qwen-image-edit-2511-Q6_K.gguf` | https://huggingface.co/unsloth/Qwen-Image-Edit-2511-GGUF (원본: https://huggingface.co/Qwen/Qwen-Image-Edit-2511) | apache-2.0 (두 저장소 모두) |
| `qwen-image-2512-Q6_K.gguf` | https://huggingface.co/unsloth/Qwen-Image-2512-GGUF (원본: https://huggingface.co/Qwen/Qwen-Image-2512) | apache-2.0 (두 저장소 모두) |
| `qwen_2.5_vl_7b_fp8_scaled.safetensors`, `qwen_image_vae.safetensors` | https://huggingface.co/Comfy-Org/Qwen-Image (옛 이름 `Comfy-Org/Qwen-Image_ComfyUI` 는 이 주소로 자동 이동) | apache-2.0 |
| (글자 해석 모델의 원본) | https://huggingface.co/Qwen/Qwen2.5-VL-7B-Instruct | apache-2.0 |

- 변환본(GGUF 등)이 원본 라이선스를 그대로 이어받는지, 학습 데이터에 따른 추가 제한이 있는지는 **확인하지 않았습니다.**
- 모델 출력물(그림)의 권리·상업 이용 조건은 이 표로 정해지지 않습니다. 법무 검토가 필요한 항목입니다.

### 3.2 ComfyUI(GPL-3.0)와의 관계 — 법무 검토 필요

ComfyUI는 별도 프로그램입니다. 연결 스크립트는 기본적으로 이 PC에만 요청합니다. 원격 주소에 `--allow-remote`를 지정하면 암호화 없이 전송하며 서버의 `input/renderboss/`에 업로드 사본이 남습니다. 작업 폴더를 지워도 서버 사본은 남습니다. 서버나 확장 기능을 함께 배포한다면 해당 구성의 GPL 의무를 별도로 검토하세요.

## 4. 사용자의 사진과 결과물

- 입력 사진, 그 속 건축물과 설계도서, 사람·번호판의 권리는 이 저장소의 라이선스에 **포함되지 않습니다.**
- 그림 도구가 만든 결과물의 저작권 인정 여부와 상업 이용 조건은 나라와 도구마다 다르고 불확실합니다. 이 문서는 어느 결과물의 권리도 보장하지 않습니다.
- [NOTICE](NOTICE)와 [원본 MIT 고지](LICENSES/MIT-upstream.txt)를 함께 확인하세요. 제품명은 호환 대상을 설명하며 보증이나 제휴를 뜻하지 않습니다.

## 5. 확인하지 못한 것 (확인 필요)

- 사용 중인 Python·Node.js 배포본의 개별 구성요소와 Claude Code·Antigravity·Codex 계정에 적용되는 약관 및 보관 설정
- 모델 변환본의 라이선스 상속 여부와 모델 약관 전문
- "SoDam", "RenderBoss" 이름의 상표 등록·조사 여부
- 저작권자 명의(SoDam AI Studio)의 법적 지위, AI가 도운 코드의 저작권 귀속
- 업스트림 코드와 새 코드의 파일(줄) 단위 구분
- `workflows/`의 ComfyUI 설계도 틀 2개가 노드 구성을 ComfyUI 공식 예제·템플릿에서 가져왔는지 여부(저장소에 올라가 있지 않은 로컬 작업 기록에는 이 프로젝트에서 만들었다고 되어 있으나, 공식 예제·템플릿 참고 여부는 기록이 없음)
- 상표: 이 저장소에 나오는 제품·서비스 이름(Claude, Codex, Antigravity, ComfyUI, Qwen, Hugging Face, GitHub, Photoshop, GIMP 등)은 각 소유자의 상표이며 설명을 위해서만 썼고, 이 프로젝트는 그 소유자들과 제휴·후원·보증 관계가 없음

## 6. 이 문서 고치는 법

외부 구성요소를 추가하거나 버전·라이선스가 바뀌면 3장 표와 확인 날짜를 같이 고치고, `README.md` 17장·`README.en.md` 17장·`THIRD_PARTY_NOTICES.en.md` 도 함께 맞추세요.
