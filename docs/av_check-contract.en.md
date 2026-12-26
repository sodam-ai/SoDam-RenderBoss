# av_check connection contract (schema 1)

> This is an explanation for people. `tests/test_av_check.py` does not compare this file with the code automatically. Field names and values were checked in `scripts/av_check.py` and its tests. The sound examples are real runs on a synthetic tone (not a human voice).

## What this is

`av_check` (`scripts/av_check.py`) only **reads** a narration sound (WAV) and a script (a UTF-8 text file) and prints pace and pause numbers as one JSON line. It reports numbers only. The commands now are `pace`, `duration` (the length of a video or sound file; see the `duration` section below; since v0.8.0), `sheet` (a sample sheet of a video; see the `sheet` section below; since v0.9.0) and `compare` (start and end comparison; see the `compare` section below; since v0.9.0). It does not make videos; it only checks with numbers. The first sections below describe `pace`. This file is the promise for whoever reads that output, for **schema 1**.

- **No verdict.** It never says passed, failed, fast or slow, and it blocks nothing. `human_review_required` is always `true`.
- **No speech recognition.** Pace is `Hangul syllables in the script ÷ sound length in seconds`. If the script differs from what was read, the numbers are wrong too.
- It writes no file (not even `__pycache__`), uses no internet (the code has no network module), and `pace` calls no other program (`duration`, `sheet` and `compare` run the ffmpeg program that the user names). The output shows file **names** only, never folder paths.
- The caller **must not make a PASS** from this output. A person has to listen to the sound.

## How to call

```powershell
python scripts/av_check.py pace --audio "C:\work\narration.wav" --script "C:\work\script.txt"
```

- `--audio`: a `.wav` file. Integer PCM 8, 16, 24, 32 bit, 1 to 8 channels, 8000 to 192000 Hz, at most 1 GiB and 7200 s (2 hours). Floating point and compressed WAV cannot be read. An extensible-format WAV (WAVE_FORMAT_EXTENSIBLE, common for 24 bit) is read only on Python 3.12 or newer; on 3.10 it gives `audio_format_unsupported` (3.11 not checked). Reading a 1 GiB file may take around 30 seconds (an estimate scaled up from 11.5 MB in 0.36 s; 1 GiB was not measured).
- `--script`: a UTF-8 `.txt` file (BOM allowed), at most 1 MiB.
- Both paths must be **absolute** (at most 240 characters, one part at most 100). A relative path, `..`, a network share (UNC), a link, a device name such as `CON` and the same file given twice are refused. A colon anywhere except right after the drive letter (`a.wav:x`, `C:a.wav`) and a network drive are refused too (`path_colon_rejected`, `remote_drive_rejected`). The paths of `duration` follow the same rules.

## Exit codes

| Code | Meaning | Output |
|---|---|---|
| 0 | At least one number was produced. **Not everything was measured**: check `measured`, `unmeasured` and `numbers.causes` | one JSON line |
| 2 | The input was refused (nothing measured, nothing written) | one line `{"cause": …, "command": "pace", "error": "input_rejected", "schema": 1, "tool": "av_check"}` on **screen (stdout)**. The typed path or content is not repeated |
| 3 | The input was accepted but **nothing could be measured** | one JSON line (`measured` is an empty list) |

- **Nothing follows a cut-off answer.** If the answer is stopped while it is sent (the reader closed, Ctrl+C), the exit code is 2 and no refusal line or error text is added after what already went out. Do not take what you received as whole: look at the exit code first.
- **Code 3 exists only in `av_check`.** `render_gate` uses 0, 1 and 2.
- On exit 2 `render_gate` prints nothing on screen, but `av_check` prints the JSON line above. They differ.

### Refusal causes (`cause`, 26)

`usage`, `path_not_absolute`, `path_too_long`, `path_chars`, `unc_rejected`, `dotdot`, `device_name`, `extension_not_allowed`, `link_rejected`, `missing_file`, `not_regular_file`, `over_size_limit`, `format_not_recognized`, `changed_while_reading`, `inputs_same_file`, `read_failed`, `interrupted`, `internal`, `path_colon_rejected`, `remote_drive_rejected`, `ffmpeg_name_rejected`, `ffmpeg_path_in_work_area`, `image_unreadable`, `image_too_many_pixels`, `image_multi_frame`, `image_library_missing`

The first 18 names are unchanged. The next 4 are closed codes that came with `duration` (see the `duration` section below), and the last 4 (`image_…`) came with `compare` (see the `compare` section below).

## Top-level output fields

| Field | Meaning |
|---|---|
| `schema` | `1` |
| `tool` | `av_check` |
| `command` | `pace` (`duration` for `duration`, `sheet` for `sheet`, `compare` for `compare`, sections below) |
| `human_review_required` | always `true` |
| `inputs` | input list `{id, role (audio/script), name, bytes}` (other commands: see their sections) |
| `measured` | items measured (`pace.audio_seconds`, `pace.syllables`, `pace.pauses`, `pace.rate`) |
| `unmeasured` | items not measured (same names) |
| `numbers` | `pace`, `causes`, `thresholds` |
| `unseen_report` | what was not seen (below) |
| `limits` | limit codes (below) |

## `numbers.pace` fields

A value that could not be measured is `null` (the pause list is an empty list); the reason is in `numbers.causes`.

