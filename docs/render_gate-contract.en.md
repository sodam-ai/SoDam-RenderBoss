# render_gate calling contract (schema 1)

> The tables below (under `<!-- contract:... -->`) are compared one field and one value at a time with the program by `tests/test_render_gate_contract.py`. Adding or removing a first-column name (in backticks) breaks that test. The text outside the tables is explanation for the reader.

## What this document is

`render_gate` (`scripts/render_gate.py`) only reads picture files and prints **hints** as one JSON line. This document is the agreement for other tools (turnkey, Sodam ARCH-GATES and so on) that read this output. The agreement is for **schema 1**.

- The tool **never gives a verdict.** It does not say pass or fail, and it never blocks the work.
- It does not look for people either. `person` is **always `unknown`**.
- It writes no file, generates no picture and does not connect to the internet (the code has no network module). However, when the work folder (`--root`) is a shared or remote folder, reading it is done by the operating system, and that has not been tried on this PC (unverified).
- The caller **must not build a PASS from this output.** The best result is "no hint", and when unsure the caller keeps `UNKNOWN` (see "UNKNOWN rules" below).

## Know this first: do not mix three things

The output carries three different kinds of information. Do not read them as one.

| What | Where | What it tells you | What it does not tell you |
|---|---|---|---|
| 1. Run state | exit code, `run` | whether the program ran and read every file | whether the picture is good or bad |
| 2. Hints | `findings`, `problems`, `derived[].status` | what stood out in the picture (repeat pattern, empty area, enlargement, derived size mismatch and so on) | a verdict. No hint does not mean safe |
| 3. Human review evidence | `review` | review records **typed by a person** in the input file | who really looked. The tool does not verify it |

- **Hints appear even with exit 0.** Exit 0 only means "it ran and read every file". It is not a pass.
- **`run` is `ok` even with exit 1.** Exit 1 means "it ran but some files could not be read" (a partial result).
- Values such as `human_confirmed` and `pass` are only text typed in the input file. The tool does not check that they are true.
- When the optional `result` is not in the request, there is nothing to judge for that item and `result` in the output is `null`.
- `id`, `item` and `review_id` are numbers **inside one call only**. Across calls the same number is not guaranteed to mean the same picture. The caller must check the link between calls by other means. `input_sha256` points only at the one review file.

## How to call it and the exit codes

```
python scripts/render_gate.py check  --root <work folder> --requests <request file.json> [--enlarge-limit 1000..10000]
python scripts/render_gate.py review --root <work folder> --record <review record.json>
python scripts/render_gate.py review --template N        (N is 1..50, prints an empty frame)
```

`--root` (the work folder, the current folder when left out) may also be an absolute or shared (UNC) path. Every other path (request file, pictures, derived pictures, review record) is a **short relative path** below the work folder (no drive letter, no server name, no `..`). The request file has the shape `{"version": 1, "items": [...]}` with 1 to 50 items.

| Exit code | Meaning | stdout |
|---|---|---|
| 0 | `check`: it ran and read every file. `review --record`: it read the one review record file and its shape is right. `review --template`: no file is read, an empty frame is printed | one JSON line |
| 1 | it ran but some file could not be read (see `problems`). Only for `check` | one JSON line (partial result) |
| 2 | refused or failed | **empty.** A sentence for people goes to stderr |

- `review` exits with 0 or 2 only.
- `--help` exits 0 but prints no JSON.
- **Do not use the wording, the number of lines or the prefix of stderr as a machine condition.** It is text for people and may change. For argument errors, usage lines may follow.
- The JSON is at most 256 KiB (262144 bytes) long, measured before the line break, and its keys are sorted.
- The `files` limit (400) is the number of files one call reads, and **the request file counts too.**

## How to read the tables

The tables below list only names and types. The value ranges and "always present?" are in the text above each table. New fields may only be **added** to a table (see "Version rules"); existing names, types and meanings do not change.

## check top level

