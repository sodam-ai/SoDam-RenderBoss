"""R-072: render_gate.py video-check (the same file in tests/, codex/tests/ and agy/tests/).

Only small pictures drawn here are used. The command reads; it never writes. Exit 0: every cut may go into a
video, 1: some cut may not, 2: it could not be judged.
"""

from __future__ import annotations

import contextlib
import hashlib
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
SCRIPT_DIR = HERE / "scripts" if (HERE / "scripts" / "render_gate.py").is_file() else \
    HERE / "plugins" / "sodam-renderboss" / "scripts"
SCRIPT = SCRIPT_DIR / "render_gate.py"
sys.path.insert(0, str(SCRIPT_DIR))
_spec = importlib.util.spec_from_file_location("render_gate_video_under_test", SCRIPT)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

SECRET = "SECRETNAME"


def make_link(link: Path, target: Path) -> bool:
    try:
        if os.name == "nt":
            done = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True,
                                  check=False)
            return done.returncode == 0
        os.symlink(target, link, target_is_directory=True)
        return True
    except OSError:
        return False


def tree(folder: Path) -> list:
    return sorted((Path(base, name).relative_to(folder).as_posix(), Path(base, name).stat().st_mtime_ns)
                  for base, folders, files in os.walk(folder) for name in folders + files)


def cut(image: str, space: str = "interior", representative: bool | None = None) -> dict:
    value = {"image": image, "space": space}
    if representative is not None:
        value["representative"] = representative
    return value


def ai(item: int, verdict: str = "pass", sha: str | None = None, model: str = "codex", unseen=None) -> dict:
    record = {"item": item, "state": "review_recorded", "model": model, "verdict": verdict}
    if sha is not None:
        record["sha256"] = sha
    if unseen is not None:
        record["unseen"] = unseen
    return record


def person(item: int, verdict: str = "pass", sha: str | None = None, unseen=None) -> dict:
    record = ai(item, verdict, sha, unseen=unseen)
    record.update(state="human_confirmed", model=None)
    return record


class Base(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.parent = Path(holder.name).resolve()
        self.root = self.parent / "work"
        self.root.mkdir()
        self.shade = 0

    def picture(self, name: str) -> str:
        """A new flat picture (another colour every time); returns the sha256 of its file."""
        self.shade += 17
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (32, 24), (self.shade % 256, 90, 60)).save(path, "PNG")
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def write(self, name: str, value) -> str:
        text = value if isinstance(value, str) else json.dumps(value)
        (self.root / name).write_text(text, encoding="utf-8")
        return name

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), *args], capture_output=True,
                              text=True, encoding="utf-8", check=False)

    def files(self, cuts, records) -> list[str]:
        cuts = cuts if isinstance(cuts, str) else {"version": 1, "cuts": cuts}
        records = records if isinstance(records, str) else {"version": 1, "reviews": records}
        return ["video-check", "--root", str(self.root), "--cuts", self.write("cuts.json", cuts),
                "--record", self.write("reviews.json", records)]

    def judge(self, cuts, records) -> tuple[int, dict]:
        done = self.run_cli(*self.files(cuts, records))
        self.assertIn(done.returncode, (0, 1), done.stderr)
        answer = json.loads(done.stdout)
        self.assertEqual(answer["ready"], done.returncode == 0)
        return done.returncode, answer

    def reasons(self, cuts, records) -> list:
        return [entry["reason"] for entry in self.judge(cuts, records)[1]["cuts"]]

    def refused(self, cuts, records) -> str:
        done = self.run_cli(*self.files(cuts, records))
        self.assertEqual((done.returncode, done.stdout), (2, ""), done.stderr)
        self.assert_quiet(done.stderr)
        return done.stderr

    def assert_quiet(self, text: str) -> None:
        for word in (SECRET, str(self.parent), self.parent.name, "Traceback"):
            self.assertNotIn(word, text)

    def one(self) -> tuple[str, list[dict]]:
        """One interior picture, named as the representative."""
        return self.picture("a.png"), [cut("a.png", representative=True)]