| Field | Type | Meaning |
|---|---|---|
| `script_syllables` | integer | Hangul syllables in the script (brackets included) |
| `script_bracket_syllables` | integer | Of these, syllables inside closed brackets |
| `script_uncounted_chars` | object | Uncounted characters: digits, latin, jamo, other (Chinese characters, symbols) |
| `script_uncounted_ratio` | number | Uncounted ÷ all characters (3 decimals) |
| `audio_seconds` | number/null | Sound length in seconds |
| `audio_sample_rate` | integer/null | Samples per second (Hz) |
| `audio_channels` | integer/null | Channel count |
| `window_frames` | integer/null | Frames in one 20 ms window (320 at 16 kHz) |
| `sound_window_seconds` | number/null | Seconds from the first to the last sound |
| `pauses` | list | Pauses found {start_seconds, seconds}, at most 200 |
| `pause_count` | integer/null | Number of pauses |
| `pause_seconds_total` | number/null | Total pause length in seconds |
| `pauses_truncated` | boolean | true when the list was cut at 200 |
| `silence_level_dbfs` | number/null | Level taken as a pause (dBFS, estimated) |
| `level_range_db` | number/null | Difference between loud and quiet (dB) |
| `syllables_per_second_with_pauses` | number/null | Syllables per second with pauses (first to last sound) |
| `syllables_per_second_without_pauses` | number/null | Syllables per second without pauses |
| `syllables_per_second_whole_file` | number/null | Syllables per second over the whole file |
| `syllables_per_second_with_pauses_excl_brackets` | number/null | Same, without the bracket text |
| `syllables_per_second_without_pauses_excl_brackets` | number/null | Same, without the bracket text |
| `syllables_per_second_whole_file_excl_brackets` | number/null | Same, without the bracket text |

## Thresholds (`numbers.thresholds`): all are **start values (estimates)**

They are not pass lines. They are printed again in the output.

| Name | Value | Meaning |
|---|---|---|
| `window_nominal_ms` | 20 | Analysis window (ms) |
| `silent_p95_dbfs` | -60 | Taken as almost silent (dBFS) |
| `quiet_percentile` | 0.01 | Quiet-side percentile |
| `min_level_range_db` | 15 | Below this difference no pause is looked for (dB) |
| `silence_below_loud_db` | 30 | Pause candidate this far below the loud part (dB) |
| `silence_floor_dbfs` | -55 | Lower limit of the pause level (dBFS) |
| `blip_windows` | 3 | Sounds up to this many windows do not break a pause |
| `min_pause_windows / min_pause_seconds` | 13 / 0.26 | Minimum pause (windows / seconds) |
| `min_windows` | 25 | Shorter sound (0.5 s) gets no pause search |
| `plausible_rate_min / plausible_rate_max` | 1.0 / 12.0 | Outside this the script and sound are taken as not matching (syll./s) |
| `uncounted_warn_ratio` | 0.05 | Warn when uncounted exceeds this ratio |

## Causes (`numbers.causes`) and limits (`limits`)

| Cause | Meaning |
|---|---|
| `audio_format_unsupported` | The sound could not be read (not a WAV, compressed, floating point, ...) |
| `audio_silent` | Almost silent |
| `audio_too_short` | Sound shorter than 0.5 s (no pause search) |
| `no_clear_pauses` | Loud/quiet difference under 15 dB, no pause found |
| `script_encoding_unknown` | Script cannot be read as UTF-8 |
| `script_no_countable` | No countable Hangul in the script |
| `script_audio_mismatch` | Pace outside 1 to 12 syllables/s, taken as not matching (three pace values null) |

| Limit | Meaning |
|---|---|
| `no_speech_recognition` | No speech recognition |
| `pace_estimated_from_script_text` | Pace is estimated from the script text |
| `pause_levels_estimated` | Pause level is estimated inside the sound |
| `pause_minimum_is_0_26_seconds` | Pauses shorter than 0.26 s are not found |
| `thresholds_are_start_values` | Thresholds are start values (estimates), not pass lines |
| `script_has_uncounted_text` | Uncounted text above 5% |
| `script_brackets_unbalanced` | Brackets do not match, values without brackets are null |

- Pauses are found from **0.26 seconds** only (13 windows of 20 ms).
- The bracket list is closed: **7 pairs** `() [] （） ［］ 【】 「」 『』`, nesting allowed. `{ }` and `< >` are not brackets.
- Digits, Latin letters, lone jamo (ㅋㅋ), Chinese characters and symbols are not counted; only their number is in `script_uncounted_chars`.

## `unseen_report` (what was not seen)

`{schema: 1, unseen_total, unreviewed_total: null, contradictions_total: 0, coverage, unseen_items}`. Its `schema` is a **separate number** from the `schema` of the whole output; both are 1 now. `coverage` is `incomplete` or `scope_unknown`; `complete` never appears. When the sound was measured it appears as two items, `measured_only` and `audio_not_heard` (not heard); when it could not be measured, as one `audio_not_heard` item (`how` is `not_checked`). A script that could not be counted adds `unknown_value` (`what` is `text`). When the script and the sound do not match (`script_audio_mismatch`), an audio item `unknown_value` (`how` is `measured_only`) is added; when the sound is almost silent or shorter than 0.5 s (`audio_silent`, `audio_too_short`), `how` of the `audio_not_heard` item is `not_checked`. An item is `{id, what (audio/text), reason, how}`.

Reserved codes (not printed in PR-A): `tool_unavailable`, `video_not_played`, `frames_not_sampled`, `reference_not_opened`. These four are only in the closed list of 7 this tool may use and `pace` does not print them (`duration` prints `tool_unavailable` and `video_not_played` of them, and `sheet` and `compare` print `tool_unavailable`, `video_not_played` and `frames_not_sampled`; see the `duration`, `sheet` and `compare` sections below). This tool does not watch or review video, and having these codes does not mean a video was reviewed (they only mark what was not seen).

