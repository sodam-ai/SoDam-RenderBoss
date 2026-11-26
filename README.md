# SoDam RenderBoss (Claude Code판)

[English](README.en.md)

**건물·건축·인테리어 이미지를 이 PC의 ComfyUI로 만들고 고치되, 고치지 않을 부분은 원본 픽셀 그대로 지키는 Claude Code 플러그인입니다.** 이미지 생성 API 키가 필요 없고, 그림은 이 PC의 로컬 ComfyUI(Qwen-Image)가 만듭니다.

> 상태: **0.1.0 (첫 버전).** 저장소는 비공개입니다. 아래 "실측 결과"는 개발 PC 1대에서 잰 값이며 모든 건물·모든 PC에서의 품질을 보장하지 않습니다.

## 무엇을 해 주나요

| 하는 일 | 설명 |
|---|---|
| 새 이미지 만들기 | 글로 설명하면 건축 이미지를 만듭니다(예: 목조 2층 도서관, 16:9). |
| 기존 건물 이미지 고치기 | 조명·재질·하늘 등을 바꿉니다. 참조 이미지(최대 2장)와 마스크도 쓸 수 있습니다. |
| 원본 보호 | 마스크가 있으면 **마스크 밖은 원본 픽셀 그대로** 복원합니다(투명=고쳐도 됨, 불투명=그대로). |
| 분리 검수 | 만든 쪽과 별개인 읽기 전용 검수자(`renderboss-reviewer`)가 원본과 결과를 눈으로 비교합니다. |
| 자동 안내 | "건물 외관 렌더링을 석양으로 바꿔줘"처럼 건축 이미지 작업을 말하면 한 줄 안내가 붙습니다. 작업을 막지 않습니다. |

**하지 않는 일:** 영상·CAD·BIM·3D, ComfyUI를 대신 켜는 일, 이미지 해상도 보장.

## 준비물

| 필요한 것 | 내용 |
|---|---|
| Claude Code | 플러그인 사용 가능 버전 |
| ComfyUI | 내 PC에서 직접 켜 둡니다(이 플러그인은 켜지 않습니다). 확장 **ComfyUI-GGUF** 필요 |
| 모델 파일 | `qwen-image-edit-2511`(편집용 GGUF), `qwen-image-2512`(생성용 GGUF), `qwen_2.5_vl_7b`(텍스트 인코더), `qwen_image_vae` — 이름에 이 글자가 들어 있으면 폴더 위치와 무관하게 찾습니다(양자화는 Q6_K를 우선) |
| 그래픽카드 | 개발 PC(RTX 4090)에서 약 22GB 메모리를 썼습니다. 더 작은 카드는 **미확인** |
| Python 3 + Pillow | 이미 있으면 그대로 씁니다 |
| Node.js | 자동 안내 훅에 필요합니다(없어도 작업은 막히지 않고 오류 한 줄만 보입니다) |

## 설치

비공개 저장소이므로 GitHub에 로그인된 상태여야 합니다. 터미널(PowerShell 등)에서:

```
claude plugin install sodam-renderboss --marketplace sodam-ai/SoDam-RenderBoss
```

Claude Code 안에서 하려면 아래 두 줄을 차례로 입력하세요.

```
/plugin marketplace add sodam-ai/SoDam-RenderBoss
/plugin install sodam-renderboss@sodam-renderboss-marketplace
```

설치 뒤 **새 세션**을 엽니다. 확인은 폴더의 `scripts/render_guard.py --init`입니다. 이때 **Pillow가 없으면 사용자 폴더에 자동으로 설치합니다**(원치 않으면 `--no-install`을 붙이세요).

## 사용법

그냥 말하면 됩니다. 예:

- "이 건물 외관 사진을 석양 조명으로 바꿔줘. 층수·창·입구·간판은 그대로"
- "목조 2층 도서관 외관 이미지를 16:9로 새로 만들어줘"

Claude가 `render_guard.py --prepare` → `comfy_connector.py --run` → `render_guard.py --finalize` → 검수 순서로 진행합니다. ComfyUI가 꺼져 있으면(종료코드 3) **자동으로 켜지 않고** 켜 달라고 안내합니다. ComfyUI에 작업을 올리기 전에는 Claude가 **한 번 확인**합니다(그래픽카드 메모리 약 22GB를 약 2분 씁니다). ComfyUI가 기본 주소(`http://127.0.0.1:8188`)가 아니면 `--comfy-url` 또는 환경변수 `RENDERBOSS_COMFY_URL`로 알려 주세요. 보안상 기본은 **이 PC 안의 주소만** 허용됩니다. 다른 PC의 ComfyUI를 쓰려면 `--allow-remote`를 직접 붙여야 하며, 이때 이미지가 **암호화 없이(http) 네트워크로** 나가므로 믿을 수 있는 사설망에서만 쓰세요.