class Ready(Base):
    def test_representatives_checked_by_a_person_and_the_rest_by_an_ai(self) -> None:
        a, b, c = (self.picture(f"{SECRET}/{name}.png") for name in "abc")
        cuts = [cut(f"{SECRET}/a.png", "interior", True), cut(f"{SECRET}/b.png", "interior"),
                cut(f"{SECRET}/c.png", "exterior", True)]
        records = [person(1, sha=a), ai(2, sha=b), person(3, sha=c), ai(3, sha=c)]
        before = None
        args = self.files(cuts, records)
        before = tree(self.root)
        done = self.run_cli(*args)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertEqual(tree(self.root), before)
        self.assert_quiet(done.stdout)
        answer = json.loads(done.stdout)
        self.assertEqual(set(answer), {"tool", "schema", "command", "run", "ready", "cuts", "spaces", "ai_only",
                                       "input_sha256", "notice"})
        self.assertEqual((answer["command"], answer["run"], answer["ready"]), ("video-check", "ok", True))
        self.assertEqual([entry["sha256"] for entry in answer["cuts"]], [a, b, c])
        self.assertEqual([entry["checked_by"] for entry in answer["cuts"]],
                         ["user_confirmation_claimed", "ai_only", "user_confirmation_claimed"])
        self.assertEqual([entry["cut"] for entry in answer["cuts"]], [1, 2, 3])
        self.assertEqual(answer["ai_only"], [2])
        self.assertEqual([(s["space"], s["representative_cut"], s["problem"]) for s in answer["spaces"]],
                         [("interior", 1, None), ("exterior", 3, None)])
        for words in ("no accepted pass record of a person for this file", "not verified"):
            self.assertIn(words, answer["notice"])
        self.assertEqual(answer["input_sha256"]["record"],
                         hashlib.sha256((self.root / "reviews.json").read_bytes()).hexdigest())
        self.assertEqual(answer["input_sha256"]["cuts"],
                         hashlib.sha256((self.root / "cuts.json").read_bytes()).hexdigest())

    def test_only_the_kinds_in_the_list_need_a_representative(self) -> None:
        sha, cuts = self.one()
        code, answer = self.judge(cuts, [person(1, sha=sha)])
        self.assertEqual((code, [s["space"] for s in answer["spaces"]]), (0, ["interior"]))

    def test_a_person_alone_is_enough_for_a_cut_that_is_not_a_representative(self) -> None:
        a, b = self.picture("a.png"), self.picture("b.png")
        self.assertEqual(self.reasons([cut("a.png", representative=True), cut("b.png")],
                                      [person(1, sha=a), person(2, sha=b)]), [None, None])

    def test_a_person_pass_answers_an_ai_that_asked_for_other_eyes(self) -> None:
        sha, cuts = self.one()
        self.assertEqual(self.reasons(cuts, [ai(1, "needs_eyes", sha)]), ["needs_eyes"])
        self.assertEqual(self.reasons(cuts, [ai(1, "needs_eyes", sha), person(1, sha=sha)]), [None])
        self.assertEqual(self.reasons(cuts, [ai(1, "needs_eyes"), person(1, sha=sha)]), [None])

    def test_a_reason_about_a_part_of_the_picture_is_shown_but_counts(self) -> None:
        sha, cuts = self.one()
        _, answer = self.judge(cuts, [person(1, sha=sha, unseen=["region_not_viewed"])])
        self.assertEqual((answer["cuts"][0]["reason"], answer["cuts"][0]["unseen"]), (None, ["region_not_viewed"]))

    def test_a_record_is_matched_by_the_bytes_not_by_the_number(self) -> None:
        a, b = self.picture("a.png"), self.picture("b.png")
        self.assertEqual(self.reasons([cut("b.png"), cut("a.png", representative=True)],
                                      [person(1, sha=a), ai(2, sha=b)]), [None, None])

    def test_the_same_picture_twice_with_one_kind_is_covered_by_one_record(self) -> None:
        sha = self.picture("a.png")
        self.assertEqual(self.reasons([cut("a.png", representative=True), cut("a.png")], [person(1, sha=sha)]),
                         [None, None])