## `duration` (length check, since v0.8.0)

A command that only gives the **length (seconds)** of a video or sound file and **whether it has a video stream and a sound stream**. It reads the values written in the file header by asking the ffmpeg program that the user names. It writes no file (writes: 0) and does not play, watch or listen to the video. **It does not mean the video was watched**, and the caller must not say that a video review was done on the strength of this output.

```powershell
python scripts/av_check.py duration --input "C:\work\clip.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
```

- `--input`: one `.mp4` `.m4v` `.m4a` `.mov` `.mkv` `.webm` `.avi` `.wav` `.mp3` `.aac` or `.flac` file. If the first bytes do not fit the kind that the extension means (a list file that is only named `.mp4`), it is refused with `format_not_recognized` before ffmpeg is called. At most 100 GiB (this program reads only the start of the file).
- `--ffmpeg`: the absolute path of ffmpeg (else the environment variable `RENDERBOSS_FFMPEG`). With neither, the exit code is 3 and the cause is `ffmpeg_not_given`. The file name must be `ffmpeg.exe` (`ffmpeg` on other systems), there must be no link on the way, and it must not stand in the current working folder or the folder of the input file (folders are compared name by name, so folder `b` is not inside folder `bc`; when the working folder is a drive root, only an ffmpeg right in the root is refused).
- ffmpeg is a **separate program that is not in this repository and that the user installs** (it may be a GPL build; see `THIRD_PARTY_NOTICES.en.md`). The user trusts and runs it, and the tool runs the path it is given.
- It runs with no shell and a fixed argument list. Only the `file` way of reading is allowed (`-protocol_whitelist file`), the checked kind is fixed with `-f`, and a MOV-family file may not use external references that point to other files. Before asking for the length it asks `-version` once to see that the name fits (this only prevents typos; a program that lies passes). So on the normal path ffmpeg is run twice (one `-version`, one length query). The length query must end within 60 seconds, and it is ended when its stdout (standard output) passes 64 MiB. The `-version` check has its own limits of 10 seconds and 64 KiB of output. Only a small set of environment variables is handed to ffmpeg.
- A `Duration:` line of the header is used as the length only when it comes after the `Input #0` line and **exactly one** line has the exact shape. Text written in a title or a comment is never read as the length.

**The path checks are not a security control.** The checks that refuse a colon, a link, a network drive or an ffmpeg inside the working folder **only reduce mistakes and planted files**; they do not stop a harmful ffmpeg. **A short race window remains** between checking a path and opening the file, in which the file can be swapped. It is not claimed to be fully blocked.

### Exit codes

The same as `pace`. 0: the length was measured (`measured` has `duration.seconds` and `duration.streams`). A file with neither a video nor a sound stream still gives 0 when its length was read. 2: the input was refused (one line `{"cause": …, "command": "duration", "error": "input_rejected", …}`; it has no `limits`). 3: the input was accepted but the length could not be measured (`measured` is an empty list, the reason is in `numbers.causes`).

### Output

`schema`, `tool`, `human_review_required` and `unseen_report` mean the same as above; the other fields are the following. The JSON of a refused input (exit 2) has no `limits`.

| Field | Meaning |
|---|---|
| `command` | `duration` |
| `inputs` | `[{id: 1, role: media, name, bytes}]` (file name only, no folder path) |
| `measured` / `unmeasured` | of `duration.seconds` and `duration.streams`, what was measured / what was not |
| `numbers.duration` | `seconds` (length, a number with 2 decimals, `null` if not measured), `has_video_stream` and `has_audio_stream` (true or false, `null` if not measured) |
| `numbers.causes` | one closed code when it could not be measured. When the length was read but there is neither a video nor a sound stream, it is `video_no_stream` with exit 0 |
| `limits` | only in the normal output (exit 0 or 3): `duration_from_file_header`, `ffmpeg_is_trusted_by_the_user`, `nothing_was_played` (not in the JSON of a refused input) |

`numbers` has no `pace` and no `thresholds`.

### New closed codes

Four refusal causes (exit 2): `path_colon_rejected` (a colon anywhere except right after the drive letter; the two paths of `pace` get the same check), `remote_drive_rejected` (a network drive), `ffmpeg_name_rejected` (the file is not named ffmpeg), `ffmpeg_path_in_work_area` (ffmpeg stands in the working folder or in the folder of the input file).

Six `numbers.causes` causes (only one of them appears; the first five give exit 3, `video_no_stream` gives exit 0):

| Cause | Meaning |
|---|---|
| `ffmpeg_not_given` | no ffmpeg path was given |
| `ffmpeg_not_runnable` | ffmpeg could not be run, `-version` did not say ffmpeg, or the exit code was not 0 or 1 (when it is only asked for the length ffmpeg normally ends with 1, so 1 is allowed too) |
| `ffmpeg_timeout` | the length query did not end within the time limit (60 seconds) and was ended (a `-version` check that does not end within 10 seconds gives `ffmpeg_not_runnable`) |
| `ffmpeg_output_too_large` | the output passed the limit and it was ended |
| `duration_unknown` | the length could not be read from the header (no such line, `N/A`, several lines, or an odd value) |
| `video_no_stream` | the length was read but there is neither a video nor a sound stream. **The length counts as measured, so the exit code is 0**, and this code is written in `numbers.causes` (it is not an exit 3 cause). A file with only a sound stream does not get this code; it shows `has_video_stream: false` |

