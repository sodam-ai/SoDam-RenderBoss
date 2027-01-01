# video_steady call contract (less shimmer)

[한국어](video_steady-contract.md) · [README](../README.en.md)

`scripts/video_steady.py` reduces the shimmer of fine texture while editing video. It has three commands: `still` (one photo becomes a video of a scene where nothing moves), `topaz` (a moving cut is redone by the Topaz Video AI already installed on this PC) and `measure` (shimmer numbers). Nothing is judged, sent or downloaded. (Since v0.18.0; in the Antigravity edition since 0.17.0.)

## Common rules

- Needed: Python, an ffmpeg that you name (`--ffmpeg <absolute path>` or the `RENDERBOSS_FFMPEG` variable), and Pillow for `still` and `measure`. ffmpeg is not searched for or installed.
- All paths are absolute. Links and junctions, network drives and special names are refused. The path checks are those of `av_check.py`.
- `--out` is a **new `.mp4`** in an existing folder. An existing file is never replaced. The source is only read.
- The work is done in a temporary folder next to `--out` (`.rb-work-*`). `--out` appears only after the result was read back with the expected size and number of frames. A temporary folder that could not be removed is reported as `leftover_work_folder`.
- Each answer is one line of ASCII JSON with `tool: "video_steady"` and `schema: 1`. What you typed is not repeated (`out` and `name` in a result are file names only).

| Exit code | Meaning | `error` |
|---|---|---|
| 0 | done | none |
| 2 | refused or not started; nothing was written | `input_rejected` (`cause`) · `not_started` (`cause`, `causes`, `why`) |
| 3 | started but no usable result; nothing is put at `--out` | `no_result` (`cause`, `program_exit_code`, `output_written: false`) |

Examples of `cause` with exit code 3: `encode_failed`, `encode_timeout`, `topaz_failed`, `topaz_timeout`, `result_incomplete`, `output_exists`, `publish_failed`, `video_unreadable`, `too_few_frames`, `measure_timeout`.

## still - one photo to a video

```
python scripts/video_steady.py still --photo <photo> --out <new.mp4> [--move none] [--amount 4] [--size 1920x1080] [--fps 24] [--seconds 4] --ffmpeg <ffmpeg>
```

- Photo: `.png`, `.jpg`, `.jpeg`, `.webp`, at most 128 MiB and 50 million pixels, one frame.
- `--move`: `none` (default), `zoom-in`, `zoom-out`, `pan-left`, `pan-right`, `pan-up`, `pan-down`. `--amount` 1-10 (percent). The camera moves in steps smaller than one pixel (it is drawn at twice the size and made small again).
- `--size` is even, 64-3840 per side, at most 3840x2160 pixels. `--fps` 1-60, `--seconds` 1-60.
- The photo is turned upright and centre-cropped to the shape of the video. `notes`: `cropped_to_shape_of_video`, `photo_smaller_than_video`, `transparency_filled_white`, `color_profile_not_converted`.
- Result: H.264 (yuv420p, BT.709), no sound. `costs` states the price: nothing in the picture moves, a moving camera makes it a little less sharp, colours can differ a little from the cuts next to it.

## topaz - a moving cut (Windows)

```
python scripts/video_steady.py topaz --check
python scripts/video_steady.py topaz --video <source> --out <new.mp4> [--size 1920x1080] [--topaz <folder>] [--models <folder>] --ffmpeg <ffmpeg>
```

- **Topaz Video AI is a separate commercial program and is not part of this repository or the plugins.** The tool does not download, log in, install or pay, and runs with model downloads off (`download=0`).
- The settings are fixed: Proteus (`prob-4`), `preblur=-0.3 noise=0.8 details=-0.3 compression=0.6`.
- Reasons not to start (`causes`): `topaz_windows_only`, `topaz_not_found`, `topaz_model_missing`, `blender_running`, `comfyui_running` (a ComfyUI process, a Python whose command line or program path contains ComfyUI, or 127.0.0.1:8188 answers), `memory_low` (less than 10 GB free), `topaz_busy`, `check_unavailable` (the check itself could not be made; this includes a Python `main.py` server that cannot be told from ComfyUI, that is a `main.py` or `-m main` opened with `--port` or `--listen`, or one that does not say from which folder it is). `--check` returns `ready`, with exit code 0 when a job could start and 2 when not.
- `topaz_model_missing`: `prob-4.json` cannot be read, none of the weights files it names is there, or one that is there is not a non-empty local regular file (empty, a folder, a link and so on). Which file this card and size need is not known in advance; without it Topaz fails and nothing is put at `--out`.
- The check is made at the start and once more right before Topaz runs. What changes after Topaz has started is not watched, and it closes no program.
- Source: `.mp4`, `.m4v`, `.mov`, `.mkv`, `.webm`, `.avi`, at most 8 GiB and 1800 frames. A source whose pixels are not square is refused (`non_square_pixels`; a shape that the file does not say is taken as square). A source whose shape differs from `--size` by more than 3% is refused (`size_shape_differs`). A smaller difference (for example 1344x768 to 1920x1080) is not stretched: a little is cut off the edges (`notes: cropped_to_shape_of_video`). The result has square pixels.
- The first sound stream of the source is encoded again as AAC (it is not copied as it was). Costs: shimmer is reduced, not removed, and fine texture can become a little smoother. Compare the two videos by eye.

## measure - shimmer numbers

```
python scripts/video_steady.py measure --video <video> [--after <video>] --ffmpeg <ffmpeg>
```

- The grey-level difference (0-255) between neighbouring frames is averaged over the 30 percent of the first frame of the first video that has the most detail; over the whole picture when there is none (`area`). The area chosen on the first video (the whole picture included) is kept for the `--after` video.
- `mean`: the average of that value. `worst`: its 95th percentile (the worst moments). `swing`: its standard deviation. The longer side is reduced to 1920 at most. Only the first 1800 frames are looked at (`only_the_first_frames`).
- With `--after`, both videos are measured at the size of the later one and in the same area, and `change_percent` and `same_number_of_frames` are added. When either video was cut at 1800 frames, `same_number_of_frames` is `null` (whether the whole lengths are the same is unknown).
- **The numbers are a help, never a pass or a fail.** Camera motion is not removed (`camera_motion_removed: false`), so a zoom or a pan raises the mean. People, water and leaves that move count as change too. Watch the video.

## Limits

- Checking a path and opening the file are two steps, so a file swapped in between is not excluded.
- ffmpeg and Topaz are trusted by the person who names or installed them. No program fingerprint or signature is checked.
- A grandchild process started by one of these programs can remain after a timeout.
