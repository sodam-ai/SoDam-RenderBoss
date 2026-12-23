---
name: renderboss
description: "건물·건축·인테리어 이미지를 새로 만들거나(텍스트→이미지) 기존 건물 이미지를 고칠 때(조명·재질·하늘 등) 쓰는 Antigravity 절차입니다. 지시서 준비, 지원 비율 맞추기, 내장 이미지 생성, 원래 크기 복원, 정렬 확인, 결과 검증과 결함 점검까지 순서대로 진행합니다. 영상·CAD·BIM·3D는 범위가 아닙니다."
---

# RenderBoss — 건축 이미지 생성·편집·검수 (Antigravity판)

Antigravity 내장 이미지 생성으로 건물·건축·인테리어 이미지를 새로 만들거나 기존 건물 이미지를 고칠 때 따르는 절차입니다. 핵심 약속은 **"고치라고 한 곳만 바꾼다"** 입니다. Antigravity 내장 이미지 생성은 고정 비율 7종만 지원하고 그림 전체를 다시 그리므로, 편집할 때는 지원 비율로 패딩해 생성한 뒤 원래 크기로 복원하고 정렬 확인을 거칩니다. 스크립트 경로는 훅 안내에 나온 절대 경로를 쓰고, 없으면 이 스킬 파일 기준 `../../scripts` 폴더의 `render_guard.py`와 `agy_ratio.py`를 씁니다.

## 시작 전 확인 (모르면 사용자에게 물을 것)
- **편집**이면: 원본 이미지 경로, **건드리면 안 되는 대상**(`--locked-subject`: 층수·창·입구·간판 등), **바꿀 것**(`--style`). 일부만 바꾸려면 RGBA **마스크**(투명=편집 가능, 불투명=원본 보존, 원본과 같은 크기).
- **새 이미지**면: 무엇을(`--prompt`), 비율(`--aspect-ratio`, 지원 비율 7종: `1:1, 2:3, 3:2, 3:4, 4:3, 9:16, 16:9`, 기본 `16:9`).
- 영상·CAD·BIM·3D 요청이면 이 스킬을 쓰지 말고 사용자에게 알립니다.

## 절차 (순서 지키기)
1. **준비**:
   `python "<render_guard.py>" --prepare --image "원본" [참조…] [--ref-role 용도 …] [--mask "마스크"] --locked-subject "…" --style "…" --out-dir outputs/renderboss --prefix 이름`
   (새 이미지는 `python "<render_guard.py>" --prepare --prompt "…" --aspect-ratio 16:9 --out-dir outputs/renderboss --prefix 이름`, 경로는 항상 큰따옴표로 감쌉니다) → `outputs/renderboss/<prefix>_attempt1_job.json` 이 생깁니다. 같은 `--prefix` 와 `--attempt` 는 다시 쓸 수 없습니다(덮어쓰기 방지). 재시도는 `--attempt 2` 를 씁니다.
   참조 이미지를 쓰면 `--ref-role`(조명 `lighting`·분위기 `mood`·재질 `material`)을 참조 수만큼 순서대로 함께 줍니다(기본 권장; 필요하면 `--ref-take`·`--ref-avoid`·`--ref-source`·`--ref-license` 도 같은 수로. 이 메모들은 기록(job·manifest)용이라 생성 지시문에는 들어가지 않습니다). 옵션을 빼면 옛 문구(외벽 디테일·구도까지 허용)로 돌아가므로 형태·카메라가 참조를 따라갈 수 있습니다. 건물·창·랜드마크 위치를 고정하고 싶으면 `--landmarks 파일`(한 줄에 `이름: x=12.5%, y=40%`, 원본 1번 화면 기준 %, 패딩 여백은 세지 않음)을 줍니다. 2단계에서 패딩이 붙는 원본에는 쓰지 마세요. 원본을 고치는 지시문에는 기본으로 "중립광(원본 광원 방향 유지), 배경·스카이라인·물가·가짜 반사 추가 금지, 형태·비율·카메라 고정" 문구가 들어갑니다(참조 이미지가 조명·분위기를 정하면 중립광 줄만 바뀝니다).
2. **비율 맞추기**:
   - **편집일 때**: `python "<agy_ratio.py>" pad --image "원본" --out "outputs/renderboss/<prefix>_agy_input.png"` 를 실행해 지원 비율 캔버스와 `outputs/renderboss/<prefix>_agy_input.pad.json` 을 만들고, 출력 JSON의 `ratio_name` 을 기록합니다.
   - **새 이미지일 때**: 7개 지원 비율(`1:1, 2:3, 3:2, 3:4, 4:3, 9:16, 16:9`)만 사용합니다. 사용자가 다른 비율(예: `21:9`, `4:5`)을 요청하면 지원하지 않음을 알리고 가장 가까운 지원 비율을 사용자가 고르게 합니다.
