"""R-051: read-only `--summarize-sends <folder> [--limit N]` and the closed option lists (--init, --summarize-sends)."""

from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar
from unittest import mock

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"


def _own(name: str):
    """This edition's script <name>, by path, under the name the scripts use for each other."""
    path = SCRIPT_DIR / f"{name}.py"
    module = sys.modules.get(name)
    if module is None or Path(getattr(module, "__file__", None) or "").resolve() != path:
        spec = importlib.util.spec_from_file_location(name, path)
        module = sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


_own("builtin_guard")  # render_guard imports its sibling by this name
render_guard = _own("render_guard")
SCRIPT = SCRIPT_DIR / "render_guard.py"
MISSING = "r051_no_such_module"


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), *args],
                          capture_output=True, text=True, encoding="utf-8", check=False)


def manifest(planned: object = 2, actual: object = "unknown") -> str:
    return json.dumps({"external_sends": {"basis": "x", "planned": planned, "actual": actual}})


def snapshot(folder: Path) -> dict[str, tuple[int, int]]:
    return {str(p.relative_to(folder)): (p.stat().st_size, p.stat().st_mtime_ns) for p in sorted(folder.rglob("*")) if p.is_file()}


class SendSummaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.root = Path(self._folder.name) / "결과 폴더"
        (self.root / "a" / "b").mkdir(parents=True)

    def write(self, relative: str, text: str) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_it_adds_up_the_manifests_below_the_folder_and_lists_what_it_cannot_read(self) -> None:
        self.write("one_manifest.json", manifest(2))
        self.write("a/two_attempt2_manifest.json", manifest(3))
        self.write("a/b/THREE_MANIFEST.JSON", manifest(0, "unknown"))
        self.write("a/b/unknown_manifest.json", manifest("unknown"))
        self.write("a/b/known_manifest.json", manifest(1, 0))
        self.write("a/no_record_manifest.json", json.dumps({"x": 1}))
        self.write("a/broken_manifest.json", "{not json")
        self.write("a/list_manifest.json", "[1, 2]")
        self.write("a/job.json", manifest(99))           # not a manifest by name
        self.write("a/manifest.txt", manifest(99))       # not json
        (self.root / "image.png").write_bytes(b"\x89PNG not touched")
        before = snapshot(self.root)
        done = run("--summarize-sends", str(self.root))
        self.assertEqual(done.returncode, 0, done.stderr)
        result = json.loads(done.stdout)
        self.assertEqual(result["planned_total"], 2 + 3 + 0 + 1)
        self.assertEqual(result["manifest_count"], 6)
        self.assertEqual(result["planned_unknown_count"], 1)
        self.assertEqual(result["actual_unknown_count"], 4)
        self.assertEqual(result["actual_other_count"], 1)
        self.assertEqual(result["no_record_count"], 1)
        self.assertEqual(result["manifests_found"], 8)
        self.assertEqual(sorted(item["file"] for item in result["unreadable"]), ["a/broken_manifest.json", "a/list_manifest.json"])
        self.assertEqual(result["warnings"], [])
        self.assertIs(result["read_only"], True)
        self.assertEqual(snapshot(self.root), before, "nothing was created, changed or removed")

    def test_over_the_limit_only_warns_and_still_exits_zero(self) -> None:
        for number in range(5):
            self.write(f"m{number}_manifest.json", manifest(1))
        done = run("--summarize-sends", str(self.root), "--limit", "2")
        self.assertEqual(done.returncode, 0, done.stderr)
        result = json.loads(done.stdout)
        self.assertEqual((result["manifest_count"], result["manifests_found"], result["limit"], result["planned_total"]), (2, 5, 2, 2))
        self.assertEqual(len(result["warnings"]), 1)
        self.assertIn("limit reached", result["warnings"][0])
        done = run("--limit=5", f"--summarize-sends={self.root}")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout)["warnings"], [])

    def test_bad_limits_and_folders_are_refused_cleanly(self) -> None:
        for args in (["--summarize-sends", str(self.root), "--limit", "0"], ["--summarize-sends", str(self.root), "--limit", "-3"],
                     ["--summarize-sends", str(self.root), "--limit", "x"], ["--summarize-sends", str(self.root / "missing")],
                     ["--summarize-sends", str(self.write("file.txt", "x"))], ["--limit", "3"], ["--summarize-sends"]):
            with self.subTest(args=args):
                done = run(*args)
                self.assertEqual(done.returncode, 2)
                self.assertNotIn("Traceback", done.stderr)

    def test_big_files_and_links_are_listed_not_read(self) -> None:
        big = self.write("big_manifest.json", " " * (render_guard.SUMMARY_MAX_BYTES + 1))
        self.assertTrue(big.is_file())
        result = render_guard.summarize_sends(self.root)
        self.assertEqual([item["file"] for item in result["unreadable"]], ["big_manifest.json"])
        target = self.write("target_manifest.json", manifest(7))
        link = self.root / "a" / "link_manifest.json"
        try:
            os.symlink(target, link)
        except (OSError, NotImplementedError):
            self.skipTest("symbolic links cannot be made here")
        result = render_guard.summarize_sends(self.root)
        self.assertEqual(result["planned_total"], 7, "the link was not followed")
        self.assertIn("a/link_manifest.json", [item["file"] for item in result["unreadable"]])

    def test_it_never_sends_or_runs_anything(self) -> None:
        self.write("m_manifest.json", manifest(1))
        with mock.patch.object(render_guard.subprocess, "run", side_effect=AssertionError("ran a command")), \
                mock.patch.object(render_guard.subprocess, "check_call", side_effect=AssertionError("ran a command")), \
                mock.patch.object(render_guard.subprocess, "Popen", side_effect=AssertionError("ran a command")):
            self.assertEqual(render_guard.summarize_sends(self.root)["planned_total"], 1)

    # ---- the closed lists, checked from the parser's own action list ----

    def options(self) -> list:
        import argparse
        seen: dict = {}

        def capture(parser, *args, **kwargs):
            seen["parser"] = parser
            raise RuntimeError("captured")

        with mock.patch.object(sys, "argv", ["render_guard.py", "--list-formats"]), \
                mock.patch.object(argparse.ArgumentParser, "parse_args", capture), self.assertRaises(RuntimeError):
            render_guard.main()
        found = [a for a in seen["parser"]._actions if a.option_strings and a.dest not in ("help",)]
        self.assertGreater(len(found), 25, "the options were read from the parser itself")
        self.assertIn("summarize_sends", [a.dest for a in found])
        return found

    @staticmethod
    def value_sets(action) -> list[list[str]]:
        if action.nargs == 0:
            return [[]]
        good = next((c for c in (action.choices or ()) if c != action.default), None) or ("7" if action.type is int else "v")
        sets = [[good], ["not-a-valid-value"]]
        if action.default not in (None, []):
            sets.append([str(action.default)])  # the default value given explicitly
        return sets

    def main_exit(self, *argv: str) -> object:
        with mock.patch.object(sys, "argv", ["render_guard.py", *argv]), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            try:
                return render_guard.main()
            except SystemExit as exc:
                return exc.code

    def pillow_missing(self, *argv: str) -> tuple[object, int]:
        with mock.patch.object(render_guard.subprocess, "check_call", side_effect=subprocess.CalledProcessError(1, ["pip"])) as pip:
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    render_guard.ensure_pillow(["render_guard.py", *argv], module=MISSING)
                outcome = None
            except SystemExit as exc:
                outcome = exc.code
        return outcome, pip.call_count

    def test_summarize_sends_takes_only_limit_and_no_install_for_every_other_option(self) -> None:
        folder = str(self.root)
        checked = 0
        for action in self.options():
            if action.dest in ("summarize_sends", "limit", "no_install"):
                continue
            flag = action.option_strings[0]
            for value in self.value_sets(action):
                for combo in (["--summarize-sends", folder, flag, *value], [flag, *value, "--summarize-sends", folder],
                              [f"--summarize-sends={folder}", flag, *value]):
                    with self.subTest(combo=combo):
                        self.assertEqual(self.main_exit(*combo), 2)
                        self.assertIsNotNone(render_guard.closed_set_refused(["render_guard.py", *combo]))
                        checked += 1
                if len(value) == 1:
                    with self.subTest(equals=flag):
                        self.assertEqual(self.main_exit("--summarize-sends", folder, f"{flag}={value[0]}"), 2)
                        checked += 1
        self.assertGreater(checked, 120)
        for allowed in (["--summarize-sends", folder], ["--summarize-sends", folder, "--limit", "3"], ["--limit", "3", "--summarize-sends", folder],
                        [f"--summarize-sends={folder}", "--limit=3"], ["--summarize-sends", folder, "--no-install"]):
            with self.subTest(allowed=allowed):
                self.assertIsNone(render_guard.closed_set_refused(["render_guard.py", *allowed]))
                self.assertEqual(self.main_exit(*allowed), 0)
        for refused in (["--summarize-sends", folder, "stray"], ["--summarize-sends", "--prepare"], ["--summarize-sends", folder, "--limit"],
                        ["--summ", folder], ["--summarize-sends", folder, "--limit", "--init"]):
            with self.subTest(refused=refused):
                self.assertEqual(self.main_exit(*refused), 2)

    def test_init_takes_only_no_install_for_every_option_and_never_starts_pip(self) -> None:
        folder = str(self.root)
        checked = 0
        for action in self.options():
            if action.dest in ("init", "no_install"):
                continue
            flag = action.option_strings[0]
            for value in self.value_sets(action) if action.dest != "summarize_sends" else [[folder], ["not-a-valid-value"]]:
                for combo in (["--init", flag, *value], [flag, *value, "--init"]):
                    with self.subTest(combo=combo):
                        self.assertEqual(self.pillow_missing(*combo), (2, 0))
                        self.assertEqual(self.main_exit(*combo), 2)
                        checked += 1
                if len(value) == 1:
                    self.assertEqual(self.pillow_missing(f"{flag}={value[0]}", "--init"), (2, 0))
                    checked += 1
        self.assertGreater(checked, 150)
        self.assertEqual(self.pillow_missing("--init")[1], 1, "a standalone --init still installs")
        self.assertEqual(self.pillow_missing("--init", "--no-install")[1], 0)
        self.assertEqual(self.pillow_missing("--init", "--help")[1], 0, "help never starts pip")
        for argv in (["--init", "--aspect-ratio", "auto"], ["--resolution=2K", "--init"], ["--init", "--attempt", "1"], ["--init", "stray"]):
            with self.subTest(explicit_default=argv):
                self.assertEqual(self.pillow_missing(*argv), (2, 0))

    def test_without_pillow_a_summary_never_starts_pip(self) -> None:
        for argv in (["--summarize-sends", str(self.root)], ["--summarize-sends", str(self.root), "--limit", "2"]):
            with self.subTest(argv=argv):
                outcome, calls = self.pillow_missing(*argv)
                self.assertEqual(calls, 0)
                self.assertIn("Pillow is missing", str(outcome))
        self.assertEqual(self.pillow_missing("--init", "--summarize-sends", str(self.root)), (2, 0))


