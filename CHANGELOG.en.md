# SoDam RenderBoss changelog

[한국어](CHANGELOG.md) · [Full update history](README.en.md)

Each entry lists the versions of all three editions on the date of the change.

## Claude Code 0.23.0 (2027-01-02, Release v0.23.0)

<details>
<summary>What changed in Claude Code 0.23.0</summary>

Codex `0.23.0+codex.20270102081059` · Antigravity 0.22.0 · Current Release: `v0.23.0 — 선 좌표를 받아 '의도 → 장면' 한 장에 직접 그리기 (Claude 0.23.0 · Codex 0.23.0 · Antigravity 0.22.0)` (2027-01-02)

- **Line drawing from coordinates.** `renderboss-intent` now draws line coordinates typed in the chat (on an 800 × 500 area, 1 to 200 lines) and one line of description directly on the page. No PNG is needed.
- **The line drawing is optional.** Without one, that panel holds only the intent text and has no title. A PNG line drawing works as before.
- **Refused input.** Giving both a PNG and coordinates is refused, and a JPG line drawing is not accepted. A description wider than the panel is also refused.
- **Limit.** `make --check` does not preview a drawing given as coordinates; it reports the number of lines and the description.
- **Tests.** The full suites on this PC (Windows) have 1330 tests at the root, 1187 in `codex/` and 1102 in `agy/` (23, 29 and 29 skipped, 0 failed).
- **After updating.** Files in the Codex plugin folder changed. In a new Codex conversation, approve the hint hook again only if `/hooks` shows it as 'modified'.

</details>

## Claude Code 0.22.0 (2027-01-02, Release v0.22.0)

<details>
<summary>What changed in Claude Code 0.22.0</summary>

Codex `0.22.0+codex.20270102022103` · Antigravity 0.21.0 · Current Release: `v0.22.0 — 마지막 한 장 '의도 → 장면'과 네 칸 확인 (Claude 0.22.0 · Codex 0.22.0 · Antigravity 0.21.0)` (2027-01-02)

- **The last page, from the intent to the scene.** A new script `intent_page.py` and skill `renderboss-intent` in all three editions. One 1920×1080 page holds the line of intent with its line drawing, the 3D before the finish, the finished scene and four checks (floors, windows and doors, materials, large furniture). Only for your own work, when the last page is wanted and the finish was made with AI.
- **Caption rules.** "AI로 완성, 설계는 그대로" appears only when all four items match or are marked not applicable, and both pictures have the same viewpoint and aspect ratio. The program compares values recorded by a person after looking at both pictures. The caption covers visible details and cannot establish buildability or legal compliance. The record and its hashes cannot prove user confirmation. Create the page with the same inputs after the user confirms the `make --check` result and its `checked_snapshot`. If the inputs change, ask the user to confirm again.
- **Video transition review.** `video_motion.py frames` labels the first, middle, and last frames with the video name and an approximate time. It stops if the frames are too similar to compare. Review the three frames by eye and check the full video separately.
- **Tests.** This candidate has 1318 tests at the root, 1175 in `codex/` and 1090 in `agy/`. The automated tests use synthetic images and video. Results for the final isolated run and use on real projects or in new conversations are unverified.
- **After updating.** Files in the Codex plugin folder changed. In a new Codex conversation, approve the hint hook again only if `/hooks` shows it as 'modified'.

</details>

## Claude Code 0.21.0 (2027-01-01, Release v0.21.0)

<details>
<summary>What changed in Claude Code 0.21.0</summary>

Codex `0.21.0+codex.20270101113401` · Antigravity 0.20.0 · Current Release: `v0.21.0 — 결과 그림 검수에 받침·겹침·방향·그림자 점검 (Claude 0.21.0 · Codex 0.21.0 · Antigravity 0.20.0)` (2027-01-01)

- **Support, overlap, facing and shadow checks are added to the review of result pictures.** For every object the reviewer asks what holds it up and who uses it from which side, and looks for things passing through each other. A shadow direction or length that differs from the original fails. Whether the shadows within the result fit their objects and light is judged too, and what is covered or too dark to tell is unseen, not "not applicable". The reviewer is given the instruction file's path in every photo style. What the original already had, and changes you asked for directly (sun, time of day, camera view, avoid conditions and so on), are not failures.
- **What stays the same.** The instructions that make the picture, the photo styles and the earlier check items. One exception: removing or setting down the things that rested on an object you asked to remove or move counts as part of that request only when you said nothing about those things. Your request, what you forbade, the protected area and the fails that have no exception come first.
- **What was checked.** The procedure text and automated tests. How well a reviewing AI applies these checks to real pictures is not verified. Look at the result yourself too.
- **After updating.** Files in the Codex plugin folder changed. In a new Codex session, open `/hooks` and approve the guide hook again only if it shows 'modified'.
- **Tests.** 1289, 1146 and 1061 tests at the root, in `codex/` and in `agy/`.

</details>

## Claude Code 0.20.0 (2027-01-01, Release v0.20.0)

<details>
<summary>What changed in Claude Code 0.20.0</summary>

Codex `0.20.0+codex.20270101042048` · Antigravity 0.19.0 · Current Release: `v0.20.0 — 건축 작업 썸네일 시안 만들기 (Claude 0.20.0 · Codex 0.20.0 · Antigravity 0.19.0)` (2027-01-01)

- **Thumbnail (cover) drafts.** Added `scripts/thumb_make.py` and the new skill `renderboss-thumbnail`; all three editions include them. It makes drafts a and b for each of YouTube (1280×720), Instagram (1920×1080), LinkedIn (1200×627), Behance (1616×1264), your own website (1600×900) and Litly (1080×1080).
- **Pictures and words are not altered.** Pictures are placed whole, never cut or stretched, and words go in exactly as given. The description line is drawn only for YouTube, LinkedIn and your own website.
- **Font.** Only a font whose records of terms of use (name table ID 13) all match the standard notice of the SIL Open Font License 1.1 from start to end is used; an added sentence or another record refuses it, even an OFL font (Noto Sans KR on Windows, otherwise `--font`). No font is downloaded or shipped.
- **What Claude Code does.** Claude writes the instruction and checks (`--check`); making the drafts is handed to Codex/Antigravity.
- **Needs.** Python and Pillow. Nothing is posted, uploaded or sent, and originals are only read.
- **Limits to know.** It cannot check that before and after show the same viewpoint. The hint hook was not changed, so plain words may not call the skill.
- **Not verified.** Whether a new conversation on any of the three picks the skill up and runs it, and the upload size limits of the places.
- **Repository size test limit.** The limit for the whole repository in the tests was raised from 6 MiB to 6.5 MiB. The limit for one installation (768 KiB) is unchanged.
- **After updating.** The Codex plugin folder changed. Check the hint hook under `/hooks` in a new Codex session and approve once again only if it shows as 'modified'.
- **Tests.** Root, codex and agy have 1281, 1146 and 1061 tests.

</details>

## Claude Code 0.19.0 (2027-01-01, Release v0.19.0)

<details>
<summary>What changed in Claude Code 0.19.0</summary>

Codex `0.19.0+codex.20270101045701` · Antigravity 0.18.0 · Current Release: `v0.19.0 — 건축 영상에 제목 넣기와 전·후 비교 영상 (Claude 0.19.0 · Codex 0.19.0 · Antigravity 0.18.0)` (2027-01-01)

- **Titles on video (`title`).** Added `scripts/video_motion.py` and the new skill `renderboss-motion`, which put your own title or short description on an architecture video or one photo. All three editions include them. The text goes in exactly as given, by default in a band that does not cover the building; characters the font lacks and text wider than the frame are refused before anything is made. So are a band or plate taller than 40% of the picture height and a shrunk picture that would be too small (short side under 64 pixels).
- **Before/after video (`compare`).** Two pictures of the same pixel size become a video that changes by a moving line (default), a push or a cross-fade. It has no sound.
- **What Claude Code does.** Claude writes the job instruction and checks (`title --check`); running `title` and `compare`, which make the video, is handed to Codex/Antigravity.
- **A titled photo is not cut.** The photo that gets a title, and the before/after pictures of a comparison made without `--size`, are resized only; no edge is cropped.
- **A leftover work folder is reported.** If a run ends with an error or is interrupted and its temporary work folder could not be removed, the answer names it in `leftover_work_folder` (the title and comparison tool and the video shimmer tool).
- **What you need.** Python, Pillow and the ffmpeg you name (not needed for `title --check` on a photo). Nothing is installed or downloaded, originals are only read, and only a new `.mp4` is made.
- **Limits to know.** There is no hint hook, so plain wording may not call the skill. Sound copied as it is (vorbis, PCM and so on) may be silent in some players. `compare` cannot tell whether two pictures show the same view. The terms for using Malgun Gothic in a video have not been checked. The video is compressed once more.
- **Not verified.** Whether a new conversation in any of the three picks up and runs the skill.
- **Not included.** Line-drawing effects, route, dimension or material markers, 3D (Blender) work.
- **After updating.** The Codex plugin folder changed. In a new Codex session look at `/hooks` and, if the hint hook shows as 'modified' (needs review), approve it once again.
- **Tests.** Root, codex and agy have 1239, 1104 and 1019 tests.

</details>

## Claude Code 0.18.1 (2026-12-31, Release v0.18.1)

<details>
<summary>What changed in Claude Code 0.18.1</summary>

Codex `0.18.1+codex.20261231083041` · Antigravity 0.17.1 · Current Release: `v0.18.1 — 영상 떨림 요청에도 안내 붙이기 (Claude 0.18.1 · Codex 0.18.1 · Antigravity 0.17.1)` (2026-12-31)

- **The hint now appears when you ask about video shimmer in plain words.** Before, the hint hook (a small program that adds one line when you type a message) skipped every message that mentioned a video, so without naming the skill the request might not reach `renderboss-video`. Now a message with **a video + a building + shimmer or flicker that is reported or asked to be fixed** gets one line pointing to `renderboss-video`. All three editions use the same rule.
- **Still quiet.** Requests that neither say shimmer is happening nor ask to fix it (a new video with flickering windows, or just the words "building video shimmer"), a cut only described as already made from one photo, asking only for another job such as subtitles, trimming or music, or only for monitor settings, with no request to fix the shimmer; videos not about buildings (games, lectures, family); flicker of a screen, code, app or LED; camera shake; drawing, CAD and BIM requests, and work inside Blender, SketchUp or Revit. A request to fix shimmer in a video already rendered with these tools does get the hint.
- **Not covered yet.** A request to make a still-cut video from one photo, with no shimmer mentioned and no fix asked, gets no video hint (a follow-up task; call `renderboss-video` by name). The hook only picks the topic. A message that asks for a new video or refuses the fix may still get the hint when it mentions shimmer. The hint says to follow it only to check or fix the shimmer of an existing building video, and otherwise to ignore it and follow the user; the AI that reads it decides. Still, a message that asks for another job such as subtitles or file size, with no request to fix the shimmer, may get no hint even if it mentions shimmer.
- **It goes by words.** So it can miss a request that needs the hint, or add it where it is not needed. If it does not appear, ask for `renderboss-video` by name.
- **What the hint does.** One line only; it runs nothing and writes no file. Claude Code writes the instruction sheet and checks (`measure`, `topaz --check`); the `still` and `topaz` runs that make video go to Codex or Antigravity. The rule to confirm before making is unchanged.
- **Not verified.** Whether the hint appears and the skill is really picked up in a new conversation of the three tools.
- **After updating.** Codex plugin files changed. In a new Codex session, open `/hooks` and approve the guide hook again only if it shows 'modified'.
- **Tests.** 1192, 1057 and 972 tests at the root, in `codex/` and in `agy/`.

</details>

## Claude Code 0.18.0 (2026-12-31, Release v0.18.0)

<details>
<summary>What changed in Claude Code 0.18.0</summary>

Codex `0.18.0+codex.20261230232350` · Antigravity 0.17.0 · Current Release: `v0.18.0 — 영상 떨림 줄이기 (Claude 0.18.0 · Codex 0.18.0 · Antigravity 0.17.0)` (2026-12-31)

