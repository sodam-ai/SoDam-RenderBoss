"""Keeps the editions in this repository (Claude Code at the root, Codex in codex/, Antigravity in agy/) from
drifting apart unnoticed.

Two kinds of checks:
- SAME: files that several editions ship unchanged. They must stay byte-identical (line endings ignored).
  The Antigravity edition reuses the Claude Code edition's guard scripts and the Codex edition's hint core as
  exact copies, so a change to the original fails here until the copy is updated too.
- PINNED: files that differ on purpose (wording, default folders). Both sides are pinned by fingerprint, so a change
  on either side fails here until someone has looked at the other edition and updated the pin with a reason.
"""

from __future__ import annotations

import hashlib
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
    ("scripts/render_guard.py", f"{AGY_PLUGIN}/scripts/render_guard.py"),
    ("codex/hooks/renderboss-hint-core.mjs", f"{AGY_PLUGIN}/hooks/renderboss-hint-core.mjs"),
)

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
PINNED = {
    "scripts/render_guard.py": "39a84a2b249583f477a11120f07d42a6c1d78668c7899fb02ea9748782031128",
    "codex/scripts/render_guard.py": "405346bf204de864b256c73d79b0cae4a35700fc1c3cd69d1aad8a4c75eed75a",
    "scripts/builtin_guard.py": "7965b79549358c6936b4ebc5644bb9863028aeb117417eaf94b4067d6d754c86",
    "codex/scripts/builtin_guard.py": "20a4063fe41d7c47c0bd44a20033956c0586dec75ddc0f47c7ca5aefbb055fd9",
    "hooks/renderboss-hint.mjs": "441f2f9a9fcd1e3afd97596986df7dbb819cd63c5c69d320404a41621e48fbaf",
    "codex/hooks/renderboss-hint-core.mjs": "b36bc72ab76a9c060c8f095612fba2a33ac1b29f8d0020045c0dbc71ae5ce645",
    "agy/plugins/sodam-renderboss/scripts/builtin_guard.py": "a65d593132d1cea0902b8c65228dd6f2ff375269fe64df4cc779c334f1e5418d",
}
COUNTERPART = {
    "scripts/render_guard.py": "codex/scripts/render_guard.py",
    "scripts/builtin_guard.py": "codex/scripts/builtin_guard.py",
    "agy/plugins/sodam-renderboss/scripts/builtin_guard.py": "scripts/builtin_guard.py",
    "hooks/renderboss-hint.mjs": "codex/hooks/renderboss-hint-core.mjs",
}
COUNTERPART.update({value: key for key, value in list(COUNTERPART.items())})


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

    def test_intentionally_different_files_are_unchanged_since_last_review(self) -> None:
        for relative, pin in PINNED.items():
            with self.subTest(file=relative):
                self.assertEqual(
                    fingerprint(relative), pin,
                    f"{relative} changed. Check whether {COUNTERPART[relative]} needs the same change, "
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


if __name__ == "__main__":
    unittest.main()