3. **확인 (생성 전 1회)**:
   이미지를 그리기 전에 사용자에게 **한 번 확인**합니다:
   - Antigravity 내장 이미지 생성을 사용함
   - 대략 **3~6분** 걸리며 생성 **1회**(사용자 구독 사용량 사용)
   - 그림 **전체가 다시 그려지며**, 마스크를 쓰는 경우 **정렬 확인을 통과한 뒤에만** 적용함
   생성을 시작하면 agy 가 도구 사용 승인을 물을 수 있으니, 사용자가 그 화면에서 직접 승인할 때까지 기다립니다(대신 누르거나 승인을 건너뛰는 옵션을 쓰지 않습니다). 붙여넣을 문장과 pad·unpad·check·마무리 명령이 필요하면 `python "<render_guard.py>" --print-agy-handoff --job "<작업 파일>"` 이 출력만 해 줍니다.
   사용자가 동의한 뒤에만 생성을 시작합니다. 사용자가 "지금 바로 실행해 줘"처럼 실행을 이미 명확히 승인했다면 다시 묻지 않습니다. 무응답은 동의가 아닙니다.(`--prepare`, `pad`, `unpad`, `check`, `--finalize` 는 동의 없이 실행할 수 있습니다.)
4. **생성**:
   Antigravity 내장 이미지 생성을 호출합니다.
   - 편집이면 `outputs/renderboss/<prefix>_agy_input.png` 를 **1번 이미지(원본)**로, 참조 이미지는 `--image` 에 준 순서대로 **2번 이후**에 첨부합니다(순서가 바뀌면 `--ref-role` 용도가 엇갈립니다).
   - 지시문은 작업 JSON(`…_job.json`)의 `prompt_file`(재시도면 그 시도의 `prompt_file`) 내용을 **그대로** 쓰고(`--ref-role` 을 주었다면 "Reference roles"·"image 1 only" 문장이 들어 있습니다), 아래 조건을 덧붙입니다. 옛 지시문 틀로 바꿔 쓰지 않습니다.
   - 지시문에 반드시 다음 조건을 넣습니다: 같은 구도(same framing), 비율 `<ratio_name>`, 확대·자르기·이동 금지(no zoom, no crop, no shift), 회색 여백 유지(keep the gray borders).
   - 결과는 새 PNG 파일 `outputs/renderboss/<prefix>_agy_raw.png` 로 저장합니다.
5. **원래 크기로 복원 (편집일 때)**:
   `python "<agy_ratio.py>" unpad --result "outputs/renderboss/<prefix>_agy_raw.png" --pad-info "outputs/renderboss/<prefix>_agy_input.pad.json" --out "outputs/renderboss/<prefix>_agy_result.png"`
   - 종료코드 **3**이면 이미지 도구가 요청한 비율을 유지하지 않아 잘라내면 건물이 왜곡됨을 사용자에게 그대로 알리고 재시도를 제안합니다.
6. **정렬 확인 (편집일 때)**:
   `python "<agy_ratio.py>" check --original "원본" --candidate "outputs/renderboss/<prefix>_agy_result.png" [--mask "마스크"]`
   - 마스크를 쓰는 작업에서 종료코드가 **4**(정렬 실패)이면 **그 작업을 `--finalize` 하지 마세요**. `shift_px` 등 이동 수치를 그대로 보여 주고 사용자가 다음 중 고르게 합니다:
     - (a) 다시 생성(`--attempt 2`)
     - (b) 마스크 없는 새 작업을 준비해 그 작업을 마무리(전체 재그리기 결과, 눈 검수 전용)
7. **마무리**:
   `python "<render_guard.py>" --finalize --job "outputs/renderboss/<prefix>_attempt1_job.json" --output "outputs/renderboss/<prefix>_agy_result.png"` (새 이미지는 생성된 PNG 경로 사용, 재시도면 해당 attempt의 job 경로 사용). 그림을 그린 도구 이름은 `--engine "도구 이름"`으로 줍니다(안 주면 manifest 의 `engine` 은 `unknown`). 5단계 복원을 거쳤다면 복원에 넣은 생성기 그림을 `--generated-image "outputs/renderboss/<prefix>_agy_raw.png"` 로 함께 줍니다(안 주면 생성 크기는 `unknown`, 비교본 없음. `--generated-size` 만 주면 크기만 기록하고 비교본은 "generated image not provided" 로 생략). manifest 에는 `engine`·`prompt`(지시문 파일 경로와 준비 파일의 SHA-256, 실제 전달 내용의 증거는 아님)·`external_sends`(준비 때의 계획 `planned` 와 항상 `unknown` 인 `actual`, 전송 사실로 보고하지 않습니다)가 남고, 생성기가 낸 크기(`generated_size`)가 원본과 다르면 `source_comparison`(최종 저장 크기 `final_size` 와 구분)과 함께 복원 전 결과를 원본 크기에 맞춘 비교본 `…_compare.png`(비율을 유지해 맞추고 늘리지 않으며 회색 여백·빨간 테두리·글자로 표시, 원본은 덮어쓰지 않음)가 만들어집니다.
   - 종료코드가 0이 아니면 `errors` 를 숨기지 말고 그대로 보고합니다.
