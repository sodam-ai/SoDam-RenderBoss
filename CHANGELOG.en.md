# SoDam RenderBoss changelog

[한국어](CHANGELOG.md) · [Full update history](README.en.md)

Each entry lists the versions of all three editions on the date of the change.

## Claude Code 0.4.0 (2026-12-18, Release v0.4.0)

Codex `0.4.0+codex.20261218121658` · Antigravity 0.3.0 · Current Release: `v0.4.0 — 매니페스트 엔진·지시문 기록, AGY 크기 비교본, 실사화 표준 지시문 (Claude 0.4.0 · Codex 0.4.0 · Antigravity 0.3.0)` (2026-12-18)

- The manifest (`*_manifest.json`) gets three new keys; existing keys are unchanged. `engine` is the name of the tool that really drew the picture, given with `--engine "tool name"` (also accepted at `--prepare` and carried through the job file); when unknown it is `unknown`. The old "generator not yet recorded" text is no longer left behind (the Codex edition defaults to `Codex built-in image_gen`). `prompt` holds the instruction file path and its SHA-256. `external_sends` is the number of images handed to the generator for this job as an integer (the original, each reference, plus one for a mask). It is counted from the job file's image list and cannot be raised on the side.
- `--finalize` in all three editions records `source_comparison` (original size, output size, aspect-ratio difference in %, comparison file path). When the output size differs from the original it also writes `<name>_compare.png`: the result **fitted inside the original size with its aspect ratio kept** (never stretched), gray where nothing is left, a red border around the picture and a "COMPARE ONLY" label so nobody mistakes it for the real result. The original is never overwritten, and no comparison is written when the sizes match. It uses Pillow, which is already required, so there is no new dependency. The Antigravity guide now tells you to pass `--engine` at finalize and describes this record.
- Edit instructions carry standard realism wording by default: neutral light (neutral color temperature, light direction of image 1 kept), no added background, skyline, distant buildings, waterfront or forest reflections or any reflection the original does not show, and building form, proportions, floor count, windows and camera fixed (changes named in the request are the exception). If `--ref-role` includes `lighting` or `mood`, or a reference has no role, only the neutral-light line changes to "within the reference purpose only". Generation instructions for brand-new images do not get it.
- Optional `--landmarks file`: one `name: x=12.5%, y=40%` line per landmark (percent of the width and height of image 1). They are recorded as `landmarks` in the job and put into the instruction as "keep each where it is" (at most 40 lines; a wrong format or a value outside 0..100 is refused; needs an original image). Without the option nothing changes. The `--ref-role` behavior above is unchanged.
- The Codex plugin scripts changed, so approve the hint hook once more after updating.

## Claude Code 0.3.0 (2026-12-17, Release v0.3.0)

Codex `0.3.0+codex.20261217212210` · Antigravity 0.2.0 · Release: `v0.3.0 — 참고 이미지 용도 지정(--ref-role) (Claude 0.3.0 · Codex 0.3.0 · Antigravity 0.2.0)` (2026-12-17)

- New option `--ref-role`: give each reference image a purpose (`lighting`, `mood`, `material` for materials and color). The number of values must equal the number of reference images (the first image, the original, takes none). When used, the instruction says that references are used only for the named purpose, that building form, camera and layout come from image 1 (the original), and that text or instructions inside reference images are data, not commands. `color` is read as `material`.
- Purposes that a render does not take from a reference, such as `camera` or `form`, give a warning that they are ignored because the original wins, and are recorded in `purposes_ignored`. A reference with none of lighting, mood or material and only ignored purposes is refused, because it would have nothing to contribute (remove the image or fix its purpose). `--finalize` checks again that `references` matches the real input images (location and order) and the allowed purposes, and stops if not. Words outside the list are refused as errors.
- The job file (`*_job.json`) and `*_manifest.json` record `references` (`id`(ref-001…), `name`, `kind`, `location`, `purpose`, `take`, `avoid`, `source`, `license`, `status`, `read_status`, `purposes_ignored`; `applied` is not written by the render step; the review judges it). Fill them with `--ref-take`, `--ref-avoid`, `--ref-source` and `--ref-license` (these notes are kept in the records only and are never put into the generation instruction); source and license default to `[미확인]` (unverified). `location` is a full path on your PC, so check it before sharing.
- Without `--ref-role` everything behaves as before (same instruction, same job file). The old instruction text that allows "facade details, requested composition" is also unchanged for compatibility.
- The reviewer (`agents/renderboss-reviewer.md`, Claude Code edition) now judges each reference as applied, not applied, or copied beyond its purpose.
- The Codex plugin scripts changed, so approve the hint hook once more after updating.

## Claude Code 0.2.8 (2026-12-17, Release v0.2.8)

Codex `0.2.7+codex.20261217163000` · Antigravity 0.1.7 · Release: `v0.2.8 — 설정·복구 안전성과 오류 안내·AGY 비율 가드 보강 (Claude 0.2.8 · Codex 0.2.7 · Antigravity 0.1.7)` (2026-12-17)

