# av_check 연결 계약 (schema 1)

> 이 문서는 사람이 읽는 설명입니다. `tests/test_av_check.py` 가 코드와 표를 자동 대조하지는 않습니다. 필드 이름과 값은 `scripts/av_check.py` 와 그 시험에서 확인했습니다(미확인 표시가 없는 것). 소리 예시는 합성 음(사람 목소리 아님)으로 낸 실제 실행 결과입니다.

## 이 문서는 무엇인가

`av_check`(`scripts/av_check.py`)는 나레이션 소리(WAV)와 대본(UTF-8 글 파일)을 **읽기만 하고** 속도·쉼 숫자를 JSON 한 줄로 출력하는 참고 도구입니다. 지금 명령은 `pace`, `duration`(영상·소리 파일의 길이, 아래 `duration` 절, v0.8.0 부터), `sheet`(영상 견본 시트, 아래 `sheet` 절, v0.9.0 부터), `compare`(처음·끝 비교, 아래 `compare` 절, v0.9.0 부터) 네 개입니다. 영상을 만들지 않고 숫자로 점검만 합니다. 아래 첫 절들은 `pace` 기준입니다. 이 출력을 읽어 쓰는 쪽이 지킬 약속이 이 문서이며 **schema 1** 기준입니다.

- **판정을 내리지 않습니다.** 합격·불합격·빠름·느림을 말하지 않고 작업을 막지도 않습니다. 출력의 `human_review_required` 는 항상 `true` 입니다.
- **음성 인식이 없습니다.** 속도는 `대본의 한글 음절 수 ÷ 소리 길이(초)` 입니다. 대본이 실제 읽은 말과 다르면 숫자도 틀립니다.
- 파일을 쓰지 않고(`__pycache__` 포함), 인터넷을 쓰지 않고(코드에 네트워크 모듈 없음), `pace` 는 다른 프로그램을 부르지 않습니다(`duration`·`sheet`·`compare` 는 사용자가 지정한 ffmpeg 를 실행합니다). 출력에는 파일 **이름**만 나오고 폴더 경로는 나오지 않습니다.
- 호출하는 쪽은 이 출력으로 **PASS 를 만들어서는 안 됩니다.** 소리는 사람이 직접 들어야 합니다.

## 호출 방법

```powershell
python scripts/av_check.py pace --audio "C:\work\narration.wav" --script "C:\work\script.txt"
```

- `--audio`: `.wav` 파일. 정수 PCM 8·16·24·32비트, 채널 1~8, 8000~192000 Hz, 1 GiB 이하, 7200초(2시간) 이하. 부동소수점·압축 WAV 는 읽지 못합니다. 24비트 등에 쓰이는 확장형(WAVE_FORMAT_EXTENSIBLE) WAV 는 Python 3.12 이상에서만 읽히고 3.10 에서는 `audio_format_unsupported` 입니다(3.11 은 미확인). 1 GiB 파일을 읽는 데는 30초 안팎이 걸릴 수 있습니다(추정: 11.5 MB 를 0.36초에 읽은 값을 늘린 것, 1 GiB 는 재지 않음).
- `--script`: UTF-8 `.txt` 파일(BOM 허용), 1 MiB 이하.
- 두 경로는 **절대 경로**여야 합니다(240자 이하, 조각 하나 100자 이하). 상대 경로, `..`, 네트워크 공유(UNC), 링크, `CON` 같은 장치 이름, 같은 파일을 두 번 주는 것은 거절합니다. 드라이브 문자 바로 뒤가 아닌 곳의 콜론(`a.wav:x`, `C:a.wav`)과 네트워크 드라이브도 거절합니다(`path_colon_rejected`, `remote_drive_rejected`). `duration` 의 경로도 같습니다.

## 종료 코드

| 코드 | 뜻 | 출력 |
|---|---|---|
| 0 | 숫자가 하나 이상 나왔다. **모두 잰 것은 아니다**: `measured`·`unmeasured`·`numbers.causes` 를 봐야 한다 | JSON 한 줄 |
| 2 | 입력을 거절했다(아무것도 재지 않았고 아무것도 쓰지 않았다) | `{"cause": …, "command": "pace", "error": "input_rejected", "schema": 1, "tool": "av_check"}` 한 줄이 **화면(stdout)** 에 나온다. 입력한 경로·내용은 되풀이하지 않는다 |
| 3 | 입력은 받았지만 **아무것도 재지 못했다** | JSON 한 줄(`measured` 가 빈 목록) |

- **끊긴 답 뒤에는 아무것도 덧붙지 않습니다.** 보내는 중에 끊기면(받는 쪽이 닫힘, Ctrl+C) 종료 2 이고, 이미 나간 글 뒤에 거절 줄이나 오류 설명이 붙지 않습니다. 받은 글이 온전하다고 여기지 말고 종료 코드를 먼저 보세요.
- **3 은 `av_check` 에만 있는 코드**입니다. `render_gate` 는 0·1·2 를 씁니다.
- `render_gate` 의 exit 2 는 화면이 비어 있지만 `av_check` 의 exit 2 는 위 JSON 한 줄이 나옵니다. 다릅니다.

### 거절 원인(`cause`, 26가지)

