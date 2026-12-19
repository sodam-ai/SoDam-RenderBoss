# render_gate 연결 계약 (schema 1) — 표 틀

> 이 파일의 표(`<!-- contract:… -->` 아래)는 `tests/test_render_gate_contract.py` 가 코드와 필드·값을 하나씩 대조합니다. 표의 첫 칸(역따옴표 이름)을 늘리거나 줄이면 시험이 실패합니다. 설명 문장은 문서 담당이 표 밖에 씁니다.

## check 최상위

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

<!-- contract:check.limits -->

| 이름 | 타입 |
|---|---|
| `grid_limit_permille` | int |
| `empty_limit_permille` | int |
| `enlarge_limit_x1000` | int |
| `analysis_edge` | int |
| `files` | int |

## items[] 한 항목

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

<!-- contract:check.result_extra -->

| 이름 | 타입 |
|---|---|
| `aspect_changed` | bool \| null |
| `scale_x1000` | int \| null |
| `enlarged` | bool \| null |

## derived[] 항목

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

<!-- contract:check.review -->

| 이름 | 타입 |
|---|---|
| `state` | str \| null |
| `model` | null |
| `verdict` | null |

## review 최상위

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

## reviews[] 항목

<!-- contract:review.entry -->

| 이름 | 타입 |
|---|---|
| `review_id` | int |
| `item` | int |
| `state` | str |
| `model` | str \| null |
| `verdict` | str \| null |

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

## derived.status 값

<!-- contract:enum.derived_status -->

| 값 |
|---|
| `mismatch` |
| `missing` |
| `ok` |
| `unchecked` |

## grid_reason 값 (null 도 가능)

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
