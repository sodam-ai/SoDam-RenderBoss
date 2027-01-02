# SoDam RenderBoss (Claude Code edition)

[한국어](README.md)

## Table of contents

0. [Read this first](#read-first) (status and cautions) · [Current status](#release-status) · [Three editions and install](#editions)
1. [About the project](#1-about-the-project)
2. [Main features](#2-main-features)
3. [Requirements and required software](#3-requirements-and-required-software)
4. [Download and install](#4-download-and-install)
5. [Quick start](#5-quick-start)
6. [How to use](#6-how-to-use)
7. [Settings](#7-settings)
8. [Command reference](#8-command-reference) · [Intent to scene and video review](#intent-page)
9. [How it works and workflow](#9-how-it-works-and-workflow)
10. [Architecture and file locations](#10-architecture-and-file-locations)
11. [Security and data flow](#11-security-and-data-flow)
12. [Limits and cautions](#12-limits-and-cautions)
13. [Troubleshooting](#13-troubleshooting)
14. [Testing and release](#14-testing-and-release)
15. [Update summary](#15-update-summary)
16. [FAQ](#16-faq)
17. [Legal and license](#17-legal-and-license)

<a id="read-first"></a>
## Read this first

**A Claude Code plugin for building, architecture and interior image work: Claude Code writes the job, the picture is drawn by the tool you choose (Codex, Antigravity or ComfyUI on your own PC), and the result is checked. With a mask, everything outside the mask stays pixel-for-pixel identical to the original; edits without a mask, and tools that redraw the whole picture, still need a check by eye.** The plugin does not handle any image-generation API key.

<a id="release-status"></a>

> Status: Current Release **v0.23.0** (Claude 0.23.0 · Codex `0.23.0+codex.20270102081059` · Antigravity 0.22.0, 2027-01-02). The picture job can go to ComfyUI, Codex or Antigravity, and this repository also contains the Codex edition and the Antigravity edition (table below). The GitHub repository is **public** (checked 2026-12-09). The "Measured results" below come from one development PC and do not guarantee quality for every building or every machine.

<details>
<summary>What changed since earlier versions</summary>

- Up to 0.1.3 only ComfyUI could be used.
- From 0.1.4 the job can also go to Codex or Antigravity.
- From 0.2.0 this repository also contains the Codex edition and the Antigravity edition.

</details>

<a id="editions"></a>

**Three editions — pick the one for the AI tool you use.**

| Edition | Location | Install | Who draws the picture |
|---|---|---|---|
| Claude Code edition | repository root (this document). Only the `claude/plugins/sodam-renderboss/` folder is installed | `claude plugin install sodam-renderboss --marketplace sodam-ai/SoDam-RenderBoss` ([chapter 4](#4-download-and-install)) | the tool you choose (Codex, Antigravity, ComfyUI) |
| Codex edition | [`codex/`](codex/README.en.md) | `codex plugin marketplace add https://github.com/sodam-ai/SoDam-RenderBoss.git --ref main`, then `codex plugin add architectural-render-guard@architectural-render-guard` | Codex built-in image generation |
| Antigravity edition | [`agy/`](agy/README.en.md) | after downloading the repository, `agy plugin install "<downloaded repository>\agy\plugins\sodam-renderboss"` (global install; which real conversations it applies to is unverified). Instead of global, for one folder only: `python agy/install.py --project "<your project folder>"` (only conversations started in that folder) | Antigravity built-in image generation |

If you use Claude Code, pick the Claude Code edition; if you only use Codex, the Codex edition; if you only use Antigravity, the Antigravity edition. Chapters 3 to 7 of this document are written for the **Claude Code edition**; for the other two, follow the guide linked in the table. How to download the repository for the Antigravity edition is in the first step of the [Antigravity edition guide](agy/README.en.md).

The three editions share the same checking code. Files that must be identical are compared by a test (`tests/test_edition_drift.py`); files that differ on purpose (wording, default folders) are pinned by fingerprint, so the test speaks up when only one side changes. The Codex edition was moved here, with its history, from the separate repository `sodam-ai/SoDam-RenderBoss-Codex`. If you registered that repository in Codex, follow the move steps in the [Codex edition guide](codex/README.en.md).

Labels used in this document: **[General user]** is for people who only talk to Claude; **[Developer / admin]** is for people who run commands themselves or change the code. Unfamiliar words are explained in the [glossary](#glossary).

## 1. About the project

**In one line:** when AI edits a photo of a building (for example turning a daytime photo into a sunset), this is a **helper that keeps the building's shape from being changed at random**.

Think of a building site:

| Role | Who plays it | What it does |
|---|---|---|
| Site manager | Claude Code + this plugin | Writes the **job sheet** (what to change, what to keep) and checks the result when the work is done. It does not draw the picture itself. |
| Painter | The tool you choose (Codex, Antigravity, ComfyUI) | Reads the job sheet and draws the picture. |
| Inspector | `render_guard.py` and `renderboss-reviewer` | Measures size and proportions and paints the area outside the mask back with the original photo's pixels (compositing). The review AI (`renderboss-reviewer`) then compares the original and the result side by side. |

**Not included:** AI video generation, CAD, BIM, 3D, starting ComfyUI for you, sending work to chat windows that are already open, guaranteed output resolution.

It does not invent new video with AI, and it does not watch a video in your place. For video it offers the checks below (numbers and sample pictures) and, since 0.18.0, **shimmer reduction** ([8.9](#89-video_steadypy-less-video-shimmer)). Since 0.19.0 it also makes **titled videos and before/after videos** ([8.10](#810-video_motionpy-titles-and-beforeafter-video)). Since 0.20.0 it also makes **thumbnail (cover) drafts** ([8.11](#811-thumb_makepy-thumbnail-drafts)).

- `av_check.py pace`: gives the pace of a narration sound in numbers.
- `av_check.py duration`: only gives the length of a video or sound file and whether it has a video or sound stream (track). It writes no file, and it does not mean the video was watched.
- `av_check.py sheet`: picks sample pictures out of a video and gives numbers. It does not mean the video was watched.
- `av_check.py compare`: gives difference numbers between the start and end of a video and reference pictures. No verdict.
- `video_steady.py`: reduces the shimmer of a video. It makes a video of a still scene from one photo, or redoes a video with the Topaz Video AI you already installed, and measures the shimmer. In Claude Code, Claude writes the job instruction, checks and measures (`measure`, `topaz --check`); the `still` and `topaz` runs that make video go to Codex or Antigravity.
- `video_motion.py`: puts your own title on a video or photo and makes a comparison video from two before/after pictures. Claude Code does the job instruction and the check (`title --check`); making the video is handed to Codex/Antigravity.
- `thumb_make.py`: makes two thumbnail drafts for each of six places from your pictures and your own words. Claude Code does the instruction and the check (`--check`); making them is handed to Codex/Antigravity.
- `intent_page.py`: the last page "from the intent to the scene" for your own work. The four checks compare only what a person typed (the program does not recognize pictures). The line drawing is a PNG, or the program draws line coordinates typed in the chat. `video_motion.py frames` takes the first, middle and last picture of a video.

### Glossary

| Term | Plain explanation |
|---|---|
| Plugin | A bundle of extra features you attach to Claude Code. |
| Terminal (PowerShell) | A window where you type commands as text. |
| Mask | A picture laid over the photo that says "you may change only here". Transparent areas may be changed; opaque areas are kept. |
| ComfyUI | A program that draws pictures with your computer's graphics card (optional). |
| Hook | A small program that runs automatically when you type a message. Here it only adds one hint line. |
| Subagent | A helper that Claude hands work to. Here it is a read-only reviewer. |
| Job file · manifest | Small text files (JSON) holding the job sheet and the result record. |
| RGBA PNG | A PNG picture file format that carries transparency (alpha). The mask must be in this format. |
| Exit code | A number a command leaves when it ends. 0 means success; anything else means there was a problem. |
| Proportions (aspect ratio) | The ratio of a picture's width to its height (for example 16:9). If the original and the result differ by more than 3 %, the check flags it as a problem. |
| Pixel | One very small dot that a picture is made of. |
| Compositing | Laying two pictures over each other to make one. Here it means putting the original picture's dots back outside the mask. Since 0.16.2 the colours inside the mask are also adjusted to reduce the seam. |
| Repository | A folder of program files kept on GitHub. |
| Marketplace | A list (a shop) from which plugins are downloaded. |
| Session | One working window in which you open Claude Code and start a conversation. A plugin takes effect from a session opened after installing it. |
| Environment variable | A named setting that Windows remembers. |
| Script | A small program file (`.py`) that this plugin uses. |
| Pillow | A part that lets Python read and save picture files. |
| Reference image | A helper photo you show besides the original, meaning "in this kind of mood". |
| Codex · Antigravity | AI programs made by OpenAI and Google. In this plugin they can take the role of drawing the picture (each needs its own account). |

### Status at a glance

| Item | Details |
|---|---|
| Version | Current Release `v0.23.0 — 선 좌표를 받아 '의도 → 장면' 한 장에 직접 그리기 (Claude 0.23.0 · Codex 0.23.0 · Antigravity 0.22.0)` (2027-01-02, Codex `0.23.0+codex.20270102081059`) |
| Tested environment | Windows 11, Claude Code 2.1.337, Python 3.14.7 · 3.13.7 · 3.12.9 · 3.11.13 (isolated venv, 2026-12-14) · 3.10.11, Node.js v26.7.0 (2026-12-09) |
| Automated tests | v0.23.0 has 1330 tests at the repository root, 1187 in `codex/` and 1102 in `agy/` (run on the development PC on 2027-01-02, Windows, Python 3.14: 23 · 29 · 29 skipped, 0 failed). The run results below are from v0.13.0. The v0.13.0 code was run on the development PC with Python 3.14 and a real ffmpeg (2026-12-24): repository root 945 · `codex/` 847 · `agy/` 739 tests. These are total counts: 1 · 7 · 7 skipped, 0 failed. Python 3.10, root only: 2 of 945 skipped, 0 failed. On a machine where Pillow is visible in isolated mode, one more root test is skipped; see the unit tests row. GitHub runs these tests on Windows for every pull request and every change to `main` ([chapter 14](#14-testing-and-release)) |
| Repository | `sodam-ai/SoDam-RenderBoss` (GitHub, public) |
| License | Apache-2.0 (new work), upstream MIT notice preserved → [chapter 17](#17-legal-and-license) |
| Not tested | macOS · native Linux, graphics cards smaller than 22 GB, other PCs |

## 2. Main features

| Feature | Description |
|---|---|
| New images | Describe it in words and get an architectural image (for example a two-storey timber library, 16:9). |
| Edit existing building images | Change lighting, materials, sky and so on. Up to 2 reference images besides the original (a limit that applies when using ComfyUI) and a mask are supported. |
| Original protection | With a mask, **everything outside the mask is restored from the original pixels** (transparent = editable, opaque = keep). |
| Result checks | Measures the real size and proportions of the result (within 3 % of the original's proportions) and writes a record file. |
| Independent review | A read-only reviewer (`renderboss-reviewer`), separate from the generator, compares original and result by eye. |
| Retouch check | Compares the picture before and after retouching and marks "suspected" when the building shape (its lines) seems to have changed ([8.5](#85-retouch_checkpy-retouch-check)). It is a mark, not a verdict, and it can miss changes. |
| Render check | Marks the size, enlargement, shape change, repeat pattern and empty area of a made picture, and tidies the review records another pair of eyes should add ([8.6](#86-render_gatepy-render-check)). The size and repeat marks and the review records (`check`, `review`) are for reference: they neither block nor judge. |
| Check before a video | Checks that each picture in the list has a pass record matching its **current file**, and that representative cuts also have a record of a person checking them (`video-check`, [8.6](#86-render_gatepy-render-check)). |
| Interior instruction | For an indoor photo, `--prepare --space interior` writes an instruction to keep the structure and the position of large furniture. A real generation with it is unverified. |
| Video sample sheet | Picks a few small pictures out of a video and gives scene change candidates and brightness numbers ([8.7](#87-av_checkpy-narration-pace-check)). It writes no file and gives no verdict; the video stays unconfirmed, so a person has to look. |
| Video start and end comparison | Tells only in numbers how far the start and end of a video are from two reference pictures ([8.7](#87-av_checkpy-narration-pace-check)). No verdict, no picture is made, and a person has to look. |
| Pace check | Tells syllables per second and pauses in numbers from a narration sound (WAV) and its script ([8.7](#87-av_checkpy-narration-pace-check)). There is no speech recognition and no verdict, and a person has to listen. |
| Less video shimmer | For a scene where the camera does not move it makes a video from one photo; a moving cut is redone with the installed Topaz Video AI; then before and after shimmer numbers are measured. Removal of shimmer is not guaranteed ([8.9](#89-video_steadypy-less-video-shimmer)). Claude Code does the job instruction, the checks and `measure` (and `topaz --check`); Codex/AGY run `still` and `topaz`. |
| Video title and before/after | Puts your own title on a video or photo (by default in a band that does not cover the building), or turns two before/after pictures into a comparison video ([8.10](#810-video_motionpy-titles-and-beforeafter-video)). Claude Code writes the instruction and checks; Codex/AGY make it. |
| Thumbnail drafts | From your finished picture, 3D view, drawing or before picture and your own words, two drafts for each of YouTube, Instagram, LinkedIn, Behance, your own website and Litly ([8.11](#811-thumb_makepy-thumbnail-drafts)). Claude Code writes the instruction and checks; Codex/AGY make them. |
| Drawing/model table comparison | Counts the walls, doors and windows that form pairs between a table read from a drawing and a table read from the model, works out the offset, wall length gap, wall end distance and door and window width gap from the pairs and gives only the count, median and largest per category, in whole mm, and lists what was not seen ([8.8](#88-plan_comparepy-comparing-a-drawing-table-and-a-model-table)). It gives no verdict, a person must check. A partly read table gives a partial comparison, the two tables can also be seen as an overlay picture, and a table may carry the `rounded` cell, which marks walls rounded to 1 mm. |
| Automatic hint | When you ask for architectural image work, one hint line is added. It is also added when you report shimmer or flicker in a building video or ask to fix it (since 0.18.1). It never blocks your work. |

<details>
<summary>Versions in which the features above arrived</summary>

- `av_check.py duration`: since v0.8.0
- `av_check.py sheet`, `av_check.py compare`, drawing and model table comparison: since v0.9.0
- Partial comparison of the tables: since v0.10.0
- Overlay picture of the two tables: since v0.11.0
- The `rounded` cell: since v0.12.0

</details>

### Who draws the picture?

| Tool | Notes | One measurement on the development PC (2026-12-02) |
|---|---|---|
| Codex (GPT) | Built-in image tool, takes the original as a reference, the one edit observed kept the original size | New image about 10 min (1672×941), edit of the original about 9 min (531×376) |
| Antigravity (Gemini) | Takes the original as a reference, fixed aspect ratios only, redraws the whole picture, which may not line up with the original, so mask compositing is not recommended (the Antigravity edition composites only after its alignment check passes) | New image about 3 min (1376×768), edit of the original about 5.5 min (1200×896, about 5 % off the original proportions) |
| ComfyUI on this PC | Uses this PC's graphics card, supports mask compositing | See "Measured results" in [chapter 12](#12-limits-and-cautions) (2026-11-20) |

Before starting any tool, Claude asks you to confirm once and only runs it as a new process after you agree (it uses your own subscription quota). Each tool saves its result in a different place, so the job tells it which file path to deliver to. The numbers are one measurement and depend on the tool version and your account, so this table alone cannot say which tool is better. Drawing tools are given a copy without hidden information such as PC paths, not the original ([Privacy and external transfers](#privacy-and-external-transfers)). The copy you hand over and the result may stay in each tool's own history folder. Commands and the instruction template are in [`skills/renderboss/generators.md`](skills/renderboss/generators.md).

## 3. Requirements and required software

**[General user]** Prepare the "required" rows below and choose **at least one** drawing tool. The plugin only writes the job sheet and checks the result, so without a drawing tool no picture is produced.

| Type | What you need | Why | If missing | Cost |
|---|---|---|---|---|
| Recommended (the tested environment) | A Windows 11 PC | We also ran unit tests on Ubuntu under WSL. We did not test Windows 10, macOS or native Linux. | Behaviour on other systems is not guaranteed. | The PC |
| Required | Claude Code (a plugin-capable version; tested with 2.1.337) | The program this plugin plugs into. | You cannot install it. | Needs an Anthropic account. Check the official pages for plans. |
| Required | Python 3 + Pillow (`requirements.txt`: Pillow 10 or newer, below 13) | The scripts that measure size, composite masks and write records use them. Use **Python 3.10 or newer** (installation notes are below the table). | The script stops with "Pillow is missing" (the fix is below the table). | Free |
| Recommended | Node.js (tested with v26.7.0; the minimum version is unknown) | Used by the hook that adds a hint line to architectural image and video-shimmer requests. | Your work is not blocked; only the hint is missing. You may not be told ([chapter 13](#13-troubleshooting)). | Free |
| Optional (at least one drawing tool) | Codex CLI | A drawing tool. Install it ([4.1](#41-official-download-addresses)), then sign in with `codex login` (how to check is below the table). | You cannot use this tool. | Uses your own account and subscription quota. |
| Optional (at least one drawing tool) | Antigravity CLI (`agy`) | A drawing tool. Install the command-line tool `agy` and sign in. Where to get `agy` and how to check the sign-in are not in this repository's documents, so check Antigravity's official guide. If `agy --version` in a terminal prints a version number, it is installed (`1.5.30` was seen on the development PC on 2026-12-13). | You cannot use this tool. | Uses your own account and subscription quota. |
| Optional (at least one drawing tool) | ComfyUI + the **ComfyUI-GGUF** extension + 4 model files + a graphics card | Draws on your own PC. The plugin **never starts** ComfyUI, so you must start it yourself. | You cannot use this tool. | The program and the models are published for free download (licenses in [chapter 17](#17-legal-and-license)). You need disk space and a graphics card. |
| Optional [Developer / admin] | ruff, git | Code checks, getting the repository | Only development and documentation work is affected. | Free |
| Optional | ffmpeg | Used by `duration`, `sheet` and `compare` of `av_check.py` and by `video_steady.py` and `video_motion.py` (except `title --check` on a photo). You install it yourself ([4.1](#41-official-download-addresses)). | Only these commands cannot be used. | The license depends on the build you get ([chapter 17](#17-legal-and-license)). |
| Optional | Topaz Video AI (Windows) | Used by `video_steady.py topaz` to reduce the shimmer of a moving cut. It is not part of this repository. | Only `topaz` cannot be used. | A separate commercial program. Check the terms with Topaz Labs. |

**Installing Python and the tested versions**

- With the python.org installer file (Windows installer), tick "Add python.exe to PATH" on the first screen. Otherwise the terminal may not find `python` ([step 3 of chapter 5](#5-quick-start)).
- The GitHub automated tests passed on Python 3.10, 3.11, 3.12, 3.14 and 3.15 (with Pillow installed from `requirements.txt`).
- On the development PC they passed on 3.11, 3.12, 3.13, 3.14, and on 3.10 with Pillow 9.5.0, which is outside the required range.
- 3.15 was checked only in the GitHub automated tests (Windows, 3.15.2, 2026-12-14) and was **not tested on the development PC**.
- The ComfyUI connection script uses a feature available from Python 3.10 (`zip(strict=True)`). 3.9 and older were not tested.
- If "Pillow is missing" appears, tell Claude "install Pillow". `--init` installs it into your user folder and needs internet. To avoid installing, use `--init --no-install`.

**Checking Codex**

- If `codex --version` prints a version number, it is installed.
- If `codex login status` prints a line starting with `Logged in`, you are signed in (checked with `codex-cli 0.177.3` on the development PC, 2026-12-13).

Files needed **only if you choose ComfyUI**. The plugin looks, among the model files ComfyUI lists, for a name containing the strings below, and when several of the same kind exist it prefers the Q6_K one (a size-reduced conversion). For the folders, see "Setting up ComfyUI" below the table. The last two rows (text reading and picture conversion) are parts that ComfyUI uses.

| File | Purpose | Shown on the Hugging Face page | Shown in Windows File Explorer |
|---|---|---|---|
| `qwen-image-edit-2511-Q6_K.gguf` | Editing | about 17.9 GB | about 16.7 GB |
| `qwen-image-2512-Q6_K.gguf` | New image generation | about 17.9 GB | about 16.7 GB |
| `qwen_2.5_vl_7b_fp8_scaled.safetensors` | Reading the text (text encoder) | about 9.4 GB | about 8.7 GB |
| `qwen_image_vae.safetensors` | Picture conversion (VAE) | about 0.25 GB | about 0.24 GB |

- Why the same file shows different numbers: Hugging Face counts 1 GB as 1 billion bytes, while Windows File Explorer counts about 1.07 billion bytes as 1 GB. The byte values were checked with the Hugging Face official API on 2026-12-09 and checked again on 2026-12-13.
- Disk: if you use both editing and generation, the four files total about 45.5 GB by Hugging Face's count and about 42.4 GB by File Explorer's. Using only editing or only generation is about 27.6 GB and about 25.7 GB. Real installed folder sizes were not measured.
- Graphics card: about 22 GB of memory was used on the development PC (RTX 4090). Smaller cards are **untested**.

**Setting up ComfyUI (for experienced users)**

These steps follow the official ComfyUI and ComfyUI-GGUF guides; we did not do a fresh install to test them while writing this document.

1. Install ComfyUI by following the [official guide](https://github.com/Comfy-Org/ComfyUI).
2. Get the ComfyUI-GGUF extension: `git clone https://github.com/city96/ComfyUI-GGUF ComfyUI/custom_nodes/ComfyUI-GGUF`
3. Install the package the extension needs. For a regular install: `pip install --upgrade gguf`. For the portable build, use the command in the [extension guide](https://github.com/city96/ComfyUI-GGUF).
4. Put the model files into folders.
   - The two `qwen-image-…gguf` files: `ComfyUI/models/unet`
   - `qwen_2.5_vl_7b_fp8_scaled.safetensors`: `ComfyUI/models/text_encoders`
   - `qwen_image_vae.safetensors`: `ComfyUI/models/vae`
5. Start ComfyUI and check that `http://127.0.0.1:8188` opens in a browser.

## 4. Download and install

### 4.1 Official download addresses

These addresses were checked to open on 2026-12-13. Follow each official guide to install.

| What | Address |
|---|---|
| Claude Code (official docs) | https://code.claude.com/docs/en/overview |
| Python | https://www.python.org/downloads/windows/ (for Windows; you can pick the tested 3.14. Steps are in [step 3 of chapter 5](#5-quick-start)) |
| Node.js | https://nodejs.org/en/download |
| Codex CLI | https://github.com/openai/codex |
| Antigravity | https://antigravity.google/ |
| ComfyUI | https://github.com/Comfy-Org/ComfyUI |
| ComfyUI-GGUF extension | https://github.com/city96/ComfyUI-GGUF |
| Edit model (original; for reference, no need to download) | https://huggingface.co/Qwen/Qwen-Image-Edit-2511 |
| Generation model (original; for reference, no need to download) | https://huggingface.co/Qwen/Qwen-Image-2512 |
| GGUF for editing | https://huggingface.co/unsloth/Qwen-Image-Edit-2511-GGUF |
| GGUF for generation | https://huggingface.co/unsloth/Qwen-Image-2512-GGUF |
| Text encoder and VAE files (old name Qwen-Image_ComfyUI) | https://huggingface.co/Comfy-Org/Qwen-Image |
| This plugin | https://github.com/sodam-ai/SoDam-RenderBoss |
| ffmpeg (optional) | https://ffmpeg.org/download.html (official page. FFmpeg itself provides source only; get a Windows executable from the third-party builds that page links to) |

### 4.2 Install the plugin

The repository is public, so you can get it without signing in to GitHub (access to the repository without credentials was confirmed). Paste the line below into a terminal (see [step 1 of chapter 5](#5-quick-start) for how to open one) and press Enter. If you see `Successfully installed`, it is installed.

```
claude plugin install sodam-renderboss --marketplace sodam-ai/SoDam-RenderBoss
```

This is another way for when the terminal command does not work. Type `claude` in a terminal to open Claude Code, then enter these two lines inside it, one at a time, pressing Enter after each:

```
/plugin marketplace add sodam-ai/SoDam-RenderBoss
/plugin install sodam-renderboss@sodam-renderboss-marketplace
```

What was checked: the terminal commands were all actually run (install, list, disable, enable, update, uninstall) against a temporary settings folder on 2026-12-09. The slash form (`/plugin …`) could not be run directly while this document was written (unconfirmed).

**[Developer / admin]** To install from a local folder after downloading the repository (`<repository folder>` is the folder you downloaded; get it with `git clone` or the ZIP download on the GitHub page):

```
claude plugin marketplace add "<repository folder>"
claude plugin install sodam-renderboss@sodam-renderboss-marketplace
```

This method **reads that folder in place** ([official Claude Code docs](https://code.claude.com/docs/en/plugins/loading#in-place-and-copied-plugins)).

**If you move or rename this folder, the plugin is no longer loaded.** In a test with a copy on 2026-12-27, a new session showed no notice (whether the interactive screen shows one is unverified), and `claude plugin list` showed `Marketplace sodam-renderboss-marketplace failed to load: cache-miss`.

To fix it, run `claude plugin marketplace add "<new folder path>"` and open Claude Code again. Restoring the old name or location also works. If neither helps, run `claude plugin marketplace remove sodam-renderboss-marketplace` (this also uninstalls the plugins installed from it), then run the two commands above with the new folder path.

**What gets installed (since v0.13.1).** The methods above install only the `claude/plugins/sodam-renderboss/` folder of the repository as the plugin (the 22 files it needs to run, about 550KB). Up to v0.13.0 the whole repository was copied (tests, documents and the other two editions, about 4.7MB). The copy of the repository that holds the marketplace list is still downloaded in full. README and `docs/` are not in the installed folder; read them on GitHub or in a downloaded folder.

Then close any Claude Code that is open and **open it again** (a new session; see [step 6 of chapter 5](#5-quick-start) for how). Windows that were already open are not affected.

### 4.3 Check that it is installed

1. Run `claude plugin list` in a terminal. If `sodam-renderboss` appears in the list, it is installed.
2. **[Developer / admin]** Script check: in the repository (or installed plugin) folder run `python scripts/render_guard.py --init`. When all is well it prints `"ok": true`, `"pillow_available": true` and `"api_key_required": false`. Note: **if Pillow is missing it installs it into your user folder automatically** (add `--no-install` to prevent that).
   - The installed plugin folder is shown as `installPath` by `claude plugin list --json`.
3. In a new session, ask something like "Change this building exterior photo to sunset lighting". If Claude says it will write a job sheet or asks which drawing tool to use, i.e. it follows the steps in [6.4](#64-what-happens-step-by-step), it is connected.

**[Developer / admin]** Ordinary users can skip this. **How to check the other two editions** (both only read; nothing is changed).

- **Codex edition:** run `codex plugin list` in a terminal and check that `architectural-render-guard@architectural-render-guard` shows `installed, enabled`.
  - To see whether the folder fingerprint of the guidance hook still equals the approval record, run `python codex/scripts/check_hook_trust.py` (Python 3.11 or newer) in the folder where you downloaded the repository.
  - This tool compares **the folder fingerprint only**.
  - `TRUSTED` (exit code 0) means the installed folder fingerprint equals the approval record and the hook is not switched off; `WITHDRAWN` (exit code 1) means the fingerprint differs.
  - The real approval state is judged by the Codex screen (`/hooks`) with the hook definition hash (`trusted_hash`), and this tool cannot know how Codex computes it, so it does not compare it.
  - So first open `/hooks` in a new Codex session and check whether this plugin's hook shows Trusted; approve only this plugin's hook again when it shows 'modified' (needs review).
  - The tool cannot tell "only the folder fingerprint differs" from "the hook definition changed".
  - If the settings folder Codex uses differs from the default (the `CODEX_HOME` environment variable, otherwise `~/.codex`), add `--codex-home <that folder>`.
  - How to approve the hook again is in section 3-2 of the [Codex edition guide](codex/README.md).
- **Antigravity edition:** for a global install, check that `agy plugin list` shows `sodam-renderboss` and run `agy plugin validate "%USERPROFILE%\.gemini\config\plugins\sodam-renderboss" --strict` (Command Prompt form; in PowerShell write `$env:USERPROFILE` instead of `%USERPROFILE%`).
  - For a project install, run `agy plugin validate "<your project folder>/.agents/plugins/sodam-renderboss" --strict`.
  - If it passes (exit code 0), the bundle structure is fine.
  - Whether the guidance hook is really added (not yet confirmed for a global install) can only be seen by opening a new `agy` conversation (in that folder for a project install) and asking for a building-image job ([Antigravity edition guide](agy/README.en.md)).

  <details>
  <summary>If a missing-logo notice appears (old version note)</summary>

  Versions before 0.1.3 may report a missing logo even when validation passes. Version 0.1.3 introduced the logo. If the notice appears on 0.1.3 or later, check the installed version and `assets/logo.svg`.

  </details>

### 4.4 Update, turn off, remove

Type these commands in the terminal (PowerShell) and press Enter.

| To do | Command | Note |
|---|---|---|
| Update | `claude plugin marketplace update sodam-renderboss-marketplace`, then `claude plugin update sodam-renderboss@sodam-renderboss-marketplace` | The first command refreshes the marketplace list, the second changes the installed copy. Restart Claude Code and start a new session (a new conversation in Claude Desktop) to apply it. (see below the table) |
| Turn off for now | `claude plugin disable sodam-renderboss` | The hint hook is turned off too. |
| Turn on again | `claude plugin enable sodam-renderboss` | |
| Remove | `claude plugin uninstall sodam-renderboss` | Removes the plugin only. The marketplace you registered stays. To remove the marketplace entry too, run `claude plugin marketplace remove sodam-renderboss-marketplace` separately. |
| Check what is installed | `claude plugin list` | Shows `Version:` (installed version) and `Status:` (on or off). Look once before and once after an update. |

An update is applied only when a new version exists (the version number goes up). If you already have the latest it says "already at the latest version".

#### 4.4.1 Going back to an earlier release

Use this when a new version causes trouble and you want the release just before it. On 2026-12-17 with Claude Code 2.1.348 this was run for real in an **isolated temporary config folder** (`CLAUDE_CONFIG_DIR`): install the latest version, then go back to v0.2.7. The settings actually in use were not touched.

1. Write down the current version: the `Version:` value of `claude plugin list`.
2. On the [Releases page](https://github.com/sodam-ai/SoDam-RenderBoss/releases), download and unpack the source ZIP of the version you want (for example `v0.2.7`), or run `git checkout v0.2.7` in a folder where you cloned the repository. The repository's top folder (the one that directly contains `.claude-plugin/marketplace.json`) is called `<earlier-version-folder>` below.
3. Remove the current install and the marketplace entry.

   ```powershell
   claude plugin uninstall sodam-renderboss
   claude plugin marketplace remove sodam-renderboss-marketplace
   ```

4. Register the earlier-version folder as a marketplace and install from it.

   ```powershell
   claude plugin marketplace add "<path to the earlier-version folder>"
   claude plugin install sodam-renderboss@sodam-renderboss-marketplace
   ```

5. Check in `claude plugin list` that `Version:` is the release you went back to and `Status:` is enabled, then restart Claude Code.

Good to know:

- This method **reads the folder in place** (shown as `Read from:` in `claude plugin list`). So do not move or delete this folder.
- To go back up to the latest version, run `uninstall` → `marketplace remove` → `claude plugin marketplace add sodam-ai/SoDam-RenderBoss` → `install` in the same order.
- **Not verified:** the ZIP file downloaded from the GitHub page itself (the test used a ZIP made from the same tag with `git archive`; the extra outer folder of a GitHub ZIP was not checked), whether individual settings survive going back, and how the Claude edition's hint hook approval behaves.
- The other two editions are described in their own guides: for Codex see 3-5 of the [Codex guide](codex/README.en.md), for Antigravity see "Going back to an earlier release" in the [Antigravity guide](agy/README.en.md).

### 4.5 When this happens, do this

| When | Do this |
|---|---|
| You installed from a folder, then moved or renamed the repository folder | `claude plugin marketplace add "<new folder path>"`, then a new session ([4.2](#42-install-the-plugin)). An install straight from GitHub does not depend on your folder (judged from how it works; not tested by moving). |
| You moved, copied or renamed the work folder (where results and job files are) | Tell Claude "prepare again with the pictures in this folder and a new attempt number" (developers: `--prepare` with a new `--attempt` or `--prefix`). |
| New PC | Get Python, Pillow and Node.js ([chapter 3](#3-requirements-and-required-software)), install as in [4.2](#42-install-the-plugin), then check with [4.3](#43-check-that-it-is-installed). Tested only by imitating a new PC with an empty settings folder; a real second PC is unverified. |
| Update | The two commands in [4.4](#44-update-turn-off-remove), then a new session. Results in your work folder stay. |
| Remove | `claude plugin uninstall sodam-renderboss`. Results in your work folder stay. |
| Node.js is missing | Only the hint line is missing. You may not be told, so check with `node --version`. |
| The folder path contains `#` | The Claude Code and Antigravity editions installed in our test. Only a local-folder install of the Codex edition stops ([Codex guide](codex/README.en.md), 3-6). |

## 5. Quick start

**[General user]** For Windows 11. Follow the steps from the top.

Have these ready first (details in [chapter 3](#3-requirements-and-required-software)):

- Claude Code is installed and signed in. **(required)** If you do not have it yet, do this ([official guide](https://code.claude.com/docs/en/setup); we did not run the install ourselves while writing this document).
  1. In PowerShell, type `irm https://claude.ai/install.ps1 | iex`.
  2. Open a new terminal and type `claude --version`. If a version number appears, it is installed.
  3. Type `claude` and follow the on-screen steps to sign in with your browser. You need a Pro, Max, Team, Enterprise or Console account (the free plan does not include it).
- Python 3 is installed. If it is not, you install it in step 3. **(required)**
- You can use **at least one** drawing tool (Codex, Antigravity or ComfyUI). You check this in step 4. **(one is required, the others are optional)**

1. **Open a terminal.** Press the Start button, type `PowerShell` and press Enter. A blue (or black) window means it worked.
2. **Install the plugin.** Copy the line below, paste it into the terminal window (Ctrl+V or right-click) and press Enter.

   ```
   claude plugin install sodam-renderboss --marketplace sodam-ai/SoDam-RenderBoss
   ```

   If you see `Successfully installed`, it worked. Then type `claude plugin list` and check that `sodam-renderboss` and `Status: ✔ enabled` appear. If an error appears, see [chapter 13](#13-troubleshooting).
3. **Check Python.** Type `python --version`. If it prints `Python 3.10` or newer (for example `Python 3.14.7`), you are fine.
   - If it says it cannot find it (the same applies if the Microsoft Store opens) or the version is 3.9 or older, get "Download Windows installer (64-bit)" under **Python 3.14** on the [python.org Windows download page](https://www.python.org/downloads/windows/) and install it (this is the one for ordinary Intel or AMD PCs).
   - Tick "Add python.exe to PATH" on the installer's first screen, then close the terminal and open a new one.
   - The "Python install manager" that python.org puts first gets the newest version (3.15 as of 2026-12-13), and 3.15 has passed only the GitHub automated tests; installing and using the plugin on a PC with 3.15 was not tested.
   - You do not need to install Pillow now. If "Pillow is missing" appears later, tell Claude "install Pillow".
4. **Check a drawing tool.** You only need to check the one you will use. Sign in beforehand too (follow each tool's official guide). If you see "not found" instead of a version, it is not installed yet; install it from the official address in [4.1](#41-official-download-addresses). If you cannot decide which tool to use, look at the table in [Who draws the picture?](#who-draws-the-picture) and pick just one (Codex and Antigravity need their own accounts; ComfyUI needs the graphics card and model files from [chapter 3](#3-requirements-and-required-software)).
   - Codex: `codex --version` should print a version number.
   - Antigravity: `agy --version` should print a version number.
   - ComfyUI: start it yourself (the plugin never starts it). If `http://127.0.0.1:8188` opens in a browser, it is running.
5. **Make a work folder.** In File Explorer create a new folder (for example `site-photos`) and put a **copy** of the photo you want to edit in it. Keep the original somewhere else. JPG or PNG is recommended (the iPhone HEIC format was not checked, so save it as JPG first). If you cannot see `.jpg` at the end of file names, turn on "View → Show → File name extensions" in File Explorer.
6. **Open Claude Code in that folder.** Click the address bar at the top of File Explorer, type `powershell` and press Enter; a **new terminal** opens in that folder (you can close the earlier terminal). Type `claude` there and press Enter; the Claude Code screen opens. If it asks whether you trust the folder, check that it is the folder you just made and allow it. The plugin takes effect from a Claude Code opened this way.
7. **Ask in words.** Type in the input box at the bottom of the Claude Code screen you just opened (Enter sends it).
   - For example: "Change exterior.jpg to sunset lighting. Keep floors, windows, entrance and signage unchanged. Use Codex." Say the photo name exactly as it appears in the folder. If you do not name a tool, Claude asks which one first.
   - To change only part of the picture, put the mask file ([6.3](#63-making-a-mask)) in the same folder and tell Claude: "exterior_mask.png is the mask".
8. **Answer Claude's questions.** Two kinds of question appear.
   - **RenderBoss's "one confirmation"**: Claude states "which tool, about how many minutes, one run of the drawing tool". If that is fine, answer "yes, go ahead". If you asked to keep the building but gave no mask, a question recommending a mask comes first. If making a mask is hard, you may answer "go without a mask, I will check it by eye". But then building details may change and you must check by eye.
   - **Claude Code's own permission questions**: screens asking whether a command may run can appear several times, in English. Read them and choose "Yes" if they look fine. This is Claude Code's built-in safety measure, not the plugin's.

   The waiting times, measured once on the development PC, are about 2 minutes for ComfyUI, about 3 to 6 minutes for Antigravity and about 9 to 10 minutes for Codex. To stop midway, press the Esc key.
9. **Check the result.** `…_gpt.png` (the final result; the "gpt" in the name is a leftover of an old name, and this is the file whichever tool drew it) and `…_manifest.json` (the check record) appear in `outputs/renderboss/` inside the work folder, and Claude reports the review.
   - You can open the record file with right-click → "Open with" → Notepad. When all is well it shows `"errors": []` (empty) and `"aspect_ratio_pass": true`.
   - If the picture's proportions drift more than 3% (this can happen with Antigravity, which supports only fixed proportions; about 5% was seen in one measurement), it depends on whether you used a mask.
   - **Edit without a mask:** the result file is kept, but `aspect_ratio_pass` becomes `false`, the reason is written in `errors`, and Claude reports it as a problem. Look at it and decide whether to use it or try again (a retry creates new `…_attempt2…` files).
   - **Edit with a mask:** **no result or record file is created**; a few lines of usage help appear, and the last line is the error text (`Masked edit output aspect ratio differs from the primary image`). Nothing was finalized, so the same job can be finalized again with a different picture file.

If you get stuck, see [chapter 13 Troubleshooting](#13-troubleshooting).

## 6. How to use

### 6.1 How to run: say it like this [General user]

There is no separate program to start. Open `claude` in your work folder and speak as below; that runs it (steps 6 and 7 in [chapter 5](#5-quick-start)).

- "Change this building exterior photo to sunset lighting. Keep floors, windows, entrance and signage unchanged"
- "Create an exterior image of a two-storey timber library in 16:9"
- "Change only the sky of this photo to an overcast day" (to change only the sky, using a mask is the safe way)
- "Change the finishes in this living room photo to light wood. Keep walls, windows, doors and the position of large furniture" (indoor photo)
- "The brick texture in this video is shimmering. Please reduce it" (video shimmer, [8.9](#89-video_steadypy-less-video-shimmer); whether a new conversation really picks it up is unverified. Claude Code does the job instruction, the checks and `measure` (and `topaz --check`); Codex/AGY run `still` and `topaz`)
- "Add the title 'Living room remodel' to this video", "Make a before/after video from these pictures" (title and comparison, [8.10](#810-video_motionpy-titles-and-beforeafter-video). There is no hint hook, so call `renderboss-motion` by name if it is not picked up)
- "Make YouTube thumbnail drafts from these pictures" (thumbnails, [8.11](#811-thumb_makepy-thumbnail-drafts). If it is not picked up, call `renderboss-thumbnail` by name)

### 6.2 What Claude asks you

| Task | Information needed |
|---|---|
| Edit | The original photo (if it is in the work folder, its file name is enough), **what must not be touched** (floors, windows, entrance, signage and so on), **what to change**, (optional) a mask |
| Indoor or outdoor | For an indoor photo the instruction keeps different things (`--space`). It is not detected automatically |
| New image | What to draw, the proportions (default 16:9) |

For AI video generation, CAD/BIM or 3D requests, the plugin is not used and Claude tells you so (video shimmer reduction is [8.9](#89-video_steadypy-less-video-shimmer)). Video titles and before/after videos are in [8.10](#810-video_motionpy-titles-and-beforeafter-video). Thumbnail drafts are in [8.11](#811-thumb_makepy-thumbnail-drafts).

**Photo style**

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

**Comparing cuts of one space**

Put 2 to 6 result cuts of one space side by side and see, as a table, whether the shape, colour and position of large furniture and small items match.

```
python scripts\cut_compare.py sheet --root "work folder" --cuts out/01.png out/02.png --out side.png
python scripts\cut_compare.py table --root "work folder" --record compare.json
```

- Same, different and not seen are **values the AI writes down after looking**. The tool does not look at or judge objects, and knows nothing about objects left out.
- Exit code of `table`: 0 = every listed object compared and none different, 1 = a difference recorded, 3 = no difference but something not seen, 2 = not judged.
- Nothing is made again automatically. You choose which cuts to redo.
- Not yet checked on real pictures.

### 6.3 Making a mask

The mask is an RGBA PNG **of the same size as the original**. **Transparent areas may be changed; opaque areas are kept.** You can make one in a picture program such as Photoshop or GIMP (the steps in each program were not tested for this document).

- **Erase the area to be changed so it becomes transparent**, keep the same size as the original, and save as **PNG**. JPG cannot store transparent areas, so it cannot be used as a mask.
- In some programs the locked bottom "Background" layer does not become transparent when erased. Check that the erased area shows a grey-and-white checkerboard.
- Put the file in the same folder as the original photo and tell Claude its name (for example "exterior_mask.png is the mask").

If the size differs or there is no transparency information, it is rejected with errors like `Mask dimensions must match the primary image` or `Mask must be RGBA: transparent pixels are editable`.

If making a mask is hard, you can go without one. Building details may then change, so you must check by eye (see [step 8 of chapter 5](#5-quick-start)).

### 6.4 What happens step by step

Claude carries out the steps below by itself. You do not type any commands; you ask in words and answer the "confirm once" question.

1. Claude makes the job sheet (`…_job.json`, `…_prompt.txt`) with `render_guard.py --prepare`.
2. Claude names the tool, the time and the usage and asks you to confirm once. The procedure is set so that no drawing tool is called before you agree. The scripts (`--prepare`, `--check` and `--finalize`) never call a drawing tool themselves, so they may run without your agreement. Whether Claude keeps to this order in a real conversation was not confirmed in a real session ([`generators.md`](skills/renderboss/generators.md)).
3. The tool you chose draws the picture.
   - Codex and Antigravity: the commands and common rules in [`generators.md`](skills/renderboss/generators.md) are used, and the instruction is the job's `prompt_file` as is (images in order: original first, references 2+). The tool is started **as a new process**; nothing is sent to chat windows that are already open.
   - ComfyUI: `comfy_connector.py --check` confirms the connection. If it is off (the command ends with the number 3, meaning "cannot connect") it **is not started automatically** and you are asked to start it. If it is on and you agreed, the job is submitted with `--run` (about 22 GB of graphics memory for about 2 minutes). The default address is `http://127.0.0.1:8188`.
4. Claude verifies the result with `render_guard.py --finalize`. With a mask it restores the area outside the mask from the original, matches the colours inside to the surroundings, measures the real size and writes the record file.
5. `renderboss-reviewer` compares original and result by eye and reports. Before that review it does not claim that the building shape was preserved. From v0.21.0 it also checks support, overlap, facing, and shadow direction and length against the original.

### 6.5 Reading the result files

The names below are examples; Claude chooses the real ones. With `--prefix library` and the first try (`--attempt 1`), these appear in `--out-dir` (default `outputs/renderboss`):

| File | What it is |
|---|---|
| `library_attempt1_job.json` | The job sheet (settings record) |
| `library_attempt1_prompt.txt` | The instruction text for the drawing tool |
| `library_attempt1_raw.png` | (ComfyUI only) the raw picture ComfyUI drew |
| `library_attempt1_gpt.png` | **The final result.** `gpt` in the name is a leftover of an old name; whichever tool drew the picture, this is the final result file. |
| `library_attempt1_manifest.json` | The check record (size, proportion check result, whether the mask was applied, `errors`) |
| `_previews/…jpg` | Small preview pictures |

The same `--prefix` and `--attempt` cannot be reused (overwrite protection). When you try again, Claude raises the attempt number so new files (`…_attempt2…`) are created (to do it yourself, raise it with `--attempt 2` or change the name).

## 7. Settings

**[General user]** Every setting below is **optional**. If you change nothing, the defaults in the table apply, and that is fine. When you ask Claude in words, Claude fills in the values it needs. **[Developer / admin]** Use this table when you add options to a command yourself.

| Setting | How | Default |
|---|---|---|
| ComfyUI address | `--comfy-url address` or the environment variable (a named setting Windows remembers) `RENDERBOSS_COMFY_URL` | `http://127.0.0.1:8188` |
| ffmpeg location | `--ffmpeg absolute-path` or the environment variable `RENDERBOSS_FFMPEG`. The file must be named `ffmpeg.exe` and stand outside the work folder and the input file's folder | none (needed for `duration`, `sheet` and `compare`) |
| ComfyUI on another PC | add `--allow-remote` yourself (see the warning below) | off (only this PC's addresses are allowed) |
| Result folder | `--out-dir folder` (relative to the folder you run the command in) | `outputs/renderboss` |
| Start of file names | `--prefix name` (letters, digits, `_` and `-` only; the first character must be a letter or digit) | `render_guard` |
| Attempt number | `--attempt number` (1 or more) | 1 |
| Proportions | `--aspect-ratio` (`auto`, 1:1, 2:3, 3:2, 3:4, 4:3, 4:5, 5:4, 9:16, 16:9, 21:9). For a masked edit leave it at `auto` (if you set proportions different from the original, the result is saved but `aspect_ratio_pass` becomes `false`) | `auto` (16:9 for new images) |
| Resolution request | `--resolution` (`native`, `1K`, `2K`) | `2K` (not guaranteed) |
| Previews | `--preview-max-edge` (128 or more), `--preview-quality` (20 to 95), `--no-preview` | 960, 72 |
| ComfyUI steps | `--steps` (1 to 150) | 30 |
| ComfyUI wait time | `--timeout seconds` | 900 |
| Choose the ComfyUI model | `--unet model-name` (exactly as ComfyUI lists it) | automatic search (Q6_K preferred) |
| Fix the random value | `--seed` (0 to 4294967295) | automatic |
| Turn off automatic Pillow install | `--init --no-install` | on |

This is needed only if you started ComfyUI on a port other than 8188 (for example 8190). Environment variable example (PowerShell, applies **to the current window only**, so run `claude` from the same window):

```
$env:RENDERBOSS_COMFY_URL = "http://127.0.0.1:8190"
```

To keep it, create a user variable `RENDERBOSS_COMFY_URL` in the Windows "Environment Variables" settings.

**Remote ComfyUI** requires `--allow-remote`. By default, only loopback addresses such as `127.0.0.1` and `localhost` are allowed. The connector rejects credentials in the URL and schemes other than HTTP. For a remote address it warns on standard error and continues. Photos and prompts travel **without encryption**. Use only a trusted private network and keep sensitive material off this connection.

## 8. Command reference

**[Developer / admin]** Run commands in the repository (or installed plugin) folder. The installed folder is the `installPath` shown by `claude plugin list --json`. If `python` does not open on Windows, use `py -3`. Wrap paths that contain spaces in double quotes.

### 8.1 render_guard.py (prepare and verify)

| Command | What it does |
|---|---|
| `python scripts/render_guard.py --init` | Check (Pillow; installs it if missing). Add `--no-install` to prevent installing |
| `python scripts/render_guard.py --list-formats` | Print the supported proportions, resolutions and defaults |
| `python scripts/render_guard.py --summarize-sends <folder> [--limit N]` | Read-only: it only reads `*manifest*.json` under the folder. It prints as JSON the total of planned external sends, how many plans are unknown, how many actual results are "unknown" (counted separately), how many manifests there are and which files could not be read. If more manifests are found than `--limit N` (default 1000), it **reads only the first N**, adds a warning, and `complete` is false (the exit code stays 0). `complete` is also false when the numbers may be partial, for example after a link or an access error. Only a planned value that is an integer from 0 to 1,000,000 is summed; any other value is counted separately as an unknown plan. A manifest with no `external_sends` record at all is counted and reported separately. It sends, generates and runs nothing and never touches the original images. With any option other than `--limit`, `--no-install` and `-h`/`--help` it exits 2. |
| `python scripts/render_guard.py --prepare --image "original" [references…] [--mask "mask"] --locked-subject "…" --style "…" --out-dir folder --prefix name` | Make a job sheet for editing (editing needs `--locked-subject` and `--style` or `--prompt`) |
| `python scripts/render_guard.py --prepare --prompt "…" --aspect-ratio 16:9 --out-dir folder --prefix name` | Make a job sheet for a new image |
| Descriptions you can add to `--prepare` | `--edit-area "…"` (the part to change), `--keep-text "…"` (sign text that must stay readable), `--extra "…"` (extra requirements), `--avoid "…"` (what to avoid) |
| Reference purposes you can add to `--prepare`: `--ref-role` (repeat once per reference image) | Purpose of a reference: `lighting`, `mood`, `material` (`color` is read as `material`). `--ref-take`, `--ref-avoid`, `--ref-source` and `--ref-license` record what to take, what to avoid, the source and the usage terms. Building form and camera come from the original (image 1). |
| `--size WIDTHxHEIGHT` added to `--prepare` | Request an exact pixel size (for example `2528x1696`). It is only checked after generation and not guaranteed. Each side must be at most 3840, both sides must be multiples of 16, the long side at most 3 times the short side, and the total between 655,360 and 8,294,400 pixels; if the picture that was made has a different size, it is saved but the reason is written in `errors` and the exit code is 2. For a masked edit it must equal the original's size, and it is rejected if its proportions differ from `--aspect-ratio`. |
| `--space interior` or `--space exterior` added to `--prepare` | `interior`: asks to keep walls, windows, doors, columns, ceiling, the camera view and the position of large furniture. Materials, furniture details, small objects and people's poses and faces may change. With `exterior`, or when left out, the instruction is the same as before. An instruction is only a request, so check the result by eye |
| `--landmarks file` added to `--prepare` | Points to keep in place. A text file with one `name: x=12.5%, y=40%` per line (percent of the original); the instruction asks to keep them |
| `--engine name` for `--prepare` and `--finalize` | Records the name of the tool that drew the picture in the job or record file. If you leave it out at `--prepare`, the job file gets a "not recorded yet" text (`generator not yet recorded`). If you leave it out at `--finalize`, the name in the job file is carried over (for example `Codex` after `--prepare --engine Codex`). With no name there it is `unknown` (the Codex edition writes `Codex built-in image_gen`). |
| `--generated-image picture` for `--finalize` | The PNG the drawing tool made, before it was restored to the original size. Its size and picture are used for the comparison |
| `--generated-size WIDTHxHEIGHT` for `--finalize` | When that PNG is not available, gives only the size the tool made. Two values that do not match are rejected |
| `python scripts/render_guard.py --finalize --job "…_job.json" --output "received_picture"` | Verify the result, composite the mask (original outside; colour match and edge mix inside) and write the record file |
| `python scripts/render_guard.py --preview-only --image "picture"` | Make only a preview |
| `python scripts/render_guard.py --send-copy --image "picture" [references…] [--mask "mask"] --out-dir folder --prefix name` | Make copies to hand to or show another AI (hidden information removed, originals untouched). Saved in `folder/name_send/`; a name is never reused. `--prepare` makes these copies itself and lists them as `send_images` in the job JSON |

### 8.2 comfy_connector.py (ComfyUI connection)

| Command | What it does |
|---|---|
| `python scripts/comfy_connector.py --check` | Check whether ComfyUI is running |
| `python scripts/comfy_connector.py --run --job "…_job.json" [--steps 30] [--seed N]` | Submit the job and receive `…_raw.png` (only after you agreed) |

### 8.3 Exit codes

| Number | Meaning |
|---|---|
| 0 | Success |
| 1 | Pillow is missing or its automatic install failed, so it stopped (a `Pillow is missing…` message). Run `--init` or `python -m pip install -r requirements.txt` |
| 2 | The input was wrong or a check failed (the error message is on the last line). If the result of an edit without a mask fails the proportion check, the files are kept and the reason is recorded in `errors`; if a masked edit fails it, no files are created |
| 3 | (`comfy_connector.py`) ComfyUI cannot be reached at the given address |

`scripts/builtin_guard.py` is an internal module used by `render_guard.py` (`--prepare`, `--verify`). You do not need to run it directly.

### 8.4 Claude Code commands

| Command | What it does |
|---|---|
| `claude plugin list` | List installed plugins |
| `claude plugin validate .` | Check the plugin bundle (manifests, skills, agents) (in the repository folder) |
| `claude plugin update` / `disable` / `enable` / `uninstall` `sodam-renderboss` | See [4.4](#44-update-turn-off-remove) |

### 8.5 retouch_check.py (retouch check)

This tool compares the picture before retouching with the picture after and tells you whether **the building shape (its lines) seems to have changed**. The result is only a "shape change suspected" mark, not a verdict, and it does not replace looking at the picture yourself. It does not create or edit pictures, and no command writes any file (not even Python's compiled cache, `__pycache__`). It sends nothing to an image-generation service or to any other place; the pictures are only read (a network share can be the work folder, and reading is all that happens there). The answer is one JSON line on the screen; save its text by hand if you need it. The developer states that only ideas from other tools were used as a reference and no code was copied.

| Command | What it does |
|---|---|
| `python scripts/retouch_check.py compare --original before.png --result after.png [--edge-limit 0..1000] [--area-limit 0..1000]` | Compares two pictures and prints "not found" or "suspected" as one JSON line. Limits are plain numbers in per mille; the defaults are 150 (15%) for lines and 100 (10%) for area |
| `python scripts/retouch_check.py preflight --requests requests.json` | Only checks that a batch of requests (up to 50) is all ready |
| `python scripts/retouch_check.py run --requests requests.json` | Re-checks all requests before each step, only checks and records. If any batch rule is broken it stops before that step is recorded. It creates no pictures or folders |

The only common option is `--root` (the work folder, default `.`). It can be any folder (a network folder is fine, but not a link); every other path below it must be a short relative path (no drive letter, no server name, no `..`). No option writes a file; save the text on the screen by hand if you need it.

| Exit code | Meaning |
|---|---|
| 0 | Normal (not found, or ready / check finished) |
| 1 | Suspected, not ready, or a step stopped |
| 2 | Input refused or failed (one fixed sentence; the values you typed are not repeated) |
| 3 | Not compared (the two pictures differ in size or ratio) |

When the two pictures have no lines at all (for example all white vs all black), the verdict is "not found" (exit 0) but the notes carry `no_edges_to_judge` (no outlines, not enough to judge by). Read it as "nothing to judge by", not as "no problem", and look at the pictures yourself.

How it decides, the real run results, known misses and the picture limits are in the [CHANGELOG 0.5.0](CHANGELOG.en.md).

### 8.6 render_gate.py (render check)

A **reference tool that tells you where to look by eye** after a picture is made. It records the size of the original and the result, and marks whether the picture was enlarged a lot, whether its shape changed, whether the same pattern repeats, and whether much of it is empty. The results of `check` and `review` are only marks: they never judge and they block nothing. Only the check before a video (`video-check`) returns exit code 1 or 2 when something is not ready. It does not create or edit pictures, no command writes any file (not even Python's compiled cache, `__pycache__`), and nothing is sent to an image-generation service or the internet (the code uses no network module). It only reads pictures. Reading from a shared (UNC) or remote folder is done by the operating system and was not checked on the development PC (unverified). The result is printed on screen as JSON; save the screen yourself if you need it.

| Command | What it does |
|---|---|
| `python scripts/render_gate.py check --requests requests.json [--enlarge-limit 1000..10000]` | For each item prints the size of the original and the result, the enlargement scale, the repeat-pattern and empty-area scores, and the real size of the derived pictures (thumbnails etc.). `--enlarge-limit` is digits only, in thousandths, default 1250 (1.25×) |
| `python scripts/render_gate.py review --template 3` | Give the number of items N (1 to 50, digits only) and it prints a blank record form in the "review requested" state for items 1 to N |
| `python scripts/render_gate.py review --record records.json` | Checks that the review records you typed follow the rules, numbers them, and prints them back |
| `python scripts/render_gate.py review --record records.json --of 3` | Same as above; with the item total (N = 1 to 50) it also counts the items that have no review record yet (`unreviewed_total`). Without `--of` that number is `null` (not 0) |
| `python scripts/render_gate.py video-check --root work --cuts cuts.json --record reviews.json` | Reads the list of pictures for a video and the review records, and checks that all are ready (see [Check before a video](#check-before-a-video-video-check) below) |

`--root` (the work folder, default `.`) can be any folder (a link does not work); every other path below it must be a short relative path (no drive letter, server name or `..`). Reading a shared (UNC) or remote folder is done by the operating system and has not been tried on the development PC. The request file looks like this (`version` is 1, 1 to 50 items, `id` uses lowercase letters, digits, `-` and `_` up to 32 characters, `result` and `derived` are optional). The `id` is used only for checking and for finding duplicates and is never printed back; in the result an item is called by its number in the request list (from 1):

```json
{"version": 1, "items": [
  {"id": "view-a", "original": "before/a.png", "result": "after/a.png",
   "derived": [{"kind": "thumbnail", "path": "after/a_thumb.png", "size": [320, 180]}]}
]}
```

What `check` shows for each item:

| What it looks at | Mark | Rule |
|---|---|---|
| The result is the same file | `result_is_original` | The original and the result have exactly the same content |
| Enlarged a lot | `enlarged` | Sizes are compared after turning each picture the way its photo orientation (EXIF) says; marked when the scale is **above** 1.25× by default (exactly 1.25× is not marked). Shrinking is not marked |
| Width-to-height shape changed | `aspect_changed` | The shapes differ by more than 2%. The scale is then not calculated |
| The same pattern repeats | `…_grid_repeat` | Repeat-pattern score 500 (in thousandths) or more. Only repeats 8 to 64 pixels apart are seen. A hint is raised AT its level or above; only the enlargement mark needs the limit to be **exceeded** |
| Much of it is empty | `…_mostly_empty` | Empty-area score of 700 (in thousandths) or more |
| A derived picture differs from its declared size | `derived_mismatch` · `derived_missing` | `thumbnail`, `before_after` (side-by-side) and `vertical_crop` are opened as real files and their size is checked: matches `ok`, differs `mismatch`, file not found `missing`, cannot be read `unchecked` (up to 8 per item). A declared file that is missing or unreadable also counts as a picture that could not be read: exit code 1 |
| Whether a person is in it | `person` | Not judged; always `unknown` |

Scores and marks (findings) alone do not change the exit code. An item with any finding or problem gets `needs_other_eyes` and the `review_requested` state.

| Exit code | Meaning |
|---|---|
| 0 | All pictures were read. Marks such as `enlarged` alone still give 0 |
| 1 | Some picture could not be read (missing, not a picture, refused such as 16-bit grey without alpha (`depth`) or CMYK (`color`), path rule broken, a declared derived picture is missing, etc.). Only that item is marked as a problem; the others are still checked. `derived_missing` is both a finding and a problem, so it gives 1 |
| 2 | The request was refused or failed (one fixed sentence; the typed values are not repeated), for example a wrong request file or a limit exceeded |

`review` only **tidies up what someone typed** according to the rules. One record has four fields: `item` (the item number, an integer 1 to 50; use the same number as in the `check` result), `state`, `model` (who) and `verdict`. Every record needs all four fields `item`, `state`, `model` and `verdict`; `review_requested` too, where `model` and `verdict` must be written as `null` (a missing field is refused). Every error of `review`, command-line mistakes included, starts with `review:`.

| State | `model` | `verdict` |
|---|---|---|
| `review_requested` | empty | empty |
| `review_recorded` | one of `claude` `codex` `antigravity` `gemini` `gpt` `other` | one of `pass` `fail` `needs_eyes` |
| `human_confirmed` | empty | one of `pass` `fail` `needs_eyes` |

Up to 150 records per run; the same item, state and model cannot be written twice. A record with the optional key `sha256` (the fingerprint of the picture file, 64 lowercase characters) is a duplicate only when state, model and `sha256` are all the same. The tool numbers the records (`review_id`) from 1 and refuses numbers you type. **A record is only what was typed.** The tool cannot know who looked, or whether anyone did; it stores nothing, and in `review` no verdict blocks anything.

**Optional key `unseen` (writing down what was not seen).** A review record may add an `unseen` list to separate "what was looked at" from "what was not". The list has at most 8 entries and accepts only the codes below. It is for picture review only; using these codes does not mean a video or a sound was reviewed.

| Code | Meaning | Group (`what`) | How far seen (`how`) |
|---|---|---|---|
| `not_opened` | The picture was not opened | `image` | `not_checked` |
| `region_not_viewed` | Part of the area was not looked at | `region` | `viewed` (only partly) |
| `text_unreadable` | Text could not be read | `text` | `viewed` (only partly) |
| `detail_too_small` | A detail was too small to see | `image` | `viewed` (only partly) |
| `mask_inside_unchecked` | The inside of the mask was not checked | `mask` | `viewed` (only partly) |
| `reference_not_opened` | A reference picture was not opened | `reference` | `not_checked` |
| `measured_only` | Seen only as numbers (tool measurement), not by eye | `image` | `measured_only` |
| `tool_unavailable` | There was no tool to look with | `image` | `not_checked` |
| `unknown_value` | A value that is not in the list above | `image` | `not_checked` |

- **If even one item is unseen, do not write wording such as "all passed".** The top sentence starts with "N unseen left, check before use" (in Korean: "미확인 N건 남음, 사용 전 확인 필요"). Only when nothing unseen is recorded and `coverage` is `none_recorded` may you write "no unseen recorded". That means "no gap was written down", not evidence that there is no gap.
- **Result key `unseen_report`.** It holds `unseen_total` (the tool counts one per item and reason pair), `unreviewed_total`, `contradictions_total`, `coverage` and `unseen_items` (item number, group, reason, how far seen). Each record also has `reviews[].unseen`, which is `[]` when nothing was written.
- **`coverage` has only three values, `incomplete`, `none_recorded` and `scope_unknown`; there is no "complete" value.** It is `incomplete` when anything is unseen, any item has no review, or any contradiction exists; otherwise `scope_unknown` when the total number of items is not known, and `none_recorded` when it is known.
- **`unreviewed_total` (items that have no review record yet).** It is a number only when the item total N (1 to 50) is given, as in `review --record records.json --of 3`; then it counts the items 1 to N with no `review_recorded` or `human_confirmed` record. Without `--of` it is `null`, and **`null` is not 0** (it means "unknown"). `--of` cannot be combined with `--template`, and a record whose item number is larger than N is refused (exit 2).
- **Contradiction list `contradictions`.** A separate key outside `unseen_report`; it is a non-authoritative aid. A `pass` with anything unseen is shown as `pass_with_unseen`, and a `pass` with `measured_only` as `measured_only_with_pass`. Nothing is refused for this.
- **Refusals and counting.** The 4 reserved codes that are not accepted yet (`video_not_played`, `audio_not_heard`, `frames_not_sampled`, `drawing_unread`) are refused (exit 2), as are a known code written twice and a value that is not a list. Any other string that is not in the list is not refused: however many there are (even a repeated string), they are counted as one `unknown_value` per record, and the typed text is never shown in the output.
- An empty list (nothing unseen) is not proof that everything was seen: the writer may have left something out, and the tool cannot know.

Limits: the request file and the output are 256 KiB each, up to 400 files per run counting the request file, 32 MiB per picture, 512 MiB per command in total, 12 million pixels, each side 8 to 8192 pixels, and single-frame 8-bit PNG, JPEG and WEBP pictures are read. Of 16-bit PNG files, only gray without alpha (PNG type 0) is rejected; RGB, gray with alpha and RGBA (types 2, 4 and 6) are reduced to 8-bit and accepted. Integer and float pictures and the 16-bit grey PNG without alpha are refused for the reason `depth`; CMYK, YCbCr, LAB and HSV pictures are refused for the reason `color`. For a result picture the reasons are `result_depth` and `result_color`; for the original they are `original_depth` and `original_color`. A path is at most 240 characters.

**Limits you should know**

- The scores are **for reference only**. A score or mark (finding) alone never blocks the work or changes the exit code, and no mark does not mean the picture is safe. Even when it passes, check by eye.
- The empty-area level 700 is only a "please look" hint. Even a completely white picture scores about 886 (914 in the test run for this document) because the border counts as detail, and a simple scene can go above 700.
- The repeat pattern is seen only for 8 to 64 pixel periods (tiles 100 pixels apart are not found). If the reduced picture is smaller than 140 pixels on a side, or too flat, the repeat score is not calculated.
- Whether a person appears is not judged (`person` is always `unknown`).
- Reading from a shared (UNC) or remote folder is done by the operating system and was not checked on the development PC (unverified). That nothing is sent to an image-generation service is checked in the code, and is a different statement.
- On Windows the tool holds the checked folder open so it cannot be moved or replaced meanwhile. On other systems it checks only the identity of the folder and cannot stop a move; this part was not run and checked (unverified).

Values from a real run on test pictures (the same in every edition): a 640×360 picture made 800×450 is exactly 1.25× and is not marked, 806×453 is `enlarged`, a 652×360 result is accepted as the same shape, 653×360 is `aspect_changed`, and a 16-pixel tile pattern scores 1000 and gets `grid_repeat`. How it decides and the test results are in the [CHANGELOG 0.6.0](CHANGELOG.en.md).

#### Check before a video (video-check)

Before making a video, this answers "have these pictures been checked?". Put two files in the work folder.

```text
cuts.json    {"version":1,"cuts":[{"image":"out/01.png","space":"interior","representative":true},
                                  {"image":"out/02.png","space":"interior"}]}
reviews.json {"version":1,"reviews":[{"item":1,"state":"human_confirmed","model":null,"verdict":"pass",
                                      "sha256":"<sha256 of 01.png>"},
                                     {"item":2,"state":"review_recorded","model":"claude","verdict":"pass",
                                      "sha256":"<sha256 of 02.png>"}]}
```

- **Cut list.** 1 to 50 cuts. The cut number is the position in the list (from 1), and `item` in a review record is that number. `image` and `space` (`interior`, `exterior`) are required. List **every** picture that will really go into the video, in order.
- **Passing record.** `verdict` is `pass` and `sha256` equals the current file. If the picture changes, check it again. Copy `sha256` from the output of `check` or `video-check`. A record whose `unseen` has a code such as "not opened" does not count.
- **Representative picture with people.** If there is such a scene, write `representative_people: true` on that cut. It passes only with a record that a person looked at it and confirmed it. It is counted apart from the "exactly one" per kind below. You may set it together with `representative`: that cut is then its kind's representative through `representative`, and a person's pass is still needed. Ask for the confirmations of all representative pictures at once (a wording rule; the code does not check it).
- **Other optional keys.** In a cut: `lens_mm` (how wide the lens is, a 35 mm equivalent number; smaller is wider) and `lens_reason` (why that lens). At the top: `people_none_reason` (why there is no people scene). They are only notes: the tool does not judge or report them.
- **Versions.** Older editions (below Claude or Codex 0.15.0, or Antigravity 0.14.0) refuse a file with these new keys (exit code 2).
- **Representative cut.** For each kind (interior, exterior) set `representative: true` on exactly one cut. It needs an accepted pass record of a person (`human_confirmed`) for that file. Other cuts may pass with an AI record; those with no accepted pass record of a person for the file are listed in `ai_only`.
- **Result.** Exit code **0** all ready, **1** some cut not ready (see `reason` on screen), **2** could not be judged (missing file or wrong shape). **Go on only when it is 0.**
- **An AI must write `human_confirmed` only for pictures the user says they looked at.**

<a id="notices-that-block-nothing-0150"></a>

#### Notices that block nothing

While preparing and finishing a picture (`render_guard.py`) you are told the following. **These are notices only; nothing is blocked.**

- **A reference picture is missing.** `reference_roles_missing` in the job file lists which of material (`material`) and light (`lighting`) has no reference picture. A picture given without `--ref-role` still counts as missing. Preparing also says it as a warning on the screen (stderr).
- **Light descriptions contradict each other.** `light_conflict` is `true` only in a form the tool recognizes: what you wrote is nothing but light words and a few fillers such as "light" (for example `late afternoon, neutral lighting`). A pair that may contradict inside other wording gives `light_check_needed` (needs checking), and words outside the list can be missed. When you edit an original with no reference picture, or only with material references, a built-in neutral-light sentence is added. Then writing just "sunset" can raise the notice.
- **The result is smaller than the original.** The result record (manifest) of an edit has `result_smaller_than_source` set to `true`. `"unknown"` means it could not be told.
- **Limits.** The light check reads only fixed Korean and English words and does not look at pictures. `false` does not mean there is no contradiction.

<details>
<summary>Versions in which these arrived</summary>

- The people confirmation of representative pictures, the other optional keys and the notices above: since 0.15.0
- The screen warning (stderr) for a missing reference picture: since 0.15.1 (AGY 0.14.1)

</details>

**What this check cannot do:** a record is a text file, so an AI that writes a made-up human confirmation is not stopped. A cut left out of the list, or a wrongly named kind, is not noticed. Files can change after the check. If the video tool does not run this check, nothing is blocked.

### 8.7 av_check.py (narration pace check)

A reference tool that tells you **in numbers how fast a narration is**, from the narration sound (a WAV file) and the script to be read (a UTF-8 text file). It does not make videos; it only checks with numbers. It never says "good, bad, passed or failed", and its output always carries `human_review_required: true` (a person has to look). The tool **cannot hear** the sound, so the sound is listed as "measured only, not heard". Please listen yourself. One more command, `duration`, asks for the length of a video or sound file (see below). One more command, `sheet`, picks sample pictures out of a video and gives numbers about them (see below). There is also `compare`, which holds the start and end of a video against two reference pictures (see below). Neither means the video was watched.

<details>
<summary>Versions that added each command</summary>

- `pace`: v0.7.0
- `duration`: v0.8.0
- `sheet`, `compare`: v0.9.0

</details>

```powershell
python scripts/av_check.py pace --audio "C:\work\narration.wav" --script "C:\work\script.txt"
```

- **Files `pace` reads.** Only two. `--audio` is a `.wav` file and `--script` is a UTF-8 text file `.txt` (a BOM is allowed). Both must be **absolute paths** (starting with a drive letter). A relative path, `..`, a network share (UNC), a link, a special name such as `CON`, and the same file given twice are refused. A colon anywhere except right after the drive letter (`C:\`), such as `a.wav:x` (a hidden data stream) or `C:a.wav` (a drive-relative path), and a network drive (also a mapped one) are refused too (`path_colon_rejected`, `remote_drive_rejected`). The same rules hold for the paths of `duration`.
- **It writes nothing.** No file is written (not even `__pycache__`), and the internet is not used, and `pace` calls no other program (only `duration` runs the one ffmpeg program described below). The modules the code uses contain no network module; this is checked in the code. The result is one JSON line on screen, and only the file **name** is shown, never the folder path.
- **There is no speech recognition.** The pace is "Hangul letters in the script ÷ length of the sound in seconds". One Hangul letter counts as one syllable. If the script differs from what was really read, the numbers are wrong too.
- **The numbers.** Script syllables, sound length, a list of pauses (start second and length in seconds, at most 200), the pause count and total, and three syllables-per-second values (`…_with_pauses` = from the first sound to the last sound, `…_without_pauses`, `…_whole_file`). The values without the letters in brackets (`…_excl_brackets`) come too. What could not be measured is `null` and is listed in `measured`, `unmeasured` and `numbers.causes` (cause codes).
- **Sound it can read.** Integer (PCM) WAV: 8, 16, 24 and 32 bit, 1 to 8 channels, 8000 to 192000 Hz, at most 1 GiB and 2 hours. Floating point and compressed WAV cannot be read (`audio_format_unsupported`). The script is at most 1 MiB; a path is at most 240 characters. An extensible-format WAV (WAVE_FORMAT_EXTENSIBLE, common for 24 bit) is read only on Python 3.12 or newer; on 3.10 it could not be read (`audio_format_unsupported`; 3.11 not checked). Reading a 1 GiB file may take around 30 seconds (an estimate scaled up from 11.5 MB in 0.36 s; 1 GiB was not measured).
- **Exit codes.** 0: at least one number was produced (**not everything was measured**: look at `measured` and `unmeasured`). 2: the input was refused (nothing measured, nothing written; one fixed-cause JSON line on screen, `{"cause": …, "command": "pace", "error": "input_rejected", …}`; the typed path or content is not repeated). 3: the input was accepted but nothing could be measured (a JSON line is still printed). Code 3 exists only in `av_check.py`.

**Length check `duration`**

It only tells the **length (seconds)** of a video or sound file and **whether it has a video stream and a sound stream**. It asks ffmpeg for the values written in the file header; it does not play, watch or listen to the video. **It does not mean the video was watched.** It writes no file (writes: 0).

```powershell
python scripts/av_check.py duration --input "C:\work\clip.mp4" --ffmpeg "C:\tools\ffmpeg\bin\ffmpeg.exe"
```

- **Replace the example path.** `C:\tools\ffmpeg\bin\ffmpeg.exe` is only an example; put the location of `ffmpeg.exe` on your PC.
- **ffmpeg is a separate program that you install yourself.** It is not in this repository or the plugin. Give the absolute path of the `ffmpeg.exe` you installed with `--ffmpeg` or the environment variable `RENDERBOSS_FFMPEG`. Without it the exit code is 3 (`ffmpeg_not_given`). You trust this program and run it yourself; the tool runs the path it is given. The name must be `ffmpeg.exe`, there must be no link on the way, and it must not stand in the current working folder or the folder of the input file (`ffmpeg_name_rejected`, `ffmpeg_path_in_work_area`).
- **File it reads.** One `--input`: `.mp4` `.m4v` `.mov` `.m4a` `.mkv` `.webm` `.avi` `.wav` `.mp3` `.aac` `.flac`. If only the name fits but the first bytes do not (a list file or a playlist renamed to `.mp4`), it is refused before ffmpeg is called (`format_not_recognized`).
- **The numbers.** `seconds` (length), `has_video_stream` and `has_audio_stream` in `numbers.duration`. A value that could not be measured is `null`. The length query is ended when it does not finish within 60 seconds, and reading stops when its stdout passes 64 MiB. The `-version` check before it has its own limits of 10 seconds and 64 KiB.
- **Exit codes.** Same meaning as for `pace`. 0: the length was measured. 2: the input was refused. 3: the input was accepted but the length could not be measured. The reason is one closed code in `numbers.causes`: `ffmpeg_not_given` (no ffmpeg path given), `ffmpeg_not_runnable` (could not be run, is not ffmpeg, or ended abnormally), `ffmpeg_timeout`, `ffmpeg_output_too_large`, `duration_unknown` (no length found in the header). A file whose length was read but that has neither a video stream nor a sound stream counts as measured, so the exit code is 0; `numbers.causes` then holds `video_no_stream` and the unseen list has `unknown_value` (`what` is `other`).
- **The path checks are not a security control.** The checks that refuse a link, a colon, a network drive or an ffmpeg inside the working folder only reduce mistakes and planted files. They do not stop a harmful ffmpeg, and a short gap remains between checking a path and opening the file, in which the file can be swapped. Asking ffmpeg for `-version` to see that the name fits only prevents typos.
- The output shows file **names** only. Folder paths, ffmpeg error text and environment variables are never shown.

**Sample sheet `sheet`**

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
- **Unverified:** accuracy on a real architectural video has not been measured. It was run on the development PC only on a synthetic video of three solid-colour parts (ffmpeg 7.1), which showed that numbers and a picture come out. Only this one kind of ffmpeg build was tried, and how other builds behave is unverified. A change of the file while it is read is not fully prevented (see above).

**Start and end comparison `compare`**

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

Every field and real output examples are explained in [the av_check calling contract](docs/av_check-contract.en.md).

### 8.8 plan_compare.py (comparing a drawing table and a model table)

A reference tool that compares a flat table read from a drawing with a table read again from the 3D model, **counts which walls, doors and windows form pairs, works out the offset, the wall length gap, the wall end distance and the door and window width gap from the pairs and gives only the count, median and largest per category, in whole mm, and lists what was not seen**. It does not say good or bad and blocks nothing. The table shape follows only the SoDam-side contract `plan_evidence` v1; no SoDam program code is in this repository.

```powershell
cmd /c "python scripts\plan_compare.py < C:\work\pair.json"
```

- **Input.** One JSON object on standard input: `{"drawing": <table>, "model": <table>, "plan_align": <alignment input>}`. The only command-line arguments are `-h`, `--help` (help) and `--picture` (overlay picture). It opens or writes no file and uses no network. `plan_align` is three or more points (up to 64) that mark the same place in both tables, plus the digests of both tables (`digests`). If each point carries `refs` (the category and the two ids of the wall, door or window the point sits on), the elements the alignment stands on are known and the difference numbers can be given. If `refs` is left out or written on only some points, the report and the pair counts are still given and only the difference numbers are withheld (`align_refs_missing`). Even with all of them, the numbers are withheld when the position cell of a named element is unknown (`align_refs_unverifiable`), and a wrong reference rejects the alignment (`align_mismatch`).
- **Difference numbers.** The offset (`offset`), the wall length gap (`length`) and the door and window width gap (`width`) are worked out from the pairs, but the report holds only `{n, median, max}` per category and kind of measure (sample count, median, largest, whole mm). There is no value per pair. Pairs that stand on the alignment (pairs of elements that have the same place as an alignment point) are left out of the samples and reported in `pairs_on_alignment_points` and `align_used`. There is no tolerance or pass line.
- **A pair is the nearest neighbour.** The 1000 mm radius only limits which items can be paired. A wrong neighbour can be paired, and a real counterpart that is farther away can stay without a pair (`compare.pairing_note`), so a small largest value does not mean that the gaps are small.
- **How partners are chosen.** Two walls can be paired only when their directions differ by 45 degrees or less (a wall of length 0 has no direction and can be paired with any wall). Among candidates at exactly the same distance, as many pairs as possible are made first, and among those the most alike are chosen (walls: direction and length; doors and windows: width). When more than 64 elements on one side compete, the result may not be the most alike one.
- **Slanted walls.** When all the nearest walls run another way (they part by more than 20 mm sideways over the shorter wall), walls of the same direction that are up to 20 mm farther are looked at too, and the one whose ends fit better can be chosen. What remains: short walls that part by 20 mm or less count as one direction. A turned wall with no candidate of its own direction is still paired, and the angle itself is not reported (see the end distance below). A long wall (6 m: about 0.2 degrees) may take another wall that lies almost on it. In a group with more than 64 competing elements on one side, the choice may not be the best. The report is for reference, not a verdict.
- **Wall end distance.** `compare.stats.walls.endpoint` {n, median, max}: the smaller of the farther end gaps of the two ways to match the ends (whole mm, rounded up). With the same middle and length, a different direction can show. A hint that means something only if the pair is right; no verdict. The angle itself is not given.
- **Partly read tables.** If a table was not read whole, write `schema: 2` and `coverage` (per category: `complete`, `partial` or `unread`). The result is marked as a partial comparison (`compared_partial`), what was not read is not counted as 0, and it is not to be used as a baseline (a saved result to compare against later). Limits: an empty list in the old form (`schema: 1`) cannot be told apart from "not read", and real drawings and 3D models are unverified.
- **Door type cell.** A door may carry `door_type` (`hinged`, `sliding` or unknown). It is accepted, **door types are not compared**, and the report says so.
- **Overlay picture.** With `--picture`, instead of the numbers a picture of the drawing table and the 3D table laid over each other (SVG, a picture format a web browser opens) is printed **on the standard output**. Do not write it straight to a file with `>` (a file of the same name is wiped, and a failed run can leave an empty or half file). Follow [the keeping steps in the contract](docs/plan_compare-contract.en.md#the-overlay-picture---picture). If one side has nothing to draw, you get one `no_picture` line and exit 1 instead.
- **Rounded cell.** If some wall coordinates or thicknesses were rounded to whole millimetres before the table was made, the table may say so at its top with `rounded` (the wall ids and the largest shift, 1 to 500 µm, a thousandth of a millimetre). The comparison and its numbers stay the same and the report copies both sides. **A person should check the listed walls.** A wrong form or a missing wall id rejects the whole table ([contract](docs/plan_compare-contract.en.md#the-rounded-cell-rounded)).
- **What a ‘confirmed’ unit means.** When `tables` in the report has `units_trust: confirmed`, the note `units_note` comes with it. `confirmed` may be a declaration by the user, and the table alone does not show what it rests on. Check one wall thickness or dimension against the drawing.
- **States.** `compared` and `compared_empty`, `compared_partial` (a partly read table) (exit 0), `stopped_unknown`, `shape_invalid` and `align_rejected` (exit 1: nothing was compared, everything is unconfirmed). If the input cannot be read or the computation cannot be finished (`compute_timeout` included), it gives exit 2 and only one JSON line (`input_rejected`). The digests and `thresholds` are only in a finished report (exit 0 and 1), not in the help or the exit 2 output. **Exit 0 only says that the report was written to the end. It is not a pass.**
- **Limits.** 256 KiB per table, 24 KiB for the alignment input, 549,888 bytes in total, 10 seconds each for reading and computing, up to 1024 items per list. If the whole input goes over the byte limit it is refused at once while it is read (`stdin_too_big`); the limit for one table (`table_too_big`) is judged after everything was read. Reading that ends later than 10 seconds (exactly 10.000 seconds is accepted) gives `stdin_timeout`.
- **Limitations.**
  - 20 mm is the line of the alignment check (how far the distance between the same two points differs between the tables, and the distance a point keeps after the mean shift). So a gap of 20 mm or less is not caught by that check.
  - Rooms (`rooms`) and wall thickness are not compared, and door and window heights are not in the contract.
  - The independent source is always "independent source not confirmed".
  - An alignment error that both tables share is not caught.
  - With no pair at all (`compared_empty`) both tables are written as not checked. The numbers are hints, not a verdict. It was not tried with a real drawing and model (unconfirmed).
  - The overlay picture draws only the places of the two tables, not pairs or pair numbers.

<details>
<summary>Changes to the table comparison by version</summary>

- v0.14.1: a note (`units_note`) on what a ‘confirmed’ unit means
- v0.13.0: wall end distance
- v0.12.2: pairing of slanted walls. Before, slanted walls that overlap with middles a few mm apart could swap partners.
- v0.12.1: how partners are chosen. Before, two walls with the same middle (a cross shape) could leave one without a partner.
- v0.12.0: the rounded cell
- v0.11.0: the overlay picture
- v0.10.1: the door type cell
- v0.10.0: partly read tables
- v0.9.0: `plan_compare.py` added

</details>

The input shape, the `refs` rules, the 8 alignment rejection reasons, the 11 unseen causes, the states and exit codes, and the values from a real run are in [the plan_compare calling contract](docs/plan_compare-contract.en.md).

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

### 8.9 video_steady.py (less video shimmer)

In AI-made architecture videos, fine texture such as brick, tile or window bars can change a little from frame to frame (one picture of the video) and **shimmer**. `video_steady.py` reduces that shimmer (since v0.18.0; in the Antigravity edition since 0.17.0). It does not invent new scenes with AI, and it sends and downloads nothing. In a conversation you can say "The brick texture in this video is shimmering. Please reduce it" (skill `renderboss-video`; whether a new conversation really picks it up is **unverified**).

**In Claude Code (the edition of this README), Claude only writes the job instruction, checks, and runs `measure` (and `topaz --check`). The `still` and `topaz` runs that make video go to Codex or Antigravity (AGY).** You are asked once per project, at the start, which of the two. Paste the instruction into a new conversation of Codex or Antigravity that has RenderBoss installed; it makes the video there, and Claude checks what comes back and measures it. The `still` and `topaz` commands below are run by that side.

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

All exit codes and output fields are in the [video_steady call contract](docs/video_steady-contract.en.md).

### 8.10 video_motion.py (titles and before/after video)

Puts **your own title or short description** on an architecture video or photo, or turns **two before/after pictures of the same view into a comparison video** (since v0.19.0; since 0.18.0 in the Antigravity edition). The text goes in exactly as you give it, no new video is invented with AI, and nothing is sent or downloaded. In words: "add a title to this video", "make a before/after video from these two pictures" (skill `renderboss-motion`).

**In Claude Code (this README's edition) Claude writes the job instruction, checks (`title --check`) and verifies the result. Running `title` and `compare`, which make the video, is handed to Codex or Antigravity (AGY).** Claude asks once per work who should do it. Paste the instruction into a new Codex or Antigravity conversation where RenderBoss is installed and it is made there.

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

### 8.11 thumb_make.py: thumbnail drafts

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

<a id="intent-page"></a>

### 8.12 Intent to scene and video review

Use the page for your own architectural work if you chose to include a final page in the brief and finished the scene with GPT (Codex) or AGY. Client work and projects that keep the 3D render as is are excluded.

1. Call `renderboss-intent` by name in the chat. Prepare one line of intent, the 3D image before the AI finish, and the finished scene. For the line drawing, use one of these three.

| What you have | What goes on the page |
|---|---|
| A PNG line drawing | That picture |
| Line coordinates typed in the chat, with one line of description | Lines drawn by the program itself, with the description (no PNG needed) |
| Nothing | Only the intent text in that panel (no panel title) |

Coordinates use an area 800 wide and 500 high, with (0, 0) at the top left. Each line is its start and end point `[x1, y1, x2, y2]`, and 1 to 200 lines are accepted. The description can be up to 60 characters and is refused if it does not fit the panel. Giving both a PNG and coordinates is refused. A JPG line drawing is not accepted.

2. Look at the two images side by side and record the floor count, windows and doors, materials, and large furniture. Mark hidden details **Unverified**. Mark an item **Not applicable** only if you can see that it is absent from both images.
3. Run `make --check` to review the intent, images, comparison and whether the caption will appear. After the user confirms, Codex or Antigravity uses the approved `checked_snapshot` and the same inputs to lay out a 1920×1080 PNG with the line of intent and four panels for the **line drawing / 3D before the finish / finished scene / checks**. `--check` does not preview a drawing given as coordinates; it reports the number of lines and the description. If the inputs change, ask the user to confirm again. Claude Code prepares the record and instructions and checks the result. Laying out the images requires Pillow.

The caption **“AI로 완성, 설계는 그대로”** (“Finished with AI, design preserved”) appears only when all four items **match** or are **not applicable**, and the two images have the same viewpoint and aspect ratio. The program compares the values a person entered. The caption covers visible details and cannot establish whether the design can be built or meets legal requirements.

To review a video transition, use `frames` in `renderboss-motion` to extract and visually compare the first, middle, and last frames. Each image shows the video name and an approximate time. The tool stops with **Too few samples to compare** if the three frames are too similar. These samples cannot replace a review of the full video. This check requires ffmpeg and Pillow.

Use on real projects and in new Claude Code, Codex, and Antigravity conversations is unverified.

## 9. How it works and workflow

#### Diagram 1. Order of use

The order from your request to the result. A drawing tool is called only after you agree. Whether photos may be sent for review is a separate thing to confirm.

> If you see a block of text starting with `mermaid` (code) instead of a picture, your viewer does not support Mermaid (a way to draw pictures from text). Each of the three diagrams in this document has the same content in the table or list right below it, so read that. The GitHub web page was checked and shows them as pictures (2026-12-26). Other editors and viewers were not checked.

```mermaid
flowchart TD
    A["You: ask in plain words"] --> B["Write the job sheet: render_guard.py --prepare"]
    B --> C{"One confirmation: go ahead?"}
    C -->|"Not agreed"| S["No drawing tool is called"]
    C -->|"Agreed"| D["The tool you chose draws the picture"]
    D --> P{"Picture file received?"}
    P -->|"No"| X["Failure report: the reason as it is"]
    P -->|"Yes"| E["Verify: render_guard.py --finalize"]
    E --> F{"Exit code 0?"}
    F -->|"No"| X
    F -->|"Yes"| V{"May the original and result be sent for review?"}
    V -->|"No"| M["Not sent to the reviewer: check by eye yourself"]
    V -->|"Yes"| G["Read-only reviewer compares by eye"]
    G --> H["Report to you"]
```

| Step | What happens |
|---|---|
| 1 | You ask in plain words (for example "change this building photo to sunset"). |
| 2 | Claude writes the job sheet (`_job.json`, `_prompt.txt`) with `render_guard.py --prepare`. |
| 3 | Claude asks "Which tool, how many minutes, one run. Go ahead?" No drawing tool is called before you agree. If you already approved it clearly, e.g. "run it now", it does not ask again. |
| 4 | The tool you chose draws. Codex and Antigravity are started as a new process and the picture file is received; ComfyUI makes `_raw.png` through `comfy_connector.py --run`. |
| 5 | With `render_guard.py --finalize` Claude restores the area outside the mask from the original (when there is a mask), checks the real size and proportions (within 3 %) and makes `_gpt.png` and `_manifest.json`. If no picture file arrived, the failure is reported without this step. |
| 6 | If the exit code (the number a command leaves when it ends) is not 0, there is no review step and the failure is reported as it is. An edit without a mask that fails the proportion or requested-size check is saved with its record but still counts as failed. A masked edit that differs by more than 3 % gets no final picture or record; only the picture the tool made remains. |
| 7 | If the exit code is 0, confirm that the original and result may be sent for review. **Take care of this yourself:** the plugin code does not ask it automatically. If it matters, say "ask me before the review" with your first request. |
| 8 | If you allow it, `renderboss-reviewer` (read-only) compares by eye and reports to you. If not, say not to send them and check by eye yourself. |

**What mask compositing does (plain explanation):** even if the drawing tool redraws the building too, the places the mask marks as "keep" are **painted back with the pixels of the original photo.** So outside the mask (opaque) the original pixels are kept as they are.

- **Less visible seams (from 0.16.2):** the colours inside the mask are matched to the surroundings, and the outermost few pixels (2 to 12) are mixed with the original. So the inside is not pixel-for-pixel what the drawing tool made. The picture file you received is left as it was.
- **Drawing the mask:** draw it a little larger than what you want changed. A mark caused by shapes that do not line up may remain.
- **When colours are not matched:** if fewer than half of the surrounding pixels are close to the original, the colours are left as generated and a warning is printed (the edge is still mixed).

Inside the mask a person has to check by eye.

**Proportion check:** if the result's width-to-height proportions are within 3 % of the original's, the result is scaled to the original size and then composited. Beyond 3 % a **masked edit is rejected**: no result or record file is created and only the picture file you received is left as it was (the same job can be finalized again). An **edit without a mask** is not rejected; the result is saved but marked with `aspect_ratio_pass: false` and `errors`. In that case, to try again you raise `--attempt`.

**When the picture hint appears** (in any one of these cases):
- A message contains building, architecture or interior words together with picture, render or photo words (for example "change the building exterior render to sunset").
- A phrase that is clear by itself, such as "architectural visualization".
- Architecture words appear together with "AI" (it can appear even when the work is not about pictures).
- Building words (building, exterior, elevation and so on), an editing word (change, edit and so on) and a visible target (lighting, sunset, sky and so on) appear together. No picture word is needed (for example "change the exterior to sunset").
- A real-photo phrase such as "photorealistic" or "look like a real photo" appears together with a room or building word (living room, kitchen, apartment and so on), for example "make the living room look like a real photo". The food, pet and people exclusion applies only to this real-photo condition. A message that meets another condition above still gets the hint even for a food photo, for example "For architectural visualization, make this food photo look like a real photo".

**When the picture hint does not appear** (the video-shimmer hint is described below):
- Words such as video, CAD, BIM, 3D, SketchUp, Blender, Revit, Rhino, DWG or DXF are present (also the Korean words for video and drawing).
- The only architecture meant is IT design, not buildings, as in "software architecture".

**A picture that goes into a video later is the exception.** When there is a real-photo phrase, the work now is a picture, and the video is only a later use ("to use in a video later"), the video word is set aside and the conditions above are checked as usual (for example "a photorealistic lobby image to use in a video later"). When a message that mentions a video also names video work such as subtitles, editing, shorts, narration or animation, the exception does not apply and no hint appears (this does not concern a "photo editing" request that mentions no video). Without a real-photo phrase there is no exception.

**Video-shimmer hint (since 0.18.1).** When one message has all three below, one line pointing to `renderboss-video` is added.

1. A video: video, footage, animation, still shot, an mp4 file name and so on.
2. A building: architecture, building, interior, facade, brick, tile, window bars and so on. With only a room word, footage "shot in a living room" gets no hint.
3. A problem: you say shimmer, flicker or jitter is happening ("the bricks shimmer", "there is some flicker"), or you ask to fix or check it. Words that only describe ("a new video with flickering windows") and unclear messages get no hint.

Example: "The brick texture in this building video is shimmering. Please fix it".

**Quiet:** requests that neither say shimmer is happening nor ask to fix it (a new video with flickering windows, or just the words "building video shimmer"), a cut only described as already made from one photo, asking only for another job such as subtitles, trimming or music, or only for monitor settings, with no request to fix the shimmer; videos not about buildings (games, lectures, family); flicker of a screen, code, app or LED; camera shake; drawing, CAD and BIM requests, and work inside Blender, SketchUp or Revit. A request to fix shimmer in a video already rendered with these tools does get the hint.

**Not covered yet:** a request to make a still-cut video from one photo, with no shimmer mentioned and no fix asked, gets no video hint (a follow-up task; call `renderboss-video` by name). The hook only picks the topic. A message that asks for a new video or refuses the fix may still get the hint when it mentions shimmer. The hint says to follow it only to check or fix the shimmer of an existing building video, and otherwise to ignore it and follow the user; the AI that reads it decides. Still, a message that asks for another job such as subtitles or file size, with no request to fix the shimmer, may get no hint even if it mentions shimmer.

It goes by words, so it can miss a request or add the line where it is not needed. If it does not appear, ask for `renderboss-video` by name. Claude Code writes the instruction sheet and checks only; making the video goes to Codex or Antigravity after your confirmation. Whether the hint appears and the skill is picked up in a new conversation is **unverified**.

It looks only at the first 3,000 characters of the input, writes no files, uses no network and always ends normally (0). It does not appear when you work inside the plugin's own folder.

## 10. Architecture and file locations

It is split into three layers.

| Layer | Job | Files |
|---|---|---|
| Procedure (skill) | The steps and promises Claude follows | `skills/renderboss/SKILL.md`, `generators.md`, `skills/renderboss-video/SKILL.md`, `skills/renderboss-motion/SKILL.md`, `skills/renderboss-thumbnail/SKILL.md` |
| Code | Making job sheets, measuring size, mask compositing, records, ComfyUI connection | `scripts/*.py`, `workflows/*.json` |
| Review and hint | Independent review by eye, the hint line | `agents/renderboss-reviewer.md`, `hooks/` |

#### Diagram 2. Structure

How the parts inside the plugin connect to the drawing tools outside and to your work folder.

```mermaid
flowchart LR
    U["You"] --> CL["Claude Code"]
    subgraph PLUG["RenderBoss plugin"]
        HK["Hint-line hook: hooks"]
        SK["Procedure: skills/renderboss"]
        SC["Code: scripts and workflows"]
        RV["Reviewer: renderboss-reviewer"]
    end
    subgraph TOOL["Drawing tool (your choice)"]
        CX["Codex / Antigravity"]
        CF["ComfyUI"]
    end
    subgraph WORK["Work folder on your PC"]
        IN["Original photo"]
        OUT["Results and records: outputs/renderboss"]
    end
    HK --> CL
    CL --> SK
    CL --> SC
    CL -->|"Started anew after you agree"| CX
    SC -->|"Job submitted after you agree, this PC by default"| CF
    CL -->|"After sending is allowed"| RV
    IN --> SC
    SC --> OUT
```

1. You talk to Claude Code. The hint-line hook adds a hint to messages about architectural images.
2. Claude Code follows the procedure and runs the scripts. The scripts read the original photo and leave results and records in `outputs/renderboss`.
3. Claude Code starts Codex or Antigravity as a new process; the plugin's connector script connects to ComfyUI. Starting Codex or Antigravity and submitting a ComfyUI job happen only after you agree; the ComfyUI connection check (`--check`) can run before that. ComfyUI is this PC by default; a remote server needs separate consent and `--allow-remote`.
4. A read-only reviewer compares the results. Confirm first that the original and result may be sent.

```
SoDam-RenderBoss/
  .claude-plugin/    plugin.json, marketplace.json     plugin and marketplace name tags
  agents/            renderboss-reviewer.md            read-only reviewer
  hooks/             hooks.json, renderboss-hint.mjs   hint-line hook (Node.js)
  skills/renderboss/ SKILL.md, generators.md           procedure, per-tool commands and instruction templates
  skills/renderboss-video/ SKILL.md                    procedure for video shimmer
  skills/renderboss-motion/ SKILL.md                   procedure for titles and before/after video
  skills/renderboss-thumbnail/ SKILL.md                 procedure for thumbnail drafts
  scripts/           render_guard.py, builtin_guard.py, comfy_connector.py, retouch_check.py, render_gate.py, av_check.py, plan_compare.py, cut_compare.py, send_copy.py, video_steady.py, video_motion.py, thumb_make.py
  workflows/         qwen-image-edit-2511.api.json, qwen-image-2512.api.json   ComfyUI job templates
  tests/             unit tests (unittest)
  docs/              transfer-and-delivery, platform-notes, av_check-contract, render_gate-contract,
                     plan_compare-contract, video_steady-contract (each .md and .en.md), HANDOVER-archviz-router.md
  CHANGELOG.md, CHANGELOG.en.md
  LICENSE, NOTICE, LICENSES/MIT-upstream.txt, THIRD_PARTY_NOTICES.md, THIRD_PARTY_NOTICES.en.md
  requirements.txt   Pillow 10 or newer, below 13
  requirements-test.txt   PyYAML for tests
  README.md, README.en.md
  claude/plugins/sodam-renderboss/   the folder Claude Code installs (exact copies of 25 root files)
  codex/             the Codex edition (guide: codex/README.md)
  agy/               the Antigravity edition (installer install.py, plugin plugins/sodam-renderboss/)
  .agents/plugins/   marketplace.json   the Codex edition's marketplace (points at the plugin inside codex/)
  .github/workflows/ tests.yml          GitHub automatic tests (CI)
  .gitignore, .gitattributes            git settings files
```

Claude Code installs only the `claude/plugins/sodam-renderboss/` folder. The root tests and documents, `codex/` and `agy/` are not in the installed copy. The files in that folder must equal the root originals, which a test (`tests/test_claude_install.py`) checks. When you change an original, change its copy too.

| Document | Location | Content |
|---|---|---|
| This document | `README.md` / `README.en.md` | Korean and English (same content) |
| Per-tool commands | [`skills/renderboss/generators.md`](skills/renderboss/generators.md) | How to run Codex, Antigravity and ComfyUI, and instruction templates |
| Procedure | [`skills/renderboss/SKILL.md`](skills/renderboss/SKILL.md) | The steps and promises Claude follows |
| License | [`LICENSE`](LICENSE), [`NOTICE`](NOTICE), [`LICENSES/MIT-upstream.txt`](LICENSES/MIT-upstream.txt) | [chapter 17](#17-legal-and-license) |
| Third-party notices | [`THIRD_PARTY_NOTICES.en.md`](THIRD_PARTY_NOTICES.en.md) | External programs, models and lineage |
| Handover note | [`docs/HANDOVER-archviz-router.md`](docs/HANDOVER-archviz-router.md) | A request to correct another plugin's guide table (2026-11-20). Its note on the repository's visibility was corrected to the current state (public) on 2026-12-09. |
| Check tool contracts | [`av_check`](docs/av_check-contract.en.md), [`render_gate`](docs/render_gate-contract.en.md), [`plan_compare`](docs/plan_compare-contract.en.md), [`video_steady`](docs/video_steady-contract.en.md) | Input and output when another program calls them |
| Transfer and delivery | [`docs/transfer-and-delivery.en.md`](docs/transfer-and-delivery.en.md) | Notice per transfer and delivery checklist |
| Platform notes | [`docs/platform-notes.en.md`](docs/platform-notes.en.md) | Windows-only parts and macOS checks |
| Changelog | [`CHANGELOG.en.md`](CHANGELOG.en.md) | Changes by edition |

Note: README and `docs/` are not part of the installed copy (since v0.13.1). Read the documents on the GitHub front page or in a downloaded folder. To update the installed copy, use the two update commands in [4.4](#44-update-turn-off-remove).

## 11. Security and data flow

#### Diagram 3. Data flow

Who passes the photo and instructions to whom. The photo can reach the services used for drawing and review.

```mermaid
sequenceDiagram
    participant U as You
    participant CL as Claude Code
    participant SC as Plugin scripts
    participant TL as Drawing tool
    participant RV as Reviewer
    U->>CL: Name the photo and what to change
    CL->>SC: Prepare the job (--prepare)
    SC-->>CL: Job sheet and instructions
    CL->>U: State tool, time, one run, and ask
    U-->>CL: Agree
    Note over SC,TL: ComfyUI is this PC by default. A remote server needs separate consent and --allow-remote
    alt Codex / Antigravity
        CL->>TL: Start the tool anew with instructions and photos (edit: original, references)
        TL-->>CL: Picture file
    else ComfyUI
        CL->>SC: Run the ComfyUI connector (--run)
        SC->>TL: Upload job template and photos (edit: original, references)
        TL-->>SC: Picture file
    end
    alt No picture file
        CL-->>U: The reason for the failure as it is
    else Picture file received
        CL->>SC: Verify the result (--finalize)
        SC-->>CL: Exit code and check results
        alt Exit code is not 0
            CL-->>U: Failure report: errors or reason for refusal
        else Exit code 0
            Note over U,CL: Before review, confirm that the original and result may be sent
            alt Sending allowed
                CL->>RV: Ask to compare original and result
                RV-->>CL: Review report
                CL-->>U: Result and what to check
            else Not allowed
                CL-->>U: Not sent for review, please check it yourself
            end
        end
    end
```

1. You name the photo and the change; Claude Code prepares the job sheet with a script.
2. Claude Code asks you to confirm the generation and you agree.
3. Claude Code starts Codex or Antigravity anew, hands over the instructions and photos and receives a picture file. For ComfyUI the connector script uploads and receives the picture file. In an edit the original and the reference photos both go. ComfyUI is this PC by default; a remote server needs separate consent and `--allow-remote`.
4. If no picture file arrives, the reason is reported and it ends there.
5. If it arrives, a script checks it. If the exit code is not 0, there is no review and the failure is reported.
6. If it is 0, confirm that the original and result may be sent for review. Agreeing to the generation does not cover this, and the plugin code does not ask it automatically, so take care of it yourself.
7. If allowed, the reviewer compares them and Claude Code tells you the result and what to check. If not, check by eye yourself.

What stays where is in the table below.

| Data | Where it goes | Where it stays | Good to know |
|---|---|---|---|
| Original photo | Only read (never modified or deleted) | Where it already is | The original photo and result files are never overwritten (results are saved only as new files). Only the job sheet (`…_job.json`) is updated during `--prepare` and `--run`. |
| Photo and instructions → Codex / Antigravity | The tool is started as a new process and shown the copy in the work folder (without hidden information such as PC paths) | May stay in each tool's own history folder | Uses your own subscription quota. Claude tells you if the photo may be sensitive. |
| Photo → ComfyUI | This PC by default, another server only with `--allow-remote` | The server keeps a copy under a random name in `input/renderboss/` | Check the server after use. The connector does not delete uploads. |
| Photo → review (Claude Code) | Claude Code processes copies of the original and the result submitted for comparison (hidden information removed) | Retention depends on the service and account | Confirm permission to send both images before review. |
| Job and record files | `--out-dir` (default `outputs/renderboss`) | The same folder | **They contain this PC's folder paths.** Check before sending them to anyone. Do not commit `outputs/` to git (it is excluded by `.gitignore`). |
| API keys | The plugin does not handle them | - | It neither reads nor asks for an image-generation API key. |
| Hook | The start of your message gets a text check (in memory). If it looks architectural, a read-only check tells whether the current folder is the plugin's own folder | Nothing is kept | It writes no files, uses no network and always ends normally. |
| Pillow install | Only when you run `--init` and Pillow is missing: installed via `pip` into your user folder (internet). Other commands do not install anything and stop instead | User folder | You can prevent it with `--no-install`. |

Other promises: it never starts or stops ComfyUI, never uses the command that stops other people's queued jobs (`/interrupt`), and on a timeout cancels only your own item if it is still **waiting** (a job that is already running keeps running in ComfyUI; stop it there yourself if needed). The whole repository history was scanned (as of 2026-12-13), and no secret-key, token or private-key patterns were found. The current repository files contain no e-mail addresses. The author and committer addresses recorded in the commits are three noreply addresses provided by GitHub, plus two ordinary e-mail addresses left in older history (the original project and the earlier Codex repository).

### Privacy and external transfers

**AI draft pending legal review.**

Use the [transfer notice and delivery checklist](docs/transfer-and-delivery.en.md) to document each transfer, check remote copies and rights, and choose AI wording for clients before use and at delivery.

- **Before uploading**, confirm that the client permits external processing. External generation or review sends the photos, instructions and any results you submit to the service. Check retention, training and deletion settings for your account and the applicable terms for [Claude Code](https://code.claude.com/docs/en/legal-and-compliance), [Codex](https://openai.com/policies/terms-of-use/), [Antigravity](https://antigravity.google/terms/). Keep restricted material out of chats. Remove unnecessary faces, addresses, licence plates, drawing title blocks and image location data.
- **Hidden information in pictures you hand over**: Codex, Antigravity and the reviewer are given copies, not the originals. The copies drop information you cannot see, such as PNG text chunks, EXIF, XMP and comments (where PC folder paths or a location can sit). PNG, JPEG and WebP are not recompressed, and the colour profile (ICC) and orientation are kept (text inside the colour profile stays). Originals are not changed, and if a copy cannot be made the work stops instead of handing over the original. BMP, GIF and TIFF become a PNG copy only for the usual colours of 8 bits or fewer per colour; other formats and colours (16-bit TIFF, a BMP or GIF with a colour profile, TGA, PPM and so on) get no copy and the work stops. Every file that may be attached is listed with its hash in `send_files` of the job JSON, and right before handing over `--check-job` confirms that all of them are exactly what `--prepare` made. A failed prepare removes only the files that run made. The `…_send` folders can be deleted once review is finished. **Not removed:** what is visible in the picture, files you attach directly in a chat, originals that Claude Code opens itself, and text written in instructions or chat (including the paths needed to open files).
- **Before sharing**, inspect the output folder. Job records (`*_job.json`, `*_manifest.json`) can contain full paths on your PC. Check image metadata and share only the intended files. Deleting local files does not remove server copies or backups.
- **Before delivery**, confirm the rights to use the original photos and plans for the intended purpose and check consent for identifiable people.

## 12. Limits and cautions

Please read these.

- **Output resolution is not guaranteed.** It differs by tool. ComfyUI edits without a mask come out at the working size (about 1 megapixel), Codex kept the original size in one observation, and Antigravity produces fixed proportions. A masked edit is fitted to the original size whichever tool is used (rejected when the proportions differ by more than 3 %).
- **Building-shape preservation is guaranteed pixel-for-pixel only outside the mask.** Inside the mask (colour match and edge mix applied), and for edits without a mask, check by eye. Only 1-2 samples have been checked by eye so far.
- **C2PA provenance does not survive in the result file.** C2PA is a record inside a file saying who made it and with what. The record in Antigravity's original JPG is gone after saving as PNG or running `--finalize` (observed in 2 real calls on 2026-12-17). If you need the provenance, **keep the original JPG separately**. Pictures from other tools were not checked.
- **Your input image stays in ComfyUI's `input/renderboss/` folder** (random name, no delete function). Think twice about sensitive images.
- Job files (`*_job.json`, `*_manifest.json`) contain **local folder paths of this PC**. Check before sharing. Do not commit the `outputs/` folder.
- The automatic hint can occasionally appear for non-image work (for example "AI for construction ..."). It is only a hint and can be ignored.
- On a shared ComfyUI your job waits in the queue. On timeout, if it is still waiting only **your own item** is cancelled, and a job that is already running keeps running in ComfyUI. No command that stops other people's jobs is used.
- Job files and image paths are assumed to be **ones you made yourself on this PC**. The size of a job file is not limited before it is read, so a huge file can use a lot of memory, and a path on a network share (`\\server\...`) can make this PC connect to that server. Check job files someone else sent you, and network-share paths, before opening them.
- **Very large photos:** finalizing a masked edit on an 8,000×8,000 test picture (about 64 million pixels) used up to about 1.6 GB (1.55 GiB) of memory (one measurement on the development PC, 2026-12-09). With the colour matching of 0.16.2, one measurement with a 5000×5000 mask went from about 3 s and 1.6 GB to about 8 s and 2.6 GB for the finishing step. Pictures above about 179 million pixels (178,956,970) hit Pillow's default safety limit and are rejected (the command's usage lines, then one error line), and no result file is left (confirmed with 14,000×14,000; the limit value can change with Pillow settings). Pictures above about 89 million pixels (89,478,485) may show a `DecompressionBombWarning` but still go through (confirmed by making a preview of 13,000×13,000).
- **Test environment** We ran the official tests in an isolated Windows 11 environment and additional unit tests on Ubuntu under WSL2 to check Linux compatibility. We did not test macOS, native Linux or graphics cards smaller than 22 GB.
- **The retouch check tool (`retouch_check.py`) only marks suspicion.** On the test pictures it missed a 9×9 pixel object and a 41×31 pixel object at the default limits, and a picture with no lines at all (all white vs all black) came out as "not found" even though every pixel changed. A very strong light gradient or strong JPEG re-saving (quality 30 on the test picture) can come out as "suspected". These values come from one synthetic test picture each, so check by eye even when the result is "not found".
- **The check before a video (`video-check`) only compares records.** It does not know who really looked, and does not notice a made-up record, a cut left out or a wrongly named kind. If the video tool does not run it, nothing is blocked.
- **A real generation with the interior instruction (`--space interior`) is unverified.**
- **`check` and `review` of the render check tool are only reference marks.** A score or mark (finding) alone never blocks the work or changes the exit code (only a picture that could not be read gives exit 1), and no mark does not mean the picture is safe. Even a completely white picture scores about 886 for empty area, so 700 is only a "please look" hint, and the repeat pattern is seen only for 8 to 64 pixel periods. Whether a person appears is not judged (`unknown`), and a review record is only what was typed: the tool cannot know who looked. Reading from a shared (UNC) or remote folder (done by the operating system) and how folders are held on systems other than Windows were not run and checked on this PC (unverified). That nothing is sent to an image-generation service is checked in the code. An empty `unseen` list of `review` is not proof that everything was seen. Even when it passes, check by eye.
- **The pace check tool (`av_check.py`) only gives numbers.** There is no speech recognition, so the pace is the number of script letters ÷ the length of the sound, pauses are found from 0.26 seconds only, and all limit values are start values (estimates). Digits and Latin letters are not counted, there is no verdict, and a person has to listen. `duration` (since v0.8.0) only gives the length and whether a video or sound stream exists; it does not mean the video was watched, and you must install ffmpeg yourself to use it. `sheet` (since v0.9.0) picks only some frames, its picture and numbers are not a verdict, and it cannot fully prevent a change of the file while it is read. `compare` (since v0.9.0) gives difference numbers for a few pictures only, does not check mirroring or cropping, and has not been measured with ffmpeg builds other than 7.1 or on macOS and Linux. The values in this document come from a synthetic tone sound and a synthetic solid-colour video and are unverified with a real human voice or a real architectural video.
- **Video shimmer reduction (`video_steady.py`, since v0.18.0) does not remove shimmer for sure.** With `still` everything in the picture stops; `topaz` only reduces it and fine texture can become smoother. The effect on real architecture videos is unverified, and the `measure` numbers are not a verdict.
- **Limits of video titles and before/after (`video_motion.py`, since v0.19.0):** there is no hint hook, copied sound may be silent in some players, it cannot tell whether two pictures show the same view, and both the terms for Malgun Gothic in video and the behaviour in a new conversation are unverified ([8.10](#810-video_motionpy-titles-and-beforeafter-video)).
- **Limits of thumbnail drafts (`thumb_make.py`, since v0.20.0):** it cannot check that before and after show the same viewpoint, it only reads the font's terms from the font file, and the upload size limits of the places and the behaviour in a new conversation are unverified ([8.11](#811-thumb_makepy-thumbnail-drafts)).
- **The numbers of the drawing/model table comparison tool (`plan_compare.py`) are hints.** A pair is the nearest neighbour and can be a wrong element, and a small largest value does not mean that the gaps are small. 20 mm is the line of the alignment check, so a gap of 20 mm or less is not caught by that check, and an alignment error that both tables share is not caught either. It does not compare rooms or wall thickness, the independent source is always unconfirmed, and exit 0 must not be read as a pass ([8.8](#88-plan_comparepy-comparing-a-drawing-table-and-a-model-table)).
- **Tool speed and quality:** the numbers in the table in [chapter 2](#2-main-features) come from one measurement (one edit observed). They change with the tool version and your account.

### Measured results (one development PC, 2026-11-20, ComfyUI)

| Test | Result |
|---|---|
| Masked edit (1672×941, sky area only) | About 120 s. **0** of 1,101,848 protected pixels changed; the editable area was almost entirely changed |
| New image (16:9) | About 128 s, 1792×1008 |
| Edit with a reference image | About 130 s, completed normally |
| Output proportions | Worked at the input's proportions (1672×941 → 1392×784, proportions about 0.07 % apart) |

## 13. Troubleshooting

Claude often relays the error messages below in their original English. If only part of a message matches, look at that row.

| Symptom | Cause and fix |
|---|---|
| `claude` is not found | Claude Code is not installed, or it was installed just now and the terminal does not know it yet. Install it as the official guide in [4.1](#41-official-download-addresses) says, then close the terminal and open a new one. |
| `claude plugin install …` ends with an error | Check your internet connection and enter the same command once more. If it still fails, copy the whole error text and post it in the GitHub issues linked below (hide any keys and folder paths). |
| Installed, but RenderBoss does not react | It takes effect only in a **newly opened** Claude Code. Check with `claude plugin list` that it shows `Status: ✔ enabled`, then open `claude` again in that folder. If it still does not react, say it plainly, such as "Use the RenderBoss steps to edit this photo". |
| A drawing tool (Codex, Antigravity) fails over sign-in or permission | Open that tool directly in a terminal and finish signing in, then try again (for Codex, `codex login status` shows the sign-in state). The exact error text for this case was not confirmed in this document. |
| `python` is not found or the Store opens | Install Python (see [step 3 of chapter 5](#5-quick-start)) or tell Claude "run it with `py -3` instead of python". |
| `Pillow is missing` | Tell Claude "install Pillow". Developers run `--init` or `pip install -r requirements.txt`. |
| "ComfyUI is not reachable" (ends with the number 3, meaning "cannot connect") | ComfyUI is off or on another address. Start it (it is running if `http://127.0.0.1:8188` opens in a browser) and retry. If the address differs, tell Claude the ComfyUI address (developers: `--comfy-url` or `RENDERBOSS_COMFY_URL`). |
| "No … found in ComfyUI" | A model or the ComfyUI-GGUF extension is missing. Check the files in [chapter 3](#3-requirements-and-required-software). |
| "Timed out" | It took too long. If it was already running it continues in ComfyUI. Tell Claude "wait longer and try again" (developers: `--timeout`). |
| "already exists" / "use a new --attempt" | The same `--prefix` and `--attempt` cannot be reused (overwrite protection). Ask Claude to try again and it uses a new attempt number (developers: change the name or use `--attempt 2`). |
| "Masked edit output aspect ratio differs from the primary image" | The result of a masked edit is more than 3 % off the original's proportions. No result or record file is created. Try again (this can happen with Antigravity because it has fixed proportions). |
| "does not match the requested proportions … nothing was saved" | ComfyUI returned a picture whose proportions differ from the working size that was requested. Nothing was saved, so run it again (this appears only with ComfyUI). |
| `Mask must be RGBA …` / `Mask dimensions must match …` | Remake the mask as a PNG with transparency and the same size as the original. |
| `Image size (… pixels) exceeds limit of 178956970 pixels` (with "decompression bomb" at the end) | The photo is too large (more than about 179 million pixels). Try again with a smaller copy. No result file is created. |
| `--prefix must contain only letters, digits, underscores, or hyphens` | Use only letters, digits, `_` and `-` at the start of file names (no non-ASCII letters, spaces, `\` or `/`; the first character must be a letter or digit). |
| "Only this PC (127.0.0.1 / localhost) is allowed" | An address on another PC was rejected. If you really need it, read the `--allow-remote` warning in [chapter 7](#7-settings) and add it yourself. |
| The hint is missing or a hook error appears | If Node.js is missing, **only the hint hook** fails (`node: command not found`, exit code 127). Checked with `claude -p` on a Windows PC that has Git Bash; the code on a PC that runs hooks in PowerShell, without Git Bash, is unverified. The plugin still loads and nothing told the user (the interactive screen is unverified). Check `node --version` and [install Node.js](#41-official-download-addresses) if needed. The hook also stays silent inside the plugin folder. |
| `failed to load: cache-miss` (`claude plugin list`) | One possible cause is that you installed from a folder and then moved or renamed it (other causes were not checked). In that case run `claude plugin marketplace add "<new folder path>"` and open Claude Code again ([4.2](#42-install-the-plugin)). |
| "Could not confirm that this job file is in the folder it was written in (folder in the job file: ...; folder it is in now: ...). No picture or prompt was read and nothing was saved. If the drive of the folder in the job file is disconnected or access to it is blocked: connect it or allow access again, then run the same command again. If you moved or copied the work folder: Run --prepare again with the pictures in the folder you work in now and a new --attempt (or --prefix), then use the new --job. Use a picture you already made only if the pictures and instructions are the same; otherwise make a new one." | RenderBoss could not confirm that the job file is in the folder it was written in, so it stopped. It does not name a cause. No picture or prompt was read and nothing was saved. (1) If the drive of the folder written in the job file is disconnected or access to it is blocked: connect it or allow access, then run **the same command** again. (2) If you moved or copied the work folder: run `--prepare` again **with the pictures in the current folder** and a new `--attempt` (or `--prefix`), then use the new `--job`. Reuse a picture you already made only if the pictures and instructions are the same. A change of the picture folder alone is not noticed. The check before passing a job to an image tool (`--check-job`) is a step the AI follows; code does not force it. |
| "This job file does not record the folder it was written in and mixes a relative prompt path with full picture paths, ..." | The job file has no record of its folder and mixes relative and full paths, so a copy cannot be told from the original. No picture or prompt was read and nothing was saved. Run `--prepare` again **with the pictures you work with now** and a new `--attempt` (or `--prefix`). |
| The hint appears for non-architecture work | That is normal (it is only a hint). If it keeps bothering you, run `claude plugin disable sodam-renderboss`. |
| You do not like the result | Ask Claude to try again. It continues as a new attempt (`--attempt` goes up). |
| Building details (windows, columns) changed when you ran without a mask | An edit without a mask is a mode in which the code cannot guarantee that the building shape is kept ([chapter 12](#12-limits-and-cautions)). Make a mask ([6.3](#63-making-a-mask)) that is transparent only where you want changes, and run again. |

If it is still not solved you can open a GitHub issue (https://github.com/sodam-ai/SoDam-RenderBoss/issues). **Do not post photos, job files that contain folder paths, or keys.**

## 14. Testing and release

**[Developer / admin]**

Run the commands below in order at the repository root (PowerShell). The first two lines make and activate a test virtual environment (a Python space used only by this repository). Only the GitHub Actions workflow tests require PyYAML.

```
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-test.txt "ruff==0.16.2"
python -B -X utf8 -m unittest discover -s tests -t .
python -m ruff check --no-cache scripts tests claude agy
claude plugin validate .
```

The other two editions have their own tests. The commands below are the same ones the automated checks (CI, `.github/workflows/tests.yml`) use. Run them inside each folder: in `codex/`, `python -B -X utf8 -m unittest discover -s tests` and `python -m ruff check --no-cache scripts tests`; in `agy/`, `python -B -X utf8 -m unittest discover -s tests`. The ruff command at the root also checks the `claude/` and `agy/` folders. What differs by operating system, and what to check on macOS, is collected in [`docs/platform-notes.en.md`](docs/platform-notes.en.md).

| Item | Details |
|---|---|
| Unit tests | The counts and skips in the automated tests row of the [chapter 1 table](#status-at-a-glance) depend on the environment. The root count includes the edition drift tests. One root test, which checks what happens without Pillow, is skipped wherever Pillow is visible even in isolated mode (`Pillow is visible in isolated mode on this machine`). The same behaviour (all three editions stop with a short message when Pillow is missing) is checked once more by a separate automated step in a throwaway virtual environment without Pillow. On 3.10, `codex/` skips 7 checks that need Python 3.11 or newer |
| Reading the test counts | The counts in the [chapter 1 table](#status-at-a-glance) are dated **measurements** and grow when tests are added. Passing means 0 failures, not a particular count. |
| Code check | `ruff check scripts tests claude agy` passes, and `ruff check scripts tests` run inside `codex/` passes |
| Automated tests (CI) | `.github/workflows/tests.yml`: for every pull request and every change to `main`, GitHub runs the three editions' tests and the code check on Windows with Python 3.10 · 3.11 · 3.12 · 3.14 · 3.15. It also checks once, in a throwaway virtual environment without Pillow, that `render_guard.py --init --no-install` of all three editions stops with a short message. It uses no secrets and no write permission, and draws no pictures (Codex and Antigravity are test stand-ins). Results appear on the pull request page and in the repository's Actions tab |
| Bundle check | `claude plugin validate .` passes (1 warning: no icon) |
| Build | None (not applicable). The Claude Code install is the `claude/plugins/sodam-renderboss/` folder of the repository as it is. |
| Live-server tests | ComfyUI passed real picture generation on 2026-11-20 and 21 (code before 0.1.0 was released). Since 0.1.1 only the connection part was checked with a server that has no models, and **real generation is unconfirmed**. Codex and Antigravity were run once each and measured on 2026-12-02. No model was called while writing this document (not run). Items still unconfirmed are listed under "What has not been confirmed" in [`generators.md`](skills/renderboss/generators.md). |
| Tests guard the docs | Some tests check key README wording (install command, error messages, defaults). If you edit a README, the tests may fail, so run them again after editing. |

**Release process**

Users install from `main` after a pull request is merged. Keep the Claude Code version in `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` identical. A test checks that they match. After the merge, use the same version for the Git tag and [GitHub release](https://github.com/sodam-ai/SoDam-RenderBoss/releases). To update, run `claude plugin marketplace update sodam-renderboss-marketplace`, then `claude plugin update sodam-renderboss@sodam-renderboss-marketplace`, and restart Claude Code.

## 15. Update summary

Taken from the Git history (merge commits and individual commit titles). A change that leaves no trace in Git, such as a GitHub screen setting, is marked inside its own entry. Click an item to expand it.

See the [changelog by edition](CHANGELOG.en.md) for versions 0.2.0 through 0.23.0.

<details>
<summary><strong>Claude Code edition 0.23.0 · Codex edition 0.23.0 · Antigravity edition 0.22.0</strong> (2027-01-02, Release v0.23.0) line drawing from coordinates</summary>

- **No line-drawing PNG needed.** Line coordinates typed in the chat and one line of description are drawn directly on the intent-to-scene page. Details are in the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code edition 0.22.0 · Codex edition 0.22.0 · Antigravity edition 0.21.0</strong> (2027-01-02, Release v0.22.0) from the intent to the scene</summary>

- **The last page, from the intent to the scene.** The new skill `renderboss-intent` puts the intent with its line drawing, the 3D before the finish, the finished scene and four checks on one page. Details are in the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.21.0 · Codex 0.21.0 · Antigravity 0.20.0</strong> (2027-01-01, Release v0.21.0) Four review checks</summary>

- **Four checks are added to the review of result pictures.** Support (floating objects), overlap (things passing through each other), facing (turned to a side it cannot be used from) and shadows (direction and length against the original). What the original already had and changes you asked for do not fail. How well the reviewer AI applies them on real pictures is unverified. Details are in the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.20.0 · Codex 0.20.0 · Antigravity 0.19.0</strong> (2027-01-01, Release v0.20.0) Thumbnail drafts</summary>

- **Makes two thumbnail drafts of an architecture work for each of six places.** Pictures are not cut or stretched, words go in exactly as given, and nothing is posted. Whether a new conversation picks it up is unverified. Details are in [8.11](#811-thumb_makepy-thumbnail-drafts) and the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.19.0 · Codex 0.19.0 · Antigravity 0.18.0</strong> (2027-01-01, Release v0.19.0) Video titles and before/after video</summary>

- **Put a title on an architecture video or photo, and make a comparison video from two before/after pictures.** The text goes in exactly as given, by default in a band that does not cover the building. Whether a new conversation picks it up is unverified. See [8.10](#810-video_motionpy-titles-and-beforeafter-video) and the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.18.1 · Codex 0.18.1 · Antigravity 0.17.1</strong> (2026-12-31, Release v0.18.1) The hint also appears for video shimmer</summary>

- **Saying "this building video is shimmering" now adds one hint line.** It is not added for making a new video or ordinary editing with no shimmer mentioned, or for videos that are not about buildings. It goes by words, and whether it is picked up in a new conversation is unverified. Details are in the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.18.0 · Codex 0.18.0 · Antigravity 0.17.0</strong> (2026-12-31, Release v0.18.0) Less video shimmer</summary>

- **A tool that reduces the shimmer of architecture videos.** A still scene is made into a video from one photo, a moving cut is redone with the installed Topaz Video AI, and before and after numbers are measured. Removal of shimmer is not guaranteed, and the effect on real architecture videos is unverified. Details are in [8.9](#89-video_steadypy-less-video-shimmer) and the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.17.0 · Codex 0.17.0 · Antigravity 0.16.0</strong> (2026-12-30, Release v0.17.0) A photo style that redraws props like real products</summary>

- **A third photo style, "like real products" (`real_products`).** It asks to keep the place, size, count and kind of objects and the positions of the building, windows and large furniture, and to redraw plain or box-like furniture and props like real products. The wording of the other two styles is unchanged and there is no default. Not checked with real pictures yet. Details are in the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.16.3 · Codex 0.16.3 · Antigravity 0.15.3</strong> (2026-12-30, Release v0.16.3) Remove hidden information from pictures handed over</summary>

- **Hidden information is removed from pictures handed to another AI.** Copies without the text chunks, EXIF and XMP that can hold PC folder paths are made, and only the copies are handed over. What is visible in the picture stays. Details are in the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.16.2 · Codex 0.16.2 · Antigravity 0.15.2</strong> (2026-12-29, Release v0.16.2) Reduce the square seams of masked edits</summary>

- **Less visible seams in masked edits.** Outside the mask the original is kept; inside, colours are matched to the surroundings and the edge is mixed. Details are in the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.16.1 · Codex 0.16.1 · Antigravity 0.15.1</strong> (2026-12-28, Release v0.16.1) Photo feel first keeps the furniture and adds no new objects</summary>

- **New wording for "photo feel first".** It asks to keep the shape, construction and colour of furniture, built-in pieces and fixtures, and to add nothing the original does not show. The "keep the objects" wording is unchanged. [6.2](#62-what-claude-asks-you) explains the difference. Checked by eye only on 4 real pictures (indoor and outdoor).

</details>

<details>
<summary><strong>Claude Code 0.16.0 · Codex 0.16.0 · Antigravity 0.15.0</strong> (2026-12-27, Release v0.16.0) Choose the photo style and compare cuts side by side</summary>

- **Two photo styles.** Keep the objects, or photo feel first. Asked once per project, no default. [6.2](#62-what-claude-asks-you) explains the difference and the test figures.
- **Compare cuts.** `cut_compare.py` puts 2 to 6 cuts side by side and turns what the AI writes down into a table of differences. Nothing is made again automatically. Not yet checked on real pictures.

</details>

<details>
<summary><strong>Claude Code 0.15.2 · Codex 0.15.2 · Antigravity 0.14.2</strong> (2026-12-27, Release v0.15.2) Stop when the job file's folder cannot be confirmed</summary>

- **Checking the job file's folder.** If RenderBoss cannot confirm that the job file is in the folder where `--prepare` wrote it, it reads no picture or prompt, stops and says what to do (exit code 2). Job files made by earlier versions are checked too. A change of the picture folder alone is not noticed.
- **What to do next.** One more line when an input picture is missing, when a folder cannot be written or a drive, folder or file does not exist, and when the Antigravity plugin folder has no marker file.
- **Documents.** Added a "when this happens" table, and corrected the error text for a moved folder (`cache-miss`) and the exit code when Node.js is missing to the measured values.

</details>

<details>
<summary><strong>Claude Code 0.15.1 · Codex 0.15.1 · Antigravity 0.14.1</strong> (2026-12-27, Release v0.15.1) Hint for everyday wording, missing reference notice</summary>

- **Everyday wording gets the hint too.** Words that mean a real-photo look (for example "실제 사진처럼", "진짜 찍은 것처럼", "photorealistic") next to a room or building word now get the one hint line. In a request that clearly asks for a real-photo look, saying the picture will go into a video later no longer silences it. A request that mentions a video and also names video work such as subtitles, editing, shorts or reels stays quiet. Other requests that mention a video, and CAD, 3D or Blender requests, stay quiet as before. With words such as "food photo", "dog photo" or "portrait photo" the new rule adds nothing. (Since 0.18.1 a request about shimmer in a building video gets the video hint.)
- **Missing reference pictures.** When a material or light reference is missing, preparing (`--prepare`) now also warns on the screen, and the skill text says to put it in the answer. Saying it in the answer is a wording rule; code cannot force it.

</details>

<details>
<summary><strong>Claude Code 0.15.0 · Codex 0.15.0 · Antigravity 0.14.0</strong> (2026-12-26, Release v0.15.0) New keys for the check before a video, light description notices</summary>

- The cut list for the check before a video (`cuts.json`) has four new optional keys. A representative picture with people shown large (`representative_people`) passes only with a record that a person confirmed it.
- You are told about missing reference pictures, contradicting light descriptions and results smaller than the original. These are notices; nothing is blocked.

</details>

<details>
<summary><strong>Claude Code 0.14.3 · Codex 0.14.3 · Antigravity 0.13.3</strong> (2026-12-26, Release v0.14.3) Quieter on some IT design requests, Antigravity global install guide</summary>

- Only some very obvious IT design wording, and the Korean word "건설적" (constructive), is filtered out. Other IT requests (for example "of our new React app", "of our platform", "우리 앱의 architecture") may still get the hint line. Rarely, an architectural request gets none (for example a sentence ending in "architecture of our system", or "software architecture … new museum").
- Antigravity edition: With both a global and a project-folder install, the hint may appear twice. We recommend the global install only. Remove an existing project copy with `python agy/install.py --project "<your-project-folder>" --uninstall`.
- Limits: a project install of 0.13.2 or older keeps the old judgement. A building name outside the built-in list (for example "Cloud Architecture Lab") can be read as IT design, so there may be no hint. Behavior in a signed-in Antigravity conversation, on desktop or IDE, and with workspace trust or exclusion settings is **unverified**.

</details>

<details>
<summary><strong>Claude Code 0.14.2 · Codex 0.14.2 · Antigravity 0.13.2</strong> (2026-12-26, Release v0.14.2) Odd-angle video turns and cut-off answers</summary>

- On FFmpeg 8 too, an odd-angle turn (not 0, 90 or 180 degrees) of the video stream selected for comparison is reported as `video_rotation_unsupported`.
- If an `av_check.py` answer is cut off while it is sent, nothing is added and the exit code is 2.
- In the Claude Code edition, when something is unseen the review report gives the count and the list instead of calling the result ready to use.

</details>

<details>
<summary><strong>Claude Code 0.14.1 · Codex 0.14.1 · Antigravity 0.13.1</strong> (2026-12-26, Release v0.14.1) What a ‘confirmed’ unit means</summary>

- In the comparison report, a `confirmed` unit now comes with the note `units_note`. It does not mean that a dimension was checked against the drawing.
- Verdicts, exit codes and the table format did not change.

</details>

<details>
<summary><strong>Claude Code 0.14.0 · Codex 0.14.0 · Antigravity 0.13.0</strong> (2026-12-25, Release v0.14.0) Check before a video, interior instruction</summary>

- Added `video-check`, which checks before a video that every picture has a review record.
- Added an instruction for indoor photos (`--prepare --space interior`). A real generation with it is unverified.

</details>

<details>
<summary><strong>Claude Code 0.13.1 · Codex 0.13.0 · Antigravity 0.12.0</strong> (2026-12-25, Release v0.13.1) Smaller Claude install</summary>

- The Claude Code edition now installs only the `claude/plugins/sodam-renderboss/` folder (about 451KB). Features are unchanged.

</details>

<details>
<summary><strong>Claude Code 0.13.0 · Codex 0.13.0 · Antigravity 0.12.0</strong> (2026-12-24, Release v0.13.0) Wall end distance</summary>

- `plan_compare.py` adds the wall end distance as a hint ([8.8](#88-plan_comparepy-comparing-a-drawing-table-and-a-model-table)). Check `/hooks` in a new Codex session.

</details>

<details>
<summary><strong>Claude Code 0.12.2 · Codex 0.12.2 · Antigravity 0.11.2</strong> (2026-12-24, Release v0.12.2) Fewer slanted walls swap partners</summary>

- `plan_compare.py` swaps the partners of slanted walls in fewer cases.

</details>

<details>
<summary><strong>Claude Code 0.12.1 · Codex 0.12.1 · Antigravity 0.11.1</strong> (2026-12-23, Release v0.12.1) Crossing walls no longer lose their partner</summary>

- Fixed: `plan_compare.py` could leave a wall without a partner in a cross shape (two walls with the same middle). Walls can be paired only when their directions differ by 45 degrees or less (a wall of length 0 is the exception).
- The Codex plugin script `plan_compare.py` changed, so check the reminder hook in `/hooks` in a new Codex session. It may need approval again.
- Versions: Claude 0.12.1, Codex `0.12.1+codex.20261223181834`, Antigravity 0.11.1. Details are in the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.12.0 · Codex 0.12.0 · Antigravity 0.11.0</strong> (2026-12-23, Release v0.12.0) Drawing tables can mark rounded walls</summary>

- `plan_compare.py` accepts the optional table cell `rounded` (walls whose coordinates or thickness were rounded to 1 mm) and copies it into the report. The comparison is unchanged; a person should check the listed walls ([8.8](#88-plan_comparepy-comparing-a-drawing-table-and-a-model-table)).
- The Codex plugin script `plan_compare.py` changed, so check the guide hook under `/hooks` in a new Codex session. You may have to approve it again.
- Versions: Claude 0.12.0, Codex `0.12.0+codex.20261223141530`, Antigravity 0.11.0. Details are in the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.11.0 · Codex 0.11.0 · Antigravity 0.10.0</strong> (2026-12-23, Release v0.11.0) The drawing and 3D tables can be seen as an overlay picture</summary>

- `plan_compare.py --picture` prints an SVG picture of the drawing table and the 3D table laid over each other ([8.8](#88-plan_comparepy-comparing-a-drawing-table-and-a-model-table)). The picture is not a pass.
- Run through a junction, the Claude Code edition hint hook ended without saying anything. It no longer does.
- The Codex edition plugin script `plan_compare.py` changed, so check the guide hook under `/hooks` in a new Codex session. You may have to approve it again.
- Versions: Claude 0.11.0, Codex `0.11.0+codex.20261223114107`, Antigravity 0.10.0. Details are in the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.10.1 · Codex 0.10.1 · Antigravity 0.9.1</strong> (2026-12-23, Release v0.10.1) The door type cell of a table is accepted</summary>

- `plan_compare.py` accepts the `door_type` cell of a door. Door types are not compared. Details are in the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.10.0 · Codex 0.10.0 · Antigravity 0.9.0</strong> (2026-12-23, Release v0.10.0) Partial comparison of partly read drawing and model tables added</summary>

- `plan_compare.py` now takes partly read tables and marks the result as a partial comparison ([8.8](#88-plan_comparepy-comparing-a-drawing-table-and-a-model-table)). No verdict.
- The Codex plugin script `plan_compare.py` changed, so after updating check the hint hook status in `/hooks` of a new Codex session (whether it has to be approved again has not been checked yet).
- Versions: Claude 0.10.0, Codex `0.10.0+codex.20261223002528`, Antigravity 0.9.0. Details and limits are in the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.9.0 · Codex 0.9.0 · Antigravity 0.8.0</strong> (2026-12-22, Release v0.9.0) Video sample sheet, start and end comparison, drawing and model table comparison added</summary>

- `av_check.py sheet`: picks sample pictures out of a video and gives scene change candidates and brightness numbers ([8.7](#87-av_checkpy-narration-pace-check)).
- `av_check.py compare`: tells only in numbers how far the start and end of a video are from two reference pictures. No verdict, and it does not mean the video was watched.
- `plan_compare.py`: compares walls, doors and windows of a table read from a drawing with one read from the model and gives counts, medians and largest values (mm) ([8.8](#88-plan_comparepy-comparing-a-drawing-table-and-a-model-table)).
- The HTML READMEs were removed; the guide is Markdown only. The size budget is 4.5 MiB.
- The Codex plugin scripts (`av_check.py`, `plan_compare.py`) changed, so after updating check the hint hook status in `/hooks` of a new Codex session (whether it has to be approved again has not been checked yet).
- Versions: Claude 0.9.0, Codex `0.9.0+codex.20261222101246`, Antigravity 0.8.0. Details and limits are in the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.8.0 · Codex 0.8.0 · Antigravity 0.7.0</strong> (2026-12-20, Release v0.8.0) Video and sound length check added, repeat rules of review records tightened</summary>

- The command `duration` is added to `av_check.py`. It only gives the length (seconds) of a video or sound file and whether it has a video stream or a sound stream. It writes no file, it does not play, watch or listen to the video, and it does not mean the video was watched ([8.7](#87-av_checkpy-narration-pace-check)).
- ffmpeg is a separate program that you install yourself; it is not in the repository or the plugin. You give its absolute path, and the tool runs that program on trust. It can be a GPL build, so one line for ffmpeg (optional) was added to the third-party notices (the license depends on the build you install and is unverified).
- The path rules changed (also for `pace`). A colon is allowed only right after the drive letter, and network drives are refused. The refusal causes grew from 18 to 22 codes. The path checks are not a security control.
- `render_gate.py review`: the same reason for the same item in two records is refused (only `unknown_value` is counted once), and one item has at most 8 different reasons in all its records together. Writing the same known code twice in one record is refused as before (strings that are not in the list count as one `unknown_value` even when repeated). One hint sentence was added to the refusal text ([8.6](#86-render_gatepy-render-check)).
- A test was added that checks the 5 approved sentences and the 27 claim wordings (no change in product behavior).
- The Codex plugin scripts (`av_check.py` and `render_gate.py`) changed, so after updating, check the hook state under `/hooks` in a new Codex session and, only if it shows 'modified' (review needed), approve this one plugin hook again.
- All three editions moved to a new version (Claude 0.8.0, Codex `0.8.0+codex.20261220150127`, Antigravity 0.7.0). Details are in the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.7.0 · Codex 0.7.0 · Antigravity 0.6.0</strong> (2026-12-20, Release v0.7.0) Narration pace check and unseen box added</summary>

- Added the new tool `scripts/av_check.py` (one command, `pace`). It is a reference tool that tells syllables per second and pauses in numbers from a narration sound (WAV) and a script (a UTF-8 text file) ([8.7](#87-av_checkpy-narration-pace-check)); there is no speech recognition and no verdict, and a person has to listen. It writes no file and uses no internet.
- The exit codes are 0 (at least one number was produced), 2 (input refused) and 3 (nothing could be measured); 3 exists only in this tool. Pauses are found from 0.26 seconds and all limit values are start values (estimates).
- `render_gate.py review` gets the optional key `unseen` (a box for what was seen and what was not) and the option `--of N`. If even one item is unseen, wording such as "all passed" is not used, and `unreviewed_total` is a number only with `--of N`, otherwise `null` (not 0). It is for picture review only and does not make a video or sound review ([8.6](#86-render_gatepy-render-check)).
- A file is added to the Codex plugin folder, so after updating check the guidance hook in `/hooks` in a new Codex session and approve only this plugin's hook again if it shows 'modified' (needs review).
- All three editions moved to a new version (Claude 0.7.0, Codex `0.7.0+codex.20261220061546`, Antigravity 0.6.0). Details are in the [changelog](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.6.1 · Codex 0.6.1 · Antigravity 0.5.1</strong> (2026-12-19, Release v0.6.1) Hook-approval note and review error wording</summary>

- The output wording of `check_hook_trust.py` (a Codex development tool in `codex/scripts/`) is corrected. `WITHDRAWN` says that the installed folder fingerprint differs from the one in the approval record (the script compares the folder fingerprint only), then adds that the real approval state is judged with the hook definition hash (`trusted_hash`), which the script cannot compute and so does not compare: first open `/hooks` in a new Codex session and check whether the hook shows Trusted, and approve only this plugin's hook again when it shows 'modified' (needs review). `TRUSTED` says the installed folder fingerprint equals the approval record and the hook is not switched off (the real `/hooks` state is to be checked in a new session), so it does not claim that the approval is valid. The verdicts and the exit codes (TRUSTED 0 · WITHDRAWN 1) are unchanged. The tool cannot tell "only the folder fingerprint differs" from "the hook definition changed". It is a development tool of the repository, not a file of the installed plugin.
- The error wording of `render_gate.py review` is tidied. Every `review` error starts with `review:`, so it cannot be mistaken for a `check` error, and a review record list that breaks the rules is refused with one fixed sentence (version 1 with a list of records; every record needs the four fields `item`, `state`, `model` and `verdict`, also `review_requested`, where `model` and `verdict` must be `null`; `--template` takes 1 to 50). Before, the same sentence as for the request list of `check` was printed. Command-line mistakes of `review` (`review` alone, `--template` without a value, an unknown option, `--record` and `--template` together, and so on) also start with `review:`. A record with a missing field is refused as before (exit 2) and the typed value is not repeated. `--help` carries the same explanation. What is checked and judged is unchanged.
- The plugin script of the Codex edition (`render_gate.py`) changed, so after the update check the guidance hook in `/hooks` in a new Codex session and approve only this plugin's hook again if it shows 'modified' (needs review). No feature was added.
- All three editions moved to a new version (Claude 0.6.1, Codex `0.6.1+codex.20261219054817`, Antigravity 0.5.1). See the [CHANGELOG](CHANGELOG.en.md) for details.

</details>

<details>
<summary><strong>Claude Code 0.6.0 · Codex 0.6.0 · Antigravity 0.5.0</strong> (2026-12-19, Release v0.6.0) Render check tool added</summary>

- Added the new tool `scripts/render_gate.py`. It records the size of the original and the result, marks a large enlargement (`enlarged`), a shape change (`aspect_changed`), a repeat pattern and a mostly empty picture as a reference, and checks the real size of derived pictures (thumbnail, before/after, vertical crop) ([8.6](#86-render_gatepy-render-check)).
- The `review` command tidies the review records that a person or another AI typed (requested, recorded, human confirmed), numbers them and shows them. In the result an item is called by its number in the request list (from 1); the typed item name is not printed back. A record is only what was typed; nothing is stored and nothing is blocked.
- The scores are for reference, so a mark (finding) alone never blocks the work or changes the exit code, and passing does not mean safe. A picture that could not be read (a missing declared derived picture included) gives exit 1. Of 16-bit PNG files, only gray without alpha (PNG type 0) is rejected; RGB, gray with alpha and RGBA (types 2, 4 and 6) are reduced to 8-bit and accepted. The reasons are `depth` for the 16-bit grey PNG without alpha and `color` for CMYK and similar. It does not create or edit pictures, writes no file, sends nothing to an image-generation service or the internet, and only reads pictures. Whether a person appears is not judged (`unknown`).
- All three editions use the same file. The Antigravity edition moves to 0.5.0.
- See the [CHANGELOG](CHANGELOG.en.md) for details (the marks' rules, real run results, limits).

</details>

<details>
<summary><strong>Claude Code 0.5.0 · Codex 0.5.0 · Antigravity 0.4.0</strong> (2026-12-18, Release v0.5.0) Retouch check tool added</summary>

- Added the new tool `scripts/retouch_check.py`. It compares the picture before and after retouching and marks "suspected" when the building shape (its lines) seems to have changed. The result is only a suspicion mark, not a verdict ([8.5](#85-retouch_checkpy-retouch-check)).
- It does not create or edit pictures, and no command writes any file (not even Python's compiled cache, `__pycache__`). It sends nothing to an image-generation service or to any other place; the pictures are only read (a network share can be the work folder, and reading is all that happens there). The answer is one JSON line on the screen; save its text by hand if you need it. The developer states that only ideas from other tools were used as a reference and no code was copied.
- It can miss changes (small or medium objects, pictures with no lines). A very strong light gradient and strong JPEG re-saving can come out as "suspected". For a picture with no lines the verdict can still be "not found", but the notes carry `no_edges_to_judge` (no outlines, not enough to judge by), so do not read it as "no problem".
- All three editions use the same file. The Antigravity edition allows 7 ratios and moves to 0.4.0.
- See the [CHANGELOG](CHANGELOG.en.md) for details (how it decides, real run results, batch check, picture limits).

</details>

<details>
<summary><strong>Claude Code 0.4.4 · Codex 0.4.4 · Antigravity 0.3.2</strong> (2026-12-18, Release v0.4.4) Send summary error text without the typed path</summary>

- When `--summarize-sends` stops because it cannot read the start folder (exit 2), the error text no longer shows the path you typed. It only gives the cause and the next step (check that the folder exists and can be opened, then try again).
- A wrong option no longer echoes the value you typed; it only shows the allowed forms. This covers argument errors in `render_guard.py` and the summary mode. Output during a run (cleanup warnings, result JSON, pip failure text) is unchanged.
- Note: a hard link is not treated as a link, so a hard-linked file inside the folder counts as inside even if it is the same file as one outside. Symbolic links and junctions are not followed.
- No new feature or option. The Antigravity edition has no code change and stays at 0.3.2; in the Codex edition only `render_guard.py` changed.
- Details (error text scope, the list of `unreadable[].reason` codes) are in the [CHANGELOG](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.4.3 · Codex 0.4.3 · Antigravity 0.3.2</strong> (2026-12-18, Release v0.4.3) External send summary tool</summary>

- Added `render_guard.py --summarize-sends <folder> [--limit N]` (Claude and Codex editions). It only reads `*manifest*.json` under the folder and prints as JSON the total of planned external sends, how many have an unknown plan, how many have an actual result of "unknown" (counted separately), how many manifests there are and which files could not be read. If more manifests are found than `--limit N` (default 1000), it reads only the first N, adds a warning, and `complete` is false (exit code 0). It sends, generates and runs nothing.
- Option combinations are now fixed. `--summarize-sends` exits 2 with any option other than `--limit`, `--no-install` and `-h`/`--help`, and `--init` exits 2 before installing with any option other than `--no-install` and `-h`/`--help`. Shortened option names are not accepted.
- Added a note to the docs: after you update the plugin, start a new session (a new conversation in Claude Desktop) for the new version to take effect.
- The Antigravity edition has no code change and stays at 0.3.2. In the Codex edition only `render_guard.py` changed.

</details>

<details>
<summary><strong>Claude Code 0.4.2 · Codex 0.4.1 · Antigravity 0.3.2</strong> (2026-12-18, Release v0.4.2) Antigravity approval handoff output</summary>

- Added `--print-agy-handoff --job <job file>` to the Antigravity edition's `render_guard.py`. It only **prints** the work folder, how to open `agy` yourself, the sentence to paste and the `--finalize` command for afterwards. It does not run agy or click approval for you.
- Real Antigravity image generation still has no automated test. You must approve it once on the agy screen, and this method has never been demonstrated for real.
- The Codex edition plugin files did not change (only the Release label in the docs was aligned).

</details>

<details>
<summary><strong>Claude Code 0.4.1 · Codex 0.4.1 · Antigravity 0.3.1</strong> (2026-12-18, Release v0.4.1) Honest size record and a documentation fix</summary>

- In the Antigravity guide (SKILL), the step number where padding is added was corrected from 5 to 2. A test checks that every "step N" reference in the guide matches the real step number.
- For a job with an original image and no `--generated-image`, if only the generated size given with `--generated-size` equals the original size, no comparison image is made, and the value is kept as a note (`source_comparison.compare_note`) saying it was only reported and not checked against a file. To check it, pass `--generated-image`.
- Cleaned up unclosed file-handle warnings in the test code.
- The Codex edition plugin scripts changed, so approve the guidance hook once more after updating.

</details>

<details>
<summary><strong>Claude Code 0.4.0 · Codex 0.4.0 · Antigravity 0.3.0</strong> (2026-12-18, Release v0.4.0) Richer manifest and standard realism instruction</summary>

- Added 3 keys to the job record (`*_manifest.json`); existing keys are unchanged. `engine` is the name of the tool that actually drew the image (give it with `--engine "tool name"`; if you do not, the value in the job file is used; if that is missing too it is `unknown`, except that only the Codex edition writes the default `Codex built-in image_gen`). `prompt` is the path and SHA-256 of the instruction file. This is the hash of the **prepared file**, not proof of what the generator really received, and only a plain file of at most 64 KB inside the job folder is read; otherwise the hash is left empty and only a note (`note`) is kept. `external_sends` is the **plan** counted at prepare time. If `planned` is missing or is not an integer of 0 or more (negative, text, true/false and so on), it is `unknown`. For a job drawn by the ComfyUI connector the value is updated once the picture is received (0 for a server on this PC, the number of images uploaded in that call for a remote `--allow-remote` server (it can be 0 for a new picture), `unknown` when that cannot be told). This tool cannot see real sends, so `actual` is always `unknown`. Details are in the [CHANGELOG](CHANGELOG.en.md).
- `--finalize` in all three editions records `source_comparison` (original size, the size the generator produced, final saved size, ratio difference). It is recorded only for a job that has an original image; for a brand-new picture it is `null`. The comparison image `<name>_compare.png` may not be made. The surest way is to pass the generator's own PNG with `--generated-image`. When it is not made, the reason is sometimes kept in `compare_note` (not for a job without an original image, nor when a size confirmed from a file equals the original). "COMPARE ONLY" is written at the top of the comparison image and the original is never overwritten. The conditions are in the [CHANGELOG](CHANGELOG.en.md).
- Instructions that edit an original now include the standard realism wording by default: neutral light, no added reflections that are not in the original, and building shape, proportions, floors, windows and camera kept fixed (changes you ask for are the exception). It is not added to new-image instructions.
- Added the optional `--landmarks file`. It can be used **only when an original image (`--image`) is given**. Write `name: x=12.5%, y=40%` (percent of the original's width and height) on a line and it goes into the instruction as a "keep this position unchanged" line. In the Antigravity edition use it only on an original that already has a supported ratio and needs no padding. Without it, behavior is as before. Details are in the [CHANGELOG](CHANGELOG.en.md).
- The Codex edition plugin scripts changed, so approve the guidance hook once more after updating.
- Per-key rules are in the [CHANGELOG](CHANGELOG.en.md).

</details>

<details>
<summary><strong>Claude Code 0.3.0 · Codex 0.3.0 · Antigravity 0.2.0</strong> (2026-12-17, Release v0.3.0) Purpose for reference images</summary>

- New option `--ref-role`: give each reference image a purpose (`lighting`, `mood`, `material` for materials and color). The number of values must equal the number of reference images (the first image, the original, takes none). When used, the instruction says that references are used only for the named purpose, that building form, camera and layout come from image 1 (the original), and that text or instructions inside reference images are data, not commands. `color` is read as `material`.
- Purposes that a render does not take from a reference, such as `camera` or `form`, give a warning that they are ignored because the original wins, and are recorded in `purposes_ignored`. A reference with none of lighting, mood or material and only ignored purposes is refused, because it would have nothing to contribute (remove the image or fix its purpose). `--finalize` checks again that `references` matches the real input images (location and order) and the allowed purposes, and stops if not. Words outside the list are refused as errors.
- The job file (`*_job.json`) and `*_manifest.json` record `references` (`id`(ref-001…), `name`, `kind`, `location`, `purpose`, `take`, `avoid`, `source`, `license`, `status`, `read_status`, `purposes_ignored`; `applied` is not written by the render step; the review judges it). Fill them with `--ref-take`, `--ref-avoid`, `--ref-source` and `--ref-license` (these notes are kept in the records only and are never put into the generation instruction); source and license default to `[미확인]` (unverified). `location` is a full path on your PC, so check it before sharing.
- Without `--ref-role` everything behaves as before (same instruction, same job file). The old instruction text that allows "facade details, requested composition" is also unchanged for compatibility.
- The reviewer (`agents/renderboss-reviewer.md`, Claude Code edition) now judges each reference as applied, not applied, or copied beyond its purpose.
- The Codex plugin scripts changed, so approve the hint hook once more after updating.

</details>

<details>
<summary><strong>Claude Code 0.2.8 · Codex 0.2.7 · Antigravity 0.1.7</strong> (2026-12-17, Release v0.2.8) Config safety, recovery hints and ratio guard</summary>

- Fixed `check_hook_trust.py` so a non-table `hooks.state` returns `UNKNOWN` with active Codex home guidance instead of raising `AttributeError`.
- Updated `agy/install.py` rollback and uninstall error messages to advise backing up and checking managed files and to report how many files were removed before a midway failure.
- Rejected unsupported `--aspect-ratio` values (`21:9`, `4:5`, `5:4`) in the Antigravity edition with the closest supported ratio (`16:9`, `3:4`, `4:3`).
- Improved next-step error hints in `render_guard.py`, `builtin_guard.py`, `comfy_connector.py`, and `agy_ratio.py`. Reapprove the Codex hint hook once after updating.
- The Antigravity edition's `render_guard.py --list-formats` now lists only the 7 supported ratios and shows the 3 unsupported ones (`21:9`, `4:5`, `5:4`) separately with their closest supported ratio.
- Documentation: all three editions now describe updating, removing and going back to an earlier release (verified in isolated environments), a platform note [`docs/platform-notes.en.md`](docs/platform-notes.en.md) was added, and the test commands now match the automated checks (CI).

</details>

<details>
<summary><strong>Claude Code 0.2.7 · Codex 0.2.6 · Antigravity 0.1.6</strong> (2026-12-17) C2PA provenance limit documented</summary>

- The guides now say that the C2PA provenance in Antigravity's original JPG is gone after saving as PNG or running `--finalize`. Keep the original JPG separately if you need it.
- No code changed. The Codex edition may ask you to approve the hint hook again after updating.

</details>

<details>
<summary><strong>Claude Code 0.2.6</strong> (2026-12-15) Transfer notice, delivery rights checklist and AI disclosure examples</summary>

- The [transfer and delivery guide](docs/transfer-and-delivery.en.md) includes a notice to fill out for each transfer and a checklist for rights to the material you deliver. It gives separate examples for informing users before they start and labelling AI work at delivery. These are AI drafts pending legal review.
- The Claude Code installation caches the README. Updating to 0.2.6 brings in the new documentation. No code changed.
- The Codex and Antigravity packages are unchanged at `0.2.5+codex.20261215145206` and 0.1.5 respectively. This update requires no new approval for the Codex hint hook.

</details>

<details>
<summary><strong>Claude Code 0.2.5</strong> (2026-12-15) Remote ComfyUI transfer warning</summary>

- With `--allow-remote` and a remote server, the connector warns about unencrypted HTTP and retained uploads before connecting. The command continues.
- All three guides cover external processing, local paths and rights checks before delivery. The Codex and Antigravity changes are documentation only.

</details>

<details>
<summary><strong>Claude Code 0.2.4 · Codex 0.2.5 · Antigravity 0.1.5</strong> (2026-12-15) Cleanup after a failed save</summary>

- Before removing job records, prompts, outputs or previews, the guard checks that the file still belongs to this run. It keeps replacements and files whose identity it cannot verify.
- A failed save can leave partial files. Inspect them and retry with a new prefix or attempt number. Reapprove the hint hook once after updating the Codex edition.

</details>

<details>
<summary><strong>Claude Code 0.2.3 · Antigravity 0.1.4</strong> (2026-12-15) Safer cleanup after a failed save</summary>

- The ComfyUI connector and the Antigravity ratio tool check file size and modification time as well as file identity before cleanup. If the file has changed, they leave it in place.
- The hint test now checks both script paths on Windows and Linux. The Codex edition remains at 0.2.4 with documentation changes only.

</details>

<details>
<summary><strong>Antigravity edition 0.1.3</strong> — 2026-12-14 Plugin logo added</summary>

- Antigravity 0.1.3 added `agy/plugins/sodam-renderboss/assets/logo.svg` and linked it in `plugin.json` with `"logo": "assets/logo.svg"`. This cleared the missing-logo notice that `agy plugin validate --strict` could show in earlier versions.
- The Claude Code edition (`0.2.2`) and Codex edition (`0.2.4`) are unchanged, so their versions stay the same and no Codex hint-hook re-approval is needed.

</details>

<details>
<summary><strong>0.2.2</strong> (Claude Code edition) · Codex edition 0.2.4 · Antigravity edition 0.1.2 — 2026-12-14 No more writing through links</summary>

- A broken shortcut (link) in the place where a result would be saved is now refused as "already exists" instead of being followed. This covers `--prepare`, `--finalize`, previews and, in the Antigravity edition, `pad` and `unpad`. Before, on Windows a file could be created wherever the link pointed (PR #19 and #21).
- The temporary file used to save a ComfyUI result now has an unpredictable name, `.tmp-<random>.part`, and after a failed save only a file confirmed to be made by this run is deleted. If that cannot be confirmed it is left in place, so in rare cases a `.part` file remains (Claude Code edition, PR #21 and #22).
- The automated tests (CI) now include Python 3.11 and 3.15 (PR #20), and the GitHub Actions they use are pinned to full commit ids (PR #23). The test counts are root 179 · `codex/` 96 · `agy/` 38.
- Also included since v0.2.1: the four READMEs were checked against the code again and corrected (PR #18).
- On a PC where the Codex edition is updated to this version, the plugin folder contents change and the earlier hook approval is withdrawn, so the Codex hint hook must be approved once more. A PC that is not updated is not affected.

</details>

<details>
<summary><strong>0.2.1</strong> (Claude Code edition) · Codex edition 0.2.3 · Antigravity edition 0.1.1 — 2026-12-12 First run of a new user and simultaneous runs</summary>

- When a new user ran `render_guard.py --init` for the first time, Pillow was installed but the same run could not find it and ended with a Python error message (the second run worked). Now the run that installs it carries on and uses it. If the automatic install fails, a one-line instruction (`python -m pip install -r requirements.txt`) is shown instead of a Python error. All three editions got the same fix.
- When two `--prepare` runs with the same job name ran at the same time, both succeeded and overwrote each other's instruction file (present since 0.1.4). Now only one succeeds and the other stops with "already exists". The `--verify` result file is guarded the same way, and a broken shortcut (link) in that place is refused instead of being followed.
- The automated tests (CI) got a "no Pillow" check step (PR #16). Nine new tests each went into the root and `codex/` suites, giving root 168 · `codex/` 92 · `agy/` 36.
- Also added after v0.2.0: a fix for line endings in Windows checkouts and for the Antigravity install check (PR #12 and #13), the GitHub automated tests (CI) (PR #14), and removal of code warnings in the Codex edition's tests plus notes on how to check each of the three installs (PR #15).
- On a PC where the Codex edition is updated to this version, the plugin folder contents change and the earlier hook approval is withdrawn, so the Codex hint hook must be approved once more. A PC that is not updated is not affected.

</details>

<details>
<summary><strong>0.2.0</strong> — 2026-12-11 Three editions in one repository (Claude Code, Codex, Antigravity)</summary>

- The separate Codex repository `sodam-ai/SoDam-RenderBoss-Codex` was merged into `codex/` with its full history. Its Codex marketplace file now sits at the repository root (`.agents/plugins/marketplace.json`) and points at `codex/plugins/architectural-render-guard/`; the marketplace and plugin names are unchanged. The Codex edition's documents and tests were updated for the public, merged repository.
- New Antigravity edition in `agy/`: an Antigravity plugin with a hint hook, the same guard scripts as the Claude Code edition, a helper that pads a picture to a ratio Antigravity supports and crops the result back to the original size, an alignment check, and a workspace installer (`agy/install.py`) that installs into one project folder only.
- New test `tests/test_edition_drift.py` keeps the shared files of the three editions identical and pins the files that differ on purpose.
- The Claude Code edition's own behavior did not change (skills, hook, agent and scripts are as in 0.1.4).

</details>

<details>
<summary><strong>Documentation and housekeeping (no version change, still 0.1.4)</strong> — 2026-12-09 (PR #7 and #8, plus the documentation cleanup that followed) README overhaul and third-party notices</summary>

- The README was rewritten as four documents (Korean and English, Markdown and HTML), and third-party notices (`THIRD_PARTY_NOTICES`) and the templates that build the HTML (`docs/readme-html/`) were added (PR #7).
- It now reflects that the repository is public, and chapter 17 gained guidance on forking, delivery to clients, AI-made material and trademarks, plus "what not to do and what to check yourself" (PR #7).
- One unused variable in a test file was fixed to remove the ruff warning (RUF059). The behavior of the test is unchanged (PR #7).
- The tool-made `.taskplane/` folder was excluded from Git tracking, and the old "private" label in the handover note was corrected to public (PR #8).
- The README's "before merge" wording and the history-scan figures were corrected to match what has been merged.
- The GitHub repository description (About) and nine topics were set. This is a GitHub screen setting, so it leaves no trace in the Git history.
- The `v0.1.4` tag and GitHub release were created for the first time. A release is a GitHub screen feature, so only the tag shows up in the Git history, not the release itself. The 0.1.4 code is identical to the 2026-12-06 merge (no code change); the later documentation-only updates are included in this release.
- Code, `LICENSE`, `NOTICE` and the manifests were not changed.

</details>

<details>
<summary><strong>0.1.4</strong> — 2026-12-06 (PR #6) the picture is drawn by the tool the user chooses</summary>

- Pictures are drawn by the tool you choose among Codex, Antigravity and ComfyUI, and Claude handles the job sheet, verification and review.
- Added per-tool commands and instruction templates (`generators.md`).
- Removed personal-path-like text from the example paths used in tests.

</details>

<details>
<summary><strong>0.1.3</strong> — merged 2026-12-06 (PR #5, work done 2026-12-02) confirm before running, no half results</summary>

- Claude now asks you before submitting a job to ComfyUI.
- A failed run no longer leaves a half-made result file.
- The resolution value is now validated.

</details>

<details>
<summary><strong>0.1.2</strong> — 2026-12-01 (PR #4) test import fix</summary>

- Fixed some tests not loading because a `tests` package installed elsewhere hid them (for developers).

</details>

<details>
<summary><strong>0.1.1</strong> — 2026-11-30 (PR #3) reject unsaveable job data up front</summary>

- Job data that could not be saved later is now rejected before any work starts.

</details>

<details>
<summary><strong>0.1.0</strong> — 2026-11-26 (PR #1 and #2) first merge</summary>

- Brought in the preparation, mask-compositing and review core and its tests from the Codex edition.
- Added the ComfyUI connector, proportion-preserving job sizes and ready-to-run workflow templates.
- Added the skill, the keyword hint hook, the read-only review subagent, the plugin and marketplace manifests, and Korean and English READMEs.
- Fixed during development: photos whose proportions differed from the supported ones failing at finalize, boundary defects with broken job values, port 0 and Ctrl+C, an output error on characters the console cannot show, and fake IP addresses being accepted.
- Fixed defects pointed out by the independent review (Codex) and wrote down the known input limits of the hook and the docs.

</details>

## 16. FAQ

<details>
<summary>Is it free? Do I need an image-generation API key?</summary>

The plugin itself is free to use (Apache-2.0). No image-generation API key is needed or handled. The Claude Code, Codex and Antigravity you use with it, however, follow their own accounts and pricing or usage rules.

</details>

<details>
<summary>Do my photos go out to the internet?</summary>

ComfyUI runs locally by default. With `--allow-remote` and a remote address, the connector sends images over unencrypted HTTP and the server keeps uploaded copies. External generation and review can also send photos off this PC, even if you generated the first image locally.

</details>

<details>
<summary>The building's shape changed.</summary>

Outside the mask the code guarantees sameness with the original, but inside the mask and for edits without a mask it does not. Use a mask that is transparent only where you want changes. If you asked to keep the building and gave no mask, Claude recommends a mask first.

</details>

<details>
<summary>Which drawing tool is best?</summary>

The table in [chapter 2](#2-main-features) comes from one measurement, so no ranking can be claimed. Speed, supported proportions and mask compositing differ; choose by the traits in that table.

</details>

<details>
<summary>Does it work on a Mac (macOS) or Linux?</summary>

We ran the official tests in an isolated Windows 11 environment and additional unit tests on Ubuntu under WSL2. We have not verified operation on macOS or native Linux.

</details>

<details>
<summary>Can I raise the output resolution?</summary>

You can request it with `--resolution`, but it is not guaranteed. ComfyUI edits without a mask come out at about 1 megapixel (see [chapter 12](#12-limits-and-cautions) for the other tools).

</details>

<details>
<summary>Does it handle video, CAD or 3D?</summary>

It does not generate new video with AI and does not make CAD or 3D. For video it has a shimmer reduction tool, a tool for titles and before/after video ([8.10](#810-video_motionpy-titles-and-beforeafter-video)) and two check tools. None of them judges a video in your place.

- `video_steady.py` ([8.9](#89-video_steadypy-less-video-shimmer)): a video of a still scene from one photo (`still`), redoing with the installed Topaz (`topaz`), shimmer numbers (`measure`).
- `video_motion.py` ([8.10](#810-video_motionpy-titles-and-beforeafter-video)): a title on a video or photo (`title`), a before/after video (`compare`).

- `av_check.py` ([8.7](#87-av_checkpy-narration-pace-check)): narration pace (`pace`), length of a video or sound file (`duration`), sample pictures of a video (`sheet`), difference numbers between the start and end of a video and reference pictures (`compare`).
- `render_gate.py video-check` ([8.6](#86-render_gatepy-render-check)): checks for a pass record matching the current file of each listed picture, and a record of a person checking the representative cuts.

</details>

<details>
<summary>Does it start ComfyUI for me?</summary>

No. Start it yourself. If it is off, the plugin reports exit code 3 and only gives guidance.

</details>

<details>
<summary>The hint hook bothers me.</summary>

It is only a hint and can be ignored. To stop it, run `claude plugin disable sodam-renderboss` to turn the whole plugin off (there is no setting to turn off only the hook).

</details>

<details>
<summary>May I use it commercially?</summary>

The plugin code itself is Apache-2.0, so yes if you follow its conditions. But the programs, models and services you use with it, and the photos and results, each have their own rights. Read [chapter 17](#17-legal-and-license) and have a lawyer check any important use.

</details>

<details>
<summary>My photo shows people's faces or license plates.</summary>

Mask unnecessary faces and licence plates before uploading. The plugin does not automatically send photos to the code distributor. External generation or review sends the files you submit to the selected service. Check permissions and account settings before sharing. See [chapter 17](#17-legal-and-license).

</details>

<details>
<summary>How do I update or remove it?</summary>

Use the commands in the table in [4.4](#44-update-turn-off-remove).

</details>

## 17. Legal and license

*This chapter is for reference only and guarantees no legal effect. Legal review is recommended before public or commercial distribution.*

### 17.1 License of this repository (decided 2026-12-09)

| Item | Details |
|---|---|
| License applied | **Apache License 2.0** (SPDX: `Apache-2.0`). Full text in [`LICENSE`](LICENSE) |
| Copyright holder | **SoDam AI Studio**, 2026 (new contributions only) |
| Scope | Code, documents, ComfyUI job templates (JSON) and skill/agent instructions made in this repository. Local working notes that are not in the repository say the job templates were made in this project, but nothing records whether their node layout was taken from ComfyUI's official examples or templates, so that **needs checking**. |
| Upstream | The code and documents of [architectural-render-guard](https://github.com/m174460635/architectural-render-guard) (m174460635, **MIT**) remain MIT; the notice is in [`LICENSES/MIT-upstream.txt`](LICENSES/MIT-upstream.txt). |
| Lineage | Upstream (MIT) → SoDam-RenderBoss-Codex → this Claude Code edition ([`NOTICE`](NOTICE)) |
| Choice record | The user chose "keep the existing license (Apache-2.0)" and "keep SoDam AI Studio 2026". |

### 17.2 Plain explanation (Apache-2.0)

| Question | Answer |
|---|---|
| May I use, change, copy and redistribute it? | Yes. |
| May I use it commercially? May I sell it? | Yes (for this code). |
| Must I publish source code? | No. Putting it into your own product carries no source-disclosure duty. |
| What must I do? | Keep the license copy and copyright notices, mark files you changed, and pass on the contents of `NOTICE`. |
| Patents? | Contributors grant a patent license. If you sue over patents, that right ends. |
| May I fork it and change it for myself? | Yes. Just follow "What must I do?" above. |
| May I run it as a service, use it as teaching material, or deliver it to a company or client? | For this code, the license does not stop you. But (1) the programs, models and services you use with it follow their own terms, (2) the rights in photos and results are separate, and (3) delivery conditions are set by your contract. Rights that have not been checked are not guaranteed. |
| Trademarks and names? | No right to use names or trademarks is granted. |
| Warranty? | None ("as is"). |

The repository is public and its license is Apache-2.0, so rights over copies already taken are not taken back even if the license is changed later.

### 17.3 External materials and commercial use (read these separately)

The Antigravity edition includes an SVG logo. The repository does not bundle client photos, fonts or model weights. See [third-party notices](THIRD_PARTY_NOTICES.en.md) for separately installed software and licence references.

| Component | License (how it was checked) | Commercial-use note |
|---|---|---|
| This plugin's code | Apache-2.0 | Possible if you follow the conditions |
| Pillow (installed separately) | MIT-CMU (checked in the installed package metadata) | Not redistributed. Check its license notice |
| ComfyUI (separate program) | [GPL-3.0](https://github.com/Comfy-Org/ComfyUI/blob/master/LICENSE) | The connector communicates over HTTP, locally by default. ComfyUI code is distributed separately. Consult legal counsel about obligations for your distribution. |
| ComfyUI-GGUF (extension) | Apache-2.0 (checked from the GitHub label) | Read the original text if you need certainty |
| Codex CLI | Apache-2.0 (checked from the GitHub label) | **The service terms and subscription conditions are separate** |
| Antigravity, Claude Code | Each service's terms (unchecked) | Check the commercial-use conditions in the terms yourself |
| Model files (Qwen-Image family, GGUF conversions, text encoder and VAE) | Each repository card shows `apache-2.0` (Hugging Face official API, checked 2026-12-09 and again 2026-12-13) | The card is only a label; check the full terms before use |
| Python, Node.js (installed separately) | Check at each official distribution site | |
| ffmpeg (optional, installed separately) | Depends on the build you install, unverified ([third-party notices](THIRD_PARTY_NOTICES.en.md)) | Not bundled. Check the license of the build you get |
| Topaz Video AI (optional, installed separately) | Commercial program; terms unverified ([third-party notices](THIRD_PARTY_NOTICES.en.md)) | Not bundled. Check the terms and your license with Topaz Labs |

- **This plugin's license alone does not mean that every component may be used commercially.** Programs, models, services, photos and results must each be checked separately.
- **Input photos and results:** the copyright, portrait rights and personal data of photos, and the copyright of the buildings and design documents in them (buildings and design documents can also be protected works), are not covered by this license. When you use someone else's photo, building or drawing, check whether the rights holder permits it.
- **Copyright of AI-made pictures, code and documents:** how far it is recognised and what human contribution is needed differ by country and are uncertain. This document guarantees the copyright of no result. This repository may contain code and documents written with AI help, and before you publish, sell or deliver results made by an image tool, you must check for yourself **the copyright and source, whether commercial use is allowed, and whether it resembles an existing work closely enough to be seen as infringing**.
- **Plans, usage and model policies:** this plugin uses no API key, but Claude Code, Codex and Antigravity follow their own accounts, subscription limits and usage policies. Check the permitted uses, commercial-use conditions and model usage policies in each service's latest terms yourself.
- **Dependencies.** Pillow (`requirements.txt`) is the only external Python package required at runtime. PyYAML 6.0.3 is for tests only. The Node.js hook uses built-in modules. If Pillow is missing, `--init` can install it with `pip` in your user folder unless you specify `--no-install`.
- **Example data:** this repository has no sample photos, accounts or client material. The folder and file names in the documents (건축사진작업, 외관.jpg, library and so on) and the private-network addresses in the test code are made-up examples. Do not upload other people's photos, client material or work files containing folder paths to issues, PRs or screenshots.
- **Personal data:** distributing the code does not give the distributor automatic access to your files. The operator selects the data and recipients. External services or remote servers may process and retain submitted files. Check the contract, account settings and [transfer notice](docs/transfer-and-delivery.en.md) for each recipient. Consult the [National Law Information Center](https://www.law.go.kr) for Korean legislation.
- **Trademarks and names:** whether the names "SoDam" and "RenderBoss" are registered or have been searched as trademarks is **unconfirmed**. The names Claude, Codex, Antigravity, ComfyUI, Qwen, Hugging Face, GitHub, Photoshop, GIMP and others in this document are trademarks of their owners and are used for description only. This project has no affiliation, sponsorship or endorsement with those owners.
- **Matters that need expert review:** the legal status of the copyright holder name (SoDam AI Studio), who holds copyright in AI-assisted code, the relationship with ComfyUI (GPL-3.0), the full model terms, and the laws of each target region.

### 17.4 What not to do, and what to check yourself

**What not to do**

- Remove `LICENSE`, `NOTICE` or copyright notices and then pass it on
- Make a file you changed look as if you had not changed it
- Use the names or logos "SoDam" or "RenderBoss" to look like an official or affiliated product (Apache-2.0 grants no right to names or trademarks)
- Publish, sell or deliver results made with someone else's photo, building or drawing without permission
- Hand personal data such as people or license plates in photos to an outside tool without consent
- Tell a client that the rights or quality of a result are guaranteed (this document guarantees neither)

**What to check yourself**

| What to check | Where |
|---|---|
| Plans, terms and model usage policies of the services you use (Claude Code, Codex, Antigravity) | Each service's latest official terms |
| Full terms of the model files | Each Hugging Face repository |
| Rights in photos, buildings and drawings; personal data of people and plates | The rights holder, relevant laws |
| Conditions for using results | Each tool's terms, a lawyer |
| Conditions of a sale, delivery or service contract | The contract, a lawyer |
| Trademarks for "SoDam" and "RenderBoss" | A trademark search (expert) |

### 17.5 Disclaimer

This software is provided "as is" without warranty of any kind. Responsibility for the quality, accuracy and rights issues of results lies with the user. This document is not legal advice.
