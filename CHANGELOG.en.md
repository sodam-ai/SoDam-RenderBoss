# SoDam RenderBoss changelog

[한국어](CHANGELOG.md) · [Full update history](README.en.md)

Each entry lists the versions of all three editions on the date of the change.

## Claude Code 0.4.4 (2026-12-18, Release v0.4.4)

Codex `0.4.4+codex.20261218170210` · Antigravity 0.3.2 · Current Release: `v0.4.4 — 외부 전송 합산 오류 문구에서 입력 경로 제거 (Claude 0.4.4 · Codex 0.4.4 · Antigravity 0.3.2)` (2026-12-18)

- When `--summarize-sends` exits 2 because it cannot read the identity of the start folder, the error text no longer repeats the path that was typed. It names the cause and the next step (check that the folder exists and can be opened, then try again). Other system errors show only the error type (`--summarize-sends` only; the error text of other actions is unchanged). Option syntax errors (a path before the option, a path given to `--limit`, and so on) also show only the allowed shape, never the value typed; only the tool's own fixed sentences are printed as they are, and every other error shows its type name only. The scope in one line: an argument error of render_guard never repeats a typed value (only one fixed sentence and the option names are printed), and the summary mode in addition has no exception text. The argument errors of the other modes change to the same fixed sentence. Run output (cleanup warnings, result JSON, pip failure text) is outside this scope. When the command line has `--summarize-sends` or any prefix of it (`--su` and longer), every refusal goes out as the same one fixed sentence, and abbreviations are only refused. `unreadable[].reason` uses a closed set of codes only (`too_large`, `not_regular`, `changed`, `outside`, `unconfirmed_location`, `unconfirmed_file`, `not_json`, `not_object`, `depth`, `unreadable`, `listing`, `link`, `other`).
- Note: a hard link is not treated as a link, so a hard-linked file placed inside the folder is counted as inside even when it is the same file as one outside. Symbolic links and junctions are still not followed.
- No new feature or option; not following links, the 1 MB cap and the identity-based inside check are unchanged. The Antigravity edition has no code change and stays at 0.3.2; in the Codex edition only `render_guard.py` changed and the hook files are unchanged.

## Claude Code 0.4.3 (2026-12-18, Release v0.4.3)

Codex `0.4.3+codex.20261218153959` · Antigravity 0.3.2 · Current Release: `v0.4.3 — 외부 전송 수 합산 도구, 갱신 후 새 세션 안내 (Claude 0.4.3 · Codex 0.4.3 · Antigravity 0.3.2)` (2026-12-18)

- New `render_guard.py --summarize-sends <folder> [--limit N]` (Claude and Codex editions). It reads `*manifest*.json` files under the folder, read-only, and prints the planned external-send total, the count of "unknown" results, the manifest count and the unreadable files as JSON; above `--limit` it only adds a warning (exit code 0). It sends, generates and runs nothing.
- The option combinations are a closed list. `--summarize-sends` exits 2 with any option other than `--limit` and `--no-install`; `--init` exits 2 before installing anything with any option other than `--no-install`. The check before and after the install is one shared function (`closed_set_refused`), and the tests build every combination from the parser's real option list. Abbreviated options are not accepted.
- The documents now say: after you update the plugin, start a new session (a new conversation in Claude Desktop) for the new version to take effect.
- The Antigravity edition's code is unchanged, so it stays at 0.3.2. In the Codex edition only `render_guard.py` changed; the hint hook files are untouched.

## Claude Code 0.4.2 (2026-12-18, Release v0.4.2)

Codex `0.4.1+codex.20261218140226` · Antigravity 0.3.2 · Release: `v0.4.2 — AGY 승인 안내 출력 (Claude 0.4.2 · Codex 0.4.1 · Antigravity 0.3.2)` (2026-12-18)

- New `--print-agy-handoff --job <job file>` in the Antigravity edition's `render_guard.py`: prints only the work folder, how the user opens an interactive `agy` themselves, the sentence to paste (original = image 1, references = image 2 onward, one image, where to save it) and the `--finalize` command for afterwards. It never runs agy, never approves anything for the user and prints no approval-bypass option; an edit is guided as pad (`agy_ratio.py pad`) → a sentence naming the padded file as image 1 with the ratio and gray borders kept → `unpad` and `check` (no finalize on failure) → `--finalize`, with commands in Windows PowerShell single-quoting plus argument lists (`argv`). `--init` combined with another action is refused before any Pillow install is attempted. Tests fix all of this.
- The Antigravity README gets a section "The user approves once" and says honestly that real generation has no automated test; the SKILL tells the agent to wait for the user's approval on the agy screen.
- The Codex plugin files are unchanged.

## Claude Code 0.4.1 (2026-12-18, Release v0.4.1)

Codex `0.4.1+codex.20261218140226` · Antigravity 0.3.1 · Release: `v0.4.1 — 크기 기록 정직화, AGY 문서 단계 번호 정정 (Claude 0.4.1 · Codex 0.4.1 · Antigravity 0.3.1)` (2026-12-18)

