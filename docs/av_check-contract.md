# av_check 연결 계약 (schema 1)

> 이 문서는 사람이 읽는 설명입니다. `tests/test_av_check.py` 가 코드와 표를 자동 대조하지는 않습니다. 필드 이름과 값은 `scripts/av_check.py` 와 그 시험에서 확인했습니다(미확인 표시가 없는 것). 소리 예시는 합성 음(사람 목소리 아님)으로 낸 실제 실행 결과입니다.

## 이 문서는 무엇인가

`av_check`(`scripts/av_check.py`)는 나레이션 소리(WAV)와 대본(UTF-8 글 파일)을 **읽기만 하고** 속도·쉼 숫자를 JSON 한 줄로 출력하는 참고 도구입니다. 지금 명령은 `pace` 하나입니다. 영상을 만들지 않고 숫자로 점검만 합니다. 이 출력을 읽어 쓰는 쪽이 지킬 약속이 이 문서이며 **schema 1** 기준입니다.

- **판정을 내리지 않습니다.** 합격·불합격·빠름·느림을 말하지 않고 작업을 막지도 않습니다. 출력의 `human_review_required` 는 항상 `true` 입니다.
- **음성 인식이 없습니다.** 속도는 `대본의 한글 음절 수 ÷ 소리 길이(초)` 입니다. 대본이 실제 읽은 말과 다르면 숫자도 틀립니다.
- 파일을 쓰지 않고(`__pycache__` 포함), 인터넷을 쓰지 않고(코드에 네트워크 모듈 없음), 다른 프로그램을 부르지 않습니다. 출력에는 파일 **이름**만 나오고 폴더 경로는 나오지 않습니다.
- 호출하는 쪽은 이 출력으로 **PASS 를 만들어서는 안 됩니다.** 소리는 사람이 직접 들어야 합니다.

## 호출 방법

```powershell
python scripts/av_check.py pace --audio "C:\work\narration.wav" --script "C:\work\script.txt"
```

- `--audio`: `.wav` 파일. 정수 PCM 8·16·24·32비트, 채널 1~8, 8000~192000 Hz, 1 GiB 이하, 7200초(2시간) 이하. 부동소수점·압축 WAV 는 읽지 못합니다. 24비트 등에 쓰이는 확장형(WAVE_FORMAT_EXTENSIBLE) WAV 는 Python 3.12 이상에서만 읽히고 3.10 에서는 `audio_format_unsupported` 입니다(3.11 은 미확인). 1 GiB 파일을 읽는 데는 30초 안팎이 걸릴 수 있습니다(추정: 11.5 MB 를 0.36초에 읽은 값을 늘린 것, 1 GiB 는 재지 않음).
- `--script`: UTF-8 `.txt` 파일(BOM 허용), 1 MiB 이하.
- 두 경로는 **절대 경로**여야 합니다(240자 이하, 조각 하나 100자 이하). 상대 경로, `..`, 네트워크 공유(UNC), 링크, `CON` 같은 장치 이름, 같은 파일을 두 번 주는 것은 거절합니다.

## 종료 코드

| 코드 | 뜻 | 출력 |
|---|---|---|
| 0 | 숫자가 하나 이상 나왔다. **모두 잰 것은 아니다**: `measured`·`unmeasured`·`numbers.causes` 를 봐야 한다 | JSON 한 줄 |
| 2 | 입력을 거절했다(아무것도 재지 않았고 아무것도 쓰지 않았다) | `{"cause": …, "command": "pace", "error": "input_rejected", "schema": 1, "tool": "av_check"}` 한 줄이 **화면(stdout)** 에 나온다. 입력한 경로·내용은 되풀이하지 않는다 |
| 3 | 입력은 받았지만 **아무것도 재지 못했다** | JSON 한 줄(`measured` 가 빈 목록) |

- **3 은 `av_check` 에만 있는 코드**입니다. `render_gate` 는 0·1·2 를 씁니다.
- `render_gate` 의 exit 2 는 화면이 비어 있지만 `av_check` 의 exit 2 는 위 JSON 한 줄이 나옵니다. 다릅니다.

### 거절 원인(`cause`, 18가지)

`usage`, `path_not_absolute`, `path_too_long`, `path_chars`, `unc_rejected`, `dotdot`, `device_name`, `extension_not_allowed`, `link_rejected`, `missing_file`, `not_regular_file`, `over_size_limit`, `format_not_recognized`, `changed_while_reading`, `inputs_same_file`, `read_failed`, `interrupted`, `internal`

## 출력 최상위 필드

