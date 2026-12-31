---
name: renderboss-video
description: Reduce shimmer or flicker in the fine texture (brick, tile, window bars) of building, architecture or interior video while editing it - turn a still-camera scene into a video made from one photo, run a moving cut through the already installed Topaz Video AI, and measure the shimmer before and after. Not for picture generation or editing, not for video generation, not for video unrelated to architecture.
---

# RenderBoss - steadier architectural video

AI video often redraws fine texture (brick, tile) slightly differently in every frame, so it shimmers. `<plugin root>/scripts/video_steady.py` does three things: (1) a still-camera scene from one photo, (2) a moving cut through Topaz, (3) numbers before and after.

- Use only the ffmpeg the user names (`--ffmpeg "<absolute path>"` or the `RENDERBOSS_FFMPEG` variable). Do not search for one, install or download it.
- All paths are absolute and the source is only read. `--out` is a new `.mp4`: an existing file is never replaced.
- Each answer is one JSON line. Only exit code 0 means a result was made (2 = not started, 3 = started but no result). Otherwise report `cause` and `why` as they are: add no cause of your own and do not work around a condition.
- `still` and `measure` need Pillow. If it is missing, say so and do not install it yourself.

## Which way
- **The camera stands still**: the default is **one photo** (`still`). It fits a cut where nothing in the scene has to move.
- **A moving cut** (the camera turns, or people, water or leaves must move): the **Topaz stage** (`topaz`). A still-camera scene also goes this way when the user chooses that it has to move.
- If you cannot tell, ask the user per cut.

## 1) Still-camera scene - `still`
```
python "<plugin root>/scripts/video_steady.py" still --photo "<photo>" --out "<new video.mp4>" --ffmpeg "<ffmpeg.exe>"
```
- `--move`: `none` (default, completely still), `zoom-in`, `zoom-out`, `pan-left`, `pan-right`, `pan-up`, `pan-down`. `--amount` is how far the camera moves over the whole clip (1-10 percent, default 4).
- `--size` default 1920x1080, `--fps` default 24, `--seconds` default 4.
- Use the original picture of the cut (it is sharper than a frame taken from the video).
- **Tell the costs before making it**: clouds, leaves, water and people all stand still; with a moving camera the picture is a little less sharp than the photo; colours can differ a little from the cuts next to it. Also pass on the `notes` of the result (for example that the photo was cropped to the shape of the video).

## 2) Moving cut - `topaz` (Windows)
First check whether a job can start.
```
python "<plugin root>/scripts/video_steady.py" topaz --check
```
Run only when `ready` is true.
```
python "<plugin root>/scripts/video_steady.py" topaz --video "<source video>" --out "<new video.mp4>" --ffmpeg "<ffmpeg.exe>"
```
- It does not start when: Topaz or whole model files are missing, Blender or ComfyUI is running (including a Python `main.py` server that cannot be told from ComfyUI), less than 10 GB of memory is free, another Topaz job is running, or the check itself cannot be made. It checks once more right before Topaz runs; what changes after Topaz has started is not watched. Do not close running programs yourself; tell the user.
- Topaz Video AI is a separate commercial program and is not shipped here. This procedure does not download, log in, install or pay.
- Costs: shimmer is **reduced, not removed**, and fine texture can become a little smoother than the source. The first sound stream of the source is encoded again as AAC (it is not copied as it was). A source whose pixels are not square is refused (`non_square_pixels`). When the source shape differs a little from 16:9, the edges are cut a little instead of stretching the picture. Split long videos into cuts (up to 1800 frames).

## 3) Numbers before and after - `measure`
```
python "<plugin root>/scripts/video_steady.py" measure --video "<source video>" --after "<new video>" --ffmpeg "<ffmpeg.exe>"
```
- `mean` (average change between neighbouring frames), `worst` (the worst moments), `swing` (how much it goes up and down). Lower is steadier.
- The textured part is chosen on the first video and kept for the second. Of a video over 1800 frames only the first 1800 are measured, and `same_number_of_frames` is then `null` (whether the whole lengths are the same is unknown).
- **The numbers are a help, never a pass or a fail.** Camera motion is not removed, so a zoom or a pan raises the mean by itself. Say so when you compare a still-photo scene with the original video too.
- Measuring does not mean the video was watched. The user decides by watching both videos.
