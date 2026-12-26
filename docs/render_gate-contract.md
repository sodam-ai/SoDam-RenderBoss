# render_gate 연결 계약 (schema 1)

> 이 파일의 표(`<!-- contract:… -->` 아래)는 `tests/test_render_gate_contract.py` 가 코드와 필드·값을 하나씩 대조합니다. 표의 첫 칸(역따옴표 이름)을 늘리거나 줄이면 시험이 실패합니다. 표 밖의 문장은 읽는 사람을 위한 설명입니다.

## 이 문서는 무엇인가

`render_gate`(`scripts/render_gate.py`)는 사진 파일을 읽기만 하고 **힌트**를 JSON 한 줄로 출력하는 도구입니다. 다른 도구(턴키, 소담 ARCH-GATES 등)가 이 출력을 읽어 쓸 때 지켜야 할 약속이 이 문서입니다. 약속은 **schema 1** 기준입니다.

- `check`·`review` 는 **판정을 내리지 않습니다.** 합격·불합격을 말하지 않고, 작업을 막지도 않습니다. 예외는 [video-check](#video-check-영상-전-확인) 하나입니다. 기록이 준비됐는지 `ready` 와 종료 코드로 알려 줍니다.
- 사람이 있는지도 찾지 않습니다. `person` 은 **항상 `unknown`** 입니다.
- 파일을 쓰지 않고, 그림을 만들지 않고, 인터넷에 접속하지 않습니다(코드에 네트워크 모듈이 없습니다). 다만 작업 폴더(`--root`)가 공유·원격 폴더이면 그 폴더 읽기는 운영체제가 하며, 이 PC 에서 시험하지 않았습니다(미확인).
- 호출하는 쪽은 이 출력으로 **PASS 를 만들어서는 안 됩니다.** 가장 좋은 결과도 "힌트 없음"이고, 확신이 없으면 `UNKNOWN` 으로 둡니다(아래 "UNKNOWN 규칙").

## 먼저 알아 둘 것: 세 가지를 섞지 마세요

출력에는 서로 다른 세 가지 정보가 함께 들어 있습니다. 이 셋을 하나로 합쳐 읽으면 안 됩니다.

| 무엇 | 어디에 있나 | 말해 주는 것 | 말해 주지 않는 것 |
|---|---|---|---|
| ① 실행 상태 | 종료 코드(exit), `run` | 프로그램이 돌았는지, 파일을 모두 읽었는지 | 그림이 좋은지 나쁜지 |
| ② 힌트 | `findings`, `problems`, `derived[].status` | 사진에서 눈에 띈 점(반복 무늬, 빈 면, 확대, 파생 사진 크기 불일치 등) | 판정. 힌트가 없다고 안전한 것도 아닙니다 |
| ③ 사람 검수 증거 | `review` | 입력 파일에 **사람이 적은** 검수 기록 | 누가 실제로 봤는지. 도구는 검증하지 않습니다 |

- **exit 0 에도 힌트가 나옵니다.** exit 0 은 "돌았고 모든 파일을 읽었다"는 뜻일 뿐, 통과가 아닙니다.
- **exit 1 에도 `run` 이 `ok` 입니다.** exit 1 은 "돌았지만 일부 파일을 못 읽었다"(부분 결과)입니다.
- `human_confirmed`, `pass` 같은 값은 입력 파일에 적힌 글자일 뿐입니다. 도구는 그것이 사실인지 확인하지 않습니다.
- 선택 입력인 `result` 가 요청에 없으면 그 항목은 판단할 것이 없고 출력의 `result` 는 `null` 입니다.
- `id`, `item`, `review_id` 는 **한 번 호출 안에서만** 쓰는 번호입니다. 호출이 달라지면 같은 번호가 같은 사진을 뜻한다는 보장이 없습니다. 호출 사이의 연결은 호출하는 쪽이 따로 확인해야 합니다. `input_sha256` 은 검수 파일 하나만 가리킵니다.

## 호출 방법과 종료 코드

```
python scripts/render_gate.py check  --root <작업 폴더> --requests <요청 파일.json> [--enlarge-limit 1000..10000]
python scripts/render_gate.py review --root <작업 폴더> --record <검수 기록.json> [--of N]
python scripts/render_gate.py review --template N        (N 은 1..50, 빈 틀을 출력)
python scripts/render_gate.py video-check --root <작업 폴더> --cuts <컷 목록.json> --record <검수 기록.json>
```

`--root`(작업 폴더, 생략하면 현재 폴더)는 절대 경로나 공유(UNC) 경로도 쓸 수 있습니다. 그 밖의 경로(요청 파일, 사진, 파생 사진, 검수 기록)는 모두 작업 폴더 아래의 **짧은 상대 경로**입니다(드라이브 글자·서버 이름·`..` 없음). 요청 파일은 `{"version": 1, "items": [...]}` 모양이고 항목은 1~50 개입니다.

| 종료 코드 | 뜻 | stdout |
|---|---|---|
| 0 | `check`: 돌았고 모든 파일을 읽음. `review --record`: 검수 기록 파일 하나를 읽었고 모양이 맞음. `review --template`: 읽는 파일 없이 빈 틀만 출력 | JSON 한 줄 |
| 1 | 돌았지만 일부 파일을 못 읽음(`problems` 참고). `check` 에만 있음 | JSON 한 줄(부분 결과) |
| 2 | 거부 또는 실패 | **비어 있음.** 사람용 문장이 stderr 에 나옴 |

- `review` 의 종료 코드는 0 또는 2 뿐입니다.
- `--help` 는 exit 0 이지만 JSON 이 아닙니다.
- **stderr 의 문구·줄 수·접두사는 기계가 판정하는 조건으로 쓰지 마세요.** 사람이 읽는 글이고 바뀔 수 있습니다. 인자 오류일 때는 usage 줄이 더 나올 수도 있습니다.
- JSON 은 줄바꿈 전 길이가 256 KiB(262144 바이트) 이하이고 키는 정렬되어 있습니다.
- `files` 한도(400)는 한 번 호출이 읽는 파일 수이며 **요청 파일도 세어 넣습니다.**

## 표를 읽는 법

아래 표는 이름과 타입만 적습니다. 값의 범위와 "항상 있는가"는 표 위의 설명에 있습니다. 새 필드는 표에 **추가만** 될 수 있고(아래 "버전 규칙"), 기존 이름·타입·뜻은 바뀌지 않습니다.

## check 최상위

`tool` 은 `render_gate`, `schema` 는 `1`, `command` 는 `check` 입니다. `run` 은 지금 `ok` 만 나오지만, 호출하는 쪽은 다른 값이 오면 `UNKNOWN` 으로 처리합니다. `items` 는 요청 순서대로 1~50 개입니다. `findings_total` 은 모든 항목의 `findings` 개수 합, `problems_total` 은 `problems` 개수 합이며 0 보다 크면 종료 코드가 1 입니다. `needs_other_eyes` 는 어느 항목이든 true 이면 true 입니다(사람의 눈이 필요하다는 힌트). `notice` 는 고정 문장이고 문구는 판정에 쓰지 않습니다.

<!-- contract:check.top -->

| 이름 | 타입 |
|---|---|
| `tool` | str |
| `schema` | int |
| `command` | str |
| `run` | str |
| `items` | list |
| `findings_total` | int |
| `needs_other_eyes` | bool |
| `problems_total` | int |
| `limits` | object |
| `notice` | str |

## limits 칸

모두 정수입니다. 기본값은 반복 무늬 `grid_limit_permille` 500, 빈 면 `empty_limit_permille` 700, 확대 `enlarge_limit_x1000` 1250(=1.25배, `--enlarge-limit` 으로 1000~10000), 분석 가장자리 `analysis_edge` 512, 파일 수 `files` 400 입니다. 힌트는 한도 **이상**에서, 확대는 한도 **초과**에서 나옵니다.

<!-- contract:check.limits -->

| 이름 | 타입 |
|---|---|
| `grid_limit_permille` | int |
| `empty_limit_permille` | int |
| `enlarge_limit_x1000` | int |
| `analysis_edge` | int |
| `files` | int |

## items[] 한 항목

`id` 는 요청 목록에서의 자리(1부터, 1~50)입니다. 입력에 적은 `id` 글자는 출력에 다시 나오지 않습니다. `original` 은 필수 입력이고, 읽지 못하거나 해석하지 못하면 출력의 `original` 만 `null` 이 되며 `problems` 에 이유가 적힙니다. `result` 는 요청에 없거나 읽지 못하면 `null` 입니다. `person` 은 항상 `unknown`, `derived` 는 0~8 개, `findings` 는 정렬되어 있고 중복이 없습니다. `problems` 는 **발생한 순서 그대로**이고 같은 값이 겹칠 수 있습니다(정렬·중복 제거를 하지 않습니다). `needs_other_eyes` 는 `findings` 나 `problems` 가 있으면 true 입니다.

<!-- contract:check.item -->

| 이름 | 타입 |
|---|---|
| `id` | int |
| `original` | object \| null |
| `result` | object \| null |
| `person` | str |
| `derived` | list |
| `findings` | list |
| `problems` | list |
| `needs_other_eyes` | bool |
| `review` | object |

## original·result 사진 요약

`bytes` 는 32 MiB 이하, `sha256` 은 64 자리 16진수입니다. `grid_score_permille`, `empty_permille` 은 0~1000 이고 사진이 너무 작거나 평평하면 `null` 일 수 있습니다. 점수 키 네 개(`grid_score_permille`, `empty_permille`, `grid_reason`, `empty_reason`)는 **항상 있고**, 점수만 `null` 이 될 수 있습니다. `grid_reason` 은 `null`·`too_small`·`flat`, `empty_reason` 은 `null`·`too_small` 입니다.

<!-- contract:check.picture -->

| 이름 | 타입 |
|---|---|
| `width` | int |
| `height` | int |
| `bytes` | int |
| `sha256` | str |
| `grid_score_permille` | int \| null |
| `grid_reason` | str \| null |
| `empty_permille` | int \| null |
| `empty_reason` | str \| null |

## result 에만 더 있는 칸

`result` 에만 있습니다. 가로세로 비율이 원본과 **2% 넘게 다르면** "비율이 다름"(`aspect_changed` 가 true)이고, 이때 `scale_x1000` 과 `enlarged` 는 `null` 입니다. `original` 이 없을 때도 이 세 칸은 `null` 입니다. `scale_x1000` 은 원본의 몇 배인지를 1000 배로 적은 값(1500 = 1.5배)입니다.

<!-- contract:check.result_extra -->

| 이름 | 타입 |
|---|---|
| `aspect_changed` | bool \| null |
| `scale_x1000` | int \| null |
| `enlarged` | bool \| null |

## derived[] 항목

파생 사진(썸네일, 전후 비교, 세로 자르기)을 실제 파일에서 확인한 결과입니다. 이름은 코드 그대로 `kind`, `declared`(요청이 적은 크기, 각 1~65535), `actual`(읽은 크기, 못 읽으면 `null`), `sha256`, `status`, `code` 입니다. `code` 는 `status` 가 `unchecked` 일 때만 값이 있고 아니면 `null` 입니다. 입력 요청의 파생 항목(`kind`, `path`, `size`)과 이름이 다르니 섞어 읽지 마세요.

<!-- contract:check.derived -->

| 이름 | 타입 |
|---|---|
| `kind` | str |
| `declared` | list |
| `actual` | list \| null |
| `sha256` | str \| null |
| `status` | str |
| `code` | str \| null |

## item.review

`check` 출력의 `review` 는 "다른 눈이 보면 좋겠다"는 표시일 뿐입니다. `needs_other_eyes` 가 true 이면 `state` 는 `review_requested` 이고, 아니면 `null` 입니다. `model` 과 `verdict` 는 여기서 항상 `null` 입니다. `human_confirmed` 는 이 표에서는 나오지 않습니다. 곧 **`check` 출력에는 사람 검수 증거가 없습니다**("검수 증거 없음" 상태). 검수 기록은 `review` 명령의 출력이나 호출하는 쪽의 별도 기록에서만 볼 수 있습니다.

<!-- contract:check.review -->

| 이름 | 타입 |
|---|---|
| `state` | str \| null |
| `model` | null |
| `verdict` | null |

## review 최상위

`review` 명령의 출력입니다. `reviews` 는 1~150 개이고, `input_sha256` 은 `--record` 이면 64 자리 16진수, `--template` 이면 `null` 입니다. `models` 와 `verdicts` 는 아래 고정 목록입니다. 이 명령은 아무것도 저장하지 않고, 입력에 적힌 기록을 모양만 확인해서 번호를 붙여 돌려줍니다.

<!-- contract:review.top -->

| 이름 | 타입 |
|---|---|
| `tool` | str |
| `schema` | int |
| `command` | str |
| `run` | str |
| `reviews` | list |
| `input_sha256` | str \| null |
| `models` | list |
| `verdicts` | list |
| `notice` | str |
| `unseen_report` | object |
| `contradictions` | list |
| `unseen_codes` | list |

## reviews[] 항목

`review_id` 는 도구가 1부터 붙이는 번호입니다(입력의 번호는 받지 않습니다). `item` 은 1~50 입니다. 상태별 조합은 다음과 같습니다. `review_requested` 는 `model`·`verdict` 둘 다 `null`, `review_recorded` 는 둘 다 값이 있음, `human_confirmed` 는 `model` 이 `null` 이고 `verdict` 에 값이 있음입니다. `(item, state, model)` 이 같은 기록을 두 번 적을 수 없습니다. 입력에는 선택 칸 `sha256`(그림 파일 지문, 소문자 16진수 64자. `null`·대문자·다른 길이는 거부)을 적을 수 있습니다. `sha256` 이 있는 줄의 겹침 기준은 `(state, model, sha256)` 이고, 없는 줄은 `(item, state, model)` 그대로입니다. `review` 출력의 `sha256` 은 입력에 적은 줄에만 나옵니다. `--template N` 은 N 이 1..50 이고 `review_id`·`item` 이 1..N 순서로 나옵니다. **`human_confirmed` 와 `pass` 는 입력에 적힌 값일 뿐 도구가 검증하지 않습니다.**

<!-- contract:review.entry -->

| 이름 | 타입 |
|---|---|
| `review_id` | int |
| `item` | int |
| `state` | str |
| `model` | str \| null |
| `verdict` | str \| null |
| `unseen` | list |

## derived.kind 값

<!-- contract:enum.kinds -->

| 값 |
|---|
| `before_after` |
| `thumbnail` |
| `vertical_crop` |

## review state 값

<!-- contract:enum.states -->

| 값 |
|---|
| `human_confirmed` |
| `review_recorded` |
| `review_requested` |

## verdict 값

<!-- contract:enum.verdicts -->

| 값 |
|---|
| `fail` |
| `needs_eyes` |
| `pass` |

## model 값

<!-- contract:enum.models -->

| 값 |
|---|
| `antigravity` |
| `claude` |
| `codex` |
| `gemini` |
| `gpt` |
| `other` |

## unseen 입력 규칙 (review --record)

검수 기록의 한 줄은 `item`·`state`·`model`·`verdict` 네 키에 더해 선택 키 `unseen` 을 가질 수 있습니다(`review_requested` 에도 허용). `unseen` 은 문자열 목록이며 최대 8개입니다. 이 칸은 그림 검토 전용입니다. 이 코드를 썼다고 영상·소리 검수가 되지는 않습니다.

- 받는 이유 코드는 9개(표 "unseen 코드 값")이고, 도구가 이유에서 묶음(`what`)과 본 정도(`how`)를 계산합니다.
- 예약 코드 4개(`video_not_played`·`audio_not_heard`·`frames_not_sampled`·`drawing_unread`)는 지금은 받지 않으며 거부합니다(종료 2, stdout 비어 있음).
- 같은 알려진 코드를 한 기록에 두 번 적거나, 목록이 아니거나, 문자열이 아닌 값이 있으면 거부합니다(종료 2).
- 한 항목의 이유는 그 항목의 모든 기록을 합쳐 서로 다른 것 8개까지입니다. 9개째부터는 거부합니다(종료 2).
- 같은 항목에서 같은 이유가 두 기록에 있어도 거부합니다(종료 2). 예외로 `unknown_value` 만 몇 번 나오든 한 번으로 셉니다.
- 위 목록에도 예약 목록에도 없는 문자열은 거부하지 않습니다. 한 기록 안의 그런 문자열은 모두 합쳐 `unknown_value` 한 건으로 세고, 적은 원문은 출력에 보여 주지 않습니다.
- `--of N`(1~50, 숫자 1~2자리)은 `--record` 와 함께만 쓸 수 있습니다. 주면 `unreviewed_total` 이 1~N번 중 `review_recorded`·`human_confirmed` 기록이 없는 항목 수가 되고, 주지 않으면 `null` 입니다(0 이 아님). `--template` 과 함께 쓰거나 항목 번호가 N 보다 크면 거부합니다(종료 2).
- `--template N` 출력은 기록마다 `unseen` 이 `[]`, `unreviewed_total` 이 N, `coverage` 가 `incomplete` 입니다.

**이유 코드와 계산되는 값** (이 표는 시험이 비교하는 표가 아닙니다. 코드와의 비교는 아래 "unseen 코드 값"·"unseen what 값"·"unseen how 값" 표가 합니다.)

| 이유 코드 | `what` | `how` |
|---|---|---|
| `not_opened` | `image` | `not_checked` |
| `region_not_viewed` | `region` | `viewed` |
| `text_unreadable` | `text` | `viewed` |
| `detail_too_small` | `image` | `viewed` |
| `mask_inside_unchecked` | `mask` | `viewed` |
| `reference_not_opened` | `reference` | `not_checked` |
| `measured_only` | `image` | `measured_only` |
| `tool_unavailable` | `image` | `not_checked` |
| `unknown_value` | `image` | `not_checked` |

**검수자 판정과 기록의 대응.** 통과 = `verdict: pass` 에 `unseen` 이 비어 있음, 의심 = `needs_eyes`, 실패 = `fail`, **미확인 = `needs_eyes` 에 `unseen` 이유가 1개 이상**. 규격·비율처럼 이미 숫자로 확인한 항목은 `measured_only` 로 적지 않습니다.

## unseen_report (review 출력)

<!-- contract:review.unseen_report -->

| 이름 | 타입 |
|---|---|
| `schema` | int |
| `unseen_total` | int |
| `unreviewed_total` | int \| null |
| `contradictions_total` | int |
| `coverage` | str |
| `unseen_items` | list |

## unseen_report.unseen_items[] 항목

<!-- contract:review.unseen_item -->

| 이름 | 타입 |
|---|---|
| `id` | int |
| `what` | str |
| `reason` | str |
| `how` | str |

## contradictions[] 항목

<!-- contract:review.contradiction -->

| 이름 | 타입 |
|---|---|
| `review_id` | int |
| `item` | int |
| `code` | str |

## unseen 코드 값

<!-- contract:enum.unseen_codes -->

| 값 |
|---|
| `detail_too_small` |
| `mask_inside_unchecked` |
| `measured_only` |
| `not_opened` |
| `reference_not_opened` |
| `region_not_viewed` |
| `text_unreadable` |
| `tool_unavailable` |
| `unknown_value` |

## contradiction 코드 값

<!-- contract:enum.contradiction_codes -->

| 값 |
|---|
| `measured_only_with_pass` |
| `pass_with_unseen` |

## unseen what 값

<!-- contract:enum.unseen_what -->

| 값 |
|---|
| `image` |
| `mask` |
| `reference` |
| `region` |
| `text` |

## unseen how 값

<!-- contract:enum.unseen_how -->

| 값 |
|---|
| `measured_only` |
| `not_checked` |
| `viewed` |

## coverage 값

<!-- contract:enum.coverage -->

| 값 |
|---|
| `incomplete` |
| `none_recorded` |
| `scope_unknown` |

## derived.status 값

<!-- contract:enum.derived_status -->

| 값 |
|---|
| `mismatch` |
| `missing` |
| `ok` |
| `unchecked` |

## grid_reason 값 (null 도 가능)

`null` 은 점수를 낼 수 있었다는 뜻입니다. 이유 값은 점수가 `null` 일 때 왜인지를 말합니다.

<!-- contract:enum.grid_reason -->

| 값 |
|---|
| `flat` |
| `too_small` |

## empty_reason 값 (null 도 가능)

<!-- contract:enum.empty_reason -->

| 값 |
|---|
| `too_small` |

## findings 값

`original_`·`result_` 로 시작하는 값은 어느 사진에 대한 힌트인지를 뜻합니다. `derived_ok` 라는 값은 없습니다(문제 없으면 아무것도 적지 않습니다). 목록에 없는 값이 오면 호출하는 쪽은 `UNKNOWN` 으로 처리합니다.

<!-- contract:enum.findings -->

| 값 |
|---|
| `aspect_changed` |
| `derived_mismatch` |
| `derived_missing` |
| `derived_unchecked` |
| `enlarged` |
| `original_grid_repeat` |
| `original_mostly_empty` |
| `result_grid_repeat` |
| `result_is_original` |
| `result_mostly_empty` |

## problems 값

`problems` 는 힌트가 아니라 **읽지 못한 이유**입니다. `problems_total` 이 0 보다 크면 종료 코드는 1 입니다. `derived_missing` 은 선언한 파생 사진이 없다는 뜻입니다.

<!-- contract:enum.problems -->

| 값 |
|---|
| `derived_changed` |
| `derived_color` |
| `derived_depth` |
| `derived_format` |
| `derived_frames` |
| `derived_image_size` |
| `derived_link` |
| `derived_missing` |
| `derived_not_file` |
| `derived_outside` |
| `derived_path` |
| `derived_too_large` |
| `derived_unreadable` |
| `original_changed` |
| `original_color` |
| `original_depth` |
| `original_format` |
| `original_frames` |
| `original_image_size` |
| `original_link` |
| `original_not_file` |
| `original_outside` |
| `original_path` |
| `original_too_large` |
| `original_unreadable` |
| `result_changed` |
| `result_color` |
| `result_depth` |
| `result_format` |
| `result_frames` |
| `result_image_size` |
| `result_link` |
| `result_not_file` |
| `result_outside` |
| `result_path` |
| `result_too_large` |
| `result_unreadable` |

## 막을 위험과 막는 방법

| 위험 | 막는 방법 |
|---|---|
| exit 0 이나 `run` 이 `ok` 인 것을 "통과"로 오해 | exit 0 은 "돌았고 읽었다"일 뿐입니다. 힌트는 exit 0 에도 나옵니다. 호출하는 쪽은 PASS 를 만들지 않습니다 |
| exit 2 에서 빈 stdout 을 파싱하다 엉뚱한 결과를 얻음 | stdout 이 비었거나 JSON 한 줄이 아니면 `UNKNOWN` 입니다 |
| exit 1 의 부분 결과를 버리거나 전부 믿음 | `items` 는 참고하되 전체는 `UNKNOWN` 입니다 |
| `null` 이 가능한 칸이 항상 있다고 가정 | 위 설명과 표를 보고, `null` 이어도 깨지지 않게 읽습니다 |
| 사람 검수 기록을 도구가 확인한 사실로 오해 | `human_confirmed`·`pass` 는 입력에 적힌 값입니다. 도구는 누가 봤는지 모릅니다 |
| 호출이 다른데 같은 번호를 같은 사진으로 가정 | `id`·`item`·`review_id` 는 한 호출 안의 번호입니다. 연결은 호출하는 쪽이 따로 확인합니다 |
| stderr 문구에 의존 | stderr 는 사람용입니다. 기계 판정에 쓰지 않습니다 |
| 새 필드가 생겼을 때 호출 도구가 깨짐 | 모르는 추가 필드는 **무시**합니다 |
| 빈 `unseen` 목록을 "모두 봤다"는 증거로 오해 | 빈 목록은 적힌 것이 없다는 뜻일 뿐입니다. 적은 사람이 빠뜨렸을 수 있고 도구는 알 수 없습니다 |
| `coverage` 의 `none_recorded` 를 "완료"로 오해 | `none_recorded` 는 "적힌 빈틈이 없다"일 뿐 "빈틈이 없다는 증거"가 아닙니다. "완료" 값은 없습니다 |
| `unreviewed_total` 의 `null` 을 0 으로 읽음 | `null` 은 "모른다"(`--of` 없이 호출)입니다. 0 이 아닙니다 |
| `contradictions` 를 정본으로 믿거나 이것이 없다고 안전하다고 읽음 | 별도의 선택 칸이며 정본 `unseen_report` 밖입니다. 비어 있어도 모순이 없다는 증거가 아닙니다 |
| `unseen` 코드를 영상·소리 검수로 오해 | 그림 검토 전용입니다. 영상·소리·프레임·도면 코드 4개는 예약이며 지금은 거부됩니다 |

## UNKNOWN 규칙

`render_gate` 는 판정을 내리지 않으므로 "통과"를 만들 수 없습니다. 호출하는 쪽은 아래 중 **하나라도** 해당하면 결과를 `UNKNOWN` 으로 둡니다.

1. 종료 코드가 1 또는 2 이거나 0 이 아닌 다른 값입니다. (exit 1 의 `items` 는 참고할 수 있지만 전체는 `UNKNOWN` 입니다.)
2. 출력이 없거나, JSON 한 줄이 아니거나, 해석할 수 없습니다(잘림, 두 줄, 중복 키 포함).
3. `schema` 가 기대하는 값(1)이 아닙니다.
4. `tool`·`command` 가 기대와 다르거나 `run` 이 `ok` 가 아닙니다.
5. 필수 필드가 없거나 타입이 표와 다릅니다.
6. `id` 또는 `item` 이 1..50 밖이거나, 번호의 순서가 맞지 않습니다.
7. 계약에 없는 열거값이 나옵니다. (새 값이 추가되는 것은 허용되지만, 호출하는 쪽은 그 값을 모르므로 `UNKNOWN` 입니다.)
8. 시간 초과 등으로 결과를 받지 못했습니다.

`check` 항목의 `review.state` 가 `review_requested` 도 `null` 도 아니면 계약에 없는 값이므로 7번에 해당합니다.

**미확인 관련 규칙(호출하는 쪽).** `coverage` 가 계약에 없는 값이면 7번에 따라 `UNKNOWN` 입니다. `unseen_total`·`unreviewed_total`(숫자)·`contradictions_total` 이 0 보다 크거나 `coverage` 가 `incomplete` 이면 결과는 힌트(HINTS) 이하이며 "통과"가 될 수 없습니다. `unreviewed_total` 이 `null` 이면 검토 범위를 모르는 것이고 0 이 아닙니다. `unseen` 이 비어 있어도 "모두 봤다"고 쓰지 않습니다. 미확인이 하나라도 있으면 "전부 통과·모두 통과·문제 없음·이상 없음" 같은 문구를 쓰지 않고 "미확인 N건 남음, 사용 전 확인 필요"로 시작합니다. 같은 뜻의 다른 말은 이 도구가 가려내지 못합니다(한계).

**검수 여부는 실행·힌트와 별개의 문제입니다.** 위 규칙에 하나도 해당하지 않는 정상 `check` 출력(종료 코드 0)은 `UNKNOWN` 이 아니라 **"검수 증거 없음" 상태의 힌트(HINTS)** 입니다. `check` 출력에는 사람이 봤다는 증거가 없고, 그 증거는 `review` 출력이나 호출하는 쪽의 별도 기록에서만 확인합니다. `review` 명령의 출력을 읽는 경우에만, 그 증거로서 `state`·`verdict` 를 입력에 적힌 그대로 보존하고 `human_confirmed`·`pass` 를 PASS 로 바꾸지 않습니다. 그 증거도 입력에 적힌 값일 뿐 도구가 검증하지 않습니다. 호출하는 쪽은 `human_confirmed` 가 적혀 있든 없든, 힌트가 있든 없든 render_gate 결과만으로 PASS 를 만들지 않습니다(가장 좋아야 `UNKNOWN` 또는 힌트 수준).

위를 모두 피해도 얻을 수 있는 것은 **힌트(HINTS)** 까지이고, 힌트가 하나도 없는 경우("힌트 없음")도 통과가 아닙니다. `person` 은 항상 `unknown` 이므로 사람에 대한 결론도 낼 수 없습니다.

## video-check (영상 전 확인)

영상에 넣을 그림마다 "지금 그 파일"을 통과시킨 검수 기록이 있는지 확인합니다. 읽기만 하고 아무것도 저장하지 않습니다. 세 경로는 `--root` 아래 짧은 상대 경로입니다(그림 경로 포함).

```text
cuts.json    {"version":1,"cuts":[{"image":"out/01.png","space":"interior","representative":true}]}
reviews.json {"version":1,"reviews":[{"item":1,"state":"human_confirmed","model":null,"verdict":"pass","sha256":"<64자>"}]}
```

**입력.** 컷은 1~50개이고 컷 번호는 목록 순서(1부터)입니다. `item` 이 이 번호입니다. `image`·`space`(`interior`·`exterior`)는 필수, `representative` 는 선택이며 `true`·`false` 만 받습니다(1·0 거부). 더 쓸 수 있는 선택 칸은 컷의 `representative_people`(`true`·`false`, 사람이 크게 나오는 대표 그림), `lens_mm`(숫자, 35mm 환산), `lens_reason`(글)과 `version`·`cuts` 옆의 `people_none_reason`(글)입니다. 렌즈 칸과 두 이유 글은 받기만 하고 판정하지 않으며 값의 범위도 보지 않고 출력에 싣지 않습니다. 네 칸이 없는 옛 파일은 판정과 종료 코드가 전과 같습니다. 모르는 칸, 겹친 칸, NaN·무한대는 거부하고, 소수는 `lens_mm` 에만 받습니다. 검수 기록은 `review --record` 와 같은 형식에 선택 칸 `sha256` 을 더한 것이고 1~150줄입니다. 두 파일 모두 256 KiB 까지입니다. 그림은 PNG·JPEG·WEBP 한 장짜리, 32 MiB·1200만 화소 이하, 한 변 8~8192, 한 명령 합계 512 MiB 입니다.

**종료 코드.**

| 코드 | 뜻 | stdout |
|---|---|---|
| 0 | 모든 컷이 준비됨 | JSON 한 줄 |
| 1 | 준비 안 된 컷이나 종류가 있음 | JSON 한 줄(이유 포함) |
| 2 | 판단하지 못함 | 비어 있음. stderr 에 `render_gate.py: error: video-check: …` |

부르는 쪽은 **0 만 통과**로 봅니다.

**컷이 통과하는 조건.** `verdict` 가 `pass`, `sha256` 이 지금 파일과 같음, `unseen` 에 `not_opened`·`reference_not_opened`·`tool_unavailable`·`unknown_value`·`measured_only` 가 없음. 일부만 못 본 코드(`region_not_viewed`·`text_unreadable`·`detail_too_small`·`mask_inside_unchecked`)는 허용하고 결과 `unseen` 에 그대로 보여 줍니다. AI 와 사람에게 같은 기준입니다. 종류마다 대표컷은 정확히 1장이고 `human_confirmed` 통과가 필요합니다. `representative_people` 가 `true` 인 컷도 `human_confirmed` 통과가 필요하지만 이 "종류마다 1장" 셈에는 넣지 않습니다. 한 컷에 `representative` 와 `representative_people` 를 둘 다 `true` 로 적어도 됩니다. 그 컷은 `representative` 로 그 종류의 대표 1장이 되고(`representative_people` 은 대표 수를 늘리지 않습니다) 사람의 확인은 그대로 필요합니다. 사람의 확인은 대표 그림을 한 번에 모아 받으세요(문구 규칙이며 코드가 확인하지 않습니다).

**이유 코드(`cuts[].reason`, 위에서부터 먼저 걸리는 것).**

| 코드 | 뜻 |
|---|---|
| `image_*` | 그림을 못 읽음(`image_not_file`·`image_too_large`·`image_changed`·`image_format`·`image_unreadable`·`image_image_size`·`image_frames`·`image_depth`·`image_color`) |
| `space_conflict` | 같은 파일이 실내와 실외 둘 다로 적힘 |
| `fail_recorded` | 같은 `sha256` 의 `fail`, 또는 `sha256` 없는 같은 컷 번호의 `fail` 이 있음 |
| `user_needs_eyes` | 사람이 `needs_eyes` 로 적음 |
| `needs_eyes` | AI 가 `needs_eyes` 로 적었고 이 파일에 대해 인정된 사람 합격 기록이 없음 |
| `pass_not_seen`·`only_requested`·`other_file`·`record_without_sha`·`no_record` | 인정되는 통과가 없음(못 봤다고 적음·요청만 있음·다른 파일의 기록·`sha256` 없음·기록 없음) |
| `no_user_check` | `representative` 또는 `representative_people` 컷인데 이 파일에 대해 인정된 사람 합격 기록이 없음 |

`spaces[].problem` 은 `representative_missing`(대표컷 없음) 또는 `representative_many`(2장 이상)입니다.

**출력 칸.** `tool`, `schema`(1), `command`("video-check"), `run`("ok"), `ready`, `cuts[]`(`cut`, `space`, `representative`, `sha256`, `ready`, `reason`, `message`, `checked_by`, `unseen`), `spaces[]`(`space`, `representative_cut`, `problem`, `message`), `ai_only[]`, `input_sha256`(`cuts`, `record`), `notice`(고정 한계 문장). `cuts[].representative` 는 입력의 `representative` 값 그대로이며 `representative_people` 는 반영하지 않습니다. `checked_by` 는 `user_confirmation_claimed`(사람이 확인했다고 **적힌** 것)·`ai_only`·`null` 입니다. `ai_only` 는 AI 통과는 있고 이 파일에 대해 인정된 사람 합격 기록은 없다는 뜻이며, 아무도 안 봤다는 뜻이 아닙니다(`sha256` 없는 사람 기록이 있을 수 있음). 확인된 사실이 아니니 부르는 쪽도 그대로 보여 주세요.

**한계.** 기록은 글 파일이라 누가 적었는지, 실제로 봤는지 확인하지 못합니다(AI 가 사람 확인을 꾸밀 수 있음). 목록에서 컷을 빼거나 종류를 거짓으로 적으면 잡지 못합니다. 확인 뒤에 파일이 바뀔 수 있으니 실행 직전에 순서·종류·대표컷·`sha256` 을 다시 비교하세요. 영상 도구가 이 확인을 부르지 않으면 아무것도 막지 못합니다. `sha256` 없는 `fail` 은 지우거나 `sha256` 을 적을 때까지 그 컷 번호에 계속 적용됩니다.

## 실사화 준비·마무리의 알림 칸 (`render_guard.py`)

`render_gate.py` 가 아니라 `render_guard.py` 가 남기는 칸입니다. **알림일 뿐 아무것도 막지 않고**, 종료 코드도 바꾸지 않습니다.

| 어디에 | 칸 | 값 | 뜻 |
|---|---|---|---|
| `--prepare` 의 job | `reference_roles_missing` | 목록 | `material`·`lighting` 중 `--ref-role` 에 없는 것(참고 사진이 없으면 둘 다) |
| `--prepare` 의 job | `light_conflict` | `true`·`false` | 도구가 알아보는 정해진 형태로 빛 설명이 어긋남(예: `늦은 오후, 중립광`, 아래 참조). 어긋난 말은 stderr 경고에 나옵니다 |
| `--prepare` 의 job | `light_check_needed` | `true`·`false` | 어긋날 수 있어 확인이 필요함(`light_conflict` 가 `true` 면 `false`) |
| `--finalize` 의 manifest | `result_smaller_than_source` | `true`·`false`·`"unknown"` | 생성기가 낸 그림이나 저장한 그림이 원본보다 좁거나 낮음. `"unknown"` 은 생성 크기를 몰라 판단하지 못함. 원본 없이 새로 만든 작업에는 이 칸이 없습니다 |

빛 판정은 `--style`(또는 `--prompt`)·`--extra`·`--edit-area` 의 정해진 한국어·영어 낱말만 봅니다. 여기에 원본을 고칠 때 붙는 기본 중립광 문구를 더해 견줍니다. 목록에 없는 말은 잡지 못하므로 `false` 가 "어긋남 없음"을 뜻하지 않습니다. `light_conflict` 는 적은 글이 모두 정해 둔 빛 낱말과 몇 가지 군말(`빛`·`조명`·`분위기` 등)뿐인 형태일 때만 냅니다(예: `늦은 오후, 중립광`, 또는 기본 중립광 문구에 `늦은 오후`). 다른 말이 하나라도 섞이면 어느 빛이 어디를 말하는지 낱말만으로 알 수 없으므로, 어긋날 수 있는 짝은 `light_check_needed` 로만 알립니다. 참고 사진을 더 받을지 묻는 일은 부르는 쪽의 몫이며 이 도구는 묻지 않습니다.

## 버전 규칙

- **입력 `version` 과 출력 `schema` 는 별개 계약입니다.** 지금은 둘 다 1 이고 코드에서 같은 번호를 씁니다. 출력 `schema` 를 올릴 때 기존 입력 파일(`version` 1)이 계속 받아들여지는지는 **따로 보장해야** 합니다.
- 출력에 **필드를 추가**하는 것은 `schema` 를 올리지 않습니다. 호출하는 쪽은 모르는 추가 필드를 **무시**합니다.
- 기존 필드의 **이름·타입·뜻을 바꾸거나 삭제**하면 `schema` 를 올립니다. 호출하는 쪽은 `schema` 가 다르면 `UNKNOWN` 으로 처리합니다.
- 기존 출력 필드는 바꾸지 않고 추가만 합니다. 이 문서의 표와 시험이 그것을 지킵니다.
- `unseen_report`·`contradictions`·`unseen_codes`·`reviews[].unseen` 는 필드 추가이며 `schema` 는 1 그대로입니다. 입력의 선택 키 `unseen` 과 옵션 `--of` 도 추가일 뿐 기존 입력은 그대로 읽힙니다.

## review 호출 예시 (unseen)

임시 기록(2건)과 `--of 3` 으로 실제로 돌린 결과입니다. 항목 1은 `needs_eyes` 에 `region_not_viewed` 와 목록에 없는 자유 문장, 항목 2는 `pass` 에 `measured_only` 를 적었습니다. (아래 값은 지금 코드의 실제 출력에서 핵심만 옮긴 것이며, 호출 예시 1~3 과 달리 시험이 비교하는 예시는 아닙니다.)

```
python scripts/render_gate.py review --root <작업 폴더> --record 기록.json --of 3
```

종료 0 이고, 출력의 핵심은 다음과 같습니다.

```
reviews[0].unseen = ["region_not_viewed", "unknown_value"]     (자유 문장은 출력에 나오지 않음)
unseen_report = {"contradictions_total": 2, "coverage": "incomplete", "schema": 1,
  "unreviewed_total": 1, "unseen_total": 3,
  "unseen_items": [
    {"how": "viewed", "id": 1, "reason": "region_not_viewed", "what": "region"},
    {"how": "not_checked", "id": 1, "reason": "unknown_value", "what": "image"},
    {"how": "measured_only", "id": 2, "reason": "measured_only", "what": "image"}]}
contradictions = [{"code": "pass_with_unseen", "item": 2, "review_id": 2},
                  {"code": "measured_only_with_pass", "item": 2, "review_id": 2}]
```

읽는 법: 3건이 미확인이고(`unseen_total` 3), 3번 항목은 기록이 없어 `unreviewed_total` 이 1이며, 그래서 `coverage` 는 `incomplete` 입니다. 항목 2는 통과인데 미확인이 있어 모순 2건이 별도 칸에 나옵니다. 같은 기록을 `--of` 없이 돌리면 `unreviewed_total` 이 `null` 이 되고 나머지는 같습니다. 예약 코드(예: `audio_not_heard`)를 적으면 종료 2에 stdout 이 비어 있습니다.

## 호출 예시 3개

아래는 합성 그림으로 실제 실행한 결과입니다(긴 해시는 `…` 로 줄였습니다).

### 예시 1. 정상 실행 (exit 0, 그래도 힌트 있음)

요청 파일(`r1.json`):

```json
{"version": 1, "items": [{"id": "a", "original": "in/a.png", "result": "out/a.png",
  "derived": [{"kind": "thumbnail", "path": "out/a-thumb.png", "size": [320, 180]}]}]}
```

```
python scripts/render_gate.py check --root <작업 폴더> --requests r1.json      →  exit 0
```

```json
{"command": "check", "findings_total": 2, "items": [{
  "derived": [{"actual": [160, 120], "code": null, "declared": [320, 180], "kind": "thumbnail",
               "sha256": "b7c1eaee…", "status": "mismatch"}],
  "findings": ["derived_mismatch", "enlarged"], "id": 1, "needs_other_eyes": true,
  "original": {"bytes": 90275, "empty_permille": 0, "empty_reason": null, "grid_reason": null,
               "grid_score_permille": 8, "height": 150, "sha256": "33af7b8a…", "width": 200},
  "person": "unknown", "problems": [],
  "result": {"aspect_changed": false, "bytes": 108911, "empty_permille": 0, "empty_reason": null,
             "enlarged": true, "grid_reason": null, "grid_score_permille": 3, "height": 225,
             "scale_x1000": 1500, "sha256": "985e5322…", "width": 300},
  "review": {"model": null, "state": "review_requested", "verdict": null}}],
 "limits": {"analysis_edge": 512, "empty_limit_permille": 700, "enlarge_limit_x1000": 1250,
            "files": 400, "grid_limit_permille": 500},
 "needs_other_eyes": true, "notice": "hints only, never a verdict or a block; …", "problems_total": 0,
 "run": "ok", "schema": 1, "tool": "render_gate"}
```

읽는 법: 종료 코드 0 이고 `run` 은 `ok` 입니다. 그래도 `findings` 에 `derived_mismatch`(요청한 썸네일 크기 320×180 과 실제 160×120 이 다름)와 `enlarged`(1.5배로 커짐)가 있습니다. 항목의 `review.state` 도 `review_requested` 입니다. 호출하는 쪽의 결과는 **PASS 가 아니라** "검수 증거 없음 + 힌트 있음"(HINTS)이고 사람 확인이 필요합니다.

### 예시 2. 실패 (exit 2, stdout 비어 있음)

```
python scripts/render_gate.py check --root <작업 폴더> --requests nothing.json   →  exit 2
stdout: (비어 있음)
stderr: render_gate.py: error: a file is not a plain single file inside the work folder (missing, a folder, special, or has another name)
```

읽는 법: 요청 파일이 없어서 거부되었습니다. stdout 에 JSON 이 없으므로 `UNKNOWN` 입니다. stderr 문장은 사람이 원인을 읽는 데만 쓰고 기계 판정에는 쓰지 않습니다(문구는 바뀔 수 있습니다).

### 예시 3. UNKNOWN (exit 1, 일부 못 읽음)

예시 1 에서 `derived` 를 뺀 뒤, `result` 파일(`out/missing.png`)이 없을 때입니다. `original` 은 예시 1 과 같은 그림입니다. 요청 파일(`r2.json`):

```json
{"version": 1, "items": [{"id": "a", "original": "in/a.png", "result": "out/missing.png"}]}
```

```
python scripts/render_gate.py check --root <작업 폴더> --requests r2.json      →  exit 1
```

종료 코드는 1 이고 JSON 이 나옵니다(긴 해시와 `notice` 문장만 줄임).

```json
{"command": "check", "findings_total": 0, "items": [{
  "derived": [], "findings": [], "id": 1, "needs_other_eyes": true,
  "original": {"bytes": 90275, "empty_permille": 0, "empty_reason": null, "grid_reason": null,
               "grid_score_permille": 8, "height": 150, "sha256": "33af7b8a…", "width": 200},
  "person": "unknown", "problems": ["result_not_file"], "result": null,
  "review": {"model": null, "state": "review_requested", "verdict": null}}],
 "limits": {"analysis_edge": 512, "empty_limit_permille": 700, "enlarge_limit_x1000": 1250,
            "files": 400, "grid_limit_permille": 500},
 "needs_other_eyes": true, "notice": "hints only, never a verdict or a block; …", "problems_total": 1,
 "run": "ok", "schema": 1, "tool": "render_gate"}
```

읽는 법: `run` 은 `ok` 이고 `original` 은 읽혔지만 `result` 는 `null` 이고 `problems` 에 `result_not_file` 이 있습니다. `derived` 는 요청에 적지 않았으므로 비어 있습니다. exit 1 이므로 **전체 결과는 `UNKNOWN`** 입니다. `items` 는 참고만 합니다.
