---
name: renderboss-motion
description: Put a title or a short description written by the user on a building, architecture or interior video or photo, or make a before and after video from two pictures of the same view in which a line wipes from one to the other. The words are used exactly as given, and by default they go in a band outside the picture so the building is not covered. Not for picture generation or editing, not for video generation, not for video unrelated to architecture.
---

# RenderBoss - titles and before/after for architectural video

`<plugin root>/scripts/video_motion.py` does two things: (1) `title`: the lines of a text file on a video or on one photo, (2) `compare`: two pictures, before and after, as one video. (3) `frames`, for checking: the first, middle and last picture of a video.

- Use it only when the user asks for words or a comparison video. Do not add them on your own.
- Use only the ffmpeg the user names (`--ffmpeg "<absolute path>"` or the `RENDERBOSS_FFMPEG` variable). Do not search for one, install or download it.
- All paths are absolute and the source is only read. `--out` is a new `.mp4`: an existing file is never replaced.
- Each answer is one JSON line. Only exit code 0 means success (2 = not started, 3 = started but no result). Otherwise report `cause` and the values that come with it as they are: add no cause of your own and do not work around a condition.
- Pillow is needed. If it is missing, say so and do not install it yourself.

## Words and font
- Use the words **exactly as the user gave them**. Do not make up, polish or shorten them. Sizes, materials and routes are written only when the material received says them.
- The words are given in a UTF-8 `.txt` file (`--text-file`): up to 3 lines and 200 characters, and a line breaks only where the file breaks it.
- The font is Noto Sans KR of Windows, else Malgun Gothic. With neither it stops, and the user names one with `--font "<font file>"`. No font is shipped with the plugin. Pass on `font.license_note` of the answer (the use in a video of Malgun Gothic and of a font the user gives was not checked).

## 1) Title and description - `title`
Check first (nothing is made and `--out` is not needed).
```
python "<plugin root>/scripts/video_motion.py" title --video "<video>" --text-file "<words.txt>" --ffmpeg "<ffmpeg.exe>" --check
```
When `ready` is true, make it.
```
python "<plugin root>/scripts/video_motion.py" title --video "<video>" --text-file "<words.txt>" --out "<new video.mp4>" --ffmpeg "<ffmpeg.exe>"
```
- For one photo, use `--photo "<photo>"` instead of `--video` (`--check` then needs no ffmpeg).
- `--place`: `strip` (default: the picture is made a little smaller and the words go in a band below it, so **the building is not covered**), `top`, `bottom` (a half-clear plate over the picture: **only when the user chooses it**, and tell them `covers` of the answer, the place and share it hides).
- **When it is refused**: a band or plate taller than 40% of the picture is `title_too_tall` (shorten to `lines_that_fit` lines; 0 means a larger video or photo is needed), and a picture that `strip` would shrink below 64 pixels on its shorter side is `picture_too_small_for_band` (`top` and `bottom` still work). `--check` refuses the same. Tell the reason and the choices and let the user choose: do not shorten their words or change the place yourself.
- `--motion`: `fade` (default) or `slide`. `--start` is the second the words come, `--seconds` how long they stay. Without it, on a video `strip` keeps them to the end and `top`/`bottom` for 4 seconds; on a photo 4 seconds.
- On `text_too_wide` (the line number comes with it) or `letters_missing_in_font`, do not change the words yourself: ask the user how to change them.
- **Tell the costs before making it**: the video is encoded once more (H.264 8 bit, HDR is not kept); with `strip` the picture is smaller for the whole video; only the first picture stream and the sound are kept, no subtitle stream; the sound is copied as it is, and encoded again as AAC when that fails (`sound` in the answer). A video may have up to 18000 frames, a photo clip up to 60 seconds.

## 2) Before and after - `compare`
```
python "<plugin root>/scripts/video_motion.py" compare --before "<picture before>" --after "<picture after>" --out "<new video.mp4>" --ffmpeg "<ffmpeg.exe>"
```
- The two pictures must show the same view and have **the same pixel size**. The tool cannot tell whether the view is the same, so the user checks that. On `picture_sizes_differ`, do not stretch or cut them yourself: say so.
- `--transition`: `wipe` (default: only a line moves and the building stays where it is), `push` (the new picture pushes in), `cross` (one fades into the other).
- `--hold` is how long each picture stands still (default 2 seconds), `--seconds` how long the change takes (default 2), `--fps` default 24. Without `--size` the shape of the pictures is kept, no larger than 1920x1080. There is no sound.
- **Tell the costs before making it**: because of the encoding, very fine texture can differ a little from the pictures. When `--size` has another shape than the pictures, the edges of both are cut alike (`notes`).

## 3) First, middle and last - `frames` (for checking)
Use it to compare by eye, for example, a video that changes from the 3D to the finished scene.
```
python "<plugin root>/scripts/video_motion.py" frames --video "<video>" --out-dir "<work folder>" --name "<cut name>" --ffmpeg "<ffmpeg.exe>"
```
- It writes three new `.png` files (`<cut name>-1-start`, `-2-middle`, `-3-end`), each with the name of the video and the time in a band under the picture (nothing of the picture is covered).
- On `not_enough_different_frames`, say that there are **too few samples to compare** (the video is too short or stands still). Do not judge them the same.
- To compare a 3D video with a finished one, take the frames of both, give them to `cut_compare.py sheet` of the same scripts folder in the order three of the 3D, then three of the finished (`--root` is that work folder), look at the pictures yourself and then make the `table`.
- Only three moments were seen. Say that what happens between them, and objects that are not in the record, were **not checked**.