`usage`, `path_not_absolute`, `path_too_long`, `path_chars`, `unc_rejected`, `dotdot`, `device_name`, `extension_not_allowed`, `link_rejected`, `missing_file`, `not_regular_file`, `over_size_limit`, `format_not_recognized`, `changed_while_reading`, `inputs_same_file`, `read_failed`, `interrupted`, `internal`, `path_colon_rejected`, `remote_drive_rejected`, `ffmpeg_name_rejected`, `ffmpeg_path_in_work_area`, `image_unreadable`, `image_too_many_pixels`, `image_multi_frame`, `image_library_missing`

앞의 18가지 이름은 그대로입니다. 그 뒤 4가지는 `duration` 과 함께(아래 `duration` 절), 마지막 4가지(`image_…`)는 `compare` 와 함께(아래 `compare` 절) 생긴 닫힌 코드입니다.

## 출력 최상위 필드

| 필드 | 뜻 |
|---|---|
| `schema` | `1` |
| `tool` | `av_check` |
| `command` | `pace`(`duration` 이면 `duration`, `sheet` 이면 `sheet`, `compare` 이면 `compare`, 아래 절) |
| `human_review_required` | 항상 `true` |
| `inputs` | 입력 목록 `{id, role(audio/script), name, bytes}`(다른 명령의 role 은 아래 절) |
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

예약된 코드(PR-A 에서는 안 나옴): `tool_unavailable`, `video_not_played`, `frames_not_sampled`, `reference_not_opened`. 이 네 코드는 이 도구가 허용하는 닫힌 목록(7개)에만 들어 있고 `pace` 출력에는 나오지 않습니다(`duration` 은 이 중 `tool_unavailable`·`video_not_played` 를, `sheet`·`compare` 는 `tool_unavailable`·`video_not_played`·`frames_not_sampled` 를 냅니다. 아래 `duration`·`sheet`·`compare` 절). 이 도구는 영상을 보거나 검수하지 않으며, 이 코드가 있다고 영상 검수가 된 것이 아닙니다(못 본 것으로만 표시).

## `duration` (길이 확인, v0.8.0 부터)

영상·소리 파일의 **길이(초)** 와 **영상 줄기·소리 줄기(스트림)가 있는지**만 내는 명령입니다. 파일 머리글에 적힌 값을, 사용자가 지정한 ffmpeg 프로그램에게 물어서 읽습니다. 파일을 쓰지 않고(쓰기 0), 영상을 재생하거나 보거나 듣지 않습니다. **영상을 봤다는 뜻이 아니며**, 호출하는 쪽은 이 출력으로 영상 검수를 했다고 말해서는 안 됩니다.

```powershell
python scripts/av_check.py duration --input "C:\work\clip.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
```

- `--input`: `.mp4` `.m4v` `.m4a` `.mov` `.mkv` `.webm` `.avi` `.wav` `.mp3` `.aac` `.flac` 파일 하나. 확장자가 뜻하는 종류와 앞 바이트가 맞지 않으면(이름만 `.mp4` 인 목록 파일 등) ffmpeg 를 부르기 전에 `format_not_recognized` 로 거절합니다. 100 GiB 이하(이 프로그램은 파일의 앞부분만 읽습니다).
- `--ffmpeg`: ffmpeg 의 절대 경로(없으면 환경변수 `RENDERBOSS_FFMPEG`). 둘 다 없으면 종료 3 과 `ffmpeg_not_given` 입니다. 파일 이름은 `ffmpeg.exe`(다른 시스템에서는 `ffmpeg`)여야 하고, 링크가 없어야 하며, 현재 작업 폴더와 입력 파일이 있는 폴더 안에 있으면 안 됩니다(폴더 이름을 한 칸씩 비교하므로 `b` 폴더는 `bc` 폴더 안이 아닙니다. 드라이브 루트가 작업 폴더이면 루트 바로 아래의 ffmpeg 만 거절합니다).
- ffmpeg 는 **이 저장소에 들어 있지 않은, 사용자가 따로 설치하는 별도 프로그램**입니다(GPL 빌드일 수 있음, `THIRD_PARTY_NOTICES.md` 참고). 사용자가 믿고 실행하는 프로그램이며 도구는 받은 경로를 그대로 실행합니다.
- 실행은 셸 없이 고정된 인자 목록으로 합니다. 읽는 방식은 `file` 뿐이고(`-protocol_whitelist file`), 확인한 종류를 `-f` 로 고정하며, MOV 계열은 다른 파일을 가리키는 외부 참조를 쓰지 못하게 합니다. 길이를 묻기 전에 `-version` 으로 이름이 맞는지 한 번 봅니다(오타 방지일 뿐이며, 거짓말하는 프로그램은 통과합니다). 그래서 정상 경로에서 ffmpeg 는 두 번(`-version` 한 번, 길이 묻기 한 번) 실행됩니다. 길이 조회는 60초 안에 끝나야 하고 stdout(표준 출력)이 64 MiB 를 넘으면 끝냅니다. `-version` 확인은 따로 10초·출력 64 KiB 한도입니다. ffmpeg 에는 작은 환경변수 묶음만 넘깁니다.
- 머리글의 `Duration:` 줄은 `Input #0` 줄 뒤에 있고 모양이 정확히 같은 줄이 **하나뿐일 때만** 길이로 씁니다. 제목·주석에 적힌 글은 길이로 읽지 않습니다.