class Refused(Base):
    def test_no_record_only_requested_and_each_verdict(self) -> None:
        sha, cuts = self.one()
        other = self.picture("other.png")
        requested = {"item": 1, "state": "review_requested", "model": None, "verdict": None, "sha256": sha}
        table = [
            ([ai(2, sha=other)], "no_record"),
            ([requested], "only_requested"),
            ([ai(1, "needs_eyes", sha)], "needs_eyes"),
            ([ai(1, "fail", sha)], "fail_recorded"),
            ([person(1, "needs_eyes", sha)], "user_needs_eyes"),
            ([person(1, "fail", sha)], "fail_recorded"),
            ([ai(1, sha=other), person(1, sha=other)], "other_file"),
            ([ai(1), person(1)], "record_without_sha"),
            ([ai(1, sha=sha)], "no_user_check"),
        ]
        for records, reason in table:
            with self.subTest(reason=reason):
                code, answer = self.judge(cuts, records)
                self.assertEqual((code, answer["cuts"][0]["reason"]), (1, reason))
                self.assertEqual(answer["cuts"][0]["message"], mod.VIDEO_REASONS[reason])
                self.assertFalse(answer["cuts"][0]["ready"])

    def test_a_picture_changed_after_the_check_is_another_file(self) -> None:
        sha, cuts = self.one()
        self.assertEqual(self.reasons(cuts, [person(1, sha=sha)]), [None])
        self.picture("a.png")
        self.assertEqual(self.reasons(cuts, [person(1, sha=sha)]), ["other_file"])

    def test_a_fail_of_the_same_bytes_wins_over_every_pass(self) -> None:
        sha, cuts = self.one()
        self.assertEqual(self.reasons(cuts, [person(1, sha=sha), ai(1, sha=sha), ai(1, "fail", sha, "claude")]),
                         ["fail_recorded"])

    def test_a_fail_without_sha_still_refuses_that_cut_number(self) -> None:
        sha, cuts = self.one()
        self.assertEqual(self.reasons(cuts, [person(1, sha=sha), ai(1, "fail")]), ["fail_recorded"])
        self.assertEqual(self.reasons(cuts, [person(1, sha=sha), person(1, "needs_eyes")]), ["user_needs_eyes"])

    def test_passes_of_someone_who_did_not_open_the_picture_count_for_nothing(self) -> None:
        sha, cuts = self.one()
        plain = [cut("a.png")]
        for code in ("not_opened", "reference_not_opened", "tool_unavailable", "unknown_value", "measured_only",
                     "something typed freely"):
            with self.subTest(code=code):
                records = [ai(1, sha=sha, model=name, unseen=[code]) for name in ("codex", "claude", "gemini")]
                _, answer = self.judge(plain, records)
                self.assertEqual(answer["cuts"][0]["reason"], "pass_not_seen")
                self.assertIsNone(answer["cuts"][0]["checked_by"])
                # a person who says pass but did not look is no evidence for a representative either
                self.assertEqual(self.reasons(cuts, [person(1, sha=sha, unseen=[code])]), ["pass_not_seen"])
                self.assertEqual(self.reasons(cuts, [ai(1, sha=sha), person(1, sha=sha, unseen=[code])]),
                                 ["no_user_check"])
                self.assertEqual(self.reasons(cuts, [ai(1, "needs_eyes", sha),
                                                     person(1, sha=sha, unseen=[code])]), ["needs_eyes"])

    def test_one_representative_for_each_kind(self) -> None:
        a, b, c = (self.picture(f"{name}.png") for name in "abc")
        records = [person(1, sha=a), person(2, sha=b), person(3, sha=c)]
        for cuts, expected in (
            ([cut("a.png"), cut("b.png"), cut("c.png", "exterior", True)],
             [("interior", None, "representative_missing"), ("exterior", 3, None)]),
            ([cut("a.png", representative=True), cut("b.png", representative=True), cut("c.png", "exterior", True)],
             [("interior", None, "representative_many"), ("exterior", 3, None)]),
            ([cut("a.png", representative=False), cut("b.png"), cut("c.png", "exterior")],
             [("interior", None, "representative_missing"), ("exterior", None, "representative_missing")]),
        ):
            with self.subTest(expected=expected):
                code, answer = self.judge(cuts, records)
                self.assertEqual(code, 1)
                self.assertEqual([(s["space"], s["representative_cut"], s["problem"]) for s in answer["spaces"]],
                                 expected)

    def test_the_same_bytes_with_two_kinds_are_refused(self) -> None:
        sha = self.picture("a.png")
        (self.root / "copy.png").write_bytes((self.root / "a.png").read_bytes())
        other = self.picture("b.png")
        cuts = [cut("a.png", "interior", True), cut("copy.png", "exterior", True), cut("b.png")]
        self.assertEqual(self.reasons(cuts, [person(1, sha=sha), person(3, sha=other)]),
                         ["space_conflict", "space_conflict", None])

    def test_a_picture_that_cannot_be_read_is_not_ready(self) -> None:
        sha = self.picture("a.png")
        (self.root / "words.png").write_bytes(b"not a picture at all")
        Image.new("RGB", (32, 24)).save(self.root / "moving.gif")
        (self.root / "folder.png").mkdir()
        cuts = [cut("a.png", representative=True), cut("missing.png"), cut("words.png"), cut("moving.gif"),
                cut("folder.png")]
        code, answer = self.judge(cuts, [person(1, sha=sha)])
        self.assertEqual(code, 1)
        self.assertEqual([entry["reason"] for entry in answer["cuts"]],
                         [None, "image_not_file", "image_unreadable", "image_format", "image_not_file"])
        self.assertEqual([entry["sha256"] for entry in answer["cuts"]], [sha, None, None, None, None])

    def test_a_hard_linked_picture_is_not_read(self) -> None:
        sha, cuts = self.one()
        os.link(self.root / "a.png", self.root / "second.png")
        self.assertEqual(self.reasons(cuts, [person(1, sha=sha)]), ["image_not_file"])