### What `duration` did not see (`unseen_report`)

`unreviewed_total` is `null`, `coverage` is `incomplete` and `complete` never appears. When the length was measured there are two items: one is `measured_only`, the other is `video_not_played` when there is a video stream, `audio_not_heard` when there is only a sound stream, or `unknown_value` when there is neither (`what` is `video`, `audio` or `other`, `how` is `measured_only`). When the length could not be measured there is one item and no `measured_only`, with `what` `video` and `how` `not_checked`; its `reason` is `tool_unavailable` when ffmpeg was missing or could not be run (`ffmpeg_not_given`, `ffmpeg_not_runnable`) and `video_not_played` otherwise. `pace` never prints `tool_unavailable` or `video_not_played`.

## `sheet` (sample sheet, since v0.9.0)

It **picks a few sample pictures** out of a video and prints scene change candidates and per-picture brightness numbers as one JSON object. With `--picture`, one PNG that collects the tiles comes inside the JSON as base64 text. **The picture and the numbers are not a verdict and do not mean the video was watched.** The tool cannot play or watch the video. Sound is not handled.

```powershell
python scripts/av_check.py sheet --input "C:\work\clip.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe" --every 10 --max-tiles 24 --scene-threshold 28 > C:\work\sheet.json
python scripts/av_check.py sheet --input "C:\work\clip.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe" --picture > C:\work\sheet_pic.json
```

Taking the picture out into a file (code the receiving side writes):

```python
import base64, json
d = json.load(open(r"C:\work\sheet_pic.json", encoding="utf-8"))
pic = d["numbers"]["sheet"]["picture"]          # None without --picture or when the picture was dropped
if pic:
    open(r"C:\work\sheet.png", "wb").write(base64.b64decode(pic["base64"]))
```

### Arguments

| Argument | Meaning |
|---|---|
| `--input` | Required. The video or sound file to read. Kinds and absolute path rules are the same as for `duration`. |
| `--ffmpeg` | Absolute path of ffmpeg (the environment variable `RENDERBOSS_FFMPEG` also works). Without it: exit 3 `ffmpeg_not_given`. |
| `--every` | Gap of the even samples in seconds, integer 1 to 3600, default 10. |
| `--max-tiles` | Most tiles, integer 1 to 48, default 24. |
| `--scene-threshold` | Scene change line (mean brightness difference), integer 1 to 255, default 28. A start value (estimate). |
| `--picture` | Also take the PNG that collects the tiles. |

Abbreviated options are not accepted, and user text never reaches the ffmpeg arguments (only closed fixed arguments are used).

### Writes 0 and checking that it is complete

- The tool **writes no file** (no `__pycache__`, no temporary file). The only output is the JSON written to stdout **once, after it is fully built**. So **if the JSON reads to the end it is complete**; if it was cut or does not read, do not use it.
- Saving with `> file` is **written by the caller**, not by the tool. Do not print the big JSON (up to 4.25 MiB with a picture) into a chat; take it into a file.
- Output size limits: numbers only 256 KiB, with `--picture` 4.25 MiB (4 MiB + 256 KiB). A normal output over the limit is refused (exit 2, internal error).

### What is measured (ffmpeg calls)

All use closed fixed arguments. Three kinds of calls read the input (the `-version` check before them does not read the input and has limits of 10 seconds and 64 KiB. It has no check before and after, but the 240-second deadline starts before it, so its elapsed time counts in the 240 seconds below):

1. **Length query**, once (same as `duration`).
2. **Scene analysis**, once: reads 4 frames per second (`fps=4:start_time=0`) shrunk to 64×36 grey pictures. Only the first 30 minutes (`-t 1800`) are read, and its output is at most 24 MiB.
3. **One call per tile**: jumps to that time (`-ss`), shrinks one frame to 192×108 (aspect kept, the rest black, set to square pixels) and reads it in colour (rgb24).

The **scene analysis and the tile pictures** read only the **first real video stream** (`-map 0:V:0`). An attached picture such as cover art is not taken as video. The **length query** has no such stream choice and reads the summary of the whole input. One file clock is used: `start_time=0` pins the first frame to 0 seconds, and `-ss` of the tile calls is on the same clock.

### Scene change candidates

- The comparison is with the **reference picture**: first the first frame, and when a candidate appears, that candidate becomes the new reference. **It is not the previous frame.**
- If the mean brightness difference (0 to 255) from the reference is at least `scene_threshold` and the picture is more than 1 second (`scene_min_gap_seconds`) after the previous candidate, it is a candidate. A sudden and a slow change follow the same rule.
- `scene_largest_diff` is the largest difference found in the analysed part.

### Choosing tiles

- One tile every `--every` seconds from 0 (the last one up to length − 0.1 s), plus the candidates. An even tile within 0.5 seconds of a candidate is dropped.
- A candidate beyond the length of the video (last time = length − 0.1 s) is left out of the tiles.
- Past `--max-tiles`, candidates with the largest difference stay first, but half of the room is kept for even tiles. If fewer than wanted could be taken, the limit `tiles_capped` is added.
- `requested_seconds` of a tile is the **requested time**; the real picture is the nearest frame right after it.

### Output

`command` is `sheet`. The numbers are in `numbers.sheet`.

