# SoDam RenderBoss (Claude Code edition)

[한국어](README.md)

**A Claude Code plugin for building, architecture and interior image work: Claude Code writes the job, the picture is drawn by the tool you choose (Codex, Antigravity or ComfyUI on your own PC), and the result is checked. With a mask, everything outside the mask stays pixel-for-pixel identical to the original; edits without a mask, and tools that redraw the whole picture, still need a check by eye.** The plugin does not handle any image-generation API key.

> Status: **0.1.4.** Up to 0.1.3 only ComfyUI could be used; from 0.1.4 the job can also go to Codex or Antigravity. The repository is private. The "Measured results" below come from one development PC and do not guarantee quality for every building or every machine.

## What it does

| Feature | Description |
|---|---|
| New images | Describe it in words and get an architectural image (for example a two-storey timber library, 16:9). |
| Edit existing building images | Change lighting, materials, sky and so on. Up to 2 reference images and a mask are supported. |
| Original protection | With a mask, **everything outside the mask is restored from the original pixels** (transparent = editable, opaque = keep). |
| Independent review | A read-only reviewer (`renderboss-reviewer`), separate from the generator, compares original and result by eye. |
| Automatic hint | When you ask for architectural image work, one hint line is added. It never blocks your work. |

**Not included:** video, CAD, BIM, 3D, starting ComfyUI for you, sending work to chat windows that are already open, guaranteed output resolution.

## Who draws the picture?

| Tool | Notes | One measurement on the development PC (2026-12-02) |
|---|---|---|
| Codex (GPT) | Built-in image tool, takes the original as a reference, the one edit observed kept the original size | New image about 10 min (1672x941), edit of the original about 9 min (531x376) |
| Antigravity (Gemini) | Takes the original as a reference, fixed aspect ratios only, redraws the whole picture so mask compositing is not used | New image about 3 min (1376x768), edit of the original about 5.5 min (1200x896, about 5 % off the original proportions) |
| ComfyUI on this PC | Uses this PC's graphics card, supports mask compositing | See "Measured results" below (2026-11-20) |

Before starting any tool, Claude asks you to confirm once and only runs it as a new process after you agree (it uses your own subscription quota). Each tool saves its result in a different place, so the job tells it which file path to deliver to. The numbers are one measurement and depend on the tool version and your account. The original and the result you hand over may stay in each tool's own history folder. Commands and the instruction template are in `skills/renderboss/generators.md`.

## Requirements

To draw with Codex or Antigravity, that tool must be installed and signed in. The ComfyUI, model-file and GPU rows below are needed **only if you choose ComfyUI**.

| Needed | Details |
|---|---|
| Claude Code | A version with plugin support |
| ComfyUI | You start it yourself (the plugin never does). The **ComfyUI-GGUF** extension is required |
| Model files | `qwen-image-edit-2511` (edit GGUF), `qwen-image-2512` (generation GGUF), `qwen_2.5_vl_7b` (text encoder), `qwen_image_vae`. A file is found when its name contains these strings, whatever the folder (Q6_K preferred) |
| GPU | About 22 GB of memory was used on the development PC (RTX 4090). Smaller cards are **untested** |
| Python 3 + Pillow | Used as-is if already installed |
| Node.js | Needed by the hint hook (without it your work is not blocked; one error line appears) |

## Install

The repository is private, so you must be signed in to GitHub. In a terminal (PowerShell etc.):

```
claude plugin install sodam-renderboss --marketplace sodam-ai/SoDam-RenderBoss
```

To do it inside Claude Code, enter these two lines one after the other:

```
/plugin marketplace add sodam-ai/SoDam-RenderBoss
/plugin install sodam-renderboss@sodam-renderboss-marketplace
```

Then open a **new session**. To check, run `scripts/render_guard.py --init`. Note: **if Pillow is missing it installs it into your user folder automatically** (add `--no-install` to prevent that).

## Usage

Just ask. For example:

- "Change this building exterior photo to warm sunset lighting. Keep floors, windows, entrance and signage unchanged."
- "Create an exterior image of a two-storey timber library in 16:9."

Claude runs `render_guard.py --prepare`, then the tool you chose draws the picture, then `render_guard.py --finalize`, then the review. If you chose ComfyUI it is submitted with `comfy_connector.py --run`, and if ComfyUI is off (exit code 3) it **does not start it** and asks you to start it. Before it sends a job to ComfyUI, Claude asks you to confirm once (it uses about 22 GB of GPU memory for about 2 minutes). If ComfyUI is not at the default address (`http://127.0.0.1:8188`), pass `--comfy-url` or set the environment variable `RENDERBOSS_COMFY_URL`. For safety, by default **only addresses on this PC** are allowed. To use ComfyUI on another machine you must add `--allow-remote` yourself; images are then sent **unencrypted (plain http)** over the network, so use it only on a trusted private network.

## Measured results (one development PC, 2026-11-20)

| Test | Result |
|---|---|
| Masked edit (1672x941, sky area only) | About 120 s. **0** of 1,101,848 protected pixels changed; the editable area was almost entirely changed |
| New image (16:9) | About 128 s, 1792x1008 |
| Edit with a reference image | About 130 s, completed normally |
| Output proportions | Worked at the input's proportions (1672x941 -> 1392x784, 0.06 % difference) |
| Automated tests | All 135 pass |

## Limits and cautions (please read)

- **Output resolution is not guaranteed.** Edits without a mask come out at the working size (about 1 megapixel). Masked edits are composited at the original size.
- **Building-shape preservation is guaranteed pixel-for-pixel only outside the mask.** Inside the mask, and for edits without a mask, check by eye. Only 1-2 samples have been checked by eye so far.
- **Your input image stays in ComfyUI's `input/renderboss/` folder** (random name, no delete function). Think twice about sensitive images.
- Job files (`*_job.json`, `*_manifest.json`) contain **local folder paths of this PC**. Check before sharing. Do not commit the `outputs/` folder.
- The automatic hint can occasionally appear for non-image work (for example "AI for construction ..."). It is only a hint and can be ignored.
- On a shared ComfyUI your job waits in the queue. On timeout only **your own item** is cancelled; no command that stops other people's jobs is used.
- Job files and image paths are assumed to be **ones you made yourself on this PC**. The size of a job file is not limited before it is read, so a huge file can use a lot of memory, and a path on a network share (`\\server\...`) can make this PC connect to that server. Check job files someone else sent you, and network-share paths, before opening them.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Exit code 3, "ComfyUI is not reachable" | ComfyUI is off or on another address. Start it and retry. |
| "No ... found in ComfyUI" | A model or the ComfyUI-GGUF extension is missing. Check the requirements. |
| "Timed out" | It took too long. If it was already running it continues in ComfyUI. Increase `--timeout`. |
| "already exists" | The same `--prefix` cannot be reused (overwrite protection). Change the name or use `--attempt 2`. |
| "does not match the requested proportions" | The result proportions were off, so nothing was saved. Try again. |

## Development and tests

```
python -m unittest discover -s tests
ruff check scripts tests
claude plugin validate .
```

## License and lineage

New code is Apache-2.0; the upstream [architectural-render-guard](https://github.com/m174460635/architectural-render-guard) MIT notice is kept in `LICENSES/MIT-upstream.txt`. Lineage: upstream -> SoDam-RenderBoss-Codex -> this Claude Code edition. See `NOTICE` and `LICENSE`. Rights to input images and generated outputs are not covered by this notice. *For reference only; no legal effect is guaranteed. Legal review is recommended before public or commercial distribution.*
