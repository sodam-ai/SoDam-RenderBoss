# plan_compare call contract (comparing a drawing table and a model table)

[한국어](plan_compare-contract.md) · [README 8.8](../README.en.md#88-plan_comparepy-comparing-a-drawing-table-and-a-model-table)

`scripts/plan_compare.py` takes **two plan tables of the same shape** (one read from the drawing, one read again from the 3D model) and tells you **only in numbers how far apart they are**. It is a reference tool and it is not in a Release yet. It judges nothing, opens and writes no file, and uses no network. Its output always holds `human_review_required: true` and `hints only, never a verdict or a block`. **Every number is a hint for a person, and exit code 0 must not be read as a pass.**

The table shape follows only the `plan_evidence` v1 contract of the SoDam side (unit mm, whole numbers only). No code of the SoDam program is in this repository; only the shape of the contract was built anew.

## How to call it

The input is **one JSON object on the standard input (stdin)**. No command-line argument is taken (only `-h` and `--help` print the help and exit with 0), and no file is opened or written.

```powershell
cmd /c "python scripts\plan_compare.py < C:\work\pair.json"
```

Piping with the PowerShell `|` can change the text encoding, so `cmd /c` with `<`, which feeds the file as it is, is the safer way.

```json
{"drawing": <table>, "model": <table>, "plan_align": <alignment input>}
```

All three keys must be there and any other key is refused. `drawing` and `model` are plan_evidence v1 tables (`tool`, `schema`, `unit`, `units_source`, `scale`, `floors`, `walls`, `rooms`, `doors`, `windows`, and the optional `independent_sources`).

## The alignment input `plan_align`

List at least 3 points (at most 64) that name **the same place** in the two tables.

```json
{"floor": "1F", "drawing_digest": "<64 hex characters>", "model_digest": "<64 hex characters>",
 "points": [{"drawing": [x, y], "model": [x, y]}, ...]}
```

- `drawing_digest` and `model_digest` tie the alignment input to this very pair of tables. Every answer prints them under `digests`, so run once first and copy the values.
- The tool finds **the shift only** (the mean of the shift of each point). It corrects no scale and no rotation, and nothing else.
- 8 refusal reasons (`align.reason`): `align_shape` (wrong shape) · `align_mismatch` (the floor or a digest does not fit) · `align_too_few` (fewer than 3 points) · `align_duplicate` (a point repeated) · `align_points_too_close` (two points less than 2000 mm apart) · `align_collinear` (all points on one line) · `align_scale_anomaly` (the distance between two points differs by more than 20 mm between the two sides) · `align_residual_too_large` (after the shift, a point is still more than 20 mm off).

## The 5 states and the exit codes

| `state` | Meaning | Exit |
|---|---|---|
| `compared` | pairs were found and numbers are given | 0 |
| `compared_empty` | the comparison ran but there is no pair (`compare.empty_reason`: `table_empty` or `no_pairs`) | 0 |
| `stopped_unknown` | the floor, the unit or the scale is unknown (`stop.reason`: `floor_unknown`, `units_unknown`, `scale_unknown`). All UNKNOWN | 1 |
| `shape_invalid` | a table does not have the contract shape (`reasons` holds only reason codes and places; a typed text is never repeated) | 1 |
| `align_rejected` | the alignment input was not accepted | 1 |

When the input cannot be read, the exit code is **2** with one JSON line (`error: input_rejected` and a fixed `cause`): `usage`, `stdin_is_terminal`, `stdin_empty`, `stdin_timeout`, `stdin_too_big`, `encoding`, `json_syntax`, `duplicate_key`, `depth`, `string_too_long`, `integer_form`, `too_many_items`, `input_shape`, `table_too_big`, `compute_timeout`, `interrupted`, `internal`.

**Exit code 0 only says that the report is finished** (`exit_note`); it does not say that the numbers are good.

## What is compared

- Walls, doors and windows of the **one floor** named in the alignment input. Rooms (`rooms`) are not compared; they are only counted as unseen.
- The shift is taken off the model coordinates once. Then items that are **nearest to each other on both sides** form a pair, only when they are within 1000 mm. A wall is measured at the middle of its segment, a door or window at its position.
- Output: `offset_mm` (the distance of the pairs: `median` and `max`), for walls `length_diff_mm` (difference of length), for doors and windows `width_diff_mm` (difference of width). Pairs whose width is unknown are counted in `width_not_compared`.
- `items` shows, per list, the number left out because of another floor (`other_floor`), a cell that is unknown (`cell_unknown`) or absent (`cell_absent`), those without a partner (`unmatched`) and the paired ones (`paired`).

## What was not seen (`unseen_causes`)

The program counts them by cause and lists the places (`drawing.walls#2` form, up to 50). The `summary` at the top starts with `unconfirmed N remain, check before use`. Causes: `cell_unknown` · `cell_absent` · `unmatched` · `other_floor` · `rooms_not_compared` · `wall_reference_unknown` (the contract does not say which face of a wall the line is) · `no_door_window_height_in_contract` (the contract has no height cell for doors and windows) · `independent_sources_unconfirmed`.

`independent_sources` is **always false**. It is never raised, even if the input says so, and is counted only as "independent source unconfirmed". Whether the two tables came from the same picture is something this tool cannot know.

The `unseen_report` follows the UNSEEN-R shape. This tool only reports what it measured in numbers (`measured_only`); it does not mean that a drawing was looked at by eye.

## Limits

- **A gap of 20 mm or less is not caught.** The alignment check refuses only when something is off by more than 20 mm. An accepted alignment does not mean that the two tables are aligned (`align.note`).
- Rooms are not compared.
- **If the alignment points are wrong in the same way in both the drawing and the model, it is not caught.** The points are values that a person chose.
- Whether the two tables are independent sources is unknown (see above).
- For walls the reference face (center line, outer face and so on) is unknown, so only midpoints are compared. Door and window heights are not in the contract and are not compared.
- `scale` is for display and is not used in any calculation.
- All values below are **start values (estimates)**, and every answer prints them again under `thresholds`.

| Start value | Value |
|---|---|
| alignment residual (`align_residual_mm`) | 20 mm |
| minimum distance between alignment points (`align_min_pair_mm`) | 2000 mm |
| pairing radius (`match_radius_mm`) | 1000 mm |
| one table / alignment input / whole input | 262,144 B / 16,384 B / 540,672 B |
| reading time / computing time | 10 seconds each |

Also: 1024 items per list (walls, doors, windows, rooms, floors), 64 characters per text, whole numbers up to 10⁹ in absolute value, 3 to 64 points per room outline, and at most 256 KiB of output. Over a limit, the input is refused and never partly processed.

## A real run

Two tables with 3 walls and 1 door (the model is moved 1000 mm along x and 500 mm along y against the drawing, one wall is 50 mm longer, and the door is 50 mm wider) and 3 alignment points.

Exit 0, `state: compared`, `align.numbers`: shift `[1000, 500]`, residual 0 mm. 3 wall pairs: `offset_mm` median 0 and max 25, `length_diff_mm` median 0 and max 50. 1 door pair: `offset_mm` 0, `width_diff_mm` 50. 3 unseen causes (`wall_reference_unknown`, `no_door_window_height_in_contract`, `independent_sources_unconfirmed`), `summary`: `unconfirmed 3 remain, check before use`. It was not tried with a real drawing or a real 3D model (unverified).
