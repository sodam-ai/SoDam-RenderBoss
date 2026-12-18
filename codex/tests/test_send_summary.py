"""R-051: read-only `--summarize-sends <folder> [--limit N]` and the closed option lists (--init, --summarize-sends)."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import render_guard

SCRIPT = Path(render_guard.__file__).resolve()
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


if __name__ == "__main__":
    unittest.main()