| Field | Meaning |
|---|---|
| `duration_seconds` | Length in seconds; `null` if it could not be read. |
| `partial` | `true` when time ended in the length query, the scene analysis or the tile pictures, when the scene analysis output passed its limit and stopped, or when not all planned tiles could be tried. A tile whose picking alone failed (no picture) does not make it `partial`. |
| `frames_analyzed` / `frames_expected` | Small pictures read / expected from the length. When far apart (more than `max(8, 10%)`) the limit `frame_count_mismatch` is added. |
| `analyzed_seconds` | Length covered by the scene analysis (seconds). |
| `scene_threshold` | The line used. |
| `scene_candidates` | Number of scene change candidates. |
| `scene_largest_diff` | The largest difference. |
| `tiles_wanted` / `tiles_total` | Tiles wanted / tile entries tried (the length of `tiles`). It includes entries whose picking failed and that have no picture (`has_picture` is `false`), so count the tiles that have a picture as the entries with `has_picture` `true`. Tiles not tried because time ended are not in it. |
| `dark_tile_count` | Tiles with mean brightness under 16. |
| `uniform_tile_count` | Tiles with brightness spread under 4. |
| `tiles` | List of tiles. Each: `index`, `requested_seconds`, `kind` (`interval` even or `scene` candidate), `scene_diff`, `has_picture`, `mean_luma`, `luma_stddev` (0 to 255). |
| `picture` | `null` without `--picture` or when dropped. Otherwise `{format: "png", width, height, png_bytes, base64}`. |

`numbers.thresholds` prints the 11 values used again: `sample_every_seconds`, `max_tiles`, `scene_threshold`, `scene_min_gap_seconds` (1), `scene_frames_per_second` (4), `scene_frame_pixels` ([64, 36]), `scene_analysis_seconds` (1800), `tile_pixels` ([192, 108]), `dark_below_luma` (16), `uniform_below_stddev` (4), `deadline_seconds` (240). All are start values (estimates), not pass lines.

### The picture

- 6 tiles per row. A tile is 192×108 pixels with a 14-pixel band **below** it where the requested time (minutes:seconds) is drawn as bars. The band of a scene candidate tile is blue. The PNG is built with the standard library.
- The PNG must be at most 3 MiB and the JSON with `--picture` at most 4.25 MiB. When exceeded, **only the picture** is dropped (`picture_too_big`), the numbers stay and the exit code is 0; `sheet.picture` is then in `unmeasured`.
- Colours can depend on the ffmpeg build in use.

### Time limits

240 seconds (`deadline_seconds`) is the deadline shared by the **ffmpeg calls that read the input** (length query, scene analysis, one call per tile) and the `-version` check; one ffmpeg call gets the smaller of the time left and 60 seconds. The `-version` check (it does not read the input; limits 10 seconds and 64 KiB) is not subject to the checks before and after, but the deadline starts before it, so its elapsed time counts in the 240 seconds. When time is up, a partly measured result (`partial: true`, cause `ffmpeg_timeout`) comes. **When time ends in the length query** it is also `partial: true` with cause `ffmpeg_timeout`, and with no tile the exit code is 3. With no tile that has a picture, the exit code is 3 in every case.

### Whether the file changes while it is read

- **Before and after every** ffmpeg call that reads the input, the input is checked again (no link, junction or network on the path, a plain file, the same drive, size and modification time unchanged). The `-version` check does not read the input, so it has no such check. If anything differs, the **whole run is refused** (`changed_while_reading`, exit 2). There is no partial sheet.
- **Not prevented:** a change between two checks that leaves no trace, and the gap between our check and ffmpeg opening the file. Do not change the file while it is read.

### Exit codes and causes

- 0: at least one tile has a picture (`has_picture` is `true`). **Not everything was measured** (see `measured` and `unmeasured`).
- 2: the input was refused. A fixed one-line JSON (`{"schema", "tool", "command": "sheet", "error": "input_rejected", "cause"}`); the list of refusal causes is the same as in the `Exit codes` section above.
- 3: the input was accepted but no tile has a picture (tile entries may exist; if none has a picture the code is 3). Closed codes in `numbers.causes`: `ffmpeg_not_given`, `ffmpeg_not_runnable`, `ffmpeg_timeout`, `ffmpeg_output_too_large`, `duration_unknown`, `video_no_stream`, `no_frame_decoded` (no frame could be read). Even with `--picture`, on 3 `sheet.picture` is in `unmeasured`.
- Items of `measured`/`unmeasured`: `sheet.duration`, `sheet.scene_changes`, `sheet.tiles`, and `sheet.picture` when `--picture` was given.

### Limits (`limits`)

Always present, 15: `ffmpeg_is_trusted_by_the_user`, `nothing_was_played`, `picture_not_looked_at` (nobody looked at the picture), `samples_not_all_frames`, `thresholds_are_start_values`, `tile_time_is_requested_time`, `scene_diff_measured_on_small_grey_frames`, `colors_depend_on_ffmpeg_build`, `pixel_aspect_set_to_square`, `compression_noise_floor`, `dark_scenes_may_be_missed`, `dissolve_may_split_or_merge`, `small_region_change_may_be_missed`, `fast_camera_may_false_trigger`, `letterbox_raises_diff`.
Conditional: `frame_bytes_trimmed`, `frame_count_mismatch`, `tiles_capped`, `scene_analysis_first_30_minutes`.
A limit of this document (separate from the code list above): the tool was tried only with one kind of FFmpeg build (7.1). Results with other builds (colours, frame counts and so on) are unverified.

### What was not seen (`unseen_report`)

