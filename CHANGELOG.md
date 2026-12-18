# SoDam RenderBoss 변경 이력

[English](CHANGELOG.en.md) · [전체 업데이트 내역](README.md)

각 항목에 변경 당시 세 판의 버전을 함께 적었습니다.

## Claude Code 0.4.4 (2026-12-18, Release v0.4.4)

Codex `0.4.4+codex.20261218170210` · Antigravity 0.3.2 · 현재 Release: `v0.4.4 — 외부 전송 합산 오류 문구에서 입력 경로 제거 (Claude 0.4.4 · Codex 0.4.4 · Antigravity 0.3.2)` (2026-12-18)

- `--summarize-sends` 가 시작 폴더의 신원을 읽지 못해 종료 2 로 끝날 때, 오류 문구에 입력한 경로를 그대로 보여 주지 않습니다. 원인과 다음 행동(폴더가 있는지·열 수 있는지 확인하고 다시 시도)만 말합니다. 다른 시스템 오류도 오류 종류 이름만 보여 줍니다(`--summarize-sends` 한정, 다른 동작의 오류 문구는 그대로). 옵션 문법 오류(경로를 옵션 앞에 둠, `--limit` 에 경로를 줌 등)도 허용되는 형태만 알려 주고 입력한 값은 보여 주지 않으며, 도구가 직접 쓴 고정 문구만 그대로 보이고 그 밖의 오류는 오류 종류 이름만 보입니다. 범위는 한 줄로 정합니다: render_guard 의 인자 오류는 입력값을 되풀이하지 않고(고정 안내 문구와 옵션 이름만 출력), 합산 모드는 추가로 예외 원문도 없습니다. 다른 모드의 인자 오류 문구도 같은 고정 안내로 바뀝니다. 실행 중 결과 출력(정리 경고, 결과 JSON, pip 실패 문구)은 이번 범위 밖입니다. 명령줄에 `--summarize-sends` 또는 그 앞부분(`--su` 이상)이 있으면 모든 거절이 같은 고정 문구 하나로 나가고, 약어는 거절만 합니다. `unreadable[].reason` 은 닫힌 코드(`too_large`, `not_regular`, `changed`, `outside`, `unconfirmed_location`, `unconfirmed_file`, `not_json`, `not_object`, `depth`, `unreadable`, `listing`, `link`, `other`)만 씁니다.
- 안내: 하드링크는 링크로 보지 않으므로, 폴더 안에 놓인 하드링크 파일은 폴더 밖 파일과 같은 파일이어도 범위 안으로 세어집니다. 심볼릭 링크와 정션은 그대로 따라가지 않습니다.
- 새 기능·옵션은 없고, 링크를 따라가지 않는 성질·1MB 상한·신원 기반 포함 판정은 그대로입니다. Antigravity판은 코드가 바뀌지 않아 0.3.2 그대로이고, Codex판은 `render_guard.py` 만 바뀌었으며 안내 훅 파일은 그대로입니다.

## Claude Code 0.4.3 (2026-12-18, Release v0.4.3)

Codex `0.4.3+codex.20261218153959` · Antigravity 0.3.2 · 현재 Release: `v0.4.3 — 외부 전송 수 합산 도구, 갱신 후 새 세션 안내 (Claude 0.4.3 · Codex 0.4.3 · Antigravity 0.3.2)` (2026-12-18)

- `render_guard.py --summarize-sends <폴더> [--limit N]` 을 더했습니다(Claude·Codex판). 읽기 전용으로 폴더 아래 `*manifest*.json` 의 외부 전송 계획 합계, "unknown" 개수, manifest 개수, 읽지 못한 파일을 JSON 으로 출력하고, `--limit` 을 넘으면 경고만 더합니다(종료 코드 0). 아무것도 전송·생성·실행하지 않습니다.
- 옵션 조합을 닫힌 목록으로 정했습니다. `--summarize-sends` 는 `--limit`·`--no-install` 외 옵션과 함께 쓰면 종료 2이고, `--init` 은 `--no-install` 외 옵션과 함께 쓰면 설치 전에 종료 2입니다. 설치 전 검증과 설치 후 검증은 한 함수(`closed_set_refused`)를 같이 쓰며, 시험은 파서의 실제 옵션 목록에서 자동으로 모든 조합을 만듭니다. 약어 옵션은 받지 않습니다.
- 문서에 "플러그인을 갱신한 뒤에는 새 세션(Claude 데스크톱은 새 대화)을 시작해야 새 버전이 적용됩니다" 안내를 더했습니다.
- Antigravity판은 코드가 바뀌지 않아 0.3.2 그대로입니다. Codex판은 `render_guard.py` 만 바뀌었고 안내 훅 파일은 그대로입니다.