**경로 검사는 보안 통제가 아닙니다.** 콜론·링크·네트워크 드라이브·작업 폴더 안 ffmpeg 를 거절하는 검사는 **실수나 누가 심어 둔 파일을 줄이려는 것**이며, 해로운 ffmpeg 를 막아 주지 않습니다. 경로를 검사한 뒤 파일을 여는 사이에 파일이 바뀔 수 있는 **짧은 경쟁 구간이 남아 있습니다**. 완전히 막는다고 주장하지 않습니다.

### 종료 코드

`pace` 와 같습니다. 0: 길이를 쟀습니다(`measured` 에 `duration.seconds`·`duration.streams`). 영상·소리 줄기가 하나도 없어도 길이를 읽었으면 0 입니다. 2: 입력을 거절했습니다(`{"cause": …, "command": "duration", "error": "input_rejected", …}` 한 줄이며 `limits` 는 없습니다). 3: 입력은 받았지만 길이를 못 쟀습니다(`measured` 가 빈 목록, 이유는 `numbers.causes`).

### 출력

`schema`·`tool`·`human_review_required`·`unseen_report` 의 뜻은 위와 같고, 다른 필드는 이렇습니다. 입력 거절(종료 2) JSON 에는 `limits` 가 없습니다.

| 필드 | 뜻 |
|---|---|
| `command` | `duration` |
| `inputs` | `[{id: 1, role: media, name, bytes}]` (파일 이름만, 폴더 경로 없음) |
| `measured` / `unmeasured` | `duration.seconds`, `duration.streams` 둘 중 잰 것 / 못 잰 것 |
| `numbers.duration` | `seconds`(길이, 실수, 소수 2자리, 못 쟀으면 `null`), `has_video_stream`·`has_audio_stream`(참거짓, 못 쟀으면 `null`) |
| `numbers.causes` | 못 쟀을 때 닫힌 코드 하나. 길이는 읽었지만 영상·소리 줄기가 없을 때는 종료 0 이면서 `video_no_stream` 하나 |
| `limits` | 정상 출력(종료 0·3)에만 있음: `duration_from_file_header`, `ffmpeg_is_trusted_by_the_user`, `nothing_was_played` (입력 거절 JSON 에는 없음) |

`numbers` 에는 `pace` 와 `thresholds` 가 없습니다.

### 새 닫힌 코드

거절 원인 4가지(종료 2): `path_colon_rejected`(드라이브 문자 바로 뒤가 아닌 곳에 콜론이 있음. `pace` 의 두 경로에도 같은 검사), `remote_drive_rejected`(네트워크 드라이브), `ffmpeg_name_rejected`(ffmpeg 파일 이름이 아님), `ffmpeg_path_in_work_area`(ffmpeg 가 작업 폴더나 입력 파일 폴더 안에 있음).

`numbers.causes` 원인 6가지(하나만 나옴. 앞 5가지는 종료 3, `video_no_stream` 은 종료 0):

| 원인 | 뜻 |
|---|---|
| `ffmpeg_not_given` | ffmpeg 경로를 주지 않음 |
| `ffmpeg_not_runnable` | ffmpeg 를 실행하지 못함, `-version` 이 ffmpeg 가 아니라고 답함, 또는 종료 코드가 0·1 이 아님(길이만 묻고 끝날 때 ffmpeg 는 1 로 끝나는 것이 정상이라 1 도 허용) |
| `ffmpeg_timeout` | 길이 조회가 시간(60초) 안에 끝나지 않아 끝냄(`-version` 확인이 10초 안에 끝나지 않으면 `ffmpeg_not_runnable`) |
| `ffmpeg_output_too_large` | 출력이 한도를 넘어 끝냄 |
| `duration_unknown` | 머리글에서 길이를 읽지 못함(줄이 없거나 `N/A`, 여러 줄, 값이 이상함) |
| `video_no_stream` | 길이는 읽었지만 영상 줄기도 소리 줄기도 없음. **길이를 쟀으므로 종료 0** 이고 이 코드는 `numbers.causes` 에 적힙니다(종료 3 의 원인이 아닙니다). 소리 줄기만 있는 파일은 이 코드가 아니라 `has_video_stream: false` 로 나옵니다 |

### `duration` 의 못 본 것(`unseen_report`)

`unreviewed_total` 은 `null`, `coverage` 는 `incomplete` 이며 `complete` 는 나오지 않습니다. 길이를 쟀으면 항목 둘이 나옵니다. 하나는 `measured_only`(측정만 함), 다른 하나는 영상 줄기가 있으면 `video_not_played`(재생하지 않음), 없고 소리 줄기가 있으면 `audio_not_heard`(듣지 않음), 둘 다 없으면 `unknown_value`(알 수 없음)입니다(`what` 은 각각 `video`·`audio`·`other`, `how` 는 `measured_only`). 길이를 못 쟀으면 `measured_only` 없이 항목 하나뿐이며 `what` 은 `video`, `how` 는 `not_checked` 입니다. `reason` 은 ffmpeg 가 없거나 못 돌렸을 때(`ffmpeg_not_given`·`ffmpeg_not_runnable`) `tool_unavailable`(도구를 못 씀), 그 밖에는 `video_not_played` 입니다. `pace` 에서는 `tool_unavailable`·`video_not_played` 가 나오지 않습니다.

