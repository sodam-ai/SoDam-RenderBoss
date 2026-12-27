"""STYLE-PICK-1227: cut_compare.py (the same file in tests/, codex/tests/ and agy/tests/). Small flat pictures only."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

HERE = Path(__file__).resolve().parents[1]
SCRIPT_DIRS = [path for path in (HERE / "scripts", HERE / "claude" / "plugins" / "sodam-renderboss" / "scripts",
                                 HERE / "plugins" / "architectural-render-guard" / "scripts",
                                 HERE / "plugins" / "sodam-renderboss" / "scripts")
               if (path / "render_gate.py").is_file()]
SCRIPT = HERE / "scripts" / "cut_compare.py"
if not SCRIPT.is_file():  # the agy edition keeps its scripts inside the plugin folder
    SCRIPT = HERE / "plugins" / "sodam-renderboss" / "scripts" / "cut_compare.py"
ALL_SAME = {"shape": "same", "color": "same", "position": "same"}


def thing(name: str = "green chair", cuts=(1, 2), **more) -> dict:
    return {"name": name, "cuts": list(cuts), **ALL_SAME, **more}


def named(item: dict, cuts: list) -> dict:
    """thing() counts the cuts 1, 2, ...; the record names each one by the id the sheet printed for it."""
    ids = {number: cut.get("id", number) for number, cut in enumerate(cuts, 1)}
    return {**item, "cuts": [ids.get(n, n) if type(n) is int else n for n in item["cuts"]]}


class Base(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.folder = Path(holder.name).resolve()
        self.root = self.folder / "work"
        (self.root / "out").mkdir(parents=True)
        for index, color in enumerate(((200, 60, 60), (60, 200, 60), (60, 60, 200)), 1):
            Image.new("RGB", (900, 600), color).save(self.root / "out" / f"{index}.png")

    def run_tool(self, *args: str, script: Path = SCRIPT) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(script), *args], capture_output=True,
                              text=True, encoding="utf-8", check=False, cwd=self.folder)

    def sheet(self, *cuts: str, out: str = "side.png", script: Path = SCRIPT) -> subprocess.CompletedProcess:
        return self.run_tool("sheet", "--root", str(self.root), "--cuts", *(cuts or ("out/1.png", "out/2.png")),
                             "--out", out, script=script)

    def record(self, objects: list, count: int = 2) -> dict:
        done = self.sheet(*[f"out/{n}.png" for n in range(1, count + 1)], out=f"s{len(self.files())}.png")
        self.assertEqual(done.returncode, 0, done.stderr)
        skeleton = json.loads(done.stdout)["record_skeleton"]
        skeleton["objects"] = [named(item, skeleton["cuts"]) for item in objects]
        return skeleton

    def table(self, record, script: Path = SCRIPT) -> subprocess.CompletedProcess:
        path = self.root / "record.json"
        path.write_text(record if isinstance(record, str) else json.dumps(record, ensure_ascii=False),
                        encoding="utf-8")
        return self.run_tool("table", "--root", str(self.root), "--record", "record.json", script=script)

    def files(self) -> list[str]:
        return sorted(path.relative_to(self.folder).as_posix() for path in self.folder.rglob("*"))

    def assert_refused(self, done: subprocess.CompletedProcess, part: str = "") -> None:
        self.assertEqual((done.returncode, done.stdout), (2, ""), done.stderr)
        self.assertNotIn("Traceback", done.stderr)
        self.assertIn(part, done.stderr)


class Sheet(Base):
    def test_every_edition_writes_one_new_picture_and_the_record_skeleton(self) -> None:
        for number, directory in enumerate(SCRIPT_DIRS):
            with self.subTest(script=directory):
                before = self.files()
                done = self.sheet("out/1.png", "out/2.png", "out/3.png", out=f"e{number}.png",
                                  script=directory / "cut_compare.py")
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(sorted(set(self.files()) - set(before)), [f"work/e{number}.png"])
                with Image.open(self.root / f"e{number}.png") as made:
                    self.assertEqual(made.size, (1920, 672))
                    self.assertEqual(made.getpixel((320, 352)), (200, 60, 60))
                    self.assertEqual(made.getpixel((960, 352)), (60, 200, 60))
                skeleton = json.loads(done.stdout)["record_skeleton"]
                self.assertEqual([cut["image"] for cut in skeleton["cuts"]], ["out/1.png", "out/2.png", "out/3.png"])
                self.assertEqual({len(cut["sha256"]) for cut in skeleton["cuts"]}, {64})

    def test_an_existing_file_is_never_replaced(self) -> None:
        (self.root / "side.png").write_bytes(b"mine")
        self.assert_refused(self.sheet(), "already exists")
        self.assertEqual((self.root / "side.png").read_bytes(), b"mine")
        self.assertEqual(list(self.root.glob("*.tmp")), [])

    def test_bad_names_paths_and_cut_lists_leave_nothing(self) -> None:
        (self.folder / "outside.png").write_bytes((self.root / "out" / "3.png").read_bytes())
        (self.root / "out" / "copy.png").write_bytes((self.root / "out" / "1.png").read_bytes())
        before = self.files()
        for out in ("con.png", "nul.png", "COM1.png", "out/x.png", "../x.png", "x.jpg", ".png", "a b.png"):
            with self.subTest(out=out):
                self.assert_refused(self.sheet(out=out), "--out")
        for cuts, part in ((("out/1.png",), "2..6"), (("out/1.png",) * 7, "2..6"),
                           (("out/1.png", "out/1.png"), "same picture"), (("out/1.png", "out/copy.png"), "same picture"),
                           (("out/1.png", "../outside.png"), "cut 2"),
                           (("out/1.png", str(self.folder / "outside.png")), "cut 2"),
                           (("out/1.png", "out/none.png"), "cut 2")):
            with self.subTest(cuts=cuts):
                self.assert_refused(self.sheet(*cuts), part)
        self.assertEqual(self.files(), before)

    def test_an_animation_is_not_a_cut(self) -> None:
        frames = [Image.new("RGB", (64, 64), color) for color in ((1, 2, 3), (200, 2, 3))]
        frames[0].save(self.root / "out" / "moving.png", save_all=True, append_images=frames[1:])
        self.assert_refused(self.sheet("out/1.png", "out/moving.png"), "more than one frame")

    def test_two_runs_with_one_name_leave_one_whole_picture(self) -> None:
        command = [sys.executable, "-B", str(SCRIPT), "sheet", "--root", str(self.root), "--cuts", "out/1.png",
                   "out/2.png", "--out", "race.png"]
        runs = [subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(4)]
        for run in runs:
            run.communicate(timeout=120)
        self.assertEqual(sorted(run.returncode for run in runs), [0, 2, 2, 2])
        with Image.open(self.root / "race.png") as made:
            made.load()
        self.assertEqual(list(self.root.glob("*.tmp")), [])

    def test_a_failed_save_removes_only_the_file_of_this_run(self) -> None:
        spec = importlib.util.spec_from_file_location("cut_compare_under_test", SCRIPT)
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        other = self.root / ".side.png.other.tmp"
        other.write_bytes(b"another run")
        final = self.root / "side.png"

        def broken(*_args, **_more):
            raise OSError("disk")

        def taken(*_args, **_more):
            final.write_bytes(b"another run")
            raise FileExistsError

        for failing, part in ((broken, "could not be saved"), (taken, "already exists")):
            with self.subTest(part=part):
                errors = io.StringIO()
                with mock.patch.object(os, "rename", failing), mock.patch.object(os, "link", failing), \
                        contextlib.redirect_stderr(errors), contextlib.redirect_stdout(io.StringIO()):
                    code = tool.main(["sheet", "--root", str(self.root), "--cuts", "out/1.png", "out/2.png",
                                      "--out", "side.png"])
                self.assertEqual(code, 2)
                self.assertIn(part, errors.getvalue())
                self.assertEqual(sorted(path.name for path in self.root.glob("*.tmp")), [other.name])
                self.assertEqual(final.exists(), failing is taken)
        self.assertEqual(final.read_bytes(), b"another run")


class Table(Base):
    def test_mismatches_are_listed_as_a_table(self) -> None:
        record = self.record([thing(color="different", note="darker in cut 2"), thing("책 3권")])
        for directory in SCRIPT_DIRS:
            with self.subTest(script=directory):
                done = self.table(record, script=directory / "cut_compare.py")
                self.assertEqual(done.returncode, 1, done.stderr)
                report = json.loads(done.stdout)
                self.assertEqual(report["result"], "mismatch_recorded")
                self.assertEqual(report["coverage"], "every_listed_object_judged")
                self.assertEqual(report["table"].split("\n"), [
                    "| Object | Cuts | Shape | Color | Position | Note |",
                    "| --- | --- | --- | --- | --- | --- |",
                    "| green chair | 1, 2 | same | different | same | darker in cut 2 |"])
                self.assertEqual([row["name"] for row in report["mismatches"]], ["green chair"])
                self.assertIn("did not look at any object", report["source"])
                self.assertIn("the user decides", report["next"])

    def test_no_mismatch_and_not_judged_are_two_different_things(self) -> None:
        cases = (([thing(cuts=(1, 2, 3))], 0, "every_listed_object_judged", []),
                 ([thing(cuts=(1, 2))], 3, "incomplete", [{"name": "green chair", "not_seen": [],
                                                           "cuts_not_compared": [3]}]),
                 ([thing(cuts=(3, 1, 2), shape="not_seen", color="not_seen", position="not_seen")], 3, "incomplete",
                  [{"name": "green chair", "not_seen": ["shape", "color", "position"], "cuts_not_compared": []}]))
        for objects, code, coverage, unjudged in cases:
            with self.subTest(objects=objects):
                before_record = self.record(objects, count=3)
                before = self.files()
                done = self.table(before_record)
                self.assertEqual(done.returncode, code, done.stderr)
                report = json.loads(done.stdout)
                self.assertEqual((report["result"], report["coverage"], report["unjudged"], report["table"]),
                                 ("no_mismatch_recorded", coverage, unjudged, ""))
                self.assertEqual(sorted(set(self.files()) - set(before)), ["work/record.json"]
                                 if "work/record.json" not in before else [])

    def test_the_record_belongs_to_those_cuts_in_that_order(self) -> None:
        record = self.record([thing()])
        swapped = json.loads(json.dumps(record))
        swapped["cuts"][0]["image"], swapped["cuts"][1]["image"] = "out/2.png", "out/1.png"
        self.assert_refused(self.table(swapped), "cut 1: a cut is not the file")
        twice = json.loads(json.dumps(record))
        twice["cuts"][1] = twice["cuts"][0]
        self.assert_refused(self.table(twice), "cut 2: two cuts are the same picture")
        Image.new("RGB", (900, 600), (9, 9, 9)).save(self.root / "out" / "2.png")
        self.assert_refused(self.table(record), "cut 2: a cut is not the file")

    def test_a_cut_moved_together_with_its_sha256_is_refused(self) -> None:
        record = self.record([thing()])
        moved = json.loads(json.dumps(record))
        moved["cuts"].reverse()  # picture and sha256 move together, so every file still matches its entry
        for directory in SCRIPT_DIRS:
            with self.subTest(script=directory):
                self.assert_refused(self.table(moved, script=directory / "cut_compare.py"),
                                    "cut 1: a cut is not the file")
        retyped = json.loads(json.dumps(record))
        retyped["cuts"][1]["id"] = "2-000000000000"
        self.assert_refused(self.table(retyped), "cut 2: a cut is not the file")

    def test_objects_written_for_other_cuts_are_refused(self) -> None:
        old = self.record([thing()])["objects"]
        reordered = json.loads(self.sheet("out/2.png", "out/1.png", out="other.png").stdout)["record_skeleton"]
        self.assert_refused(self.table({**reordered, "objects": old}), "the record is not valid")
        Image.new("RGB", (900, 600), (9, 9, 9)).save(self.root / "out" / "2.png")  # cut 2 is made again
        self.assert_refused(self.table({**self.record([]), "objects": old}), "the record is not valid")

    def test_a_record_that_is_not_exactly_as_described_is_refused(self) -> None:
        good = self.record([thing()])

        def with_objects(*objects):
            return {**good, "objects": [named(item, good["cuts"]) for item in objects]}

        self.assertEqual(self.table(with_objects(thing())).returncode, 0)  # each case below has one thing wrong
        first, second = (cut["id"] for cut in good["cuts"])
        bad = [{**good, "objects": [thing()]},  # cut numbers alone do not say which picture was looked at
               with_objects(thing(cuts=(first, "3-000000000000"))), with_objects(thing(cuts=(first, "2" + first[1:]))),
               with_objects(thing(cuts=(first, good["cuts"][1]["sha256"]))), with_objects(thing(cuts=(second, second))),
               with_objects(thing(cuts=([first], second))),
               {**good, "cuts": [{key: cut[key] for key in ("image", "sha256")} for cut in good["cuts"]]},
               {**good, "cuts": [{**good["cuts"][0], "id": 1}, good["cuts"][1]]},
               with_objects(), with_objects(thing(cuts=(1,))), with_objects(thing(cuts=(1, 1))),
               with_objects(thing(cuts=(1, 3))), with_objects(thing(cuts=(0, 1))), with_objects(thing(cuts=(True, 2))),
               with_objects(thing(cuts=(1.0, 2))), with_objects(thing(), thing("Green Chair", color="different")),
               with_objects(thing(), thing("green  chair")), with_objects(thing(), thing("\uff47reen chair")),
               with_objects(thing("caf\u00e9"), thing("cafe\u0301")),
               with_objects(thing(extra="x")), with_objects(thing(color="close")),
               with_objects({"name": "chair", "cuts": [1, 2]}), with_objects(thing("x" * 61)),
               with_objects(thing(note="x" * 121)), with_objects(thing("")), with_objects(thing(" chair")),
               with_objects(*[thing(f"thing {n}") for n in range(61)]),
               {**good, "version": True}, {**good, "version": 2}, {**good, "more": 1},
               {**good, "cuts": good["cuts"][:1]}, [good],
               json.dumps(good).replace('"version": 1', '"version": 1, "version": 1'),
               "{" * 100000, "not json", '{"version": NaN}']
        for character in ("|", "`", "[", "]", "<", ">", "\\", "*", "_", "!", "#", "&", "@", ":", "/", "\n", "\t",
                          "\u202e", "\u200b", "\x00", "\ud800"):
            bad.append(json.dumps(with_objects(thing(f"a{character}b"))))
            bad.append(json.dumps(with_objects(thing(note=f"a{character}b"))))
        bad.append(with_objects(thing("see www.example")))
        for record in bad:
            with self.subTest(record=str(record)[:200]):
                self.assert_refused(self.table(record), "the record is not valid")

    def test_nothing_typed_is_repeated(self) -> None:
        done = self.run_tool("table", "--root", str(self.root), "--record", "secret-name.json")
        self.assert_refused(done)
        self.assertNotIn("secret-name", done.stderr)
        done = self.run_tool("secret-command")
        self.assert_refused(done)
        self.assertNotIn("secret-command", done.stderr)


if __name__ == "__main__":
    unittest.main()