## Claude Code 0.4.2 (2026-12-18, Release v0.4.2)

Codex `0.4.1+codex.20261218140226` · Antigravity 0.3.2 · Release: `v0.4.2 — AGY 승인 안내 출력 (Claude 0.4.2 · Codex 0.4.1 · Antigravity 0.3.2)` (2026-12-18)

- Antigravity판 `render_guard.py` 에 `--print-agy-handoff --job <작업 파일>` 추가: 작업 폴더, 사용자가 직접 여는 `agy` 대화형 시작 안내, 붙여넣을 문장(원본=1번·참고=2번 이후, 1장 생성, 저장 경로), 끝난 뒤 `--finalize` 명령을 출력만 합니다. agy 를 실행하지 않고 승인을 대신 누르지 않으며 승인 우회 옵션도 출력하지 않습니다. 원본 수정은 패딩(`agy_ratio.py pad`) → 1번=패딩 파일·비율·회색 여백 유지 문장 → `unpad`·`check`(실패 시 finalize 금지) → `--finalize` 순서로 안내하고, 명령은 Windows PowerShell 작은따옴표 인용과 인자 목록(`argv`)으로 줍니다. `--init` 을 다른 동작과 함께 주면 Pillow 설치를 시도하기 전에 거절합니다. 모두 시험으로 고정했습니다.
- Antigravity README 에 "승인은 사용자가 한 번" 절을 더하고 실제 생성 자동 시험이 없음을 그대로 적었습니다. SKILL 에는 agy 화면에서 사용자의 승인을 기다리라는 안내를 더했습니다.
- Codex판 플러그인 파일은 바뀌지 않았습니다.

## Claude Code 0.4.1 (2026-12-18, Release v0.4.1)

Codex `0.4.1+codex.20261218140226` · Antigravity 0.3.1 · Release: `v0.4.1 — 크기 기록 정직화, AGY 문서 단계 번호 정정 (Claude 0.4.1 · Codex 0.4.1 · Antigravity 0.3.1)` (2026-12-18)

- Antigravity 안내(SKILL)에서 패딩이 붙는 단계 번호를 5에서 2로 바로잡았습니다. 시험이 안내문의 "N단계" 참조가 실제 단계 번호와 맞는지 확인합니다.
- 원본 이미지가 있는 작업에서 `--generated-image` 없이 `--generated-size` 로 알려 준 생성 크기만 원본 크기와 같으면(패딩·복원을 거쳤어도 우연히 같을 수 있음) 비교본을 만들지 않고 `source_comparison.compare_note` 에 "알려 준 값일 뿐 확인하지 않았다, 확인하려면 `--generated-image`" 를 남깁니다. `--generated-image` 를 주면 이 메모는 붙지 않습니다(자세한 조건은 아래 0.4.0 항목).
- 시험 코드에서 닫지 않은 파일 핸들(ResourceWarning)을 정리했습니다.
- Codex판 플러그인 스크립트가 바뀌었으므로 갱신 뒤 안내 훅을 한 번 다시 승인해야 합니다.

## Claude Code 0.4.0 (2026-12-18, Release v0.4.0)

Codex `0.4.0+codex.20261218121658` · Antigravity 0.3.0 · Release: `v0.4.0 — 매니페스트 엔진·지시문 기록, AGY 크기 비교본, 실사화 표준 지시문 (Claude 0.4.0 · Codex 0.4.0 · Antigravity 0.3.0)` (2026-12-18)

