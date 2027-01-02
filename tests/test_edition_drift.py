"""Keeps the editions in this repository (Claude Code at the root, Codex in codex/, Antigravity in agy/) from
drifting apart unnoticed.

Three kinds of checks:
- SAME: files that several editions ship unchanged. They must stay byte-identical (line endings ignored).
  The Antigravity edition reuses the Claude Code edition's guard scripts and the Codex edition's hint core as
  exact copies, so a change to the original fails here until the copy is updated too.
- PINNED: files that differ on purpose (wording, default folders). Both sides are pinned by fingerprint, so a change
  on either side fails here until someone has looked at the other edition and updated the pin with a reason.
- SHARED_TESTS: tests that are the same for several editions are kept once in tests/; the editions only load them.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODEX_PLUGIN = "codex/plugins/architectural-render-guard"
AGY_PLUGIN = "agy/plugins/sodam-renderboss"

SAME = (
    ("LICENSE", "codex/LICENSE", f"{CODEX_PLUGIN}/LICENSE", f"{AGY_PLUGIN}/LICENSE"),
    ("LICENSES/MIT-upstream.txt", "codex/LICENSES/MIT-upstream.txt", f"{CODEX_PLUGIN}/LICENSES/MIT-upstream.txt",
     f"{AGY_PLUGIN}/LICENSES/MIT-upstream.txt"),
    ("requirements.txt", "codex/requirements.txt", f"{CODEX_PLUGIN}/requirements.txt",
     f"{AGY_PLUGIN}/requirements.txt"),
    ("codex/hooks/renderboss-hint-core.mjs", f"{AGY_PLUGIN}/hooks/renderboss-hint-core.mjs"),
    # R-056: retouch_check.py has no edition wording or default folder (the allowed ratios come from the sibling
    # builtin_guard.py), so the four copies are byte-identical by design.
    ("scripts/retouch_check.py", "codex/scripts/retouch_check.py", f"{CODEX_PLUGIN}/scripts/retouch_check.py",
     f"{AGY_PLUGIN}/scripts/retouch_check.py"),
    # R-057: render_gate.py is a read-only check with no edition wording: the four copies are byte-identical.
    ("scripts/render_gate.py", "codex/scripts/render_gate.py", f"{CODEX_PLUGIN}/scripts/render_gate.py",
     f"{AGY_PLUGIN}/scripts/render_gate.py"),
    # STYLE-PICK-1227: cut_compare.py (puts cuts side by side and tables the recorded mismatches) has no edition wording
    # and loads the sibling render_gate.py: the four copies are byte-identical.
    ("scripts/cut_compare.py", "codex/scripts/cut_compare.py", f"{CODEX_PLUGIN}/scripts/cut_compare.py",
     f"{AGY_PLUGIN}/scripts/cut_compare.py"),
    # AV-CHECK-A: av_check.py (sound pace numbers) has no edition wording and reads only the two files it is given:
    # the four copies are byte-identical.
    ("scripts/av_check.py", "codex/scripts/av_check.py", f"{CODEX_PLUGIN}/scripts/av_check.py",
     f"{AGY_PLUGIN}/scripts/av_check.py"),
    # RECOG-R1 PR1: plan_compare.py (numbers that compare two plan tables) has no edition wording, reads only the standard
    # input and opens no file: the four copies are byte-identical.
    ("scripts/plan_compare.py", "codex/scripts/plan_compare.py", f"{CODEX_PLUGIN}/scripts/plan_compare.py",
     f"{AGY_PLUGIN}/scripts/plan_compare.py"),
    # RB-SEND-CLEAN: send_copy.py (copies of pictures without hidden information) has no edition wording:
    # the four copies are byte-identical.
    ("scripts/send_copy.py", "codex/scripts/send_copy.py", f"{CODEX_PLUGIN}/scripts/send_copy.py",
     f"{AGY_PLUGIN}/scripts/send_copy.py"),
    # RB-FLICKER: video_steady.py (still-photo scenes, the installed Topaz stage, shimmer numbers) has no edition wording
    # and loads the sibling av_check.py: the four copies are byte-identical.
    ("scripts/video_steady.py", "codex/scripts/video_steady.py", f"{CODEX_PLUGIN}/scripts/video_steady.py",
     f"{AGY_PLUGIN}/scripts/video_steady.py"),
    # its skill: one English text for the two Codex copies. The Korean texts of Claude Code and Antigravity differ (PINNED).
    ("codex/skills/renderboss-video/SKILL.md", f"{CODEX_PLUGIN}/skills/renderboss-video/SKILL.md"),
    # MOTION-1231: video_motion.py (titles and before/after videos) has no edition wording and loads the sibling
    # video_steady.py: the four copies are byte-identical. Its English skill is one text for the two Codex copies.
    ("scripts/video_motion.py", "codex/scripts/video_motion.py", f"{CODEX_PLUGIN}/scripts/video_motion.py",
     f"{AGY_PLUGIN}/scripts/video_motion.py"),
    ("codex/skills/renderboss-motion/SKILL.md", f"{CODEX_PLUGIN}/skills/renderboss-motion/SKILL.md"),
    # THUMB-MAKE: thumb_make.py (thumbnail drafts) has no edition wording and loads the sibling video_motion.py: the
    # four copies are byte-identical. Its English skill is one text for the two Codex copies.
    ("scripts/thumb_make.py", "codex/scripts/thumb_make.py", f"{CODEX_PLUGIN}/scripts/thumb_make.py",
     f"{AGY_PLUGIN}/scripts/thumb_make.py"),
    ("codex/skills/renderboss-thumbnail/SKILL.md", f"{CODEX_PLUGIN}/skills/renderboss-thumbnail/SKILL.md"),
    # RB-INTENT: intent_page.py (the last page) has no edition wording and loads the sibling thumb_make.py: the four
    # copies are byte-identical. Its English skill is one text for the two Codex copies.
    ("scripts/intent_page.py", "codex/scripts/intent_page.py", f"{CODEX_PLUGIN}/scripts/intent_page.py",
     f"{AGY_PLUGIN}/scripts/intent_page.py"),
    ("codex/skills/renderboss-intent/SKILL.md", f"{CODEX_PLUGIN}/skills/renderboss-intent/SKILL.md"),
)

# RB-SIZE: a test that is the same for several editions is written once, in tests/. An edition that runs it has a file
# of the same name that holds only this loader, so every edition still runs all of it and the text is stored once.
SHARED_TEST_LOADER = '''"""The same tests as tests/<this file name> at the repository root, run against this edition (one text, not three)."""
from pathlib import Path

_ROOT_TESTS = Path(__file__).resolve().parents[2] / "tests"
_ISOLATE, _SHARED = _ROOT_TESTS / "edition_isolation.py", _ROOT_TESTS / Path(__file__).name
exec(compile(_ISOLATE.read_bytes(), str(_ISOLATE), "exec"))  # noqa: S102 (our own file)
exec(compile(_SHARED.read_bytes(), str(_SHARED), "exec"))  # noqa: S102 (our own file)
'''
SHARED_TESTS = {
    "codex": (
        "av_check", "av_check_compare", "av_check_ffmpeg", "av_check_sheet", "cut_compare", "intent_page",
        "manifest_prompt", "mask_blend", "photo_style", "references", "render_gate", "render_gate_contract", "render_gate_unseen", "retouch_check",
        "review6_notices", "send_copy", "send_summary", "space", "thumb_make", "unseen_wording", "video_check",
        "video_motion", "video_steady",
    ),
    "agy": (
        "av_check", "av_check_compare", "av_check_ffmpeg", "av_check_sheet", "cut_compare", "intent_page",
        "manifest_prompt", "mask_blend", "photo_style", "references", "render_gate", "render_gate_contract",
        "render_gate_unseen", "retouch_check", "review6_notices", "send_copy", "space", "thumb_make",
        "unseen_wording", "video_check", "video_motion", "video_steady",
    ),
}

# Differ on purpose. Reason: the Claude edition names "the tool the user chose" and writes to outputs/renderboss,
# the Codex edition names its built-in image_gen and writes to outputs/architectural-render-guard (2026-12-11 diff:
# 23 and 18 changed lines, labels and defaults only). 2026-12-12: both editions got the same reviewed change to
# render_guard.py (ensure_pillow) and builtin_guard.py (create_new: --prepare / --verify cannot overwrite each other),
# so only the pins moved, not the differences. 2026-12-14: both render_guard.py got the same reviewed change
# (claimed_outputs: --finalize refuses a link whose target is missing), so again only the pins moved.
# Later the same day both got one more reviewed change (preview, --preview-only and --prepare refuse a preview path
# that is a link whose target is missing): only the pins moved.
# The hint hooks differ in shape: Claude has one entry file, Codex splits a host-neutral core from its adapter.
# 2026-12-15: both guards now verify file identity before cleanup. Edition labels and defaults still differ.
# 2026-12-17: R-042 (G01) added recovery hints for missing --output images and preview filename collisions in both editions.
# 2026-12-17: R-042 (G13) AGY builtin_guard.py now rejects 21:9, 4:5, 5:4 for --aspect-ratio and suggests the closest of the 7 AGY-supported ratios (16:9, 3:4, 4:3); moved from SAME to PINNED.
# 2026-12-17: R-043 AGY render_guard.py --list-formats lists only the 7 AGY-supported ratios (plus the nearest supported ratio
# for 21:9, 4:5, 5:4); moved from SAME to PINNED. The Claude and Codex render_guard.py files are unchanged.
# 2026-12-17: R-044 all three editions got the same reviewed change in builtin_guard.py and render_guard.py (--ref-role and related
# options, references[] in job.json and manifest); edition labels and defaults still differ, so only the pins moved.
# 2026-12-18: R-047 all three editions got the same reviewed change (--engine, --landmarks, standard realism wording in edit prompts; manifest engine, prompt,
# external_sends and source_comparison with a fitted compare file); edition labels and defaults still differ, so only the pins moved.
# 2026-12-18: R-047 rework 1: same reviewed change in all three (read limits for prompt and landmark files, planned-not-actual external_sends,
# generated_size apart from final_size, normalised roles, claimed files written through the open file); edition labels and defaults still differ, so only the pins moved.
# 2026-12-18: R-047 rework 2: same reviewed change in all three (claimed files written in one go with the file identity kept before the write,
# --generated-image for the compare file); edition labels and defaults still differ, so only the render_guard.py pins moved.
# 2026-12-18: R-048: same reviewed change in all three (compare_note when a reported --generated-size merely equals the original size);
# edition labels and defaults still differ, so only the render_guard.py pins moved.
# 2026-12-18: R-050: only the Antigravity render_guard.py changed (--print-agy-handoff prints the user's next steps; Claude and Codex have no such option).
# 2026-12-18: R-050 rework 1: Antigravity render_guard.py only (ensure_pillow refuses --init with another action before any pip install; the handoff pads edits, prints PowerShell single-quoted commands and argv lists).
# 2026-12-18: R-050 rework 2: Antigravity render_guard.py only (one build_parser() with allow_abbrev=False replaces the hand scan of argv; ensure_pillow parses first and only a valid standalone --init may start pip).
# 2026-12-18: R-050 rework 3: Antigravity render_guard.py only (--init is a closed set: parse_arguments() refuses any other option except --no-install, judged on the parsed result against defaults, before and after Pillow is installed).
# 2026-12-18: R-050 rework 4: Antigravity render_guard.py only (the --init closed set reads the raw argv tokens: with the exact token --init only --init, --no-install and -h/--help may appear; one shared function before and after the Pillow install; the default-value comparison is gone).
# 2026-12-18: R-051: Claude and Codex render_guard.py got the same reviewed change (--summarize-sends read-only manifest summary, closed_set_refused shared before and after the Pillow install, allow_abbrev=False); the Antigravity render_guard.py is unchanged on purpose.
# 2026-12-18: R-051 rework 1: Claude and Codex render_guard.py only, the same change (--summarize-sends does not follow links or junctions, checks the open handle, caps the read, reports listing errors and complete=false, refuses an empty folder, survives deep JSON); the Antigravity render_guard.py is unchanged.
# 2026-12-18: R-051 rework 2: Claude and Codex render_guard.py only, the same change (one normalize_path and one containment comparison for the root and the open file, an unknown file location is a read failure, planned counts above 1,000,000 are unknown); the Antigravity render_guard.py is unchanged.
# 2026-12-18: R-051 rework 3: Claude and Codex render_guard.py only, the same change (path-text comparison and normalize_path removed: an open file is inside the folder when the folder is among its parents by file identity; --limit digits are counted on the text); the Antigravity render_guard.py is unchanged.
# 2026-12-18: R-051 rework 4: Claude and Codex render_guard.py only, the same change (climbing the parents uses a stat that answers None on OSError/ValueError, so a parent above an extended UNC share on Python 3.10 means folder not reached); the Antigravity render_guard.py is unchanged.
# 2026-12-18: R-052: Claude and Codex render_guard.py only, the same change (the exit-2 text of --summarize-sends no longer repeats the typed path: an unreadable start-folder identity and other system errors are named by cause and error type); the Antigravity render_guard.py is unchanged.
# 2026-12-18: R-052 rework 1: Claude and Codex render_guard.py only, the same change (a dedicated SummaryRefusal class for fixed sentences, every other exception named by type only, a SummaryParser that never echoes typed values; first R-052 note: the exit-2 text of --summarize-sends no longer repeats the typed path: an unreadable start-folder identity and other system errors are named by cause and error type); the Antigravity render_guard.py is unchanged.
# 2026-12-18: R-052 rework 2: Claude and Codex render_guard.py only, the same change (one exit for every refusal when the command line contains --summarize-sends or any prefix of it; unreadable[].reason is a closed code, never exception text); the Antigravity render_guard.py is unchanged.
# 2026-12-18: R-052 rework 3: Claude and Codex render_guard.py only, the same change (SafeParser scrubs every typed value from argparse errors in all modes via scrub_arguments; summary_mode is only a convenience for a fixed sentence); the Antigravity render_guard.py is unchanged.
# 2026-12-18: R-052 rework 4: Claude and Codex render_guard.py only, the same change (SafeParser.error throws the argparse text away and prints one fixed sentence plus the parser's own option names in every mode; the cleaning code scrub_arguments is deleted); the Antigravity render_guard.py is unchanged.
# 2026-12-23: R-065: hooks/renderboss-hint.mjs only (the entry check also compares real paths, so the hook runs through a junction or a symlink); the Codex and Antigravity hook entries call main() directly and have no such check.
# 2026-12-31: RB-HINT-VIDEO: hooks/renderboss-hint.mjs and codex/hooks/renderboss-hint-core.mjs, the same judgment added to both (a request about a shimmering building video gets a hint to the renderboss-video skill); the two hint sentences differ by edition on purpose (Claude Code writes the instruction sheet and checks, Codex makes the video); rework RB-HINT-VIDEO-1: both judge by what the request is for (fix an existing cut vs a new video or another target).
# 2026-12-31: RB-HINT-VIDEO rework 2: the same two files, the same change to both (the video hint needs positive evidence: the complaint reported or its fix asked, or a still cut from one photo asked for; a word that only describes is silent).
# 2026-12-31: RB-HINT-VIDEO rework 3: the same two files, the same change to both (scope narrowed: the still-cut-from-one-photo path is removed; a new video that is asked for or a refused fix is silent)
# 2027-01-01: RB-HINT-VIDEO rework 4: the same two files, the same change to both (the two refusals are removed: the hook picks the topic only, and the hint states when to follow it)
# 2026-12-25: R-072: builtin_guard.py and render_guard.py of all editions, the same change applied by hand (--space interior|exterior on --prepare; leaving it out writes the same instruction as before, checked by tests/test_space.py).
# 2026-12-26: AGY-GLOBAL: the hint judgment of all editions, the same change (IT "architecture" and "건설적" no longer count as building words, because a
# global install sees every folder). The Antigravity core stays byte-identical to the Codex one.
# 2026-12-26: AGY-GLOBAL review (RB-AGY-GLOBAL-1): the same change in all editions (an IT word followed by a building word stays a building name; "security architecture" is IT).
# 2026-12-26: AGY-GLOBAL compatibility round 2: the same change in all editions ("architecture of our <IT word>" and "<IT word>'s architecture" are IT design too).
# 2026-12-26: RB-AGY-GLOBAL-4: the same narrowing in all editions ("of our|my <IT word>" and "our <IT word>'s" only at the end of a clause).
# 2026-12-26: REVIEW6-1226: same reviewed change in all three builtin_guard.py and render_guard.py (--prepare says which
# reference roles are missing and whether the light descriptions disagree; --finalize says whether the result is smaller
# than the source); edition labels and defaults still differ, so only the pins moved.
# 2026-12-26: REVIEW6-1226 follow-up: same reviewed change in all three builtin_guard.py (a view outside, or indoors and
# outdoors named together, is never a clear light conflict); only the pins moved.
# 2026-12-27: REVIEW6-1226 follow-up 2: same reviewed change in all three builtin_guard.py (a light conflict is clear only
# when the texts are bare lists of light words; the word list for views outside is gone); only the pins moved.
# 2026-12-27: RB-LIVE-0150: the same change in all editions (hint: real-photo wording next to a room or building word,
# a picture used in a video later is not video work when the request says real photo and names no video work;
# builtin_guard.py: missing references are also warned on stderr).
# 2026-12-27: MOVE-1227: the same change applied by hand in all three builtin_guard.py and render_guard.py (a job file
# outside the folder it was written in stops before anything is read; job_dir, --check-job; a next step after system
# errors and a missing input picture). Antigravity also checks in --print-agy-handoff. Only the pins moved.
# 2026-12-27: MOVE-1227-FIX2: same change in all three builtin_guard.py (one message for a job folder that is not
# confirmed, with no cause named); only the pins moved.
PINNED = {
    # 2026-12-29 RB-SEND-CLEAN: render_guard.py of every edition, the same hand-applied change: --prepare hands over
    # only copies without hidden information (send_copy.py), --send-copy makes them without a job, previews drop a
    # JPEG comment. Antigravity also refuses to hand over a reference that is not such a copy. Only the pins moved.
    # 2026-12-27 STYLE-PICK-1227: builtin_guard.py and render_guard.py of every edition got the same hand-applied
    # change (--photo-style: two wordings, a notice to ask the user when it is missing, the value in the job and
    # manifest). Hook files did not change.
    # FIX1: the agy parser is also built before Pillow is installed, so its --photo-style choices come from `guard`.
    # FIX2: builtin_guard.py of every edition, same hand-applied change: with a photo style the instruction says once
    # what may change outside (no line forbids what another allows). Without a style the bytes are unchanged.
    # 2026-12-28 PHOTO-FIRST-FIX-1228: builtin_guard.py and render_guard.py of every edition, the same hand-applied
    # change: photo_first keeps the design of furniture and fixtures and adds no object (an asked change comes first),
    # with its own Avoid ending; the question and --help say a generator may not follow. keep_objects is unchanged to
    # the letter (tests/test_photo_style.py). The differences between the editions did not move.
    # PHOTO-FIRST-FIX-1228 rework 1: the same hand-applied change in all three editions (photo_first prints every direct
    # request above the standard rules and says once that it wins; its own camera line keeps the framing; --space help
    # points at the photo style rules). keep_objects is unchanged to the letter.
    # 2026-12-28 MASK-BLEND-1228: render_guard.py of every edition, the same hand-applied change: the local merge of a
    # masked edit matches the colours to the surroundings and mixes the outermost pixels (tests/test_mask_blend.py).
    # Protected pixels stay as they were. The differences between the editions did not move.
    # Rework: a thin part joined to a wide area is not mixed either, and a skipped share is rounded down.
    # 2026-12-29 RB-SEND-CLEAN rework 1: the same hand-applied change in all three editions: --check-job refuses
    # anything but the copies --prepare made, --send-copy takes --mask, and a --prepare that fails late removes
    # what it made. AGY: the handoff uses the same check and pads into the folder of copies. The differences
    # between the editions did not move.
    # 2026-12-30 RB-SEND-CLEAN rework 2: render_guard.py of all three editions, the same hand-applied change: a failed
    # --prepare removes only the files that run made (previews are claimed, copies are matched by file identity) and the
    # job lists every attachable file with its hash in send_files. AGY only: --prepare pads the checked first copy and
    # the handoff attaches exactly the listed files. The differences between the editions did not move.
    # 2026-12-30 RB-SEND-CLEAN rework 3, AGY only: --check-job and the handoff stop an edit whose restore note
    # (input_padded.pad.json, read later by unpad) is missing, unreadable or not this job's. The other editions have
    # no padding step, so there is nothing to apply to them.
    # 2026-12-30 RB-PROPS: builtin_guard.py of every edition, the same hand-applied change (third photo style
    # real_products; keep_objects and photo_first instructions unchanged to the letter, tests/test_photo_style.py);
    # render_guard.py of every edition: the --photo-style help text only. The differences between the editions did
    # not move.
    # RB-PROPS rework 4: builtin_guard.py of every edition, the same hand-applied change (one more real_products
    # line: a request lifts neither the cut-out ban nor the window, floor and building counts).
    # RB-PROPS rework 5: builtin_guard.py and render_guard.py of every edition, the same hand-applied change (real_products
    # jobs list what no request lifts in request_limits and keep the --avoid text as user_avoid, which the manifest
    # repeats). The instruction text of every style and the differences between the editions did not change.
    "scripts/render_guard.py": "60bcf43a48ada8417abd8d0dc619e260266d347cb43b418dac453394226d7125",
    "codex/scripts/render_guard.py": "eaed819644a03a589459e3be4b551f218abbf9fd31542c2db646b1f9976eebc6",
    "scripts/builtin_guard.py": "5222da65a211f30cd9ef65279f082745362497dffc057fbe1d7ec3073c7d18d3",
    "codex/scripts/builtin_guard.py": "8c91a94168ab7946fb11b219caa667f752b8fece8b064539d91dc36716dc142a",
    "hooks/renderboss-hint.mjs": "603de9e734f0d34bc8e6529a1e71c11245472ec576a8a0d786a5d7280a9a104a",
    "codex/hooks/renderboss-hint-core.mjs": "ac902930d6b1898941bec59795bd1c03d76c63ae2c18dccc3bbb3d9290709a82",
    "agy/plugins/sodam-renderboss/scripts/builtin_guard.py": "b72844906658af0c6472fafe0ea122944721e5b0dd03414600ce3564d4996dd5",
    "agy/plugins/sodam-renderboss/scripts/render_guard.py": "9b4c9f863d17e5ef9eeb8d022267b5b0f175154011ea5a20c33eb2c52a2cb974",
    # RB-FLICKER rework 1: the video skill. Claude Code only writes the instruction sheet, checks and measures (making
    # and converting go to Codex or Antigravity); the Antigravity copy runs the commands itself. The rest is one text.
    "skills/renderboss-video/SKILL.md": "469d7777564c6cb51b595ad439a5256998d062d35607ac1268cf334b2baffe05",
    "agy/plugins/sodam-renderboss/skills/renderboss-video/SKILL.md":
        "281fb91a93a5c0d4933aad203a7d0db8e5e32b8c8c7e9667243853b44a9ace2a",
    # MOTION-1231: the motion skill, split the same way: Claude Code writes the instruction sheet and runs only the
    # check that makes nothing; the Antigravity copy runs the commands itself. The rest is one text.
    # RB-MOTION-1231-1: the same added line in all five: when a title is refused (too tall, picture too small).
    # RB-INTENT: both gained the `frames` section; Claude Code runs it, as it only makes checking pictures.
    "skills/renderboss-motion/SKILL.md": "a1d88d960451cd1f7a8344e1fdaa25acafbe6b4ba8ed4b171d245ef676426405",
    "agy/plugins/sodam-renderboss/skills/renderboss-motion/SKILL.md":
        "c2e50615f3d7506dfade0759681849d9816cab78271445392e37c06e6d376352",
    # THUMB-MAKE: the thumbnail skill, split the same way: Claude Code writes the instruction sheet and runs only the
    # check that makes nothing; the Antigravity copy runs the command itself. The rest is one text.
    # RB-THUMB-MAKE-2: the font line changed in all five (only the exact SIL OFL 1.1 notice is accepted).
    "skills/renderboss-thumbnail/SKILL.md": "2336a947bcb2418e5ed0d762cc7acad850e51eabd42b96e8b79d3b29c1593752",
    "agy/plugins/sodam-renderboss/skills/renderboss-thumbnail/SKILL.md":
        "0fe2b90da81e8b93c6cae0e2bb6ced595df2fc0af9a969067bd418c6aa45ba91",
    # RB-INTENT: both explain which results allow a note; only Claude Code hands off the checked snapshot.
    # RB-LINES: both gained the same section: the line drawing is a PNG, or coordinates in the record, or absent.
    "skills/renderboss-intent/SKILL.md": "4f175f2f33fe0c9ca21c7c96eae7879f86ff0acd389693cdab23f9f1493c2e11",
    "agy/plugins/sodam-renderboss/skills/renderboss-intent/SKILL.md":
        "38f0abb854aa094b851e09bf7f1797fcad7d6bcce2368abdb32d78aa8a4efc2f",
}
COUNTERPART: dict[str, tuple[str, ...]] = {
    "skills/renderboss-intent/SKILL.md": ("agy/plugins/sodam-renderboss/skills/renderboss-intent/SKILL.md",),
    "agy/plugins/sodam-renderboss/skills/renderboss-intent/SKILL.md": ("skills/renderboss-intent/SKILL.md",),
    "skills/renderboss-thumbnail/SKILL.md": ("agy/plugins/sodam-renderboss/skills/renderboss-thumbnail/SKILL.md",),
    "agy/plugins/sodam-renderboss/skills/renderboss-thumbnail/SKILL.md": ("skills/renderboss-thumbnail/SKILL.md",),
    "skills/renderboss-motion/SKILL.md": ("agy/plugins/sodam-renderboss/skills/renderboss-motion/SKILL.md",),
    "agy/plugins/sodam-renderboss/skills/renderboss-motion/SKILL.md": ("skills/renderboss-motion/SKILL.md",),
    "skills/renderboss-video/SKILL.md": ("agy/plugins/sodam-renderboss/skills/renderboss-video/SKILL.md",),
    "agy/plugins/sodam-renderboss/skills/renderboss-video/SKILL.md": ("skills/renderboss-video/SKILL.md",),
    "scripts/render_guard.py": (
        "codex/scripts/render_guard.py",
        "agy/plugins/sodam-renderboss/scripts/render_guard.py",
    ),
    "codex/scripts/render_guard.py": (
        "scripts/render_guard.py",
        "agy/plugins/sodam-renderboss/scripts/render_guard.py",
    ),
    "agy/plugins/sodam-renderboss/scripts/render_guard.py": (
        "scripts/render_guard.py",
        "codex/scripts/render_guard.py",
    ),
    "scripts/builtin_guard.py": (
        "codex/scripts/builtin_guard.py",
        "agy/plugins/sodam-renderboss/scripts/builtin_guard.py",
    ),
    "codex/scripts/builtin_guard.py": (
        "scripts/builtin_guard.py",
        "agy/plugins/sodam-renderboss/scripts/builtin_guard.py",
    ),
    "agy/plugins/sodam-renderboss/scripts/builtin_guard.py": (
        "scripts/builtin_guard.py",
        "codex/scripts/builtin_guard.py",
    ),
    "hooks/renderboss-hint.mjs": ("codex/hooks/renderboss-hint-core.mjs",),
    "codex/hooks/renderboss-hint-core.mjs": ("hooks/renderboss-hint.mjs",),
}


def fingerprint(relative: str) -> str:
    return hashlib.sha256((ROOT / relative).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


class EditionDriftTests(unittest.TestCase):
    def test_shared_files_are_identical_in_every_edition(self) -> None:
        for group in SAME:
            first = fingerprint(group[0])
            for other in group[1:]:
                with self.subTest(file=other):
                    self.assertEqual(fingerprint(other), first,
                                     f"{other} differs from {group[0]}; copy the original over it")

    def test_shared_tests_are_loaded_by_the_editions_not_copied(self) -> None:
        for edition, names in SHARED_TESTS.items():
            for name in names:
                relative = f"{edition}/tests/test_{name}.py"
                with self.subTest(file=relative):
                    self.assertTrue((ROOT / "tests" / f"test_{name}.py").is_file())
                    self.assertEqual((ROOT / relative).read_bytes().replace(b"\r\n", b"\n"), SHARED_TEST_LOADER.encode(),
                                     f"{relative} must stay the loader; change tests/test_{name}.py instead")

    def test_intentionally_different_files_are_unchanged_since_last_review(self) -> None:
        for relative, pin in PINNED.items():
            with self.subTest(file=relative):
                self.assertEqual(
                    fingerprint(relative), pin,
                    f"{relative} changed. Check whether {', '.join(COUNTERPART[relative])} needs the same change, "
                    "then update its pin in tests/test_edition_drift.py.",
                )

    def test_codex_marketplace_at_the_root_points_into_codex_folder(self) -> None:
        market = json.loads((ROOT / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8"))
        manifest = json.loads((ROOT / CODEX_PLUGIN / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(len(market["plugins"]), 1)
        entry = market["plugins"][0]
        # Names installed users already have: changing them would orphan their install.
        self.assertEqual(market["name"], "architectural-render-guard")
        self.assertEqual(entry["name"], "architectural-render-guard")
        self.assertEqual(entry["name"], manifest["name"])
        self.assertEqual(entry["source"], {
            "source": "git-subdir",
            "url": "https://github.com/sodam-ai/SoDam-RenderBoss.git",
            "path": f"./{CODEX_PLUGIN}",
            "ref": "main",
        })
        self.assertFalse((ROOT / "codex" / ".agents" / "plugins" / "marketplace.json").exists(),
                         "a second Codex marketplace file inside codex/ would point Codex at the old place")


    def test_render_gate_contract_wording_is_the_same_in_every_edition(self) -> None:
        # The four render_gate.py copies are byte-identical (SAME above). This test states the
        # point of that rule on its own: the error and guidance sentences a user reads must not
        # differ between editions, even if one copy is ever moved to PINNED for another reason.
        copies = ("scripts/render_gate.py", "codex/scripts/render_gate.py",
                  f"{CODEX_PLUGIN}/scripts/render_gate.py", f"{AGY_PLUGIN}/scripts/render_gate.py")
        loaded = []
        for index, relative in enumerate(copies):
            spec = importlib.util.spec_from_file_location(f"_contract_copy_{index}", ROOT / relative)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            help_text = io.StringIO()
            with contextlib.redirect_stdout(help_text), self.assertRaises(SystemExit):
                module.build_parser().parse_args(["--help"])
            loaded.append((relative, module, help_text.getvalue()))
        first_path, first, first_help = loaded[0]
        self.assertTrue(first.SENTENCES, "SENTENCES must not be empty")
        for relative, module, help_text in loaded[1:]:
            with self.subTest(file=relative, against=first_path):
                self.assertEqual(module.SENTENCES, first.SENTENCES)
                self.assertEqual(module.USAGE_SENTENCE, first.USAGE_SENTENCE)
                self.assertEqual(module.EXAMPLES, first.EXAMPLES)
                self.assertEqual(module.__doc__, first.__doc__)
                self.assertEqual(help_text, first_help)

    def test_root_builtin_guard_counterparts_include_both_codex_and_agy(self) -> None:
        targets = COUNTERPART["scripts/builtin_guard.py"]
        self.assertIsInstance(targets, tuple)
        self.assertIn("codex/scripts/builtin_guard.py", targets)
        self.assertIn("agy/plugins/sodam-renderboss/scripts/builtin_guard.py", targets)

if __name__ == "__main__":
    unittest.main()
