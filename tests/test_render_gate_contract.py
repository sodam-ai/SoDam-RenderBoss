"""The calling contract of scripts/render_gate.py, schema 1 (the same file runs in the Claude, Codex and Antigravity
editions).

Three things are pinned here, none of them by changing the program:
1. SHAPE: the exact keys, types and value sets of every answer (the tables CHECK_*, REVIEW_* and the enum sets below are
   the facts the contract document copies).
2. EXAMPLES: real runs on pictures drawn here (exit 0 with hints, result left out, null scores, exit 1 with a partial
   answer, exit 2 with empty stdout, review frame and records). A value that depends on the machine (a hash, a byte
   count, a hint score) is compared by its kind only; every other value is compared exactly.
3. CONSUMER: consume() is the reference reading of an answer by a calling tool. It never returns a pass: it returns
   UNKNOWN or HINTS. The tests break answers one field at a time (every field of every table) and require UNKNOWN.

Rules the contract states (see docs/render_gate-contract.md in the root edition):
- a field may be ADDED without a new schema number; a rename, a removal, a changed type or meaning needs schema 2;
- the input "version" and the output "schema" are two different contracts that happen to be 1 today;
- exit status (exit, run), hints (findings, problems) and human review evidence (review) are three different things.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import random
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parents[1]
SCRIPT_DIR = HERE / "scripts" if (HERE / "scripts" / "render_gate.py").is_file() else \
    HERE / "plugins" / "sodam-renderboss" / "scripts"
SCRIPT = SCRIPT_DIR / "render_gate.py"
IS_ROOT_EDITION = (HERE / "docs").is_dir() and (HERE / "scripts" / "render_gate.py").is_file() \
    and (HERE / "codex").is_dir()
sys.path.insert(0, str(SCRIPT_DIR))
_spec = importlib.util.spec_from_file_location("render_gate_contract_under_test", SCRIPT)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

NONE = type(None)
S, I, B, N, L, D = (str,), (int,), (bool,), (NONE,), (list,), (dict,)

# ---------------------------------------------------------------------------------------------------- the tables
# name -> allowed types (exact: a bool is not an int). Every key is always present; "nullable" is in the types.
CHECK_TOP = {"tool": S, "schema": I, "command": S, "run": S, "items": L, "findings_total": I, "needs_other_eyes": B,
             "problems_total": I, "limits": D, "notice": S}
CHECK_LIMITS = {"grid_limit_permille": I, "empty_limit_permille": I, "enlarge_limit_x1000": I, "analysis_edge": I,
                "files": I}
CHECK_ITEM = {"id": I, "original": D + N, "result": D + N, "person": S, "derived": L, "findings": L, "problems": L,
              "needs_other_eyes": B, "review": D}
CHECK_PICTURE = {"width": I, "height": I, "bytes": I, "sha256": S, "grid_score_permille": I + N, "grid_reason": S + N,
                 "empty_permille": I + N, "empty_reason": S + N}
CHECK_RESULT_EXTRA = {"aspect_changed": B + N, "scale_x1000": I + N, "enlarged": B + N}
CHECK_DERIVED = {"kind": S, "declared": L, "actual": L + N, "sha256": S + N, "status": S, "code": S + N}
CHECK_REVIEW = {"state": S + N, "model": N, "verdict": N}
REVIEW_TOP = {"tool": S, "schema": I, "command": S, "run": S, "reviews": L, "input_sha256": S + N, "models": L,
              "verdicts": L, "notice": S, "unseen_report": D, "contradictions": L, "unseen_codes": L}
REVIEW_ENTRY = {"review_id": I, "item": I, "state": S, "model": S + N, "verdict": S + N, "unseen": L}
REVIEW_UNSEEN_REPORT = {"schema": I, "unseen_total": I, "unreviewed_total": I + N, "contradictions_total": I,
                        "coverage": S, "unseen_items": L}
REVIEW_UNSEEN_ITEM = {"id": I, "what": S, "reason": S, "how": S}
REVIEW_CONTRADICTION = {"review_id": I, "item": I, "code": S}

DERIVED_STATUS = ("ok", "mismatch", "missing", "unchecked")
GRID_REASON = ("too_small", "flat")
EMPTY_REASON = ("too_small",)
CHECK_REVIEW_STATE = ("review_requested",)  # or null; human_confirmed exists only in the review command
FINDINGS = frozenset({"original_grid_repeat", "original_mostly_empty", "result_grid_repeat", "result_mostly_empty",
                      "aspect_changed", "enlarged", "result_is_original", "derived_mismatch", "derived_missing",
                      "derived_unchecked"})
# a code a single picture can fail with (the others are refusals of the whole command: exit 2, no answer)
PROBLEM_CODES = frozenset(mod.SENTENCES) - mod.FATAL - {"interrupted", "internal"}
PROBLEMS = frozenset({f"{role}_{code}" for role in ("original", "result") for code in PROBLEM_CODES}
                     | {"derived_missing"} | {f"derived_{code}" for code in PROBLEM_CODES})

# name -> the set of values, as the contract document lists them (one table per name)
ENUMS = {
    "enum.kinds": frozenset(mod.KINDS),
    "enum.states": frozenset(mod.STATES),
    "enum.verdicts": frozenset(mod.VERDICTS),
    "enum.models": frozenset(mod.MODELS),
    "enum.derived_status": frozenset(DERIVED_STATUS),
    "enum.grid_reason": frozenset(GRID_REASON),
    "enum.empty_reason": frozenset(EMPTY_REASON),
    "enum.findings": FINDINGS,
    "enum.problems": PROBLEMS,
    "enum.unseen_codes": frozenset(mod.UNSEEN_CODES),
    "enum.contradiction_codes": frozenset(mod.CONTRADICTION_CODES),
    "enum.unseen_what": frozenset(mod.UNSEEN_WHAT),
    "enum.unseen_how": frozenset(mod.UNSEEN_HOW),
    "enum.coverage": frozenset(mod.COVERAGE_VALUES),
}
FIELD_TABLES = {
    "check.top": CHECK_TOP, "check.limits": CHECK_LIMITS, "check.item": CHECK_ITEM, "check.picture": CHECK_PICTURE,
    "check.result_extra": CHECK_RESULT_EXTRA, "check.derived": CHECK_DERIVED, "check.review": CHECK_REVIEW,
    "review.top": REVIEW_TOP, "review.entry": REVIEW_ENTRY,
    "review.unseen_report": REVIEW_UNSEEN_REPORT, "review.unseen_item": REVIEW_UNSEEN_ITEM,
    "review.contradiction": REVIEW_CONTRADICTION,
}
CONTRACT_TABLES = {**{name: frozenset(table) for name, table in FIELD_TABLES.items()}, **ENUMS}


# ---------------------------------------------------------------------------------------------- the reference reader
def shape_problems(value, table: dict, where: str) -> list[str]:
    """Every key of the table must be there with an exact type. Extra keys are NOT a problem (a field may be added)."""
    if not isinstance(value, dict):
        return [f"{where}: not an object"]
    found = []
    for key, types in table.items():
        if key not in value:
            found.append(f"{where}.{key}: missing")
        elif type(value[key]) not in types:
            found.append(f"{where}.{key}: wrong type")
    return found


def parse_one_line(text: str):
    """The answer is one JSON line with no repeated key. Anything else (empty, cut, two lines, repeats) is None."""
    def pairs(items):
        keys = [key for key, _ in items]
        if len(set(keys)) != len(keys):
            raise ValueError("repeated key")
        return dict(items)

    if not text.endswith("\n") or text.count("\n") != 1:
        return None
    try:
        return json.loads(text, object_pairs_hook=pairs)
    except ValueError:
        return None


def unknown(reason: str) -> dict:
    return {"status": "UNKNOWN", "reason": reason}


def consume(command: str, exit_code, stdout: str, timed_out: bool = False) -> dict:
    """How a calling tool must read an answer. It never says PASS: render_gate gives hints, not a verdict.
    Returns {"status": "UNKNOWN", "reason": ...} or {"status": "HINTS", ...}."""
    if timed_out:
        return unknown("timed out")
    if exit_code != 0:
        return unknown(f"exit {exit_code}")  # 1 = partial answer, 2 = refused: both UNKNOWN
    answer = parse_one_line(stdout)
    if answer is None:
        return unknown("no single JSON line")
    top = CHECK_TOP if command == "check" else REVIEW_TOP
    problems = shape_problems(answer, top, "top")
    if problems:
        return unknown(problems[0])
    if answer["tool"] != "render_gate" or answer["command"] != command:
        return unknown("not the expected tool or command")
    if answer["schema"] != 1:
        return unknown("schema not known")
    if answer["run"] != "ok":
        return unknown("run is not ok")
    return (consume_check if command == "check" else consume_review)(answer)


def consume_check(answer: dict) -> dict:
    found = shape_problems(answer["limits"], CHECK_LIMITS, "limits")
    items = answer["items"]
    if not 1 <= len(items) <= mod.MAX_ITEMS:
        return unknown("items count")
    cannot_judge = []
    for position, item in enumerate(items, 1):
        found += shape_problems(item, CHECK_ITEM, f"items[{position}]")
        if found:
            return unknown(found[0])
        if item["id"] != position or not 1 <= item["id"] <= mod.MAX_ITEMS:
            return unknown("item id is not its place 1..50")
        if item["person"] != "unknown":
            return unknown("person is not unknown")
        for role, extra in (("original", {}), ("result", CHECK_RESULT_EXTRA)):
            picture = item[role]
            if picture is not None:
                found += shape_problems(picture, {**CHECK_PICTURE, **extra}, f"items[{position}].{role}")
                if not found and ((picture["grid_reason"] not in (*GRID_REASON, None))
                                  or (picture["empty_reason"] not in (*EMPTY_REASON, None))):
                    return unknown("reason not in the contract")
        for entry in item["derived"]:
            found += shape_problems(entry, CHECK_DERIVED, f"items[{position}].derived")
            if not found and (entry["kind"] not in mod.KINDS or entry["status"] not in DERIVED_STATUS
                              or (entry["code"] is not None and entry["code"] not in PROBLEM_CODES)):
                return unknown("derived value not in the contract")
        found += shape_problems(item["review"], CHECK_REVIEW, f"items[{position}].review")
        if found:
            return unknown(found[0])
        if item["review"]["state"] not in (*CHECK_REVIEW_STATE, None):
            return unknown("review state not in the contract")
        if any(type(name) is not str or name not in FINDINGS for name in item["findings"]):
            return unknown("finding not in the contract")
        if any(type(name) is not str or name not in PROBLEMS for name in item["problems"]):
            return unknown("problem not in the contract")
        if item["needs_other_eyes"] != bool(item["findings"] or item["problems"]):
            return unknown("item needs_other_eyes contradicts its findings and problems")
        if item["original"] is None or item["result"] is None:
            cannot_judge.append(position)  # no original read, or no result asked for: this item has nothing to judge
    if answer["needs_other_eyes"] != any(item["needs_other_eyes"] for item in items):
        return unknown("top needs_other_eyes contradicts the items")
    if answer["findings_total"] != sum(len(item["findings"]) for item in items) \
            or answer["problems_total"] != sum(len(item["problems"]) for item in items):
        return unknown("a total contradicts the items")
    if answer["problems_total"] != 0:
        return unknown("exit 0 with problems")  # exit 0 means every file was read
    # Review is a separate idea from the run and the hints: this answer carries no human review evidence at all
    # (item.review is only "requested" or empty), so the answer is HINTS with "no review evidence", never UNKNOWN
    # for that reason and never a pass. Review evidence is read from the review command's answer only.
    return {"status": "HINTS", "items_without_judgement": cannot_judge,
            "needs_other_eyes": answer["needs_other_eyes"], "review_evidence": "none"}


def consume_review(answer: dict) -> dict:
    records, seen, kept = answer["reviews"], set(), []
    if not 1 <= len(records) <= mod.MAX_REVIEWS:
        return unknown("reviews count")
    for name, listed, allowed in (("models", answer["models"], mod.MODELS), ("verdicts", answer["verdicts"], mod.VERDICTS)):
        if any(type(value) is not str or value not in allowed for value in listed):
            return unknown(f"{name} list has a value that is not in the contract")
    for position, record in enumerate(records, 1):
        found = shape_problems(record, REVIEW_ENTRY, f"reviews[{position}]")
        if found:
            return unknown(found[0])
        if record["review_id"] != position or not 1 <= record["item"] <= mod.MAX_ITEMS:
            return unknown("number out of order or range")
        state, model, verdict = record["state"], record["model"], record["verdict"]
        if state not in mod.STATES or (model is not None and model not in mod.MODELS) \
                or (verdict is not None and verdict not in mod.VERDICTS):
            return unknown("value not in the contract")
        wanted = {"review_requested": (False, False), "review_recorded": (True, True),
                  "human_confirmed": (False, True)}[state]
        if (model is not None, verdict is not None) != wanted:
            return unknown("state does not fit model and verdict")
        if (record["item"], state, model) in seen:
            return unknown("repeated record")
        seen.add((record["item"], state, model))
        if any(type(code) is not str or code not in mod.UNSEEN_CODES for code in record["unseen"]):
            return unknown("unseen code not in the contract")
        kept.append({"item": record["item"], "state": state, "model": model, "verdict": verdict})
    report = answer["unseen_report"]
    found = shape_problems(report, REVIEW_UNSEEN_REPORT, "unseen_report")
    if found:
        return unknown(found[0])
    # coverage has no "complete" value: any value outside the three is a newer or a broken answer, never a good one
    if report["coverage"] not in mod.COVERAGE_VALUES:
        return unknown("coverage not in the contract")
    for entry in report["unseen_items"]:
        found = shape_problems(entry, REVIEW_UNSEEN_ITEM, "unseen_items")
        if found:
            return unknown(found[0])
        if entry["what"] not in mod.UNSEEN_WHAT or entry["how"] not in mod.UNSEEN_HOW \
                or entry["reason"] not in mod.UNSEEN_CODES:
            return unknown("unseen item value not in the contract")
    for entry in answer["contradictions"]:
        found = shape_problems(entry, REVIEW_CONTRADICTION, "contradictions")
        if found:
            return unknown(found[0])
        if entry["code"] not in mod.CONTRADICTION_CODES:
            return unknown("contradiction code not in the contract")
    if report["unseen_total"] != len(report["unseen_items"]) \
            or report["contradictions_total"] != len(answer["contradictions"]):
        return unknown("a total contradicts its list")
    # What was typed is kept as it is (state and the original verdict together). human_confirmed is only what the
    # typed file says: the program does not check who wrote it, so no approval signal is returned from here.
    # The unseen part is only shown: a null unreviewed_total means the scope is unknown, never "nothing is missing".
    return {"status": "HINTS", "records": kept,
            "unseen": {"unseen_total": report["unseen_total"], "unreviewed_total": report["unreviewed_total"],
                       "contradictions_total": report["contradictions_total"], "coverage": report["coverage"]}}


# ------------------------------------------------------------------------------------------------- real runs
def noise(size: tuple[int, int], seed: int = 1) -> Image.Image:
    generator = random.Random(seed)
    return Image.frombytes("RGB", size, bytes(generator.randrange(256) for _ in range(size[0] * size[1] * 3)))


class Runs(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name).resolve() / "work"
        self.root.mkdir()

    def save(self, name: str, picture: Image.Image) -> str:
        (self.root / name).parent.mkdir(parents=True, exist_ok=True)
        picture.save(self.root / name)
        return name

    def example_pictures(self) -> None:
        """The pictures behind the three calls of the contract document (example 1 and example 3 share the original)."""
        original = noise((200, 150), 1)
        self.save("in/a.png", original)
        self.save("out/a.png", original.resize((300, 225), Image.NEAREST))
        self.save("out/a-thumb.png", original.resize((160, 120), Image.NEAREST))

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), *args], capture_output=True,
                              text=True, encoding="utf-8", check=False, timeout=120)

    def write(self, name: str, text: str) -> str:
        (self.root / name).write_text(text, encoding="utf-8")
        return name

    def check(self, items: list[dict]) -> subprocess.CompletedProcess:
        name = self.write("requests.json", json.dumps({"version": 1, "items": items}))
        return self.run_cli("check", "--root", str(self.root), "--requests", name)

    def review(self, records: list[dict]) -> subprocess.CompletedProcess:
        name = self.write("reviews.json", json.dumps({"version": 1, "reviews": records}))
        return self.run_cli("review", "--root", str(self.root), "--record", name)


def kinds_only(value):
    """The same answer with the machine-dependent values replaced by their kind (the rest stays exact)."""
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key in ("sha256", "input_sha256") and item is not None:
                out[key] = "<sha256>"
            elif key == "bytes" or (key in ("grid_score_permille", "empty_permille") and item is not None):
                out[key] = "<int>"
            else:
                out[key] = kinds_only(item)
        return out
    if isinstance(value, list):
        return [kinds_only(item) for item in value]
    return value


# the notice sentences are part of the contract wording and are read from the program, not copied here
LIMITS_NOW = {"grid_limit_permille": mod.GRID_LIMIT, "empty_limit_permille": mod.EMPTY_LIMIT,
              "enlarge_limit_x1000": mod.DEFAULT_ENLARGE_LIMIT, "analysis_edge": mod.ANALYSIS_EDGE,
              "files": mod.MAX_FILES}


class ExampleTests(Runs):
    def example_exit_0_with_hints(self) -> subprocess.CompletedProcess:
        self.example_pictures()
        return self.check([{"id": "a", "original": "in/a.png", "result": "out/a.png",
                            "derived": [{"kind": "thumbnail", "path": "out/a-thumb.png", "size": [320, 180]}]}])

    def test_example_1_exit_0_with_hints_is_still_only_a_hint(self) -> None:
        done = self.example_exit_0_with_hints()
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        answer = json.loads(done.stdout)
        item = answer["items"][0]
        self.assertEqual(answer["run"], "ok")
        self.assertEqual(item["findings"], ["derived_mismatch", "enlarged"])  # exit 0 and still two hints
        self.assertEqual(item["problems"], [])
        self.assertTrue(item["needs_other_eyes"] and answer["needs_other_eyes"])
        self.assertEqual(item["review"], {"state": "review_requested", "model": None, "verdict": None})
        self.assertEqual(item["derived"][0]["status"], "mismatch")
        self.assertEqual(item["derived"][0]["declared"], [320, 180])
        self.assertEqual(item["derived"][0]["actual"], [160, 120])
        self.assertEqual((item["result"]["aspect_changed"], item["result"]["scale_x1000"], item["result"]["enlarged"]),
                         (False, 1500, True))
        self.assertEqual((item["original"]["width"], item["original"]["height"]), (200, 150))
        self.assertEqual(answer["limits"], LIMITS_NOW)
        self.assertEqual(consume("check", done.returncode, done.stdout)["status"], "HINTS")

    def test_example_2_result_left_out_and_null_scores(self) -> None:
        self.save("in/a.png", noise((200, 150), 2))
        self.save("in/small.png", noise((64, 64), 3))
        done = self.check([{"id": "a", "original": "in/a.png"}, {"id": "b", "original": "in/small.png"}])
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        answer = json.loads(done.stdout)
        first, second = answer["items"]
        self.assertIsNone(first["result"])  # result is optional: that item has nothing to judge
        self.assertEqual((first["findings"], first["problems"], first["needs_other_eyes"]), ([], [], False))
        self.assertEqual(first["review"], {"state": None, "model": None, "verdict": None})
        self.assertIsNone(second["original"]["grid_score_permille"])  # too small for the grid score: null, not 0
        self.assertEqual(second["original"]["grid_reason"], "too_small")
        self.assertEqual((first["id"], second["id"]), (1, 2))
        self.assertNotIn('"a"', done.stdout)  # the typed id is never printed back
        result = consume("check", done.returncode, done.stdout)
        self.assertEqual(result, {"status": "HINTS", "items_without_judgement": [1, 2], "needs_other_eyes": False,
                                  "review_evidence": "none"})

    def test_example_3_of_the_document_exit_1_result_file_missing(self) -> None:
        # the same input as the document: example 1 without derived, and the result file does not exist
        self.example_pictures()
        done = self.check([{"id": "a", "original": "in/a.png", "result": "out/missing.png"}])
        self.assertEqual((done.returncode, done.stderr), (1, ""))
        answer = json.loads(done.stdout)
        item = answer["items"][0]
        self.assertEqual(answer["run"], "ok")  # run is "ok" on exit 1 too: it says the program ran
        self.assertEqual((answer["problems_total"], answer["findings_total"]), (1, 0))
        self.assertEqual((item["derived"], item["findings"], item["problems"], item["result"]), ([], [], ["result_not_file"], None))
        self.assertEqual((item["original"]["width"], item["original"]["height"]), (200, 150))
        self.assertTrue(item["needs_other_eyes"])
        self.assertEqual(consume("check", done.returncode, done.stdout), unknown("exit 1"))

    def test_exit_1_with_a_missing_original_and_a_missing_derived_file(self) -> None:
        self.save("in/b.png", noise((200, 150), 4))
        done = self.check([
            {"id": "a", "original": "in/missing.png"},
            {"id": "b", "original": "in/b.png",
             "derived": [{"kind": "thumbnail", "path": "out/none.png", "size": [10, 10]}]},
        ])
        self.assertEqual((done.returncode, done.stderr), (1, ""))
        answer = json.loads(done.stdout)
        self.assertEqual(answer["run"], "ok")
        self.assertEqual(answer["problems_total"], 2)
        first, second = answer["items"]
        self.assertIsNone(first["original"])
        self.assertEqual(first["problems"], ["original_not_file"])
        self.assertTrue(first["needs_other_eyes"])
        self.assertEqual((second["findings"], second["problems"]), (["derived_missing"], ["derived_missing"]))
        self.assertEqual(consume("check", done.returncode, done.stdout), unknown("exit 1"))

    def test_example_2_of_the_document_exit_2_requests_file_is_missing(self) -> None:
        refused = self.run_cli("check", "--root", str(self.root), "--requests", "nothing.json")
        self.assertEqual((refused.returncode, refused.stdout), (2, ""))
        self.assertIn(mod.SENTENCES["not_file"], refused.stderr)
        self.assertEqual(consume("check", refused.returncode, refused.stdout), unknown("exit 2"))

    def test_example_4_exit_2_has_empty_stdout(self) -> None:
        self.write("bad.json", "{not json")
        refused = self.run_cli("check", "--root", str(self.root), "--requests", "bad.json")
        self.assertEqual((refused.returncode, refused.stdout), (2, ""))
        self.assertIn(mod.SENTENCES["requests"], refused.stderr)  # the sentence is for a person, not for a program
        self.assertEqual(consume("check", refused.returncode, refused.stdout), unknown("exit 2"))
        usage = self.run_cli("check", "--no-such-option")
        self.assertEqual((usage.returncode, usage.stdout), (2, ""))
        self.assertEqual(consume("check", usage.returncode, usage.stdout), unknown("exit 2"))
        helped = self.run_cli("--help")
        self.assertEqual(helped.returncode, 0)  # help is exit 0 and not JSON: the consumer must not call it an answer
        self.assertEqual(consume("check", helped.returncode, helped.stdout), unknown("no single JSON line"))

    def test_review_template_has_numbers_1_to_n_in_order(self) -> None:
        for count in (1, 3, 50):
            with self.subTest(count=count):
                done = self.run_cli("review", "--template", str(count))
                self.assertEqual((done.returncode, done.stderr), (0, ""))
                answer = json.loads(done.stdout)
                self.assertEqual([r["review_id"] for r in answer["reviews"]], list(range(1, count + 1)))
                self.assertEqual([r["item"] for r in answer["reviews"]], list(range(1, count + 1)))
                self.assertTrue(all((r["state"], r["model"], r["verdict"]) == ("review_requested", None, None)
                                    for r in answer["reviews"]))
                self.assertIsNone(answer["input_sha256"])
                self.assertEqual((answer["models"], answer["verdicts"]), (list(mod.MODELS), list(mod.VERDICTS)))
                self.assertEqual([r["state"] for r in consume("review", done.returncode, done.stdout)["records"]],
                                 ["review_requested"] * count)
        for bad in ("0", "51", "abc", "-1", "1.5", ""):
            with self.subTest(bad=bad):
                refused = self.run_cli("review", "--template", bad)
                self.assertEqual((refused.returncode, refused.stdout), (2, ""))
                self.assertTrue(refused.stderr.startswith("render_gate.py: error: review: "))

    def test_review_record_state_combinations(self) -> None:
        good = [
            {"item": 1, "state": "review_requested", "model": None, "verdict": None},
            {"item": 1, "state": "review_recorded", "model": "codex", "verdict": "needs_eyes"},
            {"item": 1, "state": "review_recorded", "model": "claude", "verdict": "pass"},
            {"item": 2, "state": "human_confirmed", "model": None, "verdict": "pass"},
        ]
        done = self.review(good)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        data = (self.root / "reviews.json").read_bytes()
        answer = json.loads(done.stdout)
        self.assertEqual(answer["input_sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual([r["review_id"] for r in answer["reviews"]], [1, 2, 3, 4])  # given by the tool, in order
        self.assertEqual([(r["item"], r["state"], r["model"], r["verdict"]) for r in answer["reviews"]],
                         [(r["item"], r["state"], r["model"], r["verdict"]) for r in good])
        # the whole reading is compared (not a part of it): records as typed, and the new unseen part spelled out
        self.assertEqual(consume("review", done.returncode, done.stdout),
                         {"status": "HINTS",
                          "records": [{"item": r["item"], "state": r["state"], "model": r["model"],
                                       "verdict": r["verdict"]} for r in good],
                          "unseen": {"unseen_total": 0, "unreviewed_total": None, "contradictions_total": 0,
                                     "coverage": "scope_unknown"}})
        refused_records = {
            "requested with a model": {"item": 1, "state": "review_requested", "model": "codex", "verdict": None},
            "requested with a verdict": {"item": 1, "state": "review_requested", "model": None, "verdict": "pass"},
            "recorded without a model": {"item": 1, "state": "review_recorded", "model": None, "verdict": "pass"},
            "recorded without a verdict": {"item": 1, "state": "review_recorded", "model": "codex", "verdict": None},
            "confirmed with a model": {"item": 1, "state": "human_confirmed", "model": "codex", "verdict": "pass"},
            "confirmed without a verdict": {"item": 1, "state": "human_confirmed", "model": None, "verdict": None},
            "unknown model": {"item": 1, "state": "review_recorded", "model": "robot", "verdict": "pass"},
            "unknown verdict": {"item": 1, "state": "review_recorded", "model": "codex", "verdict": "ok"},
            "unknown state": {"item": 1, "state": "done", "model": None, "verdict": None},
            "item 0": {"item": 0, "state": "review_requested", "model": None, "verdict": None},
            "item 51": {"item": 51, "state": "review_requested", "model": None, "verdict": None},
            "missing key": {"item": 1, "state": "review_requested", "model": None},
        }
        for label, record in refused_records.items():
            with self.subTest(label=label):
                refused = self.review([record])
                self.assertEqual((refused.returncode, refused.stdout), (2, ""))
        again = {"item": 1, "state": "review_recorded", "model": "codex", "verdict": "pass"}
        refused = self.review([again, dict(again, verdict="fail")])  # (item, state, model) may appear once
        self.assertEqual((refused.returncode, refused.stdout), (2, ""))

    def test_all_real_answers_have_exactly_the_documented_shape(self) -> None:
        # exact key sets (no missing key and no key that the tables do not list), exact types
        runs = [(self.example_exit_0_with_hints(), "check")]
        runs.append((self.run_cli("review", "--template", "2"), "review"))
        for done, command in runs:
            answer = json.loads(done.stdout)
            top = CHECK_TOP if command == "check" else REVIEW_TOP
            with self.subTest(command=command):
                self.assertEqual(shape_problems(answer, top, "top"), [])
                self.assertEqual(set(answer), set(top))
        answer = json.loads(runs[0][0].stdout)
        item = answer["items"][0]
        tables = [(answer["limits"], CHECK_LIMITS), (item, CHECK_ITEM), (item["original"], CHECK_PICTURE),
                  (item["result"], {**CHECK_PICTURE, **CHECK_RESULT_EXTRA}), (item["derived"][0], CHECK_DERIVED),
                  (item["review"], CHECK_REVIEW)]
        review = json.loads(runs[1][0].stdout)
        tables.append((review["reviews"][0], REVIEW_ENTRY))
        tables.append((review["unseen_report"], REVIEW_UNSEEN_REPORT))
        shown = json.loads(self.review([{"item": 1, "state": "review_recorded", "model": "codex", "verdict": "pass",
                                         "unseen": ["not_opened"]}]).stdout)
        tables.append((shown["unseen_report"]["unseen_items"][0], REVIEW_UNSEEN_ITEM))
        tables.append((shown["contradictions"][0], REVIEW_CONTRADICTION))
        for value, table in tables:
            with self.subTest(keys=sorted(table)):
                self.assertEqual(shape_problems(value, table, "x"), [])
                self.assertEqual(set(value), set(table))
        self.assertEqual(set(answer["items"][0]["findings"]) - FINDINGS, set())

    def test_the_answer_is_one_line_below_the_size_limit_and_prints_no_path(self) -> None:
        done = self.example_exit_0_with_hints()
        self.assertEqual(done.stdout.count("\n"), 1)
        self.assertLessEqual(len(done.stdout) - 1, mod.MAX_OUTPUT_BYTES)  # the limit is on the JSON before the newline
        for text in (str(self.root), self.root.parent.name, "in/a.png", "out/a.png"):
            self.assertNotIn(text, done.stdout)

    def test_limits_match_the_documented_constants(self) -> None:
        self.assertEqual((mod.MAX_ITEMS, mod.MAX_REVIEWS, mod.MAX_FILES, mod.MAX_OUTPUT_BYTES, mod.SCHEMA),
                         (50, 150, 400, 256 * 1024, 1))
        self.assertEqual(mod.ASPECT_TOLERANCE_PERCENT, 2)  # "the ratio differs" means more than 2 percent
        self.assertEqual(PROBLEM_CODES, {"path", "link", "not_file", "outside", "changed", "too_large", "format",
                                         "unreadable", "image_size", "frames", "depth", "color"})

    def test_pinned_examples_in_kind_form(self) -> None:
        # one exact record of the whole answer of example 2, so that any change of the shape breaks a test
        self.save("in/a.png", noise((200, 150), 2))
        done = self.check([{"id": "a", "original": "in/a.png"}])
        answer = kinds_only(json.loads(done.stdout))
        notice = answer.pop("notice")
        self.assertTrue(notice.startswith("hints only"))
        self.assertEqual(answer, {
            "tool": "render_gate", "schema": 1, "command": "check", "run": "ok", "findings_total": 0,
            "needs_other_eyes": False, "problems_total": 0, "limits": LIMITS_NOW,
            "items": [{"id": 1, "person": "unknown", "result": None, "derived": [], "findings": [], "problems": [],
                       "needs_other_eyes": False, "review": {"state": None, "model": None, "verdict": None},
                       "original": {"width": 200, "height": 150, "bytes": "<int>", "sha256": "<sha256>",
                                    "grid_score_permille": "<int>", "grid_reason": None, "empty_permille": "<int>",
                                    "empty_reason": None}}]})


# ------------------------------------------------------------------------------- the reader on broken answers
class ConsumerTests(Runs):
    def good_check(self) -> dict:
        self.save("in/a.png", noise((200, 150), 5))
        self.save("out/a.png", noise((200, 150), 6))
        done = self.check([{"id": "a", "original": "in/a.png", "result": "out/a.png",
                            "derived": [{"kind": "thumbnail", "path": "out/a.png", "size": [200, 150]}]}])
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def read(self, answer: dict, command: str = "check", **more) -> dict:
        return consume(command, more.get("exit_code", 0), more.get("stdout", json.dumps(answer) + "\n"))

    def test_the_good_answer_is_read_and_a_pass_is_never_returned(self) -> None:
        answer = self.good_check()
        result = self.read(answer)
        self.assertEqual(result["status"], "HINTS")
        self.assertNotIn("PASS", json.dumps(result).upper())

    def test_an_added_field_is_ignored_and_a_removed_or_retyped_field_is_unknown(self) -> None:
        answer = self.good_check()
        item, picture = answer["items"][0], answer["items"][0]["original"]
        tables = [("top", answer, CHECK_TOP), ("limits", answer["limits"], CHECK_LIMITS), ("item", item, CHECK_ITEM),
                  ("picture", picture, CHECK_PICTURE), ("result", item["result"], {**CHECK_PICTURE, **CHECK_RESULT_EXTRA}),
                  ("derived", item["derived"][0], CHECK_DERIVED), ("review", item["review"], CHECK_REVIEW)]
        for where, holder, table in tables:
            with self.subTest(where=where, change="a new field"):
                holder["added_later"] = 1
                self.assertEqual(self.read(answer)["status"], "HINTS")
                del holder["added_later"]
            for key, types in table.items():
                saved = holder[key]
                with self.subTest(where=where, field=key, change="removed"):
                    del holder[key]
                    self.assertEqual(self.read(answer)["status"], "UNKNOWN")
                    holder[key] = saved
                wrong = [value for value in ("text", 7, True, [], {}, None, 1.5) if type(value) not in types]
                for value in wrong:
                    with self.subTest(where=where, field=key, change=f"type {type(value).__name__}"):
                        holder[key] = value
                        self.assertEqual(self.read(answer)["status"], "UNKNOWN", (where, key, value))
                holder[key] = saved
            self.assertEqual(self.read(answer)["status"], "HINTS")  # the answer is whole again

    def test_unknown_numbers_values_and_enums_are_unknown(self) -> None:
        answer = self.good_check()
        item = answer["items"][0]
        changes = {
            "schema 2": lambda: answer.update(schema=2),
            "schema 0": lambda: answer.update(schema=0),
            "run not ok": lambda: answer.update(run="failed"),
            "other tool": lambda: answer.update(tool="retouch_check"),
            "other command": lambda: answer.update(command="review"),
            "id 0": lambda: item.update(id=0),
            "id 2 for the first item": lambda: item.update(id=2),
            "id 51": lambda: item.update(id=51),
            "id as text": lambda: item.update(id="1"),
            "person not unknown": lambda: item.update(person="present"),
            "finding not in the contract": lambda: item.update(findings=["brand_new_hint"]),
            "problem not in the contract": lambda: item.update(problems=["original_robot"]),
            "derived kind": lambda: item["derived"][0].update(kind="poster"),
            "derived status": lambda: item["derived"][0].update(status="weird"),
            "review state": lambda: item["review"].update(state="human_confirmed"),
            "grid reason": lambda: item["original"].update(grid_reason="blurry"),
            "no items": lambda: answer.update(items=[]),
        }
        for label, change in changes.items():
            with self.subTest(label=label):
                saved = json.loads(json.dumps(answer))
                change()
                self.assertEqual(self.read(answer)["status"], "UNKNOWN")
                answer.clear()
                answer.update(saved)
                item = answer["items"][0]  # the lambdas above read `item` by name: point it at the restored one
        self.assertEqual(self.read(answer)["status"], "HINTS")

    def test_contradictions_and_unregistered_values_are_unknown(self) -> None:
        # same family as the field checks: a value the contract does not list, or an answer that contradicts itself
        self.save("in/a.png", noise((200, 150), 1))
        self.save("out/a.png", noise((300, 225), 2))
        done = self.check([{"id": "a", "original": "in/a.png", "result": "out/a.png"},
                           {"id": "b", "original": "in/a.png"}])
        base = json.loads(done.stdout)
        self.assertTrue(base["items"][0]["needs_other_eyes"] and not base["items"][1]["needs_other_eyes"])
        self.assertEqual(self.read(base)["status"], "HINTS")
        derived = {"kind": "thumbnail", "declared": [1, 1], "actual": None, "sha256": None, "status": "unchecked",
                   "code": "format"}
        changes = {
            "derived code not registered": lambda a: a["items"][1]["derived"].append(dict(derived, code="robot")),
            "top needs_other_eyes false while an item needs": lambda a: a.update(needs_other_eyes=False),
            "item 2 needs_other_eyes true without a hint": lambda a: a["items"][1].update(needs_other_eyes=True),
            "item 1 needs_other_eyes false with a hint": lambda a: a["items"][0].update(needs_other_eyes=False),
            "findings_total too small": lambda a: a.update(findings_total=a["findings_total"] - 1),
            "findings_total too large": lambda a: a.update(findings_total=a["findings_total"] + 1),
            "problems_total not zero with exit 0": lambda a: a.update(problems_total=1),
        }
        for label, change in changes.items():
            with self.subTest(label=label):
                broken = json.loads(json.dumps(base))
                change(broken)
                self.assertEqual(self.read(broken)["status"], "UNKNOWN")
        with self.subTest(label="a registered derived code is fine"):
            fine = json.loads(json.dumps(base))
            fine["items"][1]["derived"].append(derived)
            fine["items"][1].update(findings=["derived_unchecked"], needs_other_eyes=True)
            fine.update(findings_total=base["findings_total"] + 1)
            self.assertEqual(self.read(fine)["status"], "HINTS")

    def test_exit_0_with_a_problem_in_the_answer_is_unknown(self) -> None:
        self.save("in/a.png", noise((200, 150), 1))
        done = self.check([{"id": "a", "original": "in/a.png", "result": "out/missing.png"}])
        self.assertEqual(done.returncode, 1)
        self.assertEqual(consume("check", 0, done.stdout), unknown("exit 0 with problems"))

    def test_check_answer_has_no_review_evidence_and_is_hints_not_unknown(self) -> None:
        # a normal check answer carries only "requested" or empty review state: that is "no evidence", not UNKNOWN
        result = self.read(self.good_check())
        self.assertEqual((result["status"], result["review_evidence"]), ("HINTS", "none"))

    def test_review_answer_keeps_the_state_with_the_original_verdict(self) -> None:
        done = self.review([{"item": 1, "state": "review_recorded", "model": "codex", "verdict": "fail"},
                            {"item": 1, "state": "human_confirmed", "model": None, "verdict": "pass"}])
        result = consume("review", done.returncode, done.stdout)
        self.assertEqual(result["records"], [
            {"item": 1, "state": "review_recorded", "model": "codex", "verdict": "fail"},
            {"item": 1, "state": "human_confirmed", "model": None, "verdict": "pass"}])  # not folded into one list
        self.assertNotIn("PASS", json.dumps(result).upper().replace('"VERDICT": "PASS"', ""))

    def test_review_lists_models_and_verdicts_must_hold_known_text(self) -> None:
        done = self.review([{"item": 1, "state": "review_requested", "model": None, "verdict": None}])
        base = json.loads(done.stdout)
        self.assertEqual(self.read(base, "review")["status"], "HINTS")
        for key, values in (("models", [1, "claude"]), ("models", ["claude", "robot"]), ("models", [None]),
                            ("models", [["claude"]]), ("verdicts", [True]), ("verdicts", ["pass", "maybe"]),
                            ("verdicts", [None])):
            with self.subTest(key=key, values=values):
                broken = json.loads(json.dumps(base))
                broken[key] = values
                self.assertEqual(self.read(broken, "review")["status"], "UNKNOWN")

    def test_item_numbers_must_follow_their_place(self) -> None:
        self.save("in/a.png", noise((200, 150), 7))
        done = self.check([{"id": "a", "original": "in/a.png"}, {"id": "b", "original": "in/a.png"}])
        answer = json.loads(done.stdout)
        self.assertEqual(self.read(answer)["status"], "HINTS")
        answer["items"].reverse()
        self.assertEqual(self.read(answer)["status"], "UNKNOWN")

    def test_text_that_is_not_one_clean_json_line_is_unknown(self) -> None:
        answer = self.good_check()
        text = json.dumps(answer)
        cases = {
            "empty": "",
            "no newline": text,
            "cut in half": text[: len(text) // 2] + "\n",
            "two lines": text + "\n" + text + "\n",
            "text before": "note " + text + "\n",
            "repeated key": text.replace('"schema": 1', '"schema": 1, "schema": 1', 1) + "\n",
            "not an object": "[1]\n",
        }
        for label, stdout in cases.items():
            with self.subTest(label=label):
                self.assertEqual(consume("check", 0, stdout)["status"], "UNKNOWN")

    def test_every_exit_other_than_0_and_a_time_out_are_unknown(self) -> None:
        answer = self.good_check()
        text = json.dumps(answer) + "\n"
        for code in (1, 2, 3, -1, 255, None):
            with self.subTest(exit=code):
                self.assertEqual(consume("check", code, text)["status"], "UNKNOWN")
        self.assertEqual(consume("check", 0, text, timed_out=True)["status"], "UNKNOWN")

    def test_review_answer_numbers_states_and_enums(self) -> None:
        done = self.review([{"item": 1, "state": "review_recorded", "model": "codex", "verdict": "pass"},
                            {"item": 2, "state": "review_requested", "model": None, "verdict": None}])
        answer = json.loads(done.stdout)
        entry = answer["reviews"][0]
        self.assertEqual(self.read(answer, "review")["status"], "HINTS")
        for where, holder, table in (("top", answer, REVIEW_TOP), ("entry", entry, REVIEW_ENTRY)):
            with self.subTest(where=where, change="a new field"):
                holder["added_later"] = 1
                self.assertEqual(self.read(answer, "review")["status"], "HINTS")
                del holder["added_later"]
            for key, types in table.items():
                saved = holder[key]
                with self.subTest(where=where, field=key, change="removed"):
                    del holder[key]
                    self.assertEqual(self.read(answer, "review")["status"], "UNKNOWN")
                    holder[key] = saved
                for value in [v for v in ("text", 7, True, [], {}, None, 1.5) if type(v) not in types]:
                    with self.subTest(where=where, field=key, change=f"type {type(value).__name__}"):
                        holder[key] = value
                        self.assertEqual(self.read(answer, "review")["status"], "UNKNOWN", (where, key, value))
                holder[key] = saved
        changes = {
            "review_id out of order": {"review_id": 2}, "item 0": {"item": 0}, "item 51": {"item": 51},
            "unknown state": {"state": "done"}, "unknown model": {"model": "robot"},
            "unknown verdict": {"verdict": "ok"}, "recorded without a model": {"model": None},
            "recorded without a verdict": {"verdict": None},
        }
        for label, change in changes.items():
            with self.subTest(label=label):
                saved = dict(entry)
                entry.update(change)
                self.assertEqual(self.read(answer, "review")["status"], "UNKNOWN")
                entry.clear()
                entry.update(saved)
        answer["reviews"].append(dict(entry, review_id=3))  # the same (item, state, model) twice
        self.assertEqual(self.read(answer, "review")["status"], "UNKNOWN")


# ---------------------------------------------------------------------------- the document tables (root edition)
MARKER = re.compile(r"<!--\s*contract:([a-z_.]+)\s*-->")


def table_rows(text: str, name: str) -> dict[str, str] | None:
    """First backticked column -> the raw second column of the table after `<!-- contract:name -->`. None if absent."""
    found = [m for m in MARKER.finditer(text) if m.group(1) == name]
    if len(found) != 1:
        return None
    rows: dict[str, str] = {}
    started = False
    for line in text[found[0].end():].splitlines():
        stripped = line.strip()
        if not stripped and not started:
            continue
        if not stripped.startswith("|"):
            break
        started = True
        cell = re.match(r"\|\s*`([^`]+)`\s*\|(.*)$", stripped)
        if cell:
            rows[cell.group(1)] = cell.group(2).strip().removesuffix("|").strip()
    return rows if started else None


def table_values(text: str, name: str) -> set[str] | None:
    """The backticked first column of the table. None when it is not there."""
    rows = table_rows(text, name)
    return None if rows is None else set(rows)


TYPE_NAMES = {str: "str", int: "int", bool: "bool", list: "list", dict: "object", type(None): "null"}


def type_cell_names(cell: str) -> frozenset[str]:
    """`str \\| null` -> {"str", "null"}. The cell holds the type names and nothing else."""
    return frozenset(part.strip().strip("`") for part in cell.split("\\|"))


def table_problems(text: str) -> list[str]:
    """Every table must list exactly the fields and values of the program; a field table also its type column."""
    found = []
    for name, expected in CONTRACT_TABLES.items():
        rows = table_rows(text, name)
        if rows is None:
            found.append(f"{name}: no table")
            continue
        listed = set(rows)
        if expected - listed:
            found.append(f"{name}: missing {sorted(expected - listed)}")
        if listed - expected:
            found.append(f"{name}: extra {sorted(listed - expected)}")
        for field, types in FIELD_TABLES.get(name, {}).items():
            if field in rows and type_cell_names(rows[field]) != {TYPE_NAMES[kind] for kind in types}:
                found.append(f"{name}.{field}: type is {rows[field]!r}, the program says "
                             f"{sorted(TYPE_NAMES[kind] for kind in types)}")
    return found


DOC_FILES = ("docs/render_gate-contract.md", "docs/render_gate-contract.en.md")


class ContractDocumentTests(unittest.TestCase):
    """The Korean and English documents live in the root edition only; the other two editions skip these."""

    def setUp(self) -> None:
        if not IS_ROOT_EDITION:
            self.skipTest("the contract documents are in the root edition only (docs/)")

    def test_both_documents_list_every_field_and_value_and_no_other(self) -> None:
        for name in DOC_FILES:
            with self.subTest(file=name):
                path = HERE / name
                self.assertTrue(path.is_file(), f"{name} is missing")
                self.assertEqual(table_problems(path.read_text(encoding="utf-8")), [])

    def test_the_table_check_catches_a_missing_extra_or_absent_table_in_every_table(self) -> None:
        for name in DOC_FILES:
            text = (HERE / name).read_text(encoding="utf-8")
            for table in CONTRACT_TABLES:
                with self.subTest(file=name, table=table):
                    start = next(m for m in MARKER.finditer(text) if m.group(1) == table).end()
                    rows = text[start:].splitlines(keepends=True)
                    first = next(i for i, line in enumerate(rows) if re.match(r"\|\s*`", line.strip()))
                    removed = "".join(rows[:first] + rows[first + 1:])
                    self.assertTrue(table_problems(text[:start] + removed), "a missing row was not caught")
                    added = "".join(rows[:first] + ["| `invented_value` | x |\n"] + rows[first:])
                    self.assertTrue(table_problems(text[:start] + added), "an extra row was not caught")
                    without = text.replace(f"contract:{table}", "contract:gone", 1)
                    self.assertTrue(table_problems(without), "an absent table was not caught")


    def test_the_type_column_is_read_and_a_wrong_or_missing_type_is_caught_in_every_field_table(self) -> None:
        for name in DOC_FILES:
            text = (HERE / name).read_text(encoding="utf-8")
            for table, fields in FIELD_TABLES.items():
                start = next(m for m in MARKER.finditer(text) if m.group(1) == table).end()
                for field, types in fields.items():
                    rows = text[start:].splitlines(keepends=True)
                    row = next(i for i, line in enumerate(rows) if re.match(rf"\|\s*`{re.escape(field)}`\s*\|", line))
                    right = " \\| ".join(TYPE_NAMES[kind] for kind in types)
                    names = {TYPE_NAMES[kind] for kind in types}
                    unused = [n for n in ("str", "int", "bool", "list", "object") if n not in names]
                    other = unused[0]  # a single type that is none of the right ones
                    for label, cell in (("another type", other), ("an added type", right + f" \\| {unused[1]}"),
                                        ("an empty cell", ""), ("prose", right + " 입니다")):
                        with self.subTest(file=name, table=table, field=field, change=label):
                            rows2 = list(rows)
                            rows2[row] = f"| `{field}` | {cell} |\n"
                            self.assertTrue(table_problems(text[:start] + "".join(rows2)), "a wrong type was not caught")
                    with self.subTest(file=name, table=table, field=field, change="a type moved out of column 2"):
                        rows2 = list(rows)
                        rows2[row] = f"| `{field}` | explanation | {right} |\n"
                        self.assertTrue(table_problems(text[:start] + "".join(rows2)))


# ---------------------------------------------------------------------------------- the three calls of the document
def doc_blocks(text: str) -> tuple[list[str], list[str]]:
    """(request blocks, answer blocks): the json fences that begin with `{"version": 1` or `{"command": "check"`."""
    requests, answers = [], []
    for block in re.findall(r"```json\n(.*?)\n```", text, flags=re.DOTALL):
        if block.startswith('{"version": 1'):
            requests.append(block)
        elif block.startswith('{"command": "check"'):
            answers.append(block)
    return requests, answers


MACHINE_KEYS = ("bytes", "grid_score_permille", "empty_permille")


def partial_problems(doc, real, path: str = "") -> list[str]:
    """Where the document block and the real answer differ. Allowed in the document: a `…` at the end of a text (a
    prefix), a key named `…` (more keys follow), and machine-dependent values (bytes, hash, scores), which only
    have to be of the same kind (a number, or a 64-digit hexadecimal text that starts with the printed prefix)."""
    if isinstance(doc, dict):
        if not isinstance(real, dict):
            return [f"{path}: not an object"]
        found = []
        more = "…" in doc
        for key, value in doc.items():
            if key == "…":
                continue
            if key not in real:
                found.append(f"{path}.{key}: missing in the real answer")
            elif key in MACHINE_KEYS and isinstance(value, int):
                if isinstance(real[key], bool) or not isinstance(real[key], int):
                    found.append(f"{path}.{key}: not a number")
            else:
                found += partial_problems(value, real[key], f"{path}.{key}")
        if not more:
            found += [f"{path}.{key}: not in the document" for key in real if key not in doc]
        return found
    if isinstance(doc, list):
        if not isinstance(real, list) or len(doc) != len(real):
            return [f"{path}: list differs"]
        return [line for i, (d, r) in enumerate(zip(doc, real)) for line in partial_problems(d, r, f"{path}[{i}]")]
    if isinstance(doc, str) and doc.endswith("…"):
        prefix = doc[:-1]
        ok = isinstance(real, str) and real.startswith(prefix)
        if re.fullmatch(r"[0-9a-f]+", prefix):  # a hash prefix: machine dependent, only its kind is compared
            ok = isinstance(real, str) and re.fullmatch(r"[0-9a-f]{64}", real) is not None
        return [] if ok else [f"{path}: {real!r} does not fit {doc!r}"]
    return [] if doc == real and type(doc) is type(real) else [f"{path}: {real!r} != {doc!r}"]


class DocumentExampleTests(Runs):
    """The three calls of the document are run for real (root edition only) and compared with its JSON blocks."""

    def setUp(self) -> None:
        if not IS_ROOT_EDITION:
            self.skipTest("the contract documents are in the root edition only (docs/)")
        super().setUp()

    def blocks(self, name: str) -> tuple[list[str], list[str], str]:
        text = (HERE / name).read_text(encoding="utf-8")
        requests, answers = doc_blocks(text)
        self.assertEqual((len(requests), len(answers)), (2, 2), f"{name}: expected two request and two answer blocks")
        return requests, answers, text

    def call(self, request_block: str) -> subprocess.CompletedProcess:
        self.example_pictures()
        name = self.write("doc-request.json", request_block + "\n")
        return self.run_cli("check", "--root", str(self.root), "--requests", name)

    def test_example_1_and_3_answers_equal_the_document_blocks(self) -> None:
        for name in DOC_FILES:
            requests, answers, _ = self.blocks(name)
            for number, (request, answer, code) in enumerate(zip(requests, answers, (0, 1)), start=1):
                with self.subTest(file=name, example=number):
                    done = self.call(request)
                    self.assertEqual((done.returncode, done.stderr), (code, ""))
                    self.assertEqual(partial_problems(json.loads(answer), json.loads(done.stdout)), [])

    def test_example_2_stderr_sentence_is_the_one_in_the_document(self) -> None:
        for name in DOC_FILES:
            _, _, text = self.blocks(name)
            with self.subTest(file=name):
                refused = self.run_cli("check", "--root", str(self.root), "--requests", "nothing.json")
                self.assertEqual((refused.returncode, refused.stdout), (2, ""))
                self.assertIn(refused.stderr.strip(), text)
                self.assertIn("nothing.json", text)

    def test_the_comparison_catches_a_changed_document_block(self) -> None:
        requests, answers, _ = self.blocks(DOC_FILES[0])
        real = json.loads(self.call(requests[0]).stdout)
        doc = json.loads(answers[0])
        self.assertEqual(partial_problems(doc, real), [])
        for label, change in (
            ("a changed value", lambda d: d["items"][0]["result"].update(scale_x1000=1400)),
            ("a removed key", lambda d: d["items"][0].pop("person")),
            ("a renamed key", lambda d: d.update(renamed=d.pop("schema"))),
            ("a changed finding", lambda d: d["items"][0].update(findings=["enlarged"])),
            ("a wrong hash text", lambda d: d["items"][0]["original"].update(sha256="zz…")),
            ("a wrong type of a machine value", lambda d: d["items"][0]["original"].update(bytes="x")),
        ):
            with self.subTest(change=label):
                broken = json.loads(answers[0])
                change(broken)
                self.assertTrue(partial_problems(broken, real), "the change was not caught")
        extra = json.loads(json.dumps(real))
        extra["added"] = 1
        self.assertTrue(partial_problems(doc, extra), "an undocumented key was not caught")


if __name__ == "__main__":
    unittest.main()
