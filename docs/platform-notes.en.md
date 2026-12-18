# Platform notes (Windows-only parts and macOS checks)

[한국어](platform-notes.md) · [Root guide](../README.en.md)

> Basis: main `a1390ed` (2026-12-18, v0.4.4). This is a **static note** made by reading the code. It is not a macOS run result, and this project has only been tested on Windows 11.

The places that differ by operating system are spread over several files, so they are collected here. Line numbers are those of the commit above and may shift when files change, so look the function up by name.

## 1. Operating-system branches in the code

| What it does | Where | Current behavior | What to check on macOS or Linux |
|---|---|---|---|
| Delete a file only after confirming it is the same file | function `same_output()`: `scripts/builtin_guard.py:466–471`, `codex/scripts/builtin_guard.py:468–473`, `agy/plugins/sodam-renderboss/scripts/builtin_guard.py:472–477` | Refuses when the file number (`st_ino`) is missing or 0. On `os.name == "nt"` (Windows) the change-time (`st_ctime_ns`) comparison is skipped; elsewhere it is compared too. | On file systems with different numbers or change times (for example network drives), check that it only fails toward leaving the file alone (the safe side) |
| Same-file check in the ComfyUI connector | function `_same_temporary_file()`: `scripts/comfy_connector.py:373–378` | Same rule as above | Same as above |
| Same-file check in the AGY ratio tool | function `_unlink_if_same_file()`: `agy/plugins/sodam-renderboss/scripts/agy_ratio.py:139–144` | Same rule as above | Same as above |
| Detecting links (symlinks and junctions) | function `_is_link_like()`: `agy/install.py:44–53` | Besides symlink checks, conditionally reads the Windows junction (reparse point) attribute. | On macOS only the symlink and parent-path checks apply, so check that both are refused |
| Codex hint hook command | `codex/hooks/hooks.json:8–9`, `codex/plugins/architectural-render-guard/hooks/hooks.json:8–9` | The plain `command` uses a forward-slash path; `commandWindows` is a separate Node expression. | On macOS check that the plain `command` also runs for paths with spaces |

## 2. Automated tests and developer scripts

| What it does | Where | Why it is Windows-only | macOS counterpart |
|---|---|---|---|
| Automated test (CI) environment | `.github/workflows/tests.yml:22,32–35,59,78` | `windows-latest`, `core.autocrlf true`, `Scripts/python.exe` in the virtual environment | To add macOS tests, create a separate runner setup and use `bin/python`. |
| File-system tests | `tests/test_hook.py:164`, `agy/tests/test_install.py:71,531,546` | `fsutil` (case-sensitivity setting), `_winapi.CreateJunction` (creating a junction) | macOS has volumes that differ in case sensitivity; review them separately |
| Windows error-number tests | `agy/tests/test_agy_ratio.py:63–72`, `agy/tests/test_install.py:39–48`, `codex/tests/test_builtin_guard.py:20–29` | Uses the `winerror` number to decide whether to skip when links cannot be created | Keep a separate decision for POSIX permission and unsupported errors |
| Long-path prefix test | `tests/test_robustness.py:636` | The `\\?\` prefix is Windows-only (used only when `os.name == "nt"`) | Not applicable |
| Developer publishing script | `codex/scripts/publish.ps1` | PowerShell script, backslash paths, cache location | Ordinary users do not use it. A macOS version has to be written separately around CODEX_HOME and the home path, and the safety checks must not be removed. |

## 3. Windows-based instructions in the documents

- The install and run examples in the three READMEs are for PowerShell. On macOS, read them with `python3` and the virtual environment's `bin/` path. That conversion has not been verified in these documents.
- The `C:/` and `D:/` paths, `.cmd` and `cmd /c` in the tests only imitate fake executables and do not point at real install paths.

## 4. Keep the copy rules

- The root (Claude edition) ↔ AGY edition and the Codex edition ↔ Codex bundle (`codex/plugins/…`) keep the same file in two places. Changing only one fails `tests/test_edition_drift.py` and `agy/tests/test_plugin_layout.py`.
- Files that differ on purpose (`PINNED`) are fixed by fingerprint. When you change a file in the tables above for a platform reason, check whether the other edition needs the same change, write the reason in the comment, then update the fingerprint.
- The root and the Codex edition are never copied onto each other. If the same change is needed, make it by hand in each edition.

## 5. First things to try on macOS (all unverified)

1. Run `python3 -B -X utf8 -m unittest discover -s tests -t .` at the repository root, and `python3 -B -X utf8 -m unittest discover -s tests` in `codex/` and in `agy/`. See whether the `winerror`, junction and `fsutil` tests are skipped and whether anything fails.
2. See whether the "same file" tests of section 1 pass (where the file-number and change-time rules apply differently).
3. See whether the Codex hint hook's plain `command` runs for paths with spaces and whether the forward-slash paths in `hooks.json` are right.
4. Run install, update, uninstall and symlink refusal of `agy/install.py` in a temporary project folder.
