"""The Codex and Antigravity tests must use the helpers and scripts of their own edition.

The repository root has files of the same names, so a load by name can silently pick the root's copy, and then an
edition looks tested while the root is. Every test file of both editions (found by the folder, not listed here) is
loaded alone in a fresh process, in both ways this happens: PYTHONPATH naming the repository root, and every root
script and test module already loaded. tests/edition_isolation.py is what keeps them apart.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EDITIONS = ("codex", "agy")

# Runs in the edition folder. argv: repository root, scenario, test file name.
PROBE = r'''
import importlib, importlib.util, json, sys, types
from pathlib import Path

root, own = Path(sys.argv[1]).resolve(), Path.cwd().resolve()
scenario, name = sys.argv[2], sys.argv[3]
if scenario == "preloaded":
    added = [str(root), str(root / "scripts")]
    sys.path[:0] = added
    for file in sorted((root / "scripts").glob("*.py")):
        importlib.import_module(file.stem)
        importlib.import_module("scripts." + file.stem)
    for file in sorted((root / "tests").glob("test_*.py")):
        sys.modules[file.stem] = importlib.import_module("tests." + file.stem)
    for entry in added:
        sys.path.remove(entry)

# the way `unittest discover -s tests` loads one file
sys.path.insert(0, str(own / "tests"))
spec = importlib.util.spec_from_file_location(Path(name).stem, own / "tests" / name)
module = sys.modules[spec.name] = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

isolation = root / "tests" / "edition_isolation.py"
spec = importlib.util.spec_from_file_location("edition_isolation", isolation)
rules = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rules)

def foreign(file):
    return rules.other_edition(file, own)  # the same judgement as the isolation itself

# 1) everything the test file holds, and what the edition's own modules in it hold (such as mod.builtin_guard)
wrong, seen = [], set()

def look(value, trail, holder=name):  # holder: the file name of the module that holds the value
    if isinstance(value, types.ModuleType):
        file = value.__dict__.get("__file__")
        if file and foreign(file):
            wrong.append(f"{trail} -> {file}")
        elif file and Path(file).resolve().is_relative_to(own) and id(value) not in seen:
            seen.add(id(value))
            for key, item in list(vars(value).items()):
                if not key.startswith("__"):
                    look(item, f"{trail}.{key}", Path(file).name)
    elif isinstance(value, (types.FunctionType, type)):
        file = value.__globals__.get("__file__") if isinstance(value, types.FunctionType) else \
            getattr(sys.modules.get(value.__module__), "__file__", None)
        if file and foreign(file):
            wrong.append(f"{trail} -> {file}")
    elif isinstance(value, (list, tuple, set, frozenset)):
        for item in value:
            look(item, trail, holder)
    elif isinstance(value, dict):
        for item in list(value.values()):
            look(item, trail, holder)
    elif isinstance(value, (str, Path)):
        text = str(value)
        # an edition loader names the root text of its own file name, and the isolation: both shared on purpose
        if text.endswith(".py") and "\n" not in text and Path(text).is_absolute() and foreign(text) \
                and Path(text).resolve() not in (isolation, root / "tests" / holder):
            wrong.append(f"{trail} -> {text}")

look(module, Path(name).stem)

# 2) what a later `import` in a test or in a script would get
scripts = own / "scripts" if (own / "scripts").is_dir() else own / "plugins" / "sodam-renderboss" / "scripts"
stems = [file.stem for file in scripts.glob("*.py")]
helpers = [file.stem for file in (own / "tests").glob("test_*.py")]
for wanted in stems + ["scripts." + stem for stem in stems] + helpers + ["tests." + stem for stem in helpers]:
    try:
        found = sys.modules.get(wanted)
        if found is None:
            found = importlib.util.find_spec(wanted)
            file = found.origin if found else None
        else:
            file = found.__dict__.get("__file__")
    except ModuleNotFoundError:
        continue
    if file and foreign(file):
        wrong.append(f"import {wanted} -> {file}")
print(json.dumps({"wrong": sorted(set(wrong))}))
'''


def probe(scenario: str, edition: str, name: str) -> subprocess.CompletedProcess[str]:
    env = {key: value for key, value in os.environ.items() if key.upper() != "PYTHONPATH"}
    if scenario == "pythonpath":
        env["PYTHONPATH"] = str(ROOT)
    return subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", PROBE, str(ROOT), scenario, name],
                          cwd=ROOT / edition, env=env, capture_output=True, text=True, encoding="utf-8",
                          timeout=600, check=False)


class EditionPathTests(unittest.TestCase):
    def test_only_the_code_folders_of_the_repository_count_as_another_edition(self) -> None:
        rules: dict[str, object] = {"__file__": str(ROOT / "tests" / "edition_isolation.py")}
        source = (ROOT / "tests" / "edition_isolation.py").read_bytes()
        exec(compile(source, rules["__file__"], "exec"), rules)  # noqa: S102 (our own file)
        other_edition = rules["other_edition"]
        packages = ".venv/Lib/site-packages/PIL/Image.py"  # where the README's .venv puts Pillow; not created here
        for edition in EDITIONS:
            for path in (packages, f"{edition}/{packages}", ".venv/Lib/site-packages", f"{edition}/scripts/x.py",
                         f"{edition}/tests/test_x.py", f"{edition}/plugins/p/scripts/x.py"):
                with self.subTest(edition=edition, kept=path):
                    self.assertFalse(other_edition(str(ROOT / path), ROOT / edition))
            with self.subTest(edition=edition, kept="outside the repository"):
                self.assertFalse(other_edition(str(ROOT.parent / "scripts" / "x.py"), ROOT / edition))
            other = "agy" if edition == "codex" else "codex"
            for path in ("", "scripts", "scripts/builtin_guard.py", "tests/test_av_check.py",
                         "claude/plugins/p/scripts/x.py", f"{other}/scripts/x.py", f"{other}/tests/test_x.py",
                         f"{other}/plugins/p/scripts/x.py"):
                with self.subTest(edition=edition, refused=path):
                    self.assertTrue(other_edition(str(ROOT / path), ROOT / edition))

    def check(self, scenario: str) -> None:
        files = [(edition, path.name) for edition in EDITIONS
                 for path in sorted((ROOT / edition / "tests").glob("test_*.py"))]
        self.assertEqual({edition for edition, _ in files}, set(EDITIONS))
        with ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
            runs = list(pool.map(lambda file: probe(scenario, *file), files))
        for (edition, name), done in zip(files, runs):
            with self.subTest(edition=edition, file=name):
                self.assertEqual(done.returncode, 0, done.stderr[-3000:])
                self.assertEqual(json.loads(done.stdout.splitlines()[-1])["wrong"], [])

    def test_editions_use_their_own_files_when_pythonpath_names_the_repository_root(self) -> None:
        self.check("pythonpath")

    def test_editions_use_their_own_files_when_root_modules_were_loaded_first(self) -> None:
        self.check("preloaded")


if __name__ == "__main__":
    unittest.main()
