# plan_compare call contract (comparing a drawing table and a model table)

[한국어](plan_compare-contract.md) · [README 8.8](../README.en.md#88-plan_comparepy-comparing-a-drawing-table-and-a-model-table)

`scripts/plan_compare.py` is a reference tool that takes **two flat plan tables of the same shape** (one read from a drawing, one read again from the 3D model) and **tells only in numbers how far walls, doors and windows differ in place, length and width** (not yet put into a Release). It gives no verdict, opens or writes no file, uses no network and uses only the standard library. Every report carries `human_review_required: true` and `hints only, never a verdict or a block`. **Every number is a hint for a person, and exit code 0 must not be read as a pass.**

The table shape follows only the SoDam-side contract `plan_evidence` v1 (unit mm, whole numbers only). No SoDam program code is in this repository, and the input reading (the JSON parsing) was also newly written here with the standard library.

## Calling it

The input is **one JSON object on standard input (stdin)**. It takes no command-line argument (only `-h` and `--help` print the help and exit 0; any other argument is refused as `usage`) and opens or writes no file.

```powershell
cmd /c "python scripts\plan_compare.py < C:\work\pair.json"
```

Piping with PowerShell's `|` may change the text encoding, so use `cmd /c` with `<`, which feeds the file as it is.

```json
{"drawing": <table>, "model": <table>, "plan_align": <alignment input>}
```

All three keys must be there and any other key is refused. `drawing` and `model` are plan_evidence v1 tables (`tool`, `schema`, `unit`, `units_source`, `scale`, `floors`, `walls`, `rooms`, `doors`, `windows`, optional `independent_sources`).

Reading rules (breaking one gives exit 2):

- Whole numbers only. `01` and `+1` give `json_syntax`; fractions, exponents and `-0` give `integer_form`.
- A matching surrogate pair (one character such as `\uD83D\uDE00`) is accepted; a lone half gives `encoding`.
- A key given twice (also one that only looks the same) gives `duplicate_key`, nesting deeper than 9 levels gives `depth`, text longer than 64 characters gives `string_too_long`.
- An input over the size limit (below) gives `stdin_too_big` at once, even if the pipe stays open; it does not wait 10 seconds.

## Alignment input `plan_align`

Give three or more points (up to 64) that mark the **same place** in both tables.

```json
{"floor": "1F", "drawing_digest": "<64 hex>", "model_digest": "<64 hex>",
 "points": [{"drawing": [x, y], "model": [x, y],
             "refs": {"drawing": "walls:w1", "model": "walls:w1"}}, ...]}
```

- `drawing_digest` and `model_digest` tie the alignment input to this one pair of tables. They are printed under `digests` in the report (all five states), so run once first and copy them. The help (exit 0) and the refused-input output (exit 2) have no digests.
- **`refs` is an optional field per point.** It is written as `category:id` (`walls`, `doors` or `windows`) and names the element that stands at that point, once for the drawing and once for the model. The point must be an end of the wall, or its middle when that is a whole number, or the position of the door or window.
  - A wrong shape gives `align_shape`; an element that is not on that floor, or a point that is not at the place of that element, gives `align_mismatch`.
  - An element named by the alignment was already used to fit it, so it is **left out of the difference numbers** (`align_used` in `items`).
  - **If even one point names no element**, all difference numbers are held back as `null` (`compare.stats` is `held_points_not_linked`, and `stats_held` is listed as unseen). When all points name one, `compare.stats` is `reported`.
- The tool computes **the shift only** (the mean shift of the points, `align.numbers.shift_mm`). It does not correct scale or rotation and corrects nothing.
- 8 rejection reasons (`align.reason`): `align_shape` (shape error) · `align_mismatch` (floor or digest does not fit, or `refs` do not fit) · `align_too_few` (fewer than 3 points) · `align_duplicate` (a repeated point) · `align_points_too_close` (points less than 2000 mm apart) · `align_collinear` (points on one line) · `align_scale_anomaly` (the distance between the same two points differs by more than 20 mm between drawing and model) · `align_residual_too_large` (a point is still more than 20 mm off after the mean shift).

## The five states and the exit codes

| `state` | Meaning | Exit |
|---|---|---|
| `compared` | Pairs were found and the report was made | 0 |
| `compared_empty` | The comparison ran but there is not one pair (`compare.empty_reason`: `table_empty` or `no_pairs`) | 0 |
| `stopped_unknown` | The floor, the unit or the scale is unknown (`stop.reason`: `floor_unknown`, `units_unknown`, `scale_unknown`) | 1 |
| `shape_invalid` | A table does not have the contract shape (`reasons` list only a reason code and a place, never the typed text) | 1 |
| `align_rejected` | The alignment input was not accepted | 1 |

**Exit code 2 means that the input was refused.** That covers input that could not be read and also **a computation that could not be finished** (`compute_timeout`; the 10 seconds of compute time are counted from the first step to the last). Only one JSON line is printed (`error: input_rejected`, a fixed `cause`) and it has no digests and no limits. The 17 `cause` values: `usage`, `stdin_is_terminal`, `stdin_empty`, `stdin_timeout`, `stdin_too_big`, `encoding`, `json_syntax`, `duplicate_key`, `depth`, `string_too_long`, `integer_form`, `too_many_items`, `input_shape`, `table_too_big`, `compute_timeout`, `interrupted`, `internal`.

**Exit 0 only says that the report was written to the end** (`exit_note`); it does not say the numbers are good. Exit 1 means that a report came out but **nothing was compared**.

For `stopped_unknown`, `shape_invalid` and `align_rejected`, `summary` is "nothing was compared: everything stays unconfirmed, check before use", `unconfirmed_total` is `null` and `unseen_causes` is empty. The item ids of `unseen_report` are input 1 (the drawing table) = `id 1` and input 2 (the model table) = `id 2`; since nothing was compared, both have `reason: unknown_value` and `how: not_checked`.

## What is compared

- Walls, doors and windows on the **one floor** of the alignment input. Rooms (`rooms`) are not compared; they are only counted as unseen.
- After the shift is subtracted once from the model side, **the mutually nearest items** are paired, only when they are within 1000 mm. A wall is measured at the middle of its segment, a door or window at its position.
- It gives `offset_mm` (the distance of a pair: `median` and `max`), and for walls `length_diff_mm` (length gap), for doors and windows `width_diff_mm` (width gap). With no pair, or when held back, they are `null`. Pairs whose width is unknown are counted in `width_not_compared`.
- `items` counts, per list, the items left out for another floor (`other_floor`), used by the alignment (`align_used`), with an unknown cell (`cell_unknown`), with an absent cell (`cell_absent`), without a partner (`unmatched`), and paired (`paired`).

## What was not seen (`unseen_causes`)

For each cause, the number the program counted and the places (like `drawing.walls#2`, up to 50). `summary` at the top of the report starts with `unconfirmed N remain, check before use`. The 10 causes: `cell_unknown` · `cell_absent` · `unmatched` · `other_floor` · `align_used` (an element used by the alignment is left out of the numbers) · `rooms_not_compared` · `wall_reference_unknown` (the contract does not fix the wall reference plane) · `no_door_window_height_in_contract` (the contract has no height cell for doors and windows) · `stats_held` (the alignment points are not linked to elements, so the difference numbers are held back) · `independent_sources_unconfirmed`.

`independent_sources` is **always false**. Even if the input says otherwise it is not raised, and it is counted only as "independent source not confirmed". The tool cannot know whether the two tables came from the same picture.

`unseen_report` has the UNSEEN-R shape. In a compared report, a side with an unknown cell, or all of it when the numbers are held back, gets `unknown_value` and `not_checked`; otherwise `measured_only`. This means measured in numbers only, not that anyone looked at a picture.

## Limitations

- **20 mm is only the line of the alignment check.** There are two: if the distance between the same two points differs by more than 20 mm between drawing and model, `align_scale_anomaly`; if a point is more than 20 mm away after the mean shift is subtracted, `align_residual_too_large`. So **a gap of 20 mm or less is not caught by this check**, and an accepted alignment does not mean that the two tables are aligned (`align.note`). After pairing, `offset_mm`, `length_diff_mm` and `width_diff_mm` do not use this line.
- Rooms are not compared.
- **An alignment error that both drawing and model share is not caught.** The points are values that a person chose.
- Whether the two tables have independent sources cannot be known (above).
- Walls are compared at their middle point only, because the reference plane (center line, outer face and so on) is unknown. Door and window heights are not in the contract and are not compared.
- `scale` is for display only and is not used in the computation.
- All values below are **start values (estimates)** and are printed again under `thresholds` in the report (all five states). The help and the refused-input output do not have them.

| Start value | Value |
|---|---|
| Alignment residual (`align_residual_mm`) | 20 mm |
| Minimum distance between alignment points (`align_min_pair_mm`) | 2000 mm |
| Pairing radius (`match_radius_mm`) | 1000 mm |
| One table / alignment input / whole input | 262,144 B / 16,384 B / 540,672 B |
| Reading time / compute time | 10 seconds each |

Also: 1024 items per list, 64 characters per text, whole numbers up to 10⁹ (10 digits), 3 to 64 points per room outline, 64 alignment points, output up to 256 KiB. An input over a limit is refused, never partly processed. The `limits` list in the report (6 entries) restates the limitations by name; like the digests, it is not in the help or the refused-input output.

## Values from a real run

Two tables with 4 walls and 1 door each (the model is moved 1000 mm along x and 500 mm along y, wall `w4` is 50 mm longer, and the door is 50 mm wider) and 3 alignment points (both ends of wall `w1` and one end of `w2`, all with `refs`).

Exit 0, `state: compared`, `compare.stats: reported`, `align.numbers`: shift `[1000, 500]`, residual 0 mm, `points_linked` 3. The two walls used by the alignment (`w1` and `w2`) are left out on both sides (`align_used` 2). The remaining 2 wall pairs: `offset_mm` median 13 and max 25, `length_diff_mm` median 25 and max 50. The 1 door pair: `offset_mm` 0, `width_diff_mm` 50. Four unseen causes (`align_used`, `wall_reference_unknown`, `no_door_window_height_in_contract`, `independent_sources_unconfirmed`), `summary`: `unconfirmed 7 remain, check before use` (the 4 `align_used` places are added to the count). When the same input was run again without any `refs`, it still exited 0, but `compare.stats` was `held_points_not_linked`, the difference numbers were `null` and `summary` was `unconfirmed 4 remain, check before use`. It was not tried with a real person's drawing or a real 3D model (unconfirmed).
