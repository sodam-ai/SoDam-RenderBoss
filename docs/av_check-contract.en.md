# av_check connection contract (schema 1)

> This is an explanation for people. `tests/test_av_check.py` does not compare this file with the code automatically. Field names and values were checked in `scripts/av_check.py` and its tests. The sound examples are real runs on a synthetic tone (not a human voice).

## What this is

`av_check` (`scripts/av_check.py`) only **reads** a narration sound (WAV) and a script (a UTF-8 text file) and prints pace and pause numbers as one JSON line. It reports numbers only. The commands now are `pace` and `duration` (the length of a video or sound file; see the `duration` section below; since v0.8.0). It does not make videos; it only checks with numbers. The first sections below describe `pace`. This file is the promise for whoever reads that output, for **schema 1**.

- **No verdict.** It never says passed, failed, fast or slow, and it blocks nothing. `human_review_required` is always `true`.
- **No speech recognition.** Pace is `Hangul syllables in the script ÷ sound length in seconds`. If the script differs from what was read, the numbers are wrong too.
- It writes no file (not even `__pycache__`), uses no internet (the code has no network module), and `pace` calls no other program (only `duration` runs the one ffmpeg program that the user names). The output shows file **names** only, never folder paths.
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

- **Code 3 exists only in `av_check`.** `render_gate` uses 0, 1 and 2.
- On exit 2 `render_gate` prints nothing on screen, but `av_check` prints the JSON line above. They differ.

### Refusal causes (`cause`, 22)

`usage`, `path_not_absolute`, `path_too_long`, `path_chars`, `unc_rejected`, `dotdot`, `device_name`, `extension_not_allowed`, `link_rejected`, `missing_file`, `not_regular_file`, `over_size_limit`, `format_not_recognized`, `changed_while_reading`, `inputs_same_file`, `read_failed`, `interrupted`, `internal`, `path_colon_rejected`, `remote_drive_rejected`, `ffmpeg_name_rejected`, `ffmpeg_path_in_work_area`

The last 4 are closed codes that came with `duration` (see the `duration` section below). The first 18 names are unchanged.

## Top-level output fields

| Field | Meaning |
|---|---|
| `schema` | `1` |
| `tool` | `av_check` |
| `command` | `pace` (`duration` for `duration`, section below) |
| `human_review_required` | always `true` |
| `inputs` | input list `{id, role (audio/script), name, bytes}` |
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

Reserved codes (not printed in PR-A): `tool_unavailable`, `video_not_played`, `frames_not_sampled`, `reference_not_opened`. These four are only in the closed list of 7 this tool may use and `pace` does not print them (`duration` prints `tool_unavailable` and `video_not_played` of them; see the `duration` section below). This tool does not watch or review video, and having these codes does not mean a video was reviewed (they only mark what was not seen).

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
5. If `schema` is 1, ignore unknown new fields. If `schema` is not 1, do not read it.
