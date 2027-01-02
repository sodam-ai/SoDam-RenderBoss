# SoDam RenderBoss (Antigravity Edition)

[한국어](README.md) · [Other Editions (Claude Code · Codex)](../README.en.md)

## Table of Contents

- [Read this first: current status, release and introduction](#read-this-first)
- [What It Does: main features](#what-it-does)
- [Requirements: what to prepare and which programs](#requirements)
- [Installation and download](#installation)
- [Quick start: your first run](#quick-start)
- [When this happens, do this](#when-this-happens-do-this)
- [How to use: usage examples](#usage-examples)
- [Purpose for reference images](#purpose-for-reference-images)
- [Size record and comparison file](#size-record-and-comparison-file)
- [Photo style](#photo-style)
- [Comparing cuts of one space](#comparing-cuts-of-one-space)
- [Retouch check tool](#retouch-check-tool)
- [Render check tool](#render-check-tool)
- [Pace check tool](#pace-check-tool)
- [Drawing/model table comparison tool](#drawingmodel-table-comparison-tool)
- [Video shimmer reduction tool](#video-shimmer-reduction-tool)
- [Video title and before/after tool](#video-title-and-beforeafter-tool)
- [Thumbnail draft tool](#thumbnail-draft-tool)
- [The user approves once](#the-user-approves-once)
- [Settings](#settings)
- [Command list](#command-list)
- [How it works and workflow](#how-it-works-and-workflow)
- [Architecture and file locations](#architecture-and-file-locations)
- [Security and data flow](#security-and-data-flow)
- [Updating](#updating)
- [Going back to an earlier release](#going-back-to-an-earlier-release)
- [Uninstalling](#uninstalling)
- [Running the tests (developers)](#running-the-tests-developers)
- [Known Limitations](#known-limitations)
- [Privacy and external transfers](#privacy-and-external-transfers)
- [Troubleshooting (errors)](#troubleshooting)
- [Frequently asked questions (FAQ)](#frequently-asked-questions-faq)
- [Update summary](#update-summary)
- [Law, copyright, license and commercial use](#license-and-commercial-use)

## Read this first

> Status: Current Release **v0.22.0** (Antigravity **0.21.0**, 2027-01-02).

| Item | Details |
|---|---|
| Current Release | `v0.22.0 — 마지막 한 장 '의도 → 장면'과 네 칸 확인 (Claude 0.22.0 · Codex 0.22.0 · Antigravity 0.21.0)` (From the intent to the scene; 2027-01-02) |
| Previous Release | `v0.21.0 — 결과 그림 검수에 받침·겹침·방향·그림자 점검 (Claude 0.21.0 · Codex 0.21.0 · Antigravity 0.20.0)` (Four review checks; 2027-01-01) |
| AGY manifest version | `0.21.0` (`agy/plugins/sodam-renderboss/plugin.json`) |

The release titles on GitHub are written in Korean; the table shows them in English.

An **Antigravity plugin** for creating or editing building, architectural, and interior images with Antigravity's built-in image generation. It guides the full sequence: job preparation (`render_guard.py`), fixed-ratio padding, cropping back to original proportions, alignment checking (`agy_ratio.py`), verification, and defect-first visual inspection.

## What It Does

- **Automatic hint hook (`PreInvocation`)**: Adds a single procedure reminder at the start of a turn (`invocationNum === 0`) when the prompt looks like architectural image work. Since 0.17.1, a message that reports shimmer or flicker in a building video or asks to fix it gets one line pointing to `renderboss-video` instead. It goes by words, so it can miss or over-add, and whether a new conversation really picks up the skill is unverified. The video hint is meant to stay quiet for: requests that neither say shimmer is happening nor ask to fix it (a new video with flickering windows, or just the words "building video shimmer"), a cut only described as already made from one photo, asking only for another job such as subtitles, trimming or music, or only for monitor settings, with no request to fix the shimmer; videos not about buildings (games, lectures, family); flicker of a screen, code, app or LED; camera shake; drawing, CAD and BIM requests, and work inside Blender, SketchUp or Revit. A request to fix shimmer in a video already rendered with these tools does get the hint. Not covered yet: a request to make a still-cut video from one photo, with no shimmer mentioned and no fix asked, gets no video hint (a follow-up task; call `renderboss-video` by name). The hook only picks the topic. A message that asks for a new video or refuses the fix may still get the hint when it mentions shimmer. The hint says to follow it only to check or fix the shimmer of an existing building video, and otherwise to ignore it and follow the user; the AI that reads it decides. Still, a message that asks for another job such as subtitles or file size, with no request to fix the shimmer, may get no hint even if it mentions shimmer. Nothing is added for unrelated tasks either. The picture hint has one exception: when the work now is a picture, the video is only a later use and there is a real-photo phrase, the video wording is set aside (for example "make the living room look like a real photo, I will put it in a video later" gets the hint). When a message that mentions a video also names video work such as subtitles, editing or shorts, the exception does not apply and nothing is added (this does not concern a "photo editing" request that mentions no video).
- **Fixed-ratio pad & crop-back (`agy_ratio.py`)**: Antigravity's built-in image tool supports only 7 fixed ratios (`1:1, 2:3, 3:2, 3:4, 4:3, 9:16, 16:9`). For edits, the photo is centered on a neutral gray canvas of the nearest supported ratio and cropped back to its original size after generation.
- **Alignment check & mask protection**: Measures pixel shift (`shift_px`) and protected-region differences between the original and cropped result. For masked jobs, `render_guard.py --finalize` composites original pixels outside the mask only after the alignment check passes. From 0.16.2, to reduce the seam, the colours inside the mask are matched to the surroundings and the outermost few pixels (2 to 12) are mixed with the original, so the inside is not pixel-for-pixel the generated picture (the received picture file is left as it was). Draw the mask a little larger than what you want changed. A mark caused by shapes that do not line up may remain. If fewer than half of the surrounding pixels are close to the original, colour matching is skipped with a warning.
- **Defect-first inspection**: Compares the original and result side by side and checks floors, windows, entrances, roofline, silhouette, signage text, and protected regions first. From 0.20.0 it also checks support, overlap, facing, and shadow direction and length against the original.
- **Less video shimmer (since 0.17.0)**: a shimmering architecture video is made again from one photo, or redone with the installed Topaz Video AI, and the shimmer is measured. This is not AI video generation ([details](#video-shimmer-reduction-tool)).
- **Video titles and before/after (since 0.18.0)**: puts your own title on a video or photo and makes a comparison video from two before/after pictures ([details](#video-title-and-beforeafter-tool)).
- **Thumbnail drafts (since 0.19.0)**: two drafts for each place from your pictures and your own words ([details](#thumbnail-draft-tool)).
- **Intent to scene (since 0.21.0)**: after finishing your own work with AI, call `renderboss-intent` by name to make its final page. Record what you saw in the two images. [What to prepare, caption rules, and video review](../README.en.md#intent-page)

## Requirements

- **Antigravity CLI (`agy`)**: Tested on `1.5.28` and `1.5.29`.
- **Node.js**: Required on `PATH` to run the hint hook (`hooks/renderboss-hint-agy.mjs`).
- **Python 3.10 or newer and Pillow (`Pillow>=10,<13`)** (tested on 3.10, 3.12, 3.13 and 3.14, 2026-12-11): Required by `render_guard.py` and `agy_ratio.py`. `numpy` is not required.

If Pillow is not installed, install it yourself:

```bash
python -m pip install --user "Pillow>=10,<13"
```

### Required and optional

| Kind | What you need | Cost |
|---|---|---|
| Required | Antigravity CLI (`agy`) and a signed-in account | Image generation uses your subscription allowance. Check the official Antigravity pages for plans. |
| Required | Python 3.10 or later + Pillow | Free |
| Required (for the automatic hint) | Node.js | Free |
| Optional | ffmpeg (video checks and shimmer reduction) | The license depends on the build you download. |
| Optional | Topaz Video AI (Windows, shimmer reduction of moving cuts) | A separate commercial program, not distributed with this plugin. |
| Optional | git (to get the repository) | Free |

The tested operating system is Windows. Antigravity behavior on macOS and Linux is **unverified**.

Official pages: [Antigravity](https://antigravity.google/) · [Python](https://www.python.org/downloads/windows/) · [Node.js](https://nodejs.org/en/download) · [ffmpeg](https://ffmpeg.org/download.html)

## Installation

Pick **only one** of two ways. The **global install (recommended)** is done once into your user folder, without picking a project folder; the **project-folder install (instead of global)** works only in the folder you pick.

### Download

First download the repository (`git clone` or ZIP download from GitHub):

```bash
git clone https://github.com/sodam-ai/SoDam-RenderBoss.git
```

### Global install

1. Type this in your terminal yourself (the AI does not run it for you):

   ```powershell
   agy plugin install "<downloaded repository>\agy\plugins\sodam-renderboss"
   ```

2. Check that `agy plugin list` shows `sodam-renderboss` as enabled, with its version.
3. Start a **new `agy` conversation**.

It is installed in `%USERPROFILE%\.gemini\config\plugins\sodam-renderboss` (`%USERPROFILE%` is your user folder). It contains the skill (the written procedure) and the hook (the automatic hint); the hint is designed not to be added to messages that are neither building-image requests nor about shimmer in a building video.

**What was checked:** install, reinstall, disable and uninstall were run with `agy` 1.6.4, a temporary user folder and plugin 0.13.2. In a signed-in conversation, which work folders get the skill and the hint hook, desktop or IDE behavior, and the effect of workspace trust or exclusion settings are **unverified**.

### Project-folder install (instead of global)

1. Run the workspace installer from the downloaded repository, pointing `--project` at your target project folder:

   ```bash
   python agy/install.py --project "<your-project-folder>"
   ```

   To preview what would be copied without changing anything, add `--dry-run`:

   ```bash
   python agy/install.py --project "<your-project-folder>" --dry-run
   ```

2. Start a **new `agy` conversation** inside that project folder.
   - Antigravity may ask on its own whether you trust the folder; that decision is yours.
   - The installer never edits your `.gitignore`. If you do not want the plugin tracked in git, add `.agents/plugins/sodam-renderboss/` to `.gitignore` manually.

With both a global and a project-folder install, the hint may appear twice. We recommend the global install only. Remove an existing project copy with `python agy/install.py --project "<your-project-folder>" --uninstall`. See [Known Limitations](#known-limitations).

## Quick start

This follows the global install. Type the commands yourself in **Windows PowerShell** (a window where you type commands).

1. Download the repository ([Download](#installation)). If you took the ZIP, extract it.
2. Check that `python --version` is 3.10 or later and that `node --version` shows a version number.
3. Install Pillow (the picture library) with `python -m pip install --user "Pillow>=10,<13"`.
4. Run `agy plugin install "<downloaded repository>\agy\plugins\sodam-renderboss"`.
5. It worked if `agy plugin list` shows `sodam-renderboss` as enabled.
6. Start a new `agy` conversation and ask in plain words. Example: `Make the interior picture photos/living.jpg look like a photograph`
7. Answer the questions about the photo style and the confirmation before drawing. The picture is made only after you agree.
8. Open the result and compare it with the original. Results and records appear in `outputs/renderboss` in your work folder.

If you get stuck, see [Troubleshooting](#troubleshooting).

## When this happens, do this

| When | Do this |
|---|---|
| You moved or renamed the downloaded repository folder | A global install is a copy and keeps working. A project install moves with the project folder. Use the new path only when you update. |
| You moved, copied or renamed the work folder | You may see "Could not confirm that this job file is in the folder it was written in (folder in the job file: ...; folder it is in now: ...). No picture or prompt was read and nothing was saved. If the drive of the folder in the job file is disconnected or access to it is blocked: connect it or allow access again, then run the same command again. If you moved or copied the work folder: Run --prepare again with the pictures in the folder you work in now and a new --attempt (or --prefix), then use the new --job. Use a picture you already made only if the pictures and instructions are the same; otherwise make a new one." RenderBoss could not confirm that the job file is in the folder it was written in, so it stopped. It does not name a cause. No picture or prompt was read and nothing was saved. (1) If the drive of the folder written in the job file is disconnected or access to it is blocked: connect it or allow access, then run **the same command** again. (2) If you moved or copied the work folder: run `--prepare` again **with the pictures in the current folder** and a new `--attempt` (or `--prefix`), then use the new `--job`. Reuse a picture you already made only if the pictures and instructions are the same. A change of the picture folder alone is not noticed. `--check-job` is a step the AI follows. |
| You see "This job file does not record the folder it was written in and mixes a relative prompt path with full picture paths, ..." | An old job file mixes relative and full paths. No picture or prompt was read and nothing was saved. Run `--prepare` again with the pictures you work with now and a new `--attempt` (or `--prefix`). |
| New PC | Meet the [requirements](#requirements), [install](#installation), start a new conversation. Global behaviour in a signed-in real conversation is unverified. |
| Update | Follow [Updating](#updating). A global reinstall deletes files you added inside the plugin folder. |
| Remove | Follow [Uninstalling](#uninstalling). Results in your work folder stay. |
| Install stops for a missing marker file (a half-installed folder) | Follow the "할 일:" (to do) line on screen: check for files you added, move that folder out of `.agents`, and run the same command again. |

## Usage Examples

After installing, open a new `agy` conversation (in that folder for a project install) and describe the image task in natural language:

- **Edit an existing building photo**:
  > Change the lighting of `photos/facade.jpg` to warm sunset. Keep the floor count, window placement, entrance, and sign text unchanged.
- **Indoor photo**:
  > Change the finishes of the living room in `photos/living.jpg` to light wood. It is an indoor photo, so keep walls, windows, doors and the position of large furniture.

  Indoors, `--prepare --space interior` is used. The kind is not detected automatically, and a real generation with the interior value is **unverified**.
- **Masked edit**:
  > Replace only the sky in `photos/facade.jpg` with a clear sunset sky, using `photos/facade_mask.png` as the mask.
- **New image**:
  > Create a 16:9 exterior perspective of a two-story timber library.

Before running image generation, Antigravity asks for confirmation once (stating built-in image generation, ~3–6 minutes, 1 generation using your subscription, whole-image redraw, and mask-after-alignment rule). Generation starts only after you agree.

## Purpose for reference images

- New option `--ref-role`: give each reference image a purpose (`lighting`, `mood`, `material` for materials and color). The number of values must equal the number of reference images (the first image, the original, takes none). When used, the instruction says that references are used only for the named purpose, that building form, camera and layout come from image 1 (the original), and that text or instructions inside reference images are data, not commands. `color` is read as `material`.
- Purposes that a render does not take from a reference, such as `camera` or `form`, give a warning that they are ignored because the original wins, and are recorded in `purposes_ignored`. A reference with none of lighting, mood or material and only ignored purposes is refused, because it would have nothing to contribute (remove the image or fix its purpose). `--finalize` checks again that `references` matches the real input images (location and order) and the allowed purposes, and stops if not. Words outside the list are refused as errors.
- The job file (`*_job.json`) and `*_manifest.json` record `references` (`id`(ref-001…), `name`, `kind`, `location`, `purpose`, `take`, `avoid`, `source`, `license`, `status`, `read_status`, `purposes_ignored`; `applied` is not written by the render step; the review judges it). Fill them with `--ref-take`, `--ref-avoid`, `--ref-source` and `--ref-license` (these notes are kept in the records only and are never put into the generation instruction); source and license default to `[미확인]` (unverified). `location` is a full path on your PC, so check it before sharing.
- Without `--ref-role` everything behaves as before (same instruction, same job file). The old instruction text that allows "facade details, requested composition" is also unchanged for compatibility.

## Size record and comparison file

- `--finalize` writes `engine` (pass it like `--engine "Antigravity"`; when not given, the name set with `--prepare --engine` is carried over, and without one it is `unknown`), `prompt` (instruction file path and the SHA-256 of the prepared file, not proof of what was received), `external_sends` (the **planned** count `planned` from prepare time; `actual` is always `unknown`) and `source_comparison` into `*_manifest.json`.
- A file that went through the restore step (`agy_ratio.py unpad`) looks like the original size, so also pass the generator's picture that went into the restore (`…_agy_raw.png`) as `--generated-image`. Its size is recorded as the generated size and the comparison file is drawn from it. Without it the generated size is `unknown` and no comparison file is written (`compare_note`); `--generated-size` alone records the size only and the comparison file is omitted as "generated image not provided".
- When the size the generator produced differs from the original (for example a 1600x900 input comes back as 1344x756) it also writes a comparison file `<name>_compare.png`, made from the unrestored result and **fitted to the original size with the aspect ratio kept**. It is never stretched; unused areas are gray and the picture gets a red border and a "COMPARE ONLY" label. The original is never overwritten, and nothing is written when the sizes match.
- Edit instructions carry standard realism wording by default (neutral light that keeps the light direction of the original, no added background, skyline, waterfront or reflections, building form, proportions and camera fixed). The optional `--landmarks file` (one `name: x=12.5%, y=40%` per line, percent of the original) pins landmark positions. Do not use it on an original that gets padded (padding bars are not counted in the percentages).

## Photo style

When a 3D screen or draft picture is turned into a photograph, you are asked **once per project** which way to do it, in the same question as the drawing tool. **There is no default.** You can change it later.

| Way | What the instruction asks to keep | What it costs |
|---|---|---|
| Keep the objects (`keep_objects`) | The count, position, shape and colour of large furniture and small things such as cups, vases, books and pots. No new objects | The photo feel may be a little weaker |
| Photo feel first (`photo_first`) | Structure and camera; the shape, construction and colour of furniture, built-in pieces and fixtures; the number and kind of objects. No new objects | Small things already in the picture may differ a little in grain, wrinkles, leaf shapes and how they have settled. The window view, sky and glass reflections may differ too (outdoors the limits on background and reflections stay) |
| Like real products (`real_products`) | Place, size, count, kind and base colour of objects; building, windows, camera and large furniture positions. No cut-out or pasted-on look | The shape, construction and material of plain or box-like furniture and props change (books get covers, spines and page edges). The window view, sky and glass reflections may differ too (outdoors the limits on background and reflections stay) |

- If you ask for an object to be added or changed, your request comes first. The exception: "like real products" asks for no cut-out look and for the same number of windows, floors and buildings even against a request. For requests this style can never meet (changing the number of windows, floors or buildings, pasting a cut-out and the like), the procedures say to tell you so, with what to use instead, before anything is generated. "Photo feel first" and "like real products" ask to keep the camera and composition of the original.
- Choose "like real products" when 3D props or standing books would stay box-like. If shapes must stay as in the original, use one of the other two ways.

- These are instructions, not a guarantee. In the "keep the objects" test (one scene each), 16 of 21 objects stayed and 5 changed indoors; outdoors 18 of 19 stayed, 1 changed, and fallen leaves newly appeared. With the v0.16.0 wording, "photo feel first" added new small items or changed a chair back and a ceiling vent in one indoor scene, so it was changed in 0.16.1. With the new wording, one indoor and one outdoor picture were made with each of GPT and Antigravity (4 in all) and compared by eye only. The furniture and building shapes stayed and no new separate object was identified (small items could not be judged). With either way, open the result and compare it with the original.
- **Limits of "photo feel first".** Lights being on, floor board width, wall colour and material, and panels that look like screens may change. Check side by side with the original. If objects and materials must stay, use "keep the objects" (also a request, not a guarantee).
- **Limits of "like real products".** It has not been tried with real pictures yet (only the instruction text is tested automatically). Because shapes are redrawn, the place, size, count or colour of objects may change with them, or new objects may appear. Open the result and check it side by side with the original.
- Asking once is a step the AI follows. Running `--prepare --image` without `--photo-style` only prints a notice and goes on. The choice is written to `photo_style` in the job and manifest.
- You are not asked for a partial change such as only the sky or only a material.

## Comparing cuts of one space

Put 2 to 6 result cuts of one space side by side and see, as a table, whether the shape, colour and position of large furniture and small items match.

```
python scripts\cut_compare.py sheet --root "work folder" --cuts out/01.png out/02.png --out side.png
python scripts\cut_compare.py table --root "work folder" --record compare.json
```

- Same, different and not seen are **values the AI writes down after looking**. The tool does not look at or judge objects, and knows nothing about objects left out.
- Exit code of `table`: 0 = every listed object compared and none different, 1 = a difference recorded, 3 = no difference but something not seen, 2 = not judged.
- Nothing is made again automatically. You choose which cuts to redo.
- Not yet checked on real pictures.

## Retouch check tool

`retouch_check.py` compares the picture before retouching with the picture after and tells you whether the building shape (its lines) seems to have changed. The result is only a "shape change suspected" mark, not a verdict, and it does not replace looking at the picture yourself. It does not create or edit pictures, and no command writes any file (not even Python's compiled cache, `__pycache__`). It sends nothing to an image-generation service or to any other place; the pictures are only read (a network share can be the work folder, and reading is all that happens there). The answer is one JSON line on the screen; save its text by hand if you need it. The developer states that only ideas from other tools were used as a reference and no code was copied.

```powershell
python "<plugin folder>/scripts/retouch_check.py" compare --original before.png --result after.png
python "<plugin folder>/scripts/retouch_check.py" preflight --requests requests.json
python "<plugin folder>/scripts/retouch_check.py" run --requests requests.json
```

- `compare` accepts `--edge-limit` and `--area-limit` (0..1000, plain per-mille numbers, defaults 150 and 100) and prints one JSON line. `preflight` and `run` only check a batch of up to 50 requests and create nothing. The only common option is `--root` (default `.`): any folder, a network folder included but not a link; every other path below it must be a short relative path. No command writes a file, so save the text on the screen by hand if you need it.
- Batch requests accept only the 7 ratios this edition supports (`1:1, 2:3, 3:2, 3:4, 4:3, 9:16, 16:9`). Any other ratio such as `4:5` makes the request list refused (exit 2).
- Exit codes: 0 normal (not found, or ready / check finished), 1 suspected, not ready or a step stopped, 2 input refused or failed, 3 not compared (the two pictures differ in size or ratio).
- It can miss changes (small or medium objects, pictures with no lines). A very strong light gradient and strong JPEG re-saving can come out as "suspected". For a picture with no lines the verdict can still be "not found", but the notes carry `no_edges_to_judge` (no outlines, not enough to judge by), so do not read it as "no problem". How it decides, the real run results and the picture limits are in the 0.5.0 entry of `CHANGELOG.en.md` at the repository root.

## Render check tool

A **reference tool that tells you where to look by eye** once a picture is made. It records the size of the original and the result and marks whether the picture was enlarged a lot, whether its shape changed, whether the same pattern repeats and whether much of it is empty. `check` and `review` only mark; they never judge and block nothing. Only `video-check` returns exit code 1 or 2 when something is not ready. It does not create or edit pictures, no command writes any file (not even `__pycache__`), nothing is sent to an image-generation service or the internet (the code uses no network module), and it only reads pictures. Reading from a shared (UNC) or remote folder is done by the operating system and was not checked on this PC (unverified).

```powershell
python "<plugin folder>/scripts/render_gate.py" check --requests requests.json
python "<plugin folder>/scripts/render_gate.py" review --template 3
python "<plugin folder>/scripts/render_gate.py" review --record records.json
python "<plugin folder>/scripts/render_gate.py" video-check --root work --cuts cuts.json --record reviews.json
```

- For each item of the request file (`{"version": 1, "items": [{"id", "original", "result" (optional), "derived" (optional)}]}`, 1 to 50 items; the `id` is only checked and never printed back, and an item is called by its number in the request list from 1), `check` prints the size of the original and the result, the scale, the repeat-pattern and empty-area scores, and the real size of the derived pictures (`thumbnail`, `before_after`, `vertical_crop`, up to 8 per item) as JSON. The marks are `enlarged` (after turning each picture the way its photo orientation EXIF says, when it is **above** 1.25× by default; exactly 1.25× is not marked; `--enlarge-limit` takes digits only, 1000 to 10000), `aspect_changed` (shapes differ by more than 2%; the scale is then not calculated), `result_is_original` (the result has the same content as the original), `…_grid_repeat` (repeat score 500 or more; only repeats 8 to 64 pixels apart are seen), `…_mostly_empty` (empty-area score 700 or more; a hint is raised AT its level or above, only the enlargement mark needs the limit to be exceeded), and `derived_mismatch` / `derived_missing` (a derived picture differs from its declared size, or is missing; a missing declared picture also counts as one that could not be read, exit 1). Whether a person appears is not judged; `person` is always `unknown`.
- `review` only **tidies up what someone typed** according to the rules, numbers it and prints it back (`item` is an integer 1 to 50, the same number as in the `check` result; `--template N` prints a blank form for items 1 to N; states `review_requested`, `review_recorded`, `human_confirmed`; models `claude codex antigravity gemini gpt other`; verdicts `pass fail needs_eyes`; up to 150 records). Every record needs all four fields `item`, `state`, `model` and `verdict`; `review_requested` too, where `model` and `verdict` must be written as `null` (a missing field is refused). Every error of `review`, command-line mistakes included, starts with `review:`. A record is only what was typed, so the tool cannot know who looked; it stores nothing and no verdict blocks anything.
- `review` also takes the optional key `unseen` (what was seen and what was not) and the option `--of N`. It accepts 9 unseen reason codes, refuses the 4 reserved codes (`video_not_played`, `audio_not_heard`, `frames_not_sampled`, `drawing_unread`; exit 2), and counts any other unknown string only as one `unknown_value` without showing the text. The output gains `unseen_report` and a separate key `contradictions` (not authoritative); `coverage` has no "complete" value, and `unreviewed_total` is a number only with `--of N`, otherwise `null` (not 0). If even one item is unseen, wording such as "all passed" is not used and the answer starts with "N unseen left, check before use"; an empty `unseen` is not proof that everything was seen. It is for picture review only and does not make a video or sound review.
- Exit codes: 0 all pictures were read (marks alone give 0), 1 some picture could not be read (missing, not a picture, 16-bit grey without alpha (`depth`) or CMYK (`color`) refused, a declared derived picture missing, etc.; only that item is marked as a problem; the others are still checked), 2 the request was refused or failed (one fixed sentence). The only common option is `--root` (the work folder, default `.`; paths below it must be short relative paths). Reading a shared (UNC) or remote folder is done by the operating system and has not been tried on this PC.
- Limits: the request file and the output 256 KiB each, 400 files (the request file included), 32 MiB per picture, 512 MiB per command, 12 million pixels, each side 8 to 8192 pixels, single-frame 8-bit PNG, JPEG or WEBP (Of 16-bit PNG files, only gray without alpha (PNG type 0) is rejected; RGB, gray with alpha and RGBA (types 2, 4 and 6) are reduced to 8-bit and accepted. Integer and float pictures and the 16-bit grey PNG without alpha are refused as `depth`; CMYK, YCbCr, LAB and HSV as `color`).
- `video-check` is the check before a video. It reads a cut list `cuts.json` (`{"version":1,"cuts":[{"image":"out/01.png","space":"interior","representative":true}]}`, 1 to 50 cuts, every picture that will go into the video, in order) and the review records. Each cut needs a record whose `verdict` is `pass` and whose `sha256` (the fingerprint of the picture file, copied from the `check` output) equals the current file. For each kind (`interior`, `exterior`) one representative cut needs an accepted pass record of a person (`human_confirmed`) for that file; the others may have an AI record (cuts with no accepted pass record of a person for the file are listed in `ai_only`). Exit code 0 all ready, 1 some cut not ready, 2 could not be judged. **Go on only when it is 0.** An AI must write `human_confirmed` only for pictures the user says they looked at.
- Limits of `video-check`: a record is a text file, so a made-up human confirmation by an AI is not stopped. A cut left out or a wrongly named kind is not noticed. If the video tool does not run this check, nothing is blocked. It stores nothing.
- **Representative picture with people (0.15.0).** If there is such a scene, write `representative_people: true` on that cut. It passes only with a record that a person looked at it and confirmed it. It is counted apart from the one representative per kind. You may set it together with `representative`: that cut is then its kind's representative through `representative`, and a person's pass is still needed. Ask for the confirmations of all representative pictures at once (a wording rule; the code does not check it).
- **Other optional keys (0.15.0).** In a cut: `lens_mm` (how wide the lens is, a 35 mm equivalent number; smaller is wider) and `lens_reason` (why that lens). At the top: `people_none_reason` (why there is no people scene). They are only notes: the tool does not judge or report them.
- **Versions.** Older editions (below Claude or Codex 0.15.0, or Antigravity 0.14.0) refuse a file with these new keys (exit code 2).
- **A reference picture is missing.** `reference_roles_missing` in the job file lists which of material (`material`) and light (`lighting`) has no reference picture. A picture given without `--ref-role` still counts as missing. From 0.15.1 (AGY 0.14.1) preparing also says it as a warning on the screen (stderr).
- **Light descriptions contradict each other.** `light_conflict` is `true` only in a form the tool recognizes: what you wrote is nothing but light words and a few fillers such as "light" (for example `late afternoon, neutral lighting`). A pair that may contradict inside other wording gives `light_check_needed` (needs checking), and words outside the list can be missed. When you edit an original with no reference picture, or only with material references, a built-in neutral-light sentence is added. Then writing just "sunset" can raise the notice.
- **The result is smaller than the original.** The result record (manifest) of an edit has `result_smaller_than_source` set to `true`. `"unknown"` means it could not be told.
- **Limits of the notices.** The light check reads only fixed Korean and English words and does not look at pictures. `false` does not mean there is no contradiction.
- These notices come from preparing and finishing a picture (`render_guard.py`) and block nothing.
- The scores are **for reference only**, and passing does not mean safe. The empty-area level 700 is a "please look" hint (even a completely white picture scores about 886). How folders are held on systems other than Windows (identity only, a move is not prevented) was not run and checked (unverified). Check by eye.

## Pace check tool

A reference tool that tells you **in numbers how fast a narration is**, from the narration sound (a WAV file) and the script to be read (a UTF-8 text file). It does not make videos; it only checks with numbers. It never says "good, bad, passed or failed", and its output always carries `human_review_required: true` (a person has to look). The tool **cannot hear** the sound, so the sound is listed as "measured only, not heard". Please listen yourself. This tool and its `pace` command are included since v0.7.0. One more command, `duration`, asks for the length of a video or sound file; it has been in a Release since v0.8.0 (see below). There are also `sheet`, which picks sample pictures out of a video and gives numbers about them, and `compare`, which holds the start and end of a video against two reference pictures (both since v0.9.0, see below). Neither means the video was watched.

```powershell
python "<plugin folder>/scripts/av_check.py" pace --audio "C:\work\narration.wav" --script "C:\work\script.txt"
```

- **Files `pace` reads.** Only two. `--audio` is a `.wav` file and `--script` is a UTF-8 text file `.txt` (a BOM is allowed). Both must be **absolute paths** (starting with a drive letter). A relative path, `..`, a network share (UNC), a link, a special name such as `CON`, and the same file given twice are refused. A colon anywhere except right after the drive letter (`C:\`), such as `a.wav:x` (a hidden data stream) or `C:a.wav` (a drive-relative path), and a network drive (also a mapped one) are refused too (`path_colon_rejected`, `remote_drive_rejected`). The same rules hold for the paths of `duration`.
- **It writes nothing.** No file is written (not even `__pycache__`), and the internet is not used, and `pace` calls no other program (only `duration` runs the one ffmpeg program described below). The modules the code uses contain no network module; this is checked in the code. The result is one JSON line on screen, and only the file **name** is shown, never the folder path.
- **There is no speech recognition.** The pace is "Hangul letters in the script ÷ length of the sound in seconds". One Hangul letter counts as one syllable. If the script differs from what was really read, the numbers are wrong too.
- **The numbers.** Script syllables, sound length, a list of pauses (start second and length in seconds, at most 200), the pause count and total, and three syllables-per-second values (`…_with_pauses` = from the first sound to the last sound, `…_without_pauses`, `…_whole_file`). The values without the letters in brackets (`…_excl_brackets`) come too. What could not be measured is `null` and is listed in `measured`, `unmeasured` and `numbers.causes` (cause codes).
- **Sound it can read.** Integer (PCM) WAV: 8, 16, 24 and 32 bit, 1 to 8 channels, 8000 to 192000 Hz, at most 1 GiB and 2 hours. Floating point and compressed WAV cannot be read (`audio_format_unsupported`). The script is at most 1 MiB; a path is at most 240 characters. An extensible-format WAV (WAVE_FORMAT_EXTENSIBLE, common for 24 bit) is read only on Python 3.12 or newer; on 3.10 it could not be read (`audio_format_unsupported`; 3.11 not checked). Reading a 1 GiB file may take around 30 seconds (an estimate scaled up from 11.5 MB in 0.36 s; 1 GiB was not measured).
- **Exit codes.** 0: at least one number was produced (**not everything was measured**: look at `measured` and `unmeasured`). 2: the input was refused (nothing measured, nothing written; one fixed-cause JSON line on screen, `{"cause": …, "command": "pace", "error": "input_rejected", …}`; the typed path or content is not repeated). 3: the input was accepted but nothing could be measured (a JSON line is still printed). Code 3 exists only in `av_check.py`.

**Length check `duration` (since v0.8.0)**

It only tells the **length (seconds)** of a video or sound file and **whether it has a video stream and a sound stream**. It asks ffmpeg for the values written in the file header; it does not play, watch or listen to the video. **It does not mean the video was watched.** It writes no file (writes: 0).

```powershell
python scripts/av_check.py duration --input "C:\work\clip.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
```

- **ffmpeg is a separate program that you install yourself.** It is not in this repository or the plugin. Give the absolute path of the `ffmpeg.exe` you installed with `--ffmpeg` or the environment variable `RENDERBOSS_FFMPEG`. Without it the exit code is 3 (`ffmpeg_not_given`). You trust this program and run it yourself; the tool runs the path it is given. The name must be `ffmpeg.exe`, there must be no link on the way, and it must not stand in the current working folder or the folder of the input file (`ffmpeg_name_rejected`, `ffmpeg_path_in_work_area`).
- **File it reads.** One `--input`: `.mp4` `.m4v` `.mov` `.m4a` `.mkv` `.webm` `.avi` `.wav` `.mp3` `.aac` `.flac`. If only the name fits but the first bytes do not (a list file or a playlist renamed to `.mp4`), it is refused before ffmpeg is called (`format_not_recognized`).
- **The numbers.** `seconds` (length), `has_video_stream` and `has_audio_stream` in `numbers.duration`. A value that could not be measured is `null`. The length query is ended when it does not finish within 60 seconds, and reading stops when its stdout passes 64 MiB. The `-version` check before it has its own limits of 10 seconds and 64 KiB.
- **Exit codes.** Same meaning as for `pace`. 0: the length was measured. 2: the input was refused. 3: the input was accepted but the length could not be measured. The reason is one closed code in `numbers.causes`: `ffmpeg_not_given` (no ffmpeg path given), `ffmpeg_not_runnable` (could not be run, is not ffmpeg, or ended abnormally), `ffmpeg_timeout`, `ffmpeg_output_too_large`, `duration_unknown` (no length found in the header). A file whose length was read but that has neither a video stream nor a sound stream counts as measured, so the exit code is 0; `numbers.causes` then holds `video_no_stream` and the unseen list has `unknown_value` (`what` is `other`).
- **The path checks are not a security control.** The checks that refuse a link, a colon, a network drive or an ffmpeg inside the working folder only reduce mistakes and planted files. They do not stop a harmful ffmpeg, and a short gap remains between checking a path and opening the file, in which the file can be swapped. Asking ffmpeg for `-version` to see that the name fits only prevents typos.
- The output shows file **names** only. Folder paths, ffmpeg error text and environment variables are never shown.

**Sample sheet `sheet` (since v0.9.0)**

It **picks a few small pictures (tiles)** out of a video and gives numbers about where the scene seems to change and about each picture. By default it is a **numbers report**; with `--picture` one PNG that collects the tiles comes inside the JSON as text (base64). **The picture and the numbers are not a verdict.** The tool cannot play or watch the video, so even with pictures picked the **video stays unconfirmed** and a person has to look. It writes no file (writes: 0). The result comes only on the screen (stdout), as one JSON object.

```powershell
python scripts/av_check.py sheet --input "C:\work\clip.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe" --every 10 --max-tiles 24 --scene-threshold 28 --picture > C:\work\sheet.json
```

- **Saving is the caller's job.** The `> C:\work\sheet.json` above is written by the caller (terminal or agent), not by the tool. Do not print the big JSON into a chat; take it into a file. **If the JSON reads to the end it is complete**; if it was cut or does not read, do not use it. For the PNG, decode `numbers.sheet.picture.base64` with base64 and save it as a `.png` (Python: `base64.b64decode(...)`).
- **Values you choose.** `--every` (gap of the even samples, 1 to 3600 seconds, default 10), `--max-tiles` (most tiles, 1 to 48, default 24), `--scene-threshold` (scene change line, 1 to 255, default 28), `--picture` (also take the picture). The ffmpeg path and `--input` rules are the same as for `duration`.
- **How tiles are chosen.** From the start, one tile every `--every` seconds, plus the places where the scene seems to change (candidates). An even tile within 0.5 seconds of a candidate is dropped. If the total passes `--max-tiles`, the candidates with the largest difference stay first, but half of the room is kept for even tiles (`tiles_capped`). The time written on a tile is the **requested time**; the real picture is the nearest frame right after it.
- **Scene change candidates.** The video is shrunk to 4 frames per second of 64×36 grey pictures and each is compared with the **reference picture** (first the first frame, then the last candidate). If the mean brightness difference (0 to 255) is at least `--scene-threshold` and the candidate is more than 1 second after the previous one, it counts as a candidate. Because the comparison is **with the reference, not with the previous frame**, a slow change follows the same rule, and a large movement inside one scene can also become a candidate. 28 is a start value (an estimate), not a pass line. The scene analysis and the tile pictures use only the **first real video stream** (an attached picture such as cover art is not taken as video; the length query reads the summary of the whole input), the time is pinned to the file clock (`start_time=0`), and a candidate beyond the length is left out. Only the **first 30 minutes** are analysed; a longer video gets the limit `scene_analysis_first_30_minutes`.
- **Numbers per tile.** Requested time, kind (`interval` even, `scene` candidate), scene difference (`scene_diff`), mean brightness (`mean_luma`) and brightness spread (`luma_stddev`) (both 0 to 255), and whether it has a picture (`has_picture`). `tiles_total` is the number of tile entries tried and includes entries whose picking failed and that have no picture (`has_picture` is `false`), so count the pictures as the entries with `has_picture` `true`. The summary gives the number of very dark tiles (`dark_tile_count`, brightness under 16) and nearly one-colour tiles (`uniform_tile_count`, spread under 4). All limit values are start values (estimates) and are printed again in `numbers.thresholds`.
- **Limits of the picture.** A tile is 192×108 pixels, 6 per row, and each tile has its requested time (minutes:seconds) drawn as bars in a **band below the picture** (candidate tiles have a blue band). Default 24 tiles, at most 48; the PNG is at most 3 MiB, the whole JSON with `--picture` at most 4.25 MiB, and the numbers-only answer at most 256 KiB. When exceeded, **only the picture** is dropped (`picture_too_big`), the numbers stay and the exit code is 0. Colours can depend on the ffmpeg build.
- **Time limits.** 240 seconds is the deadline shared by the **ffmpeg calls that read the input** (length query, scene analysis, tile pictures) and the `-version` check, and one ffmpeg call gets up to 60 seconds. The `-version` check that sees whether the name fits (it does not read the input; limits 10 seconds and 64 KiB) is not subject to the checks before and after, but the deadline starts before it, so its elapsed time counts in the 240 seconds. When time runs short, a **partly measured result** comes (`partial: true`, `ffmpeg_timeout`). The same holds when time ends in the length query. With no tile that has a picture, the exit code is 3.
- **It checks that the file did not change.** Before and after every ffmpeg call that reads the input it checks the path, size and modification time of the input again, and if they differ the **whole run is refused** (`changed_while_reading`, exit 2, no partial sheet). **Not prevented:** a change between two checks that leaves no trace, and the gap between our check and ffmpeg opening the file. Do not change the file while it is read.
- **Exit codes.** 0: at least one tile has a picture (`has_picture` is `true`) (**not everything was measured**: see `measured` and `unmeasured`). 2: the input was refused. 3: the input was accepted but no tile has a picture (`ffmpeg_not_given`, `ffmpeg_not_runnable`, `ffmpeg_timeout`, `ffmpeg_output_too_large`, `duration_unknown`, `video_no_stream`, `no_frame_decoded`).
- **What was not seen.** For a video, `unseen_report` has `measured_only`, `video_not_played` and `frames_not_sampled`. **A picture inside the JSON does not mean anyone looked at it** (`picture_not_looked_at`).

**Limits of the sample sheet (please read)**

- The tiles are **some of the frames**. What happens between tiles, a change in a small region and a change in a dark scene can be missed. A fast camera move can wrongly become a candidate, and black bars at the top and bottom (letterbox) raise the difference.
- The difference is measured on small grey pictures, so a slow dissolve can be split in two or merged into one, and compression noise means the floor is not 0.
- The picture and the numbers are **not a verdict** and do not mean the video was watched. Sound is not handled.
- **Unverified:** accuracy on a real architectural video has not been measured. It was run on this PC only on a synthetic video of three solid-colour parts (ffmpeg 7.1), which showed that numbers and a picture come out. Only this one kind of ffmpeg build was tried, and how other builds behave is unverified. A change of the file while it is read is not fully prevented (see above).

**Start and end comparison `compare` (since v0.9.0)**

It tells **in numbers how different the pictures asked for at the start (0 to 2 s) and at the end (`length − 2.2 s` to `length − 0.2 s`) of a video are from two reference pictures**. Use it, for example, to look over a video that should start at one picture and end at another, before a person checks it. **There is no verdict.** It does not say whether two pictures are alike or whether the scene moved on, and it does not mean the video was watched. It makes no file and gives out no picture; the answer is one line of JSON on the screen (stdout).

```powershell
python "<plugin folder>/scripts/av_check.py" compare --input "C:\work\clip.mp4" --first "C:\work\start.png" --last "C:\work\end.png" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
```

- **What you give.** `--input` (the video), `--first` (reference for the start) and `--last` (reference for the end) are all required absolute paths. A reference picture is `.png`, `.jpg` or `.jpeg`, at most 50 MB (50×1024×1024 bytes) and 40 million pixels. Pillow (the part that reads pictures) is needed. Without `--ffmpeg` the `RENDERBOSS_FFMPEG` variable is used. An ffmpeg that lies inside the video's folder, a reference picture's folder or the current working folder is refused.
- **Where samples are taken.** Start: 0, 0.5, 1, 1.5 and 2 seconds. End: 5 pictures going back in 0.5 second steps from `length − 0.2 s`. Times outside the video are left out (`sample_time_out_of_range`; in a short video the two sides may overlap). End times follow the length written in the file. These are the **asked** times; the time of the picture actually taken may differ (`actual_seconds`).
- **The numbers.** Per picture: the mean colour difference `mean_abs_diff_rgb` (0 to 255, larger means further apart), the share of changed pixels `changed_area_ratio` (0 to 1, pixels whose mean channel difference is above 40), the 3 blocks that differ most `worst_blocks` (a 16×9 grid) and brightness numbers. Each side also gets minimum, mean and maximum. Pictures are brought to 256×144 and then halved to 128×72; all limit values are start values (estimates).
- **When a picture is not compared.** If the screen shape (with rotation and pixel shape) differs from the reference by more than 2 percent, no difference is given (`reference_aspect_mismatch`; exactly 2 percent is compared). A reference with see-through pixels or in 16 bit, palette or CMYK form (`reference_color_unsupported`), with a rotation note or with unequal horizontal and vertical density, and a video whose stream selected for comparison records a turn other than 0, 90 or 180 degrees, is not compared either; the cause is written down.
- **Exit codes.** 0: at least one picture was compared (**not everything was measured**: look at `measured`, `unmeasured` and `cause`). 3: no picture was compared (also when ffmpeg is missing). 2: the input was refused (`image_unreadable`, `image_too_many_pixels`, `image_multi_frame`, `image_library_missing` and others).
- **Time limits.** 240 seconds is the time given to ffmpeg (the elapsed time of the `-version` check included), and one ffmpeg call that reads the input gets at most 60 seconds. When time runs out, `partial: true` and only what was read is answered. The input video is checked again before and after every **ffmpeg call that reads it** (not the `-version` check); if it changed, the whole run is refused.
- **Limits (please read).** Only a few pictures are compared, so what happens between them is unknown. It does not check whether the video is mirrored or whether the file carries cropping information. Compression noise, black bars (letterbox), different shrinking methods and colour profiles that are not applied can keep the number above 0 even for one and the same scene. Colours can depend on the ffmpeg build, and **other ffmpeg builds (than 7.1), macOS and Linux have not been measured**. Accuracy on real architectural video is unverified too, so a person has to look.

**Limits to know**

- Pauses are found from **0.26 seconds** (13 windows of 20 ms) upward. A shorter pause is not found, and when the sound is shorter than 0.5 seconds no pause is looked for (`audio_too_short`).
- The loudness that separates a pause is estimated inside the sound itself (30 dB below the loud part, but never below −55 dBFS). **All limit values** (0.26 s pause, the plausible pace range of 1 to 12 syllables per second, 5% uncounted letters and so on) are **start values (estimates)**, not pass lines. They are printed again in `thresholds` of the output.
- When the loud and the quiet part differ by less than 15 dB (music or noise under the voice) no pause is found (`no_clear_pauses`); an almost silent file gives `audio_silent`.
- The bracket list is closed: `( )` `[ ]` `（ ）` `［ ］` `【 】` `「 」` `『 』`, 7 pairs (nesting is fine). `{ }` and `< >` are not brackets here. When the brackets do not match, the values without brackets are left empty (`script_brackets_unbalanced`).
- **Digits, Latin letters, lone jamo (such as ㅋㅋ), Chinese characters and symbols are not counted** (how they are read cannot be known). Only their numbers are given in `script_uncounted_chars`, and above 5% `script_has_uncounted_text` is added. With many of them the pace comes out slower than the real one.
- When the pace is outside 1 to 12 syllables per second the script and the sound are taken as not matching (`script_audio_mismatch`) and the three pace values are left empty. The measured length and the syllable count stay.
- **A person has to listen.** There is no verdict (fast, slow, passed) and the tool cannot hear. These numbers alone cannot say that something sounds natural.

**Values from a real run on a synthetic sound.** A 16 kHz synthetic tone of 8.5 seconds (sound 2.0 s, pause 0.6 s, sound 2.5 s, pause 0.4 s, sound 3.0 s) and a script of 57 syllables (5 inside brackets; 5 digits and 3 Latin letters are not counted) gave exit 0, 2 pauses (0.6 s and 0.4 s, 1.0 s in total), and syllables per second of 6.706 with pauses, 7.6 without pauses, 6.706 for the whole file and 6.118 for the whole file without the bracket letters. A broken file that only imitates a WAV header together with a script without Hangul gave exit 3, and a relative path gave exit 2 (`path_not_absolute`). It is a synthetic tone, so this does not guarantee the same with a real human voice (unverified). The full output and the field explanations are in `docs/av_check-contract.md`.

Every field and real output examples are explained in `docs/av_check-contract.md` at the repository root.

## Drawing/model table comparison tool

A reference tool that compares a flat table read from a drawing with a table read again from the 3D model, **counts which walls, doors and windows form pairs, works out the offset, the wall length gap, the wall end distance and the door and window width gap from the pairs and gives only the count, median and largest per category, in whole mm, and lists what was not seen**. It gives no verdict, blocks nothing, and is included since v0.9.0.

```powershell
cmd /c "python scripts\plan_compare.py < C:\work\pair.json"
```

- The input is one JSON object `{drawing, model, plan_align}` on standard input. Each alignment point needs `refs` (the category of the element the point sits on and its two ids) for the difference numbers to be given. If `refs` is left out or written on only some points, the report and the pair counts are still given and only the difference numbers are withheld (`align_refs_missing`). Even with all of them, the numbers are withheld when the position cell of a named element is unknown (`align_refs_unverifiable`), and a wrong reference rejects the alignment (`align_mismatch`). Exit 0: the report was written to the end (**not a pass**). 1: nothing was compared (stopped, table shape error or alignment rejected). 2: input refused (an unreadable input and a compute timeout included, one JSON line).
- A pair is only the nearest neighbour, not a confirmed counterpart. A wrong neighbour can be paired, so a small largest value does not mean that the gaps are small.
- **How partners are chosen (since v0.12.1).** Two walls can be paired only when their directions differ by 45 degrees or less (a wall of length 0 has no direction and can be paired with any wall). Among candidates at exactly the same distance, as many pairs as possible are made first, and among those the most alike are chosen (walls: direction and length; doors and windows: width). When more than 64 elements on one side compete, the result may not be the most alike one. Before, two walls with the same middle (a cross shape) could leave one without a partner.
- **Slanted walls (since v0.12.2).** When all the nearest walls run another way (they part by more than 20 mm sideways over the shorter wall), walls of the same direction that are up to 20 mm farther are looked at too, and the one whose ends fit better can be chosen. Before, slanted walls that overlap with middles a few mm apart could swap partners. What remains: short walls that part by 20 mm or less count as one direction. A turned wall with no candidate of its own direction is still paired, and the angle itself is not reported (see the end distance below). A long wall (6 m: about 0.2 degrees) may take another wall that lies almost on it. In a group with more than 64 competing elements on one side, the choice may not be the best. The report is for reference, not a verdict.
- **Wall end distance (since v0.13.0).** `compare.stats.walls.endpoint` {n, median, max}: the smaller of the farther end gaps of the two ways to match the ends (whole mm, rounded up). With the same middle and length, a different direction can show. A hint that means something only if the pair is right; no verdict. The angle itself is not given.
- **Partly read tables (since v0.10.0).** If a table was not read whole, write `schema: 2` and `coverage` (per category: `complete`, `partial` or `unread`). The result is marked as a partial comparison (`compared_partial`), what was not read is not counted as 0, and it is not to be used as a baseline (a saved result to compare against later). Limits: an empty list in the old form (`schema: 1`) cannot be told apart from "not read", and real drawings and 3D models are unverified.
- **Door type cell (since v0.10.1).** A door may carry `door_type` (`hinged`, `sliding` or unknown). It is accepted, **door types are not compared**, and the report says so.
- **Overlay picture (since v0.11.0).** With `--picture`, instead of the numbers a picture of the drawing table and the 3D table laid over each other (SVG, a picture format a web browser opens) is printed **on the standard output**. Do not write it straight to a file with `>` (a file of the same name is wiped, and a failed run can leave an empty or half file). Follow [the keeping steps in the contract](../docs/plan_compare-contract.en.md#the-overlay-picture---picture). If one side has nothing to draw, you get one `no_picture` line and exit 1 instead.
- **Rounded cell (since v0.12.0).** If some wall coordinates or thicknesses were rounded to whole millimetres before the table was made, the table may say so at its top with `rounded` (the wall ids and the largest shift, 1 to 500 µm, a thousandth of a millimetre). The comparison and its numbers stay the same and the report copies both sides. **A person should check the listed walls.** A wrong form or a missing wall id rejects the whole table ([contract](../docs/plan_compare-contract.en.md#the-rounded-cell-rounded)).
- **What a ‘confirmed’ unit means (since v0.14.1).** When `tables` in the report has `units_trust: confirmed`, the note `units_note` comes with it. `confirmed` may be a declaration by the user, and the table alone does not show what it rests on. Check one wall thickness or dimension against the drawing.
- **Video comparison and cut-off answers (since v0.14.2).** On FFmpeg 8 too, `av_check.py compare` reports an odd-angle turn of the video stream selected for comparison as `video_rotation_unsupported`, and an `av_check.py` answer cut off while it is sent gets nothing added and exit code 2. Note: in the Claude Code edition, when something is unseen the review report gives the count and the list instead of calling the result ready to use.
- Limitations: 20 mm is the line of the alignment check, so a gap of 20 mm or less is not caught by that check. An alignment error that both tables share is not caught either, rooms and wall thickness are not compared, and the independent source is always "independent source not confirmed". The numbers are hints.

The input shape, the `refs` rules and the values from a real run are in `docs/plan_compare-contract.en.md` at the repository root.

#### How to read the picture

| In the picture | Meaning |
|---|---|
| Thick red lines and marks | the table read from the drawing |
| Thin blue lines and marks (on top) | the table read from the 3D model |
| Line · circle · square | wall · door · window |
| Four boxes at the top left | in order: walls · doors · windows · alignment (the points that lay the two tables over each other) |
| Empty box | nothing to report for that place (it does not mean a pass) |
| × (first three boxes) | one side did not read that category, so neither side is drawn |
| ○ (first three boxes) | that category was read only in part |
| Horizontal bar in the fourth box | the alignment points do not all name their elements (ids) in both tables, or a named element has no known place |
| Yellow frame | something on this floor was left out (a category not read, or an item with no known place). With only ○ there may be no frame |

**The picture is not a pass.** Kind, width, direction and thickness, rooms, text and names, pairs and other floors are not in it.

## Video shimmer reduction tool

In AI-made architecture videos, fine texture such as brick, tile or window bars can change a little from frame to frame (one picture of the video) and **shimmer**. `video_steady.py` reduces that shimmer (since v0.18.0; in the Antigravity edition since 0.17.0). It does not invent new scenes with AI, and it sends and downloads nothing. In a conversation you can say "The brick texture in this video is shimmering. Please reduce it" (skill `renderboss-video`; whether a new conversation really picks it up is **unverified**).

| Situation | Command | Result |
|---|---|---|
| The camera does not move (default) | `still` | A new video (`.mp4`, no sound) made from one photo |
| The camera moves, or people, water or leaves must move | `topaz` (Windows) | The source video redone with Topaz |
| See how much a video shimmers before and after | `measure` | Numbers only |

**Needed:** Python, an ffmpeg (a video program) you installed yourself (name it with `--ffmpeg "full path"` or the `RENDERBOSS_FFMPEG` variable), and Pillow for `still` and `measure`. ffmpeg is not searched for or installed.

```powershell
python "<plugin folder>/scripts/video_steady.py" still --photo "C:\work\cut01.png" --out "C:\work\cut01_still.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
python "<plugin folder>/scripts/video_steady.py" topaz --check
python "<plugin folder>/scripts/video_steady.py" topaz --video "C:\work\cut02.mp4" --out "C:\work\cut02_topaz.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
python "<plugin folder>/scripts/video_steady.py" measure --video "C:\work\cut02.mp4" --after "C:\work\cut02_topaz.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
```

The paths are examples; use your own files and write full paths. Sources are only read, and nothing is made if a file with the `--out` name already exists.

**`still` - a scene where nothing moves**

- The original picture of the cut is sharper than a frame taken from the video.
- `--move`: `none` (no motion, default), `zoom-in`, `zoom-out`, `pan-left`, `pan-right`, `pan-up`, `pan-down`. It moves in steps smaller than one pixel. `--amount` is how far it moves (1-10%, default 4).
- Default 1920x1080, 24 frames per second, 4 seconds. The length (`--seconds`) is 1-60 seconds. The photo is centre-cropped to the shape of the video.
- **Cost:** clouds, leaves, water and people in the picture stop too. A moving camera makes it a little less sharp. Colours can differ a little from the video cuts next to it. If the scene must move, choose `topaz`.

**`topaz` - a moving cut**

- **Topaz Video AI is a separate commercial (paid) program and is not distributed with this plugin.** The Proteus model of the copy already installed on this PC is used. Nothing is downloaded, signed in to, installed or paid.
- Look first with `topaz --check`. It does not start, and says why, when: this is not Windows, Topaz or whole model files are missing, Blender or ComfyUI is running (including a Python `main.py` server that cannot be told from ComfyUI), less than 10 GB of memory is free, another Topaz job is running, or the check itself cannot be made. It checks once more right before Topaz runs; what changes after Topaz has started is not watched. It closes no other program.
- The source video can have up to 1800 frames. Split a longer video into cuts.
- **Cost:** shimmer is **reduced, not removed**, and fine texture can become smoother than the original. A source whose shape differs slightly from 16:9 is not stretched; a little is cut off the edges (more than 3% off is refused). A source whose pixels are not square is refused (`non_square_pixels`). Only the first sound stream is kept, encoded again as AAC (it is not copied as it was).

**`measure` - shimmer numbers**

- It gives `mean` (average change between neighbouring frames), `worst` (the worst moment) and `swing` (how much it goes up and down). Lower means less shimmer. With `--after` it compares before and after.
- **It is not a pass or fail.** Camera motion is not removed, so zooms and pans raise the mean. Make the final decision by watching both videos.

**Not checked yet:** whether the skill is picked up in a new conversation of Claude Code, Codex and Antigravity; the permission window Codex shows when ffmpeg or Topaz runs; the effect on real architecture videos (development tests used synthetic patterns).

All exit codes and output fields are in the [video_steady call contract](../docs/video_steady-contract.en.md).

## Video title and before/after tool

Puts **your own title or short description** on an architecture video or photo, or turns **two before/after pictures of the same view into a comparison video** (since v0.19.0; since 0.18.0 in the Antigravity edition). The text goes in exactly as you give it, no new video is invented with AI, and nothing is sent or downloaded. In words: "add a title to this video", "make a before/after video from these two pictures" (skill `renderboss-motion`).

| Situation | Command | Result |
|---|---|---|
| Put a title or short description on a video or one photo | `title` | A new video (`.mp4`) |
| Turn two before/after pictures of the same view into a comparison video | `compare` | A new video (`.mp4`, no sound) |

**You need:** Python, Pillow (the picture library), and ffmpeg (a video program) that you installed yourself; name it with `--ffmpeg "full path"` or the `RENDERBOSS_FFMPEG` environment variable. Only `title --check` on a photo needs no ffmpeg. The tool does not search for ffmpeg or install it.

```powershell
python "<plugin folder>/scripts/video_motion.py" title --video "C:\work\cut01.mp4" --text-file "C:\work\title.txt" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe" --check
python "<plugin folder>/scripts/video_motion.py" title --video "C:\work\cut01.mp4" --text-file "C:\work\title.txt" --out "C:\work\cut01_title.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
python "<plugin folder>/scripts/video_motion.py" compare --before "C:\work\before.png" --after "C:\work\after.png" --out "C:\work\compare.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
```

The paths are examples: use your own files, as full paths. The originals are only read, and nothing is made if a file named by `--out` already exists. The answer is one line of JSON and only exit code 0 means success (2 = not started, 3 = started but no result).

**`title` — title and description text**

- Give the text as a UTF-8 `.txt` file (`--text-file`). Up to 3 lines and 200 characters; lines break only where the file breaks them (no automatic wrapping). For one photo use `--photo` instead of `--video`.
- `--check` creates nothing and reports whether the text fits, whether the font lacks any character, and which part of the picture would be covered.
- `--place`: `strip` (default: the picture is made a little smaller and the text goes in a band below it, so **the building is not covered**), `top` or `bottom` (a half-transparent plate over the picture; the covered area and its share are reported).
- **When it is refused:** nothing is made if the band or plate would be taller than 40% of the picture height (`title_too_tall`: cut down to `lines_that_fit` lines; if that is 0, use a larger video or photo), or if the short side of the picture shrunk for `strip` would be under 64 pixels (`picture_too_small_for_band`: `top` and `bottom` still work). `--check` refuses the same way.
- `--motion`: `fade` (default) or `slide`. `--start` is the second the text appears, `--seconds` how long it stays. If not given, `strip` on a video stays to the end, `top` and `bottom` stay 4 seconds, and a photo lasts 4 seconds.
- The font is Noto Sans KR found in Windows, otherwise Malgun Gothic. If neither exists the tool stops; name one with `--font "font file"`. No font is shipped. Malgun Gothic draws `\` as `₩`.
- **Cost:** the video is compressed once more (H.264 8-bit; HDR is not kept). With `strip` the picture is smaller for the whole video. Only the first video stream and the sound are kept, not subtitle streams. Up to 18000 frames for a video and 60 seconds for a photo.

**`compare` — before and after**

- The two pictures must have **the same pixel size**. Otherwise nothing is made.
- `--transition`: `wipe` (default: only a line moves, the building stays put), `push` (slides in) or `cross` (cross-fade).
- `--hold` is how long each picture stands still (1–20 s, default 2), `--seconds` how long the change takes (1–10 s, default 2), `--fps` 1–60 (default 24). Without `--size` the picture's shape is kept and it is made no larger than 1920x1080.
- **Cost:** compression can change very fine texture a little. If the shape given with `--size` differs from the pictures, the edges of both are cropped alike.

**Limits you need to know**

- **Plain wording may not call it.** This feature has no hint hook (the small program that adds one line of guidance when you type). If it is not picked up, call `renderboss-motion` by name.
- **Sound may not be heard.** The sound is copied as it is, not compressed again; only when making the file with a copy fails is it turned into AAC (a common sound format). Copied sound such as vorbis or PCM may be silent in some players. Look at the `sound` field of the result, and play the finished video to check the sound yourself.
- **`compare` cannot tell whether the two pictures show the same view.** A person has to check.
- **The terms for using Malgun Gothic in a video have not been checked.** The same goes for a font you give with `--font`. Check before publishing or selling the video.
- **Whether a new conversation really picks it up and runs it is unverified in all three: Claude Code, Codex and Antigravity.**

There is no line-drawing effect, no route, dimension or material markers, and no 3D (Blender) work.

## Thumbnail draft tool

In Antigravity, Antigravity runs `thumb_make.py` itself. The "What Claude Code does" part below is about using it in Claude Code. After making them, open the drafts, check them and let the user choose.

**What it is.** From your finished picture, 3D view, drawing or before picture and **your own words**, it makes two thumbnail (cover) drafts, a and b, for each place you choose. The script is `thumb_make.py` and the skill is `renderboss-thumbnail`. It does not make or change pictures with AI, and it does not post, upload or send anything.

| Place (`--for`) | Size | Description line | Before picture (`--before`) |
|---|---|---|---|
| `youtube` | 1280×720 | drawn | used |
| `instagram` | 1920×1080 | not drawn | used |
| `linkedin` | 1200×627 | drawn | not used when two or more of plan, model and finished picture are given |
| `behance` | 1616×1264 | not drawn | not used |
| `portfolio` (own website) | 1600×900 | drawn | used |
| `litly` (link page) | 1080×1080 | not drawn | used |

- Only LinkedIn shows the `plan` (drawing) and `model` (3D) steps together. The other places use one main picture (finished picture, then 3D, then drawing). `--detail` (small boxes, up to 2) is used only for YouTube.

**What you need.** Python, Pillow, and a font whose terms of use, as written in the file, are **the standard notice of the SIL Open Font License 1.1 and nothing else** (an added sentence or another record of terms refuses the font, even an OFL one). It looks for Noto Sans KR on Windows and stops with `font_not_found` if there is none (give one with `--font "<font file>"`). It does not download or ship a font. The terms in the `font` part of the answer are the words of the font file; they were not compared with the publisher's text.

**How to use it.**

1. Write the words in a UTF-8 `.json` file. Only `title` (1 or 2 lines) is required. `line` (one description line), `labels` (names under the pictures) and `places` (different words for one place) are optional.

   ```json
   {"title": ["First title line"], "line": "One description line", "labels": {"before": "Before"},
    "places": {"litly": {"title": "Short title"}}}
   ```

2. Check first. Nothing is made.

   ```bash
   python "<thumb_make.py>" --words-file "<words.json>" --for youtube litly --after "<finished picture>" --before "<before picture>" --check
   ```

3. If it says `ready: true`, make them.

   ```bash
   python "<thumb_make.py>" --words-file "<words.json>" --for youtube litly --after "<finished picture>" --before "<before picture>" --out-dir "<existing folder>" --name "<work name>"
   ```

4. Open a and b for each place; **you choose.**

**What it keeps to.**

- Each picture is placed **whole**. It is not cut, stretched or covered with words, and its colours are not changed. A small picture is enlarged by 1.25 at most (`picture_too_small`).
- Words go in exactly as given. It does not wrap or shorten lines, refuses play-button signs, and refuses words that do not fit. The Litly title is one line.
- **It cannot check that the before and after pictures show the same viewpoint.** It only looks at the proportions (more than 2% apart is refused). Open both pictures and check.
- It never overwrites a file with the same name, and if one place fails, no file is made at all.
- The answer is one JSON line. Only exit code 0 means success (2 = refused, 3 = no result).

**What Claude Code does.** Claude writes the instruction and runs only `--check`. Making the drafts is handed to Codex or Antigravity, and Claude asks once per work which one.

**Limits to know.** The hint hook was not changed, so plain words may not call the skill; if so, call `renderboss-thumbnail` by name. The upload size limits of the places were not checked. **Whether a new conversation really picks it up and runs it is unverified on all three: Claude Code, Codex and Antigravity.**

## The user approves once

Picture generation in Antigravity needs the user to **approve once** on the agy screen. This plugin never clicks the approval for them, never uses an option that skips approval, and never starts agy itself.

1. Make the job file with `--prepare`. Confirm indoor or outdoor and add `--space interior` or `--space exterior`.
2. Run `python "<render_guard.py>" --print-agy-handoff --job "<job file>"`. It prints the work folder, the command to open (`agy`), the sentence to paste and the commands to run in order (it only prints; it runs and saves nothing). The commands are for **Windows PowerShell**: paths are wrapped in single quotes (a `'` inside is doubled to `''`) so `$` and backticks pass through literally, and the same commands are also given as argument lists (`argv`). Paths containing a double quote or a line break are refused.
3. For an **edit of an existing picture**, `--prepare` in step 1 has already made `<name>_attempt1_send/input_padded.png` (the original with gray borders) from the checked copy, so there is no separate command. `pad.ratio_name` in the job file is the ratio to use. If you change the original, prepare again with a new `--attempt`. The only files to attach are those listed in `tool_call.referenced_image_paths`. If `input_padded.pad.json`, which the restore step needs, is missing, unreadable or not this job's, `--check-job` and step 2 stop before a picture is generated. A new-picture job is not padded; only the ratio is stated.
4. The user opens a terminal (Windows PowerShell), goes to the work folder, opens `agy`, pastes the sentence and approves on the screen when agy asks. For an edit, the sentence names the **padded file** as image 1 together with the ratio name and "same framing, no zoom, no crop, no shift, keep the gray borders".
5. Once the picture is saved, an edit first runs `agy_ratio.py unpad` (exit code 3 = ratio not kept) and `check` (with a mask, exit code 4 = alignment failed). If either fails, do not `--finalize`; generate again. If both pass, run the printed `--finalize` command to check the ratio and the record.

**Not verified:** real picture generation in Antigravity has no automated test (it uses the subscription and needs the user's approval). Unit tests cover only the printed handoff. The record of real generation is from the v0.16.0 Release: one indoor scene, one picture per photo style, checked by eye only. "Keep the objects" still showed small differences, and with "photo feel first" a chair back and a ceiling vent changed shape. The new `photo_first` wording was checked by eye only on 4 pictures (one indoor and one outdoor each with GPT and Antigravity): furniture and building shapes stayed and no new separate object was identified (small items could not be judged).

## Settings

There is no settings file you have to edit. You give values in the conversation or as command options.

| What to change | How |
|---|---|
| Folder for results | `render_guard.py --prepare --out-dir "folder"` (default `outputs/renderboss`) |
| Interior or exterior | `--space interior` or `--space exterior` |
| Photo style | `--photo-style keep_objects`, `--photo-style photo_first` or `--photo-style real_products` |
| Ratio (new picture) | One of the 7 supported ratios, such as `--aspect-ratio 16:9` |
| Location of ffmpeg (optional) | The `--ffmpeg "full path"` option or the environment variable (a setting that passes a value to programs) `RENDERBOSS_FFMPEG`. Current PowerShell window: `$env:RENDERBOSS_FFMPEG = "<full path of ffmpeg.exe>"` |
| Turn the plugin off or on (global) | `agy plugin disable sodam-renderboss` · `agy plugin enable sodam-renderboss` |

## Command list

In a conversation you ask in plain words and the AI runs the commands. To run them yourself, call the files in `<plugin folder>/scripts/` with `python`. Add `--help` after a command to see all options.

| File | Commands | What they do |
|---|---|---|
| `render_guard.py` | `--init` `--list-formats` `--preview-only` `--prepare` `--print-agy-handoff` `--check-job` `--finalize` `--send-copy` | Check the environment, list ratios, preview, make copies without hidden information, prepare the job file, print the sentence to paste, check the job file, verify the result |
| `agy_ratio.py` | `pad` `unpad` `check` | Fit the ratio, restore the original size, check alignment |
| `cut_compare.py` | `sheet` `table` | Put cuts side by side, table of differences |
| `retouch_check.py` | `compare` `preflight` `run` | Retouch check |
| `render_gate.py` | `check` `review` `video-check` | Render check, review records, check before a video |
| `av_check.py` | `pace` `duration` `sheet` `compare` | Narration pace, length, video samples, start and end comparison |
| `plan_compare.py` | see `--help` | Compare a drawing table with a 3D model table |
| `video_steady.py` | `still` `topaz` `measure` | Video shimmer reduction and shimmer numbers |
| `video_motion.py` | `title` `compare` | Titles on video, before/after video |
| `thumb_make.py` | `--words-file` `--for` `--check` | Thumbnail drafts for each place |

If Pillow is missing, `--init` may install it from the internet with `pip` (the Python installer). Use `--init --no-install` to only check. The installer `install.py` and the `agy plugin` commands are under [Installation](#installation) and [Uninstalling](#uninstalling).

## How it works and workflow

The 3 pictures below are written in Mermaid (a format that draws pictures from text). If you see code instead of a picture, your viewer does not support it: read the text under the picture or open the page on the GitHub website.

#### Figure 1. Order of work

The order from your request to the report.

```mermaid
flowchart TD
    A["You: ask in plain words"] --> M["Photo conversion: choose the photo style before preparing (consent asked together)"]
    M --> B["Prepare the job file: render_guard.py --prepare"]
    B --> P["When editing: --prepare also makes the ratio-fitted attachment"]
    P --> C{"Consent to generate (asked once, if not yet given)"}
    C -->|"No"| S["No picture is made"]
    C -->|"Yes"| K{"Check the job file before sending: --check-job"}
    K -->|"Problem"| Z["Stop and report the message as it is"]
    K -->|"Passed"| G["If agy asks to approve the tool, you approve it yourself"]
    G --> D["Antigravity built-in image generation"]
    D --> R["When editing: restore and check, unpad, check"]
    R -->|"Failed"| X["Report the failure as it is"]
    R -->|"Passed"| F["Verify the result: render_guard.py --finalize"]
    F -->|"Exit code not 0"| X
    F -->|"Exit code 0"| V["Compare original and result by eye"]
    V --> H["Report to you"]
```

1. You ask. When turning a 3D or draft picture into a photo, you choose the photo style before preparation (once per project; with no answer nothing is prepared). Then a job file and an instruction are made.
2. When editing an original, gray borders are added to reach a supported ratio. A new picture skips this.
3. You are told the tool, the expected time and the number of generations, and asked once (not again if you agreed with the photo style question). Without your yes nothing is made.
4. Before sending, `--check-job` checks the job file and stops on a problem. If it passes, Antigravity built-in image generation draws the picture. If agy asks to approve the tool, you approve it yourself.
5. For an edit, the original size is restored and alignment is checked. A ratio mismatch is reported. When a masked job fails the alignment check, you choose whether to generate again.
6. The result is verified, compared by eye and reported.

## Architecture and file locations

#### Figure 2. Structure

How the plugin parts, image generation and your work folder are connected.

```mermaid
flowchart LR
    U["You"] --> AG["Antigravity conversation agy"]
    subgraph PLUG["RenderBoss plugin"]
        HK["One-line hint hook: hooks"]
        SK["Procedure: skills/renderboss"]
        SC["Code: scripts"]
    end
    subgraph SVC["Antigravity service"]
        GEN["Built-in image generation"]
    end
    subgraph WORK["Work folder on your PC"]
        IN["Original pictures"]
        OUT["Results and records: outputs/renderboss"]
    end
    HK --> AG
    AG --> SK
    AG --> SC
    AG -->|"after you agree"| GEN
    GEN --> OUT
    IN --> SC
    SC --> OUT
```

| Part | What it does |
|---|---|
| Hook `hooks/` | Adds a one-line hint to building picture and video-shimmer requests. |
| Procedure `skills/renderboss/SKILL.md` | The order and promises the AI follows. The detailed steps for comparing cuts and for the check before video are in `references/` next to it. |
| Code `scripts/` | Job preparation, ratio fitting, verification and comparison tools. |
| Built-in image generation | Draws the picture. It is a service outside this plugin. |
| Work folder | Originals are only read; results and records are saved as new files. |

Where the files are in the repository.

```text
agy/
├─ README.md, README.en.md
├─ install.py                  project-folder installer
├─ tests/                      automated tests
└─ plugins/sodam-renderboss/
   ├─ plugin.json              version and name
   ├─ hooks.json, hooks/       automatic hint
   ├─ skills/renderboss/       procedure
   ├─ skills/renderboss-video/ procedure for video shimmer
   ├─ skills/renderboss-motion/ procedure for titles and before/after video
   ├─ skills/renderboss-thumbnail/ procedure for thumbnail drafts
   ├─ scripts/                 tool code
   ├─ assets/logo.svg          logo
   ├─ requirements.txt         Python package needed
   └─ LICENSE, NOTICE, LICENSES/
```

## Security and data flow

#### Figure 3. Where your pictures go

This separates the work done on your PC from what is sent to the Antigravity service.

```mermaid
sequenceDiagram
    participant U as You
    participant AG as Antigravity conversation
    participant SC as Plugin scripts
    participant GN as Built-in image generation
    U->>AG: Give the picture and the change
    opt Turning a picture into a photo
        AG->>U: Ask the photo style (and consent to generate)
        U-->>AG: Chosen style
    end
    AG->>SC: Prepare the job file (your PC)
    SC-->>AG: Job file and instruction
    opt No consent yet
        AG->>U: State tool, time, one generation and ask
        U-->>AG: Yes
    end
    AG->>SC: Check the job file, --check-job (your PC)
    SC-->>AG: Passed (on a problem it stops and reports)
    opt agy asks to approve the tool
        U->>AG: Approve it yourself on screen
    end
    AG->>GN: Send the instruction and pictures
    GN-->>AG: Picture
    AG->>SC: Restore, check alignment, verify (your PC)
    SC-->>AG: Exit code and details
    AG-->>U: Result and points to check
```

- To draw, the instruction and pictures are sent to the Antigravity service. When the AI opens a picture in the conversation, it may also go through that service.
- Preparation, restoring and verification by the scripts happen on your PC. Exception: the Pillow install by `--init` downloads from the internet.
- Originals are only read; results are saved as new files.
- More cautions are under [Privacy and external transfers](#privacy-and-external-transfers).

## Updating

First fetch the latest version of `https://github.com/sodam-ai/SoDam-RenderBoss` (`git pull` or download a new ZIP). Update the way you installed, then start a new conversation. If you have both copies, [remove one](#uninstalling).

**Global install:** there is no `agy plugin update` command. Run the install command again:

```powershell
agy plugin install "<downloaded repository>\agy\plugins\sodam-renderboss"
```

The whole installed folder is replaced, so files you edited or added inside it are lost. Back them up first if you need them.

**Project-folder install:** run the installer again for the same project folder:

```bash
python agy/install.py --project "<your-project-folder>"
```

The installer verifies SHA-256 hashes recorded in `.renderboss-install.json`. If you edited any managed file or added extra files inside the plugin folder, it refuses to overwrite or delete your changes and lists them.

## Going back to an earlier release

**Global install:** run `agy plugin install` again with the `agy\plugins\sodam-renderboss` folder of the release you want. Going back with a global install was not tested (**unverified**). The steps below are for the **project-folder install**.

Use this when a new version causes trouble and you want the release just before it. The installer "updates" the same way when you run an earlier release's `install.py`, so run the installer of the release you want against the same project folder. **Past test (2026-12-17, before this 0.2.0):** in a temporary project folder, 0.1.7 was installed, then rolled back with the installer of v0.2.7 (0.1.6), then uninstalled. Going from the current 0.3.0 back to 0.1.7 (v0.2.8) has **not been tested yet (unverified)**.

1. **Back up the current install (recommended).** Copy the whole `<your-project-folder>/.agents/plugins/sodam-renderboss` folder somewhere else.
2. On the [Releases page](https://github.com/sodam-ai/SoDam-RenderBoss/releases), download and unpack the source ZIP of the release you want (for example `v0.2.7`), or run `git checkout v0.2.7` in a folder where you cloned the repository.
3. In that release folder, run the preview first. It shows "update target … (version 0.1.6)" and the list of files to be copied. The version in parentheses is that of the installer of the release you are going back to (0.1.6 in this example), not the installed version. In the example this step previews the replacement of 0.1.7 with 0.1.6; replacing 0.3.0 with 0.1.7 works the same way but was not run.

   ```bash
   python agy/install.py --project "<your-project-folder>" --dry-run
   ```

4. Run the same command without `--dry-run`. "Update completed (version 0.1.6 …)" means you went back.
5. It applies from the **next** `agy` conversation started in that folder.

The installer verifies the SHA-256 hashes in `.renderboss-install.json`, so if you edited a file inside the plugin folder or added extra files, it refuses to overwrite and lists them. Check that list first and rely on the backup from step 1. To go back up to the latest version, run the latest release's installer the same way.

**Not verified:** version pairs other than 0.1.7 ↔ 0.1.6 (including 0.3.0 and 0.2.0 → 0.1.7), behavior in a real Antigravity conversation after going back, and whether Antigravity asks again to trust the folder. This guide describes no hook reapproval step like the Codex edition has.

## Uninstalling

**Global install**

```powershell
agy plugin uninstall sodam-renderboss
```

This deletes the `%USERPROFILE%\.gemini\config\plugins\sodam-renderboss` folder. To only switch it off use `agy plugin disable sodam-renderboss`, and `agy plugin enable sodam-renderboss` to switch it on again. Empty list files (`config.json`, `import_manifest.json`) and an empty `plugins` folder stay in the `config` folder. `.gemini\antigravity-cli\plugin_data\sodam-renderboss` may also remain.

**Project-folder install**

```bash
python agy/install.py --project "<your-project-folder>" --uninstall
```

This removes only files managed by the installer and the marker file, leaving `.agents/` and `.agents/plugins/` intact. Add `--dry-run` to preview what would be removed.

## Running the tests (developers)

These are the same commands the automated checks (CI) use. After getting the repository, run this inside the `agy/` folder. The test commands for the root and `codex/` are in the testing chapter of the [root guide](../README.en.md).

```bash
python -B -X utf8 -m unittest discover -s tests
```

The code check is `python -m ruff check --no-cache scripts tests agy` from the repository root. What differs by operating system is in [`docs/platform-notes.en.md`](../docs/platform-notes.en.md).

## Known Limitations

- **A global install in a real conversation is unverified**: it was not checked whether the hint hook runs in a signed-in Antigravity conversation. If no hint appears, use the project-folder install or ask it to follow the renderboss procedure.
- **Keeping both copies**: With both a global and a project-folder install, the hint may appear twice. We recommend the global install only. Remove an existing project copy with `python agy/install.py --project "<your-project-folder>" --uninstall`. A project copy of 0.13.2 or older keeps the old judgement, so it may add a hint to unrelated requests.
- **Building names**: A building name outside the built-in list (for example "Cloud Architecture Lab") can be read as IT design, so there may be no hint.
- **7 fixed aspect ratios only**: Antigravity's built-in image generator supports only `1:1, 2:3, 3:2, 3:4, 4:3, 9:16, 16:9`. New images must choose one of those 7; edits pad onto gray borders and crop back. `render_guard.py --list-formats` also shows only those 7 and lists the unsupported `21:9`, `4:5` and `5:4` separately with the closest supported ratio (`16:9`, `3:4`, `4:3`).
- **Whole-image redraw**: The built-in tool redraws the entire image. In one measured `pad → AGY edit → unpad` test run, post-crop shift was `0 px` and total runtime was `204 s` (including one HTTP 503 retry); typical runs take about 3–6 minutes depending on tool version and account state.
- **Resolution not guaranteed**: Output pixel resolution is not guaranteed.
- **The check before a video (`video-check`) only compares records**: a made-up record, a cut left out or a wrongly named kind is not noticed, and nothing is blocked if the video tool does not run it.
- **Video shimmer reduction (`video_steady.py`, since 0.17.0) does not remove shimmer for sure.** With `still` everything in the picture stops; `topaz` only reduces it and fine texture can become smoother. The effect on real architecture videos is unverified, and the `measure` numbers are not a verdict.
- **Limits of video titles and before/after (`video_motion.py`, since 0.18.0):** there is no hint hook, copied sound may be silent in some players, it cannot tell whether two pictures show the same view, and both the terms for Malgun Gothic in video and the behaviour in a new conversation are unverified.
- **Limits of thumbnail drafts (`thumb_make.py`, since 0.19.0):** the hint hook was not changed, it cannot check that before and after show the same viewpoint, and the upload size limits of the places and the behaviour in a new conversation are unverified.
- **A real generation with the interior instruction is unverified.**
- **C2PA provenance is lost**: the C2PA provenance in Antigravity's original JPG (a record inside the file saying who made it and with what) is gone after saving as PNG or running `--finalize` (observed in 2 real calls on 2026-12-17). Keep the original JPG separately if you need it.
- **Internal storage**: Input image copies and generated outputs may remain in Antigravity's internal folders; be cautious with sensitive images.
- **Local paths** can appear in the command output. The `*.pad.json` file records the dimensions and crop area.
- **Tested environment**: Measured and tested on Windows with Antigravity CLI `1.5.28`. On `1.5.29` (2026-12-11), a live workspace install was also checked: the hint arrives in a new conversation for an architectural request, nothing is added for an unrelated request, and install, update, and uninstall all completed.

## Privacy and external transfers

**AI draft pending legal review.**

Use the [transfer notice and delivery checklist](../docs/transfer-and-delivery.en.md) to document each transfer, check remote copies and rights, and choose AI wording for clients before use and at delivery.

- **Before uploading**, confirm that the client permits external processing. External generation or review sends the photos, instructions and any results you submit to the service. Check retention, training and deletion settings for your account and the applicable terms for [Antigravity](https://antigravity.google/terms/). Keep restricted material out of chats. Remove unnecessary faces, addresses, licence plates, drawing title blocks and image location data.
- **Hidden information in pictures you hand over**: the procedure attaches and opens copies, not the originals. The copies drop information you cannot see, such as PNG text chunks, EXIF, XMP and comments (where PC folder paths or a location can sit). PNG, JPEG and WebP are not recompressed, and the colour profile (ICC) and orientation are kept (text inside the colour profile stays). If a copy cannot be made the work stops instead of using the original. BMP, GIF and TIFF become a PNG copy only for the usual colours of 8 bits or fewer per colour; other formats and colours (16-bit TIFF, a BMP or GIF with a colour profile, TGA, PPM and so on) get no copy and the work stops. Every file that may be attached is listed with its hash in `send_files` of the job JSON, and right before handing over `--check-job` confirms that all of them are exactly what `--prepare` made. A failed prepare removes only the files that run made. The padded file also keeps the gamma and colour coordinates of a PNG without ICC, and for an edit, `--prepare` makes the padded file too. A picture whose colour and quality are not confirmed to stay (a 16-bit PNG, colour included, a moving PNG or WebP, a non-RGB ICC profile, CMYK and so on) is not padded: the step stops and makes nothing. Transparent parts are still laid over gray as before. The `…_send` folders in the work folder can be deleted once review is finished. **Not removed:** what is visible in the picture, files you attach directly in a chat, and text written in instructions or chat (including the paths needed to open files).
- **Before sharing**, inspect the output folder. Job records (`*_job.json`, `*_manifest.json`) can contain full paths on your PC. Check image metadata and share only the intended files. Deleting local files does not remove server copies or backups.
- **Before delivery**, confirm the rights to use the original photos and plans for the intended purpose and check consent for identifiable people.

## Troubleshooting

- If Node.js is missing, the hint hook fails and an error may be shown (not tested with Antigravity on a PC without Node.js). The automatic hint is omitted and your work continues.
- **Hint does not appear**:
  1. Make sure you started a **new** `agy` conversation after installing (in that folder for a project install).
  2. Verify `node --version` works in your terminal (`node` must be on `PATH`).
  3. Validate the plugin folder (read-only):
     ```powershell
     # global install (PowerShell)
     agy plugin validate "$env:USERPROFILE\.gemini\config\plugins\sodam-renderboss" --strict --json
     # project-folder install
     agy plugin validate "<your-project-folder>/.agents/plugins/sodam-renderboss" --strict --json
     ```
  4. For a global install, also check that `agy plugin list` shows it as enabled.
- **Pillow missing error**:
  - Run `python -m pip install --user "Pillow>=10,<13"` and verify with `python "<plugin-folder>/scripts/render_guard.py" --init --no-install`.
- **`unpad` exits with code 3**:
  - The image tool did not preserve the requested ratio, so cropping back would distort the building. Retry with a new attempt (`--attempt 2`).
- **`check` exits with code 4 (not aligned)**:
  - For masked edits, do not run `--finalize` on that job; either retry (`--attempt 2`) or start a new unmasked job for visual-inspection-only review.

## Frequently asked questions (FAQ)

| Question | Answer |
|---|---|
| Does this plugin draw the pictures itself? | No. Antigravity built-in image generation draws them; the plugin helps with the order, records and checks. |
| Does it stay 100% the same as the original? | Not guaranteed. The whole picture is redrawn, so compare the result with the original. |
| Does it cost money? | The plugin code is free. Image generation uses your Antigravity subscription allowance. |
| The hint does not appear. | See [Troubleshooting](#troubleshooting), or say "do it with the renderboss procedure". |
| Does it make video or 3D? | It does no AI video generation and no 3D. The [shimmer reduction tool](#video-shimmer-reduction-tool) makes a video from one photo or redoes an existing video, and there are a [title and before/after tool](#video-title-and-beforeafter-tool) and video check tools. |
| May I use it commercially? | See [License and commercial use](#license-and-commercial-use). The code license and the rights to services and photos are separate. |

## Update summary

The current edition is **Antigravity 0.20.0**. Details for each version are in the [changelog](../CHANGELOG.en.md).

<details>
<summary>Updates that include the Antigravity edition (newest first)</summary>

- Claude Code 0.22.0 · Codex 0.22.0 · Antigravity 0.21.0 (2027-01-02, Release v0.22.0) Intent-to-scene page and video samples for review
- Claude Code 0.21.0 · Codex 0.21.0 · Antigravity 0.20.0 (2027-01-01, Release v0.21.0) Four review checks
- Claude Code 0.20.0 · Codex 0.20.0 · Antigravity 0.19.0 (2027-01-01, Release v0.20.0) Thumbnail drafts
- Claude Code 0.19.0 · Codex 0.19.0 · Antigravity 0.18.0 (2027-01-01, Release v0.19.0) Video titles and before/after video
- Claude Code 0.18.1 · Codex 0.18.1 · Antigravity 0.17.1 (2026-12-31, Release v0.18.1) The hint also appears for video shimmer
- Claude Code 0.18.0 · Codex 0.18.0 · Antigravity 0.17.0 (2026-12-31, Release v0.18.0) Less video shimmer
- Claude Code 0.17.0 · Codex 0.17.0 · Antigravity 0.16.0 (2026-12-30, Release v0.17.0) A photo style that redraws props like real products
- Claude Code 0.16.3 · Codex 0.16.3 · Antigravity 0.15.3 (2026-12-30, Release v0.16.3) Remove hidden information from pictures handed over
- Claude Code 0.16.2 · Codex 0.16.2 · Antigravity 0.15.2 (2026-12-29, Release v0.16.2) Reduce the square seams of masked edits
- Claude Code 0.16.1 · Codex 0.16.1 · Antigravity 0.15.1 (2026-12-28, Release v0.16.1) Photo feel first keeps the furniture and adds no new objects
- Claude Code 0.16.0 · Codex 0.16.0 · Antigravity 0.15.0 (2026-12-27, Release v0.16.0) Choose the photo style and compare cuts side by side
- Claude Code 0.15.2 · Codex 0.15.2 · Antigravity 0.14.2 (2026-12-27, Release v0.15.2) Stop when the job file's folder cannot be confirmed
- Claude Code 0.15.1 · Codex 0.15.1 · Antigravity 0.14.1 (2026-12-27, Release v0.15.1) Hint for everyday wording, missing reference notice
- Claude Code 0.15.0 · Codex 0.15.0 · Antigravity 0.14.0 (2026-12-26, Release v0.15.0) New keys for the check before a video, light description notices
- Claude Code 0.14.3 · Codex 0.14.3 · Antigravity 0.13.3 (2026-12-26, Release v0.14.3) Quieter on some IT design requests, Antigravity global install guide
- Claude Code 0.14.2 · Codex 0.14.2 · Antigravity 0.13.2 (2026-12-26, Release v0.14.2) Odd-angle video turns and cut-off answers
- Claude Code 0.14.1 · Codex 0.14.1 · Antigravity 0.13.1 (2026-12-26, Release v0.14.1) What a ‘confirmed’ unit means
- Claude Code 0.14.0 · Codex 0.14.0 · Antigravity 0.13.0 (2026-12-25, Release v0.14.0) Check before a video, interior instruction
- Claude Code 0.13.1 · Codex 0.13.0 · Antigravity 0.12.0 (2026-12-25, Release v0.13.1) Smaller Claude install
- Claude Code 0.13.0 · Codex 0.13.0 · Antigravity 0.12.0 (2026-12-24, Release v0.13.0) Wall end distance
- Claude Code 0.12.2 · Codex 0.12.2 · Antigravity 0.11.2 (2026-12-24, Release v0.12.2) Fewer slanted walls swap partners
- Claude Code 0.12.1 · Codex 0.12.1 · Antigravity 0.11.1 (2026-12-23, Release v0.12.1) Crossing walls no longer lose their partner
- Claude Code 0.12.0 · Codex 0.12.0 · Antigravity 0.11.0 (2026-12-23, Release v0.12.0) Drawing tables can mark rounded walls
- Claude Code 0.11.0 · Codex 0.11.0 · Antigravity 0.10.0 (2026-12-23, Release v0.11.0) The drawing and 3D tables can be seen as an overlay picture
- Claude Code 0.10.1 · Codex 0.10.1 · Antigravity 0.9.1 (2026-12-23, Release v0.10.1) The door type cell of a table is accepted
- Claude Code 0.10.0 · Codex 0.10.0 · Antigravity 0.9.0 (2026-12-23, Release v0.10.0) Partial comparison of partly read drawing and model tables added
- Claude Code 0.9.0 · Codex 0.9.0 · Antigravity 0.8.0 (2026-12-22, Release v0.9.0) Video sample sheet, start and end comparison, drawing and model table comparison added
- Claude Code 0.8.0 · Codex 0.8.0 · Antigravity 0.7.0 (2026-12-20, Release v0.8.0) Video and sound length check added, repeat rules of review records tightened
- Claude Code 0.7.0 · Codex 0.7.0 · Antigravity 0.6.0 (2026-12-20, Release v0.7.0) Narration pace check and unseen box added
- Claude Code 0.6.1 · Codex 0.6.1 · Antigravity 0.5.1 (2026-12-19, Release v0.6.1) Hook-approval note and review error wording
- Claude Code 0.6.0 · Codex 0.6.0 · Antigravity 0.5.0 (2026-12-19, Release v0.6.0) Render check tool added
- Claude Code 0.5.0 · Codex 0.5.0 · Antigravity 0.4.0 (2026-12-18, Release v0.5.0) Retouch check tool added
- Claude Code 0.4.4 · Codex 0.4.4 · Antigravity 0.3.2 (2026-12-18, Release v0.4.4) Send summary error text without the typed path
- Claude Code 0.4.3 · Codex 0.4.3 · Antigravity 0.3.2 (2026-12-18, Release v0.4.3) External send summary tool
- Claude Code 0.4.2 · Codex 0.4.1 · Antigravity 0.3.2 (2026-12-18, Release v0.4.2) Antigravity approval handoff output
- Claude Code 0.4.1 · Codex 0.4.1 · Antigravity 0.3.1 (2026-12-18, Release v0.4.1) Honest size record and a documentation fix
- Claude Code 0.4.0 · Codex 0.4.0 · Antigravity 0.3.0 (2026-12-18, Release v0.4.0) Richer manifest and standard realism instruction
- Claude Code 0.3.0 · Codex 0.3.0 · Antigravity 0.2.0 (2026-12-17, Release v0.3.0) Purpose for reference images
- Claude Code 0.2.8 · Codex 0.2.7 · Antigravity 0.1.7 (2026-12-17, Release v0.2.8) Config safety, recovery hints and ratio guard
- Claude Code 0.2.7 · Codex 0.2.6 · Antigravity 0.1.6 (2026-12-17) C2PA provenance limit documented
- Claude Code 0.2.4 · Codex 0.2.5 · Antigravity 0.1.5 (2026-12-15) Cleanup after a failed save
- Claude Code 0.2.3 · Antigravity 0.1.4 (2026-12-15) Safer cleanup after a failed save
- Antigravity edition 0.1.3 — 2026-12-14 Plugin logo added
- 0.2.2 (Claude Code edition) · Codex edition 0.2.4 · Antigravity edition 0.1.2 — 2026-12-14 No more writing through links
- 0.2.1 (Claude Code edition) · Codex edition 0.2.3 · Antigravity edition 0.1.1 — 2026-12-12 First run of a new user and simultaneous runs
- 0.2.0 — 2026-12-11 Three editions in one repository (Claude Code, Codex, Antigravity)

</details>

## License and commercial use

*This section is for reference and is not legal advice. Ask a lawyer before public or commercial distribution.*

New contributions are licensed under **Apache License 2.0** ([LICENSE](plugins/sodam-renderboss/LICENSE)). The upstream `architectural-render-guard` **MIT License** notice is retained in [LICENSES/MIT-upstream.txt](plugins/sodam-renderboss/LICENSES/MIT-upstream.txt). See [NOTICE](plugins/sodam-renderboss/NOTICE) for full lineage and attribution.

For the other two editions (Claude Code and Codex), see the [repository root README](../README.en.md).

| Item | Details |
|---|---|
| License | **Apache License 2.0** (SPDX: `Apache-2.0`) |
| Copyright holder | **SoDam AI Studio**, 2026 (newly written parts only) |
| Use, change, copy, redistribute, sell | Allowed for this code. Keep a copy of the license and the copyright notices, mark changed files, and pass on the `NOTICE` contents. |
| Duty to publish source | None. |
| Patents, trademarks, warranty | Contributors grant a patent license, which ends if you bring a patent lawsuit. No rights to names or trademarks. No warranty ("as is"). |

Check commercial use for each component separately.

| Component | Note on commercial use |
|---|---|
| This plugin code | Allowed if the Apache-2.0 conditions are met |
| Pillow (installed separately, MIT-CMU) | Not redistributed here. Check its license notice. |
| Antigravity | The commercial terms of the service are **unverified**. Check them yourself. |
| Python, Node.js, ffmpeg (installed separately) | Check each official source and the license of the build you downloaded ([third-party notices](../THIRD_PARTY_NOTICES.md)). |

- The license of this plugin alone does not mean every component may be used commercially.
- Rights to photos, buildings and drawings, and the portrait and privacy rights of people in photos, are not part of this license. Check them yourself before publishing, selling or delivering results.