| 필드 | 뜻 |
|---|---|
| `schema` | `1` |
| `tool` | `av_check` |
| `command` | `pace` |
| `human_review_required` | 항상 `true` |
| `inputs` | 입력 목록 `{id, role(audio/script), name, bytes}` |
| `measured` | 잰 항목 목록(`pace.audio_seconds`, `pace.syllables`, `pace.pauses`, `pace.rate`) |
| `unmeasured` | 재지 못한 항목(같은 이름들) |
| `numbers` | `pace`, `causes`, `thresholds` |
| `unseen_report` | 못 본 것 목록(아래) |
| `limits` | 한계 코드 목록(아래) |

## `numbers.pace` 필드

재지 못한 값은 `null`(쉼 목록은 빈 목록)이고, 이유는 `numbers.causes` 에 나옵니다.

| 필드 | 종류 | 뜻 |
|---|---|---|
| `script_syllables` | 정수 | 대본의 한글 음절 수(괄호 안 포함) |
| `script_bracket_syllables` | 정수 | 그중 닫힌 괄호 안의 음절 수 |
| `script_uncounted_chars` | 객체 | 세지 않은 글자 수: digits, latin, jamo, other(한자·기호) |
| `script_uncounted_ratio` | 실수 | 세지 않은 글자 ÷ 전체 글자(소수 3자리) |
| `audio_seconds` | 실수/null | 소리 길이(초) |
| `audio_sample_rate` | 정수/null | 초당 표본 수(Hz) |
| `audio_channels` | 정수/null | 채널 수 |
| `window_frames` | 정수/null | 20 ms 창 하나의 프레임 수(16 kHz 면 320) |
| `sound_window_seconds` | 실수/null | 첫 소리부터 마지막 소리까지의 초 |
| `pauses` | 목록 | 찾은 쉼 {start_seconds, seconds}, 최대 200개 |
| `pause_count` | 정수/null | 쉼의 수 |
| `pause_seconds_total` | 실수/null | 쉼 길이의 합(초) |
| `pauses_truncated` | 참거짓 | 쉼이 200개를 넘어 목록을 잘랐으면 true |
| `silence_level_dbfs` | 실수/null | 쉼으로 본 소리 크기 기준(dBFS, 추정) |
| `level_range_db` | 실수/null | 큰 소리와 작은 소리의 차이(dB) |
| `syllables_per_second_with_pauses` | 실수/null | 쉼을 넣은 초당 음절 수(첫 소리~마지막 소리) |
| `syllables_per_second_without_pauses` | 실수/null | 쉼을 뺀 초당 음절 수 |
| `syllables_per_second_whole_file` | 실수/null | 파일 전체 길이로 나눈 초당 음절 수 |
| `syllables_per_second_with_pauses_excl_brackets` | 실수/null | 괄호 안 글자를 뺀 같은 값 |
| `syllables_per_second_without_pauses_excl_brackets` | 실수/null | 괄호 안 글자를 뺀 같은 값 |
| `syllables_per_second_whole_file_excl_brackets` | 실수/null | 괄호 안 글자를 뺀 같은 값 |

## 임계값(`numbers.thresholds`) — 모두 **시작값(추정)** 입니다

합격선이 아닙니다. 출력에 그대로 다시 나옵니다.

| 이름 | 값 | 뜻 |
|---|---|---|
| `window_nominal_ms` | 20 | 분석 창 길이(ms) |
| `silent_p95_dbfs` | -60 | 거의 무음으로 보는 기준(dBFS) |
| `quiet_percentile` | 0.01 | 작은 소리 쪽 기준 비율 |
| `min_level_range_db` | 15 | 이보다 차이가 작으면 쉼을 찾지 않음(dB) |
| `silence_below_loud_db` | 30 | 큰 소리보다 이만큼 작으면 쉼 후보(dB) |
| `silence_floor_dbfs` | -55 | 쉼 기준의 아래 한계(dBFS) |
| `blip_windows` | 3 | 이 창 수 이하의 짧은 소리는 쉼을 끊지 않음 |
| `min_pause_windows / min_pause_seconds` | 13 / 0.26 | 쉼의 최소 길이(창 수 / 초) |
| `min_windows` | 25 | 이보다 짧은 소리(0.5초)는 쉼을 찾지 않음 |
| `plausible_rate_min / plausible_rate_max` | 1.0 / 12.0 | 이 밖이면 대본과 소리가 안 맞는다고 봄(음절/초) |
| `uncounted_warn_ratio` | 0.05 | 세지 않은 글자가 이 비율을 넘으면 알림 |

## 원인(`numbers.causes`)과 한계(`limits`)