## `sheet` (견본 시트, v0.9.0 부터)

영상에서 **견본 사진 몇 장**을 뽑고 장면 바뀜 후보와 사진별 밝기 숫자를 JSON 한 덩어리로 냅니다. `--picture` 를 붙이면 견본을 한 장으로 모은 PNG 가 base64 글자로 JSON 안에 들어옵니다. **그림과 숫자는 판정이 아니며 영상을 봤다는 뜻이 아닙니다.** 이 도구는 영상을 재생하거나 보지 못합니다. 소리는 다루지 않습니다.

```powershell
python scripts/av_check.py sheet --input "C:\work\clip.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe" --every 10 --max-tiles 24 --scene-threshold 28 > C:\work\sheet.json
python scripts/av_check.py sheet --input "C:\work\clip.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe" --picture > C:\work\sheet_pic.json
```

그림을 파일로 꺼내는 예(받는 쪽이 쓰는 코드입니다):

```python
import base64, json
d = json.load(open(r"C:\work\sheet_pic.json", encoding="utf-8"))
pic = d["numbers"]["sheet"]["picture"]          # --picture 가 없거나 그림이 빠지면 None
if pic:
    open(r"C:\work\sheet.png", "wb").write(base64.b64decode(pic["base64"]))
```

### 인자

| 인자 | 뜻 |
|---|---|
| `--input` | 필수. 읽을 영상·소리 파일. 종류와 절대 경로 규칙은 `duration` 과 같습니다. |
| `--ffmpeg` | ffmpeg 의 절대 경로(환경변수 `RENDERBOSS_FFMPEG` 도 됨). 없으면 종료 3 `ffmpeg_not_given`. |
| `--every` | 고르게 뽑는 간격(초), 정수 1~3600, 기본 10. |
| `--max-tiles` | 견본 최대 장수, 정수 1~48, 기본 24. |
| `--scene-threshold` | 장면 바뀜 기준(평균 밝기 차), 정수 1~255, 기본 28. 시작값(추정)입니다. |
| `--picture` | 견본을 모은 PNG 도 받습니다. |

줄임말은 받지 않고, 사용자 글은 ffmpeg 인자에 들어가지 않습니다(닫힌 고정 인자만 씁니다).

### 쓰기 0과 완성 확인

- 도구는 **어떤 파일도 쓰지 않습니다**(`__pycache__`·임시 파일도 없음). 출력은 stdout 에 JSON 을 **다 만든 뒤 한 번에** 쓴 것뿐입니다. 그래서 **JSON 이 끝까지 읽히면 완성**이고, 끊겼거나 읽히지 않으면 쓰지 않습니다.
- `> 파일` 로 저장하는 것은 **부르는 쪽이 쓰는 것**이지 도구가 쓰는 것이 아닙니다. 큰 JSON(그림 포함 최대 4.25 MiB)을 대화창에 그대로 찍지 말고 파일로 받으세요.
- 출력 크기 한도: 숫자만 256 KiB, `--picture` 포함 4.25 MiB(4 MiB + 256 KiB). 한도를 넘는 일반 출력은 거부(종료 2, 내부 오류)입니다.

### 무엇을 재는가 (ffmpeg 호출)

모두 닫힌 고정 인자입니다. 입력을 읽는 호출은 세 가지입니다(그 앞의 `-version` 확인은 입력을 읽지 않으며 10초·64 KiB 한도입니다. 입력 전후 검사는 없지만, 240초 기한은 이 확인보다 먼저 시작하므로 그 경과 시간은 아래 240초에 들어갑니다):

1. **길이 조회** 한 번(`duration` 과 같음).
2. **장면 분석** 한 번: 초당 4장(`fps=4:start_time=0`)을 64×36 흑백 작은 그림으로 줄여 읽습니다. 앞 30분(`-t 1800`)까지만 읽고, 출력은 24 MiB 까지입니다.
3. **견본마다 한 번**: 그 시간으로 건너뛰어(`-ss`) 한 장을 192×108 으로 줄이고(비율 유지, 남는 곳은 검정, 정사각 화소로 맞춤) 색(rgb24)으로 읽습니다.

**장면 분석과 견본 뽑기** 두 가지는 **첫 진짜 영상 줄기**(`-map 0:V:0`)만 읽습니다. 파일에 붙은 표지 그림(첨부 그림)은 영상으로 보지 않습니다. **길이 조회**는 이 줄기 지정 없이 입력 전체의 요약을 읽습니다. 시간은 파일 시계 하나에 맞춥니다: `start_time=0` 으로 첫 장을 0초에 고정하고, 견본의 `-ss` 도 같은 시계입니다.

### 장면 바뀜 후보

- 비교 대상은 **기준 그림**입니다. 처음엔 첫 장이고, 후보가 생기면 그 후보가 새 기준이 됩니다. **바로 앞 장이 아닙니다.**
- 기준 그림과의 평균 밝기 차(0~255)가 `scene_threshold` 이상이고, 앞 후보에서 1초(`scene_min_gap_seconds`) 넘게 떨어져 있으면 후보입니다. 갑자기 바뀌든 서서히 바뀌든 같은 규칙입니다.
- `scene_largest_diff` 는 분석한 구간에서 나온 가장 큰 차이입니다.