class Records(Base):
    def test_one_picture_checked_again_after_it_changed(self) -> None:
        old = self.picture("a.png")
        new = self.picture("a.png")
        records = [ai(1, "fail", old), ai(1, sha=new), person(1, "needs_eyes", old), person(1, sha=new)]
        self.assertEqual(self.reasons([cut("a.png", representative=True)], records), [None])

    def test_the_same_bytes_state_and_model_twice_is_refused_whatever_the_number(self) -> None:
        sha, cuts = self.one()
        for records in ([ai(1, sha=sha), ai(2, "fail", sha)], [person(1, sha=sha), person(9, sha=sha)],
                        [ai(1), ai(1)]):
            with self.subTest(records=records):
                self.assertIn(mod.SENTENCES["video_records"], self.refused(cuts, records))

    def test_a_refused_record_list_states_no_rule_that_only_review_has(self) -> None:
        sha, cuts = self.one()
        same_reason = [ai(1, sha=sha, unseen=["region_not_viewed"]),
                       ai(1, sha=sha, model="claude", unseen=["region_not_viewed"]), person(1, sha=sha)]
        self.assertEqual(self.reasons(cuts, same_reason), [None])
        done = self.run_cli("review", "--root", str(self.root), "--record", "reviews.json")
        self.assertEqual((done.returncode, done.stderr),
                         (2, "render_gate.py: error: review: " + mod.SENTENCES["review_records"] + "\n"))
        message = self.refused(cuts, [ai(1, sha=sha), ai(1, sha=sha)])
        self.assertIn("video-check: the review record list is not valid", message)
        for words in ("different reasons", "two records", "--template", "--of"):
            with self.subTest(words=words):
                self.assertIn(words, mod.SENTENCES["review_records"])
                self.assertNotIn(words, message)

    def test_a_person_record_without_sha256_is_not_called_no_human_check(self) -> None:
        a, b = self.picture("a.png"), self.picture("b.png")
        records = [person(1, sha=a), ai(2, sha=b), person(2)]  # the last one does not say which file
        code, answer = self.judge([cut("a.png", representative=True), cut("b.png")], records)
        self.assertEqual((code, answer["ai_only"]), (0, [2]))
        sentence = "no accepted pass record of a person for this file"
        self.assertIn(sentence, answer["notice"])
        self.assertNotIn("NO human check", answer["notice"])
        for reason, extra in (("no_user_check", []), ("needs_eyes", [ai(2, "needs_eyes", b, model="claude")])):
            with self.subTest(reason=reason):
                entry = self.judge([cut("a.png"), cut("b.png", representative=True)], records + extra)[1]["cuts"][1]
                self.assertEqual(entry["reason"], reason)
                self.assertIn(sentence, entry["message"])

    def test_the_sha256_of_a_record_has_one_shape(self) -> None:
        sha, cuts = self.one()
        for bad in (None, sha.upper(), sha[:-1], sha + "0", sha + "\n", " " + sha, "g" * 64, 5, [sha], ""):
            with self.subTest(bad=bad):
                record = ai(1)
                record["sha256"] = bad
                self.assertIn("video-check: ", self.refused(cuts, [record]))

    def test_the_review_command_takes_sha256_and_answers_as_before_without_it(self) -> None:
        sha = self.picture("a.png")
        self.write("reviews.json", {"version": 1, "reviews": [ai(1, sha=sha), ai(2)]})
        done = self.run_cli("review", "--root", str(self.root), "--record", "reviews.json")
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        entries = json.loads(done.stdout)["reviews"]
        self.assertEqual(entries[0]["sha256"], sha)
        self.assertEqual(set(entries[1]), {"review_id", "item", "state", "model", "verdict", "unseen"})