def make_junction(link: Path, target: Path) -> bool:
    """A real Windows directory junction (mklink /J); False where it cannot be made."""
    if os.name != "nt":
        return False
    done = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True, check=False)
    return done.returncode == 0 and link.exists()


class SendSummaryRework1Tests(unittest.TestCase):
    """RB-R-051-1: links and junctions, listing errors, empty folder values, deep JSON, read cap, README versions."""

    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.base = Path(self._folder.name)
        self.root = self.base / "root"
        self.outside = self.base / "outside"
        self.root.mkdir()
        self.outside.mkdir()
        (self.outside / "secret_manifest.json").write_text(manifest(50), encoding="utf-8")
        (self.root / "inside_manifest.json").write_text(manifest(1), encoding="utf-8")

    def test_a_junction_below_the_folder_is_not_followed(self) -> None:
        if not make_junction(self.root / "jun", self.outside):
            self.skipTest("directory junctions cannot be made here")
        result = render_guard.summarize_sends(self.root)
        self.assertEqual(result["planned_total"], 1, "the manifest behind the junction was not counted")
        self.assertEqual(result["manifest_count"], 1)
        self.assertIn("jun", [item["file"] for item in result["unreadable"]])
        self.assertIs(result["complete"], False)
        self.assertTrue(result["warnings"])
        self.assertTrue((self.outside / "secret_manifest.json").is_file(), "the other folder was not touched")

    def test_a_symbolic_link_to_a_folder_is_not_followed(self) -> None:
        try:
            os.symlink(self.outside, self.root / "sym", target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symbolic links cannot be made here")
        result = render_guard.summarize_sends(self.root)
        self.assertEqual(result["planned_total"], 1)
        self.assertIs(result["complete"], False)

    def test_a_link_above_the_folder_is_resolved_and_the_root_itself_as_a_link_is_refused(self) -> None:
        real_parent = self.base / "real_parent"
        (real_parent / "child").mkdir(parents=True)
        (real_parent / "child" / "x_manifest.json").write_text(manifest(4), encoding="utf-8")
        via = self.base / "via"
        made = make_junction(via, real_parent)
        if not made:
            try:
                os.symlink(real_parent, via, target_is_directory=True)
                made = True
            except (OSError, NotImplementedError):
                self.skipTest("links cannot be made here")
        result = render_guard.summarize_sends(via / "child")
        self.assertEqual(result["planned_total"], 4)
        self.assertEqual(result["manifests_found"], 1)
        with self.assertRaises(ValueError):
            render_guard.summarize_sends(via)
        self.assertEqual(run("--summarize-sends", str(via)).returncode, 2)

    def test_a_file_that_really_lives_outside_the_folder_is_not_read(self) -> None:
        with self.assertRaises(ValueError) as caught:
            render_guard._read_manifest(str(self.outside / "secret_manifest.json"), os.stat(self.root))
        self.assertEqual(str(caught.exception), "outside")

    def test_a_file_swapped_between_the_check_and_the_open_is_refused(self) -> None:
        other = self.outside / "secret_manifest.json"
        real_open = os.open

        def swapping_open(path, flags, *args, **kwargs):
            return real_open(str(other), flags, *args, **kwargs)

        with mock.patch.object(render_guard.os, "open", side_effect=swapping_open):
            result = render_guard.summarize_sends(self.root)
        self.assertEqual(result["planned_total"], 0)
        self.assertEqual([item["reason"] for item in result["unreadable"]], ["changed"])

    def test_reading_is_capped_on_the_open_file_not_by_the_size_seen_before(self) -> None:
        grown = self.root / "grown_manifest.json"
        grown.write_bytes(b" " * 50)
        with mock.patch.object(render_guard, "SUMMARY_MAX_BYTES", 10):
            result = render_guard.summarize_sends(self.root)
        self.assertIn("grown_manifest.json", [item["file"] for item in result["unreadable"]])
        self.assertTrue(any(item["reason"] == "too_large" for item in result["unreadable"]))
        sizes: list[int] = []
        real_fdopen = os.fdopen

        def watching_fdopen(descriptor, *args, **kwargs):
            handle = real_fdopen(descriptor, *args, **kwargs)
            real_read = handle.read
            handle.read = lambda size=-1: (sizes.append(size), real_read(size))[1]
            return handle

        with mock.patch.object(render_guard.os, "fdopen", side_effect=watching_fdopen):
            render_guard.summarize_sends(self.root)
        self.assertTrue(sizes)
        self.assertTrue(all(size == render_guard.SUMMARY_MAX_BYTES + 1 for size in sizes), sizes)

    def test_a_folder_that_cannot_be_listed_is_reported_and_the_result_is_marked_incomplete(self) -> None:
        def fake_walk(top, topdown=True, onerror=None, followlinks=False):
            if onerror is not None:
                onerror(PermissionError(13, "Access is denied", str(Path(top) / "locked")))
            yield str(top), [], ["inside_manifest.json"]

        with mock.patch.object(render_guard.os, "walk", fake_walk):
            result = render_guard.summarize_sends(self.root)
        self.assertEqual(result["planned_total"], 1)
        self.assertIs(result["complete"], False)
        self.assertEqual([item["file"] for item in result["unreadable"]], ["locked"])
        self.assertTrue(any("could not be listed" in text for text in result["warnings"]))

    def test_a_complete_summary_says_so(self) -> None:
        result = render_guard.summarize_sends(self.root)
        self.assertIs(result["complete"], True)
        self.assertEqual(result["warnings"], [])

    def test_an_empty_or_blank_folder_value_is_refused_before_it_becomes_the_current_folder(self) -> None:
        for args in (["--summarize-sends="], ["--summarize-sends", ""], ["--summarize-sends", "   "], ["--summarize-sends=  "],
                     ["--summarize-sends", "", "--limit", "3"], ["--summarize-sends=", "--no-install"]):
            with self.subTest(args=args):
                done = subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), *args], capture_output=True, text=True,
                                      encoding="utf-8", cwd=self.root, check=False)
                self.assertEqual(done.returncode, 2, done.stdout)
                self.assertNotIn("Traceback", done.stderr)
                self.assertNotIn("manifest_count", done.stdout, "the current folder was not read")
        for value in ("", "  ", "\t"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                render_guard.summarize_sends(Path(value) if value.strip() else value)  # type: ignore[arg-type]
        for args in (["--summarize-sends", str(self.root), "--limit="], ["--summarize-sends", str(self.root), "--limit", ""]):
            with self.subTest(args=args):
                self.assertEqual(run(*args).returncode, 2)

    def test_very_deep_or_odd_json_is_listed_and_the_rest_is_still_counted(self) -> None:
        (self.root / "deep_manifest.json").write_text("[" * 20000 + "]" * 20000, encoding="utf-8")
        (self.root / "deep_object_manifest.json").write_text('{"a":' * 30000 + "1" + "}" * 30000, encoding="utf-8")
        self.assertLess((self.root / "deep_manifest.json").stat().st_size, 100_000)
        (self.root / "bad_bytes_manifest.json").write_bytes(b"\xff\xfe\x00{")
        result = render_guard.summarize_sends(self.root)
        self.assertEqual(result["planned_total"], 1)
        listed = {item["file"] for item in result["unreadable"]}
        self.assertTrue({"deep_manifest.json", "deep_object_manifest.json", "bad_bytes_manifest.json"} <= listed)
        done = run("--summarize-sends", str(self.root))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("Traceback", done.stderr)
        for failure in (RecursionError("deep"), MemoryError(), ValueError("odd")):
            with self.subTest(failure=type(failure).__name__), mock.patch.object(render_guard.json, "loads", side_effect=failure):
                result = render_guard.summarize_sends(self.root)
                self.assertEqual(result["manifest_count"], 0)
                self.assertGreaterEqual(len(result["unreadable"]), 1)

    def test_every_readme_and_changelog_names_the_current_versions(self) -> None:
        repo = next(p for p in Path(render_guard.__file__).resolve().parents if (p / ".claude-plugin").is_dir())
        claude = json.loads((repo / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
        codex = json.loads((repo / "codex" / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
        docs = [repo / name for name in ("README.md", "README.en.md", "CHANGELOG.md", "CHANGELOG.en.md")]
        docs += [repo / "codex" / name for name in ("README.md", "README.en.md")]
        docs += [repo / "agy" / name for name in ("README.md", "README.en.md")]
        self.assertEqual(len(docs), 8)
        release = re.compile(r"Release[^v\n]{0,16}(v\d+\.\d+\.\d+)")
        codex_version = re.compile(r"\d+\.\d+\.\d+\+codex\.\d{14}")
        for doc in docs:
            with self.subTest(doc=doc.relative_to(repo).as_posix()):
                text = doc.read_text(encoding="utf-8")
                first = release.search(text)
                self.assertIsNotNone(first)
                self.assertEqual(first.group(1), f"v{claude}", "the first Release named is not the current one")
                if doc.parent.name == "codex" or doc.name.startswith("CHANGELOG"):
                    found = codex_version.search(text)
                    self.assertIsNotNone(found)
                    self.assertEqual(found.group(0), codex, "the first Codex version named is not the current one")


class SendSummaryRework2Tests(unittest.TestCase):
    """RB-R-051-2: an unknown file location is a read failure; one path normalizer; planned values have a ceiling."""

    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.base = Path(os.path.realpath(self._folder.name))
        self.root = self.base / "Root Folder"
        self.root.mkdir()
        self.file = self.root / "one_manifest.json"
        self.file.write_text(manifest(1), encoding="utf-8")
        self.outside = self.base / "Outside"
        self.outside.mkdir()
        (self.outside / "other_manifest.json").write_text(manifest(9), encoding="utf-8")

    def spellings(self, path: Path) -> dict[str, str]:
        """Every spelling of one existing path that this system understands."""
        text = str(path)
        forms = {"plain": text, "dot segment": os.path.join(str(path.parent), ".", path.name),
                 "dotdot segment": os.path.join(str(path.parent), "..", path.parent.name, path.name)}
        if path.is_dir():
            forms["trailing separator"] = text + os.sep
        if os.name == "nt":
            forms["slashes"] = text.replace("\\", "/")
            forms["upper case"] = text.upper()
            forms["lower case"] = text.lower()
            forms["extended prefix"] = "\\\\?\\" + text
            drive, tail = os.path.splitdrive(text)
            forms["admin share (UNC)"] = "\\\\localhost\\" + drive[0] + "$" + tail
            forms["extended UNC"] = "\\\\?\\UNC\\localhost\\" + drive[0] + "$" + tail
            short = subprocess.run(["cmd", "/c", f'for %I in ("{text}") do @echo %~sI'], capture_output=True, text=True, errors="replace", check=False).stdout.strip()
            if short and short.lower() != text.lower() and "~" in short:
                forms["8.3 short name"] = short
        return {name: value for name, value in forms.items() if os.path.exists(value.rstrip("/\\") or value)}

    @staticmethod
    def is_share(name: str) -> bool:
        return "UNC" in name

    def test_a_network_share_spelling_of_the_root_works_on_its_own(self) -> None:
        roots = {name: text for name, text in self.spellings(self.root).items() if self.is_share(name)}
        if not roots:
            self.skipTest("no network-share spelling of a local folder here")
        for name, text in roots.items():
            with self.subTest(root=name):
                try:
                    result = render_guard.summarize_sends(Path(text))
                except ValueError:
                    self.skipTest("the share cannot be opened here")
                self.assertEqual(result["planned_total"], 1, result["unreadable"])

    def test_every_spelling_of_the_root_and_of_the_open_file_agrees_with_every_other(self) -> None:
        roots = self.spellings(self.root)
        files = self.spellings(self.file)
        self.assertIn("plain", roots)
        if os.name == "nt":
            self.assertIn("extended prefix", roots)
        checked = 0
        for root_name, root_text in roots.items():
            for file_name, file_text in files.items():
                with self.subTest(root=root_name, file=file_name), mock.patch.object(render_guard, "_handle_location", return_value=file_text):
                    result = render_guard.summarize_sends(Path(root_text))
                    self.assertEqual(result["planned_total"], 1, result["unreadable"])
                    self.assertEqual(result["unreadable"], [])
                    self.assertIs(result["complete"], True)
                    checked += 1
        self.assertGreaterEqual(checked, 4)

    def test_a_sibling_whose_name_starts_like_the_root_is_outside(self) -> None:
        sibling = self.base / "Root Folder2"
        sibling.mkdir()
        (sibling / "x_manifest.json").write_text(manifest(5), encoding="utf-8")
        with mock.patch.object(render_guard, "_handle_location", return_value=str(sibling / "x_manifest.json")):
            result = render_guard.summarize_sends(self.root)
        self.assertEqual(result["planned_total"], 0)

    def test_a_relative_root_works(self) -> None:
        before = os.getcwd()
        os.chdir(self.base)
        self.addCleanup(os.chdir, before)
        for text in ("Root Folder", os.path.join(".", "Root Folder"), os.path.join("Outside", "..", "Root Folder")):
            with self.subTest(root=text):
                result = render_guard.summarize_sends(Path(text))
                self.assertEqual(result["planned_total"], 1)
                self.assertIs(result["complete"], True)

    def test_when_the_real_location_of_the_open_file_cannot_be_found_the_file_is_not_read(self) -> None:
        with mock.patch.object(render_guard, "_handle_location", return_value=None):
            result = render_guard.summarize_sends(self.root)
        self.assertEqual(result["planned_total"], 0)
        self.assertEqual(result["manifest_count"], 0)
        self.assertEqual([item["reason"] for item in result["unreadable"]], ["unconfirmed_location"])
        self.assertIs(result["complete"], False)

    PLANNED_SHAPES: ClassVar[dict[str, tuple]] = {
        "zero": (0, 0, 0), "one": (1, 1, 0), "ceiling": (1_000_000, 1_000_000, 0), "above ceiling": (1_000_001, 0, 1),
        "huge int": (10**30, 0, 1), "4300 digits": (10**4299, 0, 1), "negative": (-1, 0, 1), "negative huge": (-(10**4299), 0, 1),
        "true": (True, 0, 1), "false": (False, 0, 1), "string": ("5", 0, 1), "float": (5.0, 0, 1), "float huge": (1e300, 0, 1),
        "none": (None, 0, 1), "list": ([1], 0, 1), "dict": ({"a": 1}, 0, 1), "nested": ([[[1]]], 0, 1), "text unknown": ("unknown", 0, 1),
    }

    def test_every_shape_of_planned_is_summed_or_counted_as_unknown_and_the_output_stays_printable(self) -> None:
        for name, (value, summed, unknown) in self.PLANNED_SHAPES.items():
            with self.subTest(shape=name):
                folder = self.base / f"shape_{abs(hash(name))}"
                folder.mkdir()
                (folder / "a_manifest.json").write_text(json.dumps({"external_sends": {"planned": value, "actual": "unknown"}}), encoding="utf-8")
                result = render_guard.summarize_sends(folder)
                self.assertEqual((result["planned_total"], result["planned_unknown_count"]), (summed, unknown))
                self.assertEqual(result["manifest_count"], 1)
                self.assertTrue(json.dumps(result))
        for text in ('{"external_sends":{"planned":NaN}}', '{"external_sends":{"planned":Infinity}}', '{"external_sends":{"planned":-Infinity}}'):
            with self.subTest(text=text):
                folder = self.base / f"nan_{abs(hash(text))}"
                folder.mkdir()
                (folder / "a_manifest.json").write_text(text, encoding="utf-8")
                result = render_guard.summarize_sends(folder)
                self.assertEqual((result["planned_total"], result["planned_unknown_count"]), (0, 1))

    def test_many_big_planned_values_can_not_make_the_output_unprintable(self) -> None:
        folder = self.base / "many"
        folder.mkdir()
        big = "9" * 4299
        for index in range(6):
            (folder / f"m{index}_manifest.json").write_text('{"external_sends":{"planned":' + big + ',"actual":"unknown"}}', encoding="utf-8")
        (folder / "ok_manifest.json").write_text(manifest(3), encoding="utf-8")
        done = run("--summarize-sends", str(folder))
        self.assertEqual(done.returncode, 0, done.stderr[-300:])
        result = json.loads(done.stdout)
        self.assertEqual((result["planned_total"], result["planned_unknown_count"]), (3, 6))

    def test_a_limit_that_is_too_long_to_print_is_refused_cleanly(self) -> None:
        for limit in ("9" * 4400, "1" + "0" * 4300):
            with self.subTest(digits=len(limit)):
                done = run("--summarize-sends", str(self.root), "--limit", limit)
                self.assertEqual(done.returncode, 2)
                self.assertNotIn("Traceback", done.stderr)
        done = run("--summarize-sends", str(self.root), "--limit", "9" * 4000)
        self.assertEqual(done.returncode, 0, done.stderr[-300:])
        self.assertEqual(json.loads(done.stdout)["planned_total"], 1)


def open_file(path: Path) -> int:
    return os.open(path, os.O_RDONLY | getattr(os, "O_BINARY", 0))


class SendSummaryRework3Tests(unittest.TestCase):
    """RB-R-051-3: "inside the folder" is decided by file identity, never by comparing path text."""

    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.base = Path(os.path.realpath(self._folder.name))

    def make(self, relative: str, planned: int) -> Path:
        path = self.base / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(manifest(planned), encoding="utf-8")
        return path

    def inside(self, file: Path, root: Path, location: str | None = None) -> str | None:
        """None when the file is inside the root, else the refusal reason."""
        descriptor = open_file(file)
        try:
            with mock.patch.object(render_guard, "_handle_location", return_value=location or str(file)):
                render_guard._require_inside(descriptor, os.fstat(descriptor), os.stat(root))
        except ValueError as exc:
            return str(exc)
        finally:
            os.close(descriptor)
        return None

    def test_there_is_no_path_text_comparison_left(self) -> None:
        source = Path(render_guard.__file__).read_text(encoding="utf-8")
        for gone in ("normalize_path", "_contained", "normcase", "commonpath"):
            self.assertNotIn(gone, source)

    def test_a_file_is_inside_when_the_folder_is_among_its_parents_by_identity(self) -> None:
        deep = self.make("Root/a/b/c/x_manifest.json", 1)
        self.assertIsNone(self.inside(deep, self.base / "Root"))
        self.assertIsNone(self.inside(deep, self.base / "Root" / "a" / "b"))
        self.assertIsNone(self.inside(deep, self.base))

    def test_a_folder_with_the_same_name_somewhere_else_is_outside(self) -> None:
        self.make("Root/x_manifest.json", 1)
        elsewhere = self.make("Other/Root/x_manifest.json", 2)
        self.assertEqual(self.inside(elsewhere, self.base / "Root"), "outside")
        sibling = self.make("Root2/x_manifest.json", 3)
        self.assertEqual(self.inside(sibling, self.base / "Root"), "outside")
        upper = self.make("ROOT_x/x_manifest.json", 4)
        self.assertEqual(self.inside(upper, self.base / "Root"), "outside")

    def test_the_wrong_spelling_of_the_location_cannot_make_an_outside_file_inside(self) -> None:
        outside = self.make("Other/x_manifest.json", 2)
        self.make("Root/x_manifest.json", 1)
        spelled = str(self.base / "Root" / "x_manifest.json")  # the handle really belongs to the OTHER file
        self.assertEqual(self.inside(outside, self.base / "Root", location=spelled), "changed")

    def test_a_folder_the_system_cannot_tell_apart_is_refused(self) -> None:
        file = self.make("Root/x_manifest.json", 1)
        zero = os.stat_result((0o040755, 0, 5, 1, 0, 0, 0, 0, 0, 0))
        descriptor = open_file(file)
        self.addCleanup(os.close, descriptor)
        with mock.patch.object(render_guard, "_handle_location", return_value=str(file)), self.assertRaises(ValueError) as caught:
            render_guard._require_inside(descriptor, os.fstat(descriptor), zero)
        self.assertEqual(str(caught.exception), "unconfirmed_file")
        self.assertFalse(render_guard._same_file(zero, os.stat(self.base)))

    def test_every_spelling_of_the_root_with_every_file_location_gives_the_same_answer(self) -> None:
        root = self.base / "Root Folder"
        inside = self.make("Root Folder/sub/one_manifest.json", 1)
        outside = self.make("Outside/one_manifest.json", 2)
        same_name = self.make("Outside/Root Folder/one_manifest.json", 4)
        helper = SendSummaryRework2Tests("test_a_relative_root_works")
        roots = helper.spellings(root)
        file_spellings = {"inside": helper.spellings(inside), "outside": helper.spellings(outside), "same name elsewhere": helper.spellings(same_name)}
        checked = 0
        for root_name, root_text in roots.items():
            for kind, forms in file_spellings.items():
                for form_name, form in forms.items():
                    with self.subTest(root=root_name, kind=kind, file=form_name):
                        file = {"inside": inside, "outside": outside, "same name elsewhere": same_name}[kind]
                        reason = self.inside(file, Path(root_text), location=form)
                        if kind == "inside":
                            self.assertIsNone(reason)
                        else:
                            self.assertEqual(reason, "outside")
                        checked += 1
        self.assertGreaterEqual(checked, 12)

    def test_a_real_case_sensitive_pair_of_sibling_folders(self) -> None:
        if os.name != "nt":
            self.skipTest("this checks the Windows per-folder case-sensitive mode")
        parent = self.base / "cs"
        parent.mkdir()
        done = subprocess.run(["fsutil", "file", "setCaseSensitiveInfo", str(parent), "enable"], capture_output=True, text=True, errors="replace", check=False)
        if done.returncode != 0:
            self.skipTest("a case-sensitive folder cannot be made here (needs the Windows feature and rights)")
        (parent / "Root").mkdir()
        (parent / "root").mkdir()
        if len(os.listdir(parent)) != 2:
            self.skipTest("the folder is not really case sensitive")
        (parent / "Root" / "a_manifest.json").write_text(manifest(1), encoding="utf-8")
        (parent / "root" / "b_manifest.json").write_text(manifest(10), encoding="utf-8")
        self.assertEqual(render_guard.summarize_sends(parent / "Root")["planned_total"], 1)
        self.assertEqual(render_guard.summarize_sends(parent / "root")["planned_total"], 10)
        self.assertEqual(self.inside(parent / "root" / "b_manifest.json", parent / "Root"), "outside")
        self.assertIsNone(self.inside(parent / "root" / "b_manifest.json", parent / "root"))

    def test_a_junction_or_link_pointing_outside_adds_nothing_in_any_root_spelling(self) -> None:
        root = self.base / "Root"
        root.mkdir()
        outside = self.make("Outside/secret_manifest.json", 50).parent
        self.make("Root/inside_manifest.json", 1)
        if not make_junction(root / "jun", outside):
            try:
                os.symlink(outside, root / "jun", target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("neither junctions nor links can be made here")
        helper = SendSummaryRework2Tests("test_a_relative_root_works")
        for name, text in helper.spellings(root).items():
            with self.subTest(root=name):
                result = render_guard.summarize_sends(Path(text))
                self.assertEqual(result["planned_total"], 1)
                self.assertIn("jun", [item["file"] for item in result["unreadable"]])

    def test_the_limit_digits_are_counted_on_the_text_whatever_the_python_setting_is(self) -> None:
        folder = self.base / "Root"
        folder.mkdir()
        for setting in ("0", "4300"):
            for digits, expected in ((4400, 2), (4301, 2), (4300, 0)):
                with self.subTest(setting=setting, digits=digits):
                    done = subprocess.run([sys.executable, "-B", "-X", "utf8", "-X", f"int_max_str_digits={setting}", str(SCRIPT),
                                           "--summarize-sends", str(folder), "--limit", "9" * digits], capture_output=True, text=True,
                                          encoding="utf-8", check=False)
                    self.assertEqual(done.returncode, expected, done.stderr[-200:])
                    self.assertNotIn("Traceback", done.stderr)
        self.assertEqual(render_guard.limit_argument("+" + "9" * 4300), int("9" * 4300))
        for value in ("-" + "9" * 4300, "9" * 4301, " " + "9" * 4301, "x", ""):
            with self.subTest(value=value[:6]):
                try:
                    number = render_guard.limit_argument(value)
                except argparse.ArgumentTypeError:
                    continue
                self.assertLess(number, 1, "only a number that summarize_sends refuses may get through")


class SendSummaryRework4Tests(unittest.TestCase):
    """RB-R-051-4: climbing the parents never raises; an unreachable parent means "folder not reached" (Python 3.10 on UNC)."""

    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.base = Path(os.path.realpath(self._folder.name))
        self.root = self.base / "Root"
        self.root.mkdir()
        self.file = self.root / "a_manifest.json"
        self.file.write_text(manifest(1), encoding="utf-8")
        self.other = self.base / "Other"
        self.other.mkdir()
        (self.other / "b_manifest.json").write_text(manifest(2), encoding="utf-8")

    def check(self, file: Path, location: str, root: Path | None = None) -> str | None:
        descriptor = open_file(file)
        try:
            with mock.patch.object(render_guard, "_handle_location", return_value=location):
                render_guard._require_inside(descriptor, os.fstat(descriptor), os.stat(root or self.root))
        except ValueError as exc:
            return str(exc)
        finally:
            os.close(descriptor)
        return None

    def test_a_parent_that_cannot_be_statted_ends_the_climb_as_outside_for_every_kind_of_error(self) -> None:
        other = self.other / "b_manifest.json"
        real_stat = os.stat
        for failure in (OSError(161, "bad path"), FileNotFoundError(2, "gone"), PermissionError(13, "denied"), NotADirectoryError(20, "no"),
                        ValueError("embedded null"), OSError(1005, "unrecognized volume")):
            def failing(path, *args, _failure=failure, **kwargs):
                if str(path) == str(self.other):
                    raise _failure
                return real_stat(path, *args, **kwargs)
            with self.subTest(failure=type(failure).__name__), mock.patch.object(render_guard.os, "stat", side_effect=failing):
                self.assertEqual(self.check(other, str(other)), "outside")

    def test_a_file_that_cannot_be_statted_by_its_location_is_a_read_failure_not_a_crash(self) -> None:
        real_stat = os.stat
        for failure in (OSError(161, "bad path"), ValueError("embedded null")):
            def failing(path, *args, _failure=failure, **kwargs):
                if str(path) == str(self.file):
                    raise _failure
                return real_stat(path, *args, **kwargs)
            with self.subTest(failure=type(failure).__name__), mock.patch.object(render_guard.os, "stat", side_effect=failing):
                self.assertEqual(self.check(self.file, str(self.file)), "unconfirmed_location")

    def test_one_unreachable_parent_does_not_stop_the_whole_summary(self) -> None:
        second = self.root / "sub"
        second.mkdir()
        (second / "c_manifest.json").write_text(manifest(4), encoding="utf-8")
        real_stat = os.stat
        calls = {"count": 0}

        def failing(path, *args, **kwargs):
            if str(path).endswith("sub") and calls["count"] == 0:
                calls["count"] += 1
                raise OSError(161, "bad path")
            return real_stat(path, *args, **kwargs)

        with mock.patch.object(render_guard.os, "stat", side_effect=failing):
            result = render_guard.summarize_sends(self.root)
        self.assertEqual(result["planned_total"], 1)
        self.assertEqual(result["manifest_count"], 1)
        self.assertEqual([item["file"] for item in result["unreadable"]], ["sub/c_manifest.json"])
        self.assertIs(result["complete"], False)

    def test_locations_that_end_at_a_drive_root_or_a_share_root_end_the_climb(self) -> None:
        locations = [str(self.other / "b_manifest.json"), os.path.splitdrive(str(self.other))[0] + os.sep + "nothing_here_manifest.json"]
        if os.name == "nt":
            drive, tail = os.path.splitdrive(str(self.other))
            share = "\\\\localhost\\" + drive[0] + "$"
            locations += ["\\\\?\\" + str(self.other / "b_manifest.json"), "\\\\?\\UNC\\localhost\\" + drive[0] + "$" + tail + "\\b_manifest.json",
                          share + tail + "\\b_manifest.json", "\\\\?\\UNC\\localhost\\" + drive[0] + "$\\b_manifest.json",
                          "\\\\?\\UNC\\localhost\\b_manifest.json", "\\\\?\\UNC\\b_manifest.json", "\\\\?\\C:\\b_manifest.json", "\\\\?\\b_manifest.json"]
        for location in locations:
            with self.subTest(location=location):
                reason = self.check(self.other / "b_manifest.json", location)
                self.assertIn(reason, ("outside", "unconfirmed_location", "changed"))

    def test_every_extended_prefix_spelling_of_the_real_file_is_inside_or_cleanly_refused(self) -> None:
        if os.name != "nt":
            self.skipTest("extended prefixes exist on Windows only")
        drive, tail = os.path.splitdrive(str(self.file))
        spellings = ["\\\\?\\" + str(self.file), "\\\\?\\" + str(self.file).replace("\\", "/"), "\\\\?\\UNC\\localhost\\" + drive[0] + "$" + tail,
                     "\\\\localhost\\" + drive[0] + "$" + tail, str(self.file).upper(), str(self.file).lower()]
        for text in spellings:
            with self.subTest(location=text):
                reason = self.check(self.file, text)
                self.assertIn(reason, (None, "unconfirmed_location"), reason)
        self.assertIsNone(self.check(self.file, "\\\\?\\" + str(self.file)))

    def test_the_summary_with_an_unreachable_share_root_does_not_raise(self) -> None:
        if os.name != "nt":
            self.skipTest("share paths exist on Windows only")
        drive, tail = os.path.splitdrive(str(self.root))
        for text in ("\\\\?\\UNC\\localhost\\" + drive[0] + "$" + tail, "\\\\localhost\\" + drive[0] + "$" + tail, "\\\\?\\" + str(self.root)):
            with self.subTest(root=text):
                try:
                    result = render_guard.summarize_sends(Path(text))
                except ValueError:
                    continue  # the share cannot be opened on this machine: a clean refusal
                self.assertEqual(result["planned_total"], 1, result["unreadable"])
                self.assertEqual(result["unreadable"], [])


class SendSummaryR052Tests(unittest.TestCase):
    """R-052: the exit-2 text of --summarize-sends never repeats the typed path; it names the cause and the next step."""

    MARK = "r052_typed_path_marker"

    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.base = Path(self._folder.name)
        self.root = self.base / self.MARK
        self.root.mkdir()
        (self.root / "a_manifest.json").write_text(manifest(2), encoding="utf-8")

    def run_main(self, *args: str) -> tuple[int, str]:
        err = io.StringIO()
        with mock.patch.object(sys, "argv", [str(SCRIPT), *args]), contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            try:
                code = render_guard.main()
            except SystemExit as exit_:
                code = exit_.code
        return code, err.getvalue()

    def test_a_missing_folder_or_a_file_never_shows_the_typed_path(self) -> None:
        file = self.base / (self.MARK + ".txt")
        file.write_text("x", encoding="utf-8")
        for target in (self.base / (self.MARK + "_missing"), file):
            with self.subTest(target=target.name):
                result = run("--summarize-sends", str(target))
                self.assertEqual(result.returncode, 2)
                self.assertNotIn(self.MARK, result.stderr + result.stdout)
                self.assertIn("existing folder", result.stderr)

    def test_a_start_folder_whose_identity_cannot_be_read_gives_cause_and_next_step_without_the_path(self) -> None:
        real_stat = os.stat
        resolved = os.path.realpath(self.root)

        def stat(path, *args, **kwargs):
            if os.fspath(path) == resolved:
                raise OSError(5, "Access is denied", resolved)
            return real_stat(path, *args, **kwargs)

        with mock.patch.object(os, "stat", stat):
            code, text = self.run_main("--summarize-sends", str(self.root))
        self.assertEqual(code, 2)
        self.assertNotIn(self.MARK, text)
        self.assertNotIn(resolved, text)
        self.assertIn("cannot read the identity of the folder", text)
        self.assertIn("try again", text)

    def test_any_other_system_error_while_summing_is_named_by_type_only(self) -> None:
        for error in (PermissionError(13, "denied", str(self.root)), FileNotFoundError(2, "gone", str(self.root)), OSError(161, "bad path", str(self.root))):
            with self.subTest(error=type(error).__name__), mock.patch.object(render_guard, "summarize_sends", side_effect=error):
                code, text = self.run_main("--summarize-sends", str(self.root))
                self.assertEqual(code, 2)
                self.assertNotIn(self.MARK, text)
                self.assertNotIn(str(self.root), text)
                self.assertIn(type(error).__name__, text)
                self.assertIn("try again", text)

    def test_a_good_folder_still_succeeds_and_the_tools_own_refusals_keep_their_text(self) -> None:
        code, text = self.run_main("--summarize-sends", str(self.root), "--limit", "1")
        self.assertEqual(code, 0)
        self.assertEqual(text, "")
        code, text = self.run_main("--summarize-sends", str(self.base / (self.MARK + "_gone")))
        self.assertEqual(code, 2)
        self.assertIn("needs an existing folder", text)

    def test_other_actions_keep_their_system_error_text(self) -> None:
        with mock.patch.object(render_guard, "finalize", side_effect=OSError(5, "Access is denied", self.MARK)):
            code, text = self.run_main("--finalize", "--job", "j", "--output", "o")
        self.assertEqual(code, 2)
        self.assertIn(self.MARK, text)  # the cause of a failed run of another mode is run output, not an argument error

    def test_a_hard_link_to_a_file_outside_is_counted_as_inside(self) -> None:
        outside = self.base / "outside_manifest.json"
        outside.write_text(manifest(7), encoding="utf-8")
        try:
            os.link(outside, self.root / "linked_manifest.json")
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"hard links cannot be made here ({type(exc).__name__})")
        result = render_guard.summarize_sends(self.root)
        self.assertEqual(result["planned_total"], 9)
        self.assertEqual(result["unreadable"], [])


class SendSummaryR052Rework1Tests(unittest.TestCase):
    """R-052 rework 1: in --summarize-sends mode nothing typed is printed (syntax errors included), and only the
    dedicated SummaryRefusal class may have its own text printed; every other exception is named by type only."""

    MARK = "r052b_typed_path_marker"

    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.base = Path(self._folder.name)
        self.root = self.base / self.MARK
        self.root.mkdir()
        (self.root / "a_manifest.json").write_text(manifest(2), encoding="utf-8")
        self.typed = str(self.root)

    def run_main(self, *args: str) -> tuple[int, str]:
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "argv", [str(SCRIPT), *args]), contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            try:
                code = render_guard.main()
            except SystemExit as exit_:
                code = exit_.code
        return code, out.getvalue() + err.getvalue()

    def syntax_errors(self) -> list[tuple[str, ...]]:
        mark, root = self.MARK, self.typed
        return [
            (root, "--summarize-sends", root),                      # a path in front of the option
            (mark, "--summarize-sends", root),
            ("--summarize-sends", "--limit", root),                 # --limit given a path
            ("--summarize-sends", root, "--limit", root),
            ("--limit", root, "--summarize-sends", root),
            ("--summarize-sends", root, "--limit=" + root),
            ("--summarize-sends=" + root, root),                    # a second path
            ("--summarize-sends", root, "--" + mark),               # an unknown option that holds the path text
            ("--summarize-sends", root, "--init", mark),
            ("--summarize-sends", root, "--finalize", "--job", root),
            ("--summarize-sends", root, "--limit", "abc" + mark),
            ("--summarize-sends", root, "--limit", "0"),
            ("--summarize-sends", root, "--limi", mark),            # an abbreviation is not accepted
            ("--summarize-sends", "--limit", "5", mark),
            ("--summarize-sends",),                                 # no folder at all
            ("--summarize-sends", "  "),
        ]

    def test_no_syntax_error_prints_what_was_typed_in_process(self) -> None:
        for args in self.syntax_errors():
            with self.subTest(args=[a.replace(self.typed, "<path>") for a in args]):
                code, text = self.run_main(*args)
                self.assertEqual(code, 2)
                self.assertNotIn(self.MARK, text)
                self.assertNotIn(self.typed, text)
                self.assertTrue("--summarize-sends takes only" in text or "--limit must be 1 or more" in text, text)

    def test_no_syntax_error_prints_what_was_typed_in_the_real_command(self) -> None:
        for args in self.syntax_errors():
            with self.subTest(args=[a.replace(self.typed, "<path>") for a in args]):
                result = run(*args)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn(self.MARK, result.stdout + result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_the_missing_pillow_check_does_not_print_the_typed_value_either(self) -> None:
        for args in ((self.typed, "--summarize-sends", self.typed), ("--summarize-sends", "--limit", self.typed), ("--summarize-sends", self.typed, self.MARK)):
            with self.subTest(args=len(args)):
                err = io.StringIO()
                with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as raised:
                    render_guard.ensure_pillow([str(SCRIPT), *args], module=MISSING)
                self.assertEqual(raised.exception.code, 2)
                self.assertNotIn(self.MARK, err.getvalue())
                self.assertIn("--summarize-sends takes only", err.getvalue())

    def test_a_plain_value_error_that_holds_the_path_is_named_by_type_only(self) -> None:
        for error in (ValueError("bad value " + self.typed), ValueError(), RecursionError(self.typed), MemoryError(self.typed),
                      KeyError(self.typed), UnicodeError(self.typed), OSError(5, "denied", self.typed)):
            with self.subTest(error=type(error).__name__), mock.patch.object(render_guard, "summarize_sends", side_effect=error):
                code, text = self.run_main("--summarize-sends", self.typed)
                self.assertEqual(code, 2)
                self.assertNotIn(self.MARK, text)
                self.assertIn(f"failed ({type(error).__name__})", text)
                self.assertNotIn("Traceback", text)

    def test_only_the_dedicated_class_may_have_its_text_printed(self) -> None:
        with mock.patch.object(render_guard, "summarize_sends", side_effect=render_guard.SummaryRefusal("fixed sentence for the user")):
            code, text = self.run_main("--summarize-sends", self.typed)
        self.assertEqual(code, 2)
        self.assertIn("fixed sentence for the user", text)
        self.assertTrue(issubclass(render_guard.SummaryRefusal, ValueError))
        self.assertIs(type(render_guard.SummaryRefusal("x")).__mro__[1], ValueError)

    def test_every_refusal_of_summarize_sends_itself_uses_the_dedicated_class(self) -> None:
        import inspect
        source = inspect.getsource(render_guard.summarize_sends)
        self.assertNotIn("raise ValueError(", source)
        self.assertGreaterEqual(source.count("raise SummaryRefusal("), 5)
        for args in (("--summarize-sends", str(self.base / (self.MARK + "_gone"))), ("--summarize-sends", str(self.root / "a_manifest.json"))):
            code, text = self.run_main(*args)
            self.assertEqual(code, 2)
            self.assertNotIn(self.MARK, text)
            self.assertIn("needs an existing folder", text)

    def test_other_modes_keep_their_argparse_text(self) -> None:
        code, text = self.run_main("--init", self.MARK)
        self.assertEqual(code, 2)
        self.assertNotIn("takes only: --summarize-sends FOLDER", text)
        code, text = self.run_main("--list-formats", "--limit", "5")
        self.assertEqual(code, 2)
        self.assertIn("--limit is only for --summarize-sends", text)


class SendSummaryR052Rework2Tests(unittest.TestCase):
    """R-052 rework 2, the invariant: the output (stdout + stderr) of --summarize-sends mode, abbreviations included,
    holds no typed path and no exception text. Checked over many argument orders, in process and as the real command,
    with Pillow missing, and with exceptions injected at the file-reading positions."""

    MARK = "r052c_sentinel_xq7"

    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.base = Path(self._folder.name)
        self.root = self.base / self.MARK
        self.root.mkdir()
        (self.root / "a_manifest.json").write_text(manifest(2), encoding="utf-8")
        self.path = str(self.root)

    def tokens(self) -> list[str]:
        p = self.path
        return ["--summarize-sends", "--summarize-send", "--su", "--summ", "--summarize-sends=" + p, "--summarize-send=" + p,
                "--sum=" + p, "--limit", "--limit=" + p, "--lim", "--lim=" + p, "--init", "--list-formats", "--prepare", "--finalize",
                "--preview-only", "--no-install", "--image", "--job", "--output", "--prompt", p, p + "/sub", "--" + self.MARK, "7"]

    def argument_lists(self) -> list[list[str]]:
        import itertools
        import random
        pool = self.tokens()
        lists = [list(item) for size in (1, 2) for item in itertools.product(pool, repeat=size)]
        chooser = random.Random(52)
        lists += [[chooser.choice(pool) for _ in range(chooser.randint(3, 5))] for _ in range(1500)]
        return lists

    def in_process(self, args: list[str]) -> tuple[object, str]:
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "argv", [str(SCRIPT), *args]), contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            try:
                code = render_guard.main()
            except SystemExit as exit_:
                code = exit_.code
        return code, out.getvalue() + err.getvalue()

    def test_summary_mode_includes_every_prefix_and_equals_form(self) -> None:
        for token in ("--su", "--sum", "--summarize", "--summarize-send", "--summarize-sends", "--su=" + self.path, "--summarize-send=" + self.path):
            self.assertTrue(render_guard.summary_mode(["x", token]), token)
        for token in ("--s", "--size", "--style", "--source", "--init", "--limit", "--summarise-sends", "--summarize-sendsx", self.path):
            self.assertFalse(render_guard.summary_mode(["x", token]), token)

    def test_no_argument_order_prints_the_sentinel_in_process(self) -> None:
        lists = self.argument_lists()
        self.assertGreater(len(lists), 500)
        refused = 0
        for args in lists:
            code, text = self.in_process(args)
            self.assertNotIn(self.MARK, text, [a.replace(self.path, "<p>") for a in args])
            self.assertNotIn("Traceback", text)
            refused += code == 2
        self.assertGreater(refused, 300)

    def test_a_mistyped_or_abbreviated_option_is_refused_with_the_one_fixed_sentence(self) -> None:
        for args in (["--summarize-send=" + self.path, "--list-formats"], ["--su", self.path, "--init"], ["--sum=" + self.path],
                     ["--summarize-sends", self.path, "--summ=" + self.path], ["--summarize", self.path]):
            code, text = self.in_process(args)
            self.assertEqual(code, 2, args)
            self.assertIn(render_guard.SUMMARY_SYNTAX, text)
            self.assertNotIn(self.MARK, text)

    def test_no_argument_order_prints_the_sentinel_when_pillow_is_missing(self) -> None:
        import itertools
        pool = [token for token in self.tokens() if token not in ("--prepare", "--finalize", "--preview-only", "--image", "--job", "--output", "--prompt")]
        for size in (1, 2, 3):
            for args in itertools.product(pool, repeat=size):
                err = io.StringIO()
                with contextlib.redirect_stderr(err), mock.patch.object(subprocess, "check_call", side_effect=subprocess.CalledProcessError(1, "pip")):
                    try:
                        render_guard.ensure_pillow([str(SCRIPT), *args], module=MISSING)
                        text = ""
                    except SystemExit as exit_:
                        text = str(exit_.code)
                self.assertNotIn(self.MARK, err.getvalue() + text, args)

    def test_no_argument_order_prints_the_sentinel_in_the_real_command(self) -> None:
        import random
        chooser = random.Random(53)
        pool = self.tokens()
        lists = [[chooser.choice(pool) for _ in range(chooser.randint(1, 4))] for _ in range(150)]
        lists += [["--summarize-send=" + self.path, "--list-formats"], ["--su", self.path, "--init"], [self.path, "--summarize-sends", self.path]]
        for args in lists:
            result = run(*args)
            self.assertNotIn(self.MARK, result.stdout + result.stderr, [a.replace(self.path, "<p>") for a in args])
            self.assertNotIn("Traceback", result.stderr)

    def test_a_reason_is_always_a_closed_code_whatever_the_exception_says(self) -> None:
        errors = [ValueError(self.path), OSError(5, self.path, self.path), UnicodeError(self.path), RecursionError(self.path), MemoryError(self.path),
                  KeyError(self.path), FileNotFoundError(2, "gone", self.path), render_guard.SummaryRefusal(self.path), RuntimeError(self.path),
                  type("Odd", (ValueError,), {})(self.path), render_guard.ManifestProblem("outside")]
        for error in errors:
            with self.subTest(read=type(error).__name__), mock.patch.object(render_guard, "_read_manifest", side_effect=error):
                result = render_guard.summarize_sends(self.root)
                self.assertEqual(len(result["unreadable"]), 1)
                self.assertIn(result["unreadable"][0]["reason"], render_guard.REASON_CODES)
                self.assertNotIn(self.MARK, json.dumps(result))
        for error in errors:
            with self.subTest(parse=type(error).__name__), mock.patch.object(json, "loads", side_effect=error):
                result = render_guard.summarize_sends(self.root)
                self.assertEqual(len(result["unreadable"]), 1)
                self.assertIn(result["unreadable"][0]["reason"], render_guard.REASON_CODES)
                self.assertNotIn(self.MARK, json.dumps(result))

    def test_the_command_output_for_unreadable_files_holds_codes_only(self) -> None:
        (self.root / "bad_manifest.json").write_bytes(b"\xff\xfe{ not json")
        (self.root / "list_manifest.json").write_text("[1]", encoding="utf-8")
        (self.root / "deep_manifest.json").write_text("[" * 100000, encoding="utf-8")
        (self.root / "huge_manifest.json").write_text('{"x": ' + "9" * 5000 + "}", encoding="utf-8")
        result = run("--summarize-sends", self.path)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertNotIn(self.MARK, result.stdout + result.stderr)
        reasons = {item["file"]: item["reason"] for item in data["unreadable"]}
        self.assertEqual(reasons["list_manifest.json"], "not_object")
        self.assertEqual(reasons["bad_manifest.json"], "not_json")
        self.assertIn(reasons["deep_manifest.json"], ("depth", "not_json"))
        self.assertIn(reasons["huge_manifest.json"], ("not_json", "depth"))
        self.assertTrue(set(reasons.values()) <= set(render_guard.REASON_CODES))

    def test_the_source_never_turns_an_exception_into_summary_text(self) -> None:
        import inspect
        for function in (render_guard.summarize_sends, render_guard.reason_of, render_guard.run_summary):
            source = inspect.getsource(function)
            self.assertNotIn("str(exc)", source, function.__name__)
            self.assertNotIn("repr(exc)", source, function.__name__)
            self.assertNotIn("exc.args", source, function.__name__)


class SendSummaryR052Rework4Tests(unittest.TestCase):
    """R-052 rework 4: an argument error of render_guard prints only code-written words (one fixed sentence and the
    option names the parser knows), in EVERY mode. The check goes in the allow-list direction: every word of the
    output must come from a fixed set, so no way of echoing a typed value (quotes, prefixes, choices, `=`) can pass.
    The command lines are built without asking summary_mode()."""

    MARK = "r052d_sentinel_zk4"
    NAMES = ("summarize-sends", "limit", "init", "list-formats", "prepare", "finalize", "preview-only", "image", "job", "output",
             "prompt", "no-install", "size", "aspect-ratio", "resolution", "attempt", "out-dir", "mask")
    OTHERS = ("--init", "--list-formats", "--prepare", "--finalize", "--preview-only", "--no-install")
    HYPHENS = ("\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2015", "\u2212", "\ufe63", "\uff0d")

    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.base = Path(self._folder.name)
        self.root = self.base / self.MARK
        self.root.mkdir()
        (self.root / "a_manifest.json").write_text(manifest(2), encoding="utf-8")
        self.path = str(self.root)

    @classmethod
    def allowed_words(cls) -> set[str]:
        """Fixed words (the sentences of the code) and the option names, the latter read from --help, not from the error."""
        help_text = run("--help").stdout
        names = set(re.findall(r"-{1,2}[A-Za-z][A-Za-z-]*", help_text))
        sentences = (render_guard.ARGUMENT_ERROR_FIXED, render_guard.SUMMARY_SYNTAX, "render_guard.py: error: options:",
                     "error: --limit is only for --summarize-sends")
        import inspect
        refusals = re.findall(r'SummaryRefusal\("([^"]+)"', inspect.getsource(render_guard))  # the summary mode's own fixed sentences
        return names | {word for sentence in (*sentences, *refusals) for word in sentence.split()}

    def spellings(self, name: str) -> list[str]:
        full = "--" + name
        found = {full[:end] for end in range(1, len(full) + 1)}          # every prefix, one letter included
        found |= {full.upper(), full.title(), "-" + name, "-" + name[0], "-" + name[0].upper(), "---" + name, name, "--" + name + "x", "--" + name[:-1]}
        for hyphen in self.HYPHENS:
            found |= {hyphen * 2 + name, hyphen + "-" + name, "-" + hyphen + name, "--" + name.replace("-", hyphen), hyphen + name}
        return sorted(found)

    def command_lines(self) -> list[list[str]]:
        path, lines = self.path, []
        for name in self.NAMES:
            for spelled in self.spellings(name):
                lines += [[spelled + "=" + path], [spelled, path], [path, spelled], [spelled + "=" + path, "--list-formats"],
                          ["--", spelled, path], [spelled, "--", path], [spelled + " " + path], [path, path, spelled + "=" + path]]
                lines += [[other, spelled + "=" + path] for other in self.OTHERS[:2]]  # never --prepare: with `--prompt=PATH` it is a valid run and writes a job file
        lines += [[token, path] for token in self.OTHERS] + [[path, token, path] for token in self.OTHERS]
        lines += [[a, path, b, path] for a in self.OTHERS for b in self.OTHERS if a != b]
        lines += self.boundary_lines()
        return lines

    def boundary_lines(self) -> list[list[str]]:
        """The two edges the verifier found: a path glued to a wrong option inside quotes, and a value given to a
        real option (`--attempt 16:9`, `--attempt auto`) that equals a choice or an option name."""
        path, lines = self.path, []
        for quote in ("'", '"'):
            for bad in ("--bogus", "--s", "--summarize-sends", "-x", "--attempt"):
                lines += [[bad + quote + path + quote], [quote + path + quote + bad], [bad + quote + path], [path + quote + bad + quote],
                          [bad, quote + path + quote], [bad + "=" + quote + path + quote], [bad + quote, path, quote]]
        for value in ("16:9", "auto", "1:1", "native", "--init", "--list-formats", "bogus" + self.MARK, path):
            for option in ("--attempt", "--aspect-ratio", "--resolution", "--limit", "--preview-max-edge", "--job"):
                lines += [[option, value, "--list-formats"], [option + "=" + value, "--list-formats"], ["--list-formats", option, value]]
        return lines

    def in_process(self, args: list[str]) -> str:
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "argv", [str(SCRIPT), *args]), contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            try:
                render_guard.main()
            except SystemExit:
                pass
        return out.getvalue() + err.getvalue()

    def assert_only_code_words(self, text: str, args: list[str]) -> None:
        shown = [a.replace(self.path, "<p>") for a in args]
        self.assertNotIn(self.MARK, text, shown)
        self.assertNotIn("Traceback", text, shown)
        extra = {word for word in text.split() if word not in self.allowed}
        self.assertFalse(extra, (shown, sorted(extra)[:5]))

    def test_the_variants_are_not_filtered_by_summary_mode_and_include_ones_it_misses(self) -> None:
        lines = self.command_lines()
        self.assertGreater(len(lines), 5000)
        missed = [item for item in lines if not render_guard.summary_mode(item)]
        self.assertGreater(len(missed), 3000)  # most of the lines are NOT recognized as summary attempts

    def test_no_command_line_prints_a_typed_word_in_process(self) -> None:
        self.allowed = self.allowed_words()
        checked = 0
        for args in self.command_lines():
            text = self.in_process(args)
            if "error:" in text:  # a refusal; a line that runs well prints a result, which is not an argument error
                self.assert_only_code_words(text, args)
                checked += 1
        self.assertGreater(checked, 4000)

    def test_no_command_line_prints_a_typed_word_in_the_real_command(self) -> None:
        import random
        self.allowed = self.allowed_words()
        lines = self.command_lines()
        sample = random.Random(54).sample(lines, 120) + self.boundary_lines()[::3]
        for name in ("--s", "--S", "\u2010\u2010summarize-sends", "-s", "\u2212\u2212summarize-sends"):
            sample.append([name + "=" + self.path])
        for args in sample:
            result = run(*args)
            if result.returncode == 2 and "error:" in result.stderr:
                self.assert_only_code_words(result.stdout + result.stderr, args)
            else:
                self.assertNotIn(self.MARK, result.stdout + result.stderr, [a.replace(self.path, "<p>") for a in args])

    def test_a_path_glued_to_a_wrong_option_inside_quotes_leaves_no_piece(self) -> None:
        self.allowed = self.allowed_words()
        for quote in ("'", '"'):
            for args in ([f"--bogus{quote}{self.path}{quote}"], [f"{quote}{self.path}{quote}--bogus"], [f"--bogus{quote}{self.path}"],
                         [f"--s{quote}{self.path}{quote}"]):
                result = run(*args)
                self.assertEqual(result.returncode, 2, args)
                self.assertNotIn(self.MARK, result.stdout + result.stderr, args)
                for piece in (self.root.name, self.base.name, str(self.base)):
                    self.assertNotIn(piece, result.stdout + result.stderr, args)
                self.assert_only_code_words(result.stdout + result.stderr, args)

    def test_a_value_equal_to_a_choice_or_an_option_name_is_not_echoed(self) -> None:
        self.allowed = self.allowed_words()
        for value in ("16:9", "auto", "native", "--init", "bogus" + self.MARK):
            for args in (["--attempt", value, "--list-formats"], ["--attempt=" + value, "--list-formats"],
                         ["--aspect-ratio", value + "zz", "--list-formats"], ["--resolution=" + value + "zz", "--list-formats"]):
                result = run(*args)
                self.assertEqual(result.returncode, 2, args)
                self.assertNotIn(self.MARK, result.stdout + result.stderr, args)
                first = result.stderr.splitlines()[0]
                self.assertEqual(first, "render_guard.py: error: " + render_guard.ARGUMENT_ERROR_FIXED, args)

    def test_the_error_is_the_fixed_sentence_and_the_option_names_only(self) -> None:
        result = run("--attempt", "16:9", "--list-formats")
        self.assertEqual(result.returncode, 2)
        lines = result.stderr.strip().splitlines()
        self.assertEqual(len(lines), 2, result.stderr)
        self.assertEqual(lines[0], "render_guard.py: error: " + render_guard.ARGUMENT_ERROR_FIXED)
        names = lines[1].removeprefix("render_guard.py: options: ").split()
        self.assertIn("--attempt", names)
        self.assertIn("--summarize-sends", names)
        self.assertEqual(names, sorted(names))
        self.assertEqual(run("--list-formats", "--limit", "5").returncode, 2)
        self.assertIn("--limit is only for --summarize-sends", run("--list-formats", "--limit", "5").stderr)

    def test_the_cleaning_code_is_gone_and_the_parser_throws_the_text_away(self) -> None:
        for name in ("scrub_arguments", "VALUE_MASK", "_QUOTED"):
            self.assertFalse(hasattr(render_guard, name), name)
        import inspect
        body = inspect.getsource(render_guard.SafeParser.error).split("\n", 1)[1]
        self.assertNotIn("message", body)  # the argparse text is never used

    def test_the_missing_pillow_check_prints_no_typed_word(self) -> None:
        self.allowed = self.allowed_words()
        for args in self.command_lines()[::7]:
            err = io.StringIO()
            with contextlib.redirect_stderr(err), mock.patch.object(subprocess, "check_call", side_effect=subprocess.CalledProcessError(1, "pip")):
                try:
                    render_guard.ensure_pillow([str(SCRIPT), *args], module=MISSING)
                    text = ""
                except SystemExit as exit_:
                    text = str(exit_.code) if exit_.code not in (None, 2) else ""
            combined = err.getvalue() + text
            self.assertNotIn(self.MARK, combined, args)
            if "error:" in err.getvalue():
                self.assert_only_code_words(err.getvalue(), args)



if __name__ == "__main__":
    unittest.main()