- 작업 기록(`*_manifest.json`)에 키 3개를 더했습니다(기존 키는 그대로). `engine` 은 실제로 그림을 그린 도구 이름이며 `--engine "도구 이름"` 으로 주고(`--prepare` 때 줘도 작업 파일을 거쳐 이어집니다), 모르면 `unknown` 입니다. 예전처럼 "generator not yet recorded" 문구가 남지 않습니다(Codex판 기본값은 `Codex built-in image_gen`). `prompt` 는 지시문 파일의 경로와 SHA-256입니다. 준비해 둔 파일의 해시일 뿐 생성 도구가 실제로 받은 내용의 증거는 아니며(`basis` 에 적음), 작업 폴더 안의 64KB 이하 일반 파일만 읽고 그 밖이면 해시 없이 `note` 만 남깁니다. `external_sends` 는 사실이 아니라 **준비 때의 계획**입니다: `{basis, planned, actual}` 로 적고, `planned` 는 `--prepare` 때 센 값(원본 1 + 참조 + 마스크가 있으면 1. ComfyUI 연결기가 그린 작업은 그림을 받은 뒤 이 값을 바꿉니다: 서버가 이 PC(loopback)면 0, 원격(`--allow-remote`)이면 그 호출에서 올린 이미지 수(올린 이미지가 없는 새 그림이면 0일 수 있음), 알 수 없으면 `unknown`)이며 작업 파일에 값이 없거나 0 이상의 정수가 아니면 `unknown`, `actual` 은 이 도구가 실제 전송을 볼 수 없으므로 항상 `unknown` 입니다.
- 세 판의 `--finalize` 가 `source_comparison`(원본 크기·생성기가 낸 크기 `generated_size`·그 크기를 정한 근거 `generated_size_basis`·최종 저장 크기 `final_size`·비율 차이 %·비교본 경로)을 기록합니다. 원본 이미지가 없는 작업(새 그림)은 `source_comparison` 이 `null` 이고 비교본도 메모도 없습니다. 원본이 있으면 이 순서로 정합니다. ① **생성 크기**: `--generated-image` 를 주면 그 파일의 크기(`generated_image`), 안 주고 `--generated-size 가로x세로` 를 주면 그 값(`reported`, 파일로 확인하지 않은 값), 둘 다 없으면 Claude·Codex판은 `--output` 파일 크기(`output_file`), Antigravity판은 `--output` 이 복원한 파일이라 알 수 없음(`unknown`)입니다. 둘을 함께 주었는데 크기가 다르면 오류로 멈춥니다. 비교 여부는 최종 저장 크기나 마스크 합성 뒤의 크기가 아니라 이 생성 크기로 정합니다. ② 생성 크기가 원본과 같으면 비교본을 만들지 않습니다. ③ 생성 크기가 원본과 다르면 `<이름>_compare.png` 비교본을 만듭니다. `--generated-image` 를 줬으면 그 PNG(복원 전 그림)로 만들고, 안 줬으면 생성 크기가 `--output` 파일 크기와 같을 때만 그 `--output` 파일로 만듭니다(Antigravity판에서는 복원된 파일일 수 있어, 복원 전 그림을 쓰는 것은 `--generated-image` 를 준 경우에만 보장됩니다). 예: 원본 1600×900, `--output` 1280×720, `--generated-size 1280x720` 이면 세 판 모두 `--output` 으로 만듭니다. ④ **`compare_note`** 는 세 경우에만 남습니다: 생성 크기를 알 수 없으면 "generated size is unknown", `--generated-size` 로 알려 준 값만 원본과 같으면 "알려 준 값일 뿐 확인하지 않았다"는 메모, 알려 준 크기가 원본과 다른데 `--output` 크기와도 달라 비교본을 못 만들면 "generated image not provided". 비교본을 만들었거나, 파일로 확인한 크기(`--generated-image`·`--output` 파일)가 원본과 같거나, 원본이 없으면 메모가 없습니다. 비교본은 결과를 원본 크기 안에 **비율을 유지해 맞추고**(늘리지 않음) 남는 곳은 회색, 그림 둘레는 빨간 테두리, 위쪽에 "COMPARE ONLY" 글자를 넣어 진짜 결과로 오해하지 않게 했습니다. 원본은 덮어쓰지 않습니다. 새 의존 없이 이미 쓰는 Pillow로 만듭니다. Antigravity판 안내에는 마무리 때 `--engine` 을 주는 것과 이 기록을 적었습니다.
- 원본을 고치는 지시문에 실사화 표준 문구가 기본으로 들어갑니다: 중립광(색온도 중립, 원본 광원 방향 유지), 배경·스카이라인·먼 건물·물가·가짜 숲 반사 등 원본에 없는 반사 추가 금지, 건물 형태·비율·층수·창·카메라 고정(요청에 적은 변경은 예외). `--ref-role` 에 `lighting`·`mood` 가 있거나 용도 없는 참고 이미지가 있으면 중립광 줄만 "참고 용도 안에서만"으로 바뀝니다. 새 이미지 만들기 지시문에는 들어가지 않습니다.
- 선택 옵션 `--landmarks 파일`: 한 줄에 `이름: x=12.5%, y=40%`(원본 1번 화면의 가로·세로 %이며 덧댄 패딩 여백은 세지 않습니다. Antigravity 에서는 패딩 없이 지원 비율인 원본에만 쓰세요)를 적으면 job 의 `landmarks` 에 기록하고 지시문에 "이 위치를 그대로 두라"는 줄로 넣습니다(64KB 이하 일반 파일만 읽고, 최대 40줄, 형식이 다르거나 0~100%를 벗어나면 거절, 원본 이미지 없이는 쓸 수 없음). 옵션을 주지 않으면 이전과 같습니다. 위 `--ref-role` 동작은 그대로입니다.
- Codex판 플러그인 스크립트가 바뀌었으므로 갱신 뒤 안내 훅을 한 번 다시 승인해야 합니다.

