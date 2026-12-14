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
    ("scripts/builtin_guard.py", f"{AGY_PLUGIN}/scripts/builtin_guard.py"),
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
PINNED = {
    "scripts/render_guard.py": "44c94f869b9c3e97e665bf6af45c5176f95b75b5c99bf00b0739a3c9ab18df70",
    "codex/scripts/render_guard.py": "fd1e63f4dd920d3fa61fa8c346932eea935ef6780b56364d54dafd19f3d7a219",
    "scripts/builtin_guard.py": "71db96b1bc01384e8be9c95f7c5fef93930fadbea18484608485a9efb1d26e84",
    "codex/scripts/builtin_guard.py": "995ad3735915ca57521d3d7782d9d59317ea46797dbabb049f5cf69ddae03136",
    "hooks/renderboss-hint.mjs": "441f2f9a9fcd1e3afd97596986df7dbb819cd63c5c69d320404a41621e48fbaf",
    "codex/hooks/renderboss-hint-core.mjs": "b36bc72ab76a9c060c8f095612fba2a33ac1b29f8d0020045c0dbc71ae5ce645",
}
COUNTERPART = {
    "scripts/render_guard.py": "codex/scripts/render_guard.py",
    "scripts/builtin_guard.py": "codex/scripts/builtin_guard.py",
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
