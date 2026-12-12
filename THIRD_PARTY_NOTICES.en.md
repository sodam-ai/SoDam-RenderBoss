# Third-party notices (THIRD_PARTY_NOTICES)

[한국어](THIRD_PARTY_NOTICES.md) · [README](README.en.md)

*For reference only; no legal effect is guaranteed. Legal review is recommended before public or commercial distribution.* All check dates are **2026-12-09**. On **2026-12-13** the Pillow metadata of the installed package and the license labels on GitHub and Hugging Face were checked again; nothing had changed. "Checked" here means the license label shown on that day was read; it is not a legal interpretation of the full terms.

## 1. At a glance

| Category | Details |
|---|---|
| External works **contained** in this repository | Code and documents inherited from the upstream `architectural-render-guard` (MIT) |
| **Not** contained in this repository | External images, fonts, model files, datasets, or the source code of other programs |
| Installed or downloaded separately | Python, Pillow, Node.js, Claude Code, Codex CLI, Antigravity, ComfyUI, ComfyUI-GGUF, 4 model files (chapter 3) |
| License of this repository itself | Apache-2.0 (new work) — [`LICENSE`](LICENSE), [`NOTICE`](NOTICE) |

## 2. External works contained in this repository

| Item | Details |
|---|---|
| Original work | `architectural-render-guard` — https://github.com/m174460635/architectural-render-guard |
| Copyright | Copyright (c) 2026 m174460635 |
| License | MIT License. The original text and notice are preserved unchanged in [`LICENSES/MIT-upstream.txt`](LICENSES/MIT-upstream.txt). |
| Lineage | Upstream → SoDam-RenderBoss-Codex (modified by SoDam AI Studio) → this Claude Code edition. See "Lineage" in [`NOTICE`](NOTICE) |
| Rule applied | Code and documents inherited from upstream stay under MIT. What SoDam AI Studio newly wrote is Apache-2.0. No table dividing the files line by line between the two was made (unconfirmed). For an exact split, see `NOTICE` and the git history. |

## 3. Installed or downloaded separately

This plugin **neither includes nor redistributes** the code of the items below. You install them yourself, and each owner sets its own terms.

| Component | Relationship to this plugin | License label | How checked | Address |
|---|---|---|---|---|
| Pillow | Declared in `requirements.txt` as `Pillow>=10,<13`. If it is missing, `--init` installs it into your user folder with `pip` | **MIT-CMU** (checked on 12.3.0; for other versions check that version's notice) | Installed package metadata | https://github.com/python-pillow/Pillow |
| ComfyUI | A program you start yourself. This plugin only sends requests to an address on this PC such as `http://127.0.0.1:8188`; it neither includes nor links ComfyUI code | **GPL-3.0** | License label on the GitHub repository | https://github.com/Comfy-Org/ComfyUI |
| ComfyUI-GGUF | A ComfyUI extension. The `UnetLoaderGGUF` node in the workflow templates comes from it | **Apache-2.0** | License label on the GitHub repository | https://github.com/city96/ComfyUI-GGUF |
| Codex CLI (`openai/codex`) | A drawing tool you may choose. It is only started as a new process | **Apache-2.0** (program code). Service terms and subscription conditions are separate and **unchecked** | License label on the GitHub repository | https://github.com/openai/codex |
| Antigravity | A drawing tool you may choose | **Unchecked** — read the terms shown when you install it | (not checked) | https://antigravity.google/ |
| Claude Code | The program this plugin plugs into | **Unchecked** — read Anthropic's terms yourself | (not checked) | https://code.claude.com/docs/en/overview |
| Python, Node.js | Needed to run the scripts and the hint hook | **Unchecked** — check each official distribution site's license | (not checked) | https://www.python.org/downloads/ · https://nodejs.org/en/download |

### 3.1 Model files (needed only if you choose ComfyUI)

The repository contains **no** model files. The labels below are the `license` values of the repository cards returned by the Hugging Face official API on 2026-12-09. They are labels only, not the full terms, so read each repository's LICENSE and model card yourself before use.

| File (a name containing these strings) | Download from | License label on the card |
|---|---|---|
| `qwen-image-edit-2511-Q6_K.gguf` | https://huggingface.co/unsloth/Qwen-Image-Edit-2511-GGUF (original: https://huggingface.co/Qwen/Qwen-Image-Edit-2511) | apache-2.0 (both repositories) |
| `qwen-image-2512-Q6_K.gguf` | https://huggingface.co/unsloth/Qwen-Image-2512-GGUF (original: https://huggingface.co/Qwen/Qwen-Image-2512) | apache-2.0 (both repositories) |
| `qwen_2.5_vl_7b_fp8_scaled.safetensors`, `qwen_image_vae.safetensors` | https://huggingface.co/Comfy-Org/Qwen-Image (the old name `Comfy-Org/Qwen-Image_ComfyUI` redirects here) | apache-2.0 |
| (original of the text-reading model) | https://huggingface.co/Qwen/Qwen2.5-VL-7B-Instruct | apache-2.0 |

- Whether the converted files (GGUF and so on) inherit the original license unchanged, and whether extra limits apply because of training data, was **not checked**.
- The rights in model output (the pictures) and the commercial-use conditions are not settled by this table. These need legal review.

### 3.2 Relationship with ComfyUI (GPL-3.0) — legal review needed

This plugin does not ship ComfyUI; it only uses it by sending requests to an address on this PC. Whether that way of use carries GPL-3.0 duties over to this repository is a legal question, and **this document draws no conclusion.** If you want to redistribute ComfyUI itself, or a modified copy, check the GPL-3.0 conditions yourself.

## 4. Your photos and the results

- The rights in your input photos, the buildings and design documents in them, and the people and license plates shown are **not covered** by this repository's license.
- Whether the results made by a drawing tool are recognised as copyrighted, and their commercial-use conditions, differ by country and tool and are uncertain. This document guarantees no rights in any result.
- This says the same as the last line of `NOTICE` ("This attribution does not grant rights to third-party input images or generated outputs.").

## 5. Not checked (needs checking)

- The terms of Python, Node.js, Claude Code, Antigravity and the Codex service
- Whether converted model files inherit the license, and the full model terms
- Whether the names "SoDam" and "RenderBoss" are registered or have been searched as trademarks
- The legal status of the copyright holder name (SoDam AI Studio), and who holds copyright in AI-assisted code
- A file-by-file (line-by-line) split between upstream code and new code
- Whether the node layout of the two ComfyUI job templates in `workflows/` was taken from ComfyUI's official examples or templates (local working notes that are not in the repository say they were made in this project, but nothing records whether the official examples or templates were used as a reference)
- Trademarks: the product and service names in this repository (Claude, Codex, Antigravity, ComfyUI, Qwen, Hugging Face, GitHub, Photoshop, GIMP and others) belong to their owners and are used for description only; this project has no affiliation, sponsorship or endorsement with them

## 6. Updating this document

When you add an external component, or a version or license changes, update the table in chapter 3 and its check date, and keep chapter 17 of `README.md` and `README.en.md`, and `THIRD_PARTY_NOTICES.md`, in step.