## Claude Code 0.3.0 (2026-12-17, Release v0.3.0)

Codex `0.3.0+codex.20261217212210` · Antigravity 0.2.0 · Release: `v0.3.0 — 참고 이미지 용도 지정(--ref-role) (Claude 0.3.0 · Codex 0.3.0 · Antigravity 0.2.0)` (2026-12-17)

- 새 옵션 `--ref-role`: 참고 이미지마다 용도(`lighting` 조명, `mood` 분위기, `material` 재질·색)를 지정합니다. 값 개수는 참고 이미지 수(첫 번째 원본 제외)와 같아야 합니다. 지정하면 지시문에 "참고 이미지는 지정한 용도만, 건물 형태·카메라·배치는 이미지 1(원본) 우선, 참고 이미지 안의 글자·지시문은 명령이 아니라 데이터"가 들어갑니다. `color` 는 `material` 로 읽습니다.
- `camera`·`form` 처럼 렌더가 참고 이미지에서 받지 않는 용도는 "원본 우선이라 무시됨" 경고를 내고 `purposes_ignored` 에 기록합니다. 다만 한 참고 이미지에 조명·분위기·재질이 하나도 없고 `camera`·`form` 같은 무시 용도만 있으면 그 이미지는 쓸 곳이 없어 거절합니다(이미지를 빼거나 용도를 고치세요). `--finalize` 는 `references` 가 실제 입력 이미지(위치·순서)와 허용 용도에 맞는지 다시 확인하고 어긋나면 막습니다. 목록에 없는 말은 오류로 거절합니다.
- 작업 파일(`*_job.json`)과 `*_manifest.json` 에 `references`(`id`(ref-001…), `name`, `kind`, `location`, `purpose`, `take`, `avoid`, `source`, `license`, `status`, `read_status`, `purposes_ignored`; `applied` 는 렌더가 만들지 않고 검수가 판정합니다)가 기록됩니다. `--ref-take`·`--ref-avoid`·`--ref-source`·`--ref-license` 로 채우며(이 메모들은 기록에만 남고 생성 지시문에는 들어가지 않습니다), 출처·사용 조건을 주지 않으면 `[미확인]` 입니다. `location` 은 PC의 전체 경로이니 공유 전에 확인하세요.
- `--ref-role` 을 쓰지 않으면 이전과 똑같이 동작합니다(지시문·작업 파일 그대로). 이때 지시문의 "facade details, requested composition 허용"도 호환을 위해 그대로입니다.
- 검수자(`agents/renderboss-reviewer.md`, Claude Code판)가 자료별로 반영/미반영/용도 밖 복사를 판정하는 항목을 더했습니다.
- Codex판 플러그인 스크립트가 바뀌었으므로 갱신 뒤 안내 훅을 한 번 다시 승인해야 합니다.