- **Less video shimmer.** A new tool `scripts/video_steady.py` and a new skill `renderboss-video` reduce the shimmer of fine texture in AI-made architecture videos. Both are in all three editions. [Call contract](docs/video_steady-contract.en.md)
- **`still` (default for a scene where the camera does not move).** A video from one photo: no motion (default), zoom in, zoom out, pan left, right, up, down, in steps smaller than one pixel; default 1920x1080, 24 frames per second, 4 seconds; 1-60 seconds; no sound; centre-cropped to the shape of the video. Costs: everything in the picture stops, a moving camera makes it a little less sharp, and colours can differ a little.
- **`topaz` (a moving cut, Windows).** Redone with Proteus of the Topaz Video AI already installed (separate commercial program, not distributed). No download, sign-in, install or payment. It does not start while Blender or ComfyUI is running, with less than 10 GB of free memory, during another Topaz job, or when the check cannot be made. Costs: shimmer is reduced, not removed; fine texture can become smoother; edges are cut when the shape differs slightly from 16:9; only the first sound stream is kept, as AAC. Source up to 1800 frames.
- **`measure`.** Average, worst value and swing of the shimmer, with before and after comparison. Not a pass or fail; camera motion is not removed.
- **Role of the Claude Code edition.** Claude writes the job instruction, checks, and runs `measure` (and `topaz --check`); the `still` and `topaz` runs that make video go to Codex or Antigravity.
- **Needed.** Python, an ffmpeg you name, and Pillow for `still` and `measure`.
- **Not verified.** Whether the skill is picked up in a new conversation of the three tools, the Codex permission window for running ffmpeg and Topaz, and the effect on real architecture videos (development tests used synthetic patterns).
- **After updating.** Codex plugin files changed. In a new Codex session, open `/hooks` and approve the guide hook again only if it shows 'modified'.
- **Tests.** 1186, 1055 and 971 tests at the root, in `codex/` and in `agy/`.

</details>

## Claude Code 0.17.0 (2026-12-30, Release v0.17.0)

<details>
<summary>What changed in Claude Code 0.17.0</summary>

Codex `0.17.0+codex.20261230062950` · Antigravity 0.16.0 · Current Release: `v0.17.0 — 소품을 실제 제품처럼 바꾸는 사진 방식 (Claude 0.17.0 · Codex 0.17.0 · Antigravity 0.16.0)` (2026-12-30)

- **A third photo style, "like real products" (`real_products`).** When turning a 3D view into a photo, the other two styles also ask to keep the shape of furniture, so plain props could stay box-like. The new style keeps the place, size, count, kind and base colour of objects and the positions of the building, windows, camera and large furniture, and asks to redraw only shape, construction and material like real items. No cut-out or pasted-on look and the same number of windows, floors and buildings are asked for even against a request.
- **Unchanged.** The instruction text of `keep_objects` and `photo_first` (pinned to the letter by an automated test). There is still no default.
- **Review item for real products.** The reviewer AI and the Codex and Antigravity procedures have one item used only for `real_products` jobs. It allows changes in the look of furniture, fittings and props, in surface material and light, and in the window view, sky and glass reflections; place, size, count, kind, base colour, building, windows and camera are held. The reviewer reads the user's request from the instruction file; a move or added background named there passes for that thing only, and if the file cannot be read the result is "not checked". A changed number of windows, floors or buildings, a cut-out look, mask seams, copying a reference outside its role and a missing requested change fail without exception. The review of the other photo styles, and of jobs with none, is the one of v0.16.3.
- **Requests this style cannot meet are told before generating.** Changing the number of windows, floors or buildings, pasting a cut-out picture, using a reference beyond its marked use, changing outside the mask or asking against `--avoid`: no `real_products` result could pass the review. The job JSON lists these in `request_limits` with what to use instead, and the procedures of all three editions compare the request with the list before generating and stop without generating when one applies. If it only shows up at review, the same conditions are not generated again. The comparison is made by the AI following the procedure; the code does not block it.
- **The review sees the `--avoid` text.** A `real_products` job keeps it as `user_avoid` in the job file and the manifest, and it fails the result if it shows up.
- **Not verified.** No real picture was made. Whether the generator follows the instruction, and whether the reviewer AI judges by these rules, is unchecked.
- **After updating.** The Codex plugin scripts changed. In a new Codex session, open `/hooks` and approve the guide hook again only if it shows 'modified'.
- **Tests.** 1148, 1017 and 933 tests at the root, in `codex/` and in `agy/`.

</details>

## Claude Code 0.16.3 (2026-12-30, Release v0.16.3)

<details>
<summary>What changed in Claude Code 0.16.3</summary>

Codex `0.16.3+codex.20261230034130` · Antigravity 0.15.3 · Current Release: `v0.16.3 — 넘기는 그림에서 숨은 정보 빼기 (Claude 0.16.3 · Codex 0.16.3 · Antigravity 0.15.3)` (2026-12-30)

- **Hidden information is removed from pictures handed to another AI.** Before, a picture with a PC folder path in a PNG text chunk, EXIF or XMP could reach the drawing tool as it was. Now `--prepare` makes copies without it and hands them over as `send_images`, and the procedures of all three editions use these copies instead of the originals. `render_guard.py --send-copy` makes the copies on their own (with `--mask` it also makes the mask copy, `send_mask`).
- **The copies are checked right before they are handed over.** `--check-job` (and `--print-agy-handoff` for Antigravity) refuses an older job file, an original path, and a missing or changed copy, and asks for a new `--prepare`. The reviewer gets copies of the mask and the result too.
- **Antigravity padded file.** It keeps the gamma and colour coordinates of a PNG without ICC, and stops instead of making a file whose colours cannot be kept. The work name is no longer in the file name (`…_send/input_padded.png`).
- **One list of files to attach.** `--prepare` also makes the Antigravity padded file from the checked copy, and lists every file that may be attached with its hash in `send_files`, which is checked right before handing over. The separate `agy_ratio.py pad` step is gone. An original that is not confirmed to stay the same, such as a 16-bit PNG or a moving picture, is not padded: the work stops. When `input_padded.pad.json`, needed to restore the original size, is missing or not this job's, the work stops before a picture is generated.
- When `--prepare` fails part way it removes only the files that run made, so the same `--attempt` can be used again. Files made by another run are not removed.
- **What stays the same.** The original files and the picture size. PNG, JPEG and WebP are not recompressed and keep the colour profile (ICC) and orientation. BMP, GIF and TIFF become a PNG copy only for the usual colours of 8 bits or fewer per colour; anything else gets no copy. If a copy cannot be made, the original is not handed over and the work stops.
- **Also fixed.** A JPEG comment staying in the preview, and the AGY ratio padding (`agy_ratio.py pad`) dropping the colour profile (ICC).
- **Not removed.** What is visible in the picture, files attached directly in a chat, text written in instructions (including the paths needed to open files), and text inside the colour profile.
- **After updating.** The Codex plugin scripts changed. Check the hint hook under `/hooks` in a new Codex session and approve it again only if it shows 'modified' (review needed).
- **Length of the Antigravity procedure.** Antigravity reads only the first 24,000 bytes of a procedure body. The detailed steps for comparing cuts and for the check before video moved to `references/`, and the rules that must be kept moved to the front, so all of it is read. A test now measures the procedures of all three editions.
- **Tests.** The root, codex and agy test counts are 1130, 999 and 915.

</details>

## Claude Code 0.16.2 (2026-12-29, Release v0.16.2)

<details>
<summary>What changed in Claude Code 0.16.2</summary>

Codex `0.16.2+codex.20261228060900` · Antigravity 0.15.2 · Current Release: `v0.16.2 — 마스크 고침의 네모 경계 줄이기 (Claude 0.16.2 · Codex 0.16.2 · Antigravity 0.15.2)` (2026-12-29)

- **Less visible seams in masked edits.** Outside the mask (opaque), the original pixels are kept as they are. To reduce the seam, the colours inside the mask are matched to the surroundings and the outermost few pixels (2 to 12) are mixed with the original. So the inside is not pixel-for-pixel the generated picture (the received picture file is left as it was). Draw the mask a little larger than what you want changed. A mark caused by shapes that do not line up may remain.
- **When colours are not matched.** If fewer than half of the surrounding pixels are close to the original, the colours are left as generated and a warning is printed (the edge is still mixed). The result record (manifest) notes what was done under `mask_blend`.
- **Tests.** 1102, 977 and 882 tests at the root, in `codex/` and in `agy/`.
- **What was checked.** Automated tests, and a by-eye comparison of one masked edit. In one measurement on an 8000×8000 picture with a 5000×5000 mask, the finishing step went from about 3 s and 1.6 GB to about 8 s and 2.6 GB.

</details>

## Claude Code 0.16.1 (2026-12-28, Release v0.16.1)

<details>
<summary>What changed in Claude Code 0.16.1</summary>

Codex `0.16.1+codex.20261228011041` · Antigravity 0.15.1 · Current Release: `v0.16.1 — '사진 느낌 우선'에서 가구·설비 지키기 (Claude 0.16.1 · Codex 0.16.1 · Antigravity 0.15.1)` (2026-12-28)

- **"Photo feel first" (`photo_first`) fixed.** In one indoor scene made with the 0.16.0 wording, new small items appeared or a chair back and a ceiling vent changed shape. It now asks to keep the shape, construction and colour of furniture, built-in pieces and fixtures, and to add nothing the original does not show (outdoors also no vehicles, loose leaves, litter, planting or street objects).
- **What may differ a little.** Grain, wrinkles, leaf shapes and settling of small things already there (number and kind stay), the window view, sky and glass reflections (outdoor limits on background and reflections stay). An addition or change you ask for comes first. It asks to keep the camera and composition of the original.
- **Unchanged.** The "keep the objects" (`keep_objects`) wording is the same as in 0.16.0 (fixed by an automated test). The question text, `--help` and the skill text follow the new meaning.
- **Limits.** These are requests; the picture AI may not follow them. With the new wording, one indoor and one outdoor picture were made with each of GPT and Antigravity (4 in all) and compared by eye only. The furniture and building shapes stayed and no new separate object was identified (small items could not be judged).
- **Documentation.** In the Antigravity README (Korean and English) the table of contents moved to the top, and missing parts were added: quick start, settings, commands, 3 diagrams, FAQ and more.
- **Tests.** 1090, 965 and 870 tests at the root, in `codex/` and in `agy/`.

</details>

## Claude Code 0.16.0 (2026-12-27, Release v0.16.0)

<details>
<summary>What changed in Claude Code 0.16.0</summary>

Codex `0.16.0+codex.20261227200054` · Antigravity 0.15.0 · Current Release: `v0.16.0 — 사진 느낌 고르기와 컷 나란히 비교 (Claude 0.16.0 · Codex 0.16.0 · Antigravity 0.15.0)` (2026-12-27)

- **Two photo styles.** When a 3D screen or draft picture becomes a photograph, you are asked once per project: keep the objects (`--photo-style keep_objects`) or photo feel first (`photo_first`). No default. Keeping the objects may weaken the photo feel a little; photo feel first may change small things, and new ones may appear (it neither asks for them nor forbids them). In the "keep the objects" test (one scene each): indoors 16 of 21 stayed and 5 changed; outdoors 18 of 19 stayed, 1 changed, fallen leaves newly appeared.
- **Compare cuts.** `cut_compare.py sheet` puts 2 to 6 cuts side by side; `table` lists the objects recorded as different (exit codes 0, 1, 3, 2). The AI looks and writes the values down; nothing is made again automatically.
- **Limits.** Asking once is a skill step, not forced by code. At the 0.16.0 release, the wording then in the code and the cut comparison had not been checked on real pictures. Job files without `photo_style` keep working.
- **Tests.** 1079, 954 and 857 tests at the root, in `codex/` and in `agy/` (GitHub automated run, Windows, Python 3.14, 0 unit tests failed).

</details>

## Claude Code 0.15.2 (2026-12-27, Release v0.15.2)

