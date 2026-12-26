# render_gate calling contract (schema 1)

> The tables below (under `<!-- contract:... -->`) are compared one field and one value at a time with the program by `tests/test_render_gate_contract.py`. Adding or removing a first-column name (in backticks) breaks that test. The text outside the tables is explanation for the reader.

## What this document is

`render_gate` (`scripts/render_gate.py`) only reads picture files and prints **hints** as one JSON line. This document is the agreement for other tools (turnkey, Sodam ARCH-GATES and so on) that read this output. The agreement is for **schema 1**.

- `check` and `review` **never give a verdict.** They do not say pass or fail, and they never block the work. The one exception is [video-check](#video-check-check-before-a-video), which tells with `ready` and the exit code whether the records are complete.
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
python scripts/render_gate.py review --root <work folder> --record <review record.json> [--of N]
python scripts/render_gate.py review --template N        (N is 1..50, prints an empty frame)
python scripts/render_gate.py video-check --root <work folder> --cuts <cut list.json> --record <review record.json>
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

`review_id` is a number the tool assigns from 1 (the number in the input is not accepted). `item` is 1 to 50. The combinations by state: `review_requested` has both `model` and `verdict` `null`; `review_recorded` has both with a value; `human_confirmed` has `model` `null` and a value in `verdict`. The same `(item, state, model)` cannot be written twice. The input may carry the optional key `sha256` (fingerprint of the picture file, 64 lowercase hex characters; `null`, uppercase or another length is refused). For a record with `sha256` a duplicate is `(state, model, sha256)`; without it, `(item, state, model)` as before. The `review` output shows `sha256` only for records that had it in the input. `--template N` takes N from 1 to 50 and prints `review_id` and `item` in the order 1..N. **`human_confirmed` and `pass` are only values typed in the input; the tool does not verify them.**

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

## unseen input rules (review --record)

A line of the review record has the four keys `item`, `state`, `model` and `verdict`, and may add the optional key `unseen` (also allowed on `review_requested`). `unseen` is a list of strings with at most 8 entries. This key is for picture review only. Using these codes does not mean a video or a sound was reviewed.

- 9 reason codes are accepted (table "unseen code values"); the tool computes the group (`what`) and how far it was seen (`how`) from the reason.
- The 4 reserved codes (`video_not_played`, `audio_not_heard`, `frames_not_sampled`, `drawing_unread`) are not accepted for now and are refused (exit 2, empty stdout).
- The same known code twice in one record, a value that is not a list, or an entry that is not a string is refused (exit 2).
- One item has at most 8 different reasons in all its records together. The 9th is refused (exit 2).
- The same reason for the same item in two records is also refused (exit 2). The one exception is `unknown_value`, which is counted once however often it appears.
- A string that is on neither list is not refused. All such strings in one record together count as one `unknown_value`, and the typed text is never shown in the output.
- `--of N` (1 to 50, 1 or 2 digits) can be used only with `--record`. When given, `unreviewed_total` is the number of items 1 to N that have no `review_recorded` or `human_confirmed` record; when not given it is `null` (not 0). It is refused (exit 2) together with `--template`, or when an item number is larger than N.
- The output of `--template N` has `unseen` as `[]` in every record, `unreviewed_total` equal to N and `coverage` equal to `incomplete`.

**Reason codes and the computed values** (this table is not one that the tests compare; the code comparison is done by the tables "unseen code values", "unseen what values" and "unseen how values" below.)

| Reason code | `what` | `how` |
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

**How a reviewer verdict maps to a record.** Pass = `verdict: pass` with an empty `unseen`; doubt = `needs_eyes`; fail = `fail`; **unseen = `needs_eyes` with one or more `unseen` reasons**. An item already checked as numbers, such as a size or ratio, is not written as `measured_only`.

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
| An empty `unseen` list read as proof that everything was seen | An empty list only means nothing was written down. The writer may have left something out and the tool cannot know |
| `none_recorded` of `coverage` read as "complete" | `none_recorded` only means "no gap was written down", not evidence that there is no gap. There is no "complete" value |
| The `null` of `unreviewed_total` read as 0 | `null` means "unknown" (called without `--of`). It is not 0 |
| `contradictions` trusted as authoritative, or an empty list read as safe | It is a separate optional key outside the authoritative `unseen_report`. An empty list is not proof that there is no contradiction |
| `unseen` codes read as a video or sound review | They are for picture review only. The 4 video, sound, frame and drawing codes are reserved and refused for now |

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

**Rules about unseen items (for the calling side).** A `coverage` value that is not in the contract is `UNKNOWN` by rule 7. When `unseen_total`, `unreviewed_total` (a number) or `contradictions_total` is above 0, or `coverage` is `incomplete`, the result is at most HINTS and can never be a "pass". A `null` `unreviewed_total` means the review scope is unknown, and it is not 0. An empty `unseen` is never written as "everything was seen". If even one item is unseen, wording such as "all passed", "no problem" or "all clear" is not used and the answer starts with "N unseen left, check before use". Other words with the same meaning are not caught by this tool (a limit).

**Whether a review happened is a separate matter from run state and hints.** A normal `check` output (exit code 0) that meets none of the rules above is not `UNKNOWN`; it is **hints (HINTS) in the state "no review evidence"**. The `check` output holds no evidence that a person looked; that evidence is checked only in the `review` output or in the caller's own separate record, and only when reading the output of the `review` command: keep `state` and `verdict` exactly as typed in the input as that evidence, and never turn `human_confirmed` or `pass` into a PASS. Even then it is only a value typed in the input that the tool does not verify. The caller never builds a PASS from the render_gate result alone, whether `human_confirmed` is typed or not and whether there are hints or not (at best `UNKNOWN` or hint level).

Even when all of these are avoided, the most you get is **hints (HINTS)**, and the case of no hint at all ("no hint") is not a pass either. `person` is always `unknown`, so no conclusion about people can be drawn either.

## video-check (check before a video)

Checks that every picture going into a video has a review record that passes the file as it is now. It only reads and stores nothing. The paths are short relative paths below `--root` (picture paths too).

```text
cuts.json    {"version":1,"cuts":[{"image":"out/01.png","space":"interior","representative":true}]}
reviews.json {"version":1,"reviews":[{"item":1,"state":"human_confirmed","model":null,"verdict":"pass","sha256":"<64 characters>"}]}
```

**Input.** 1 to 50 cuts; the cut number is the position in the list (from 1) and `item` is that number. `image` and `space` (`interior`, `exterior`) are required; `representative` is optional and takes only `true` or `false` (1 and 0 are refused). The other optional keys are, in a cut, `representative_people` (`true` or `false`, a representative picture that shows people large), `lens_mm` (a number, 35 mm equivalent) and `lens_reason` (text), and beside `version` and `cuts`, `people_none_reason` (text). The lens key and the two reason texts are only received: they are not judged, the range of the number is not checked and they are not written to the output. An old file without these four keys gets the same verdicts and exit code as before. Unknown keys, duplicate keys, NaN and infinity are refused; decimals are accepted only in `lens_mm`. The review record has the shape of `review --record` plus the optional `sha256`, 1 to 150 records. Both files are at most 256 KiB. Pictures are single-frame PNG, JPEG or WEBP, at most 32 MiB and 12 million pixels, each side 8 to 8192, 512 MiB per command.

**Exit codes.**

| Code | Meaning | stdout |
|---|---|---|
| 0 | every cut is ready | one JSON line |
| 1 | some cut or kind is not ready | one JSON line (with the reason) |
| 2 | could not be judged | empty; stderr has `render_gate.py: error: video-check: …` |

The caller treats **only 0 as a pass**.

**When a cut passes.** `verdict` is `pass`, `sha256` equals the current file, and `unseen` has none of `not_opened`, `reference_not_opened`, `tool_unavailable`, `unknown_value`, `measured_only`. The partial codes (`region_not_viewed`, `text_unreadable`, `detail_too_small`, `mask_inside_unchecked`) are allowed and shown in the result `unseen`. The rule is the same for AI and person. Each kind has exactly one representative cut, and it needs a `human_confirmed` pass. A cut with `representative_people` `true` needs a `human_confirmed` pass too, but it is not counted in this "one per kind". Ask the person to confirm the representative pictures together, once (a wording rule; the code does not check it).

**Reason codes (`cuts[].reason`, the first that applies, from the top).**

| Code | Meaning |
|---|---|
| `image_*` | the picture cannot be read (`image_not_file`, `image_too_large`, `image_changed`, `image_format`, `image_unreadable`, `image_image_size`, `image_frames`, `image_depth`, `image_color`) |
| `space_conflict` | the same file is listed as interior and as exterior |
| `fail_recorded` | a `fail` with the same `sha256`, or a `fail` without `sha256` for the same cut number |
| `user_needs_eyes` | a person wrote `needs_eyes` |
| `needs_eyes` | an AI wrote `needs_eyes` and there is no accepted pass record of a person for this file |
| `pass_not_seen`, `only_requested`, `other_file`, `record_without_sha`, `no_record` | no pass counts (written as not seen, only requested, record of another file, no `sha256`, no record) |
| `no_user_check` | `representative` or `representative_people` cut with no accepted pass record of a person for this file |

`spaces[].problem` is `representative_missing` (none) or `representative_many` (two or more).

**Output keys.** `tool`, `schema` (1), `command` ("video-check"), `run` ("ok"), `ready`, `cuts[]` (`cut`, `space`, `representative`, `sha256`, `ready`, `reason`, `message`, `checked_by`, `unseen`), `spaces[]` (`space`, `representative_cut`, `problem`, `message`), `ai_only[]`, `input_sha256` (`cuts`, `record`), `notice` (a fixed sentence about the limits). `cuts[].representative` is the input `representative` value as it is; `representative_people` does not change it. `checked_by` is `user_confirmation_claimed` (it is **written** that a person checked), `ai_only` or `null`. `ai_only` means that an AI pass counts and there is no accepted pass record of a person for this file; it does not mean that nobody looked (a person's record without `sha256` may exist). It is not a verified fact, so the caller should show it as it is.

**Limits.** A record is a text file: who wrote it, and whether anyone looked, cannot be checked (an AI can make up a human confirmation). A cut left out of the list, or a wrongly named kind, is not noticed. Files can change after the check, so compare order, kind, representative and `sha256` again right before running. If the video tool does not run this check, nothing is blocked. A `fail` without `sha256` keeps applying to that cut number until it is removed or given a `sha256`.

## Notice keys of preparation and finalization (`render_guard.py`)

These keys are written by `render_guard.py`, not by `render_gate.py`. **They are notices only: nothing is blocked** and no exit code changes.

| Where | Key | Value | Meaning |
|---|---|---|---|
| job of `--prepare` | `reference_roles_missing` | list | which of `material` and `lighting` is not in `--ref-role` (both when there is no reference picture) |
| job of `--prepare` | `light_conflict` | `true`, `false` | the light descriptions contradict each other in a form the tool recognizes (for example `late afternoon, neutral lighting`, see below); the two phrases are in the stderr warning |
| job of `--prepare` | `light_check_needed` | `true`, `false` | they may contradict each other and need checking (`false` when `light_conflict` is `true`) |
| manifest of `--finalize` | `result_smaller_than_source` | `true`, `false`, `"unknown"` | the generator's picture or the saved one is narrower or lower than the original. `"unknown"` means the generated size is not known, so it could not be judged. A generation without an original has no such key |

The light check reads only fixed Korean and English words in `--style` (or `--prompt`), `--extra` and `--edit-area`, and compares them together with the default neutral-light sentence that edits get. A phrase outside the list is not noticed, so `false` does not mean that there is no conflict. `light_conflict` is given only in one recognized form: every written text holds nothing but the listed light words and a few fillers (`light`, `lighting`, `mood` and so on), for example `late afternoon, neutral lighting`, or the default neutral sentence with `late afternoon`. As soon as there is any other wording, a word list cannot tell which light belongs where, so a pair that may contradict is only reported as `light_check_needed`. Asking for more reference pictures is the caller's job; this tool does not ask.

## Version rules

- **The input `version` and the output `schema` are separate contracts.** Today both are 1 and the code uses the same number. When the output `schema` is raised, whether existing input files (`version` 1) are still accepted must be **guaranteed separately**.
- **Adding a field** to the output does not raise `schema`. The caller **ignores** extra fields it does not know.
- **Renaming, retyping, changing the meaning of, or removing** an existing field raises `schema`. The caller answers `UNKNOWN` when `schema` differs.
- Existing output fields are not changed, only added to. The tables in this document and the tests keep that.
- `unseen_report`, `contradictions`, `unseen_codes` and `reviews[].unseen` are added fields, and `schema` stays 1. The optional input key `unseen` and the option `--of` are only additions; existing input is read as before.

## review call example (unseen)

This is the result of a real run with a temporary record (2 lines) and `--of 3`. Item 1 has `needs_eyes` with `region_not_viewed` and a free sentence that is not in the list; item 2 has `pass` with `measured_only`. (The values below are the key parts of the real output of the current code; unlike call examples 1 to 3, this example is not one the tests compare.)

```
python scripts/render_gate.py review --root <work folder> --record records.json --of 3
```

Exit 0, and the key parts of the output are:

```
reviews[0].unseen = ["region_not_viewed", "unknown_value"]     (the free sentence is not in the output)
unseen_report = {"contradictions_total": 2, "coverage": "incomplete", "schema": 1,
  "unreviewed_total": 1, "unseen_total": 3,
  "unseen_items": [
    {"how": "viewed", "id": 1, "reason": "region_not_viewed", "what": "region"},
    {"how": "not_checked", "id": 1, "reason": "unknown_value", "what": "image"},
    {"how": "measured_only", "id": 2, "reason": "measured_only", "what": "image"}]}
contradictions = [{"code": "pass_with_unseen", "item": 2, "review_id": 2},
                  {"code": "measured_only_with_pass", "item": 2, "review_id": 2}]
```

How to read it: 3 are unseen (`unseen_total` 3); item 3 has no record, so `unreviewed_total` is 1, and therefore `coverage` is `incomplete`. Item 2 is a pass with something unseen, so 2 contradictions appear in the separate key. The same record run without `--of` gives `null` for `unreviewed_total` and the rest is the same. A reserved code (for example `audio_not_heard`) gives exit 2 with an empty stdout.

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