### 견본 고르기

- 0초부터 `--every` 초마다 고르게 뽑습니다(마지막은 길이 − 0.1초까지). 후보도 더합니다. 후보 0.5초 안의 고른 견본은 뺍니다.
- 영상 길이(마지막 시간 = 길이 − 0.1초)를 넘는 후보는 견본에서 뺍니다.
- `--max-tiles` 를 넘으면 차이가 큰 후보부터 남기되 자리의 절반은 고른 견본에 남깁니다. 더 원했던 만큼 못 뽑으면 한계 `tiles_capped` 가 붙습니다.
- 견본의 `requested_seconds` 는 **요청한 시간**입니다. 실제 사진은 그 시간 바로 뒤의 가장 가까운 한 장입니다.

### 출력

`command` 는 `sheet` 입니다. 숫자는 `numbers.sheet` 에 있습니다.

| 필드 | 뜻 |
|---|---|
| `duration_seconds` | 길이(초). 못 읽으면 `null`. |
| `partial` | 길이 조회·장면 분석·견본 뽑기 중 시간이 끝났거나, 장면 분석 출력이 한도를 넘어 멈췄거나, 계획한 견본을 다 시도하지 못했으면 `true`. 견본 한 장의 뽑기만 실패한 것(그림 없음)은 `partial` 이 아닙니다. |
| `frames_analyzed` / `frames_expected` | 읽은 작은 그림 수 / 길이로 예상한 수. 예상과 크게 다르면(`max(8, 10%)` 초과) 한계 `frame_count_mismatch`. |
| `analyzed_seconds` | 장면 분석이 다룬 길이(초). |
| `scene_threshold` | 쓴 기준값. |
| `scene_candidates` | 장면 바뀜 후보 수. |
| `scene_largest_diff` | 가장 큰 차이. |
| `tiles_wanted` / `tiles_total` | 원한 견본 수 / 시도한 견본 항목 수(`tiles` 목록의 길이). 뽑기에 실패해 그림이 없는 항목(`has_picture` 가 `false`)도 들어 있으므로, 그림이 있는 견본 수는 `has_picture` 가 `true` 인 개수로 셉니다. 시간이 끝나 시도하지 못한 견본은 들어 있지 않습니다. |
| `dark_tile_count` | 평균 밝기 16 미만인 견본 수. |
| `uniform_tile_count` | 밝기 퍼짐 4 미만인 견본 수. |
| `tiles` | 견본 목록. 각 항목: `index`, `requested_seconds`, `kind`(`interval` 고른 것 또는 `scene` 후보), `scene_diff`, `has_picture`, `mean_luma`, `luma_stddev`(0~255). |
| `picture` | `--picture` 가 없거나 빠지면 `null`. 있으면 `{format: "png", width, height, png_bytes, base64}`. |

`numbers.thresholds` 에는 쓴 기준값 11개가 다시 적힙니다: `sample_every_seconds`, `max_tiles`, `scene_threshold`, `scene_min_gap_seconds`(1), `scene_frames_per_second`(4), `scene_frame_pixels`([64, 36]), `scene_analysis_seconds`(1800), `tile_pixels`([192, 108]), `dark_below_luma`(16), `uniform_below_stddev`(4), `deadline_seconds`(240). 모두 시작값(추정)이며 합격선이 아닙니다.

### 그림

- 한 줄에 6장. 견본은 192×108 점이고 **아래**에 14점 띠가 붙어 요청 시간(분:초)이 막대 모양으로 그려집니다. 장면 후보 견본의 띠는 파란색입니다. PNG 는 표준 라이브러리로 만듭니다.
- PNG 는 3 MiB 이하, `--picture` 포함 JSON 은 4.25 MiB 이하여야 합니다. 넘으면 **그림만** 빼고(`picture_too_big`) 숫자는 그대로 두며 종료 0 입니다. 이때 `sheet.picture` 는 `unmeasured` 에 들어갑니다.
- 색은 쓰는 ffmpeg 빌드에 따라 달라질 수 있습니다.

### 시간 한도

240초(`deadline_seconds`)는 **입력을 읽는 ffmpeg 호출들**(길이 조회·장면 분석·견본마다 한 번)과 `-version` 확인이 나눠 쓰는 기한이고, ffmpeg 한 번은 남은 시간과 60초 중 작은 쪽까지입니다. `-version` 확인(입력을 읽지 않음, 10초·64 KiB 한도)은 입력 전후 검사 대상이 아니지만, 기한은 그보다 먼저 시작하므로 그 경과 시간은 240초에 들어갑니다. 시간이 다 되면 일부만 잰 결과(`partial: true`, 원인 `ffmpeg_timeout`)가 나옵니다. **길이 조회에서 시간이 끝난 경우도** `partial: true`, 원인 `ffmpeg_timeout` 이며 견본이 0 이라 종료 3 입니다. 그림이 있는 견본이 한 장도 없으면 어느 경우든 종료 3 입니다.

### 읽는 동안 파일이 바뀌는지