<details>
<summary>What changed in Claude Code 0.15.2</summary>

Codex `0.15.2+codex.20261227141127` · Antigravity 0.14.2 · Current Release: `v0.15.2 — 복사·이동한 작업 폴더에서 멈추고 알리기 (Claude 0.15.2 · Codex 0.15.2 · Antigravity 0.14.2)` (2026-12-27)

- **Checking the job file's folder.** When RenderBoss cannot confirm that a job file is in the folder it was written in, it reads no picture or prompt and stops without naming a cause (exit code 2). There are two ways forward: if the drive of the folder in the job file is disconnected or access to it is blocked, connect it or allow access and run the same command again; if you moved or copied the work folder, run `--prepare` again with the pictures in the current folder and a new `--attempt` (or `--prefix`). This covers `--finalize`, ComfyUI `--run` and the Antigravity `--print-agy-handoff`; a new `--check-job` is in the skill steps, to be run before anything is passed to an image tool. Job files made by 0.15.1 and earlier are checked too. It also stops when a file with no folder record mixes relative and full paths.
- **Limits.** A change of the picture folder alone, with the job folder left in place, is not noticed. A job file without `job_dir` (from an older version or written by hand) passes without a check only when all of its paths are relative.
- **What to do next.** One more line when an input picture is missing, when a folder cannot be written or a drive, folder or file does not exist, and when the Antigravity plugin folder has no marker file.
- **Documents.** The READMEs of all three editions gain a "when this happens" table; the error text for a moved folder (`cache-miss`) and the exit code when Node.js is missing now show the measured values.
- **Notices.** The Pandoc line is removed from the third-party notices: the repository does not use it.
- **Tests.** 1051, 926 and 829 tests at the root, in `codex/` and in `agy/`, all run on one development PC with 0 failures. Behaviour inside installed Claude Code, Codex and Antigravity sessions is not verified.

</details>

## Claude Code 0.15.1 (2026-12-27, Release v0.15.1)

<details>
<summary>What changed in Claude Code 0.15.1</summary>

Codex `0.15.1+codex.20261227043650` · Antigravity 0.14.1 · Current Release: `v0.15.1 — 평소 말에도 안내, 빠진 참고 사진 알림 (Claude 0.15.1 · Codex 0.15.1 · Antigravity 0.14.1)` (2026-12-27)

- **Everyday wording gets the hint too.** Words that mean a real-photo look (for example "실제 사진처럼", "진짜 찍은 것처럼", "photorealistic") next to a room or building word now get the one hint line. In a request that clearly asks for a real-photo look, saying the picture will go into a video later no longer silences it. A request that mentions a video and also names video work such as subtitles, editing, shorts or reels stays quiet. Other requests that mention a video, and CAD, 3D or Blender requests, stay quiet as before. With words such as "food photo", "dog photo" or "portrait photo" the new rule adds nothing.
- **Missing reference pictures.** When a material or light reference is missing, preparing (`--prepare`) now also warns on the screen, and the skill text says to put it in the answer. Saying it in the answer is a wording rule; code cannot force it.
- **Limits.** The hint looks only at listed words. It can miss other wording and can show up on an unrelated sentence. How it behaves in installed Claude Code, Codex and Antigravity conversations is **not verified** for this version.
- **Updating.** The hint hook files changed, so after updating check `/hooks` in a new Codex session; if it shows as modified, approve only this plugin's hook again.
- **Tests.** 1031, 908 and 809 tests in the root, `codex/` and `agy/` (counted only).

</details>

## Claude Code 0.15.0 (2026-12-26, Release v0.15.0)

<details>
<summary>What changed in Claude Code 0.15.0</summary>

Codex `0.15.0+codex.20261226203457` · Antigravity 0.14.0 · Current Release: `v0.15.0 — 영상 전 확인의 새 칸과 빛 설명 알림 (Claude 0.15.0 · Codex 0.15.0 · Antigravity 0.14.0)` (2026-12-26)

- **Representative picture with people.** In `cuts.json`, the cut list of the check before a video (`video-check`), a cut marked `representative_people: true` passes only with a record that a person confirmed it. It is counted apart from "one representative per kind".
- **New optional keys.** Besides `representative_people`: `lens_mm` (a number, 35 mm equivalent), `lens_reason` (text) and `people_none_reason` (text) at the top. The last three are only received. A file without the new keys gets the same verdicts and exit code as before; output keys, reason codes and the shape of `video-approval.json` are unchanged.
- **Reference and light notices.** While preparing a picture (`--prepare`), a missing material or light reference is listed in `reference_roles_missing`. Light descriptions that contradict in a recognized form, nothing but light words (for example `late afternoon, neutral lighting`), set `light_conflict`; any other pair that may contradict sets `light_check_needed` (needs checking). Words outside the list can be missed.
- **Smaller result notice.** The result record (manifest) of an edit has `result_smaller_than_source` (`true`, `false`, `"unknown"`).
- **Nothing is blocked.** These notices stop neither generation nor finalization and open no new confirmation. How to tell the user, and asking for the representative pictures at once, are wording rules in the skills; the code does not check them.
- **Limits.** The light check reads only fixed Korean and English words. It misses words outside the list and does not look at pictures, so `false` does not mean there is no contradiction.
- **Versions.** `video-check` of 0.14.3 or older refuses a file with the new keys (exit code 2). The new keys need Claude or Codex 0.15.0, or Antigravity 0.14.0, or newer.
- **Updating.** No hook file changed.
- **Tests.** 1030, 907 and 808 tests at the root, `codex/` and `agy/`.

</details>

## Claude Code 0.14.3 (2026-12-26, Release v0.14.3)

<details>
<summary>What changed in Claude Code 0.14.3</summary>

Codex `0.14.3+codex.20261226144716` · Antigravity 0.13.3 · Current Release: `v0.14.3 — 일부 IT 설계 요청에는 조용히, Antigravity 전역 설치 안내 (Claude 0.14.3 · Codex 0.14.3 · Antigravity 0.13.3)` (2026-12-26)

- **Quieter on some IT design requests.** Only some very obvious IT design wording, and the Korean word "건설적" (constructive), is filtered out. Other IT requests (for example "of our new React app", "of our platform", "우리 앱의 architecture") may still get the hint line. Rarely, an architectural request gets none (for example a sentence ending in "architecture of our system", or "software architecture … new museum"). All three editions.
- **Install only one copy (Antigravity edition).** With both a global and a project-folder install, the hint may appear twice. We recommend the global install only. Remove an existing project copy with `python agy/install.py --project "<your-project-folder>" --uninstall`.
- **Install guide.** The Antigravity documents now list the global install first and the project-folder install as an alternative to it.
- **Limits.** A project install of 0.13.2 or older keeps the old judgement, so update that copy too. A building name outside the built-in list (for example "Cloud Architecture Lab") can be read as IT design, so there may be no hint. The global install commands were checked with a temporary user folder. Behavior in a signed-in Antigravity conversation, on desktop or IDE, and with workspace trust or exclusion settings is unverified.
- **Updating.** The Codex hint hook files changed: after updating, check `/hooks` in a new Codex session and reapprove only this plugin's hook if it shows as modified.
- **Tests.** 1007, 884 and 785 tests at the root, `codex/` and `agy/` (counted).

</details>

## Claude Code 0.14.2 (2026-12-26, Release v0.14.2)

<details>
<summary>What changed in Claude Code 0.14.2</summary>

Codex `0.14.2+codex.20261226114945` · Antigravity 0.13.2 · Current Release: `v0.14.2 — 영상 비교의 비스듬한 회전 감지와 끊긴 답 처리 (Claude 0.14.2 · Codex 0.14.2 · Antigravity 0.13.2)` (2026-12-26)

- **Videos turned at an odd angle (FFmpeg 8).** `av_check.py compare` does not compare when the read metadata of the video stream selected for comparison records a turn other than 0, 90 or 180 degrees, and says `video_rotation_unsupported`. A 45 degree turn on a stream that is not selected does not stop the comparison, as before; if it cannot be told which stream the turn belongs to, it is not compared. FFmpeg 8 names the note of the turn differently, so this cause was not recognized and the answer was `sample_unreadable`. Checked with a 45 degree video on FFmpeg 8.1; the exit code (3) is the same as before.
- **A cut-off answer.** If Ctrl+C was pressed or the reader closed while `av_check.py` was sending its answer, a refusal line could be added after the result, or an internal error text with file paths could appear on screen. Now nothing is added and the exit code is 2.
- **What differs and what does not.** An answer that arrives whole also differs in the FFmpeg 8 turn case above: the cause value is now `video_rotation_unsupported` instead of `sample_unreadable`. How values are measured and the list of cause names did not change.
- **How to update.** The plugin scripts of the Codex edition changed: after updating, check the reminder hook (the note shown before work) in `/hooks` in a new Codex session, and approve only this plugin's hook again if it shows 'modified'.
- **Review report format.** When something is unseen, the reviewer (`renderboss-reviewer`) does not call the result ready to use; it gives the count and the list (with a clear defect, the first line gives the defect verdict too), and the verdict table has a "how it was checked" column (viewed, only measured, not checked). Only the guidance text changed; the tool code did not.
- **Tests.** Root · `codex/` · `agy/` test counts 1006 · 884 · 776. Time limit tests that failed on a busy computer were fixed: among those changed here, the time budget tests move the elapsed time on a clock the test controls, and the tests that really end a hung child program use a 0.5 second real limit for that call only.

</details>

## Claude Code 0.14.1 (2026-12-26, Release v0.14.1)

<details>
<summary>What changed in Claude Code 0.14.1</summary>

Codex `0.14.1+codex.20261226083043` · Antigravity 0.13.1 · Current Release: `v0.14.1 — 도면 단위 ‘확인됨’의 뜻을 보고서에 표시 (Claude 0.14.1 · Codex 0.14.1 · Antigravity 0.13.1)` (2026-12-26)

- **What a ‘confirmed’ unit means.** In the drawing and 3D model comparison report, when the unit source (`units_source`) is `confirmed`, a note `units_note` comes with it. `confirmed` may be a declaration by the user, and the table alone does not show what it rests on. Check one wall thickness or dimension against the drawing.
- **Instructions for the AI.** The usage guide (`SKILL.md`) of all three editions tells the AI not to call this "confirmed from the drawing" or "confirmed by the user".
- **Unchanged.** The `units_trust` value, comparison verdicts, exit codes and the table format did not change.
- **How to update.** The plugin scripts of the Codex edition changed: after updating, check the reminder hook (the note shown before work) in `/hooks` in a new Codex session, and approve only this plugin's hook again if it shows 'modified'.
- **Tests.** Root · `codex/` · `agy/` test counts 999 · 878 · 770. The time limit of the automated tests on GitHub went from 20 to 35 minutes.

</details>

## Claude Code 0.14.0 (2026-12-25, Release v0.14.0)

<details>
<summary>What changed in Claude Code 0.14.0</summary>

Codex `0.14.0+codex.20261225165729` · Antigravity 0.13.0 · Current Release: `v0.14.0 — 영상에 넣기 전 검수 확인과 실내 지시문 (Claude 0.14.0 · Codex 0.14.0 · Antigravity 0.13.0)` (2026-12-25)

- **Check before a video (`video-check`).** `render_gate.py video-check --cuts cuts.json --record reviews.json` checks, for every picture that will go into a video, that a review record passes the file as it is now. One representative cut of each kind (interior, exterior) needs an accepted pass record of a person for that file. Exit code 0 all ready · 1 some cut not ready · 2 could not be judged. It only reads and stores nothing.
- **`sha256` key in review records.** A record can carry the fingerprint of the picture file (sha256, a 64-character value that changes when the content changes). With it, the record counts for that file only. Without it, `review` behaves as before.
- **Interior instruction (`--prepare --space interior`).** Writes the instruction for an indoor photo: keep walls, windows, doors, columns, ceiling, the camera view and the position of large furniture. With `exterior`, or when left out, the instruction is the same as before. The kind is not detected automatically. The result of a real generation with the interior value is **unverified**.
- **Limits.** A review record is a text file, so an AI that writes a made-up human confirmation is not stopped. A cut left out of the list, or a wrongly named kind, is not noticed. If the video tool does not run this check, nothing is blocked.
- **How to update.** The plugin scripts of the Codex edition changed: after updating, check the reminder hook (the note shown before work) in `/hooks` in a new Codex session, and approve only this plugin's hook again if it shows 'modified'.
- **Tests.** Root · `codex/` · `agy/` test counts 998 · 877 · 769.

