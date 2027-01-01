# video_steady 호출 계약 (떨림 줄이기)

[English](video_steady-contract.en.md) · [README](../README.md)

`scripts/video_steady.py` 는 영상 편집 때 잔무늬의 지글거림(떨림)을 줄이는 도구입니다. 명령은 셋입니다: `still`(사진 1장 → 멈춘 장면 영상), `topaz`(움직이는 컷을 이 PC에 이미 설치된 Topaz Video AI 로 다시 만듦), `measure`(떨림 수치). 판정하지 않고, 아무것도 보내거나 내려받지 않습니다. (v0.18.0 부터, Antigravity 판은 0.17.0 부터입니다.)

## 공통

- 필요한 것: Python, 사용자가 알려 준 ffmpeg(`--ffmpeg <절대 경로>` 또는 환경변수 `RENDERBOSS_FFMPEG`), `still`·`measure` 는 Pillow. ffmpeg 를 찾아 다니거나 설치하지 않습니다.
- 경로는 모두 절대 경로입니다. 링크·junction, 네트워크 드라이브, 특수 이름은 거부합니다. 파일 경로 검사는 `av_check.py` 의 것을 씁니다.
- `--out` 은 있는 폴더의 **새 `.mp4`** 입니다. 있는 파일은 바꾸지 않습니다. 원본은 읽기만 합니다.
- 만드는 일은 `--out` 옆의 임시 폴더(`.rb-work-*`)에서 합니다. 결과를 다시 읽어 크기와 프레임 수가 맞을 때만 `--out` 이 생깁니다. 임시 폴더를 지우지 못하면 `leftover_work_folder` 로 알립니다.
- 답은 JSON 한 줄(ASCII)이고 `tool: "video_steady"`, `schema: 1` 을 담습니다. 입력한 글자를 그대로 되풀이하지 않습니다(결과의 `out`·`name` 은 파일 이름만).

| 종료 코드 | 뜻 | `error` |
|---|---|---|
| 0 | 됨 | 없음 |
| 2 | 거절했거나 시작하지 않음. 아무것도 쓰지 않음 | `input_rejected`(`cause`) · `not_started`(`cause`·`causes`·`why`) |
| 3 | 시작했으나 쓸 결과가 없음. `--out` 에는 아무것도 놓지 않음 | `no_result`(`cause`, `program_exit_code`, `output_written: false`) |

종료 코드 3 의 `cause` 예: `encode_failed`·`encode_timeout`·`topaz_failed`·`topaz_timeout`·`result_incomplete`·`output_exists`·`publish_failed`·`video_unreadable`·`too_few_frames`·`measure_timeout`.

## still — 사진 1장 → 영상

```
python scripts/video_steady.py still --photo <사진> --out <새.mp4> [--move none] [--amount 4] [--size 1920x1080] [--fps 24] [--seconds 4] --ffmpeg <ffmpeg>
```

- 사진: `.png`·`.jpg`·`.jpeg`·`.webp`, 128MiB·5천만 화소 이하, 한 장짜리.
- `--move`: `none`(기본) · `zoom-in` · `zoom-out` · `pan-left` · `pan-right` · `pan-up` · `pan-down`. `--amount` 1~10(%). 이동은 1픽셀보다 작은 단위로 합니다(2배 크기로 그린 뒤 줄입니다).
- `--size` 는 짝수, 한 변 64~3840, 3840x2160 화소 이하. `--fps` 1~60, `--seconds` 1~60.
- 사진은 방향을 바로 세우고 영상 비율에 맞춰 가운데를 자릅니다. `notes`: `cropped_to_shape_of_video`, `photo_smaller_than_video`, `transparency_filled_white`, `color_profile_not_converted`.
- 결과: H.264(yuv420p, BT.709), 소리 없음. `costs` 에 대가를 담습니다: 그림 속은 아무것도 움직이지 않음, 카메라를 움직이면 조금 덜 선명함, 옆 컷과 색이 약간 다를 수 있음.

## topaz — 움직이는 컷 (Windows)

```
python scripts/video_steady.py topaz --check
python scripts/video_steady.py topaz --video <원본> --out <새.mp4> [--size 1920x1080] [--topaz <폴더>] [--models <폴더>] --ffmpeg <ffmpeg>
```