- 입력을 읽는 ffmpeg 호출 **하나하나의 전과 후**에 입력 파일을 다시 확인합니다(경로 중간에 링크·접합점·네트워크가 없는지, 일반 파일인지, 같은 드라이브인지, 크기·수정 시각이 그대로인지). `-version` 확인은 입력을 읽지 않아 이 검사가 없습니다. 하나라도 다르면 **전체를 거부**합니다(`changed_while_reading`, 종료 2). 일부만 낸 시트는 없습니다.
- **막지 못하는 것:** 두 확인 사이에 일어나 흔적을 남기지 않는 변경, 그리고 우리가 확인한 뒤 ffmpeg 가 파일을 여는 사이의 틈. 읽는 동안 파일을 바꾸지 마세요.

### 종료 코드와 원인

- 0: 그림이 있는 견본(`has_picture` 가 `true`)이 한 장 이상입니다. **전부 잰 것은 아닙니다**(`measured`·`unmeasured` 를 보세요).
- 2: 입력을 거부했습니다. 고정 원인 한 줄 JSON(`{"schema", "tool", "command": "sheet", "error": "input_rejected", "cause"}`)이며 거절 원인 목록은 위 `종료 코드` 절과 같습니다.
- 3: 입력은 받았지만 그림이 있는 견본이 하나도 없습니다(견본 항목이 있어도 모두 그림이 없으면 3 입니다). `numbers.causes` 에 닫힌 코드: `ffmpeg_not_given`, `ffmpeg_not_runnable`, `ffmpeg_timeout`, `ffmpeg_output_too_large`, `duration_unknown`, `video_no_stream`, `no_frame_decoded`(프레임을 읽지 못함). `--picture` 를 줬어도 3 이면 `sheet.picture` 는 `unmeasured` 입니다.
- `measured`/`unmeasured` 항목: `sheet.duration`, `sheet.scene_changes`, `sheet.tiles`, 그리고 `--picture` 를 줬으면 `sheet.picture`.

### 한계 (`limits`)

항상 붙는 것 15개: `ffmpeg_is_trusted_by_the_user`(ffmpeg 는 사용자가 믿고 실행), `nothing_was_played`(재생하지 않음), `picture_not_looked_at`(그림을 본 사람은 없음), `samples_not_all_frames`(모든 프레임이 아님), `thresholds_are_start_values`, `tile_time_is_requested_time`, `scene_diff_measured_on_small_grey_frames`, `colors_depend_on_ffmpeg_build`, `pixel_aspect_set_to_square`, `compression_noise_floor`, `dark_scenes_may_be_missed`, `dissolve_may_split_or_merge`, `small_region_change_may_be_missed`, `fast_camera_may_false_trigger`, `letterbox_raises_diff`.
조건부: `frame_bytes_trimmed`, `frame_count_mismatch`, `tiles_capped`, `scene_analysis_first_30_minutes`.
문서의 한계(위 코드 목록과 별개): 이 도구는 FFmpeg 빌드 한 종류(7.1)로만 시험했습니다. 다른 빌드에서의 결과(색·프레임 수 등)는 미확인입니다.

### 못 본 것 (`unseen_report`)

영상 파일이면 항목 3개가 모두 `what: video` 입니다: `measured_only`(숫자로만 잼), `video_not_played`(재생하지 않음), `frames_not_sampled`(모든 프레임을 보지 않음). 견본 그림이 하나도 없으면 `frames_not_sampled` 는 `not_checked` 입니다. ffmpeg 가 없으면 `tool_unavailable`(`not_checked`)이고 소리 파일이면 소리 항목이 나옵니다. `unreviewed_total` 은 `null`, `contradictions_total` 은 0, `coverage` 는 `incomplete`, `human_review_required` 는 `true` 입니다. **그림이 JSON 에 있다는 것이 누가 그것을 봤다는 뜻은 아닙니다.**

### 실제 실행값 (합성 영상, 실제 영상 아님)

ffmpeg 7.1 로 만든 320×180, 초당 25장, 18초짜리 단색 영상(빨강 6초·파랑 6초·짙은 회색 6초)으로 `--every 5` 를 돌렸더니 종료 0, 길이 18.0초, 읽은 그림 72장(예상과 같음), 후보 1개(6.0초, 차이 47.0), 견본 5장(0·5초는 고른 것, 6초는 후보, 10·15초는 고른 것)이었습니다. 평균 밝기는 75.0·75.0·28.0·28.0·30.0, 밝기 퍼짐은 모두 0.0 이라 `uniform_tile_count` 는 5 입니다. `--picture` 를 주면 972×126 PNG(1,546 바이트)가 나왔고 풀어서 확인했습니다. ffmpeg 경로를 안 주면 종료 3(`ffmpeg_not_given`)이었습니다. **단색 합성 영상이라 실제 건축 영상에서도 같다는 뜻이 아닙니다(미확인).**

## `compare` (처음·끝 비교, v0.9.0 부터)

영상의 처음·끝에서 뽑은 장면이 참고그림 두 장과 얼마나 다른지 **숫자로만** 냅니다. **판정이 없고, 같다·다르다를 말하지 않으며, 가장 닮은 장을 고르지도 않습니다.** 영상을 봤다는 뜻이 아닙니다. 파일을 쓰지 않고 그림도 내보내지 않으며 답은 JSON 한 줄(256 KiB 이하)입니다.