## 실측 결과 (개발 PC 1대, 2026-11-20)

| 시험 | 결과 |
|---|---|
| 마스크 편집(1672×941, 하늘 영역만) | 약 120초. 보호 영역 1,101,848픽셀 중 **바뀐 것 0개**, 편집 영역은 대부분 변경 |
| 새 이미지(16:9) | 약 128초, 1792×1008 |
| 참조 이미지를 함께 쓴 편집 | 약 130초, 정상 완료 |
| 출력 비율 | 입력과 같은 비율로 작업(1672×941 → 1392×784, 오차 0.06%) |
| 자동 시험 | 전체 120개 통과 |

## 한계와 주의 (꼭 읽어 주세요)

- **해상도는 보장하지 않습니다.** 마스크 없는 편집은 작업 해상도(약 1메가픽셀)로 나옵니다. 마스크 편집은 원본 크기로 합성됩니다.
- **건물 형태 보존은 마스크 밖만 픽셀 단위로 보장**됩니다. 마스크 안쪽과 마스크 없는 편집은 눈으로 확인해야 합니다. 눈으로 확인한 사례는 아직 1~2장입니다.
- **입력 이미지가 ComfyUI의 `input/renderboss/` 폴더에 남습니다**(무작위 이름, 삭제 기능 없음). 민감한 이미지는 쓰기 전에 생각해 주세요.
- 작업 파일(`*_job.json`, `*_manifest.json`)에 **이 PC의 폴더 경로**가 적힙니다. 남에게 보내기 전에 확인하세요. 결과물 폴더(`outputs/`)는 git에 올리지 마세요.
- 자동 안내는 이미지가 아닌 작업에도 가끔 뜰 수 있습니다(예: "AI를 활용한 건설 …"). 안내일 뿐이며 무시해도 됩니다.
- 다른 사람이 쓰는 ComfyUI에서는 내 작업이 대기열 뒤에 섭니다. 시간 초과 시 **내 항목만** 취소하며, 다른 작업을 멈추는 명령은 쓰지 않습니다.
- 작업 파일과 이미지 경로는 **이 PC에서 내가 만든 것만** 읽는다는 전제로 만들었습니다. 작업 파일 크기를 미리 제한하지 않아 아주 큰 파일은 메모리를 많이 쓸 수 있고, 경로가 네트워크 공유(`\\서버\…`)이면 그 서버에 접속이 일어날 수 있습니다. 남이 보낸 작업 파일이나 공유 경로는 열기 전에 확인하세요.

## 문제 해결

| 증상 | 원인과 해결 |
|---|---|
| 종료코드 3, "ComfyUI is not reachable" | ComfyUI가 꺼져 있거나 주소가 다릅니다. 켠 뒤 다시 하세요. |
| "No … found in ComfyUI" | 필요한 모델 또는 ComfyUI-GGUF 확장이 없습니다. 위 준비물을 확인하세요. |
| "Timed out" | 오래 걸렸습니다. 이미 실행 중이면 ComfyUI에서 계속됩니다. `--timeout`을 늘리세요. |
| "already exists" | 같은 `--prefix`는 다시 못 씁니다(덮어쓰기 방지). 이름을 바꾸거나 `--attempt 2`. |
| "does not match the requested proportions" | 결과 비율이 어긋나 저장하지 않았습니다. 다시 시도하세요. |

## 개발·시험

```
python -m unittest discover -s tests
ruff check scripts tests
claude plugin validate .
```

## 라이선스와 계보

새 코드는 Apache-2.0, 업스트림 [architectural-render-guard](https://github.com/m174460635/architectural-render-guard)의 MIT 고지는 `LICENSES/MIT-upstream.txt`에 그대로 있습니다. 계보: 업스트림 → SoDam-RenderBoss-Codex → 이 Claude Code판. 자세한 내용은 `NOTICE`, `LICENSE`. 입력 이미지와 생성 결과물의 권리는 이 고지에 포함되지 않습니다. *이 설명은 참고용이며 법적 효력을 보장하지 않습니다. 공개·상업 배포 전 변호사 확인을 권장합니다.*