8. **검수 (결함 우선, 칭찬 금지)**:
   원본과 결과를 나란히 열어 항목마다 **Pass / Fail** 과 **위치**를 적습니다.
   - 점검 항목: **층수**, **창 개수·위치**, **출입구**, **지붕 형태**, **건물 외곽선**, **간판 글자**, **보호 영역**
   - `agy_ratio.py check` 의 수치(`shift_px`, `protected_mean_abs_diff`, `protected_edge_iou`)를 함께 보고합니다.
   - 사용자가 결과를 수락하기 전까지는 `semantic_review: pending_visual_inspection` 상태를 유지하며 "건물 형태 보존"을 단정하지 않습니다.

## 반드시 지킬 것
- 원본 파일은 읽기만 합니다. 결과는 새 파일로만 저장하고 기존 파일을 덮어쓰지 않습니다.
- `agy plugin install` 이나 `agy mcp add` 는 PC 전체 설정을 바꾸므로 절대 실행하지 않습니다.
- 실패(시간 초과·비율 불일치·정렬 실패·0바이트·스크립트 오류 등)는 숨기지 말고 메시지 그대로 보고합니다.
- 사용자가 "건물 그대로 둬"처럼 건물 보존을 원했는데 마스크가 없으면, 마스크 없는 편집을 임의로 기본값으로 정하지 않습니다. 전체가 다시 그려져 건물 세부(기둥·창·간판 등)가 바뀔 수 있음을 설명하고 마스크를 만들어 쓰는 쪽을 권한 뒤 사용자가 선택하게 합니다. 무응답은 동의가 아닙니다.
- Python 3.10 이상과 Pillow가 필요합니다. `python "<render_guard.py>" --init --no-install` 은 환경 확인만 수행하며, Pillow 설치(`python -m pip install --user "Pillow>=10,<13"`)는 사용자가 직접 실행하는 단계입니다.
- 검수 결과에 미확인(못 본 것·일부만 본 것)이 하나라도 있으면 "전부 통과" 같은 문구를 쓰지 않고 "미확인 N건 남음, 사용 전 확인 필요"로 시작합니다. `render_gate.py review` 의 `unseen` 칸(선택)에 이유 코드를 적을 수 있고, 비어 있다고 모두 봤다는 증거는 아닙니다. 그림 검토 전용이며 영상·소리 검수가 되지는 않습니다. `av_check.py duration` 은 영상·소리 파일의 길이와 영상·소리 줄기 유무만 낼 뿐 영상을 봤다는 뜻이 아니므로, 영상 검수로 쓰지 않습니다.

## 알려진 한계 (결과를 보고할 때 솔직히 말할 것)
- **고정 비율 7종**: Antigravity 내장 이미지 생성은 `1:1, 2:3, 3:2, 3:4, 4:3, 9:16, 16:9` 만 지원합니다.
- **그림 전체 재그리기**: 원본과 픽셀 단위로 그대로 이어지지 않습니다. 마스크 합성은 정렬 확인을 통과한 뒤 로컬에서 보호 영역을 복원할 때만 적용되며, 마스크 안쪽과 마스크 없는 편집은 눈 검수가 필수입니다.
- **해상도 미보장**: 출력 픽셀 크기는 보장하지 않습니다.
- **실측 시간(개발 PC 1회 측정)**: 새 이미지 약 3분, 원본 편집 약 5.5분, `pad → AGY 편집 → unpad` 시험 1회 204초(HTTP 503 재시도 1회 포함, 복원 후 이동 0 px). 도구 버전과 계정 상태에 따라 달라질 수 있습니다.
- **내부 저장 위치**: 넘긴 입력 이미지와 생성 결과는 Antigravity 내부 폴더에 남을 수 있습니다. 민감한 이미지면 사용자에게 알립니다.
- **로컬 경로 노출**: `outputs/` 와 작업 JSON(`*_job.json`, `*_manifest.json`, `*.pad.json`)에는 이 PC의 로컬 경로가 들어가므로 외부에 공유하기 전에 확인하세요.

## 도면·3D 겹친 그림을 보여 줄 때
`scripts/plan_compare.py` 의 겹친 그림(SVG, picture 인자)을 사용자에게 보여 주면, 그림 옆에 아래 뜻을 짧게 풀어 씁니다.
- 빨강=도면, 파랑=3D 모델. 선=벽, 동그라미=문, 네모=창.
- 왼쪽 위 네모 4개=벽·문·창·맞춤 순서. ×=한쪽이 못 읽어 그 종류는 안 그림, ○=일부만 읽음, 넷째 칸 막대=맞춤점 이름이 다 없음(또는 이름 댄 요소의 자리를 모름).
- 노란 테두리=빠진 것이 있음.
- **그림은 합격 판정이 아닙니다.** 폭·두께·방·짝은 그림에 없습니다.
- 파일로 남길 때는 `>` 로 바로 적지 않고 `docs/plan_compare-contract.md` 의 저장 순서(이 설치본에 없으면 `plan_compare.py --help` 의 "To keep a picture")를 따릅니다.

보고에 `rounded` 가 있으면 그 벽 id 를 알려 주고, 좌표나 두께를 1 mm 에 맞춘 값이니 사람이 확인해야 한다고 말합니다.
