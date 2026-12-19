# render_gate calling contract (schema 1) - table frame

> The tables below (under `<!-- contract:... -->`) are compared one field and one value at a time with the program by `tests/test_render_gate_contract.py`. Adding or removing a first-column name (in backticks) breaks that test. The explaining text is written outside the tables by the documentation writer.

## check top level

<!-- contract:check.top -->

| name | type |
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

## limits

<!-- contract:check.limits -->

| name | type |
|---|---|
| `grid_limit_permille` | int |
| `empty_limit_permille` | int |
| `enlarge_limit_x1000` | int |
| `analysis_edge` | int |
| `files` | int |

## one item of items[]

<!-- contract:check.item -->

| name | type |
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

## picture summary (original, result)

<!-- contract:check.picture -->

| name | type |
|---|---|
| `width` | int |
| `height` | int |
| `bytes` | int |
| `sha256` | str |
| `grid_score_permille` | int \| null |
| `grid_reason` | str \| null |
| `empty_permille` | int \| null |
| `empty_reason` | str \| null |

## extra keys of result only

<!-- contract:check.result_extra -->

| name | type |
|---|---|
| `aspect_changed` | bool \| null |
| `scale_x1000` | int \| null |
| `enlarged` | bool \| null |

## derived[] entry

<!-- contract:check.derived -->

| name | type |
|---|---|
| `kind` | str |
| `declared` | list |
| `actual` | list \| null |
| `sha256` | str \| null |
| `status` | str |
| `code` | str \| null |

## item.review

<!-- contract:check.review -->

| name | type |
|---|---|
| `state` | str \| null |
| `model` | null |
| `verdict` | null |

## review top level

<!-- contract:review.top -->

| name | type |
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

## reviews[] entry

<!-- contract:review.entry -->

| name | type |
|---|---|
| `review_id` | int |
| `item` | int |
| `state` | str |
| `model` | str \| null |
| `verdict` | str \| null |

## derived.kind values

<!-- contract:enum.kinds -->

| value |
|---|
| `before_after` |
| `thumbnail` |
| `vertical_crop` |

## review state values

<!-- contract:enum.states -->

| value |
|---|
| `human_confirmed` |
| `review_recorded` |
| `review_requested` |

## verdict values

<!-- contract:enum.verdicts -->

| value |
|---|
| `fail` |
| `needs_eyes` |
| `pass` |

## model values

<!-- contract:enum.models -->

| value |
|---|
| `antigravity` |
| `claude` |
| `codex` |
| `gemini` |
| `gpt` |
| `other` |

## derived.status values

<!-- contract:enum.derived_status -->

| value |
|---|
| `mismatch` |
| `missing` |
| `ok` |
| `unchecked` |

## grid_reason values (null is possible too)

<!-- contract:enum.grid_reason -->

| value |
|---|
| `flat` |
| `too_small` |

## empty_reason values (null is possible too)

<!-- contract:enum.empty_reason -->

| value |
|---|
| `too_small` |

## findings values

<!-- contract:enum.findings -->

| value |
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

## problems values

<!-- contract:enum.problems -->

| value |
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
