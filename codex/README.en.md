# SoDam RenderBoss Codex edition

[한국어](README.md)

## Contents

0. [Read this first](#read-first) (API key and sign-in conditions) · [Current Release](#release-status) · [About the repository](#repository)
1. [Features](#features)
2. [Prerequisites and downloads](#prerequisites)
3. [Installation](#installation)
4. [Quick start](#quick-start)
5. [Usage and commands](#usage)
6. [How it works, workflow, and architecture](#workflow)
7. [Files and documents](#files)
8. [Security and data flow](#security)
9. [Troubleshooting](#troubleshooting)
10. [FAQ](#faq)
11. [Update summary](#updates)
12. [Copyright, license, and commercial use](#legal)

<a id="read-first"></a>
## Read this first

<a id="release-status"></a>

> Documentation date: 2027-01-02 · Current Release: `v0.22.0 — 마지막 한 장 '의도 → 장면'과 네 칸 확인 (Claude 0.22.0 · Codex 0.22.0 · Antigravity 0.21.0)` (plugin version `0.22.0+codex.20270102022103`) · folder `codex/` of `sodam-ai/SoDam-RenderBoss`

This plugin helps you create or edit architectural images with **Codex's built-in image generation tool**. It prepares instructions to preserve the building and records checks on the result. **You do not need a user API key or Gemini.** You do need to sign in to Codex and have access to its built-in image tool in the current task. Running the Python command alone does not generate an image.

<a id="repository"></a>

**Repository:** The distribution target for this keyless edition is the public repository [`sodam-ai/SoDam-RenderBoss`](https://github.com/sodam-ai/SoDam-RenderBoss). The Codex edition is in codex/. The earlier upstream project [m174460635/architectural-render-guard](https://github.com/m174460635/architectural-render-guard) is a different edition that requires an API key.

<a id="features"></a>
## 1. Features

- **New images:** Describe the building and desired appearance; Codex calls its built-in tool to generate an image.
- **Edit an image:** The first image is the building to edit. Additional images are references for materials, color, or surroundings.
- **Preservation instructions:** The prompt calls out massing, floors, roofline, camera, door and window count and positions, entrance, stairs, ramp, rails, and signage.
- **Local partial edits:** A same-size RGBA PNG mask makes **transparent pixels editable** and restores opaque pixels from the original at the end. Inspect the seam by eye.
- **Review material:** Input and output previews, actual output dimensions, aspect-ratio checks, and errors are saved. A person must compare building details with the original. From v0.21.0 the review also checks support, overlap, facing, and shadow direction and length against the original.
- **Less video shimmer (since v0.18.0):** a shimmering architecture video is made again from one photo, or redone with the installed Topaz Video AI, and the shimmer is measured. This is not AI video generation ([details](#video-steady)).
- **Video titles and before/after (since v0.19.0):** puts your own title on a video or photo and makes a comparison video from two before/after pictures. Codex runs it directly ([details](#video-motion)).
- **Thumbnail drafts (since v0.20.0):** two drafts for each place from your pictures and your own words. Codex runs it directly ([details](#thumbnail)).
- **Intent to scene (since v0.22.0):** after finishing your own work with AI, call `renderboss-intent` by name to make its final page. Record what you saw in the two images. [What to prepare, caption rules, and video review](../README.en.md#intent-page)

**Limits:** The default `2K` is a request, not an output guarantee. The actual built-in-tool result is measured afterward. A live generation and edit on 2026-09-27 each produced `1672×941`. Exact pixels, perfect preservation of every building element, and streaming partial images are not guaranteed. You may upscale an approved result in another tool.

<a id="prerequisites"></a>
## 2. Prerequisites and downloads

| Item | Purpose | Where to get or check it |
| --- | --- | --- |
| Windows PC and file space | The commands below use Windows PowerShell. | Prepare a folder for images and results. |
| Codex account and sign-in | The built-in image tool runs through Codex, with no user API key. | Start at [OpenAI Codex](https://openai.com/codex/). Tool access depends on account and task environment. |
| Codex CLI | Runs the `codex plugin` installation commands; you can work in the desktop app afterward. | Follow the Windows path in the [official Codex CLI guide](https://learn.chatgpt.com/docs/codex/cli). |
| Python and pip | Run the local preparation and review scripts. | Install from [Python's official downloads](https://www.python.org/downloads/) and check the PATH option. |
| Pillow | Reads images and creates previews, masks, and PNG files. | Install with the `requirements.txt` command below. |
| Git | Registers the GitHub marketplace or downloads the public repository. | Install [Git for Windows](https://git-scm.com/download/win). It is needed for direct installation from GitHub. |
| Input image | Needed only when editing an existing building. | Prepare a PNG/JPEG or other supported image you own or have permission to use. |
| ffmpeg (optional) | Used for video checks and shimmer reduction. | [Official FFmpeg download page](https://ffmpeg.org/download.html). The license depends on the build you get. |
| Topaz Video AI (optional, Windows) | Only for reducing the shimmer of a moving cut. A separate commercial program, not distributed with this plugin. | [Topaz Labs](https://www.topazlabs.com/) |

**Getting the keyless project:** Use this local folder or run `git clone https://github.com/sodam-ai/SoDam-RenderBoss.git`. You can also use Code → Download ZIP on the GitHub repository. After downloading, open the codex/ folder. Do not use public upstream as the keyless download. Check that `codex/plugins/architectural-render-guard/.codex-plugin/plugin.json` describes `Keyless` and `Codex built-in`; do not run installers from unknown sources.

PowerShell is Windows' command window. Open **PowerShell** from Start and paste each command below. Keep quotes around paths with spaces.

<a id="installation"></a>
## 3. Installation

### 3-1. Check programs needed for marketplace installation

```powershell
codex --version
git --version
```

If `codex` or `git` is missing, install it and open a fresh PowerShell window. **Registering and installing the marketplace plugin** does not require Python or Pillow. **Actually using the installed plugin to work on images** does require Python and Pillow for its preparation and finalization scripts, so complete step 3-3 as well.

### 3-2. Install the plugin from the GitHub marketplace

First authenticate to GitHub with an account that can access this the public repository repository. Git and Codex CLI are required. These commands register the repository marketplace and install its plugin. **Ordinary installation does not require a Python build command.**

```powershell
codex plugin marketplace add https://github.com/sodam-ai/SoDam-RenderBoss.git --ref main
codex plugin add architectural-render-guard@architectural-render-guard
codex plugin list
```

Confirm that `architectural-render-guard@architectural-render-guard` is `installed, enabled`. The plugin is installed from GitHub's `codex/plugins/architectural-render-guard/` directory. If you registered the old marketplace, run `codex plugin marketplace remove architectural-render-guard`, add the new marketplace with the command above, and approve the hook once again. Open a **new Codex task** afterward. For a ZIP or offline transfer, build a local package with `python scripts/build_local_marketplace.py --out-dir "<new folder>"`, register the resulting folder with `codex plugin marketplace add "<output folder>"`, and install with `codex plugin add architectural-render-guard@architectural-render-guard-keyless-local`.

**Trust approval for the guidance hook (0.2.2 or later).** This plugin includes a `UserPromptSubmit` hook that adds one line of guidance to requests that look like architectural-image work (where the skill file is, confirm with the user before generating, never overwrite the original). Detection is word-based, so an unrelated architecture question can also get the line; the line itself says to ignore it when the work is not about images. Since 0.18.1, a message that reports shimmer or flicker in a building video or asks to fix it gets a line pointing to `renderboss-video` instead. The video hint is meant to stay quiet for: requests that neither say shimmer is happening nor ask to fix it (a new video with flickering windows, or just the words "building video shimmer"), a cut only described as already made from one photo, asking only for another job such as subtitles, trimming or music, or only for monitor settings, with no request to fix the shimmer; videos not about buildings (games, lectures, family); flicker of a screen, code, app or LED; camera shake; drawing, CAD and BIM requests, and work inside Blender, SketchUp or Revit. A request to fix shimmer in a video already rendered with these tools does get the hint. Not covered yet: a request to make a still-cut video from one photo, with no shimmer mentioned and no fix asked, gets no video hint (a follow-up task; call `renderboss-video` by name). The hook only picks the topic. A message that asks for a new video or refuses the fix may still get the hint when it mentions shimmer. The hint says to follow it only to check or fix the shimmer of an existing building video, and otherwise to ignore it and follow the user; the AI that reads it decides. Still, a message that asks for another job such as subtitles or file size, with no request to fix the shimmer, may get no hint even if it mentions shimmer. It goes by words, so it can miss or over-add, and whether a new conversation really picks up the skill is unverified. The hook only adds guidance: no blocking, no file writes, no network. Codex does not run a new hook until you trust it, so after installing or updating, open a new Codex session, choose `1. Review hooks` on the `Hooks need review` screen, check that the hook's source is `architectural-render-guard@architectural-render-guard` (its command loads `renderboss-hint-codex.mjs`), and press `t` to trust **only that hook** (`2. Trust all and continue` trusts every hook waiting for review at once, so check first). The official Codex documentation says the same review is available through `/hooks`. Without approval the plugin and skill stay installed, but the guidance line is not added. On 2026-12-08 on this PC, after GitHub `main` was updated and Codex fetched a fresh installed copy (so the folder fingerprint changed), the guidance line did not arrive. This is behavior seen on this PC at that time (the Codex version then is not confirmed) and is not a guarantee for every version or situation. This document does not guarantee what the real approval state (Trusted in `/hooks`) becomes when the folder fingerprint changes, so after installing or updating, check `/hooks` in a new Codex session and approve again the same way only if it shows 'modified' (needs review). This document lives outside that folder (`codex/plugins/architectural-render-guard/`), so editing the documentation alone does not change the folder fingerprint. After the trust entry was added, the same request delivered the guidance to the model; this was verified on 2026-12-08 with Codex CLI 0.174.0. In a new chat of the Codex desktop app (0.174.0-alpha.17) the same day, the guidance also arrived while the approval was valid (the app's first test ran after the installed copy had changed, so it did not arrive; the `/hooks` state at that time is not confirmed).

### 3-3. Prepare Python and Pillow for actual image work

**Using the marketplace-installed plugin in a Codex conversation also requires** Python and Pillow. Install Python and pip, then run the commands below. The `requirements.txt` command and the following manual checks assume you separately downloaded the public repository and opened its **codex/ directory**. If you installed only the plugin, use `python -m pip install "Pillow>=10,<13"` for the same dependency before using it in Codex.

```powershell
python --version
python -m pip --version
python -m pip install -r requirements.txt
python scripts/render_guard.py --init --no-install
python scripts/render_guard.py --list-formats
```

`--init` checks the local skill file and Pillow. It **does not test access to the built-in image tool**. Requesting a real image in a new Codex task checks that part. This plugin alone cannot generate an image without account access and connectivity.

### 3-4. Developer testing and public repository delivery

```powershell
python -B -X utf8 -m unittest discover -s tests
python -m ruff check --no-cache scripts tests
python -m compileall -q scripts tests
python scripts/build_local_marketplace.py --out-dir outputs/release-check
git status --short
```

Ruff is a developer lint tool. If missing, install it with `python -m pip install ruff`; ordinary users do not need it. If a test fails, fix it before delivery. Choose a new build folder if the destination exists. Developers push only the **current reviewed and committed working branch**, then open a PR from that branch to `main` and review the changed files and tests. **Do not push directly to `main` or run `scripts/publish.ps1` during normal use.** This project needs no user API-key environment variable. Codex handles sign-in.

The `codex plugin marketplace add` and `codex plugin add` syntax was checked against this PC's CLI `0.156.1` help and installation status. Check `codex plugin --help` if your version differs. This documented installation uses the CLI; a separate desktop-only installation path was not verified. The test commands above are the same ones the automated checks (CI) use. Run them inside this folder (`codex/`); what differs by operating system, and what to check on macOS, is in [`docs/platform-notes.en.md`](../docs/platform-notes.en.md).

### 3-5. Updating, removing and going back to an earlier release

The command names and arguments below were checked in the help of Codex CLI 0.177.4 on 2026-12-17 (`codex plugin --help` and friends, read only). Installing, removing and going back were run for real in an **isolated temporary config folder** (`CODEX_HOME`). The `~/.codex` you actually use was not touched. Anything not verified is marked "not verified".

**Know the difference first.** A *marketplace* is the source you registered to fetch the plugin list; a *plugin* is the program installed from that source. They are removed separately.

| To do | Command | What was observed |
|---|---|---|
| Check installation | `codex plugin list -m architectural-render-guard` | Shows `installed, enabled` and the version (for example `0.22.0+codex.20270102022103`). |
| See registered marketplaces | `codex plugin marketplace list` | Shows registered names and locations. |
| Refresh the marketplace list (update step 1) | `codex plugin marketplace upgrade architectural-render-guard` | Works **only for marketplaces registered through Git**. For a marketplace registered from a local folder it fails with "not configured as a Git marketplace". |
| Remove the plugin | `codex plugin remove architectural-render-guard@architectural-render-guard` | Removes the plugin and cleans its local cache. The marketplace registration stays. |
| Remove the marketplace registration | `codex plugin marketplace remove architectural-render-guard` | Removes the registration (the source) and the downloaded marketplace folder. Remove the installed plugin separately with the command above. |

**Updating.** After refreshing the list with `marketplace upgrade`, check with `codex plugin list -m architectural-render-guard` that the new version is shown. This CLI's help has no separate `update` command for an installed plugin. Running `codex plugin add` again for the same plugin installs it again under the same name (checked with a local marketplace). Whether `upgrade` plus `add` really turns the installed copy into a newer GitHub version was **not verified**, because no newer version existed during the isolated test. After updating you may need to reapprove the hint hook as described in 3-2. After you update the plugin, start a new session (a new conversation in Claude Desktop) for the new version to take effect.

**Removing completely.** Run plugin removal first and marketplace removal second (this order was checked), then check the list again with `codex plugin list -m architectural-render-guard`.

```powershell
codex plugin remove architectural-render-guard@architectural-render-guard
codex plugin marketplace remove architectural-render-guard
```

**Going back to an earlier release.** The plugin entry of the GitHub marketplace points at the `main` branch (shown as `ref main` in the SOURCE column of `codex plugin list`). So even if you change `--ref` when registering the marketplace, the plugin is installed from the latest `main`. Install an earlier version from that release as a **local package** instead.

1. Write down the current version: `codex plugin list -m architectural-render-guard`.
2. Remove the current install and the marketplace registration with the two commands above.
3. On the [Releases page](https://github.com/sodam-ai/SoDam-RenderBoss/releases), download and unpack the source ZIP of the release you want (for example `v0.2.6`), or run `git checkout v0.2.6`, then build a local package from its `codex/` folder.

   ```powershell
   python scripts/build_local_marketplace.py --out-dir "<new folder>"
   ```

4. Register the folder you built and install from it.

   ```powershell
   codex plugin marketplace add "<new folder>"
   codex plugin add architectural-render-guard@architectural-render-guard-keyless-local
   ```

5. In `codex plugin list -m architectural-render-guard-keyless-local`, check `installed, enabled` and the version you went back to (the v0.2.6 release is `0.2.5+codex.20261215145206`), then start a **new task** in Codex.

**Hook reapproval.** As explained in 3-2, on 2026-12-08 on this PC the guidance line did not arrive after the installed copy changed (the Codex version then is not confirmed, and this is not a guarantee for every version or situation). Switching versions changes the folder contents, and a local package has a different marketplace name, `architectural-render-guard-keyless-local`, so the hook's source label also becomes `architectural-render-guard@architectural-render-guard-keyless-local`. After going back, check `/hooks` in a new Codex session; you **may need to approve the hook again**. The approval screen itself was not opened in the isolated test, so this is **not verified**. Without approval the plugin and skill still work; only the one-line hint is not added.

**Not verified:** the ZIP file downloaded from the GitHub page itself (the test used a ZIP made from the same tag with `git archive`), real image work after going back, and the same steps in the Codex desktop app.

### 3-6. When this happens, do this

| When | Do this |
|---|---|
| You moved or renamed the local package folder | The four commands below (remove, register the new path, install). `codex plugin list` only says `does not contain a supported manifest`. An install from GitHub does not depend on your folder. |
| You moved, copied or renamed the work folder | Run `--prepare` again with the pictures in the current folder and a new `--attempt` (or `--prefix`). |
| New PC | Prerequisites ([2](#prerequisites)), install ([3-2](#installation)), approve the hook, start a new task. A real session after approval is unverified. |
| Update | Follow [3-5](#installation). Before switching a local package to another folder, remove it first (`already added from a different source`). Updating a GitHub install to a newer version has not been tested. |
| Remove | The two commands in [3-5](#installation). Results in your work folder stay. |
| The local folder path contains `#` | It stops with `--ref is only supported for git marketplace sources`. Move to a path without `#`, or use the GitHub install in [3-2](#installation). |

After moving the local package folder:

```powershell
codex plugin remove architectural-render-guard@architectural-render-guard-keyless-local
codex plugin marketplace remove architectural-render-guard-keyless-local
codex plugin marketplace add "<new folder>"
codex plugin add architectural-render-guard@architectural-render-guard-keyless-local
```

<a id="quick-start"></a>
## 4. Quick start for first-time users

1. Finish installation, sign in to Codex, and open a new task.
2. Attach the original building image to edit it. For a new building image, no attachment is needed.
3. Paste the following request and replace the parts in `[ ]`. For editing, list exactly what must remain: floors, windows, doors, stairs, ramp, and sign text.

> Use Architectural Render Guard to make this building image photorealistic. Keep [two floors, the existing number and positions of windows and doors, central entrance, front stairs, right ramp, and sign text] unchanged. Change only [natural materials and lighting on a clear day]. Use only Codex built-in image generation, with no API key or Gemini. Compare the result with the original and report its actual pixel dimensions and changes.

4. Compare the result side by side with the original. If a window, door, stair, ramp, or sign changed, identify the specific difference and request a new attempt. For a new image, describe the building type, floors, view, and materials.
5. Use only a reviewed result. Check actual file dimensions even if you requested `2K`.

Codex can follow the skill to prepare, generate, and review without you typing commands. The following commands are for manual review and advanced use.

<a id="usage"></a>
## 5. Running, using, and commanding the plugin

Run every example from the codex/ directory in PowerShell. `--out-dir` stores results under project `outputs/`, excluded from Git commits. Replace sample image paths with your own.

### Make a new building image

```powershell
python scripts/render_guard.py --prepare --prompt 'Two-floor neighborhood library, front view, clear entrance, stairs and access ramp, photorealistic daylight' --out-dir outputs/my-first-render --prefix library
```

This command **only prepares a job JSON and prompt**. Ask Codex to read the printed `prompt_file` and create one image with its built-in image tool. Find the actual path where that tool saved the image, then finalize it:

```powershell
python scripts/render_guard.py --finalize --job outputs/my-first-render/library_attempt1_job.json --output 'outputs/codex-generated.png'
```

### Edit an existing building

```powershell
python scripts/render_guard.py --prepare --image 'images/building.png' --locked-subject 'Two floors; keep all windows, doors, central entrance, front stairs, right ramp, and signage' --style 'Photorealistic bright daylight, stone and wood' --out-dir outputs/my-edit --prefix facade
```

The first `--image` is the edit target. Add reference files after it: `--image 'images/building.png' 'images/material.jpg'`. Tell Codex that **only the first is the original building** and the others are style references. Codex may directly use conversation attachments without local paths, but `--prepare --image` needs real local paths.

For an indoor photo add `--space interior`. Materials, furniture details, small objects and people's poses and faces may change. A real generation with the interior value is **unverified**. Check the result by eye.

### Partial edits and retries

Add `--mask 'images/mask.png'` if needed. It must be a **same-width, same-height RGBA PNG**: transparent areas may change and opaque areas keep original pixels. From 0.16.2, to reduce the seam, the colours inside the mask are matched to the surroundings and the outermost few pixels (2 to 12) are mixed with the original, so the inside is not pixel-for-pixel the generated picture (the received picture file is left as it was). Draw the mask a little larger than what you want changed. A mark caused by shapes that do not line up may remain. If fewer than half of the surrounding pixels are close to the original, colour matching is skipped with a warning. Inspect translucent areas and seams yourself. Use `--attempt 2`, then `--attempt 3`, for a new try without overwriting the first. Finalize with that attempt's own `*_job.json`.

### Main options

| Option | Meaning and caution |
| --- | --- |
| `--prepare` / `--finalize` | Prepare a job / finish the image saved by Codex. Select one action. |
| `--image PATH [PATH ...]` | One original plus optional references. Edits require `--locked-subject` and `--style` or `--prompt`. |
| `--space interior\|exterior` | Only with `--prepare`. For an indoor photo use `interior`: it asks to keep walls, windows, doors, columns, ceiling, the camera view and the position of large furniture. With `exterior`, or when left out, the instruction is the same as before. Not detected automatically. |
| `--prompt`, `--style`, `--locked-subject` | Describe what to create, allowed style changes, and building parts to keep. |
| `--edit-area`, `--keep-text`, `--extra`, `--avoid` | Edit area, exact text, other requirements, and unwanted changes. |
| `--ref-role`, `--ref-take`, `--ref-avoid`, `--ref-source`, `--ref-license` | Repeat once per reference image. Purposes are `lighting`, `mood`, `material` (`color` is read as `material`); the rest are what to take, what to avoid, the source and the usage terms. The number of purposes must equal the number of references. |
| `--mask PATH` | Same-size RGBA PNG mask for local partial edits. |
| `--aspect-ratio` | Default `auto`; see `--list-formats`. New images default to `16:9`; edits record the nearest supported ratio as a label only; the instruction and the check use the original's own proportions. |
| `--resolution` | Request `native`, `1K`, or `2K`. Default `2K`; actual size is not guaranteed. |
| `--size WIDTHxHEIGHT` | **Checks the raw result after generation** against an explicit size. It does not force the tool to produce that size. Mismatch is recorded as failure. |
| `--out-dir`, `--prefix`, `--attempt` | Result folder, filename prefix, attempt number. A prefix starts with a letter/digit and contains only letters/digits/`_`/`-`. |
| `--preview-only --image PATH` | Make input JPEG previews without generating an image. |
| `--send-copy --image PATH [PATH ...]` (`--mask` optional) | Only make the copies to hand to the drawing tool or to open. Hidden information such as PC paths is removed, they are saved in `<out-dir>/<prefix>_send/` and the originals stay as they are. `--prepare` makes these copies itself and lists them as `send_images`. |
| `--preview-max-edge`, `--preview-quality`, `--no-preview` | Adjust or skip previews. |
| `--init --no-install`, `--list-formats` | Local readiness / supported ratios and reference sizes. |
| `--summarize-sends <folder> [--limit N]` | Read-only: walks the folder for `*manifest*.json`, and prints as JSON the total of planned external sends, how many actual results are "unknown", how many manifests there are and which files could not be read (`complete` is false when the numbers may be partial, for example after a link or an access error; `--limit N`, default 1000; above it only a warning field is added and the exit code stays 0). Only a planned value that is an integer from 0 to 1,000,000 is summed; any other value is counted as unknown. It sends, generates and runs nothing and never touches the original images. With any option other than `--limit` and `--no-install` it exits 2. |

The original GPT reference size in `--list-formats` (`2K 16:9` is `2752×1536`) is **not guaranteed output from the built-in tool**. `--size 2752x1536` reports failure if the actual result differs. Check `raw_output_dimensions`, `aspect_ratio_pass`, `requested_size_pass`, `errors`, and `semantic_review` in the manifest. `requested_size_pass: null` means no explicit `--size` was given.

### Photo style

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

### Comparing cuts of one space

Put 2 to 6 result cuts of one space side by side and see, as a table, whether the shape, colour and position of large furniture and small items match.

```
python scripts\cut_compare.py sheet --root "work folder" --cuts out/01.png out/02.png --out side.png
python scripts\cut_compare.py table --root "work folder" --record compare.json
```

- Same, different and not seen are **values the AI writes down after looking**. The tool does not look at or judge objects, and knows nothing about objects left out.
- Exit code of `table`: 0 = every listed object compared and none different, 1 = a difference recorded, 3 = no difference but something not seen, 2 = not judged.
- Nothing is made again automatically. You choose which cuts to redo.
- Not yet checked on real pictures.

### Retouch check tool (`scripts/retouch_check.py`)

It compares the picture before retouching with the picture after and tells you whether the building shape (its lines) seems to have changed. The result is only a "shape change suspected" mark, not a verdict, and it does not replace looking at the picture yourself. It does not create or edit pictures, and no command writes any file (not even Python's compiled cache, `__pycache__`). It sends nothing to an image-generation service or to any other place; the pictures are only read (a network share can be the work folder, and reading is all that happens there). The answer is one JSON line on the screen; save its text by hand if you need it. The developer states that only ideas from other tools were used as a reference and no code was copied.

```powershell
python scripts/retouch_check.py compare --original before.png --result after.png
python scripts/retouch_check.py preflight --requests requests.json
python scripts/retouch_check.py run --requests requests.json
```

- `compare` accepts `--edge-limit` and `--area-limit` (0..1000, plain per-mille numbers, defaults 150 and 100) and prints one JSON line. `preflight` and `run` only check a batch of up to 50 requests and create nothing. The only common option is `--root` (default `.`): any folder, a network folder included but not a link; every other path below it must be a short relative path. No command writes a file, so save the text on the screen by hand if you need it.
- Exit codes: 0 normal (not found, or ready / check finished), 1 suspected, not ready or a step stopped, 2 input refused or failed, 3 not compared (the two pictures differ in size or ratio).
- It can miss changes (small or medium objects, pictures with no lines). A very strong light gradient and strong JPEG re-saving can come out as "suspected". For a picture with no lines the verdict can still be "not found", but the notes carry `no_edges_to_judge` (no outlines, not enough to judge by), so do not read it as "no problem". How it decides, the real run results and the picture limits are in the 0.5.0 entry of `CHANGELOG.en.md` at the repository root.

### Render check tool (`scripts/render_gate.py`)

A **reference tool that tells you where to look by eye** once a picture is made. It records the size of the original and the result and marks whether the picture was enlarged a lot, whether its shape changed, whether the same pattern repeats and whether much of it is empty. `check` and `review` only mark; they never judge and block nothing. Only `video-check` returns exit code 1 or 2 when something is not ready. It does not create or edit pictures, no command writes any file (not even `__pycache__`), nothing is sent to an image-generation service or the internet (the code uses no network module), and it only reads pictures. Reading from a shared (UNC) or remote folder is done by the operating system and was not checked on this PC (unverified).

```powershell
python scripts/render_gate.py check --requests requests.json
python scripts/render_gate.py review --template 3
python scripts/render_gate.py review --record records.json
python scripts/render_gate.py video-check --root work --cuts cuts.json --record reviews.json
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

### Pace check tool (`scripts/av_check.py`)

A reference tool that tells you **in numbers how fast a narration is**, from the narration sound (a WAV file) and the script to be read (a UTF-8 text file). It does not make videos; it only checks with numbers. It never says "good, bad, passed or failed", and its output always carries `human_review_required: true` (a person has to look). The tool **cannot hear** the sound, so the sound is listed as "measured only, not heard". Please listen yourself. This tool and its `pace` command are included since v0.7.0. One more command, `duration`, asks for the length of a video or sound file; it has been in a Release since v0.8.0 (see below). There are also `sheet`, which picks sample pictures out of a video and gives numbers about them, and `compare`, which holds the start and end of a video against two reference pictures (both since v0.9.0, see below). Neither means the video was watched.

```powershell
python scripts/av_check.py pace --audio "C:\work\narration.wav" --script "C:\work\script.txt"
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
python scripts/av_check.py compare --input "C:\work\clip.mp4" --first "C:\work\start.png" --last "C:\work\end.png" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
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

**Codex update note.** This tool is added to the Codex plugin folder (`codex/plugins/architectural-render-guard/scripts/`), so after updating check the guidance hook in `/hooks` in a new Codex session and approve only this plugin's hook again if it shows 'modified' (needs review).

### Drawing/model table comparison tool (`scripts/plan_compare.py`)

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

<a id="video-steady"></a>
### Video shimmer reduction tool (`scripts/video_steady.py`)

In AI-made architecture videos, fine texture such as brick, tile or window bars can change a little from frame to frame (one picture of the video) and **shimmer**. `video_steady.py` reduces that shimmer (since v0.18.0; in the Antigravity edition since 0.17.0). It does not invent new scenes with AI, and it sends and downloads nothing. In a conversation you can say "The brick texture in this video is shimmering. Please reduce it" (skill `renderboss-video`; whether a new conversation really picks it up is **unverified**).

| Situation | Command | Result |
|---|---|---|
| The camera does not move (default) | `still` | A new video (`.mp4`, no sound) made from one photo |
| The camera moves, or people, water or leaves must move | `topaz` (Windows) | The source video redone with Topaz |
| See how much a video shimmers before and after | `measure` | Numbers only |

**Needed:** Python, an ffmpeg (a video program) you installed yourself (name it with `--ffmpeg "full path"` or the `RENDERBOSS_FFMPEG` variable), and Pillow for `still` and `measure`. ffmpeg is not searched for or installed.

```powershell
python scripts/video_steady.py still --photo "C:\work\cut01.png" --out "C:\work\cut01_still.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
python scripts/video_steady.py topaz --check
python scripts/video_steady.py topaz --video "C:\work\cut02.mp4" --out "C:\work\cut02_topaz.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
python scripts/video_steady.py measure --video "C:\work\cut02.mp4" --after "C:\work\cut02_topaz.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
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

**After a Codex update.** This tool and skill are added to the Codex plugin folder, so after updating, check the guide hook in `/hooks` of a new Codex session and approve only this plugin's hook again if it shows 'modified' (needs review).

<a id="video-motion"></a>
### Video title and before/after tool (`scripts/video_motion.py`)

Puts **your own title or short description** on an architecture video or photo, or turns **two before/after pictures of the same view into a comparison video** (since v0.19.0; since 0.18.0 in the Antigravity edition). The text goes in exactly as you give it, no new video is invented with AI, and nothing is sent or downloaded. In words: "add a title to this video", "make a before/after video from these two pictures" (skill `renderboss-motion`).

| Situation | Command | Result |
|---|---|---|
| Put a title or short description on a video or one photo | `title` | A new video (`.mp4`) |
| Turn two before/after pictures of the same view into a comparison video | `compare` | A new video (`.mp4`, no sound) |

**You need:** Python, Pillow (the picture library), and ffmpeg (a video program) that you installed yourself; name it with `--ffmpeg "full path"` or the `RENDERBOSS_FFMPEG` environment variable. Only `title --check` on a photo needs no ffmpeg. The tool does not search for ffmpeg or install it.

```powershell
python scripts/video_motion.py title --video "C:\work\cut01.mp4" --text-file "C:\work\title.txt" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe" --check
python scripts/video_motion.py title --video "C:\work\cut01.mp4" --text-file "C:\work\title.txt" --out "C:\work\cut01_title.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
python scripts/video_motion.py compare --before "C:\work\before.png" --after "C:\work\after.png" --out "C:\work\compare.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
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

**Codex update note.** This tool and skill are added to the Codex plugin folder, so after updating, check the hint hook under `/hooks` in a new Codex session and, if it shows as 'modified' (needs review), approve this one plugin hook once again.

<a id="thumbnail"></a>
### Thumbnail draft tool (`scripts/thumb_make.py`)

In Codex, Codex runs `thumb_make.py` itself. The "What Claude Code does" part below is about using it in Claude Code. After making them, open the drafts, check them and let the user choose.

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

**Codex update note.** The script and skill are added to the Codex plugin folder, so after updating, if the hint hook shows as 'modified' under `/hooks` in a new Codex session, approve this one plugin hook once again.

<a id="workflow"></a>
## 6. How it works, workflow, and architecture

```text
User request + optional original, references, and mask
  → Codex skill: capture requested changes and protected building parts
  → render_guard.py --prepare: validate inputs; save prompt, job JSON, preview
  → Codex built-in image_gen: generate or edit image
  → render_guard.py --finalize: measure size; optional local mask composite; save PNG, preview, manifest
  → Codex/user: compare building form, windows, doors, stairs, ramp, and signage with original
  → Retry with a new attempt if needed
```

`scripts/builtin_guard.py` supports ratio selection, input-size checks, and prompt writing. `scripts/render_guard.py` is the user-facing command. The plugin has no web server, database, sign-in server, or Gemini connector. The Codex environment handles sign-in and image generation. Python does not automatically invoke the built-in tool; Codex must act between preparation and finalization.

There are two kinds of checks. **Automatic checks** cover file existence, mask format and size, output ratio, and explicit size. **Visual review** compares real building elements and lettering with the source. `aspect_ratio_pass: true` does not prove building preservation.

<a id="files"></a>
## 7. Files and documents

| Relative to codex/ unless marked repository root | Purpose |
| --- | --- |
| `README.md` / `README.en.md` | The same guide in Korean / English. |
| `LICENSE` | Official Apache License, Version 2.0 text for new contributions. |
| `LICENSES/MIT-upstream.txt` / `NOTICE` | Preserved original MIT license and copyright / source attribution. |
| `requirements.txt` | Pillow dependency constraint. |
| `.codex-plugin/plugin.json` | Plugin name, version, and description. |
| `../.agents/plugins/marketplace.json` | Repository-root marketplace configuration pointing at the public repository’s `codex/plugins/architectural-render-guard/` directory. |
| `plugins/architectural-render-guard/` | The installable plugin files committed to GitHub. Documentation is deliberately not included: any change to files in this folder withdraws the hook approval. |
| `skills/architectural-render-guard/SKILL.md` | Codex agent workflow instructions. |
| `skills/architectural-render-guard/references/physical-review.md` | Support, overlap, facing and shadow checks of the review. |
| `skills/renderboss-video/SKILL.md` | Steps for reducing video shimmer. |
| `skills/renderboss-motion/SKILL.md` | Steps for video titles and before/after video. |
| `skills/renderboss-thumbnail/SKILL.md` | Steps for thumbnail drafts. |
| `scripts/render_guard.py` / `scripts/builtin_guard.py` | User CLI / supporting logic. |
| `scripts/build_local_marketplace.py` | Creates the local install package. |
| `scripts/publish.ps1` | Developer publication script; **do not run during normal installation.** Publish through a working branch and reviewed PR. |
| `tests/` | Automated tests. |
| `outputs/<job name>/` | Job JSON, prompt, PNG, manifest JSON, and JPEG files in `_previews/`. `outputs/` is Git-ignored. |

The local package builder copies the plugin manifest, skill, hooks, eleven scripts (`render_guard`, `builtin_guard`, `retouch_check`, `render_gate`, `cut_compare`, `av_check`, `plan_compare`, `send_copy`, `video_steady`, `video_motion` and `thumb_make`), `requirements.txt`, `LICENSE`, `LICENSES/MIT-upstream.txt` and `NOTICE`. It creates `.agents/plugins/marketplace.json` separately. The two README files and the transfer notice and delivery checklist are not included in the local package. Read them in the repository. After moving a project, use `--prepare` to create a new job because existing job JSON files may still contain old absolute paths.

<a id="security"></a>
## 8. Security and data flow

- The job JSON records **local paths** of inputs, references, and mask. Prompt, previews, final PNG, and manifest are saved under the chosen local `outputs/` directory. Personal details in folder names or images can therefore be exposed in those files.
- During generation, the built-in Codex tool receives the request and selected images. Review applicable [OpenAI Terms of Use](https://openai.com/policies/row-terms-of-use/), [Service Terms](https://openai.com/policies/service-terms/), and account settings for access, data handling, and limits. **No API key does not mean offline processing.**
- This repository's Python image path does not read an API key, call an external image API, or invoke Gemini. `python -m pip install -r requirements.txt` downloads a dependency, while developer-only `scripts/publish.ps1` performs separate GitHub publication actions.
- `.gitignore` excludes `.env`, `*.log`, and `outputs/`. **Images outside `outputs/` are not automatically excluded.** Ignore rules alone cannot prevent every secret leak; review files and image content, signs, people, and addresses before sharing or committing. Check upload permission and account data policies before using confidential client material.
- Existing named jobs and results are protected from overwrite. An empty `errors` array in the manifest is still not visual approval.

### Privacy and external transfers

**AI draft pending legal review.**

Use the [transfer notice and delivery checklist](../docs/transfer-and-delivery.en.md) to document each transfer, check remote copies and rights, and choose AI wording for clients before use and at delivery.

- **Before uploading**, confirm that the client permits external processing. External generation or review sends the photos, instructions and any results you submit to the service. Check retention, training and deletion settings for your account and the applicable terms for [Codex](https://openai.com/policies/terms-of-use/). Keep restricted material out of chats. Remove unnecessary faces, addresses, licence plates, drawing title blocks and image location data.
- **Hidden information in pictures you hand over**: the procedure uses copies, not the originals, for `image_gen` and `view_image`. The copies drop information you cannot see, such as PNG text chunks, EXIF, XMP and comments (where PC folder paths or a location can sit). PNG, JPEG and WebP are not recompressed, and the colour profile (ICC) and orientation are kept (text inside the colour profile stays). If a copy cannot be made the work stops instead of using the original. BMP, GIF and TIFF become a PNG copy only for the usual colours of 8 bits or fewer per colour; other formats and colours (16-bit TIFF, a BMP or GIF with a colour profile, TGA, PPM and so on) get no copy and the work stops. Every file that may be attached is listed with its hash in `send_files` of the job JSON, and right before handing over `--check-job` confirms that all of them are exactly what `--prepare` made. A failed prepare removes only the files that run made. The `…_send` folders can be deleted once review is finished. **Not removed:** what is visible in the picture, files attached directly in a chat (attachments without a path), and text written in instructions or chat (including the paths needed to open files).
- **Before sharing**, inspect the output folder. Job records (`*_job.json`, `*_manifest.json`) can contain full paths on your PC. Check image metadata and share only the intended files. Deleting local files does not remove server copies or backups.
- If you need **C2PA provenance** (a record inside a file saying who made it and with what), keep the original file separately. The record in Antigravity's original JPG was gone after saving as PNG or running `--finalize` (checked 2026-12-17). Pictures made by Codex were not checked.
- **Before delivery**, confirm the rights to use the original photos and plans for the intended purpose and check consent for identifiable people.

<a id="troubleshooting"></a>
## 9. Troubleshooting

| Symptom | Check and remedy |
| --- | --- |
| Missing hint or Node.js error | The hint hook runs on Node.js. Without it only the hint is missing, and a hook error may be shown (not tested with Codex on a PC without Node.js). Run `node --version` in your terminal. |
| `codex`, `git`, or `python` not found | Finish the official installation for the missing program, open a new PowerShell window, then retry `codex --version`, `git --version`, and `python --version`. |
| `Pillow is missing` / `No module named PIL` | If you have the codex/ directory, run `python -m pip install -r requirements.txt`; if you installed only the plugin, run `python -m pip install "Pillow>=10,<13"`. Use the same `python` for installation and the job. |
| Plugin missing or asks for an API key | For direct GitHub installation, `codex plugin list` should show `architectural-render-guard@architectural-render-guard`. For a local package, check for `@architectural-render-guard-keyless-local`. Do not confuse either with public upstream; start a new Codex task. |
| Codex answers an architectural-image request without following the RenderBoss steps (prepare → confirm → generate → review) | The hook may not be trusted yet (possibility). Open a new Codex session, review and trust this plugin's hook on the `Hooks need review` screen or via `/hooks`, then start a new task. The skill is installed without the hook, but it can drop out of the model's skill list on machines with many skills, so the hook guidance acts as the safety net. If the guidance line disappears after you approved the hook, the installed copy may have changed and withdrawn the approval; approve again in a new Codex session. A check of the folder fingerprint, read-only, is `python scripts/check_hook_trust.py` (it changes nothing and prints the settings file it read). This tool compares **the folder fingerprint only**. `TRUSTED` (exit code 0) means the installed folder fingerprint equals the approval record and the hook is not switched off; `WITHDRAWN` (exit code 1) means the fingerprint differs. The real approval state is judged by the Codex screen (`/hooks`) with the hook definition hash (`trusted_hash`), and this tool cannot know how Codex computes it, so it does not compare it. So first open `/hooks` in a new Codex session and check whether this plugin's hook shows Trusted; approve only this plugin's hook again when it shows 'modified' (needs review). The tool cannot tell "only the folder fingerprint differs" from "the hook definition changed". In the desktop app the guidance was also confirmed to arrive while the approval is valid (2026-12-08). |
| Built-in image tool unavailable | Check Codex sign-in, tool access for this account/task, and connectivity. There is no API-key or Gemini fallback in this edition. |
| `Destination already exists` / `Job already exists` / `Preview already exists` | Use a new output directory, `--prefix`, or `--attempt`. Do not delete or overwrite the earlier result. |
| `Input image does not exist` or failure after moving folders | Verify the image path and run a fresh `--prepare`. Do not reuse a job JSON with old absolute paths. If you moved the local marketplace folder, follow [3-6](#installation) (remove, register the new path, install). |
| "Could not confirm that this job file is in the folder it was written in (folder in the job file: ...; folder it is in now: ...). No picture or prompt was read and nothing was saved. If the drive of the folder in the job file is disconnected or access to it is blocked: connect it or allow access again, then run the same command again. If you moved or copied the work folder: Run --prepare again with the pictures in the folder you work in now and a new --attempt (or --prefix), then use the new --job. Use a picture you already made only if the pictures and instructions are the same; otherwise make a new one." | RenderBoss could not confirm that the job file is in the folder it was written in, so it stopped. It does not name a cause. No picture or prompt was read and nothing was saved. (1) If the drive of the folder written in the job file is disconnected or access to it is blocked: connect it or allow access, then run **the same command** again. (2) If you moved or copied the work folder: run `--prepare` again **with the pictures in the current folder** and a new `--attempt` (or `--prefix`), then use the new `--job`. Reuse a picture you already made only if the pictures and instructions are the same. A change of the picture folder alone is not noticed. `--check-job` is a step the AI follows; code does not force it. |
| "This job file does not record the folder it was written in and mixes a relative prompt path with full picture paths, ..." | The job file has no record of its folder and mixes relative and full paths, so a copy cannot be told from the original. No picture or prompt was read and nothing was saved. Run `--prepare` again **with the pictures you work with now** and a new `--attempt` (or `--prefix`). |
| `--ref is only supported for git marketplace sources` | The local folder path contains `#`. Use a path without `#`, or install from GitHub. |
| Mask RGBA or dimension error | Save a transparent RGBA PNG at exactly the original width and height. |
| Result is `1672×941` after requesting `2752×1536` | The `2K` reference size is not guaranteed. Check actual pixels; upscale externally after review if needed. An explicit `--size` mismatch is a failed attempt. |
| Ratio/size check fails or `errors` is nonempty | Do not accept the attempt. Inspect output and manifest, then request a new `--attempt`. |
| Windows, doors, stairs, or text changed | Compare with the original, describe the specific error, and regenerate. Inspect mask seams. Automatic checks cannot guarantee semantic identity. |

When reporting an issue, inspect the error message and job JSON field names, but do not publish customer images, personal information, account details, or passwords in an issue or chat.

<a id="faq"></a>
## 10. FAQ

**Q. Does it really work without an API key?** Yes. This local edition uses Codex built-in image generation with no user API key or Gemini, and a live generation was verified. Codex sign-in and image-tool access are still required.

**Q. Is it entirely free and offline?** This is not guaranteed. No API key is a different question from account charges, usage limits, and internet access. Check current conditions for your account in Codex.

**Q. Where can I get this edition?** Download the Codex edition from the public repository `sodam-ai/SoDam-RenderBoss`. The earlier upstream project [m174460635/architectural-render-guard](https://github.com/m174460635/architectural-render-guard) is a different edition that requires an API key. Inspect the plugin manifest description after installation.

**Q. Why does `--prepare` not create an image?** Python prepares the job. Codex's built-in tool generates the image; `--finalize` then makes the review files.

**Q. Does it guarantee 2K and every building detail?** No. 2K is a request and preservation depends on prompting and human comparison. Only opaque mask regions receive local pixel restoration.

**Q. Can I run it directly on a phone?** The installation, Python, and PowerShell steps here target a Windows PC. Standalone mobile installation and screen behavior were not verified. Viewing the completed image on a phone is separate.

**Q. Can I use the image commercially?** The Apache/MIT permission for code differs from **rights in generated images, sources, and reference material**. Review input permission, trademarks, likeness consent, client contracts, and applicable OpenAI terms below.

<a id="updates"></a>
## 11. Update summary

<details>
<summary>Expand: What changed in the current local keyless edition</summary>
<div>
<p><strong>0.22.0 (2027-01-02, Release v0.22.0)</strong> Added the intent-to-scene page and first, middle, and last video frames for review.</p>
<p><strong>0.21.0 (2027-01-01, Release v0.21.0)</strong> Added support, overlap, facing and shadow checks to the review of result pictures. How well they catch real cases is unverified. Plugin files changed, so approve again only if <code>/hooks</code> shows 'modified'.</p>
<p><strong>0.20.0 (2027-01-01, Release v0.20.0)</strong> Added thumbnail drafts (<code>scripts/thumb_make.py</code>, skill <code>renderboss-thumbnail</code>). The hint hook was not changed, and whether a new conversation picks it up is unverified. The plugin files changed, so approve again under <code>/hooks</code> only if it shows as 'modified'.</p>
<p><strong>0.19.0 (2027-01-01, Release v0.19.0)</strong> Added video titles and before/after video (<code>scripts/video_motion.py</code>, skill <code>renderboss-motion</code>). There is no hint hook, and whether a new conversation picks it up is unverified. The plugin files changed, so approve again under <code>/hooks</code> only if it shows as 'modified'.</p>
<p><strong>0.18.1 (2026-12-31, Release v0.18.1)</strong> Asking in plain words about shimmer or flicker in a building video now adds one line pointing to <code>renderboss-video</code>. It is meant to stay quiet for making a new video or ordinary editing with no shimmer mentioned, and for videos that are not about buildings. Whether a new conversation really picks up the skill is unverified. Plugin files changed, so approve again in <code>/hooks</code> only if it shows 'modified'.</p>
<p><strong>0.18.0 (2026-12-31, Release v0.18.0)</strong> Added video shimmer reduction (<code>scripts/video_steady.py</code>, skill <code>renderboss-video</code>): a video of a still scene from one photo, redoing with the installed Topaz Video AI, and shimmer numbers. The effect on real architecture videos and the Codex permission window are unverified. Plugin files changed, so approve again in <code>/hooks</code> only if it shows 'modified'.</p>
<p><strong>0.17.0 (2026-12-30, Release v0.17.0)</strong> A third photo style, <code>real_products</code>: place, size, count and kind stay, and only the look of plain furniture and props is redrawn like real products. Not checked with real pictures yet. The plugin scripts changed; approve the hook again only if <code>/hooks</code> shows 'modified'.</p>
<p><strong>0.16.3 (2026-12-30, Release v0.16.3)</strong> Pictures handed to the drawing tool are copies without hidden information (text, EXIF and XMP that can hold PC folder paths). The plugin scripts changed: approve the hint hook again only if <code>/hooks</code> shows 'modified'.</p>
<p><strong>0.16.2 (2026-12-29, Release v0.16.2)</strong> Less visible seams in masked edits: the original is kept outside the mask; inside, colours are matched to the surroundings and the edge is mixed.</p>
<p><strong>0.16.1 (2026-12-28, Release v0.16.1)</strong> The <code>photo_first</code> wording changed: it asks to keep the design of furniture, built-in pieces and fixtures and to add nothing the original does not show. The <code>keep_objects</code> wording is unchanged. Checked by eye only on 4 real pictures (indoor and outdoor). The plugin scripts changed. If <code>/hooks</code> in a new Codex session shows 'modified', approve only this plugin's hook again.</p>
<p><strong>0.16.0 (2026-12-27, Release v0.16.0)</strong> Two photo styles (<code>keep_objects</code>, <code>photo_first</code>), asked once per project with no default, and <code>scripts/cut_compare.py</code> to compare cuts of one space. Nothing is made again automatically. Not yet checked on real pictures. The plugin scripts changed. If <code>/hooks</code> in a new Codex session shows 'modified', approve only this plugin's hook again.</p>
<p><strong>0.15.2 (2026-12-27, Release v0.15.2)</strong> If RenderBoss cannot confirm that the job file is in the folder where <code>--prepare</code> wrote it, it reads no picture or prompt, stops and says what to do (exit code 2). Job files made by earlier versions are checked too. A change of the picture folder alone is not noticed. When an input picture is missing, a folder cannot be written and the like, it now says what to do next. Updating. The reminder hook files did not change. If <code>/hooks</code> in a new Codex session shows 'modified' after the update, approve only this plugin's hook again.</p>
<p><strong>0.15.1 (2026-12-27, Release v0.15.1)</strong> Everyday wording gets the hint too. Words that mean a real-photo look (for example &quot;실제 사진처럼&quot;, &quot;진짜 찍은 것처럼&quot;, &quot;photorealistic&quot;) next to a room or building word now get the one hint line. In a request that clearly asks for a real-photo look, saying the picture will go into a video later no longer silences it. A request that mentions a video and also names video work such as subtitles, editing, shorts or reels stays quiet. Other requests that mention a video, and CAD, 3D or Blender requests, stay quiet as before (since 0.18.1 a request about shimmer in a building video gets the video hint). With words such as "food photo", "dog photo" or "portrait photo" the new rule adds nothing. Missing reference pictures. When a material or light reference is missing, preparing (<code>--prepare</code>) now also warns on the screen, and the skill text says to put it in the answer. Saying it in the answer is a wording rule; code cannot force it. Limits. The hint looks only at listed words. It can miss other wording and can show up on an unrelated sentence. How it behaves in installed Claude Code, Codex and Antigravity conversations is not verified for this version. Updating. The hint hook files changed, so after updating check <code>/hooks</code> in a new Codex session; if it shows as modified, approve only this plugin's hook again.</p>
<p><strong>0.15.0 (2026-12-26, Release v0.15.0)</strong> The cut list for the check before a video (<code>cuts.json</code>) has four new optional keys (<code>representative_people</code>, <code>lens_mm</code>, <code>lens_reason</code>, <code>people_none_reason</code>). You are told about missing reference pictures, contradicting light descriptions and results smaller than the original (nothing is blocked).</p>
<p><strong>0.14.3 (2026-12-26, Release v0.14.3)</strong> Only some very obvious IT design wording, and the Korean word &quot;건설적&quot; (constructive), is filtered out. Other IT requests (for example &quot;of our new React app&quot;, &quot;of our platform&quot;, &quot;우리 앱의 architecture&quot;) may still get the hint line. Rarely, an architectural request gets none (for example a sentence ending in &quot;architecture of our system&quot;, or &quot;software architecture … new museum&quot;). Antigravity edition: With both a global and a project-folder install, the hint may appear twice. We recommend the global install only. Remove an existing project copy with <code>python agy/install.py --project "&lt;your-project-folder&gt;" --uninstall</code>. A project install of 0.13.2 or older keeps the old judgement. A building name outside the built-in list (for example &quot;Cloud Architecture Lab&quot;) can be read as IT design, so there may be no hint. Behavior in a signed-in Antigravity conversation, on desktop or IDE, and with workspace trust or exclusion settings is unverified. The hint hook files changed, so after updating check <code>/hooks</code> in a new Codex session and reapprove only this plugin's hook if it shows as modified.</p>
<p><strong>0.14.2 (2026-12-26, Release v0.14.2)</strong> On FFmpeg 8 too, the video comparison (<code>av_check.py compare</code>) reports an odd-angle turn of the video stream selected for comparison as <code>video_rotation_unsupported</code>, and an answer cut off while it is sent gets nothing added and exit code 2. In the Claude Code edition, when something is unseen the review report gives the count and the list instead of calling the result ready to use. The plugin scripts changed, so check the reminder hook in <code>/hooks</code> in a new Codex session and approve only this plugin's hook again if it shows 'modified'.</p>
<p><strong>0.14.1 (2026-12-26, Release v0.14.1)</strong> A <code>confirmed</code> unit in the comparison report now comes with the note <code>units_note</code>. It does not mean that a dimension was checked against the drawing. The plugin scripts changed, so check the reminder hook in <code>/hooks</code> in a new Codex session and approve only this plugin's hook again if it shows 'modified'.</p>
<p><strong>0.14.0 (2026-12-25, Release v0.14.0)</strong> Added the check before a video (<code>render_gate.py video-check</code>) and the interior instruction (<code>--prepare --space interior</code>; a real generation is unverified). The plugin scripts changed, so check the reminder hook in <code>/hooks</code> in a new Codex session and approve only this plugin's hook again if it shows 'modified'.</p>
<p><strong>Release v0.13.1 (2026-12-25)</strong> Only the Claude Code edition's install got smaller. Nothing changed in the Codex edition.</p>
<p><strong>0.13.0 (2026-12-24, Release v0.13.0)</strong> <code>scripts/plan_compare.py</code> adds the wall end distance as a hint. The plugin script changed, so check the reminder hook in <code>/hooks</code> in a new Codex session.</p>
<p><strong>0.12.2 (2026-12-24, Release v0.12.2)</strong> <code>scripts/plan_compare.py</code> swaps the partners of slanted walls in fewer cases.</p>
<p><strong>0.12.1 (2026-12-23, Release v0.12.1)</strong> <code>scripts/plan_compare.py</code> no longer leaves a wall without a partner in a cross shape (two walls with the same middle). Walls can be paired only when their directions differ by 45 degrees or less (a wall of length 0 is the exception). The Codex plugin script changed, so check the reminder hook in <code>/hooks</code> in a new Codex session. It may need approval again.</p>
<p><strong>0.12.0 (2026-12-23, Release v0.12.0)</strong> <code>scripts/plan_compare.py</code> accepts the optional table cell <code>rounded</code> (walls whose coordinates or thickness were rounded to 1 mm) and copies it into the report. A person should check the listed walls. The Codex plugin script changed, so check the guide hook under <code>/hooks</code> in a new Codex session. You may have to approve it again.</p>
<p><strong>0.11.0 (2026-12-23, Release v0.11.0)</strong> <code>scripts/plan_compare.py --picture</code> prints an SVG picture of the drawing table and the 3D table laid over each other. The picture is not a verdict. The Codex plugin script changed, so check the guide hook under <code>/hooks</code> in a new Codex session. You may have to approve it again.</p>
<p><strong>0.10.1 (2026-12-23, Release v0.10.1)</strong> <code>scripts/plan_compare.py</code> accepts the <code>door_type</code> cell of a door. Door types are not compared. Check the guide hook under <code>/hooks</code> in a new Codex session.</p>
<p><strong>0.10.0 (2026-12-23, Release v0.10.0)</strong> <code>scripts/plan_compare.py</code> now takes partly read tables and marks the result as a partial comparison, with no verdict. The Codex plugin script changed, so after updating check the hint hook status in <code>/hooks</code> of a new Codex session (whether it has to be approved again has not been checked yet).</p>
<p><strong>0.9.0 (2026-12-22, Release v0.9.0)</strong> The commands <code>sheet</code> (video sample sheet) and <code>compare</code> (start and end comparison) are added to <code>scripts/av_check.py</code>, and a new tool <code>scripts/plan_compare.py</code> compares a drawing table with a model table. They give numbers only (except that <code>sheet --picture</code> also puts a picture of the samples into the answer), with no verdict, and do not mean the video was watched. The HTML READMEs were removed. The Codex plugin scripts changed, so after updating check the hint hook status in <code>/hooks</code> of a new Codex session (whether it has to be approved again has not been checked yet).</p>
<p><strong>0.8.0 (2026-12-20, Release v0.8.0)</strong> The command <code>duration</code> is added to <code>scripts/av_check.py</code>. It only gives the length (seconds) of a video or sound file and whether it has a video stream or a sound stream; it writes no file and does not play, watch or listen to the video. It does not mean the video was watched. ffmpeg is a separate program that you install yourself and is not in the plugin. The path rules changed (also for <code>pace</code>): a colon is allowed only right after the drive letter, and network drives are refused. <code>render_gate.py review</code> refuses the same reason for the same item in two records (only <code>unknown_value</code> is counted once) and accepts at most 8 different reasons per item in all its records together. The plugin scripts (<code>av_check.py</code> and <code>render_gate.py</code>) changed, so after updating, check the hook state under <code>/hooks</code> in a new Codex session and, only if it shows 'modified' (review needed), approve this one plugin hook again.</p>
<p><strong>0.7.0 (2026-12-20, Release v0.7.0)</strong> Added the narration pace check tool <code>scripts/av_check.py</code> (one command, <code>pace</code>). It tells syllables per second and pauses in numbers from a narration sound (WAV) and a script; there is no speech recognition and no verdict, and a person has to listen. A file is added to the Codex plugin folder, so after updating check the guidance hook in <code>/hooks</code> in a new Codex session and approve only this plugin's hook again if it shows 'modified' (needs review). The optional key <code>unseen</code> (a box for what was seen and what was not) is also added to <code>render_gate.py review</code>. If even one item is unseen, wording such as "all passed" is not used, and it is for picture review only, so it does not make a video or sound review.</p>
<p><strong>0.6.1 (2026-12-19, Release v0.6.1)</strong> The output wording of <code>check_hook_trust.py</code> (a Codex development tool in <code>codex/scripts/</code>) is corrected. <code>WITHDRAWN</code> says that the installed folder fingerprint differs from the one in the approval record (the script compares the folder fingerprint only), then adds that the real approval state is judged with the hook definition hash (<code>trusted_hash</code>), which the script cannot compute and so does not compare: first open <code>/hooks</code> in a new Codex session and check whether the hook shows Trusted, and approve only this plugin's hook again when it shows 'modified' (needs review). <code>TRUSTED</code> says the installed folder fingerprint equals the approval record and the hook is not switched off (the real <code>/hooks</code> state is to be checked in a new session), so it does not claim that the approval is valid. The verdicts and the exit codes (TRUSTED 0 · WITHDRAWN 1) are unchanged. The tool cannot tell "only the folder fingerprint differs" from "the hook definition changed". It is a development tool of the repository, not a file of the installed plugin. The error wording of <code>render_gate.py review</code> is tidied. Every <code>review</code> error starts with <code>review:</code>, so it cannot be mistaken for a <code>check</code> error, and a review record list that breaks the rules is refused with one fixed sentence (version 1 with a list of records; every record needs the four fields <code>item</code>, <code>state</code>, <code>model</code> and <code>verdict</code>, also <code>review_requested</code>, where <code>model</code> and <code>verdict</code> must be <code>null</code>; <code>--template</code> takes 1 to 50). Before, the same sentence as for the request list of <code>check</code> was printed. Command-line mistakes of <code>review</code> (<code>review</code> alone, <code>--template</code> without a value, an unknown option, <code>--record</code> and <code>--template</code> together, and so on) also start with <code>review:</code>. A record with a missing field is refused as before (exit 2) and the typed value is not repeated. <code>--help</code> carries the same explanation. What is checked and judged is unchanged. The plugin script of the Codex edition (<code>render_gate.py</code>) changed, so after the update check the guidance hook in <code>/hooks</code> in a new Codex session and approve only this plugin's hook again if it shows 'modified' (needs review). No feature was added.</p>
<p><strong>0.6.0 (2026-12-19, Release v0.6.0)</strong> Added the render check tool <code>scripts/render_gate.py</code>. It records the size of the original and the result, marks a large enlargement, a shape change, a repeat pattern and a mostly empty picture as a reference, and checks the real size of derived pictures (thumbnails etc.). The <code>review</code> command only tidies the review records that a person or another AI typed; it stores nothing and blocks nothing. The scores are for reference, so a mark alone never blocks the work or changes the exit code (a picture that could not be read gives exit 1), and passing does not mean safe. It does not create or edit pictures, writes no file and sends nothing to an image-generation service or the internet. The Codex edition moves to 0.6.0.</p>
<p><strong>0.5.0 (2026-12-18, Release v0.5.0)</strong> Added the retouch check tool <code>scripts/retouch_check.py</code>. It compares the picture before and after retouching and marks "suspected" when the building shape (its lines) seems to have changed. The result is only a suspicion mark, not a verdict. It does not create or edit pictures, and no command writes any file (not even Python's compiled cache, <code>__pycache__</code>). It sends nothing to an image-generation service or to any other place; the pictures are only read (a network share can be the work folder, and reading is all that happens there). The answer is one JSON line on the screen; save its text by hand if you need it. It can miss changes (small or medium objects, pictures with no lines), and a very strong light gradient or strong JPEG re-saving can come out as "suspected". The developer states that only ideas from other tools were used as a reference and no code was copied. See the CHANGELOG at the repository root for details.</p>
<p><strong>0.4.4 (2026-12-18, Release v0.4.4)</strong> When --summarize-sends exits 2 because it cannot read the identity of the start folder, the error text no longer repeats the path that was typed. It names the cause and the next step (check that the folder exists and can be opened, then try again). Other system errors show only the error type (--summarize-sends only; the error text of other actions is unchanged). Note: a hard link is not treated as a link, so a hard-linked file placed inside the folder is counted as inside even when it is the same file as one outside. Symbolic links and junctions are still not followed. Option syntax errors (a path before the option, a path given to --limit, and so on) also show only the allowed shape, never the value typed; only the tool's own fixed sentences are printed as they are, and every other error shows its type name only. The scope in one line: an argument error of render_guard never repeats a typed value (only one fixed sentence and the option names are printed), and the summary mode in addition has no exception text. The argument errors of the other modes change to the same fixed sentence. Run output (cleanup warnings, result JSON, pip failure text) is outside this scope. When the command line has --summarize-sends or any prefix of it (--su and longer), every refusal goes out as the same one fixed sentence, and abbreviations are only refused. unreadable[].reason uses a closed set of codes only (too_large, not_regular, changed, outside, unconfirmed_location, unconfirmed_file, not_json, not_object, depth, unreadable, listing, link, other).</p>
<p><strong>0.4.3 (2026-12-18, Release v0.4.3)</strong> Added <code>--summarize-sends &lt;folder&gt; [--limit N]</code>. Read-only: it prints as JSON the planned external-send total, the "unknown" count, the manifest count and unreadable files from <code>*manifest*.json</code> under the folder, and sends, generates and runs nothing. The option combinations are a closed list; <code>--init</code> exits 2 before installing with any option other than <code>--no-install</code>. The hint hook files are unchanged.</p>
<p><strong>0.4.1 (2026-12-18, Release v0.4.1)</strong> When the generated size given with <code>--generated-size</code> equals the original size, no comparison file is made and <code>source_comparison.compare_note</code> says the value is only as reported and unchecked; pass <code>--generated-image</code> to check it (the sizes can match by chance even after padding and restoring). Also closed an unclosed file handle in the test code. The plugin scripts changed, so reapprove the hint hook once after updating.</p>
<p><strong>0.4.0 (2026-12-18, Release v0.4.0)</strong> The manifest (<code>*_manifest.json</code>) gets <code>engine</code> (the tool name given with <code>--engine</code>, default <code>Codex built-in image_gen</code>), <code>prompt</code> (instruction file path and the SHA-256 of the prepared file, not proof of what was received) and <code>external_sends</code> (the <strong>planned</strong> count <code>planned</code> from prepare time: original, references, mask; <code>actual</code> is always <code>unknown</code>). When the size the generator produced (<code>generated_size</code>, kept apart from the final saved <code>final_size</code>) differs from the original it records <code>source_comparison</code> and writes a comparison file made from the unrestored result (pass the generator's own PNG with <code>--generated-image</code> if the output file was restored), <code>&lt;name&gt;_compare.png</code> fitted to the original size with the aspect ratio kept (never stretched, the original is never overwritten, nothing is written when the sizes match). Edit instructions now carry standard realism wording by default (neutral light that keeps the light direction of the original, no added background, skyline, waterfront or reflections, building form, proportions and camera fixed), and the optional <code>--landmarks file</code> (<code>name: x=12.5%, y=40%</code>, percent of the original, at most 64 KB) pins landmark positions. Without the options existing keys and behavior are unchanged. The plugin scripts changed, so approve the hint hook once more after updating.</p>
<p><strong>0.3.0 (2026-12-17, Release v0.3.0)</strong> Added <code>--ref-role</code> to give each reference image a purpose (<code>lighting</code>, <code>mood</code>, <code>material</code>; <code>color</code> is read as <code>material</code>). A reference is then used only for that purpose, building form, camera and layout come from the original (image 1), and text or instructions inside reference images are treated as data. <code>camera</code> and <code>form</code> are ignored with a warning and recorded in <code>purposes_ignored</code>; a reference with only such purposes is refused. <code>--finalize</code> checks again that <code>references</code> matches the real inputs. The job file and manifest record <code>references</code> (source and license default to <code>[미확인]</code>). Without the option nothing changes. The plugin scripts changed, so approve the hint hook once more after updating.</p>
<p><strong>0.2.7 (2026-12-17, Release v0.2.8)</strong> Fixed <code>check_hook_trust.py</code> to return <code>UNKNOWN</code> with active home guidance when <code>hooks.state</code> is not a table, and improved missing-output and preview-collision error hints in <code>render_guard.py</code> and <code>builtin_guard.py</code>. Reapprove the hint hook once after updating.</p>
<p><strong>0.2.6 (2026-12-17)</strong> The guide now describes the C2PA provenance limit. No code changed. You may be asked to approve the hint hook again after updating.</p>
<p><strong>0.2.5 (2026-12-15)</strong> After a failed save, cleanup keeps changed files and files whose identity it cannot verify. Inspect any remaining files and retry with a new prefix or attempt number. Reapprove the hint hook once after updating.</p>
<p><strong>0.2.4 (2026-12-14):</strong> A broken shortcut (link) where a result would be saved is now refused as "already exists" instead of being followed (<code>--prepare</code>, <code>--finalize</code>, previews). After updating to this version, approve the hint hook once more.</p>
<p>The former external image API/Gemini route was replaced with a prepare → generate → finalize workflow using Codex built-in image generation. No user API key is required.</p>
<ul><li>Supports new-image creation, editing, multiple references, building-preservation instructions, RGBA mask compositing, input/output previews, and attempt-specific records.</li><li>Records actual size and ratio; an explicit pixel-size mismatch fails. Exact 2K pixels and semantic preservation from the built-in tool are not guaranteed.</li><li>Direct installation from the previous GitHub marketplace was checked; a local package builder and automated tests are included. New contributions use Apache 2.0, and the upstream MIT notice is preserved.</li></ul>
</div>
</details>

<a id="legal"></a>
## 12. Copyright, license, and commercial use

**Project code and documentation:** New contributions use the **Apache License, Version 2.0** with `Copyright 2026 SoDam AI Studio`. The original `architectural-render-guard` copyright, `Copyright (c) 2026 m174460635`, and **MIT License** are preserved in [`LICENSES/MIT-upstream.txt`](LICENSES/MIT-upstream.txt). [`LICENSE`](LICENSE) contains the Apache text; [`NOTICE`](NOTICE) explains provenance. On redistribution, keep the Apache text and original MIT notice, and mark modified files and their source. Both licenses contain warranty and liability limitations.

**In plain terms:** You may use the code and documentation for personal work, teaching, company work, forks, modification, redistribution, paid sale, service operation, and client delivery if you follow both licenses. Keep `LICENSE`, `LICENSES/MIT-upstream.txt`, and `NOTICE` with copies or modifications. Image and external-service rights are separate, as explained below.

**Installed dependency:** The sole Python dependency in `requirements.txt` is `Pillow>=10,<13`. Pillow uses its own [MIT-CMU license](https://github.com/python-pillow/Pillow/blob/main/LICENSE), separate from this project's Apache/MIT licenses. The locally checked version is 12.3.0. If you redistribute Pillow or a packaged executable/installer containing it, review and include the copyright and permission notices for that exact version and any bundled components. Do not use author names for promotion without permission. This document does not clear future versions within the allowed range or their binary components.

**Codex service and costs:** No user API key is needed for this plugin, but that does not promise free or unlimited access to the Codex image tool. Before use, check the current plan, usage limits, service terms, and image-generation policies that apply to your account. This repository does not pay for external API, model, or SDK access or grant a service entitlement.

**Rights to check separately:** The project's Apache/MIT licenses do not grant rights in your input/reference images, third-party architectural designs or drawings, trademarks, signs, people, generated output, Python/Pillow, or the Codex/OpenAI service. Verify that you may supply, edit, publish, and commercially use every input. The [OpenAI Terms of Use](https://openai.com/policies/row-terms-of-use/) discuss rights in output between you and OpenAI to the extent permitted by law, but **do not guarantee third-party clearance or uniqueness**. Check applicable [Service Terms](https://openai.com/policies/service-terms/) and policies for your location, account, and contract. Before client delivery, advertising, or sale, review sign text, trademarks, likeness permissions, architectural design rights, and contract scope.

**Check each material:** The current code package contains no images, icons, fonts, video, audio, or sample accounts. Local `outputs/` is excluded from Git, but may contain generated images, previews, and logs. Before sharing or delivering these, check the source and commercial permissions for originals, references, drawings, templates, prompts, screenshots, and generated content; inspect for personal data, client information, private material, trademarks, and signs. Before final use, check AI-generated code, documents, and images for provenance, copyright, similarity to third-party works, and commercial-use terms. If you add another API, model, SDK, stock asset, font, or icon, check its separate plan, terms, and license.

**Legal/professional review required:** Repository files alone cannot establish the exact rights and notice boundaries between modified upstream MIT files and new Apache 2.0 contributions, contributors’ authority, permission to upload client materials, third-party rights in output, or the governing delivery contract and law. Check the relevant materials and agreements before public distribution, sale, or client delivery.

**Prohibitions and caution:** Rights-infringing input/use, unauthorized use of a person's likeness, and bypassing OpenAI service restrictions may be prohibited. License warranty exclusions do not authorize unlawful use. This is general information, not a guarantee of legal effect. You are responsible for checking the applicable agreements and should consult a lawyer for a specific commercial release or dispute.