class CutList(Base):
    def test_the_cut_list_has_one_shape(self) -> None:
        sha = self.picture("a.png")
        records = [person(1, sha=sha)]
        good = cut("a.png", representative=True)
        documents = {
            "repeated key": '{"version":1,"cuts":[{"image":"a.png","space":"interior","space":"exterior"}]}',
            "repeated top key": '{"version":1,"version":1,"cuts":[{"image":"a.png","space":"interior"}]}',
            "representative 1": {"version": 1, "cuts": [dict(good, representative=1)]},
            "representative 0": {"version": 1, "cuts": [dict(good, representative=0)]},
            "representative text": {"version": 1, "cuts": [dict(good, representative="true")]},
            "representative null": {"version": 1, "cuts": [dict(good, representative=None)]},
            "space other": {"version": 1, "cuts": [dict(good, space="inside")]},
            "space newline": {"version": 1, "cuts": [dict(good, space="interior\n")]},
            "space list": {"version": 1, "cuts": [dict(good, space=["interior"])]},
            "space missing": {"version": 1, "cuts": [{"image": "a.png"}]},
            "image number": {"version": 1, "cuts": [dict(good, image=1)]},
            "extra key": {"version": 1, "cuts": [dict(good, sha256=sha)]},
            "extra top key": {"version": 1, "cuts": [good], "note": SECRET},
            "version 2": {"version": 2, "cuts": [good]},
            "version true": {"version": True, "cuts": [good]},
            "no cuts": {"version": 1, "cuts": []},
            "51 cuts": {"version": 1, "cuts": [good] * 51},
            "not an object": [good],
            "not json": "{" + SECRET,
            "float": '{"version":1.0,"cuts":[{"image":"a.png","space":"interior"}]}',
            "deep": "[" * 100000,
        }
        for label, document in documents.items():
            with self.subTest(label=label):
                text = document if isinstance(document, str) else json.dumps(document)
                self.assertIn(mod.SENTENCES["cuts"], self.refused(text, records))
        self.assertEqual(self.judge([good] * 50, records)[1]["cuts"][49]["cut"], 50)