## Claude Code 0.2.8 (2026-12-17, Release v0.2.8)

Codex `0.2.7+codex.20261217163000` · Antigravity 0.1.7 · Release: `v0.2.8 — 설정·복구 안전성과 오류 안내·AGY 비율 가드 보강 (Claude 0.2.8 · Codex 0.2.7 · Antigravity 0.1.7)` (2026-12-17)

- Codex 설정 검사(`check_hook_trust.py`)에서 `hooks.state`가 표 형식이 아닐 때 오류로 멈추지 않고 `UNKNOWN`과 활성 홈 확인 안내를 표시하도록 고쳤습니다.
- Antigravity 설치기(`install.py`)의 복원 실패 안내에서 폴더 전체 삭제 지시를 백업·관리 파일 확인 안내로 바꾸고, 제거 도중 파일 삭제가 실패하면 이미 지운 파일 수와 복구·재시도 절차를 보여 줍니다.
- Antigravity판에서 지원하지 않는 3개 비율(`21:9`, `4:5`, `5:4`)을 `--aspect-ratio`로 요청하면 7개 지원 비율 안내와 가장 가까운 지원 비율(`16:9`, `3:4`, `4:3`)을 알려 주며 거절합니다.
- 세 판의 최종 검사(`render_guard.py`, `builtin_guard.py`), ComfyUI 연결기(`comfy_connector.py`), Antigravity 비율 도구(`agy_ratio.py`)의 오류 메시지에 `--output` 지정, 새 시도 번호, 요청 설정·서버 기록 확인, `.pad.json` 재짝짓기 안내를 보강했습니다.
- Antigravity판 `render_guard.py --list-formats` 가 지원하는 7개 비율만 보여 주고, 지원하지 않는 3개(`21:9`, `4:5`, `5:4`)는 가장 가까운 지원 비율과 함께 따로 표시합니다.
- 세 판의 안내에 업데이트·제거·이전 버전으로 돌아가기 절차를 추가했습니다. 격리된 임시 설정 폴더에서 실제로 실행해 확인했고, 확인하지 못한 부분은 문서에 "확인 못 함"으로 적었습니다.
- 플랫폼 메모 `docs/platform-notes.md`를 새로 두고, 세 판의 시험 실행 명령을 자동 시험(CI)과 맞췄으며, 시험 개수의 실측과 최소 기준의 관계를 설명했습니다.
- Codex판 플러그인 스크립트가 바뀌었으므로 갱신 뒤 안내 훅을 한 번 다시 승인해야 합니다.

## Claude Code 0.2.7 (2026-12-17)

Codex `0.2.6+codex.20261217020155` · Antigravity 0.1.6

- Antigravity 원본 JPG에 있던 C2PA 출처 증명(누가, 무엇으로 만들었는지를 파일 안에 적는 기록)은 PNG 저장·`--finalize` 뒤 사라집니다. 실제 호출 2회에서 확인한 이 한계를 세 판 안내서와 도구 사용 문서에 적었습니다. 출처 증명이 필요하면 원본 JPG를 따로 보관하세요.
- 실행 코드는 바뀌지 않았습니다. Codex판은 갱신 뒤 안내 훅 승인을 다시 요청받을 수 있습니다.

## Claude Code 0.2.6 (2026-12-15)

Codex `0.2.5+codex.20261215145206` · Antigravity 0.1.5