- The Antigravity guide (SKILL) now names step 2, not step 5, as the step that adds padding. A test checks that every "step N" reference in the guide matches a real step number.
- For a job with an original image and no `--generated-image`, when only the generated size given with `--generated-size` equals the original size (possible by chance even after padding and restoring), no comparison file is made and `source_comparison.compare_note` says the value is only as reported and unchecked; pass `--generated-image` to check it. With `--generated-image` there is no such note (exact conditions in the 0.4.0 entry below).
- Closed an unclosed file handle in the test code (ResourceWarning).
- The Codex plugin scripts changed, so approve the hint hook once more after updating.

## Claude Code 0.4.0 (2026-12-18, Release v0.4.0)

Codex `0.4.0+codex.20261218121658` · Antigravity 0.3.0 · Release: `v0.4.0 — 매니페스트 엔진·지시문 기록, AGY 크기 비교본, 실사화 표준 지시문 (Claude 0.4.0 · Codex 0.4.0 · Antigravity 0.3.0)` (2026-12-18)

- The manifest (`*_manifest.json`) gets three new keys; existing keys are unchanged. `engine` is the name of the tool that really drew the picture, given with `--engine "tool name"` (also accepted at `--prepare` and carried through the job file); when unknown it is `unknown`. The old "generator not yet recorded" text is no longer left behind (the Codex edition defaults to `Codex built-in image_gen`). `prompt` holds the instruction file path and its SHA-256. That is the hash of the prepared file, not proof of what the generator received (stated in `basis`); only a plain file of at most 64 KB inside the job folder is read, otherwise the hash is left empty with a `note`. `external_sends` is a **plan made at prepare time**, not a fact: it is written as `{basis, planned, actual}`. `planned` is the count taken at `--prepare` (the original, each reference, plus one for a mask; for a job drawn by the ComfyUI connector the value is updated once the picture is received: 0 when the server is on this PC (loopback), the number of images uploaded in that call for a remote (`--allow-remote`) server (it can be 0 for a new picture with no uploaded image), and `unknown` when that cannot be told) or `unknown` when the job file has no value or it is not an integer of 0 or more, and `actual` is always `unknown` because this tool cannot see what was really sent.
- `--finalize` in all three editions records `source_comparison` (original size, the size the generator produced as `generated_size`, the basis for that size as `generated_size_basis`, the final saved size as `final_size`, aspect-ratio difference in %, comparison file path). A job without an original image (a brand-new picture) has `source_comparison` set to `null` and gets neither a comparison file nor a note. With an original, it is decided in this order. (1) **Generated size**: with `--generated-image` it is that file's size (`generated_image`); otherwise with `--generated-size WIDTHxHEIGHT` it is that value (`reported`, not checked against a file); with neither, the Claude and Codex editions use the `--output` file's size (`output_file`), and the Antigravity edition records `unknown` because its `--output` is the restored file. If you give both and the sizes differ, it stops with an error. Whether to compare is decided by this generated size, not by the final saved size or the size after mask compositing. (2) If the generated size equals the original, no comparison file is made. (3) If it differs from the original, `<name>_compare.png` is made: from the `--generated-image` PNG (the picture before the restore) when you gave one, and otherwise, only when the generated size equals the `--output` file's size, from that `--output` file (in the Antigravity edition it may be the restored file, so using the picture from before the restore is guaranteed only when you pass `--generated-image`). Example: original 1600×900, `--output` 1280×720 and `--generated-size 1280x720` make a comparison file from `--output` in all three editions. (4) **`compare_note`** is written in three cases only: "generated size is unknown" when the size cannot be known; a note that the value is only as reported and unchecked when only the `--generated-size` value equals the original; and "generated image not provided" when the reported size differs from the original but also from the `--output` size, so no comparison file could be made. There is no note when a comparison file was made, when a size confirmed from a file (`--generated-image` or the `--output` file) equals the original, or when there is no original. The comparison file is the result **fitted inside the original size with its aspect ratio kept** (never stretched), gray where nothing is left, a red border around the picture and a "COMPARE ONLY" label so nobody mistakes it for the real result. The original is never overwritten. It uses Pillow, which is already required, so there is no new dependency. The Antigravity guide now tells you to pass `--engine` at finalize and describes this record.
- Edit instructions carry standard realism wording by default: neutral light (neutral color temperature, light direction of image 1 kept), no added background, skyline, distant buildings, waterfront or forest reflections or any reflection the original does not show, and building form, proportions, floor count, windows and camera fixed (changes named in the request are the exception). If `--ref-role` includes `lighting` or `mood`, or a reference has no role, only the neutral-light line changes to "within the reference purpose only". Generation instructions for brand-new images do not get it.
- Optional `--landmarks file`: one `name: x=12.5%, y=40%` line per landmark (percent of the width and height of the original image 1, not counting any padding bars added around it; in Antigravity use it only on an original that already has a supported ratio and needs no padding). They are recorded as `landmarks` in the job and put into the instruction as "keep each where it is" (a plain file of at most 64 KB, at most 40 lines; a wrong format or a value outside 0..100 is refused; needs an original image). Without the option nothing changes. The `--ref-role` behavior above is unchanged.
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