class PeopleAndLens(Base):
    """The optional cut list fields representative_people, lens_mm, lens_reason and people_none_reason."""

    def test_a_people_picture_needs_a_person_and_is_not_counted_as_a_representative(self) -> None:
        a, b, c = (self.picture(f"{name}.png") for name in "abc")
        cuts = [cut("a.png", representative=True), dict(cut("b.png"), representative_people=True),
                dict(cut("c.png"), representative_people=True)]
        code, answer = self.judge(cuts, [person(1, sha=a), ai(2, sha=b), person(3, sha=c)])
        self.assertEqual(code, 1)
        self.assertEqual([entry["reason"] for entry in answer["cuts"]], [None, "no_user_check", None])
        self.assertIn("representative_people", answer["cuts"][1]["message"])
        code, answer = self.judge(cuts, [person(1, sha=a), person(2, sha=b), person(3, sha=c)])
        self.assertEqual(code, 0)
        self.assertEqual([entry["representative"] for entry in answer["cuts"]], [True, False, False])
        self.assertEqual([(s["representative_cut"], s["problem"]) for s in answer["spaces"]], [(1, None)])

    def test_a_people_picture_does_not_stand_in_for_the_representative_of_its_kind(self) -> None:
        sha = self.picture("a.png")
        code, answer = self.judge([dict(cut("a.png"), representative_people=True)], [person(1, sha=sha)])
        self.assertEqual((code, answer["spaces"][0]["problem"]), (1, "representative_missing"))

    def test_a_cut_marked_with_both_keys_is_the_representative_of_its_kind_and_needs_a_person(self) -> None:
        sha = self.picture("a.png")
        both = [dict(cut("a.png", representative=True), representative_people=True)]
        code, answer = self.judge(both, [person(1, sha=sha)])
        self.assertEqual((code, answer["cuts"][0]["representative"]), (0, True))
        self.assertEqual([(s["representative_cut"], s["problem"]) for s in answer["spaces"]], [(1, None)])
        code, answer = self.judge(both, [ai(1, sha=sha)])
        self.assertEqual((code, answer["cuts"][0]["reason"]), (1, "no_user_check"))

    def test_representative_people_false_is_an_ordinary_cut(self) -> None:
        a, b = self.picture("a.png"), self.picture("b.png")
        cuts = [cut("a.png", representative=True), dict(cut("b.png"), representative_people=False)]
        self.assertEqual(self.reasons(cuts, [person(1, sha=a), ai(2, sha=b)]), [None, None])

    def test_lens_and_reason_texts_are_taken_and_change_nothing(self) -> None:
        sha, cuts = self.one()
        records = [person(1, sha=sha)]
        plain = self.judge(cuts, records)[1]
        for lens in (28, 24.5, 35.0):
            with self.subTest(lens=lens):
                wide = [dict(cuts[0], lens_mm=lens, lens_reason="a small room")]
                _, answer = self.judge(wide, records)
                for name in ("cuts", "spaces", "ai_only", "ready"):
                    self.assertEqual(answer[name], plain[name])
        document = json.dumps({"version": 1, "cuts": cuts, "people_none_reason": "no room for a person"})
        done = self.run_cli(*self.files(document, records))
        self.assertEqual((done.returncode, done.stderr), (0, ""))

    def test_a_wrong_type_in_a_new_field_is_refused(self) -> None:
        sha, cuts = self.one()
        records = [person(1, sha=sha)]
        good = cuts[0]
        head = '{"version":1,"cuts":[{"image":"a.png","space":"interior","representative":true,"lens_mm":'
        documents = {
            **{f"{name} {value!r}": {"version": 1, "cuts": [dict(good, **{name: value})]}
               for name, values in (("representative_people", (1, 0, "true", None, 1.5)),
                                    ("lens_mm", ("28", True, None, [28], {})),
                                    ("lens_reason", (5, None, 1.5, ["wide"])))
               for value in values},
            **{f"people_none_reason {value!r}": {"version": 1, "cuts": [good], "people_none_reason": value}
               for value in (5, None, True, [], 1.5)},
            "lens too large for a number": head + "1e999}]}",
            "lens not a number": head + "NaN}]}",
            "lens infinite": head + "Infinity}]}",
            "lens long whole number": head + "1234567}]}",
            "unknown key beside the new ones": {"version": 1, "cuts": [dict(good, lens="wide")]},
            "cut key at the top": {"version": 1, "cuts": [good], "lens_mm": 28},
            "top key in a cut": {"version": 1, "cuts": [dict(good, people_none_reason="x")]},
        }
        for label, document in documents.items():
            with self.subTest(label=label):
                text = document if isinstance(document, str) else json.dumps(document)
                self.assertIn(mod.SENTENCES["cuts"], self.refused(text, records))

    def test_the_help_names_the_new_fields(self) -> None:
        shown = self.run_cli("--help")
        self.assertEqual(shown.returncode, 0)
        for name in ("representative_people", "lens_mm", "lens_reason", "people_none_reason"):
            self.assertIn(name, shown.stdout)


