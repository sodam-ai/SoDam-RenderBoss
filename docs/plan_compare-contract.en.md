# plan_compare call contract (comparing a drawing table and a model table)

[한국어](plan_compare-contract.md) · [README 8.8](../README.en.md#88-plan_comparepy-comparing-a-drawing-table-and-a-model-table)

`scripts/plan_compare.py` is a reference tool that takes **two flat plan tables of the same shape** (one read from a drawing, one read again from the 3D model), **counts which walls, doors and windows form pairs, and lists what was not seen** (not yet put into a Release). **This version does not report the difference numbers between the pairs (distance, length gap, width gap).** It gives no verdict, opens or writes no file, uses no network and uses only the standard library. Every report carries `human_review_required: true` and `hints only, never a verdict or a block`. **Every number is a hint for a person, and exit code 0 must not be read as a pass.**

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
- If the **whole input** goes over the byte limit (below), `stdin_too_big` is given at once while it is being read, even if the pipe stays open; it does not wait 10 seconds. The limits for one table and for the alignment input (`table_too_big`) are judged after everything was read and parsed.
- The 10 seconds of reading are counted from the moment the first byte is waited for. If the end of the input was seen later than 10 seconds, it gives `stdin_timeout` (exactly 10.000 seconds is accepted).

## Alignment input `plan_align`

Give three or more points (up to 64) that mark the **same place** in both tables.

```json
{"floor": "1F", "drawing_digest": "<64 hex>", "model_digest": "<64 hex>",
 "points": [{"drawing": [x, y], "model": [x, y]}, ...]}
```

- `drawing_digest` and `model_digest` tie the alignment input to this one pair of tables. They are printed under `digests` in a finished report (exit 0 and 1), so run once first and copy them. The help (exit 0) and the refused-input output (exit 2) have no digests.
- A point takes only the two keys `drawing` and `model`. Any other key, such as `refs` that would name an element, is refused as `align_shape`.
- The tool computes **the shift only** (the mean shift of the points, `align.numbers.shift_mm`). It does not correct scale or rotation and corrects nothing.
- 8 rejection reasons (`align.reason`): `align_shape` (shape error) · `align_mismatch` (floor or digest does not fit) · `align_too_few` (fewer than 3 points) · `align_duplicate` (a repeated point) · `align_points_too_close` (points less than 2000 mm apart) · `align_collinear` (points on one line) · `align_scale_anomaly` (the distance between the same two points differs by more than 20 mm between drawing and model) · `align_residual_too_large` (a point is still more than 20 mm off after the mean shift).

## The five states and the exit codes

| `state` | Meaning | Exit |
|---|---|---|
| `compared` | Pairs were found and the report was made | 0 |
| `compared_empty` | The comparison ran but there is not one pair (`compare.empty_reason`: `table_empty` or `no_pairs`) | 0 |
| `stopped_unknown` | The floor, the unit or the scale is unknown (`stop.reason`: `floor_unknown`, `units_unknown`, `scale_unknown`) | 1 |
| `shape_invalid` | A table does not have the contract shape (`reasons` list only a reason code and a place, never the typed text) | 1 |
| `align_rejected` | The alignment input was not accepted | 1 |

**Exit code 2 means that the input was refused.** That covers input that could not be read and also **a computation that could not be finished** (`compute_timeout`; the 10 seconds of compute time are counted from the first step to the last). Only one JSON line is printed (`error: input_rejected`, a fixed `cause`) and it has no digests and no limits (`thresholds`). The digests, `thresholds` and `limits` are only in a finished report (exit 0 and 1). The 17 `cause` values: `usage`, `stdin_is_terminal`, `stdin_empty`, `stdin_timeout`, `stdin_too_big`, `encoding`, `json_syntax`, `duplicate_key`, `depth`, `string_too_long`, `integer_form`, `too_many_items`, `input_shape`, `table_too_big`, `compute_timeout`, `interrupted`, `internal`.

**Exit 0 only says that the report was written to the end** (`exit_note`); it does not say the numbers are good. Exit 1 means that a report came out but **nothing was compared**.

For `stopped_unknown`, `shape_invalid` and `align_rejected`, `summary` is "nothing was compared: everything stays unconfirmed, check before use", `unconfirmed_total` is `null` and `unseen_causes` is empty. The item ids of `unseen_report` are input 1 (the drawing table) = `id 1` and input 2 (the model table) = `id 2`; since nothing was compared, both have `reason: unknown_value` and `how: not_checked`.

## What is compared

- Walls, doors and windows on the **one floor** of the alignment input. Rooms (`rooms`) are not compared; they are only counted as unseen.
- After the shift is subtracted once from the model side, **the mutually nearest items** are paired, only when they are within 1000 mm. A wall is measured at the middle of its segment, a door or window at its position.
- The report gives, per category (`walls`, `doors`, `windows`), only the number of pairs (`pairs`) and `items`: the total (`items`), left out for another floor (`other_floor`), with an unknown cell (`cell_unknown`), with an absent cell (`cell_absent`), without a partner (`unmatched`), and paired (`paired`).
- **This version does not report the distance of a pair, the wall length gap or the door and window width gap.** in an exit 0 report (`compared` and `compared_empty`) `compare.difference_numbers` is `not_reported_in_this_version` and `difference_numbers_not_reported` is listed once among the unseen causes (an exit 1 report has no `compare` field). `difference_numbers_not_reported_in_this_version` in `limits` is in both exit 0 and exit 1 reports (`limits` is only in exit 0 and 1 reports, not in the exit 2 output). The difference numbers are an item put off to the next piece of work (PR2); no time has been set.
- With no pair at all (`compared_empty`: far apart, another floor, or an empty table) nothing was measured.

## What was not seen (`unseen_causes`)

For each cause, the number the program counted and the places (like `drawing.walls#2`). **At most 50 places are listed** (`scope_truncated` is `true` when the list was cut); the count is the full count. Whether a side has a cell nobody read is judged for each side from the full list before any cut, so a cut list never hides that side. `summary` is `unconfirmed N remain, check before use` in an exit 0 report (`compared` and `compared_empty`; `unconfirmed_total` is that N) and `nothing was compared: everything stays unconfirmed, check before use` in an exit 1 report, where `unconfirmed_total` is null. The 9 causes: `cell_unknown` · `cell_absent` · `unmatched` · `other_floor` · `rooms_not_compared` · `wall_reference_unknown` (the contract does not fix the wall reference plane) · `no_door_window_height_in_contract` (the contract has no height cell for doors and windows) · `difference_numbers_not_reported` (this version does not report difference numbers; 1 in an exit 0 report) · `independent_sources_unconfirmed`.

`independent_sources` is **always false**. Even if the input says otherwise it is not raised, and it is counted only as "independent source not confirmed". The tool cannot know whether the two tables came from the same picture.

`unseen_report` has the UNSEEN-R shape. **In a report with no pair (`compared_empty`) and in an exit 1 report, both tables are `unknown_value` and `not_checked`.** In a report with pairs (`compared`), only a side that has an item with an unknown cell is `unknown_value` and `not_checked`; the other is `measured_only` (it was counted in numbers whether items pair up; it does not mean anyone looked at a picture).

## Limitations

- **20 mm is only the line of the alignment check.** There are two: if the distance between the same two points differs by more than 20 mm between drawing and model, `align_scale_anomaly`; if a point is more than 20 mm away after the mean shift is subtracted, `align_residual_too_large`. So **a gap of 20 mm or less is not caught by this check**, and an accepted alignment does not mean that the two tables are aligned (`align.note`). The pairing radius (1000 mm) is a separate value.
- Rooms are not compared.
- **An alignment error that both drawing and model share is not caught.** The points are values that a person chose.
- Whether the two tables have independent sources cannot be known (above).
- Walls are compared at their middle point only, because the reference plane (center line, outer face and so on) is unknown. Door and window heights are not in the contract and are not compared.
- `scale` is for display only and is not used in the computation.
- Of the values below, **six are printed under `thresholds`** (`align_residual_mm`, `align_min_pair_mm`, `match_radius_mm`, `max_stdin_bytes`, `read_seconds`, `compute_seconds`) and these six are **start values (estimates)**. They are only in a finished report (exit 0 and 1, all five states), not in the help or the refused-input output (exit 2). The size of one table and of the alignment input and the other limits are **fixed in the program and not printed**.

| Start value | Value |
|---|---|
| Alignment residual (`align_residual_mm`) | 20 mm |
| Minimum distance between alignment points (`align_min_pair_mm`) | 2000 mm |
| Pairing radius (`match_radius_mm`) | 1000 mm |
| Whole input (`max_stdin_bytes`) | 540,672 B |
| Reading time / compute time (`read_seconds`, `compute_seconds`) | 10 seconds each |

Fixed limits that are not printed: 262,144 B for one table, 16,384 B for the alignment input, 1024 items per list, 64 characters per text, whole numbers up to 10⁹ (10 digits), 3 to 64 points per room outline, 64 alignment points, output up to 256 KiB. An input over a limit is refused, never partly processed. The `limits` list in the report (7 entries) restates the limitations by name; like the digests, it is not in the help or the refused-input output.

## Values from a real run

Two tables with 4 walls and 1 door each (the model is moved 1000 mm along x and 500 mm along y, wall `w4` is 50 mm longer, and the door is 50 mm wider) and 3 alignment points.

Exit 0, `state: compared`, `compare.difference_numbers: not_reported_in_this_version`, `align.numbers`: shift `[1000, 500]`, residual 0 mm, `points_used` 3. Pairs: 4 walls, 1 door, 0 windows (`pairs_total` 5), nothing without a partner. Four unseen causes (`wall_reference_unknown`, `no_door_window_height_in_contract`, `difference_numbers_not_reported`, `independent_sources_unconfirmed`, one each), `summary`: `unconfirmed 4 remain, check before use`, and `unseen_report` has `measured_only` for both tables. That a wall is 50 mm longer or the door 50 mm wider does not appear in the report of this version. It was not tried with a real person's drawing or a real 3D model (unconfirmed).
