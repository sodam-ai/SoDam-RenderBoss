# 그림을 만드는 도구에 넘기는 방법

RenderBoss는 그림을 직접 그리지 않습니다. Claude Code는 **지시서를 만들고(`--prepare`), 사용자가 고른 도구에 넘기고, 돌려받은 그림을 검증(`--finalize`)·검수**합니다. 아래 수치는 2026-12 이 PC에서 실제로 1회씩 돌려 본 값이며, 도구와 계정 상태에 따라 달라질 수 있습니다.

## 공통 규칙 (모든 도구)
- **시작 전에 사용자에게 한 번 확인합니다.** "어떤 도구로, 대략 몇 분, 모델 호출 1회(사용자 구독 사용량을 씁니다)"를 말하고 **동의한 뒤에만** 실행합니다. 사용자가 "지금 돌려 줘"처럼 실행을 이미 명확히 승인했다면 다시 묻지 않습니다. 무응답은 동의가 아닙니다.
- 도구는 **새로 실행**합니다. 이미 열려 있는 다른 대화창(검증·조언 등 다른 역할의 창)에는 보내지 않습니다.
- 각 도구가 공식으로 제공하는 명령줄만 그대로 씁니다. 그 도구의 이용 약관 밖에서 동작하는 비공식 변환 도구나 중개 프로그램은 쓰지 않습니다.
- **작업 폴더는 새 빈 폴더**로 하고, 원본은 읽기 전용으로 둡니다. **원본을 직접 복사하지 않습니다. 작업 JSON 의 `send_images` 파일(PC 경로·위치 같은 숨은 정보를 뺀 사본 `input`, `ref1`, `ref2` …)을 그 폴더에 복사해 도구에는 그것만 보여 줍니다.** 번호는 `--image` 에 준 순서(원본 1번, 참조 2번~)와 같습니다. 확장자는 원본 형식을 따르므로 아래 예시의 `input.jpg`·`ref1.jpg` 는 실제 파일 이름으로 바꿉니다(PNG 면 `input.png`). 사본이 없으면 원본을 대신 넘기지 말고 멈춥니다. 도구는 그 폴더 밖을 건드리지 않게 지시합니다.
- **지시문은 파일로 넘깁니다.** `--prepare` 가 만든 작업 JSON 의 `prompt_file` 내용을 **그대로** 작업 폴더의 `prompt.txt`에 저장하고(옛 지시문 틀로 바꿔 쓰지 않습니다. 틀은 JSON 없이 손으로 쓸 때만), 아래 "받을 파일" 문장과 이미지 순서 문장(`Image 1 = input.jpg, image 2 = ref1.jpg, …`)만 끝에 덧붙입니다. 명령에는 따옴표·특수문자가 없는 짧은 고정 문장(`Read prompt.txt in the current folder and follow it exactly.`)만 줍니다. 지시문 안의 따옴표나 셸 확장 문자 때문에 내용이 바뀌는 것을 막습니다. 경로는 항상 큰따옴표로 감싸 공백이 있어도 한 인자로 넘깁니다.
- 도구마다 결과를 저장하는 위치가 다릅니다. 그래서 지시문에 **"만든 뒤 `<받을 파일 경로>`로 복사하고, 원래 저장된 경로와 최종 경로를 알려 달라"**를 항상 넣습니다.
- 받은 그림은 `render_guard.py --finalize --job "<job.json>" --output "<받은 파일>"` 로 검증하고(경로는 큰따옴표로 감쌉니다. 그림을 그린 도구 이름은 `--engine "Codex"`처럼 함께 주면 manifest 에 남습니다), `renderboss-reviewer`로 분리 검수합니다. 만든 도구에게 검수를 맡기지 않습니다.
- 실패(시간 초과, 파일 없음, 0바이트)는 숨기지 말고 그대로 알립니다.

