# 외부 자료 고지 (THIRD_PARTY_NOTICES)

[English](THIRD_PARTY_NOTICES.en.md) · [README](README.md)

*참고용이며 법적 효력을 보장하지 않습니다. 공개·상업 배포 전 변호사 확인을 권장합니다.* 확인 날짜는 모두 **2026-12-09**입니다. **2026-12-13**에 Pillow 설치본 메타데이터와 GitHub·Hugging Face의 라이선스 표시를 다시 확인했고 바뀐 것이 없었습니다. 이 문서의 "확인"은 그날 표시된 라이선스 표기를 읽은 것이며, 약관 전문을 법적으로 해석한 것이 아닙니다.

## 1. 한눈에

| 구분 | 내용 |
|---|---|
| 이 저장소에 **들어 있는** 외부 저작물 | 업스트림 `architectural-render-guard` (MIT)에서 이어받은 코드와 문서 |
| 이 저장소에 **들어 있지 않은** 것 | 외부 이미지, 폰트, 모델 파일, 데이터셋, 다른 프로그램의 소스 코드 |
| 별도로 설치·내려받는 것 | Python, Pillow, Node.js, Claude Code, Codex CLI, Antigravity, ComfyUI, ComfyUI-GGUF, 모델 파일 4종 (3장) |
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

이 플러그인은 아래 항목의 코드를 **포함하거나 재배포하지 않습니다.** 사용자가 직접 설치하고, 각 항목의 조건은 해당 소유자가 정합니다.

| 구성요소 | 이 플러그인과의 관계 | 라이선스 표기 | 확인 방법 | 주소 |
|---|---|---|---|---|
| Pillow | `requirements.txt` 에 `Pillow>=10,<13` 으로 명시. 없으면 `--init` 이 사용자 폴더에 `pip` 로 설치 | **MIT-CMU** (12.3.0에서 확인. 다른 버전은 그 버전의 고지를 확인하세요) | 설치본 메타데이터 | https://github.com/python-pillow/Pillow |
| ComfyUI | 사용자가 따로 켜는 프로그램. 이 플러그인은 `http://127.0.0.1:8188` 같은 이 PC 주소로 요청만 보내고, ComfyUI 코드를 포함하거나 연결(링크)하지 않습니다 | **GPL-3.0** | GitHub 저장소의 라이선스 표시 | https://github.com/Comfy-Org/ComfyUI |
| ComfyUI-GGUF | ComfyUI 확장. 설계도 틀의 `UnetLoaderGGUF` 노드가 이 확장에서 옵니다 | **Apache-2.0** | GitHub 저장소의 라이선스 표시 | https://github.com/city96/ComfyUI-GGUF |
| Codex CLI (`openai/codex`) | 사용자가 고를 수 있는 그림 도구. 새 프로세스로 실행만 합니다 | **Apache-2.0** (프로그램 코드). 서비스 이용약관·구독 조건은 별개이며 **미확인** | GitHub 저장소의 라이선스 표시 | https://github.com/openai/codex |
| Antigravity | 사용자가 고를 수 있는 그림 도구 | **미확인** — 설치 때 보이는 약관을 직접 확인하세요 | (확인하지 않음) | https://antigravity.google/ |
| Claude Code | 이 플러그인이 올라타는 프로그램 | **미확인** — Anthropic의 약관을 직접 확인하세요 | (확인하지 않음) | https://code.claude.com/docs/en/overview |
| Python, Node.js | 스크립트와 안내 훅 실행에 필요 | **미확인** — 각 공식 배포처의 라이선스를 확인하세요 | (확인하지 않음) | https://www.python.org/downloads/ · https://nodejs.org/en/download |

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

이 플러그인은 ComfyUI를 같이 배포하지 않고, 이 PC 안의 주소로 요청을 보내는 방식으로만 이용합니다. 이런 방식이 GPL-3.0의 의무를 이 저장소에 옮기는지는 법적 판단이 필요한 문제이며 **이 문서는 결론을 내리지 않습니다.** ComfyUI 자체를 다시 배포하거나 고쳐서 배포하려는 경우에는 GPL-3.0 조건을 직접 확인하세요.

## 4. 사용자의 사진과 결과물

- 입력 사진, 그 속 건축물과 설계도서, 사람·번호판의 권리는 이 저장소의 라이선스에 **포함되지 않습니다.**
- 그림 도구가 만든 결과물의 저작권 인정 여부와 상업 이용 조건은 나라와 도구마다 다르고 불확실합니다. 이 문서는 어느 결과물의 권리도 보장하지 않습니다.
- 위 사실은 `NOTICE` 마지막 줄("This attribution does not grant rights to third-party input images or generated outputs.")과 같은 취지입니다.

## 5. 확인하지 못한 것 (확인 필요)

- Python, Node.js, Claude Code, Antigravity, Codex 서비스의 약관
- 모델 변환본의 라이선스 상속 여부와 모델 약관 전문
- "SoDam", "RenderBoss" 이름의 상표 등록·조사 여부
- 저작권자 명의(SoDam AI Studio)의 법적 지위, AI가 도운 코드의 저작권 귀속
- 업스트림 코드와 새 코드의 파일(줄) 단위 구분
- `workflows/`의 ComfyUI 설계도 틀 2개가 노드 구성을 ComfyUI 공식 예제·템플릿에서 가져왔는지 여부(저장소에 올라가 있지 않은 로컬 작업 기록에는 이 프로젝트에서 만들었다고 되어 있으나, 공식 예제·템플릿 참고 여부는 기록이 없음)
- 상표: 이 저장소에 나오는 제품·서비스 이름(Claude, Codex, Antigravity, ComfyUI, Qwen, Hugging Face, GitHub, Photoshop, GIMP 등)은 각 소유자의 상표이며 설명을 위해서만 썼고, 이 프로젝트는 그 소유자들과 제휴·후원·보증 관계가 없음

## 6. 이 문서 고치는 법

외부 구성요소를 추가하거나 버전·라이선스가 바뀌면 3장 표와 확인 날짜를 같이 고치고, `README.md` 17장·`README.en.md` 17장·`THIRD_PARTY_NOTICES.en.md` 도 함께 맞추세요.