| 원인 | 뜻 |
|---|---|
| `audio_format_unsupported` | 소리를 읽지 못함(WAV 가 아니거나 압축·부동소수점 등) |
| `audio_silent` | 거의 무음 |
| `audio_too_short` | 소리가 0.5초보다 짧음(쉼을 찾지 않음) |
| `no_clear_pauses` | 큰 소리와 작은 소리 차이가 15 dB 미만이라 쉼을 찾지 못함 |
| `script_encoding_unknown` | 대본을 UTF-8 로 읽지 못함 |
| `script_no_countable` | 대본에 센 수 있는 한글이 없음 |
| `script_audio_mismatch` | 속도가 1~12 음절/초 밖이라 대본과 소리가 안 맞는다고 봄(속도 3개는 null) |

| 한계 | 뜻 |
|---|---|
| `no_speech_recognition` | 음성 인식을 하지 않음 |
| `pace_estimated_from_script_text` | 속도는 대본 글자 수에서 추정함 |
| `pause_levels_estimated` | 쉼 크기 기준은 소리 안에서 추정함 |
| `pause_minimum_is_0_26_seconds` | 0.26초보다 짧은 쉼은 찾지 못함 |
| `thresholds_are_start_values` | 임계값은 시작값(추정)이며 합격선이 아님 |
| `script_has_uncounted_text` | 세지 않은 글자가 5% 를 넘음 |
| `script_brackets_unbalanced` | 괄호 짝이 맞지 않아 괄호 뺀 값이 null |

- 쉼은 **0.26초 이상**만 찾습니다(20 ms 창 13개).
- 괄호 목록은 닫힌 **7쌍** `() [] （） ［］ 【】 「」 『』` 이고 겹쳐 써도 됩니다. `{ }`·`< >` 는 괄호로 보지 않습니다.
- 숫자·영문·홀자모(ㅋㅋ)·한자·기호는 세지 않고 개수만 `script_uncounted_chars` 에 적습니다.

## `unseen_report` (못 본 것)

`{schema: 1, unseen_total, unreviewed_total: null, contradictions_total: 0, coverage, unseen_items}` 입니다. 이 `schema` 는 출력 전체의 `schema` 와 **따로 센 번호**이고 지금 둘 다 1 입니다. `coverage` 는 `incomplete` 또는 `scope_unknown` 이고 `complete` 는 나오지 않습니다. 소리를 잰 경우 소리 항목이 `measured_only`(측정만 함)와 `audio_not_heard`(듣지 않음) 두 개 나오고, 소리를 못 잰 경우는 `audio_not_heard` 한 개(`how` 는 `not_checked`)입니다. 대본을 읽지 못하면 `unknown_value`(`what` 은 `text`)가 더해집니다. 대본과 소리가 안 맞으면(`script_audio_mismatch`) 소리 항목에 `unknown_value`(`how` 는 `measured_only`)가 더해지고, 소리가 거의 무음이거나 0.5초보다 짧으면(`audio_silent`·`audio_too_short`) `audio_not_heard` 항목의 `how` 는 `not_checked` 입니다. 항목 형식은 `{id, what(audio/text), reason, how}` 입니다.

예약된 코드(PR-A 에서는 안 나옴): `tool_unavailable`, `video_not_played`, `frames_not_sampled`, `reference_not_opened`. 이 네 코드는 이 도구가 허용하는 닫힌 목록(7개)에만 들어 있고 지금은 출력되지 않습니다. 이 도구는 영상을 보거나 검수하지 않으며, 이 코드가 있다고 영상 검수가 된 것이 아닙니다(못 본 것으로만 표시).

## 실제 실행 예

합성 음(16 kHz, 8.5초: 소리 2.0 / 쉼 0.6 / 소리 2.5 / 쉼 0.4 / 소리 3.0)과 57음절 대본(괄호 안 5음절, 숫자 5개·영문 3개)입니다. 사람 목소리로는 시험하지 않았습니다(미확인).

### ① exit 0 — 모두 잼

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

### ② exit 2 — 상대 경로 거절

```json
{"cause": "path_not_absolute", "command": "pace", "error": "input_rejected", "schema": 1, "tool": "av_check"}
```

### ③ exit 3 — 읽을 수 없는 소리 + 한글 없는 대본

WAV 머리글만 흉내 낸 24바이트 파일과 `1234 ABC` 대본입니다.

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

## 호출하는 쪽이 지킬 것

1. 종료 코드를 먼저 봅니다. 0 이어도 `measured`·`unmeasured`·`numbers.causes` 를 확인합니다.
2. `null` 을 0 으로 읽지 않습니다.
3. 숫자로 PASS·합격·통과를 만들지 않습니다. 임계값은 시작값(추정)이고 소리는 사람이 듣습니다.
4. `unseen_report.unseen_total` 이 0 이 아니면 그 항목을 사람에게 보여 줍니다.
5. 새 필드가 생겨도 `schema` 가 1 이면 모르는 필드는 무시합니다. `schema` 가 1 이 아니면 읽지 않습니다.
