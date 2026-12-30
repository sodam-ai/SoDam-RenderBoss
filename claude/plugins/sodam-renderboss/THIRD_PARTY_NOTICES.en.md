# Third-party notices (THIRD_PARTY_NOTICES)

[한국어](THIRD_PARTY_NOTICES.md) · [README](https://github.com/sodam-ai/SoDam-RenderBoss/blob/main/README.en.md)

**AI draft pending legal review.** On 2026-12-15 we checked the repository logo, runtime and test dependencies, and ComfyUI data flow. Earlier model and program labels reflect the 2026-12-09 inventory and the 2026-12-13 follow-up. Check the applicable service agreement and account settings separately.

## 1. At a glance

| Category | Details |
|---|---|
| External works **contained** in this repository | Code and documents inherited from the upstream `architectural-render-guard` (MIT) |
| Image assets | One [SVG product logo](https://github.com/sodam-ai/SoDam-RenderBoss/blob/main/agy/plugins/sodam-renderboss/assets/logo.svg) in the Antigravity edition. Ownership still needs verification. |
| Code of `plan_compare.py` | No SoDam code. Only the contract `plan_evidence` v1 is referenced for the table shape, and the code and the JSON reading were newly written in this repository with the standard library |
| Excluded | Customer and sample photos, external fonts, model weights, datasets and source code for the separately installed programs below |
| Installed or downloaded separately | Python, Pillow, Node.js, Claude Code, Codex CLI, Antigravity, ComfyUI, ComfyUI-GGUF, ffmpeg (optional), Topaz Video AI (optional, commercial), 4 model files (chapter 3) |
| Tests only | PyYAML 6.0.3 (`requirements-test.txt`) |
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

The plugin distribution excludes the code of the items below. Each item is subject to its distributor's terms.

| Component | Relationship to this plugin | License label | How checked | Address |
|---|---|---|---|---|
| Pillow | Declared in `requirements.txt` as `Pillow>=10,<13`. If it is missing, `--init` installs it into your user folder with `pip` | **MIT-CMU** (checked on 12.3.0; for other versions check that version's notice) | Installed package metadata | https://github.com/python-pillow/Pillow |
| ComfyUI | A separate server on this computer by default. A remote address with `--allow-remote` can send images and prompts over unencrypted HTTP | **GPL-3.0** | Server license | [ComfyUI](https://github.com/Comfy-Org/ComfyUI/blob/master/LICENSE) |
| ComfyUI-GGUF | A ComfyUI extension. The `UnetLoaderGGUF` node in the workflow templates comes from it | **Apache-2.0** | License label on the GitHub repository | https://github.com/city96/ComfyUI-GGUF |
| Codex CLI (`openai/codex`) | A drawing tool you may choose. It is only started as a new process | **Apache-2.0** (program code). Service terms and subscription conditions are separate and **unchecked** | License label on the GitHub repository | https://github.com/openai/codex |
| Antigravity | A drawing tool you may choose | **Unchecked** — read the terms shown when you install it | (not checked) | https://antigravity.google/ |
| Claude Code | The program this plugin plugs into | **Unchecked** — read Anthropic's terms yourself | (not checked) | https://code.claude.com/docs/en/overview |
| Python and pip | Run scripts and install packages | PSF and bundled component notices, MIT for pip | Distribution notices | [Python](https://docs.python.org/3/license.html) · [pip](https://github.com/pypa/pip/blob/main/LICENSE.txt) |
| ffmpeg | When `av_check.py duration` asks for the length of a video or sound file, and when `video_steady.py` makes or measures a video, the program that the user names with `--ffmpeg` is run. It is **not included** in this repository or the plugin (not bundled); it is a separate program that the user installs, and depending on the installed build it **may be a GPL build** | Differs by build. **Unchecked** — read the license notice of the build you installed | `ffmpeg -version` and the license notice of the installed build | [FFmpeg](https://ffmpeg.org/legal.html) |
| Topaz Video AI (optional) | `video_steady.py topaz` runs the program and model files of the Topaz Video AI **already installed** on this PC. It is **not included** in this repository or the plugins, and nothing is downloaded, logged in, installed or paid for | A **separate commercial program**. Its terms are those of Topaz Labs, **unchecked** | The terms shown at installation and the license of your Topaz Labs account | [Topaz Labs](https://www.topazlabs.com/) |
| Node.js | The hint hook uses built-in modules and project code | MIT for the Node.js 22 core, separate notices for bundled components | Distribution notices | [Node.js](https://github.com/nodejs/node/blob/v22.x/LICENSE) |
| PyYAML 6.0.3 | Tests for GitHub Actions workflows only | MIT | Package metadata | [PyPI](https://pypi.org/project/PyYAML/6.0.3/) |

### Optional component and tools for testing and development

The plugin runs without the items below. We checked the versions of the three GitHub Actions and Ruff against the [test workflow](https://github.com/sodam-ai/SoDam-RenderBoss/blob/main/.github/workflows/tests.yml) on 2026-12-15.

| Item | Use | License and source |
|---|---|---|
| LibYAML | Optional YAML processing library for PyYAML in tests | [MIT](https://github.com/yaml/libyaml) |
| actions/checkout v5.1.0 | Check out the repository for automated tests | [MIT](https://github.com/actions/checkout/blob/v5.1.0/LICENSE) |
| actions/setup-python v6.3.0 | Set up Python for automated tests | [MIT](https://github.com/actions/setup-python/blob/v6.3.0/LICENSE) |
| actions/setup-node v5.0.0 | Set up Node.js for automated tests | [MIT](https://github.com/actions/setup-node/blob/v5.0.0/LICENSE) |
| Ruff 0.16.2 | Check Python code | [MIT](https://raw.githubusercontent.com/astral-sh/ruff/main/LICENSE) |
| Git | Track source changes and configure the test checkout | [GPLv2](https://git-scm.com/about) |
| PowerShell | Run the developer publishing script | [MIT for open-source PowerShell](https://raw.githubusercontent.com/PowerShell/PowerShell/master/LICENSE.txt). For [Windows PowerShell 5.1](https://learn.microsoft.com/en-us/powershell/scripting/windows-powershell/overview), which ships with Windows, check the Windows license terms. |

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

ComfyUI runs separately. The connector contacts this computer by default. A remote address with `--allow-remote` sends data without encryption. The server keeps uploads in `input/renderboss/` even after you delete the local job folder. Review GPL obligations separately if you distribute the server or extensions together with this plugin.

## 4. Your photos and the results

- The rights in your input photos, the buildings and design documents in them, and the people and license plates shown are **not covered** by this repository's license.
- Whether the results made by a drawing tool are recognised as copyrighted, and their commercial-use conditions, differ by country and tool and are uncertain. This document guarantees no rights in any result.
- See [NOTICE](NOTICE) and the [upstream MIT notice](LICENSES/MIT-upstream.txt). Product names identify compatible tools and do not imply endorsement or affiliation.

## 5. Not checked (needs checking)

- Components in the installed Python and Node.js distributions and the terms and retention settings for the actual Claude Code, Antigravity and Codex accounts
- Whether converted model files inherit the license, and the full model terms
- Whether the names "SoDam" and "RenderBoss" are registered or have been searched as trademarks
- The legal status of the copyright holder name (SoDam AI Studio), and who holds copyright in AI-assisted code
- A file-by-file (line-by-line) split between upstream code and new code
- Whether the node layout of the two ComfyUI job templates in `workflows/` was taken from ComfyUI's official examples or templates (local working notes that are not in the repository say they were made in this project, but nothing records whether the official examples or templates were used as a reference)
- Trademarks: the product and service names in this repository (Claude, Codex, Antigravity, ComfyUI, Qwen, Hugging Face, GitHub, Photoshop, GIMP and others) belong to their owners and are used for description only; this project has no affiliation, sponsorship or endorsement with them

## 6. Updating this document

When you add an external component, or a version or license changes, update the table in chapter 3 and its check date, and keep chapter 17 of `README.md` and `README.en.md`, and `THIRD_PARTY_NOTICES.md`, in step.