For a video file the 3 items are all `what: video`: `measured_only`, `video_not_played`, `frames_not_sampled`. With no tile picture at all, `frames_not_sampled` is `not_checked`. Without ffmpeg it is `tool_unavailable` (`not_checked`), and for a sound file the sound items come. `unreviewed_total` is `null`, `contradictions_total` is 0, `coverage` is `incomplete` and `human_review_required` is `true`. **A picture being in the JSON does not mean anyone looked at it.**

### Values from a real run (synthetic video, not a real video)

A synthetic 18-second solid-colour video made with ffmpeg 7.1 (320×180, 25 frames per second: red 6 s, blue 6 s, dark grey 6 s), run with `--every 5`, gave exit 0, length 18.0 s, 72 small pictures read (as expected), 1 candidate (6.0 s, difference 47.0) and 5 tiles (0 and 5 s even, 6 s candidate, 10 and 15 s even). Mean brightness was 75.0, 75.0, 28.0, 28.0 and 30.0 and all brightness spreads were 0.0, so `uniform_tile_count` is 5. With `--picture` a 972×126 PNG (1,546 bytes) came out and was decoded and checked. Without an ffmpeg path the exit code was 3 (`ffmpeg_not_given`). **It is a solid-colour synthetic video, so this does not mean the same holds on a real architectural video (unverified).**

## `compare` (start and end comparison, since v0.9.0)

It gives **only numbers** for how far the pictures taken from the start and end of a video are from two reference pictures. **There is no verdict, it does not say whether pictures are alike, and it does not choose a closest picture.** It does not mean the video was watched. It writes no file and gives out no picture; the answer is one line of JSON (at most 256 KiB).

```powershell
python scripts/av_check.py compare --input "C:\work\clip.mp4" --first "C:\work\start.png" --last "C:\work\end.png" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
```

### Arguments

| Argument | Meaning |
|---|---|
| `--input` | Required. The video file. Kinds and absolute path rules are those of `duration`. |
| `--first`, `--last` | Required. Reference picture of the start and of the end. `.png` `.jpg` `.jpeg`, at most 50 MB (52,428,800 bytes) and 40 million pixels, a single frame. Path rules as for `--input`. |
| `--ffmpeg` | Else the `RENDERBOSS_FFMPEG` variable; with neither, exit 3 `ffmpeg_not_given`. An ffmpeg inside the video's folder, a reference folder or the current working folder is refused. |

Pillow (`requirements.txt`) is needed to read the references. They are checked **before** ffmpeg, so a bad picture is refused even when there is no ffmpeg.

### Sample times and how they are compared

- Start: 0, 0.5, 1, 1.5, 2 seconds. End: 5 pictures going back from `length − 0.2` in 0.5 second steps (the first end sample is at `length − 2.2`). These are all **asked** times; the time of the picture actually taken (`actual_seconds`) may differ. A time outside the file (below 0 or above `length − 0.1`) is left out, never moved (`sample_time_out_of_range`). In a short video the two sides may overlap.
- Every picture (sample and reference) is brought to 256×144 and then halved to 128×72 by 2×2 means.
- If the screen shape (rotation and pixel shape applied) differs from the reference shape by more than 2 percent, no difference is given for that picture (exactly 2 percent is compared).
- 240 seconds is the time given to ffmpeg (the `-version` check counts in them), and one ffmpeg call that reads the input gets at most 60 seconds. When time runs out, `partial: true` and the remaining samples are not asked. The input video is checked before and after every ffmpeg call that reads it; a change refuses the whole run (`changed_while_reading`).

### How references and rotation are read

- **PNG:** the check value of every chunk up to the end mark (`IEND`) is verified. A wrong value, or content in `IEND`, is refused as `image_unreadable`. Bytes appended after `IEND` are ignored.
- **JPEG:** a truncated file is refused (`image_unreadable`). **Damage inside the file may go unnoticed.**
- **Video rotation:** a rotation other than 0, 90 or 180 degrees counts only for the first video stream, the one that is compared (cover art excluded). If such a rotation is there and it cannot be told for sure which stream it belongs to, that sample is not compared (`video_rotation_unsupported`).

### Output

Top-level fields: `schema` `tool` `command` (`compare`) `human_review_required` `inputs` `measured` `unmeasured` `numbers` `unseen_report` `limits`. `inputs[].role` is `media`, `reference_first`, `reference_last`; the `measured`/`unmeasured` items are `compare.duration`, `compare.first`, `compare.last`.

`numbers.compare` holds `duration_seconds`, `partial`, `first`, `last`; `first` and `last` hold:

| Field | Meaning |
|---|---|
| `reference` | `{cause, display_aspect, mean_luma, luma_stddev}`: values of the reference itself. A picture that cannot be compared has its `cause` here. |
| `samples_wanted` | 5 |
| `samples[]` | `requested_seconds`, `actual_seconds`, `display_aspect`, `mean_abs_diff_rgb` (0 to 255, larger means further apart), `changed_area_ratio` (0 to 1, share of pixels whose mean channel difference is above 40), `worst_blocks` (the 3 blocks of a 16×9 grid that differ most, `{column, row, value}`), `mean_luma`, `luma_stddev`, `cause`. Values that were not measured are `null`. |
| `compared_count` | pictures that got a difference |
| `distinct_frame_count` | pictures with distinct actual times (within 0.002 s counts as one) |
| `dark_frame_count` / `uniform_frame_count` | pictures with brightness below 16 / brightness spread below 4 |
| `mean_abs_diff_rgb`, `changed_area_ratio` | `{min, mean, max}` over compared pictures, else `null` |