`tool` is `render_gate`, `schema` is `1`, `command` is `check`. `run` is only `ok` today, but the caller treats any other value as `UNKNOWN`. `items` holds 1 to 50 entries in request order. `findings_total` is the sum of all `findings` counts, `problems_total` is the sum of all `problems` counts, and above 0 the exit code is 1. `needs_other_eyes` is true when any item is true (a hint that a person's eyes are needed). `notice` is a fixed sentence; its wording is not used for any decision.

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

All are integers. Defaults: repeat pattern `grid_limit_permille` 500, empty area `empty_limit_permille` 700, enlargement `enlarge_limit_x1000` 1250 (= 1.25 times, 1000..10000 with `--enlarge-limit`), analysis edge `analysis_edge` 512, file count `files` 400. A hint is raised **at** its level or above; an enlargement only **above** its limit.

<!-- contract:check.limits -->

| name | type |
|---|---|
| `grid_limit_permille` | int |
| `empty_limit_permille` | int |
| `enlarge_limit_x1000` | int |
| `analysis_edge` | int |
| `files` | int |

## one item of items[]

`id` is the place in the request list (from 1, 1 to 50). The `id` text typed in the input is not printed back. `original` is a required input; when it cannot be read or understood, only `original` in the output becomes `null` and `problems` says why. `result` is `null` when it is not in the request or cannot be read. `person` is always `unknown`, `derived` has 0 to 8 entries, `findings` is sorted without duplicates. `problems` is in the **order they happened** and the same value can repeat (it is not sorted or de-duplicated). `needs_other_eyes` is true when `findings` or `problems` is not empty.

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

`bytes` is at most 32 MiB and `sha256` has 64 hex digits. `grid_score_permille` and `empty_permille` are 0 to 1000 and may be `null` when the picture is too small or flat. The four score keys (`grid_score_permille`, `empty_permille`, `grid_reason`, `empty_reason`) are **always present**; only the scores can be `null`. `grid_reason` is `null`, `too_small` or `flat`; `empty_reason` is `null` or `too_small`.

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

Only in `result`. When the aspect ratio differs from the original by **more than 2%**, the "ratio differs" case applies (`aspect_changed` is true) and `scale_x1000` and `enlarged` are `null`. Without an `original` these three keys are `null` as well. `scale_x1000` is the factor over the original times 1000 (1500 = 1.5 times).

<!-- contract:check.result_extra -->

| name | type |
|---|---|
| `aspect_changed` | bool \| null |
| `scale_x1000` | int \| null |
| `enlarged` | bool \| null |

## derived[] entry

The result of checking a derived picture (thumbnail, before/after, vertical crop) in the real file. The names are exactly the code's: `kind`, `declared` (the size the request stated, each 1 to 65535), `actual` (the size read, `null` when it could not be read), `sha256`, `status`, `code`. `code` has a value only when `status` is `unchecked`, otherwise `null`. The derived entry of the input request (`kind`, `path`, `size`) uses other names; do not mix them up.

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

`review` in the `check` output is only a mark meaning "another pair of eyes would help". When `needs_other_eyes` is true, `state` is `review_requested`, otherwise `null`. `model` and `verdict` are always `null` here. `human_confirmed` never appears in this table. So **the `check` output holds no human review evidence** (the state "no review evidence"). Review records can be seen only in the output of the `review` command or in the caller's own separate record.

<!-- contract:check.review -->

| name | type |
|---|---|
| `state` | str \| null |
| `model` | null |
| `verdict` | null |

## review top level

The output of the `review` command. `reviews` has 1 to 150 entries; `input_sha256` has 64 hex digits for `--record` and is `null` for `--template`. `models` and `verdicts` are the fixed lists below. The command stores nothing: it checks the shape of the records you typed and prints them back with numbers.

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
| `unseen_report` | object |
| `contradictions` | list |
| `unseen_codes` | list |

## reviews[] entry

`review_id` is a number the tool assigns from 1 (the number in the input is not accepted). `item` is 1 to 50. The combinations by state: `review_requested` has both `model` and `verdict` `null`; `review_recorded` has both with a value; `human_confirmed` has `model` `null` and a value in `verdict`. The same `(item, state, model)` cannot be written twice. `--template N` takes N from 1 to 50 and prints `review_id` and `item` in the order 1..N. **`human_confirmed` and `pass` are only values typed in the input; the tool does not verify them.**

<!-- contract:review.entry -->

| name | type |
|---|---|
| `review_id` | int |
| `item` | int |
| `state` | str |
| `model` | str \| null |
| `verdict` | str \| null |
| `unseen` | list |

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

## unseen_report (review output)

<!-- contract:review.unseen_report -->

| name | type |
|---|---|
| `schema` | int |
| `unseen_total` | int |
| `unreviewed_total` | int \| null |
| `contradictions_total` | int |
| `coverage` | str |
| `unseen_items` | list |

## unseen_report.unseen_items[] entry

<!-- contract:review.unseen_item -->

| name | type |
|---|---|
| `id` | int |
| `what` | str |
| `reason` | str |
| `how` | str |

## contradictions[] entry

<!-- contract:review.contradiction -->

| name | type |
|---|---|
| `review_id` | int |
| `item` | int |
| `code` | str |

## unseen code values

<!-- contract:enum.unseen_codes -->

| value |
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

## contradiction code values

<!-- contract:enum.contradiction_codes -->

| value |
|---|
| `measured_only_with_pass` |
| `pass_with_unseen` |

## unseen what values

<!-- contract:enum.unseen_what -->

| value |
|---|
| `image` |
| `mask` |
| `reference` |
| `region` |
| `text` |

## unseen how values

<!-- contract:enum.unseen_how -->

| value |
|---|
| `measured_only` |
| `not_checked` |
| `viewed` |

## coverage values

<!-- contract:enum.coverage -->

| value |
|---|
| `incomplete` |
| `none_recorded` |
| `scope_unknown` |

## derived.status values

<!-- contract:enum.derived_status -->

| value |
|---|
| `mismatch` |
| `missing` |
| `ok` |
| `unchecked` |

## grid_reason values (null is possible too)

`null` means a score could be made. A reason value says why the score is `null`.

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

A value starting with `original_` or `result_` says which picture the hint is about. There is no `derived_ok` value (when all is fine, nothing is written). A value not in this list makes the caller answer `UNKNOWN`.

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

`problems` are not hints but **reasons a file could not be read**. When `problems_total` is above 0 the exit code is 1. `derived_missing` means a declared derived picture is not there.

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

## Risks and how they are prevented

| Risk | How it is prevented |
|---|---|
| Reading exit 0 or `run` = `ok` as "passed" | Exit 0 only means "it ran and read". Hints appear with exit 0 too. The caller never builds a PASS |
| Parsing an empty stdout after exit 2 and getting a wrong result | An empty stdout, or one that is not a single JSON line, means `UNKNOWN` |
| Throwing away or fully trusting the partial result of exit 1 | Look at `items` for reference, but the whole result is `UNKNOWN` |
| Assuming a key that can be `null` is always filled | Use the text and tables above, and read so that `null` does not break the reader |
| Taking a human review record as a fact the tool checked | `human_confirmed` and `pass` are values typed in the input. The tool does not know who looked |
| Assuming the same number is the same picture in another call | `id`, `item` and `review_id` are numbers inside one call. The caller checks the link by other means |
| Depending on stderr wording | stderr is for people. It is not used for machine decisions |
| A new field breaking the calling tool | Unknown extra fields are **ignored** |

## UNKNOWN rules

`render_gate` gives no verdict, so it cannot produce a "pass". The caller keeps the result as `UNKNOWN` when **any one** of these applies.

1. The exit code is 1 or 2, or any value other than 0. (`items` of an exit 1 may be looked at, but the whole result is `UNKNOWN`.)
2. There is no output, or it is not one JSON line, or it cannot be understood (cut off, two lines, duplicate keys included).
3. `schema` is not the expected value (1).
4. `tool` or `command` differs from what was expected, or `run` is not `ok`.
5. A required field is missing or its type differs from the tables.
6. `id` or `item` is outside 1..50, or the order of the numbers is wrong.
7. An enumerated value that is not in this contract appears. (Adding new values is allowed, but the caller does not know them, so the result is `UNKNOWN`.)
8. No result arrived, for example because of a timeout.

A `review.state` of a `check` item that is neither `review_requested` nor `null` is a value not in the contract and falls under rule 7.

**Whether a review happened is a separate matter from run state and hints.** A normal `check` output (exit code 0) that meets none of the rules above is not `UNKNOWN`; it is **hints (HINTS) in the state "no review evidence"**. The `check` output holds no evidence that a person looked; that evidence is checked only in the `review` output or in the caller's own separate record, and only when reading the output of the `review` command: keep `state` and `verdict` exactly as typed in the input as that evidence, and never turn `human_confirmed` or `pass` into a PASS. Even then it is only a value typed in the input that the tool does not verify. The caller never builds a PASS from the render_gate result alone, whether `human_confirmed` is typed or not and whether there are hints or not (at best `UNKNOWN` or hint level).

Even when all of these are avoided, the most you get is **hints (HINTS)**, and the case of no hint at all ("no hint") is not a pass either. `person` is always `unknown`, so no conclusion about people can be drawn either.

## Version rules

- **The input `version` and the output `schema` are separate contracts.** Today both are 1 and the code uses the same number. When the output `schema` is raised, whether existing input files (`version` 1) are still accepted must be **guaranteed separately**.
- **Adding a field** to the output does not raise `schema`. The caller **ignores** extra fields it does not know.
- **Renaming, retyping, changing the meaning of, or removing** an existing field raises `schema`. The caller answers `UNKNOWN` when `schema` differs.
- Existing output fields are not changed, only added to. The tables in this document and the tests keep that.

## Three call examples

These are real runs on synthetic pictures (long hashes are shortened with `…`).

### Example 1. A normal run (exit 0, still with hints)

Request file (`r1.json`):

```json
{"version": 1, "items": [{"id": "a", "original": "in/a.png", "result": "out/a.png",
  "derived": [{"kind": "thumbnail", "path": "out/a-thumb.png", "size": [320, 180]}]}]}
```

```
python scripts/render_gate.py check --root <work folder> --requests r1.json      ->  exit 0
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

How to read it: the exit code is 0 and `run` is `ok`. Still, `findings` holds `derived_mismatch` (the thumbnail was asked as 320x180 but is really 160x120) and `enlarged` (1.5 times larger). The item's `review.state` is `review_requested`. The caller's result is **not PASS** but "no review evidence + hints present" (HINTS), and a person must look.

### Example 2. A failure (exit 2, empty stdout)

```
python scripts/render_gate.py check --root <work folder> --requests nothing.json   ->  exit 2
stdout: (empty)
stderr: render_gate.py: error: a file is not a plain single file inside the work folder (missing, a folder, special, or has another name)
```

How to read it: the request file does not exist, so it was refused. There is no JSON on stdout, so the result is `UNKNOWN`. The stderr sentence is only for a person to read the cause and is not used for machine decisions (the wording may change).

### Example 3. UNKNOWN (exit 1, some file not readable)

This is example 1 with `derived` removed, when the `result` file (`out/missing.png`) does not exist. `original` is the same picture as in example 1. Request file (`r2.json`):

```json
{"version": 1, "items": [{"id": "a", "original": "in/a.png", "result": "out/missing.png"}]}
```

```
python scripts/render_gate.py check --root <work folder> --requests r2.json      ->  exit 1
```

The exit code is 1 and JSON is printed (only the long hash and the `notice` sentence are shortened).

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

How to read it: `run` is `ok` and `original` was read, but `result` is `null` and `problems` holds `result_not_file`. `derived` is empty because the request did not list any. Because of exit 1 the **whole result is `UNKNOWN`**. `items` is for reference only.
