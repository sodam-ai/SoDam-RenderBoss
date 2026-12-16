# SoDam RenderBoss changelog

[한국어](CHANGELOG.md) · [Full update history](README.en.md)

Each entry lists the versions of all three editions on the date of the change.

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