```powershell
python scripts/av_check.py compare --input "C:\work\clip.mp4" --first "C:\work\start.png" --last "C:\work\end.png" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
```

### 인자

| 인자 | 뜻 |
|---|---|
| `--input` | 필수. 영상 파일. 종류·절대 경로 규칙은 `duration` 과 같습니다. |
| `--first`, `--last` | 필수. 처음·끝 참고그림. `.png` `.jpg` `.jpeg`, 50 MB(52,428,800 바이트) 이하, 4천만 화소 이하, 한 장짜리. 경로 규칙은 `--input` 과 같습니다. |
| `--ffmpeg` | 없으면 환경변수 `RENDERBOSS_FFMPEG`, 둘 다 없으면 종료 3 `ffmpeg_not_given`. 영상 폴더·참고그림 폴더·현재 작업 폴더 안의 ffmpeg 는 거부합니다. |

참고그림을 읽으려면 Pillow(`requirements.txt`)가 필요합니다. 참고그림은 ffmpeg 보다 **먼저** 확인하므로, ffmpeg 가 없어도 그림이 잘못되면 거부합니다.

### 뽑는 시각과 견주는 법

- 처음: 0, 0.5, 1, 1.5, 2초. 끝: `길이 − 0.2` 에서 0.5초 간격으로 거슬러 올라간 5장(첫 끝 표본은 `길이 − 2.2`초). 모두 **요청 시각**이며 실제로 뽑힌 시각(`actual_seconds`)은 다를 수 있습니다. 영상 밖 시각(0 미만 또는 `길이 − 0.1` 초과)은 옮기지 않고 뺍니다(`sample_time_out_of_range`). 짧은 영상은 처음과 끝이 겹칠 수 있습니다.
- 모든 그림(견본·참고)을 256×144 로 늘린 뒤 2×2 평균으로 128×72 로 줄여 견줍니다.
- 화면 비율(회전·화소 모양 반영)이 참고그림 비율과 2% 넘게 다르면 그 장은 차이값을 주지 않습니다(정확히 2%는 비교).
- 240초는 ffmpeg 에 주는 시간(`-version` 확인 시간 포함)이고, 입력을 읽는 ffmpeg 한 번은 60초까지입니다. 시간이 끝나면 `partial: true` 이고 남은 견본은 묻지 않습니다. 입력 영상은 읽는 ffmpeg 호출마다 전후를 확인하고 바뀌면 전체를 거부합니다(`changed_while_reading`).

### 참고그림과 회전을 읽는 법

- **PNG:** 끝 표시(`IEND`)까지 모든 조각(청크)의 검사값을 확인합니다. 값이 틀리거나 `IEND` 에 내용이 있으면 `image_unreadable` 로 거부합니다. `IEND` 뒤에 덧붙은 바이트는 무시합니다.
- **JPEG:** 잘린 파일은 거부합니다(`image_unreadable`). 다만 **파일 안쪽이 손상된 것은 알아채지 못할 수 있습니다.**
- **영상 회전:** 0·90·180도가 아닌 회전은 견주는 첫 영상 줄기(표지 그림 제외)의 것만 봅니다. 그런 회전이 있는데 어느 줄기 것인지 확실하지 않으면 그 장은 비교하지 않습니다(`video_rotation_unsupported`).

### 출력

최상위 필드는 `schema` `tool` `command`(`compare`) `human_review_required` `inputs` `measured` `unmeasured` `numbers` `unseen_report` `limits` 입니다. `inputs[].role` 은 `media`, `reference_first`, `reference_last` 이고, `measured`/`unmeasured` 항목은 `compare.duration`, `compare.first`, `compare.last` 입니다.

`numbers.compare` 에는 `duration_seconds`, `partial`, `first`, `last` 가 있고, `first`/`last` 는 다음을 담습니다.

| 필드 | 뜻 |
|---|---|
| `reference` | `{cause, display_aspect, mean_luma, luma_stddev}`. 참고그림 자체의 값. 비교할 수 없는 그림이면 `cause` 에 원인. |
| `samples_wanted` | 5 |
| `samples[]` | `requested_seconds`, `actual_seconds`, `display_aspect`, `mean_abs_diff_rgb`(0~255, 클수록 다름), `changed_area_ratio`(0~1, 채널 평균 차이가 40 넘는 화소 비율), `worst_blocks`(16×9 칸 중 차이가 큰 3칸 `{column, row, value}`), `mean_luma`, `luma_stddev`, `cause`. 못 잰 값은 `null`. |
| `compared_count` | 차이값이 나온 장 수 |
| `distinct_frame_count` | 실제 시각이 서로 다른 장 수(0.002초 이내는 같은 장) |
| `dark_frame_count` / `uniform_frame_count` | 밝기 16 미만인 장 / 밝기 퍼짐 4 미만인 장 |
| `mean_abs_diff_rgb`, `changed_area_ratio` | 비교한 장들의 `{min, mean, max}`, 없으면 `null` |