## 지시문 틀 (작업 JSON 없이 손으로 쓸 때만)
작업 JSON 이 있으면 이 절을 쓰지 않고 위 공통 규칙대로 `prompt_file` 을 씁니다. 편집이면 먼저 `render_guard.py --send-copy --image "원본" --out-dir outputs/renderboss --prefix 이름` 을 실행해 결과의 `send_images` 파일을 작업 폴더에 둡니다. 아래는 JSON 없이 원본 한 장만 다룰 때의 예시이며 참조 이미지 문장을 포함하지 않습니다(영어로 보내면 두 도구 모두 안정적으로 동작했습니다).
편집: `The photo <작업 폴더의 원본 사본 파일명, 예: input.jpg> in the current folder is an architectural exterior. EDIT it with your image generation/editing tool, using the photo as the reference image: change ONLY <바꿀 것>. Keep <locked-subject> exactly the same: same shape, roof lines, windows, railings, wall texture, perspective, camera framing and position; do not crop, reframe, add or remove anything else. Keep the same aspect ratio as the input. Then save the result as <받을 파일명>.png in the current folder and tell me (1) the original path where the tool saved it, (2) the final path, (3) whether the photo was used as a true edit reference. Do not touch any other folder and do not modify the input photo.`

새 그림: `Use your image generation tool to create ONE image: <내용>, <비율> landscape. Then save it as <받을 파일명>.png in the current folder and tell me (1) the original path where the tool saved it, (2) the final path. Do not touch any other folder.`

## A. Codex (GPT)
```
codex exec --skip-git-repo-check -s workspace-write -C "<작업폴더>" -i "<작업폴더>/input.jpg" "<작업폴더>/ref1.jpg" -o "<작업폴더>/last-message.txt" "Read prompt.txt in the current folder and follow it exactly."
```
- 내장 이미지 도구를 씁니다(API 키 불필요). `-i`로 원본 사본을 **먼저**, 참조 사본을 **그 뒤에** 줍니다(원본 1번, 참조 2번~. 참조가 없으면 원본만, 새 그림이면 `-i` 생략). `-i` 는 파일을 여러 개 받으므로(`codex exec --help`: `--image <FILE>...`) 뒤에 `-o` 같은 옵션을 먼저 두어 지시문 문장이 파일 이름으로 읽히지 않게 합니다. `codex exec --help`에서 이 옵션들이 있는 것은 확인했습니다. 지시문을 `prompt.txt`로 넘기는 방식 자체는 이 PC에서 아직 돌려 보지 않았습니다.
- 측정: 새로 그리기 약 10분(1672×941, 16:9 정확), 원본 편집 약 9분(원본과 같은 531×376). 한 건에 토큰을 많이 씁니다(약 8만 5천). 사용자가 설정해 둔 Codex 훅·플러그인이 같이 돌면 더 느려지고 작업 폴더에 부수 파일이 생길 수 있습니다.
- 편집 시험에서 도구가 건물까지 다시 그리자, 생성된 하늘만 원본에 합성해 건물을 보존했습니다. 이 동작을 믿지 말고 결과를 눈으로 확인합니다.
- 결과 크기가 원본과 같으면 `--mask` 편집과 마스크 합성(`--finalize`)도 정렬이 맞아 그대로 쓸 수 있습니다. 크기가 달라도 비율이 허용 범위(3%) 안이면 `--finalize`가 결과를 원본 크기로 맞춘 뒤 합성합니다. Codex가 원본 크기를 유지한 것은 1회 관측입니다.