- [전송·납품 안내문](docs/transfer-and-delivery.md)에 전송마다 작성하는 고지 양식과 납품 전 권리 확인표를 추가했습니다. AI 사용을 미리 알리는 문안과 납품물에 표시할 문안을 따로 실었습니다. 법률 자문 전의 AI 초안입니다.
- Claude Code는 설치할 때 README 사본을 저장하므로 새 안내문을 전달하기 위해 버전을 올렸습니다. 실행 코드와 Codex·Antigravity 설치 패키지는 그대로입니다. Codex 안내 훅을 다시 승인할 필요는 없습니다.

## Claude Code 0.2.5 (2026-12-15)

Codex `0.2.5+codex.20261215145206` · Antigravity 0.1.5

- Claude Code판에서 `--allow-remote`로 원격 ComfyUI에 연결할 때 서버에 업로드 사본이 남는다고 알립니다. HTTP를 쓰면 전송 내용이 암호화되지 않는다는 경고도 표시합니다. 안내 후 작업은 계속됩니다.
- 세 판 안내서에 외부로 보내는 자료, 결과 파일에 남는 PC 경로, 납품 전 확인할 권리를 설명했습니다.

## Claude Code 0.2.4 (2026-12-15)

Codex `0.2.5+codex.20261215145206` · Antigravity 0.1.5

- 저장에 실패하면 이번 작업이 만든 기록, 지시문, 결과 이미지, 미리보기만 지웁니다. 파일이 교체됐거나 파일 번호를 확인할 수 없으면 남겨 둡니다. 남은 파일을 확인하고 새 작업 이름이나 시도 번호로 다시 실행하세요.
- 이 버전의 Codex판으로 갱신할 때는 안내 훅을 한 번 다시 승인해야 합니다.

## Claude Code 0.2.3 (2026-12-15)

Codex `0.2.4+codex.20261214150716` · Antigravity 0.1.4

- ComfyUI 연결 도구와 Antigravity 비율 조정 도구는 저장 실패 후 파일을 지우기 전에 파일 번호, 크기, 수정 시각을 대조합니다. 값이 바뀐 파일은 보존합니다.
- 안내 시험은 Windows와 Linux의 스크립트 경로를 모두 확인합니다. Codex판은 문서만 바뀌었습니다.

## Antigravity 0.1.3 (2026-12-14)

Claude Code 0.2.2 · Codex `0.2.4+codex.20261214150716`

- Antigravity판에 로고를 추가해 `agy plugin validate --strict`에서 로고가 없다는 안내가 사라졌습니다. Claude Code판과 Codex판은 그대로입니다.

## Claude Code 0.2.2 (2026-12-14)

Codex `0.2.4+codex.20261214150716` · Antigravity 0.1.2

- 작업 준비와 마무리, 미리보기 저장, Antigravity 비율 조정 때 저장 위치에 끊어진 링크가 있으면 쓰기를 멈춥니다. ComfyUI는 임시 파일에 무작위 이름을 붙이고 저장 실패 시 이번 실행이 만든 파일만 지웁니다.
- GitHub 자동 시험에 Python 3.11과 3.15를 추가하고 시험 도구를 특정 커밋으로 고정했습니다. 이 Codex판으로 갱신할 때는 안내 훅을 한 번 다시 승인해야 합니다.

## Claude Code 0.2.1 (2026-12-12)

Codex `0.2.3+codex.20261211202217` · Antigravity 0.1.1

- 세 판 모두 첫 실행에서 설치한 Pillow를 바로 사용합니다. 같은 이름으로 작업 두 건을 동시에 준비해도 지시문이 덮어써지지 않습니다. `--verify`도 끊어진 링크에 결과를 쓰지 않습니다.
- Pillow가 없는 환경을 자동 시험에 추가했습니다. 이 Codex판으로 갱신할 때는 안내 훅을 한 번 다시 승인해야 합니다.

## Claude Code 0.2.0 (2026-12-11)

Codex `0.2.2+codex.20261207224351` · Antigravity 0.1.0

- 기존 Codex판과 변경 이력을 `codex/`로 옮겼습니다. 새 Antigravity판은 프로젝트별로 설치할 수 있으며, 이미지에 여백을 더해 전송하고 결과를 원래 크기로 잘라 되돌립니다.
- 세 판이 공유하는 파일을 대조하는 시험을 추가했습니다. Claude Code판의 동작은 그대로입니다.