- **Topaz Video AI 는 별도의 상용 프로그램이며 이 저장소와 플러그인에 들어 있지 않습니다.** 이 도구는 내려받기·로그인·설치·결제를 하지 않고, 모델 내려받기를 끈 채(`download=0`) 실행합니다.
- 설정은 고정입니다: Proteus(`prob-4`), `preblur=-0.3 noise=0.8 details=-0.3 compression=0.6`.
- 시작하지 않는 이유(`causes`): `topaz_windows_only` · `topaz_not_found` · `topaz_model_missing` · `blender_running` · `comfyui_running`(ComfyUI 프로세스, 명령줄이나 프로그램 경로에 ComfyUI 가 있는 Python, 또는 127.0.0.1:8188 응답) · `memory_low`(여유 10GB 미만) · `topaz_busy` · `check_unavailable`(점검 자체를 못 함. ComfyUI 인지 구분할 수 없는 Python `main.py` 서버, 곧 `--port`·`--listen` 으로 열었거나 어느 폴더의 것인지 적지 않은 `main.py`·`-m main` 도 여기에 듭니다). `--check` 는 `ready` 를 내고 시작 가능하면 0, 아니면 2 입니다.
- `topaz_model_missing`: `prob-4.json` 을 읽지 못하거나, 거기 적힌 가중치 파일이 하나도 없거나, 있는 것 가운데 비어 있지 않은 로컬 일반 파일이 아닌 것(빈 파일·폴더·링크 등)이 있을 때입니다. 이 PC의 그래픽카드와 크기에 어느 파일이 필요한지는 미리 알 수 없어, 그 파일이 없으면 Topaz 가 실패하고 `--out` 에는 아무것도 놓지 않습니다.
- 점검은 시작할 때 한 번, Topaz 를 돌리기 바로 전에 한 번 더 합니다. Topaz 가 돌기 시작한 뒤의 변화는 살피지 않습니다. 다른 프로그램을 끄지 않습니다.
- 원본: `.mp4`·`.m4v`·`.mov`·`.mkv`·`.webm`·`.avi`, 8GiB 이하, 1800프레임 이하. 화소가 정사각형이 아닌 원본은 거절합니다(`non_square_pixels`. 파일에 화소 모양이 적혀 있지 않으면 정사각형으로 봅니다). 원본과 `--size` 의 가로세로 비율이 3% 넘게 다르면 거절합니다(`size_shape_differs`). 3% 이내의 차이(예: 1344x768 → 1920x1080)는 늘리지 않고 가장자리를 조금 잘라 맞춥니다(`notes: cropped_to_shape_of_video`). 결과는 정사각 픽셀입니다.
- 원본의 첫 소리 줄기는 AAC 로 다시 압축해 담습니다(그대로 복사가 아닙니다). 대가: 떨림은 줄어들 뿐 없어지지 않고, 잔무늬가 조금 매끈해질 수 있습니다. 눈으로 두 영상을 비교하세요.

## measure — 떨림 수치

```
python scripts/video_steady.py measure --video <영상> [--after <영상>] --ffmpeg <ffmpeg>
```

- 이웃한 두 프레임의 회색 밝기 차이(0~255)를, 첫 영상 첫 프레임에서 무늬가 많은 30% 영역에서 평균 냅니다. 무늬가 없으면 화면 전체입니다(`area`). 첫 영상에서 정한 영역(화면 전체 포함)을 `--after` 영상에도 그대로 씁니다.
- `mean`: 그 값의 평균. `worst`: 95번째 백분위수(가장 튄 순간). `swing`: 표준편차(오르내리는 폭). 긴 변은 1920 이하로 줄여 잽니다. 앞 1800프레임만 봅니다(`only_the_first_frames`).
- `--after` 를 주면 두 영상을 뒤 영상의 크기로, 같은 영역에서 재고 `change_percent` 와 `same_number_of_frames` 를 냅니다. 둘 중 하나라도 1800프레임에서 잘렸으면 `same_number_of_frames` 는 `null`(전체 길이가 같은지 미확인)입니다.
- **수치는 참고이며 합격·불합격이 아닙니다.** 카메라 움직임은 보정하지 않으므로(`camera_motion_removed: false`) 확대·이동은 평균을 올립니다. 장면 속에서 움직이는 사람·물·잎도 변화로 셉니다. 영상을 눈으로 보세요.

## 한계

- 파일 검사와 열기는 두 단계이므로 그 사이에 파일이 바뀌는 것은 막지 못합니다.
- ffmpeg 와 Topaz 는 이름을 알려 주었거나 설치한 사람을 믿고 실행합니다. 프로그램 지문·서명은 확인하지 않습니다.
- 프로그램이 따로 띄운 손자 프로세스는 시간 초과 때 남을 수 있습니다.