`numbers.thresholds` 에는 `sample_offsets_seconds`, `end_margin_seconds`(0.2), `changed_above`(40), `blocks`([16, 9]), `decoded_pixels`([256, 144]), `measured_pixels`([128, 72]), `aspect_tolerance_percent`(2), `dark_below_luma`(16), `uniform_below_stddev`(4), `reference_max_bytes`, `reference_max_pixels`, `deadline_seconds`(240)가 적힙니다. 모두 시작값(추정)이며 합격선이 아닙니다.

### 종료 코드와 원인

- 0: 비교한 장이 1장 이상입니다(전부 잰 것은 아닙니다).
- 2: 입력 거부. 기존 거절 원인에 더해 `image_unreadable`, `image_too_many_pixels`, `image_multi_frame`(APNG·MPO), `image_library_missing`(Pillow 없음).
- 3: 비교한 장이 0입니다(길이를 쟀어도 3).

`numbers.causes` 와 `samples[].cause`, `reference.cause`:

| 코드 | 뜻 |
|---|---|
| `ffmpeg_not_given` `ffmpeg_not_runnable` `ffmpeg_timeout` `ffmpeg_output_too_large` | ffmpeg 없음·실행 실패·시간 초과·출력 초과 |
| `video_no_stream` `duration_unknown` | 영상 줄기 없음·길이를 모름 |
| `no_frame_decoded` `sample_unreadable` | 그 시각의 그림이 없음·믿을 수 없는 응답 |
| `video_rotation_unsupported` | 견주는 영상 줄기의 회전이 0·90·180도가 아님(어느 줄기 것인지 확실하지 않을 때 포함) |
| `reference_aspect_mismatch` | 화면 비율이 2% 넘게 다름 |
| `reference_color_unsupported` | 16비트·1~4비트·팔레트·CMYK·tRNS·투명한 화소가 있는 그림 |
| `reference_orientation_unsupported` | 그림에 회전 표시(EXIF)가 있음 |
| `reference_pixel_aspect_unsupported` | 그림의 가로·세로 밀도가 다름 |
| `sample_time_out_of_range` | 짧은 영상이라 일부 시각을 뺌 |

### 한계 (`limits`)

항상 13개: `ffmpeg_is_trusted_by_the_user`, `nothing_was_played`, `picture_not_looked_at`, `samples_not_all_frames`, `thresholds_are_start_values`, `colors_depend_on_ffmpeg_build`, `compression_noise_floor`, `shrink_methods_differ`, `letterbox_raises_diff`, `color_profile_not_applied`, `mirroring_not_checked`, `container_crop_not_checked`, `end_times_follow_the_file_length`.
조건부: `sample_aspect_unspecified_assumed_square`(영상에 화소 모양 표시가 없어 정사각으로 봄), `actual_time_differs_from_requested`(실제 시각이 0.05초 넘게 다름).
문서의 한계: ffmpeg 7.1 빌드 한 종류로만 시험했습니다. 다른 빌드(응답 글 모양이 다르면 `sample_unreadable`)와 macOS·Linux 는 미실측입니다. 거울 뒤집힘과 컨테이너 잘라내기 정보는 검사하지 않습니다.

### 못 본 것 (`unseen_report`)

영상이면 `video` 항목 3개(`measured_only`, `video_not_played`, `frames_not_sampled`)에 참고그림마다 `image` 항목 1개가 더해집니다. 참고그림 항목은 비교한 쪽이면 `measured_only`, 아니면 `unknown_value`(`not_checked`)입니다. 견본을 하나도 못 읽었으면 `frames_not_sampled` 는 `not_checked` 입니다. 길이를 못 읽었으면 `video` 항목 1개(`not_checked`, `tool_unavailable` 또는 `video_not_played`)입니다. `coverage` 는 `incomplete`, `human_review_required` 는 `true` 입니다.

### 실제 실행값 (합성 영상, 실제 영상 아님)

ffmpeg 7.1 로 만든 18초 단색 영상(빨강·파랑·짙은 회색 6초씩, 320×180)을 0초·17초 장면을 참고그림으로 삼아 돌렸더니 종료 0, 처음·끝 각 5장, 평균 색 차이는 처음 0.33, 끝 1.0, 달라진 화소 비율은 0.0 이었습니다. 두 참고그림을 바꿔 넣으면 차이 94.33, 화소 비율 1.0 이었습니다. 200×200 참고그림은 화면 비율이 달라 비교 0장(종료 3, `reference_aspect_mismatch`), ffmpeg 를 안 주면 종료 3(`ffmpeg_not_given`)이었습니다. **단색 합성 영상의 값이며 실제 건축 영상에서는 미확인입니다.**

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
5. `sheet` 의 그림은 JSON 안의 글자(base64)입니다. JSON 이 끝까지 읽힐 때만 쓰고, 큰 JSON 은 대화창에 찍지 말고 파일로 받습니다. 그림이 있어도 누가 본 것이 아니며 영상은 미확인입니다.
6. `compare` 의 차이 숫자로 "같은 장면"·"장면이 바뀜"·합격을 만들지 않습니다. `compared_count` 가 0 이면 비교하지 않은 것입니다.
7. 새 필드가 생겨도 `schema` 가 1 이면 모르는 필드는 무시합니다. `schema` 가 1 이 아니면 읽지 않습니다.