</details>

## Claude Code 0.13.1 (2026-12-25, Release v0.13.1)

<details>
<summary>What changed in Claude Code 0.13.1</summary>

Codex `0.13.0+codex.20261224040647` · Antigravity 0.12.0 · Current Release: `v0.13.1 — Claude Code판 설치를 가볍게 (Claude 0.13.1 · Codex 0.13.0 · Antigravity 0.12.0)` (2026-12-25)

- **Smaller Claude install.** The Claude Code edition installs only the `claude/plugins/sodam-renderboss/` folder (exact copies of 21 root files, about 451KB) instead of the whole repository (159 files, about 4.7MB). No file was removed from the repository and root usage is unchanged.
- **Unchanged.** No feature change. The Codex and Antigravity editions keep their versions.
- **How to update.** Run `claude plugin marketplace update sodam-renderboss-marketplace`, then `claude plugin update sodam-renderboss@sodam-renderboss-marketplace`, and restart Claude Code. README and `docs/` are not in the installed copy.
- **Tests.** Root · `codex/` · `agy/` test counts 968 · 847 · 739. The size test now checks each edition's install folder (below 768 KiB) and the whole repository (below 6 MiB).

</details>

## Claude Code 0.13.0 (2026-12-24, Release v0.13.0)

<details>
<summary>What changed in Claude Code 0.13.0</summary>

Codex `0.13.0+codex.20261224040647` · Antigravity 0.12.0 · Current Release: `v0.13.0 — 벽 끝점 거리 참고 수치 추가 (Claude 0.13.0 · Codex 0.13.0 · Antigravity 0.12.0)` (2026-12-24)

- **Wall end distance.** `plan_compare.py` also gives `compare.stats.walls.endpoint` {n, median, max} ([contract](docs/plan_compare-contract.en.md)). A hint that can show a different direction, not a verdict. Pairing, `offset` and `length` are unchanged. The angle itself is not given.
- **Note.** The report has one more key; check programs that expect a fixed set. Codex edition: the plugin script changed, so check `/hooks` in a new session.
- **Tests.** Root · `codex/` · `agy/`: 945 · 847 · 739 tests in total, 1 · 7 · 7 skipped, 0 failed (Python 3.14). 3.10, root only: 2 of 945 skipped, 0 failed.

</details>

## Claude Code 0.12.2 (2026-12-24, Release v0.12.2)

<details>
<summary>What changed in Claude Code 0.12.2</summary>

Codex `0.12.2+codex.20261224000436` · Antigravity 0.11.2 · Current Release: `v0.12.2 — 비스듬한 벽의 짝 바뀜 줄임 (Claude 0.12.2 · Codex 0.12.2 · Antigravity 0.11.2)` (2026-12-24)

- **Fewer slanted walls swap partners.** `plan_compare.py` could swap the partners of walls that overlap at a slant of 45 degrees or less with middles a few mm apart. It now also looks at the direction and the ends of the walls, which fixes some of these cases. The order of the lists does not change the number of pairs or the numbers ([contract](docs/plan_compare-contract.en.md)).
- **Remaining limits.** Short walls that part by 20 mm or less sideways count as one direction. A turned wall with no counterpart can look close, and the angle difference is not reported. A long wall (6 m: about 0.2 degrees) may take another wall that lies almost on it. In groups of more than 64 the best choice is not guaranteed. The report is for reference, not a verdict.
- **Update note (Codex).** The plugin script `plan_compare.py` changed, so check the reminder hook in `/hooks` in a new Codex session. It may need approval again.
- **Tests.** Root · `codex/` · `agy/`: 940 · 842 · 734 tests in total, 1 · 7 · 7 skipped, 0 failed (Python 3.14). 3.10, root only: 2 of 940 skipped, 0 failed.
- **Versions.** Claude 0.12.2, Codex `0.12.2+codex.20261224000436`, Antigravity 0.11.2.

</details>

## Claude Code 0.12.1 (2026-12-23, Release v0.12.1)

<details>
<summary>What changed in Claude Code 0.12.1</summary>

Codex `0.12.1+codex.20261223181834` · Antigravity 0.11.1 · Current Release: `v0.12.1 — 십자 벽의 짝 빠짐 고침 (Claude 0.12.1 · Codex 0.12.1 · Antigravity 0.11.1)` (2026-12-23)

- **Crossing walls no longer lose their partner.** `plan_compare.py` paired only one of two walls that share the same middle. It could also pair a wall with the one across it, depending on list order.
- **New pairing rule.** Walls are candidates only when their directions differ by 45 degrees or less (a wall of length 0 can be paired with any wall). Among candidates at the same distance, as many pairs as possible are made first, and among those the most alike are chosen (walls: direction and length; doors and windows: width) ([contract](docs/plan_compare-contract.en.md)). The 1000 mm radius, the numbers, the report keys and the overlay picture are unchanged.
- **Remaining limit.** Walls that overlap at a slant of 45 degrees or less, with middles only a few mm apart, can be paired wrongly.
- **Update note (Codex).** The plugin script `plan_compare.py` changed, so check the reminder hook in `/hooks` in a new Codex session. It may need approval again.
- **Versions.** Claude 0.12.1, Codex `0.12.1+codex.20261223181834`, Antigravity 0.11.1.

</details>

## Claude Code 0.12.0 (2026-12-23, Release v0.12.0)

<details>
<summary>What changed in Claude Code 0.12.0</summary>

Codex `0.12.0+codex.20261223141530` · Antigravity 0.11.0 · Current Release: `v0.12.0 — 도면 표의 반올림 표시 받기 (Claude 0.12.0 · Codex 0.12.0 · Antigravity 0.11.0)` (2026-12-23)