`numbers.thresholds` lists `sample_offsets_seconds`, `end_margin_seconds` (0.2), `changed_above` (40), `blocks` ([16, 9]), `decoded_pixels` ([256, 144]), `measured_pixels` ([128, 72]), `aspect_tolerance_percent` (2), `dark_below_luma` (16), `uniform_below_stddev` (4), `reference_max_bytes`, `reference_max_pixels`, `deadline_seconds` (240). All are start values (estimates), not a pass line.

### Exit codes and causes

- 0: at least one picture was compared (not everything was measured).
- 2: input refused. In addition to the existing refusal causes: `image_unreadable`, `image_too_many_pixels`, `image_multi_frame` (APNG, MPO), `image_library_missing` (no Pillow).
- 3: no picture was compared (also when the length was measured).

`numbers.causes`, `samples[].cause` and `reference.cause`:

| Code | Meaning |
|---|---|
| `ffmpeg_not_given` `ffmpeg_not_runnable` `ffmpeg_timeout` `ffmpeg_output_too_large` | no ffmpeg, could not run, time ran out, output too large |
| `video_no_stream` `duration_unknown` | no video stream, length unknown |
| `no_frame_decoded` `sample_unreadable` | no picture at that time, an answer that cannot be trusted |
| `video_rotation_unsupported` | the compared video stream is turned by other than 0, 90 or 180 degrees (also when the stream of the turn cannot be told) |
| `reference_aspect_mismatch` | screen shape differs by more than 2 percent |
| `reference_color_unsupported` | 16 bit, 1 to 4 bit, palette, CMYK, tRNS or see-through pixels |
| `reference_orientation_unsupported` | the picture carries a rotation note (EXIF) |
| `reference_pixel_aspect_unsupported` | unequal horizontal and vertical density |
| `sample_time_out_of_range` | a short video, some times were left out |

### Limits (`limits`)

Always these 13: `ffmpeg_is_trusted_by_the_user`, `nothing_was_played`, `picture_not_looked_at`, `samples_not_all_frames`, `thresholds_are_start_values`, `colors_depend_on_ffmpeg_build`, `compression_noise_floor`, `shrink_methods_differ`, `letterbox_raises_diff`, `color_profile_not_applied`, `mirroring_not_checked`, `container_crop_not_checked`, `end_times_follow_the_file_length`.
Conditional: `sample_aspect_unspecified_assumed_square` (the video does not say its pixel shape; square is assumed), `actual_time_differs_from_requested` (actual time differs by more than 0.05 s).
Limit of this document: tested with one ffmpeg build only (7.1). Other builds (a differently worded answer shows as `sample_unreadable`) and macOS and Linux have not been measured. Mirroring and container cropping information are not checked.

### What was not seen (`unseen_report`)

For a video: 3 `video` items (`measured_only`, `video_not_played`, `frames_not_sampled`) plus 1 `image` item per reference, `measured_only` when that side was compared and `unknown_value` (`not_checked`) when not. If no sample could be read, `frames_not_sampled` is `not_checked`. If the length could not be read there is 1 `video` item (`not_checked`, `tool_unavailable` or `video_not_played`). `coverage` is `incomplete` and `human_review_required` is `true`.

### Values from a real run (synthetic video, not a real one)

An 18 second solid colour video made with ffmpeg 7.1 (6 seconds each of red, blue and dark grey, 320×180), with the pictures at 0 s and 17 s as references, gave exit 0, 5 pictures on each side, a mean colour difference of 0.33 at the start and 1.0 at the end, and a changed pixel share of 0.0. With the two references swapped the difference was 94.33 and the share 1.0. A 200×200 reference had a different shape, so 0 pictures were compared (exit 3, `reference_aspect_mismatch`); without ffmpeg the exit was 3 (`ffmpeg_not_given`). **These are values of a synthetic solid-colour video; real architectural video is unverified.**

## Real run examples

A synthetic tone (16 kHz, 8.5 s: sound 2.0 / pause 0.6 / sound 2.5 / pause 0.4 / sound 3.0) and a script of 57 syllables (5 inside brackets, 5 digits and 3 Latin letters). Not tried with a human voice (unverified).

### 1. Exit 0: everything measured

