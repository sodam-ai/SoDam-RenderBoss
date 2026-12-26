# plan_compare call contract (comparing a drawing table and a model table)

[한국어](plan_compare-contract.md) · [README 8.8](../README.en.md#88-plan_comparepy-comparing-a-drawing-table-and-a-model-table)

`scripts/plan_compare.py` is a reference tool that takes **two flat plan tables of the same shape** (one read from a drawing, one read again from the 3D model), **counts which walls, doors and windows form pairs, works out the offset, the wall length gap and the door and window width gap from the pairs and gives only the count, median and largest per category, in whole mm, and lists what was not seen** (included since v0.9.0; partly read tables, `schema: 2`, since v0.10.0; the overlay picture `--picture` since v0.11.0). A pair is only "the nearest one", not an element confirmed as the real counterpart. It gives no verdict, opens or writes no file, uses no network and uses only the standard library. Every report carries `human_review_required: true` and `hints only, never a verdict or a block`. **Every number is a hint for a person, and exit code 0 must not be read as a pass.**

The table shape follows only the SoDam-side contract `plan_evidence` v1 (unit mm, whole numbers only). No SoDam program code is in this repository, and the input reading (the JSON parsing) was also newly written here with the standard library.

## Calling it

The input is **one JSON object on standard input (stdin)**. The only command-line arguments are `-h`, `--help` (help, exit 0) and `--picture` ([the overlay picture](#the-overlay-picture---picture)); any other argument is refused as `usage`. It opens or writes no file.

```powershell
cmd /c "python scripts\plan_compare.py < C:\work\pair.json"
```

Piping with PowerShell's `|` may change the text encoding, so use `cmd /c` with `<`, which feeds the file as it is.

```json
{"drawing": <table>, "model": <table>, "plan_align": <alignment input>}
```

All three keys must be there and any other key is refused. `drawing` and `model` are plan_evidence v1 tables (`tool`, `schema`, `unit`, `units_source`, `scale`, `floors`, `walls`, `rooms`, `doors`, `windows`, optional `independent_sources` and `rounded`). A table read only in part is `schema: 2` ([Incomplete tables](#incomplete-tables-schema-2)). Unless said otherwise, the text below is about two `schema: 1` tables.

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
 "points": [{"drawing": [x, y], "model": [x, y],
             "refs": {"category": "walls", "drawing": "<id>", "model": "<id>"}}, ...]}
```

- `drawing_digest` and `model_digest` tie the alignment input to this one pair of tables. They are printed under `digests` in a finished report (exit 0 and 1), so run once first and copy them. The help (exit 0) and the refused-input output (exit 2) have no digests.
- The `refs` of a point names the element the point sits on: `category` (`walls`, `doors` or `windows`), the element id in the drawing table (`drawing`) and the element id in the model table (`model`). An id follows the contract rule (`[a-z0-9_-]`, 1 to 64 characters). The point must lie **exactly** on the place of that element (one of the two ends of a wall, the position of a door or window), the element must be on the same floor as `floor`, and two points cannot name the same element.
- If the shape of `refs` is wrong (an unknown key or category, a bad id form) the alignment is refused as `align_shape`; if a named element does not exist, is on another floor, the point is not on the place of that element, or the same element is named twice, it is refused as `align_mismatch`.
- If `refs` is left out, written on only some points, or gives the id of only one of the two tables, the alignment is still accepted (the side that is given is checked by the rules above, and a wrong value is `align_mismatch`), but **the difference numbers are not given** and the reason `align_refs_missing` is written. If the place cell of a named element is unknown, the reason is `align_refs_unverifiable` (below).
- The tool computes **the shift only** (the mean shift of the points, `align.numbers.shift_mm`). It does not correct scale or rotation and corrects nothing.
- 8 rejection reasons (`align.reason`): `align_shape` (shape error) · `align_mismatch` (floor or digest does not fit, or `refs` is wrong) · `align_too_few` (fewer than 3 points) · `align_duplicate` (a repeated point) · `align_points_too_close` (points less than 2000 mm apart) · `align_collinear` (points on one line) · `align_scale_anomaly` (the distance between the same two points differs by more than 20 mm between drawing and model) · `align_residual_too_large` (a point is still more than 20 mm off after the mean shift).

## Unit labels (`units_*` in `tables`)

`tables.drawing` and `tables.model` of a report carry the table's `units_source` as it is, with `units_trust` next to it.

| `units_source` | `units_trust` | Meaning |
|---|---|---|
| `confirmed` | `confirmed` | The table says `confirmed`. **It may be a declaration by the user, and the table alone does not show what it rests on** (a drawing without a unit that the user declared as mm is here too). The `units_note` key comes with it |
| `header` | `low` | Read from the header of the file |
| `unknown` | `none` | The unit is not known. Nothing is compared (`units_unknown`) |

Do not turn `confirmed` into "confirmed from the drawing" or "confirmed by the user". It does not mean that a dimension was checked either. Check one wall thickness or dimension against the drawing. `units_note` is there only for `confirmed`; verdicts and exit codes do not change.

## States and exit codes

| `state` | Meaning | Exit |
|---|---|---|
| `compared` | Pairs were found and the report was made | 0 |
| `compared_empty` | The comparison ran but there is not one pair (`compare.empty_reason`: `table_empty` or `no_pairs`) | 0 |
| `compared_partial` | A comparison with an incomplete table (whatever the number of pairs, see [Incomplete tables](#incomplete-tables-schema-2)) | 0 |
| `stopped_unknown` | The floor, the unit or the scale is unknown (`stop.reason`: `floor_unknown`, `units_unknown`, `scale_unknown`) | 1 |
| `shape_invalid` | A table does not have the contract shape (`reasons` list only a reason code and a place, never the typed text) | 1 |
| `align_rejected` | The alignment input was not accepted | 1 |

**Exit code 2 means that the input was refused.** That covers input that could not be read and also **a computation that could not be finished** (`compute_timeout`; the 10 seconds of compute time are counted from the first step to the last). Only one JSON line is printed (`error: input_rejected`, a fixed `cause`) and it has no digests and no limits (`thresholds`). The digests, `thresholds` and `limits` are only in a finished report (exit 0 and 1). The 17 `cause` values: `usage`, `stdin_is_terminal`, `stdin_empty`, `stdin_timeout`, `stdin_too_big`, `encoding`, `json_syntax`, `duplicate_key`, `depth`, `string_too_long`, `integer_form`, `too_many_items`, `input_shape`, `table_too_big`, `compute_timeout`, `interrupted`, `internal`.

**Exit 0 only says that the report was written to the end** (`exit_note`); it does not say the numbers are good. Exit 1 means that a report came out but **nothing was compared**.

For `stopped_unknown`, `shape_invalid` and `align_rejected`, `summary` is "nothing was compared: everything stays unconfirmed, check before use", `unconfirmed_total` is `null` and `unseen_causes` is empty. The item ids of `unseen_report` are input 1 (the drawing table) = `id 1` and input 2 (the model table) = `id 2`; since nothing was compared, both have `reason: unknown_value` and `how: not_checked`.

## Incomplete tables (`schema: 2`)

A table of a drawing or model that was **read only in part** has `schema: 2` and must have a `coverage` key at the top (a `schema: 1` table must not have it). `coverage` has exactly the five keys `floors`, `walls`, `rooms`, `doors`, `windows`, each with one of these values. Available since v0.10.0.

| Value | Meaning |
|---|---|
| `complete` | read without gaps (an empty array is a confirmed 0) |
| `partial` | holds only what was read (at least 1 item; there may be more) |
| `unread` | unknown. The array must be empty and that is **not 0** |

**The whole table is rejected** (`shape_invalid`, reason code `COVERAGE`) when: `coverage` is missing or its keys or values differ from the above, `unread` has items, `partial` has no item, all five are `complete`, `floors` is not `complete`, or `walls` is `unread` or has not one wall with a known place (`segment_mm` known). A shape error is judged before the floor, unit or scale stop.

**The report**: if either table is `schema: 2`, every finished report (exit 0 and 1) is `schema: 2` and carries the following. A refused input (exit 2) is unchanged.

- `incomplete_input: true`, `baseline_use: "withheld"`, `incomplete_input_not_for_baseline` in `limits`, and `incomplete input: only what was read, not the whole drawing; ` in front of `summary`.
- `table_coverage`: a copy of the `coverage` of `drawing` and of `model`. It is `null` for a `schema: 1` table or a `coverage` of a wrong form (a wrong value is never repeated).
- The counts in `tables` are named `items_read` (what was read), not `items`, and an `unread` category is `null`, not 0.

The state of a **report with a comparison** is `compared_partial` (exit 0). `compared_empty` is not used, even with 0 pairs. The state of a category follows the weaker of the two tables.

| Status | When | Pairs and numbers |
|---|---|---|
| `compared` | both `complete` | given |
| `read_items_only` | a side is `partial`, none is `unread` | given among the items that were read only |
| `not_compared` | a side is `unread` | not given (`null`) |

- `compare.count_status`: the status of the count comparison of all five categories. `compare.geometry_status`: the status of the pair and number comparison of walls, doors and windows; `rooms` is always `not_compared`.
- `compare.whole_counts`: `{drawing, model}` counts only for a category that can be compared as a whole (`compared`), otherwise `null`. Do not read `items_read` as the count of the whole drawing.
- `compare.pairs_total` is `null`; the number of pairs among what was read is `pairs_among_read_items`. With no pair, `empty_reason` is `no_pairs_among_read_items`.
- In `compare.categories.<category>.items`, `items` is also written as `items_read`.
- `unmatched` means "no partner among what was read". The counterpart may be unread (`pairing_note`).
- Three more causes among the unseen: `category_partly_read` (a table and category read in part, such as `drawing.walls`) · `category_not_read` (a table and category not read) · `other_side_not_read` (the places of elements that could not be compared because the other side was not read, such as `model.doors#1`).
- `unseen_report` has `unknown_value` and `not_checked` for both tables.

**Not to be used as a baseline.** It has not been checked that the re-reading of a 3D model keeps the `coverage`, nor how the side that keeps baselines takes this report. Until that is checked, this report is not used as a baseline (score-gate). When you show it to a person, say with it that the result covers only what was read, not the whole drawing.

## The door type cell (`door_type`)

Since v0.10.1 an item of `doors[]` may carry the optional cell `door_type` (an earlier version refuses the whole table). The only forms are `{"state":"known","value":"hinged"|"sliding","basis":"drawing"|"user"}` and `{"state":"unknown"}`; no cell means unknown. `not_in_key`, a value outside the lists or another form rejects the whole table with `CELL_FORM` or `CELL_VALUE`, and the cell on anything but a door rejects it with `ITEM_KEYS`. The same for `schema` 1 and 2.

**Door types are not compared.** When either table has the cell, a finished report (exit 0 and 1) has `door_type_not_compared` in `limits` and `; door types were not compared` at the end of `summary`. Pairs, counts and numbers are the same as without the cell, and its values are not copied into the report. `digests` cover the whole table, so they change with the cell: make the digests of the alignment input from that table.

## The rounded cell (`rounded`)

Since v0.12.0 a `drawing` or `model` table may carry the optional top-level cell `rounded` (an earlier version refuses the whole table). It says that **some wall coordinates or thicknesses were rounded to whole millimetres** before the table was made. There is one form only.

```json
"rounded": {"walls": ["w1", "w2"], "max_shift_um": 250}
```

- `walls`: ids of the rounded walls. At least one, each listed once. Each must be a wall of that table whose place (`segment_mm`) is known.
- `max_shift_um`: the largest shift. A whole number from 1 to 500, in micrometres (µm, a thousandth of a millimetre).

Any other form, an unknown key or a missing wall id **rejects the whole table** (`shape_invalid`, reason code `ROUNDED`, place `top`). The same for `schema` 1 and 2.

**The comparison does not change.** Numbers, pairs, the matching radius and the overlay picture stay the same, and so does the result for tables without the cell. When both tables are well formed and at least one has the cell, the report's `rounded` copies both sides as typed (`{"drawing": …, "model": …}`, `null` for a side without it). With neither, `rounded` is left out. A report that rejects a table (`shape_invalid`) does not carry it. **When `rounded` is there, a person should check the listed walls.** The tool does not verify how much was rounded; it only copies what was written. `digests` fingerprint the whole table and change when the cell is added, so build the alignment input from that table.

## What is compared

- Walls, doors and windows on the **one floor** of the alignment input. Rooms (`rooms`) are not compared; they are only counted as unseen.
- After the shift is subtracted once from the model side, **the candidates that are mutually nearest** are paired, only when they are within 1000 mm. A wall is measured at the middle of its segment, a door or window at its position.
- **Wall direction (since v0.12.1).** Two walls are candidates only when their lines differ by 45 degrees or less (exactly 45 included). Which end a wall was written from does not matter. Walls that cross at more than 45 degrees are not paired; walls that cross at 45 degrees or less can be. **A wall of length 0 has no direction and is a candidate for a wall of any direction.**
- **Equal distances (since v0.12.1).** Candidates are still set by the radius, the direction and being nearest on both sides. Where several candidates are exactly equally near, **as many pairs as possible** are made first; among the ways with that many pairs, the one with the smallest sum of unlikeness is taken (walls: the difference in direction and length; doors and windows: the width difference; a pair with a width read on one side only counts as least alike). Changing the order of the lists in a table does not change the number of pairs or the numbers. In a big group with more than 64 competing elements on one side, the number of pairs is still the largest possible, but the most alike are paired first and only the missing pairs are added by exchange, so the sum of unlikeness may not be the smallest.
- **When only walls of another direction are nearest.** Two walls run another way when they part by more than 20 mm sideways over the shorter one. When all nearest candidates of a wall run another way, every **wall of its own direction that is at most 20 mm farther than those** becomes a candidate too (this is a margin over the nearest candidate, not a limit of 20 mm between the two walls), if its ends lie closer than theirs and it takes that wall back (the wall is one of its nearest, or it accepts it under the same conditions). The candidates are fixed first, from what each of the two walls accepts, never from who was chosen for whom. Among them: (1) **as many pairs as possible**, (2) then, within a set of walls linked by candidates in which such a candidate was added, **as few pairs as possible whose two walls run another way** (wherever the candidate came from), (3) then the pairs whose ends fit best. Nothing changes when no candidate of its own direction arises, and doors and windows are paired as before.
- **The angle itself is not reported.** A turned wall can have a small `offset` and `length`. See the wall end distance `endpoint` (below) as a hint.
- **Remaining limit.** A wall of its own direction that is more than 20 mm farther than the nearest candidate loses to the nearer one. Short walls that part by 20 mm or less (at 1°, up to about 1.1 m) count as one direction. A turned wall with no candidate of its own direction is still paired. A long wall (6 m: about 0.2°) is soon one of another direction, so where another wall lies almost on it, that one may be paired instead. In a group with more than 64 competing elements on one side, (2) and (3) may not give the best choice.
- **The 1000 mm radius only limits which items can be paired.** The tool does not know which element is the real counterpart. So an item can be paired with a wrong neighbour, and a real counterpart that is farther away can stay without a pair (`unmatched`). `compare.pairing_note` in the report says so: `pairs are nearest neighbours within 1000 mm, not known counterparts; a wrong neighbour can be paired and a real counterpart farther away can stay unmatched; the angle between the two walls of a pair is not reported, so a turned wall can look close`. **A small largest value does not mean that the gaps are small.**
- An exit 0 report gives, per category (`walls`, `doors`, `windows`), the number of pairs (`pairs`), the number of pairs that stand on an alignment point (`pairs_on_alignment_points`) and `items`: the total (`items`), left out for another floor (`other_floor`), with an unknown cell (`cell_unknown`), with an absent cell (`cell_absent`), without a partner (`unmatched`), and paired (`paired`).
- **Difference numbers (`compare.stats`)**: per category, walls give `offset`, `length` and `endpoint`, doors and windows give `offset` and `width`, each as `{n, median, max}` (number of pairs n, the median, the largest). All are **whole mm** and have no sign.
  - Offset (`offset`): the distance between the middles of the wall segments, or between the positions of the doors or windows (the model after the shift is subtracted), **rounded up** to whole mm.
  - End distance (`endpoint`, walls only, since v0.13.0): the ends of the two walls are matched in both ways, the farther gap of each way is taken, and the smaller of the two (the model after the shift is subtracted) is **rounded up** to whole mm. With the same middle and length, a different direction can show. It is never below `offset`. The samples are those of `offset`. A hint, not a verdict; it does not change the pairing.
  - Length gap (`length`, walls only): the difference of the two segment lengths, rounded up to whole mm. Width gap (`width`): the difference of the widths (a whole-number subtraction).
  - The median is the middle value of the n sorted values; with an even count it is the mean of the two middle values, rounded half away from zero. With 0 samples `n` is 0 and `median` and `max` are `null` (not filled with 0).
  - If the width cell of a door or window is unknown, that pair is left out of the width samples only, and that element is listed as `width_not_compared` among the unseen.
- **A pair that stands on the alignment is left out of the samples.** The pairs are made first (nothing is taken away and paired again); then, if either element of a pair has the place of an alignment point as its end (wall) or position (door, window), the pair is left out. This includes not only the elements named by `refs` but also **other elements that share the same place**, such as walls at a corner (counted by equal coordinates). Left-out pairs are counted in `pairs_on_alignment_points` and listed in `align_used` (two places per pair, drawing side and model side).
- **When the difference numbers are not given**: if not every alignment point names an element in both tables (`align_refs_missing`), or the place cell of a named element is unknown (`align_refs_unverifiable`), it cannot be known which elements the alignment stands on. Then `compare.stats` is `null`, the reason is written in `compare.stats_withheld.reason`, and `stats_withheld` is listed once among the unseen. The counted values, such as the number of pairs, `unmatched` and `align_used`, are still given. When the numbers are given, `stats_withheld` is `null`.
- There is no field or value such as a tolerance, a pass line or "within limit". Only numbers are given, and they are not a verdict.
- With no pair at all (`compared_empty`: far apart, another floor, or an empty table) nothing was measured.
- [The overlay picture](#the-overlay-picture---picture) draws only the places of the two tables, not pairs or pair numbers.

## The overlay picture (`--picture`)

Since v0.11.0. With the one argument `--picture` the same input is checked in the same way and, instead of the numbers, an SVG picture of the two tables laid over each other is printed on the standard output. The drawing is thick red, the 3D model thin blue on top of it, moved by the accepted shift, both at the same scale. Only the one floor of the alignment input is drawn.

```powershell
cmd /c "python scripts\plan_compare.py --picture < C:\work\pair.json"
```

### How to read the picture

| In the picture | Meaning |
|---|---|
| Thick red lines and marks | the table read from the drawing |
| Thin blue lines and marks (on top) | the table read from the 3D model |
| Line · circle · square | wall · door · window |
| Four boxes at the top left | in order: walls · doors · windows · alignment (the points that lay the two tables over each other) |
| Empty box | nothing to report for that place (it does not mean a pass) |
| × (first three boxes) | one side did not read that category, so neither side is drawn |
| ○ (first three boxes) | that category was read only in part |
| Horizontal bar in the fourth box | the alignment points do not all name their elements (ids) in both tables, or a named element has no known place |
| Yellow frame | something on this floor was left out (a category not read, or an item with no known place). With only ○ there may be no frame |

**The picture is not a pass.** Kind, width, direction and thickness, rooms, text and names, pairs and other floors are not in it.

- × and ○ in the first three boxes follow the weaker of the two tables.
- An item with no known place is left out; it is not drawn at position 0.
- Only fixed words and whole numbers go into the picture, no typed text, name or id. The size limit is 524,288 bytes.

### Exit codes

| Exit | What comes out |
|---|---|
| 0 | the picture |
| 1 | no picture: the report of the normal mode when no comparison can be made (stopped, table shape error, alignment rejected), or one line `error: no_picture`, `reason: nothing_to_draw` when one side has nothing to draw |
| 2 | the input was refused (any other argument than `--picture` is `usage`), or the answer could not be sent |

**Nothing follows a cut-off answer.** If a picture, a report or a refusal line is cut off while it is sent (the reader closed, Ctrl+C and so on), the exit code is 2 and no other text is added after what already went out. So do not take what you received as whole: look at the exit code first.

### Steps to keep the picture as a file

The tool writes no file. The caller keeps the picture in this order.

1. In a folder **outside** the folder of the drawing and 3D model data, make a new temporary file by **exclusive creation** (fails if the name exists) and receive the picture into it.
2. Go on only after **exit code 0**, and only when **the whole file parses as XML** and ends with `</svg>`.
3. **Publish** it under the new name in a way that fails when that name already exists (a hard link does). Looking first whether the name exists and then moving is not enough: a file made in between would be replaced.

If a step fails, delete only the temporary file. Writing straight with `>` wipes a file of the same name and can leave a half file. These steps were run with made-up tables: a new name was kept; an existing name and a run with exit 2 were not. A disk without hard links was not tried (unverified).

## What was not seen (`unseen_causes`)

For each cause, the number the program counted and the places (like `drawing.walls#2`). **At most 50 places are listed** (`scope_truncated` is `true` when the list was cut); the count is the full count. Whether a side has a cell nobody read is judged for each side from the full list before any cut, so a cut list never hides that side. `summary` is `unconfirmed N remain, check before use` in an exit 0 report (`compared` and `compared_empty`; `unconfirmed_total` is that N) and `nothing was compared: everything stays unconfirmed, check before use` in an exit 1 report, where `unconfirmed_total` is null.

The 11 causes (exit 0 report of `schema: 1`; the 3 of incomplete tables are under [Incomplete tables](#incomplete-tables-schema-2)): `cell_unknown` · `cell_absent` · `width_not_compared` (a door or window whose width cell is unknown) · `unmatched` · `align_used` (the places of the elements of the pairs that stand on the alignment, two per pair) · `other_floor` · `rooms_not_compared` · `stats_withheld` (the difference numbers are not given; one entry, no place list) · `wall_reference_unknown` (the contract does not fix the wall reference plane) · `no_door_window_height_in_contract` (the contract has no height cell for doors and windows) · `independent_sources_unconfirmed`. The last three are listed once each in every exit 0 report. In an exit 1 report `unseen_causes` is empty.

`independent_sources` is **always false**. Even if the input says otherwise it is not raised, and it is counted only as "independent source not confirmed". The tool cannot know whether the two tables came from the same picture.

`unseen_report` has the UNSEEN-R shape. **In a report with no pair (`compared_empty`) and in an exit 1 report, both tables are `unknown_value` and `not_checked`.** In a report with pairs (`compared`), only a side that has `cell_unknown`, `cell_absent` or `width_not_compared` is `unknown_value` and `not_checked`; the other is `measured_only` (it was measured in numbers; it does not mean anyone looked at a picture). `align_used` and `stats_withheld` do not turn a side into unconfirmed.

## Limitations

- **20 mm is only the line of the alignment check.** There are two: if the distance between the same two points differs by more than 20 mm between drawing and model, `align_scale_anomaly`; if a point is more than 20 mm away after the mean shift is subtracted, `align_residual_too_large`. So **a gap of 20 mm or less is not caught by this check**, and an accepted alignment does not mean that the two tables are aligned (`align.note`). The pairing radius (1000 mm) is a separate value.
- Rooms are not compared.
- **A table that writes a category it did not read as an empty array of `schema: 1` cannot be told apart.** It reads as a confirmed 0, so the side that makes the table has to use `schema: 2` and `coverage`.
- **An alignment error that both drawing and model share is not caught.** The points are values that a person chose.
- Whether the two tables have independent sources cannot be known (above).
- The reference plane of a wall (center line, outer face and so on) is unknown, and the offset of a wall is measured between the middle points only. Wall thickness and door and window heights are not compared.
- **A pair is the nearest neighbour, not a confirmed counterpart.** A wrong neighbour can be paired and give a small number. The numbers are those after the shift only; scale and rotation are not corrected.
- `scale` is for display only and is not used in the computation.
- Of the values below, **six are printed under `thresholds`** (`align_residual_mm`, `align_min_pair_mm`, `match_radius_mm`, `max_stdin_bytes`, `read_seconds`, `compute_seconds`) and these six are **start values (estimates)**. They are only in a finished report (exit 0 and 1, all states), not in the help or the refused-input output (exit 2). The size of one table and of the alignment input and the other limits are **fixed in the program and not printed**.

| Start value | Value |
|---|---|
| Alignment residual (`align_residual_mm`) | 20 mm |
| Minimum distance between alignment points (`align_min_pair_mm`) | 2000 mm |
| Pairing radius (`match_radius_mm`) | 1000 mm |
| Whole input (`max_stdin_bytes`) | 549,888 B |
| Reading time / compute time (`read_seconds`, `compute_seconds`) | 10 seconds each |

Fixed limits that are not printed: 262,144 B for one table, 24,576 B for the alignment input (the whole input is two tables + the alignment input + 1,024 B for the outer JSON), 1024 items per list, 64 characters per text, whole numbers up to 10⁹ (10 digits), 3 to 64 points per room outline, 64 alignment points, JSON output up to 256 KiB (the SVG picture has its own limit, 524,288 B = 512 KiB). An input over a limit is refused, never partly processed. The `limits` list in the report (7 entries, one more each with an incomplete table or a `door_type` cell) restates the limitations by name; like the digests, it is not in the help or the refused-input output.

## Values from a real run

Two tables with 4 walls and 1 door each (the model is moved 1000 mm along x and 500 mm along y, wall `w4` is 50 mm longer, and the door is 50 mm wider) and 3 alignment points (ends of the walls `w1`, `w2` and `w3`, each point with its `refs`).

Exit 0, `state: compared`, `align.numbers`: shift `[1000, 500]`, residual 0 mm, `points_used` 3. Pairs: 4 walls (3 of them stand on the alignment), 1 door, 0 windows (`pairs_total` 5). `compare.stats`: wall `offset` n 1, median 25, largest 25; wall `length` n 1, 50, 50; wall `endpoint` n 1, 50, 50; door `offset` n 1, 0, 0; door `width` n 1, 50, 50; windows n 0 (`median` and `max` are `null`). Unseen: 6 places of `align_used` and one each of `wall_reference_unknown`, `no_door_window_height_in_contract` and `independent_sources_unconfirmed`; `summary`: `unconfirmed 9 remain, check before use`; `unseen_report` has `measured_only` for both tables.

The same tables with all `refs` removed also give exit 0, but `compare.stats` is `null` and `stats_withheld.reason` is `align_refs_missing`. What is left out of the samples is decided by the coordinates of the points, not by element ids, so the 3 wall pairs are still left out and `align_used` has the same 6 places; `stats_withheld` is added once to what was not seen, and `summary` is `unconfirmed 10 remain, check before use`. Removing only the model ids gives the same result, and changing a given drawing id to an element that does not exist gives exit 1 (`align_mismatch`). It was not tried with a real person's drawing or a real 3D model (unconfirmed).