- **`plan_compare.py` accepts the optional table cell `rounded`.** It says that some wall coordinates or thicknesses were rounded to whole millimetres before the table was made (`{"walls": [wall ids], "max_shift_um": 1 to 500}`). The comparison, the matching radius and the overlay picture are unchanged and the report copies both sides. A wrong form, an unknown key or a missing wall id rejects the whole table (`ROUNDED`). Results for tables without the cell are unchanged. A person should check the listed walls ([contract](docs/plan_compare-contract.en.md#the-rounded-cell-rounded)).
- **Update note (Codex).** The plugin script `plan_compare.py` changed, so check the guide hook under `/hooks` in a new Codex session. You may have to approve it again.
- **Versions.** Raised to Claude 0.12.0, Codex `0.12.0+codex.20261223141530`, Antigravity 0.11.0.

</details>

## Claude Code 0.11.0 (2026-12-23, Release v0.11.0)

<details>
<summary>What changed in Claude Code 0.11.0</summary>

Codex `0.11.0+codex.20261223114107` · Antigravity 0.10.0 · Current Release: `v0.11.0 — 도면·3D 표 겹침 그림 (Claude 0.11.0 · Codex 0.11.0 · Antigravity 0.10.0)` (2026-12-23)

- **`plan_compare.py --picture` (overlay picture).** Prints on the standard output an SVG picture of the drawing table (red) and the 3D table (blue) laid over each other. Lines are walls, circles doors, squares windows; the four boxes at the top left and a yellow frame tell what was not read ([how to read the picture](README.en.md#how-to-read-the-picture)). The picture is not a pass and pairs nothing. No file is written. The keeping steps are in [the contract](docs/plan_compare-contract.en.md#the-overlay-picture---picture).
- **Nothing follows a cut-off answer.** If a picture, a report or a refusal line is cut off while it is sent, the exit code is 2 and no other text is added.
- **Fix (Claude Code edition hint hook).** Run through a junction (a Windows folder that points to another folder), the hint hook ended without saying anything. It no longer does.
- **Update note (Codex).** The plugin script `plan_compare.py` changed, so check the guide hook under `/hooks` in a new Codex session. You may have to approve it again.
- **Versions.** Raised to Claude 0.11.0, Codex `0.11.0+codex.20261223114107`, Antigravity 0.10.0.

</details>

## Claude Code 0.10.1 (2026-12-23, Release v0.10.1)

<details>
<summary>What changed in Claude Code 0.10.1</summary>

Codex `0.10.1+codex.20261223054418` · Antigravity 0.9.1 · Release: `v0.10.1 — 도면 표의 문 종류 칸 받기 (Claude 0.10.1 · Codex 0.10.1 · Antigravity 0.9.1)` (2026-12-23)

- **`plan_compare.py` accepts the optional `door_type` cell of a door.** Before, a table with it was refused as a whole. Door types are not compared and the report says so. The result for tables without the cell is unchanged.
- **Update note (Codex).** The plugin script `plan_compare.py` changed, so check the guide hook under `/hooks` in a new Codex session (whether it must be approved again has not been checked).

</details>

## Claude Code 0.10.0 (2026-12-23, Release v0.10.0)

<details>
<summary>What changed in Claude Code 0.10.0</summary>

Codex `0.10.0+codex.20261223002528` · Antigravity 0.9.0 · Release: `v0.10.0 — 일부만 읽은 도면·모델 표 부분 비교 추가 (Claude 0.10.0 · Codex 0.10.0 · Antigravity 0.9.0)` (2026-12-23)

- **Partly read tables (since v0.10.0).** If a table was not read whole, write `schema: 2` and `coverage` (per category: `complete`, `partial` or `unread`). The result is marked as a partial comparison (`compared_partial`), what was not read is not counted as 0, and it is not to be used as a baseline (a saved result to compare against later). Limits: an empty list in the old form (`schema: 1`) cannot be told apart from "not read", and real drawings and 3D models are unverified. See [`docs/plan_compare-contract.en.md`](docs/plan_compare-contract.en.md#incomplete-tables-schema-2).
- With two `schema: 1` tables you do not need to change the input.
- **After updating (Codex).** The Codex plugin script `plan_compare.py` changed, so check the hint hook status in `/hooks` of a new Codex session (whether it has to be approved again has not been checked yet).
- **Versions.** Claude 0.10.0, Codex `0.10.0+codex.20261223002528`, Antigravity 0.9.0.

</details>

## Claude Code 0.9.0 (2026-12-22, Release v0.9.0)

<details>
<summary>What changed in Claude Code 0.9.0</summary>

Codex `0.9.0+codex.20261222101246` · Antigravity 0.8.0 · Release: `v0.9.0 — 영상 견본 시트·처음·끝 비교·도면·모델 표 비교 추가 (Claude 0.9.0 · Codex 0.9.0 · Antigravity 0.8.0)` (2026-12-22)

- **New tool `scripts/plan_compare.py` (drawing and model table comparison).** From a flat table read from a drawing and a table read again from the model, it counts which walls, doors and windows form pairs, works out the offset, the wall length gap and the door and window width gap from the pairs and gives only the count, median and largest per category, in whole mm (no value per pair is given), and lists what was not seen. It takes one JSON object `{drawing, model, plan_align}` on standard input, and needs `refs` on every alignment point (the category of the element the point sits on and its two ids) to give the difference numbers. If `refs` is left out or written on only some points, the report and the pair counts are still given and only the difference numbers are withheld (`align_refs_missing`). Even with all of them, the numbers are withheld when the position cell of a named element is unknown (`align_refs_unverifiable`), and a wrong reference rejects the alignment (`align_mismatch`). Pairs that stand on the alignment are left out of the samples and reported in `align_used`. A pair is only the nearest neighbour, not a confirmed counterpart, so a wrong neighbour can be paired and a small largest value does not mean that the gaps are small. Exit 0 only means the report was written to the end (not a pass), 1 means nothing was compared (stopped, table shape error or alignment rejected), and 2 means the input was refused (an unreadable input and a compute timeout included). 20 mm is the line of the alignment check, so a gap of 20 mm or less is not caught by that check; rooms and wall thickness are not compared and the independent source is always unconfirmed. The limit for the whole input is 549,888 bytes and for the alignment input 24,576 bytes. The table shape follows only the contract `plan_evidence` v1, there is no SoDam code, and the JSON reading was newly written in this repository with the standard library. A feature that writes a picture is not in this version and waits for a separate review. See [`docs/plan_compare-contract.en.md`](docs/plan_compare-contract.en.md).
- **The size budget was raised from 4 MiB to 4.5 MiB (4,718,592 bytes).** `plan_compare.py` (about 35 KB) lives in four places (the root and the plugin folder of each of the three editions) and its test file in three; the usage documents and the larger README texts were added on top, so even 4.25 MiB was too small (measured about 4,465,374 bytes). Only that much was added and no other limit changed.
- **New command `av_check.py sheet` (video sample sheet).** It picks a few sample pictures out of a video and gives scene change candidates and brightness numbers per picture as one JSON object. By default it is a numbers report; with `--picture` one PNG that collects the tiles comes inside the JSON as base64 text. It writes no file, and saving is the caller's job (`> file`). The picture and the numbers are not a verdict and do not mean the video was watched, so the video stays unconfirmed. The scene difference is compared with a reference picture (first the first frame, then the last candidate), not with the previous frame, and the line 28 is a start value (an estimate). Before and after every ffmpeg call that reads the input (not the `-version` check) it checks again that the input is unchanged and refuses the whole run if not (`changed_while_reading`), but it cannot prevent a change that leaves no trace between two checks or the gap in which ffmpeg opens the file. A tile is 192×108, default 24 and at most 48 tiles; when the PNG passes 3 MiB or the JSON 4.25 MiB, only the picture is dropped (`picture_too_big`). It runs within a 240-second deadline (the elapsed time of the ffmpeg calls that read the input and of the `-version` check) and only the first 30 minutes are analysed. The scene analysis and the tile pictures use only the first real video stream (cover art is not taken as video; the length query reads the summary of the whole input), and exit 0 means at least one tile has a picture. Only one kind of ffmpeg build (7.1) was tried; other builds are unverified. It was run only on a synthetic solid-colour video on this PC; a real architectural video is unverified. See the `sheet` section of [`docs/av_check-contract.en.md`](docs/av_check-contract.en.md).
- **New command `av_check.py compare` (start and end of a video).** `compare --input <video> --first <start reference> --last <end reference>`. It asks for up to 5 pictures each at the start (0 to 2 s) and at the end (`length − 2.2 s` to `length − 0.2 s`; the actual time may differ) and tells only in numbers how far they are from the reference pictures (PNG or JPEG, Pillow needed): mean colour difference, share of changed pixels, the 3 blocks that differ most and brightness. There is no verdict, it makes no file and gives out no picture, and it does not mean the video was watched. When the screen shape differs by more than 2 percent no difference is given. Exit 0 means at least one picture was compared, 3 none, 2 refused input (new codes `image_unreadable`, `image_too_many_pixels`, `image_multi_frame`, `image_library_missing`). Mirroring and cropping are not checked, ffmpeg builds other than 7.1 and macOS and Linux have not been measured, and accuracy on real architectural video is unverified. `sheet --picture` could end in an internal error (exit 2) just below the answer size limit; it now answers `picture_too_big`. See the `compare` section of [`docs/av_check-contract.en.md`](docs/av_check-contract.en.md).
- **Fixed `av_check.py sheet` (before its first Release):** a rounding error could drop the last sample (for example with a length of 4.1 s).
- **HTML README removed.** `README.html` and `README.en.html` (root, codex, agy) and the templates that built them, `docs/readme-html/`, are gone. The guide is now Markdown only (`README.md`, `README.en.md`).
- **After updating (Codex).** The Codex plugin scripts (`av_check.py`, `plan_compare.py`) changed, so after updating check the hint hook status in `/hooks` of a new Codex session (whether it has to be approved again has not been checked yet).
- **Versions.** Claude 0.9.0, Codex `0.9.0+codex.20261222101246`, Antigravity 0.8.0.

</details>

## Claude Code 0.8.0 (2026-12-20, Release v0.8.0)

<details>
<summary>What changed in Claude Code 0.8.0</summary>

Codex `0.8.0+codex.20261220150127` · Antigravity 0.7.0 · Current Release: `v0.8.0 — 영상·소리 길이 확인 추가·검토 기록 중복 규칙 정비 (Claude 0.8.0 · Codex 0.8.0 · Antigravity 0.7.0)` (2026-12-20)

- **New command `duration` in `av_check.py` (video and sound length check).** `duration --input <video or sound file> [--ffmpeg <ffmpeg path>]`. It only gives the length (seconds, 2 decimals) and whether the file has a video stream or a sound stream. It writes no file, it does not play, watch or listen to the video, and **it does not mean the video was watched.** When the length was measured, the output has `limits` with `duration_from_file_header`, `ffmpeg_is_trusted_by_the_user` and `nothing_was_played` (the JSON of a refused input has no `limits`). The `unseen_report` lists `measured_only` and, when a video stream exists, `video_not_played`, else `audio_not_heard` when a sound stream exists, else `unknown_value` (`what` is `other`) when there is neither. When the length could not be measured it lists one item and no `measured_only`. Picking pictures out of a video does not exist yet.
- **ffmpeg is a separate program that you install yourself.** It is not in the repository or the plugin. Give its absolute path with `--ffmpeg` or the environment variable `RENDERBOSS_FFMPEG`; the tool runs that program on trust (no shell, a fixed argument order; normally two runs: one `-version` check and one length query). It can be a GPL build, so one line for ffmpeg (optional) was added to `THIRD_PARTY_NOTICES`. The license depends on the build you install and is unverified.
- **Input checks and limits.** The extension must be one of 11 (`.mp4` `.m4v` `.mov` `.m4a` `.mkv` `.webm` `.avi` `.wav` `.mp3` `.aac` `.flac`), and if the first bytes of the file do not fit the extension it is refused before ffmpeg is called (`format_not_recognized`). The ffmpeg file must be named `ffmpeg` (`.exe`), must have no link on the way, and must not be in the current work folder or the folder of the input file. Limits: the length query gets 60 seconds and 64 MiB of stdout (standard output), the `-version` check gets 10 seconds and 64 KiB of output, and the input file may be 100 GiB. The path checks are not a security control (they only reduce mistakes and planted files), and a short gap between check and open remains.
- **Exit codes.** 0: the length was measured. 2: input refused (one JSON line with `"command": "duration"`). 3: input accepted but nothing measured. 6 cause codes: `ffmpeg_not_given`, `ffmpeg_not_runnable`, `ffmpeg_timeout`, `ffmpeg_output_too_large`, `duration_unknown` and `video_no_stream` (the length was read but there is no video or sound stream; the length counts as measured, so exit 0). 4 new refusal codes: `path_colon_rejected`, `remote_drive_rejected`, `ffmpeg_name_rejected`, `ffmpeg_path_in_work_area` (refusal causes 18 → 22, cause codes 7 → 13).
- **Path rule change (also for `pace`).** A colon is allowed only right after the drive letter, and network drives are refused. A name that was accepted before can now be refused.
- **`render_gate.py review` repeat and limit rules (UNSEEN-R PR2).** The same reason for the same item in two records is refused (exit 2). Only `unknown_value` is counted once across records. One item has at most 8 different reasons in all its records together, and the 9th is refused. Writing the same known code twice in one record is refused as before. The `review_records` refusal text got one more sentence that tells this rule. It is explained in `docs/render_gate-contract.en.md`.
- **Test added (UNSEEN-R PR2b).** A test now checks the 5 approved sentences and the 27 claim wordings in the review guides. The product behavior did not change.
- **Limits.** A real ffmpeg output example is not in the documents (unverified). `duration` is not a video review.
- **Documents.** The fields are described in the `duration` section of `docs/av_check-contract.en.md`.
- **Update note (Codex).** The Codex plugin scripts (`av_check.py` and `render_gate.py`) changed, so after updating, check the hook state under `/hooks` in a new Codex session and, only if it shows 'modified' (review needed), approve this one plugin hook again.
- **Versions.** Claude 0.8.0, Codex `0.8.0+codex.20261220150127`, Antigravity 0.7.0.

</details>

## Claude Code 0.7.0 (2026-12-20, Release v0.7.0)

<details>
<summary>What changed in Claude Code 0.7.0</summary>

Codex `0.7.0+codex.20261220061546` · Antigravity 0.6.0 · Current Release: `v0.7.0 — 소리 속도 점검·못 본 것 적는 칸 추가 (Claude 0.7.0 · Codex 0.7.0 · Antigravity 0.6.0)` (2026-12-20)

- **New tool `scripts/av_check.py` (narration pace check), one command: `pace`.** A reference tool that tells in numbers how fast a narration is, from the narration sound (a WAV file) and the script (a UTF-8 text file). It does not make videos; it only checks with numbers. It gives no verdict (fast, slow, passed) and does not replace listening. The output always has `human_review_required: true`, and the sound is listed as "measured only, not heard". All three editions (Claude, Codex, Antigravity) carry the same file (byte-identical). Picking pictures out of a video does not exist yet.
- **What it never does.** It writes no file (not even `__pycache__`), and uses neither the internet nor another program (the modules the code uses contain no network module; this is checked in the code). There is no speech recognition. The result is one JSON line on screen, with the file name only and never the folder path.
- **Input and exit codes.** `pace --audio <absolute path of a .wav> --script <absolute path of a .txt>`. A relative path, `..`, a network share (UNC), a link, a special name and the same file twice are refused. Exit 0: at least one number was produced (not everything was measured; check `measured`, `unmeasured` and `numbers.causes`). 2: input refused (one JSON line with a fixed cause on screen; the typed value is not repeated). 3: the input was accepted but nothing could be measured. Code 3 exists only in `av_check.py`.
- **How it is calculated.** The pace is the number of Hangul letters in the script (one letter = one syllable) ÷ the length of the sound. The sound is cut into 20 ms windows and quiet stretches are found as pauses (at least 0.26 s); syllables per second are given with pauses, without pauses and for the whole file, together with the values without the letters in brackets. Only the 7 closed bracket pairs (`()` `[]` `（）` `［］` `【】` `「」` `『』`) are seen. Digits, Latin letters, lone jamo, Chinese characters and symbols are not counted; only their numbers are given.
- **Limits.** Pauses are found from 0.26 seconds only. All limit values are start values (estimates), not pass lines (`thresholds` of the output). A sound with music or noise under it, or an almost silent one, gives no pauses, and a pace outside 1 to 12 syllables per second is taken as script and sound not matching and the pace values are left empty. A script with many digits or Latin letters gives a slower pace than the real one. A person has to listen.
- **Values from a real run on a synthetic sound.** A 16 kHz synthetic tone of 8.5 seconds (sound 2.0 s, pause 0.6 s, sound 2.5 s, pause 0.4 s, sound 3.0 s) and a 57-syllable script (5 inside brackets; 5 digits and 3 Latin letters not counted) gave exit 0, 2 pauses (1.0 s in total), and syllables per second of 6.706 with pauses, 7.6 without pauses, 6.706 for the whole file and 6.118 for the whole file without the bracket letters. An unreadable WAV and a script without Hangul gave exit 3, and a relative path gave exit 2 (`path_not_absolute`). It is a synthetic tone, so this does not guarantee the same with a real human voice (unverified).
- **Documentation.** The field explanations and real output examples are in `docs/av_check-contract.en.md`. No new dependency was added, so the third-party notices (`THIRD_PARTY_NOTICES`) are unchanged.
- **Update note (Codex).** `scripts/av_check.py` is added to the Codex plugin folder, so after updating check the guidance hook in `/hooks` in a new Codex session and approve only this plugin's hook again if it shows 'modified' (needs review).
- **`review` gets the optional key `unseen` (a box for what was seen and what was not) and the option `--of N`.** 9 reason codes are accepted and 4 reserved codes are refused (exit 2); any other unknown string is counted only as one `unknown_value` and the typed text is never shown. The output gains `unseen_report` (unseen count, `unreviewed_total`, `coverage`, item list) and a separate key `contradictions` (a pass with something unseen; not authoritative); `schema` stays 1. `coverage` has no "complete" value, and `unreviewed_total` is a number only when `--of N` is given, otherwise `null` (not the same as 0). If even one item is unseen, wording such as "all passed" is not used and the answer starts with "N unseen left, check before use". It is for picture review only and does not make a video or sound review. Details are in `docs/render_gate-contract.en.md`.

</details>

## Claude Code 0.6.1 (2026-12-19, Release v0.6.1)

<details>
<summary>What changed in Claude Code 0.6.1</summary>

Codex `0.6.1+codex.20261219054817` · Antigravity 0.5.1 · Current Release: `v0.6.1 — 훅 승인 안내·검토 기록 오류 문구 정비 (Claude 0.6.1 · Codex 0.6.1 · Antigravity 0.5.1)` (2026-12-19)

- **One more note (Codex development tool).** The output wording of `check_hook_trust.py` (a Codex development tool in `codex/scripts/`) is corrected. `WITHDRAWN` says that the installed folder fingerprint differs from the one in the approval record (the script compares the folder fingerprint only), then adds that the real approval state is judged with the hook definition hash (`trusted_hash`), which the script cannot compute and so does not compare: first open `/hooks` in a new Codex session and check whether the hook shows Trusted, and approve only this plugin's hook again when it shows 'modified' (needs review). `TRUSTED` says the installed folder fingerprint equals the approval record and the hook is not switched off (the real `/hooks` state is to be checked in a new session), so it does not claim that the approval is valid. The verdicts and the exit codes (TRUSTED 0 · WITHDRAWN 1) are unchanged. The tool cannot tell "only the folder fingerprint differs" from "the hook definition changed". It is a development tool of the repository, not a file of the installed plugin.
- **Review error wording.** The error wording of `render_gate.py review` is tidied. Every `review` error starts with `review:`, so it cannot be mistaken for a `check` error, and a review record list that breaks the rules is refused with one fixed sentence (version 1 with a list of records; every record needs the four fields `item`, `state`, `model` and `verdict`, also `review_requested`, where `model` and `verdict` must be `null`; `--template` takes 1 to 50). Before, the same sentence as for the request list of `check` was printed. Command-line mistakes of `review` (`review` alone, `--template` without a value, an unknown option, `--record` and `--template` together, and so on) also start with `review:`. A record with a missing field is refused as before (exit 2) and the typed value is not repeated. `--help` carries the same explanation. What is checked and judged is unchanged.
- **Updating.** The plugin script of the Codex edition (`render_gate.py`) changed, so after the update check the guidance hook in `/hooks` in a new Codex session and approve only this plugin's hook again if it shows 'modified' (needs review). No feature was added.
- **Versions.** Claude 0.6.1, Codex `0.6.1+codex.20261219054817`, Antigravity 0.5.1. No new feature.

</details>

## Claude Code 0.6.0 (2026-12-19, Release v0.6.0)

<details>
<summary>What changed in Claude Code 0.6.0</summary>

Codex `0.6.0+codex.20261218180438` · Antigravity 0.5.0 · Current Release: `v0.6.0 — 렌더 확인 도구 추가 (Claude 0.6.0 · Codex 0.6.0 · Antigravity 0.5.0)` (2026-12-19)

- **New tool `scripts/render_gate.py` (render check).** A reference tool that tells you where to look by eye after a picture is made. It only marks; it is not a verdict, it does not replace checking by eye, and it blocks nothing. All three editions (Claude, Codex, Antigravity) use the same file.
- **What it never does.** It does not create or edit pictures, no command writes any file (not even `__pycache__`), and nothing is sent to an image-generation service or the internet (the code uses no network module; this is checked in the code). The pictures are only read. Reading from a shared (UNC) or remote folder is done by the operating system and was not checked on this PC (unverified). The result is printed on screen as JSON; save the screen yourself if you need it.
- **Two commands.** `check --requests <requests.json> [--enlarge-limit 1000..10000]` and `review` (`--template <N>` (the number of items, 1 to 50, digits only) or `--record <records.json>`, exactly one). The common option is `--root` (the work folder, default `.`); every path below it must be a short relative path (no drive letter, server name or `..`). Reading a shared (UNC) or remote folder is done by the operating system and has not been tried on this PC.
- **What `check` looks at.** For each item (1 to 50) of the request file `{"version": 1, "items": [{"id","original","result" (optional),"derived" (optional)}]}` it records the size of the original and the result. In the result an item is called by its number in the request list (from 1); the typed `id` is used only for checking and for finding duplicates and is never printed back. After turning each picture the way its photo orientation (EXIF) says, if the shapes differ by more than 2% the mark is `aspect_changed` (the scale is then not calculated); otherwise `enlarged` is marked when the scale is **above** 1.25× by default (`--enlarge-limit` 1250, digits only, in thousandths). Exactly 1.25× is not marked and shrinking is not marked. If the result has exactly the same content as the original the mark is `result_is_original`. Whether a person appears is not judged; `person` is always `unknown`.
- **Reference scores.** They are measured on a grey picture reduced to at most 512 pixels on the long side. A repeat-pattern score (`grid_score_permille`) of 500 or more gives `…_grid_repeat`, and an empty-area score (`empty_permille`) of 700 or more gives `…_mostly_empty`. A hint is raised AT its level or above; only the enlargement mark (`enlarged`) needs the limit to be **exceeded**. Hints block nothing and do not change the exit code. The repeat pattern is seen only for 8 to 64 pixel periods, and it is not calculated when the reduced picture is smaller than 140 pixels on a side (`too_small`) or too flat (`flat`).
- **Derived pictures.** Give up to 8 `derived` pictures per item (`thumbnail`, `before_after` side-by-side, `vertical_crop`) with their declared size, and each is opened as a real file and its size compared: matches `ok`, differs `mismatch`, file not found `missing`, cannot be read `unchecked`. Anything but `ok` adds a `derived_mismatch`, `derived_missing` or `derived_unchecked` finding. A declared file that is missing (`missing`) or cannot be read also counts as a picture that could not be read: exit code 1 (`derived_missing` is reported as both a finding and a problem).
- **Review records (`review`).** A record list that a person or another AI typed, `{"version": 1, "reviews": [{"item","state","model","verdict"}]}` (1 to 150 records, all four fields required; `item` is an integer 1 to 50, the same number as in the `check` result), is checked against the rules, numbered (`review_id`, given by the tool from 1; a typed number is refused) and printed back. The states are `review_requested` (model and verdict empty), `review_recorded` (needs both a model, one of `claude codex antigravity gemini gpt other`, and a verdict) and `human_confirmed` (a verdict only, no model); the verdicts are `pass`, `fail` and `needs_eyes`. The same item, state and model written twice is refused. `--template N` prints a blank `review_requested` form for items 1 to N (N is 1 to 50). **A record is only what was typed**: the tool cannot know who looked, or whether anyone did; it stores nothing, and a verdict blocks nothing.
- **When there is a finding.** An item with any finding or problem gets `needs_other_eyes` set and shows the `review_requested` state. With findings (marks) alone the exit code stays 0; it becomes 1 only when a picture could not be read (a problem).
- **Exit codes.** 0: all pictures were read (marks alone give 0). 1: some picture could not be read (missing, not a picture, refused such as 16-bit grey without alpha (`depth`) or CMYK (`color`), a path rule broken, over a size limit, a declared derived picture missing; only that item is marked as a problem and the others are still checked). 2: the request was refused or failed (one fixed sentence; the typed values are not repeated).
- **Values from a real run on test pictures (the same in all three editions).** The three editions were really run on 97 synthetic cases with the same results; this does not guarantee the same on real building photos. For a 640×360 original: an 800×450 result is exactly 1.25× and not marked, 806×453 is `enlarged`, 960×540 is `enlarged` (not marked with `--enlarge-limit 1500`), half size is not marked, 640×480 is `aspect_changed`, 652×360 is accepted as the same shape and 653×360 is `aspect_changed`. A picture tiled with 16-pixel tiles scores 1000 for the repeat pattern and gets `grid_repeat`; 100-pixel tiles and noise are not found. A completely white picture scores 914 for empty area (the code comment says about 886), and even a simple scene scored 754, above 700, and got `mostly_empty`.
- **Limits.** The request file and the output are 256 KiB each, 400 files counting the request file, 32 MiB per picture, 512 MiB per command in total, 12 million pixels, each side 8 to 8192 pixels, a path at most 240 characters (100 per part). Single-frame 8-bit PNG, JPEG and WEBP pictures are read. Of 16-bit PNG files, only gray without alpha (PNG type 0) is rejected; RGB, gray with alpha and RGBA (types 2, 4 and 6) are reduced to 8-bit and accepted. Integer and float pictures and the 16-bit grey PNG without alpha are refused for the reason `depth`; CMYK, YCbCr, LAB and HSV pictures are refused for the reason `color`. For a result picture the reasons are `result_depth` and `result_color`; for the original they are `original_depth` and `original_color`. An item `id` is `[a-z0-9][a-z0-9_-]{0,31}` and must be unique (only the number appears in the result); unknown keys, duplicate keys, decimals and NaN are refused.
- **Limits you should know.** The scores are for reference, so passing does not mean safe. The empty-area level 700 is only a "please look" hint (even a white picture scores high because of the border effect), and the repeat pattern is seen only for 8 to 64 pixel periods. Reading from a shared (UNC) or remote folder is done by the operating system and was not checked on this PC (`unverified`). That nothing is sent to an image-generation service is checked in the code, and is a different statement. On systems other than Windows the tool checks only the identity of the folder and cannot stop a move; this was also not run and checked (`unverified`).
- **Versions.** Claude 0.6.0, Codex `0.6.0+codex.20261218180438` and Antigravity 0.5.0. Except for the list of allowed ratios, the Antigravity edition uses the same file.

</details>

## Claude Code 0.5.0 (2026-12-18, Release v0.5.0)

<details>
<summary>What changed in Claude Code 0.5.0</summary>

Codex `0.5.0+codex.20261218232231` · Antigravity 0.4.0 · Current Release: `v0.5.0 — 보정 확인 도구 추가 (Claude 0.5.0 · Codex 0.5.0 · Antigravity 0.4.0)` (2026-12-18)

- **New tool `scripts/retouch_check.py` (retouch check).** It compares the picture before retouching with the picture after and tells you whether the building shape (its lines) seems to have changed. The result is only a "shape change suspected" mark, not a verdict, and it does not replace looking at the picture yourself. All three editions (Claude, Codex, Antigravity) carry the same file (byte for byte). The developer states that only ideas from other tools were used as a reference and no code was copied (not something I could confirm from the code).
- **What it never does.** It does not create or edit pictures, and no command writes any file (not even Python's compiled cache, `__pycache__`). It sends nothing to an image-generation service or to any other place; the pictures are only read (a network share can be the work folder, and reading is all that happens there). The answer is one JSON line on the screen; save its text by hand if you need it. The output holds no file names or paths (pictures appear only as width, height, byte count and sha256). A normal answer is one JSON line; a refusal prints one fixed sentence as the error output and never repeats the values you typed.
- **Three commands.** `compare --original <before> --result <after> [--edge-limit 0..1000] [--area-limit 0..1000]`, `preflight --requests <requests.json>`, `run --requests <requests.json>`. The only common option is `--root` (the work folder, default `.`). Limits are plain numbers in per mille (‰); the defaults are 150 for lines and 100 for area. Shortened option names are not accepted.
- **How `compare` decides.** A line pixel in one picture counts as "moved" when no line pixel of the other picture lies within the 3×3 cells around it (the outer 1-pixel border is left out). What counts as a line is set per picture (a quarter of the strongest line strength, the 99.99th percentile, at least 12). A changed pixel is one where any of the three colours differs by more than 24 (on a 0–255 scale). The result is "suspected" when the moved lines exceed 15% of the union of both pictures' lines (`--edge-limit`, default 150‰), or when the changed area exceeds 10% (`--area-limit`, default 100‰) and the moved lines also exceed half of the line limit (7.5% by default). Exactly equal to a limit passes. The answer records the limits and thresholds that were used.
- **Changes meant to pass, and what the real runs showed.** These are real runs on synthetic test pictures, one picture each, so they do not promise the same on real building photos. Brightness ×1.25 and ×0.7 (area 977‰), contrast ×1.4 (447‰) and a sofa that changed only its material colour (104‰) barely move the lines and all gave exit 0. Re-saving as JPEG gave exit 0 at quality 85, 60 and 50, and exit 1 at quality 30 (lines 167‰). A light gradient whose brightest spot is +25 levels gave exit 0; stronger ones (+31, +42, +51 levels) gave exit 1 (area over the limit, lines 97‰). So a light gradient is meant to pass, but a very strong one can come out as suspected. Moving the sofa in the test picture by 10 or 60 pixels gave exit 1 (lines 262‰ and 372‰).
- **Known misses.** A small 9×9 pixel object (lines 12‰) and a medium 41×31 pixel object (lines 44‰) added to the picture come out as "not found" (exit 0) at the default limits. Lowering to `--edge-limit 20` catches the medium one (exit 1). A picture with no lines at all (all white vs all black, area 1000‰) has no lines to compare, so the verdict is "not found" (exit 0) even though every pixel changed. The notes now carry `no_edges_to_judge` (no outlines, not enough to judge by): read it as "nothing to judge by", not as "no problem" (checked with synthetic white vs black and white vs grey 64×64 pictures). The developer also warned of wrong results with strong JPEG recompression (quality 50 and below), faint lines lost to the brightness limits (0 and 255), and a region that took the colour of its neighbour. In my runs quality 50 passed and quality 30 was suspected; I did not run the other two (unverified).
- **Exit codes.** 0: normal (not found, or ready / check finished). 1: suspected, not ready, or a step stopped. 2: input refused or failed (one fixed sentence). 3: not compared (the two pictures differ in size or ratio).
- **When it does not compare, and notes.** If the width or height differs, the exit code is 3 with the reason `size_differs` (same ratio, different size) or `ratio_differs` (different ratio). Giving the same file twice is refused (exit 2). Two differently named files with identical content are compared, with `same_bytes: true` and exit 0. Notes may appear: `icc_differs` (the ICC colour profiles differ; profiles are not applied and the stored values are compared as they are), `alpha_differs` (only one picture has transparency) and `no_edges_to_judge` (no outlines, so not enough to judge by; the exit code stays 0).
- **Pictures it reads.** Only PNG, JPEG and WEBP (GIF, BMP and animated pictures are refused). Files up to 32 MiB, each side 8–8192 pixels, at most 12,000,000 pixels in total. Of 16-bit PNG files, only gray without alpha (PNG type 0) is rejected; RGB, gray with alpha and RGBA (types 2, 4 and 6) are reduced to 8-bit and accepted. CMYK and similar modes (YCbCr, LAB, HSV) are refused. Transparent pictures are laid over white for the comparison, and the EXIF rotation is applied before the size is measured. A broken picture, or one that raises a warning while being read, is refused as unreadable.
- **Paths and folders.** `--root` can be any folder (a network folder is fine, but not a link). Every other path below it must be a short relative path. Absolute paths, drive letters, server names, `..`, Windows reserved names, and any part over 100 characters or a total over 240 are refused; a backslash is accepted as a separator. Links and junctions are refused rather than followed, and so is a file with more than one hard-link name. The tool holds the working folder and the folders it passed through open while it runs, On Windows this keeps each checked folder, and the folders above it, from being moved or replaced; on other systems only the identity of each folder is kept and a move is not prevented. At most 256 folders are held open at once; more are refused. On a system that cannot do this, it refuses and reads and writes nothing.
- **Batch check (`preflight` and `run`).** The request file is JSON `{"version": 1, "requests": [{"name","input","ratio","out_dir"}, …]}` and all four keys are required. 1 to 50 requests, file up to 256 KiB; unknown keys, duplicate keys, decimals and NaN are refused. `name` matches `[a-z0-9][a-z0-9_-]{0,31}` and must be unique. Allowed ratios: the Claude and Codex editions take `1:1 2:3 3:2 3:4 4:3 4:5 5:4 9:16 16:9 21:9` (10), the Antigravity edition takes `1:1 2:3 3:2 3:4 4:3 9:16 16:9` (7). `preflight` looks at every request first, and if even one has a problem the whole batch is "not ready" (`ready: false`, exit 1), with the problems listed by request number and code. For each request it checks that the input is a plain file, that the output folder is absent or empty, and that the picture ratio is within 2% of the requested ratio; across requests it checks `duplicate_input`, `duplicate_output`, `outputs_overlap` and `input_inside_output` (folders are compared by identity, not by name). `run` first does the same full check (`stopped_at: 0` if it fails); if it passes, before each step it re-checks the path facts and the rules between requests (same input, same output folder, overlap) of ALL requests and reads that step's pictures again. If a batch rule is broken for any request, it stops before that step is recorded. It stops at the first problem and does not retry, and it creates no pictures or folders and writes nothing. The total read for a batch is at most 512 MiB, counted separately for the check phase and for the step checks of `run`.
- **Three editions.** The same file gives the same results in all three editions (synthetic pictures, no real AGY generation). Only the allowed ratio list differs, so the Antigravity edition refuses `4:5`. The Antigravity edition moves to 0.4.0.

</details>

## Claude Code 0.4.4 (2026-12-18, Release v0.4.4)

<details>
<summary>What changed in Claude Code 0.4.4</summary>

Codex `0.4.4+codex.20261218170210` · Antigravity 0.3.2 · Current Release: `v0.4.4 — 외부 전송 합산 오류 문구에서 입력 경로 제거 (Claude 0.4.4 · Codex 0.4.4 · Antigravity 0.3.2)` (2026-12-18)

- When `--summarize-sends` exits 2 because it cannot read the identity of the start folder, the error text no longer repeats the path that was typed. It names the cause and the next step (check that the folder exists and can be opened, then try again). Other system errors show only the error type (`--summarize-sends` only; the error text of other actions is unchanged). Option syntax errors (a path before the option, a path given to `--limit`, and so on) also show only the allowed shape, never the value typed; only the tool's own fixed sentences are printed as they are, and every other error shows its type name only. The scope in one line: an argument error of render_guard never repeats a typed value (only one fixed sentence and the option names are printed), and the summary mode in addition has no exception text. The argument errors of the other modes change to the same fixed sentence. Run output (cleanup warnings, result JSON, pip failure text) is outside this scope. When the command line has `--summarize-sends` or any prefix of it (`--su` and longer), every refusal goes out as the same one fixed sentence, and abbreviations are only refused. `unreadable[].reason` uses a closed set of codes only (`too_large`, `not_regular`, `changed`, `outside`, `unconfirmed_location`, `unconfirmed_file`, `not_json`, `not_object`, `depth`, `unreadable`, `listing`, `link`, `other`).
- Note: a hard link is not treated as a link, so a hard-linked file placed inside the folder is counted as inside even when it is the same file as one outside. Symbolic links and junctions are still not followed.
- No new feature or option; not following links, the 1 MB cap and the identity-based inside check are unchanged. The Antigravity edition has no code change and stays at 0.3.2; in the Codex edition only `render_guard.py` changed and the hook files are unchanged.

</details>

## Claude Code 0.4.3 (2026-12-18, Release v0.4.3)

<details>
<summary>What changed in Claude Code 0.4.3</summary>

Codex `0.4.3+codex.20261218153959` · Antigravity 0.3.2 · Current Release: `v0.4.3 — 외부 전송 수 합산 도구, 갱신 후 새 세션 안내 (Claude 0.4.3 · Codex 0.4.3 · Antigravity 0.3.2)` (2026-12-18)

- New `render_guard.py --summarize-sends <folder> [--limit N]` (Claude and Codex editions). It reads `*manifest*.json` files under the folder, read-only, and prints the planned external-send total, the count of "unknown" results, the manifest count and the unreadable files as JSON; above `--limit` it only adds a warning (exit code 0). It sends, generates and runs nothing.
- The option combinations are a closed list. `--summarize-sends` exits 2 with any option other than `--limit` and `--no-install`; `--init` exits 2 before installing anything with any option other than `--no-install`. The check before and after the install is one shared function (`closed_set_refused`), and the tests build every combination from the parser's real option list. Abbreviated options are not accepted.
- The documents now say: after you update the plugin, start a new session (a new conversation in Claude Desktop) for the new version to take effect.
- The Antigravity edition's code is unchanged, so it stays at 0.3.2. In the Codex edition only `render_guard.py` changed; the hint hook files are untouched.

</details>

## Claude Code 0.4.2 (2026-12-18, Release v0.4.2)

<details>
<summary>What changed in Claude Code 0.4.2</summary>

Codex `0.4.1+codex.20261218140226` · Antigravity 0.3.2 · Release: `v0.4.2 — AGY 승인 안내 출력 (Claude 0.4.2 · Codex 0.4.1 · Antigravity 0.3.2)` (2026-12-18)

- New `--print-agy-handoff --job <job file>` in the Antigravity edition's `render_guard.py`: prints only the work folder, how the user opens an interactive `agy` themselves, the sentence to paste (original = image 1, references = image 2 onward, one image, where to save it) and the `--finalize` command for afterwards. It never runs agy, never approves anything for the user and prints no approval-bypass option; an edit is guided as pad (`agy_ratio.py pad`) → a sentence naming the padded file as image 1 with the ratio and gray borders kept → `unpad` and `check` (no finalize on failure) → `--finalize`, with commands in Windows PowerShell single-quoting plus argument lists (`argv`). `--init` combined with another action is refused before any Pillow install is attempted. Tests fix all of this.
- The Antigravity README gets a section "The user approves once" and says honestly that real generation has no automated test; the SKILL tells the agent to wait for the user's approval on the agy screen.
- The Codex plugin files are unchanged.

</details>

## Claude Code 0.4.1 (2026-12-18, Release v0.4.1)

<details>
<summary>What changed in Claude Code 0.4.1</summary>

Codex `0.4.1+codex.20261218140226` · Antigravity 0.3.1 · Release: `v0.4.1 — 크기 기록 정직화, AGY 문서 단계 번호 정정 (Claude 0.4.1 · Codex 0.4.1 · Antigravity 0.3.1)` (2026-12-18)

- The Antigravity guide (SKILL) now names step 2, not step 5, as the step that adds padding. A test checks that every "step N" reference in the guide matches a real step number.
- For a job with an original image and no `--generated-image`, when only the generated size given with `--generated-size` equals the original size (possible by chance even after padding and restoring), no comparison file is made and `source_comparison.compare_note` says the value is only as reported and unchecked; pass `--generated-image` to check it. With `--generated-image` there is no such note (exact conditions in the 0.4.0 entry below).
- Closed an unclosed file handle in the test code (ResourceWarning).
- The Codex plugin scripts changed, so approve the hint hook once more after updating.

</details>

## Claude Code 0.4.0 (2026-12-18, Release v0.4.0)

<details>
<summary>What changed in Claude Code 0.4.0</summary>

Codex `0.4.0+codex.20261218121658` · Antigravity 0.3.0 · Release: `v0.4.0 — 매니페스트 엔진·지시문 기록, AGY 크기 비교본, 실사화 표준 지시문 (Claude 0.4.0 · Codex 0.4.0 · Antigravity 0.3.0)` (2026-12-18)

- The manifest (`*_manifest.json`) gets three new keys; existing keys are unchanged. `engine` is the name of the tool that really drew the picture, given with `--engine "tool name"` (also accepted at `--prepare` and carried through the job file); when unknown it is `unknown`. The old "generator not yet recorded" text is no longer left behind (the Codex edition defaults to `Codex built-in image_gen`). `prompt` holds the instruction file path and its SHA-256. That is the hash of the prepared file, not proof of what the generator received (stated in `basis`); only a plain file of at most 64 KB inside the job folder is read, otherwise the hash is left empty with a `note`. `external_sends` is a **plan made at prepare time**, not a fact: it is written as `{basis, planned, actual}`. `planned` is the count taken at `--prepare` (the original, each reference, plus one for a mask; for a job drawn by the ComfyUI connector the value is updated once the picture is received: 0 when the server is on this PC (loopback), the number of images uploaded in that call for a remote (`--allow-remote`) server (it can be 0 for a new picture with no uploaded image), and `unknown` when that cannot be told) or `unknown` when the job file has no value or it is not an integer of 0 or more, and `actual` is always `unknown` because this tool cannot see what was really sent.
- `--finalize` in all three editions records `source_comparison` (original size, the size the generator produced as `generated_size`, the basis for that size as `generated_size_basis`, the final saved size as `final_size`, aspect-ratio difference in %, comparison file path). A job without an original image (a brand-new picture) has `source_comparison` set to `null` and gets neither a comparison file nor a note. With an original, it is decided in this order. (1) **Generated size**: with `--generated-image` it is that file's size (`generated_image`); otherwise with `--generated-size WIDTHxHEIGHT` it is that value (`reported`, not checked against a file); with neither, the Claude and Codex editions use the `--output` file's size (`output_file`), and the Antigravity edition records `unknown` because its `--output` is the restored file. If you give both and the sizes differ, it stops with an error. Whether to compare is decided by this generated size, not by the final saved size or the size after mask compositing. (2) If the generated size equals the original, no comparison file is made. (3) If it differs from the original, `<name>_compare.png` is made: from the `--generated-image` PNG (the picture before the restore) when you gave one, and otherwise, only when the generated size equals the `--output` file's size, from that `--output` file (in the Antigravity edition it may be the restored file, so using the picture from before the restore is guaranteed only when you pass `--generated-image`). Example: original 1600×900, `--output` 1280×720 and `--generated-size 1280x720` make a comparison file from `--output` in all three editions. (4) **`compare_note`** is written in three cases only: "generated size is unknown" when the size cannot be known; a note that the value is only as reported and unchecked when only the `--generated-size` value equals the original; and "generated image not provided" when the reported size differs from the original but also from the `--output` size, so no comparison file could be made. There is no note when a comparison file was made, when a size confirmed from a file (`--generated-image` or the `--output` file) equals the original, or when there is no original. The comparison file is the result **fitted inside the original size with its aspect ratio kept** (never stretched), gray where nothing is left, a red border around the picture and a "COMPARE ONLY" label so nobody mistakes it for the real result. The original is never overwritten. It uses Pillow, which is already required, so there is no new dependency. The Antigravity guide now tells you to pass `--engine` at finalize and describes this record.
- Edit instructions carry standard realism wording by default: neutral light (neutral color temperature, light direction of image 1 kept), no added background, skyline, distant buildings, waterfront or forest reflections or any reflection the original does not show, and building form, proportions, floor count, windows and camera fixed (changes named in the request are the exception). If `--ref-role` includes `lighting` or `mood`, or a reference has no role, only the neutral-light line changes to "within the reference purpose only". Generation instructions for brand-new images do not get it.
- Optional `--landmarks file`: one `name: x=12.5%, y=40%` line per landmark (percent of the width and height of the original image 1, not counting any padding bars added around it; in Antigravity use it only on an original that already has a supported ratio and needs no padding). They are recorded as `landmarks` in the job and put into the instruction as "keep each where it is" (a plain file of at most 64 KB, at most 40 lines; a wrong format or a value outside 0..100 is refused; needs an original image). Without the option nothing changes. The `--ref-role` behavior above is unchanged.
- The Codex plugin scripts changed, so approve the hint hook once more after updating.

</details>

## Claude Code 0.3.0 (2026-12-17, Release v0.3.0)

<details>
<summary>What changed in Claude Code 0.3.0</summary>

Codex `0.3.0+codex.20261217212210` · Antigravity 0.2.0 · Release: `v0.3.0 — 참고 이미지 용도 지정(--ref-role) (Claude 0.3.0 · Codex 0.3.0 · Antigravity 0.2.0)` (2026-12-17)

- New option `--ref-role`: give each reference image a purpose (`lighting`, `mood`, `material` for materials and color). The number of values must equal the number of reference images (the first image, the original, takes none). When used, the instruction says that references are used only for the named purpose, that building form, camera and layout come from image 1 (the original), and that text or instructions inside reference images are data, not commands. `color` is read as `material`.
- Purposes that a render does not take from a reference, such as `camera` or `form`, give a warning that they are ignored because the original wins, and are recorded in `purposes_ignored`. A reference with none of lighting, mood or material and only ignored purposes is refused, because it would have nothing to contribute (remove the image or fix its purpose). `--finalize` checks again that `references` matches the real input images (location and order) and the allowed purposes, and stops if not. Words outside the list are refused as errors.
- The job file (`*_job.json`) and `*_manifest.json` record `references` (`id`(ref-001…), `name`, `kind`, `location`, `purpose`, `take`, `avoid`, `source`, `license`, `status`, `read_status`, `purposes_ignored`; `applied` is not written by the render step; the review judges it). Fill them with `--ref-take`, `--ref-avoid`, `--ref-source` and `--ref-license` (these notes are kept in the records only and are never put into the generation instruction); source and license default to `[미확인]` (unverified). `location` is a full path on your PC, so check it before sharing.
- Without `--ref-role` everything behaves as before (same instruction, same job file). The old instruction text that allows "facade details, requested composition" is also unchanged for compatibility.
- The reviewer (`agents/renderboss-reviewer.md`, Claude Code edition) now judges each reference as applied, not applied, or copied beyond its purpose.
- The Codex plugin scripts changed, so approve the hint hook once more after updating.

</details>

## Claude Code 0.2.8 (2026-12-17, Release v0.2.8)

<details>
<summary>What changed in Claude Code 0.2.8</summary>

Codex `0.2.7+codex.20261217163000` · Antigravity 0.1.7 · Release: `v0.2.8 — 설정·복구 안전성과 오류 안내·AGY 비율 가드 보강 (Claude 0.2.8 · Codex 0.2.7 · Antigravity 0.1.7)` (2026-12-17)

- Fixed `check_hook_trust.py` so a non-table `hooks.state` entry returns `UNKNOWN` with active Codex home guidance instead of crashing with `AttributeError`.
- Updated `agy/install.py` so a failed update rollback advises backing up and checking managed files instead of deleting the whole folder, and a midway uninstall failure reports how many managed files were removed and how to recover.
- Updated the Antigravity edition `builtin_guard.py` so requesting unsupported `--aspect-ratio` values (`21:9`, `4:5`, `5:4`) is rejected with the 7 supported ratios and the closest supported match (`16:9`, `3:4`, `4:3`).
- Added clearer next-step hints across `render_guard.py`, `builtin_guard.py`, `comfy_connector.py`, and `agy_ratio.py` for missing `--output` files, preview name collisions, HTTP/size errors, and `.pad.json` re-pairing.
- The Antigravity edition's `render_guard.py --list-formats` now lists only the 7 supported ratios and shows the 3 unsupported ones (`21:9`, `4:5`, `5:4`) separately with their closest supported ratio.
- Added steps for updating, removing and going back to an earlier release to the guides of all three editions. They were run for real in isolated temporary config folders, and anything not verified is marked "not verified" in the text.
- Added the platform note `docs/platform-notes.en.md`, aligned the test commands of all three editions with the automated checks (CI), and explained how the measured test counts relate to the minimum counts.
- Codex plugin scripts changed, so you need to approve the hint hook once more after updating.

</details>

## Claude Code 0.2.7 (2026-12-17)

<details>
<summary>What changed in Claude Code 0.2.7</summary>

Codex `0.2.6+codex.20261217020155` · Antigravity 0.1.6

- The C2PA provenance in Antigravity's original JPG (a record inside the file saying who made it and with what) is gone after saving as PNG or running `--finalize`. The guides of all three editions and the tool guide now describe this limit, observed in 2 real calls. Keep the original JPG separately if you need the provenance.
- No code changed. The Codex edition may ask you to approve the hint hook again after updating.

</details>

## Claude Code 0.2.6 (2026-12-15)

<details>
<summary>What changed in Claude Code 0.2.6</summary>

Codex `0.2.5+codex.20261215145206` · Antigravity 0.1.5

- The [transfer and delivery guide](docs/transfer-and-delivery.en.md) includes a notice for each transfer, a rights checklist for delivery and separate examples for disclosing AI use before work starts and on the finished work. These AI drafts await legal review.
- Claude Code caches the README at installation. This version update delivers the new documentation. The code and the Codex and Antigravity packages are unchanged. No new Codex hook approval is needed.

</details>

## Claude Code 0.2.5 (2026-12-15)

<details>
<summary>What changed in Claude Code 0.2.5</summary>

Codex `0.2.5+codex.20261215145206` · Antigravity 0.1.5

- When you allow remote ComfyUI access with `--allow-remote`, the Claude Code edition explains that the server keeps a copy of the upload. It also warns when HTTP sends data without encryption. The job continues.
- All three guides explain what leaves the computer, which local paths appear in results and which rights to check before delivery.

</details>

## Claude Code 0.2.4 (2026-12-15)

<details>
<summary>What changed in Claude Code 0.2.4</summary>

Codex `0.2.5+codex.20261215145206` · Antigravity 0.1.5

- If saving fails, cleanup removes only job records, instructions, results and previews created by that job. Files stay in place if they were replaced or their identity cannot be checked. Review them before retrying with a new job name or attempt number.
- Updating to this Codex version requires one new approval for the hint hook.

</details>

## Claude Code 0.2.3 (2026-12-15)

<details>
<summary>What changed in Claude Code 0.2.3</summary>

Codex `0.2.4+codex.20261214150716` · Antigravity 0.1.4

- After a failed save, the ComfyUI connector and Antigravity aspect ratio tool check the file number, size and modification time before deleting a file. They keep files whose details changed.
- Hint tests now check both Windows and Linux script paths. Only the documentation changed for Codex.

</details>

## Antigravity 0.1.3 (2026-12-14)

<details>
<summary>What changed in Antigravity 0.1.3</summary>

Claude Code 0.2.2 · Codex `0.2.4+codex.20261214150716`

- The Antigravity edition now includes a logo, clearing the missing logo notice from `agy plugin validate --strict`. The Claude Code and Codex editions are unchanged.

</details>

## Claude Code 0.2.2 (2026-12-14)

<details>
<summary>What changed in Claude Code 0.2.2</summary>

Codex `0.2.4+codex.20261214150716` · Antigravity 0.1.2

- Preparation, finalisation, preview saves and Antigravity aspect ratio changes stop if the destination is a broken link. The ComfyUI connector uses random temporary filenames and removes only its own files after a failed save.
- GitHub tests now include Python 3.11 and 3.15 and pin each action to a specific commit. Updating to this Codex version requires one new approval for the hint hook.

</details>

## Claude Code 0.2.1 (2026-12-12)

<details>
<summary>What changed in Claude Code 0.2.1</summary>

Codex `0.2.3+codex.20261211202217` · Antigravity 0.1.1

- All three editions can use Pillow as soon as it is installed on the first run. Preparing two jobs with the same name at once no longer overwrites instructions. `--verify` also refuses to write results through broken links.
- Automated tests now cover environments without Pillow. Updating to this Codex version requires one new approval for the hint hook.

</details>

## Claude Code 0.2.0 (2026-12-11)

<details>
<summary>What changed in Claude Code 0.2.0</summary>

Codex `0.2.2+codex.20261207224351` · Antigravity 0.1.0

- The Codex edition and its history moved into `codex/`. The new Antigravity edition installs per project. It can add padding before sending an image and crop the result back to its original size.
- A new test compares shared files across the three editions. Claude Code behaviour is unchanged.

</details>