```json
{
  "command": "pace",
  "human_review_required": true,
  "inputs": [
    {
      "bytes": 272044,
      "id": 1,
      "name": "narration.wav",
      "role": "audio"
    },
    {
      "bytes": 207,
      "id": 2,
      "name": "script.txt",
      "role": "script"
    }
  ],
  "limits": [
    "no_speech_recognition",
    "pace_estimated_from_script_text",
    "pause_levels_estimated",
    "pause_minimum_is_0_26_seconds",
    "thresholds_are_start_values",
    "script_has_uncounted_text"
  ],
  "measured": [
    "pace.audio_seconds",
    "pace.syllables",
    "pace.pauses",
    "pace.rate"
  ],
  "numbers": {
    "causes": [],
    "pace": {
      "audio_channels": 1,
      "audio_sample_rate": 16000,
      "audio_seconds": 8.5,
      "level_range_db": 104.6,
      "pause_count": 2,
      "pause_seconds_total": 1.0,
      "pauses": [
        {
          "seconds": 0.6,
          "start_seconds": 2.0
        },
        {
          "seconds": 0.4,
          "start_seconds": 5.1
        }
      ],
      "pauses_truncated": false,
      "script_bracket_syllables": 5,
      "script_syllables": 57,
      "script_uncounted_chars": {
        "digits": 5,
        "jamo": 0,
        "latin": 3,
        "other": 0
      },
      "script_uncounted_ratio": 0.123,
      "silence_level_dbfs": -45.4,
      "sound_window_seconds": 8.5,
      "syllables_per_second_whole_file": 6.706,
      "syllables_per_second_whole_file_excl_brackets": 6.118,
      "syllables_per_second_with_pauses": 6.706,
      "syllables_per_second_with_pauses_excl_brackets": 6.118,
      "syllables_per_second_without_pauses": 7.6,
      "syllables_per_second_without_pauses_excl_brackets": 6.933,
      "window_frames": 320
    },
    "thresholds": {
      "blip_windows": 3,
      "min_level_range_db": 15.0,
      "min_pause_seconds": 0.26,
      "min_pause_windows": 13,
      "min_windows": 25,
      "plausible_rate_max": 12.0,
      "plausible_rate_min": 1.0,
      "quiet_percentile": 0.01,
      "silence_below_loud_db": 30.0,
      "silence_floor_dbfs": -55.0,
      "silent_p95_dbfs": -60.0,
      "uncounted_warn_ratio": 0.05,
      "window_nominal_ms": 20
    }
  },
  "schema": 1,
  "tool": "av_check",
  "unmeasured": [],
  "unseen_report": {
    "contradictions_total": 0,
    "coverage": "incomplete",
    "schema": 1,
    "unreviewed_total": null,
    "unseen_items": [
      {
        "how": "measured_only",
        "id": 1,
        "reason": "measured_only",
        "what": "audio"
      },
      {
        "how": "measured_only",
        "id": 1,
        "reason": "audio_not_heard",
        "what": "audio"
      }
    ],
    "unseen_total": 2
  }
}
```

### 2. Exit 2: relative path refused

```json
{"cause": "path_not_absolute", "command": "pace", "error": "input_rejected", "schema": 1, "tool": "av_check"}
```

### 3. Exit 3: unreadable sound + script without Hangul

A 24-byte file that only imitates a WAV header and the script `1234 ABC`.

```json
{
  "command": "pace",
  "human_review_required": true,
  "inputs": [
    {
      "bytes": 24,
      "id": 1,
      "name": "broken.wav",
      "role": "audio"
    },
    {
      "bytes": 9,
      "id": 2,
      "name": "nohangul.txt",
      "role": "script"
    }
  ],
  "limits": [
    "no_speech_recognition",
    "pace_estimated_from_script_text",
    "pause_levels_estimated",
    "pause_minimum_is_0_26_seconds",
    "thresholds_are_start_values",
    "script_has_uncounted_text"
  ],
  "measured": [],
  "numbers": {
    "causes": [
      "audio_format_unsupported",
      "script_no_countable"
    ],
    "pace": {
      "audio_channels": null,
      "audio_sample_rate": null,
      "audio_seconds": null,
      "level_range_db": null,
      "pause_count": null,
      "pause_seconds_total": null,
      "pauses": [],
      "pauses_truncated": false,
      "script_bracket_syllables": 0,
      "script_syllables": 0,
      "script_uncounted_chars": {
        "digits": 4,
        "jamo": 0,
        "latin": 3,
        "other": 0
      },
      "script_uncounted_ratio": 1.0,
      "silence_level_dbfs": null,
      "sound_window_seconds": null,
      "syllables_per_second_whole_file": null,
      "syllables_per_second_whole_file_excl_brackets": null,
      "syllables_per_second_with_pauses": null,
      "syllables_per_second_with_pauses_excl_brackets": null,
      "syllables_per_second_without_pauses": null,
      "syllables_per_second_without_pauses_excl_brackets": null,
      "window_frames": null
    },
    "thresholds": {
      "blip_windows": 3,
      "min_level_range_db": 15.0,
      "min_pause_seconds": 0.26,
      "min_pause_windows": 13,
      "min_windows": 25,
      "plausible_rate_max": 12.0,
      "plausible_rate_min": 1.0,
      "quiet_percentile": 0.01,
      "silence_below_loud_db": 30.0,
      "silence_floor_dbfs": -55.0,
      "silent_p95_dbfs": -60.0,
      "uncounted_warn_ratio": 0.05,
      "window_nominal_ms": 20
    }
  },
  "schema": 1,
  "tool": "av_check",
  "unmeasured": [
    "pace.audio_seconds",
    "pace.syllables",
    "pace.pauses",
    "pace.rate"
  ],
  "unseen_report": {
    "contradictions_total": 0,
    "coverage": "incomplete",
    "schema": 1,
    "unreviewed_total": null,
    "unseen_items": [
      {
        "how": "not_checked",
        "id": 1,
        "reason": "audio_not_heard",
        "what": "audio"
      },
      {
        "how": "not_checked",
        "id": 2,
        "reason": "unknown_value",
        "what": "text"
      }
    ],
    "unseen_total": 2
  }
}
```

## What the caller must do

1. Look at the exit code first. Even on 0, check `measured`, `unmeasured` and `numbers.causes`.
2. Do not read `null` as 0.
3. Do not make PASS, passed or approved from the numbers. Thresholds are start values (estimates) and a person listens to the sound.
4. When `unseen_report.unseen_total` is not 0, show those items to a person.
5. The picture of `sheet` is text (base64) inside the JSON. Use it only when the JSON reads to the end, and take a big JSON into a file instead of printing it into a chat. A picture being there does not mean anyone looked at it, and the video stays unconfirmed.
6. Do not turn the difference numbers of `compare` into "same scene", "scene changed" or a pass. A `compared_count` of 0 means nothing was compared.
7. If `schema` is 1, ignore unknown new fields. If `schema` is not 1, do not read it.