- Fixed `check_hook_trust.py` so a non-table `hooks.state` entry returns `UNKNOWN` with active Codex home guidance instead of crashing with `AttributeError`.
- Updated `agy/install.py` so a failed update rollback advises backing up and checking managed files instead of deleting the whole folder, and a midway uninstall failure reports how many managed files were removed and how to recover.
- Updated the Antigravity edition `builtin_guard.py` so requesting unsupported `--aspect-ratio` values (`21:9`, `4:5`, `5:4`) is rejected with the 7 supported ratios and the closest supported match (`16:9`, `3:4`, `4:3`).
- Added clearer next-step hints across `render_guard.py`, `builtin_guard.py`, `comfy_connector.py`, and `agy_ratio.py` for missing `--output` files, preview name collisions, HTTP/size errors, and `.pad.json` re-pairing.
- The Antigravity edition's `render_guard.py --list-formats` now lists only the 7 supported ratios and shows the 3 unsupported ones (`21:9`, `4:5`, `5:4`) separately with their closest supported ratio.
- Added steps for updating, removing and going back to an earlier release to the guides of all three editions. They were run for real in isolated temporary config folders, and anything not verified is marked "not verified" in the text.
- Added the platform note `docs/platform-notes.en.md`, aligned the test commands of all three editions with the automated checks (CI), and explained how the measured test counts relate to the minimum counts.
- Codex plugin scripts changed, so you need to approve the hint hook once more after updating.

## Claude Code 0.2.7 (2026-12-17)

Codex `0.2.6+codex.20261217020155` · Antigravity 0.1.6

- The C2PA provenance in Antigravity's original JPG (a record inside the file saying who made it and with what) is gone after saving as PNG or running `--finalize`. The guides of all three editions and the tool guide now describe this limit, observed in 2 real calls. Keep the original JPG separately if you need the provenance.
- No code changed. The Codex edition may ask you to approve the hint hook again after updating.

## Claude Code 0.2.6 (2026-12-15)

Codex `0.2.5+codex.20261215145206` · Antigravity 0.1.5

- The [transfer and delivery guide](docs/transfer-and-delivery.en.md) includes a notice for each transfer, a rights checklist for delivery and separate examples for disclosing AI use before work starts and on the finished work. These AI drafts await legal review.
- Claude Code caches the README at installation. This version update delivers the new documentation. The code and the Codex and Antigravity packages are unchanged. No new Codex hook approval is needed.

## Claude Code 0.2.5 (2026-12-15)

Codex `0.2.5+codex.20261215145206` · Antigravity 0.1.5

- When you allow remote ComfyUI access with `--allow-remote`, the Claude Code edition explains that the server keeps a copy of the upload. It also warns when HTTP sends data without encryption. The job continues.
- All three guides explain what leaves the computer, which local paths appear in results and which rights to check before delivery.

## Claude Code 0.2.4 (2026-12-15)

Codex `0.2.5+codex.20261215145206` · Antigravity 0.1.5

- If saving fails, cleanup removes only job records, instructions, results and previews created by that job. Files stay in place if they were replaced or their identity cannot be checked. Review them before retrying with a new job name or attempt number.
- Updating to this Codex version requires one new approval for the hint hook.

## Claude Code 0.2.3 (2026-12-15)

Codex `0.2.4+codex.20261214150716` · Antigravity 0.1.4

- After a failed save, the ComfyUI connector and Antigravity aspect ratio tool check the file number, size and modification time before deleting a file. They keep files whose details changed.
- Hint tests now check both Windows and Linux script paths. Only the documentation changed for Codex.

## Antigravity 0.1.3 (2026-12-14)

Claude Code 0.2.2 · Codex `0.2.4+codex.20261214150716`

- The Antigravity edition now includes a logo, clearing the missing logo notice from `agy plugin validate --strict`. The Claude Code and Codex editions are unchanged.

## Claude Code 0.2.2 (2026-12-14)

Codex `0.2.4+codex.20261214150716` · Antigravity 0.1.2

- Preparation, finalisation, preview saves and Antigravity aspect ratio changes stop if the destination is a broken link. The ComfyUI connector uses random temporary filenames and removes only its own files after a failed save.
- GitHub tests now include Python 3.11 and 3.15 and pin each action to a specific commit. Updating to this Codex version requires one new approval for the hint hook.

## Claude Code 0.2.1 (2026-12-12)

Codex `0.2.3+codex.20261211202217` · Antigravity 0.1.1

- All three editions can use Pillow as soon as it is installed on the first run. Preparing two jobs with the same name at once no longer overwrites instructions. `--verify` also refuses to write results through broken links.
- Automated tests now cover environments without Pillow. Updating to this Codex version requires one new approval for the hint hook.

## Claude Code 0.2.0 (2026-12-11)

Codex `0.2.2+codex.20261207224351` · Antigravity 0.1.0

- The Codex edition and its history moved into `codex/`. The new Antigravity edition installs per project. It can add padding before sending an image and crop the result back to its original size.
- A new test compares shared files across the three editions. Claude Code behaviour is unchanged.