## B. Antigravity (Gemini)
원본 사본(`input.jpg`), 참조 사본(`ref1.jpg`, `ref2.jpg` …), `prompt.txt`를 넣어 둔 **작업 폴더에서** 실행합니다. 이 도구는 작업 폴더 안의 파일을 이미지로 씁니다. 편집이면 `prompt.txt` 끝에 "Image 1 = input.jpg (the original), image 2 = ref1.jpg, image 3 = ref2.jpg" 처럼 파일 이름을 번호 순서(원본 1번, 참조 2번~, `--image` 순서)로 적습니다. 참조가 없으면 원본 한 줄만 적습니다.
```
agy --sandbox --print-timeout 840s -p "Read prompt.txt in the current folder and follow it exactly."
```
- 이미지 생성 도구가 작업 폴더의 원본을 참조 이미지로 받았습니다(측정: 원본을 작업 폴더에 두고 지시문으로 알려 준 경우). 지시문을 `prompt.txt`로 넘기는 방식 자체는 이 PC에서 아직 돌려 보지 않았습니다.
- 측정: 새로 그리기 약 3분(1376×768), 원본 편집 약 5.5분(1200×896).
- `--mode auto`는 이 계정에서 쓸 수 없어 경고 후 기본 모드로 진행됩니다(결과에는 영향 없음).
- (Antigravity 조언, 이 PC에서 실측하지 않음) 작업 폴더는 **기존 프로젝트(`.git`이 있는 폴더) 밖의 새 빈 폴더**로 둡니다. 이 도구는 전역 설정과 상위 폴더의 `AGENTS.md`/`GEMINI.md`를 함께 읽어, 거기에 "먼저 질문하라" 같은 규칙이 있으면 만들지 않고 질문만 하고 끝날 수 있습니다.
- (같은 조언, 미실측) 생성된 파일을 내부 폴더에서 작업 폴더로 복사·PNG 변환하는 단계에서 승인창에 걸려 멈출 수 있습니다. 멈추면 **결과를 사용자에게 그대로 보고**하고, 승인 자동 통과 옵션(`--dangerously-skip-permissions`)은 쓰지 않습니다. 복사·변환이 막히면 도구가 알려 준 내부 저장 경로만 받아 Claude 쪽에서 복사·변환하는 방법을 사용자와 상의합니다.
- **고정 비율만 지원합니다**(1:1, 2:3, 3:2, 3:4, 4:3, 9:16, 16:9). 원본이 1.41:1이면 4:3(1.34:1)로 나와 비율 차이가 약 5%이고, `--finalize`의 비율 검사(3%)에서 errors로 표시되거나 마스크 편집이 거절됩니다. 이 사실을 사용자에게 알립니다.
- **그림 전체를 다시 그립니다.** 원본과 픽셀이 맞지 않으므로 **마스크 합성은 쓰지 않습니다.** 마스크 없는 편집은 건물 세부가 바뀔 수 있으니 눈 검수를 거치고, 건물을 지키라고 한 요청이면 사용자가 선택하게 합니다.
- 원본 저장 위치는 도구의 내부 폴더입니다. 지시문에 PNG로 변환해 작업 폴더에 저장하라고 넣습니다.
- **C2PA 출처 증명은 결과 파일에 남지 않습니다.** 원본 JPG에 있던 C2PA 출처 증명(누가, 무엇으로 만들었는지를 파일 안에 적는 기록)은 PNG 저장·`--finalize` 뒤 사라집니다(2026-12-17 실제 호출 2회에서 확인). 이 사실을 사용자에게 알리고, 출처 증명이 필요하면 도구가 알려 준 원래 저장 경로의 **원본 JPG를 따로 복사해 보관**합니다.

## C. 로컬 ComfyUI (선택)
사용자가 PC의 ComfyUI를 쓰겠다고 한 경우에만 씁니다. `SKILL.md`의 ComfyUI 단계(`comfy_connector.py --check`, 동의한 뒤에만 `--run`)를 따르고, 켜지 않은 ComfyUI를 자동으로 켜지 않습니다. 다른 사람이 쓰는 ComfyUI 대기열이나 포트는 건드리지 않습니다.

## 무엇이 확인되지 않았나
- 마스크 합성은 실제 Codex 결과 파일로 통과를 확인했습니다(보호 영역 픽셀 차 0). 같은 지시의 반복 결과 안정성과 영상 생성은 확인하지 않았습니다.
- **동의 전에는 도구를 부르지 않는다는 약속**은 스크립트(`--prepare`·`--finalize`)가 도구를 호출하지 않는 것까지만 시험으로 보장됩니다. Claude가 실제 대화에서 이 순서를 지키는지는 실제 세션에서만 확인할 수 있고 아직 확인하지 않았습니다.
- 도구의 동작은 버전에 따라 바뀝니다. 명령이 맞지 않으면 각 도구의 `--help`를 먼저 확인합니다.