class Boundary(Base):
    def test_no_path_of_the_three_inputs_may_leave_the_work_folder(self) -> None:
        sha, cuts = self.one()
        outside = self.parent / "outside"
        outside.mkdir()
        Image.new("RGB", (32, 24)).save(outside / f"{SECRET}.png")
        (outside / "list.json").write_text(json.dumps({"version": 1, "cuts": cuts}), encoding="utf-8")
        (outside / "records.json").write_text(json.dumps({"version": 1, "reviews": [person(1, sha=sha)]}),
                                              encoding="utf-8")
        linked = make_link(self.root / "link", outside)
        bad = [str(outside / f"{SECRET}.png"), f"../outside/{SECRET}.png", "C:x.png", "\\\\server\\share\\x.png",
               "a.png:stream", "NUL"]
        if linked:
            bad.append(f"link/{SECRET}.png")
        for path in bad:
            with self.subTest(path=path):
                self.refused([cut("a.png", representative=True), cut(path)], [person(1, sha=sha)])
        args = self.files(cuts, [person(1, sha=sha)])
        others = {"--cuts": [str(outside / "list.json"), "../outside/list.json"],
                  "--record": [str(outside / "records.json"), "../outside/records.json"]}
        if linked:
            others["--cuts"].append("link/list.json")
            others["--record"].append("link/records.json")
        for option, paths in others.items():
            for path in paths:
                with self.subTest(option=option, path=path):
                    changed = list(args)
                    changed[changed.index(option) + 1] = path
                    done = self.run_cli(*changed)
                    self.assertEqual((done.returncode, done.stdout), (2, ""), done.stderr)
                    self.assert_quiet(done.stderr)
        if not linked:
            self.skipTest("this system made no link; the other paths were checked")

    def test_the_three_inputs_share_one_size_budget_and_a_file_limit(self) -> None:
        sha, cuts = self.one()
        args = self.files(cuts, [person(1, sha=sha)])
        total = sum((self.root / name).stat().st_size for name in ("cuts.json", "reviews.json", "a.png"))
        for limit, expected in ((total, 0), (total - 1, 2)):
            with self.subTest(limit=limit - total), mock.patch.object(mod, "MAX_BATCH_BYTES", limit):
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    self.assertEqual(mod.main(args), expected, err.getvalue())
        with mock.patch.object(mod, "MAX_REQUEST_BYTES", 10):
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(mod.main(args), 2)
        with mock.patch.object(mod, "MAX_IMAGE_BYTES", 10):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(mod.main(args), 1)
            self.assertEqual(json.loads(out.getvalue())["cuts"][0]["reason"], "image_too_large")

    def test_usage_errors_and_help(self) -> None:
        done = self.run_cli("video-check", "--cuts", "cuts.json")
        self.assertEqual((done.returncode, done.stdout), (2, ""))
        self.assertIn("video-check: ", done.stderr)
        done = self.run_cli("video-check", "--root", str(self.root), "--cuts", "none.json", "--record", "none.json")
        self.assertEqual((done.returncode, done.stdout), (2, ""))
        self.assertIn("video-check: ", done.stderr)
        shown = self.run_cli("--help")
        self.assertEqual(shown.returncode, 0)
        self.assertIn("video-check", shown.stdout)


if __name__ == "__main__":
    unittest.main()
