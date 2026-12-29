"""The Codex and Antigravity tests must use the helpers and scripts of their own edition.

The repository root has files of the same names, so a load by name can silently pick the root's copy, and then an
edition looks tested while the root is. Both ways this happens are tried in a fresh process per edition:
PYTHONPATH naming the repository root, and root modules already loaded before the edition's tests.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from tests.test_edition_drift import SHARED_TESTS

ROOT = Path(__file__).resolve().parents[1]

# Runs in the edition folder: loads all its test modules, then lists every value in them that comes from a file of
# this repository outside that edition (a helper, a script module, a path, or a function or class from such a file).
PROBE = r'''
import importlib, json, sys, types, unittest
from pathlib import Path

root, own = Path(sys.argv[1]).resolve(), Path.cwd().resolve()
# values that point at the root because the test is about it
ON_PURPOSE = {"test_plan_compare.py": ("_source",),  # the one shared text of this test
              "test_plugin_layout.py": ("REPO_ROOT", "CLAUDE_MANIFEST", "CODEX_MANIFEST")}  # compares the editions
if sys.argv[2] == "preloaded":
    added = [str(root), str(root / "scripts")]
    sys.path[:0] = added
    for name in ("builtin_guard", "scripts.builtin_guard", "scripts.render_guard", "tests.test_av_check",
                 "tests.test_av_check_ffmpeg"):
        importlib.import_module(name)
    for entry in added:
        sys.path.remove(entry)

loader = unittest.TestLoader()
loader.discover("tests")

def source(value):
    if isinstance(value, types.ModuleType):
        return getattr(value, "__file__", None)
    if isinstance(value, types.FunctionType):
        return value.__globals__.get("__file__")
    if isinstance(value, type):
        return getattr(sys.modules.get(value.__module__), "__file__", None)
    if isinstance(value, Path) or (isinstance(value, str) and "\n" not in value and len(value) < 500):
        return value if Path(value).is_absolute() else None
    return None

def foreign(value):
    found = source(value)
    if found is None:
        return None
    path = Path(found).resolve()
    return str(path) if path.is_relative_to(root) and not path.is_relative_to(own) else None

loaded, wrong = [], []
for name, module in list(sys.modules.items()):
    file = getattr(module, "__file__", None)
    if not file or not Path(file).resolve().is_relative_to(own / "tests"):
        continue
    loaded.append(Path(file).stem)
    for key, value in list(vars(module).items()):
        if key.startswith("__") or key in ON_PURPOSE.get(Path(file).name, ("_SHARED",)):
            continue
        for item in value if isinstance(value, (list, tuple)) else (value,):
            if foreign(item):
                wrong.append(f"{Path(file).name}: {key} -> {foreign(item)}")
# the name under which the scripts import their sibling
guard = sys.modules.get("builtin_guard")
if guard is not None and foreign(guard):
    wrong.append(f"sys.modules['builtin_guard'] -> {foreign(guard)}")
print(json.dumps({"loaded": sorted(set(loaded)), "wrong": sorted(set(wrong)), "errors": loader.errors}))
'''


class EditionPathTests(unittest.TestCase):
    def check(self, scenario: str) -> None:
        for edition, shared in SHARED_TESTS.items():
            with self.subTest(edition=edition):
                env = {key: value for key, value in os.environ.items() if key.upper() != "PYTHONPATH"}
                if scenario == "pythonpath":
                    env["PYTHONPATH"] = str(ROOT)
                done = subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", PROBE, str(ROOT), scenario],
                                      cwd=ROOT / edition, env=env, capture_output=True, text=True, encoding="utf-8",
                                      timeout=600, check=False)
                self.assertEqual(done.returncode, 0, done.stderr[-3000:])
                found = json.loads(done.stdout.splitlines()[-1])
                self.assertEqual(found["errors"], [])
                self.assertEqual({f"test_{name}" for name in shared} - set(found["loaded"]), set())
                self.assertEqual(found["wrong"], [])

    def test_editions_use_their_own_files_when_pythonpath_names_the_repository_root(self) -> None:
        self.check("pythonpath")

    def test_editions_use_their_own_files_when_root_modules_were_loaded_first(self) -> None:
        self.check("preloaded")


if __name__ == "__main__":
    unittest.main()
