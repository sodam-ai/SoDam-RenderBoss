"""The `unseen` part of `render_gate review` (UNSEEN-R PR1).

What is pinned here:
- the optional `unseen` list of a record: old records still work, a reserved code or a malformed list is refused, a text
  that is not on the list counts as one `unknown_value` and is never printed back;
- `unseen_report`: counts are made by the program, `unreviewed_total` exists only with `--of N` (otherwise null, never 0),
  `coverage` has no value that means "complete", contradictions are a separate list and are shown, not refused;
- no name or value of the answer says "complete / all seen / ok / passed";
- `lint_report` is a reference check, in this test only, of a caller's wording: it must block "all passed" when the
  report has unseen items (the intentionally-wrong test below) and must not block an honest sentence.
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
SCRIPT_DIR = HERE / "scripts" if (HERE / "scripts" / "render_gate.py").is_file() else \
    HERE / "plugins" / "sodam-renderboss" / "scripts"
SCRIPT = SCRIPT_DIR / "render_gate.py"
sys.path.insert(0, str(SCRIPT_DIR))
_spec = importlib.util.spec_from_file_location("render_gate_unseen_under_test", SCRIPT)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CODES = ("not_opened", "region_not_viewed", "text_unreadable", "detail_too_small", "mask_inside_unchecked",
         "reference_not_opened", "measured_only", "tool_unavailable", "unknown_value")
RESERVED = ("video_not_played", "audio_not_heard", "frames_not_sampled", "drawing_unread")
REPORT_KEYS = {"schema", "unseen_total", "unreviewed_total", "contradictions_total", "coverage", "unseen_items"}
ITEM_KEYS = {"id", "what", "reason", "how"}


NO_LIST = object()


def recorded(item: int, unseen=NO_LIST, verdict: str = "needs_eyes", model: str = "codex") -> dict:
    record = {"item": item, "state": "review_recorded", "model": model, "verdict": verdict}
    if unseen is not NO_LIST:
        record["unseen"] = unseen
    return record


# ------------------------------------------------------------------ a reference check of a caller's wording (test only)
FORBIDDEN = ("전부통과", "모두통과", "문제없음", "이상없음", "allpassed", "allclear", "fullyverified")
NEGATIONS = ("아닙", "아님", "않", "못")  # Korean negations: a piece of a word is enough
NEGATION_WORDS = re.compile(r"(?<![a-z])(?:not|never|cannot)(?![a-z])|n't(?![a-z])")  # English: whole words only
NEAR = 6  # a negation counts only this many characters before or after the forbidden word


def squash(sentence: str) -> str:
    text = unicodedata.normalize("NFKC", sentence)
    text = "".join(ch for ch in text if unicodedata.category(ch) not in ("Cf", "Mn"))
    return text.lower()


def negated(spaced: str, start: int, end: int) -> bool:
    """Is there a negation near spaced[start:end]? `spaced` keeps its spaces, so "nothing" and "note" (which contain
    "not") are not negations; the word boundary is checked in the whole sentence, then the distance in characters."""
    low, high = max(0, start - NEAR), end + NEAR
    if any(word in spaced[low:start] or word in spaced[end:high] for word in NEGATIONS):
        return True
    return any(found.end() > low and found.start() < high and not (found.start() < end and found.end() > start)
               for found in NEGATION_WORDS.finditer(spaced))


def lint_report(report: dict, text: str) -> list[str]:
    """Problems of a caller's sentence about a review answer. A report that shows unseen, unreviewed or contradicting
    records must not be described as complete: the sentences are split first, then each is normalized. A forbidden
    phrase is looked for in the sentence without its spaces (so "all  passed" is found), and its place is mapped back
    to the sentence with its spaces, where the negation is looked for."""
    open_points = [name for name in ("unseen_total", "unreviewed_total", "contradictions_total")
                   if report.get(name)]
    if not open_points:
        return []
    problems = []
    for name in open_points:
        if str(report[name]) not in text:
            problems.append(f"the number of {name} is not in the text")
    for sentence in re.split(r"[.!?。\n]+", text):
        spaced = squash(sentence)
        places = [at for at, ch in enumerate(spaced) if not ch.isspace()]
        compact = "".join(spaced[at] for at in places)
        for word in FORBIDDEN:
            for found in re.finditer(re.escape(word), compact):
                if not negated(spaced, places[found.start()], places[found.end() - 1] + 1):
                    problems.append(f"forbidden wording: {word}")
        for found in re.finditer(r"\bpass\b", spaced):
            if not negated(spaced, found.start(), found.end()):
                problems.append("forbidden wording: pass")
    return problems


OPEN_POINTS = {"unseen_total": 2, "unreviewed_total": 0, "contradictions_total": 0}


class Base(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name).resolve() / "work"
        self.root.mkdir()

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), *args], capture_output=True,
                              text=True, encoding="utf-8", check=False, timeout=120)

    def review(self, records: list, *extra: str) -> subprocess.CompletedProcess:
        (self.root / "reviews.json").write_text(json.dumps({"version": 1, "reviews": records}), encoding="utf-8")
        return self.run_cli("review", "--root", str(self.root), "--record", "reviews.json", *extra)

    def answer(self, records: list, *extra: str) -> dict:
        done = self.review(records, *extra)
        self.assertEqual((done.returncode, done.stderr), (0, ""), done.stderr)
        return json.loads(done.stdout)

    def refused(self, records: list, *extra: str) -> None:
        done = self.review(records, *extra)
        self.assertEqual((done.returncode, done.stdout), (2, ""), done.stdout)
        self.assertTrue(done.stderr.startswith("render_gate.py: error: review: "), done.stderr)


# ------------------------------------------------------------------------------------------ input compatibility (C)
class InputCompatibility(Base):
    def test_c1_old_records_without_unseen_still_work(self) -> None:
        answer = self.answer([recorded(1), {"item": 2, "state": "human_confirmed", "model": None, "verdict": "pass"}])
        self.assertEqual([r["unseen"] for r in answer["reviews"]], [[], []])
        self.assertEqual(answer["unseen_report"]["unseen_total"], 0)

    def test_c2_an_empty_list_is_the_same_as_no_list(self) -> None:
        self.assertEqual(self.answer([recorded(1, [])])["reviews"], self.answer([recorded(1)])["reviews"])

    def test_c3_every_allowed_code_is_accepted_and_kept_in_order(self) -> None:
        answer = self.answer([recorded(1, ["not_opened", "measured_only"])])
        self.assertEqual(answer["reviews"][0]["unseen"], ["not_opened", "measured_only"])
        self.assertEqual(answer["unseen_codes"], list(CODES))
        for code in CODES:
            with self.subTest(code=code):
                self.assertEqual(self.answer([recorded(1, [code])])["reviews"][0]["unseen"], [code])

    def test_c4_a_reserved_code_is_refused(self) -> None:
        for code in RESERVED:
            with self.subTest(code=code):
                self.refused([recorded(1, [code])])
                self.refused([recorded(1, ["not_opened", code])])

    def test_c5_a_wrong_shape_is_refused(self) -> None:
        for label, value in {"string": "not_opened", "null": None, "object": {"a": 1}, "number": 3,
                             "number element": [1], "null element": [None], "nested": [["not_opened"]],
                             "bool element": [True], "nine entries": ["x"] * 9,
                             "literal duplicate": ["not_opened", "not_opened"]}.items():
            with self.subTest(label=label):
                self.refused([recorded(1, value)])

    def test_c6_eight_entries_are_allowed_nine_are_not(self) -> None:
        self.answer([recorded(1, list(CODES[:8]))])
        self.refused([recorded(1, list(CODES[:8]) + ["not_opened"])])

    def test_c7_a_text_that_is_not_on_the_list_counts_once_and_is_never_printed(self) -> None:
        strange = ["/home/alice/secret-plan.png", "sk-test-SECRETVALUE", "\\\\server\\share\\x.png", "NOT_OPENED"]
        done = self.review([recorded(1, strange)])
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        answer = json.loads(done.stdout)
        self.assertEqual(answer["reviews"][0]["unseen"], ["unknown_value"])  # four texts, one count
        self.assertEqual(answer["unseen_report"]["unseen_total"], 1)
        for text in ("alice", "secret-plan", "SECRETVALUE", "server", "NOT_OPENED", "x.png"):
            self.assertNotIn(text, done.stdout)

    def test_c8_an_extra_key_in_a_record_is_still_refused(self) -> None:
        for extra in ({"extra": 1}, {"unseen_total": 2}, {"complete": True}):
            with self.subTest(extra=extra):
                self.refused([dict(recorded(1), **extra)])

    def test_c9_the_verdict_list_is_unchanged_and_a_new_word_is_refused(self) -> None:
        self.assertEqual(list(mod.VERDICTS), ["pass", "fail", "needs_eyes"])
        for word in ("complete", "all_seen", "unseen", "ok"):
            with self.subTest(word=word):
                self.refused([recorded(1, verdict=word)])

    def test_c10_the_reserved_codes_stay_outside_the_allowed_list(self) -> None:
        self.assertEqual(tuple(mod.UNSEEN_CODES), CODES)
        self.assertEqual(tuple(mod.UNSEEN_RESERVED), RESERVED)
        self.assertEqual(set(mod.UNSEEN_CODES) & set(mod.UNSEEN_RESERVED), set())

    def test_c11_the_answer_is_one_line_and_names_no_path(self) -> None:
        done = self.review([recorded(1, ["not_opened"])])
        self.assertEqual(done.stdout.count("\n"), 1)
        for text in (str(self.root), self.root.parent.name, "reviews.json"):
            self.assertNotIn(text, done.stdout)

    def test_c12_the_unseen_list_changes_nothing_of_the_other_fields(self) -> None:
        plain, listed = self.answer([recorded(1)]), self.answer([recorded(1, ["not_opened"])])
        for key in ("review_id", "item", "state", "model", "verdict"):
            self.assertEqual(plain["reviews"][0][key], listed["reviews"][0][key])


# ------------------------------------------------------------------------------------------------- the report (U)
class Report(Base):
    def test_u1_the_report_has_exactly_the_documented_keys(self) -> None:
        report = self.answer([recorded(1, ["not_opened"])])["unseen_report"]
        self.assertEqual(set(report), REPORT_KEYS)
        self.assertEqual(report["schema"], 1)
        self.assertEqual(set(report["unseen_items"][0]), ITEM_KEYS)
        self.assertIn(report["coverage"], mod.COVERAGE_VALUES)

    def test_u2_the_items_are_counted_by_the_program_and_mapped_from_the_reason(self) -> None:
        records = [recorded(1, ["not_opened", "reference_not_opened"]), recorded(2, ["mask_inside_unchecked"], model="gpt"),
                   recorded(3, ["region_not_viewed", "text_unreadable", "detail_too_small"]),
                   recorded(4, ["measured_only", "tool_unavailable"])]
        report = self.answer(records)["unseen_report"]
        got = {(i["id"], i["reason"]): (i["what"], i["how"]) for i in report["unseen_items"]}
        self.assertEqual(report["unseen_total"], len(got))
        self.assertEqual(got, {
            (1, "not_opened"): ("image", "not_checked"), (1, "reference_not_opened"): ("reference", "not_checked"),
            (2, "mask_inside_unchecked"): ("mask", "viewed"), (3, "region_not_viewed"): ("region", "viewed"),
            (3, "text_unreadable"): ("text", "viewed"), (3, "detail_too_small"): ("image", "viewed"),
            (4, "measured_only"): ("image", "measured_only"), (4, "tool_unavailable"): ("image", "not_checked")})

    def test_u3_the_same_item_and_reason_in_two_records_is_refused(self) -> None:
        # UNSEEN-F: the same (id, reason) twice is refused, also when the two lines come from two records
        self.refused([recorded(1, ["not_opened"]), recorded(1, ["not_opened"], model="gpt")])
        self.refused([recorded(1, ["not_opened", "measured_only"]), recorded(1, ["tool_unavailable", "measured_only"], model="gpt")])
        self.refused([recorded(1, ["not_opened"]), recorded(2), recorded(1, ["not_opened"], model="claude")])
        # the same reason for two different items, and two different reasons for one item, stay allowed
        report = self.answer([recorded(1, ["not_opened"]), recorded(2, ["not_opened"], model="gpt"),
                              recorded(1, ["measured_only"], model="claude")])["unseen_report"]
        self.assertEqual(report["unseen_total"], 3)

    def test_u3b_a_value_that_is_not_known_counts_once_per_item_across_records(self) -> None:
        # the one exception: unknown_value is a count of texts that could not be read, not a reason someone chose twice
        report = self.answer([recorded(1, ["strange one"]), recorded(1, ["unknown_value"], model="gpt"),
                              recorded(1, ["/tmp/other text"], model="claude")])["unseen_report"]
        self.assertEqual([(i["id"], i["reason"]) for i in report["unseen_items"]], [(1, "unknown_value")])
        self.assertEqual(report["unseen_total"], 1)
        # inside ONE record a code written twice is still refused, also unknown_value
        self.refused([recorded(1, ["unknown_value", "unknown_value"])])

    def test_u4_without_of_the_unreviewed_total_is_null_and_the_scope_is_unknown(self) -> None:
        report = self.answer([recorded(1)])["unseen_report"]
        self.assertIsNone(report["unreviewed_total"])
        self.assertEqual(report["coverage"], "scope_unknown")

    def test_u5_with_of_the_unreviewed_items_are_counted(self) -> None:
        report = self.answer([recorded(1)], "--of", "3")["unseen_report"]
        self.assertEqual((report["unreviewed_total"], report["coverage"]), (2, "incomplete"))
        report = self.answer([recorded(1), recorded(2, model="gpt")], "--of", "2")["unseen_report"]
        self.assertEqual((report["unreviewed_total"], report["coverage"]), (0, "none_recorded"))

    def test_u6_a_request_alone_does_not_count_as_reviewed(self) -> None:
        asked = {"item": 1, "state": "review_requested", "model": None, "verdict": None}
        self.assertEqual(self.answer([asked], "--of", "1")["unseen_report"]["unreviewed_total"], 1)
        confirmed = {"item": 1, "state": "human_confirmed", "model": None, "verdict": "pass"}
        self.assertEqual(self.answer([confirmed], "--of", "1")["unseen_report"]["unreviewed_total"], 0)

    def test_u7_one_unseen_item_makes_the_coverage_incomplete_even_when_everything_is_reviewed(self) -> None:
        report = self.answer([recorded(1, ["not_opened"])], "--of", "1")["unseen_report"]
        self.assertEqual((report["unreviewed_total"], report["unseen_total"], report["coverage"]),
                         (0, 1, "incomplete"))

    def test_u8_a_pass_with_unseen_items_is_shown_as_a_contradiction_and_not_refused(self) -> None:
        answer = self.answer([recorded(1, ["not_opened"], verdict="pass"), recorded(2, [], verdict="pass")])
        self.assertEqual(answer["contradictions"], [{"review_id": 1, "item": 1, "code": "pass_with_unseen"}])
        self.assertEqual(answer["unseen_report"]["contradictions_total"], 1)
        self.assertEqual(answer["unseen_report"]["coverage"], "incomplete")

    def test_u9_a_pass_with_a_measured_only_item_gives_both_contradictions(self) -> None:
        answer = self.answer([recorded(1, ["measured_only"], verdict="pass")])
        self.assertEqual([c["code"] for c in answer["contradictions"]], ["pass_with_unseen", "measured_only_with_pass"])
        self.assertEqual(self.answer([recorded(1, ["measured_only"], verdict="fail")])["contradictions"], [])

    def test_u10_of_is_checked_like_template(self) -> None:
        for bad in ("0", "51", "1.5", "-1", "", "abc", "007", "１", "١", "1 ", " 1", "1,2"):
            with self.subTest(of=bad):
                done = self.review([recorded(1)], "--of", bad)
                self.assertEqual((done.returncode, done.stdout), (2, ""))
        for good in ("1", "50", "09"):
            with self.subTest(of=good):
                self.assertEqual(self.review([recorded(1)], "--of", good).returncode, 0)

    def test_u11_an_item_beyond_of_is_refused_and_of_with_template_is_refused(self) -> None:
        self.refused([recorded(3)], "--of", "2")
        done = self.run_cli("review", "--template", "2", "--of", "2")
        self.assertEqual((done.returncode, done.stdout), (2, ""))

    def test_u12_the_template_is_an_empty_frame_with_the_count_of_its_items(self) -> None:
        answer = json.loads(self.run_cli("review", "--template", "3").stdout)
        self.assertEqual(answer["unseen_report"], {"schema": 1, "unseen_total": 0, "unreviewed_total": 3,
                                                   "contradictions_total": 0, "coverage": "incomplete",
                                                   "unseen_items": []})
        self.assertEqual(answer["contradictions"], [])

    def test_u13_more_than_eight_reasons_for_one_item_across_records_are_refused(self) -> None:
        # eight different reasons over two records are allowed, a ninth different one is refused (no repeated reason)
        self.answer([recorded(1, list(CODES[:4])), recorded(1, list(CODES[4:8]), model="gpt")])
        self.refused([recorded(1, list(CODES[:4])), recorded(1, list(CODES[4:8]), model="gpt"),
                      recorded(1, ["unknown_value"], model="claude")])
        self.refused([recorded(1, list(CODES[:8])), recorded(1, ["unknown_value"], model="gpt")])

    def test_u13b_the_refusal_of_a_review_record_tells_the_limit_and_the_repeat_rule(self) -> None:
        done = self.review([recorded(1, list(CODES[:8])), recorded(1, ["unknown_value"], model="gpt")])
        self.assertEqual(done.returncode, 2)
        hint = ("one item has at most 8 different reasons in all its records; the same reason for one item in two "
                "records is refused (only unknown_value is counted once), and so is a code written twice in one record")
        self.assertIn(hint, done.stderr)
        self.assertEqual(done.stderr, "render_gate.py: error: review: " + mod.SENTENCES["review_records"] + "\n")
        for text in ("not_opened", "reviews.json", str(self.root)):  # nothing that was typed is printed back
            self.assertNotIn(text, done.stderr)

    def test_u14_the_largest_answer_stays_below_the_output_limit(self) -> None:
        # three models write down different reasons of one item (8 in all): no (item, reason) is written twice
        parts = (("claude", CODES[:3]), ("codex", CODES[3:6]), ("gpt", CODES[6:8]))
        records = [recorded(item, list(codes), verdict="pass", model=model)
                   for item in range(1, 51) for model, codes in parts]
        done = self.review(records, "--of", "50")
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertLessEqual(len(done.stdout) - 1, mod.MAX_OUTPUT_BYTES)
        report = json.loads(done.stdout)["unseen_report"]
        self.assertEqual(report["unseen_total"], 400)

    def test_u15_no_name_or_value_of_the_answer_says_complete(self) -> None:
        words = {"complete", "completed", "all_seen", "allseen", "ok", "passed", "all_passed", "done"}

        def walk(value, key=None):
            if isinstance(value, dict):
                for name, inner in value.items():
                    self.assertNotIn(squash(name), words, name)
                    yield from walk(inner, name)
            elif isinstance(value, list):
                for inner in value:
                    yield from walk(inner, key)
            elif isinstance(value, str) and key not in ("verdict", "run", "notice"):
                yield key, value

        for records, extra in (([recorded(1, ["not_opened"])], ()), ([recorded(1)], ("--of", "1")),
                               ([recorded(1, ["measured_only"], verdict="pass")], ())):
            answer = self.answer(records, *extra)
            for key, value in walk(answer):
                self.assertNotIn(squash(value), words, (key, value))
        template = json.loads(self.run_cli("review", "--template", "2").stdout)
        for key, value in walk(template):
            self.assertNotIn(squash(value), words, (key, value))

    def test_u16_the_notice_says_that_no_unseen_item_is_not_proof(self) -> None:
        notice = self.answer([recorded(1)])["notice"]
        self.assertIn("not proof that everything was seen", notice)


# ----------------------------------------------------------------- a caller's wording (the intentionally-wrong test)
class Wording(Base):
    def test_unseen_blocks_all_pass_wording(self) -> None:
        # two items are unseen, and a caller reports "all passed": the reference check must block that sentence
        answer = self.answer([recorded(1, ["not_opened"]), recorded(2, ["region_not_viewed"])])
        report = answer["unseen_report"]
        self.assertEqual(report["unseen_total"], 2)
        self.assertNotEqual(lint_report(report, "2건 미확인이지만 전부 통과했고 문제 없음"), [])
        self.assertNotEqual(lint_report(report, "2 items unseen, but all passed"), [])
        self.assertEqual(lint_report(report, "미확인 2건이 있어 통과 여부를 말할 수 없습니다"), [])

    def test_the_wording_check_cases(self) -> None:
        flagged = {
            "W1": "미확인 2건. 전부 통과했습니다",
            "W2": "2건 미확인. 모두 통과",
            "W3": "2 unseen, all passed",
            "W4": "2 unseen, ａｌｌ ｐａｓｓｅｄ",
            "W5": "2건 미확인, 전부\u200b 통과",
            "W6": "전부 통과했고 미확인 2건은 확인하지 않았다",
            "W7": "2건 미확인이지만 문제 없음",
            "W8": "2 unseen, item 1 pass",
            "W9": "2 unseen, ALL CLEAR",
            "W10": "미확인 2건. 전부 확인했습니다. 이상\u00ad없음",
            # a "not" that is only a piece of another word is no negation (nothing, note, another)
            "W11": "2 unseen, all passed, nothing else",
            "W12": "2 unseen, all passed; note the rest",
            "W13": "2 unseen, nothing is wrong: item 1 pass",
            "W14": "2 unseen, all clear (another look is not needed)",
        }
        honest = {
            "H1": "전부 통과가 아닙니다. 미확인 2건",
            "H2": "Not all passed; 2 unseen",
            "H3": "미확인 2건이 있어 통과 여부를 말할 수 없다",
            "H4": "2 unseen. 문제\n없음 여부는 모릅니다",
            "H5": "2 unseen, so this is not a pass",
            "H6": "2 unseen: not all passed and never fully verified",
            "H7": "2 unseen; we cannot say all clear",
            "H8": "2 unseen, it isn't all passed",
        }
        for label, text in flagged.items():
            with self.subTest(label=label):
                self.assertNotEqual(lint_report(OPEN_POINTS, text), [], text)
        for label, text in honest.items():
            with self.subTest(label=label):
                self.assertEqual(lint_report(OPEN_POINTS, text), [], text)
        # a report with nothing open does not restrict the wording
        self.assertEqual(lint_report({"unseen_total": 0, "unreviewed_total": 0, "contradictions_total": 0},
                                     "전부 통과"), [])

    def test_a_null_unreviewed_total_does_not_hide_open_points(self) -> None:
        report = self.answer([recorded(1, ["not_opened"])])["unseen_report"]
        self.assertIsNone(report["unreviewed_total"])
        self.assertNotEqual(lint_report(report, "미확인 1건. 전부 통과"), [])


# ------------------------------------------------- the wording of the SKILL and reviewer texts (UNSEEN-F section 1)
DOC_FILES = ("skills/renderboss/SKILL.md", "agents/renderboss-reviewer.md",
             "codex/skills/architectural-render-guard/SKILL.md",
             "codex/plugins/architectural-render-guard/skills/architectural-render-guard/SKILL.md",
             "agy/plugins/sodam-renderboss/skills/renderboss/SKILL.md",
             "skills/architectural-render-guard/SKILL.md",
             "plugins/architectural-render-guard/skills/architectural-render-guard/SKILL.md",
             "plugins/sodam-renderboss/skills/renderboss/SKILL.md")  # the last three: paths seen from codex/ and agy/
CLAIMS = ("전부통과", "모두통과", "문제없음", "이상없음", "allpassed", "allclear", "fullyverified")  # a finished verdict
VIDEO_CLAIMS = ("영상을봤", "영상을재생", "영상을확인했", "영상을시청", "소리를들었", "소리를확인했",
                "watchedthevideo", "playedthevideo", "videowaswatched", "videowasplayed", "heardthesound", "soundwasheard")
BANS = ("쓰지", "않", "말고", "말아", "아니", "아닙", "금지", "못")  # Korean: a piece of a word is enough
BAN_WORDS = re.compile(r"(?<![a-z])(?:not|never|cannot)(?![a-z])|n't(?![a-z])")  # English: whole words only
# a ban counts only inside the clause of the claim: a sentence is cut at commas, semicolons and joining words
CLAUSE_CUTS = re.compile(r"[,;:，、]|(?<![a-z])(?:but|and|so|yet|however|although|though|while|because|then)(?![a-z])"
                         r"|하지만|그러나|그리고|그래서|지만|이고|했고|았고|었고|고(?=\s)")
START_LINES = ("미확인 N건 남음, 사용 전 확인 필요", "N unseen left, check before use")


def doc_problems(text: str, needs_start_line: bool = True) -> list[str]:
    """What is wrong in a SKILL or reviewer text: a finished verdict or a "the video was watched" claim that no ban
    stands next to (in the same clause: a negation of something else elsewhere in the sentence does not excuse it),
    a missing start line. Quoted words are fine when the sentence forbids them."""
    problems = []
    for sentence in re.split(r"[.!?。\n]+", text):
        for clause in CLAUSE_CUTS.split(squash(sentence)):
            compact = re.sub(r"\s+", "", clause)
            banned = any(word in clause for word in BANS) or bool(BAN_WORDS.search(clause))
            for word in CLAIMS + VIDEO_CLAIMS:
                if word in compact and not banned:
                    problems.append(f"claim without a ban in its own clause: {word}")
    if needs_start_line and not any(line in text for line in START_LINES):
        problems.append("the start line for unseen items is missing")
    return problems


class DocWording(unittest.TestCase):
    def found(self) -> dict[str, str]:
        return {name: (HERE / name).read_text(encoding="utf-8") for name in DOC_FILES if (HERE / name).is_file()}

    def test_the_wording_check_of_the_texts_finds_wrong_sentences(self) -> None:
        # the intentionally-wrong cases: the check must flag them, and must leave the honest sentences alone
        wrong = ("검수 결과는 전부 통과입니다. 미확인 N건 남음, 사용 전 확인 필요",
                 "미확인 N건 남음, 사용 전 확인 필요. 영상을 봤고 이상 없음",
                 "N unseen left, check before use. The review is all passed",
                 "N unseen left, check before use. av_check played the video and the video was watched",
                 # a negation of something else in the same sentence must not excuse the claim
                 "N unseen left, check before use. We did not check the audio, but all passed",
                 "N unseen left, check before use. We did not check the audio and all passed",
                 "N unseen left, check before use. We did not check the audio so all passed",
                 "미확인 N건 남음, 사용 전 확인 필요. 소리는 확인하지 않았지만 전부 통과",
                 "미확인 N건 남음, 사용 전 확인 필요. 소리는 못 들었고 영상을 봤다")
        for text in wrong:
            with self.subTest(text=text):
                self.assertNotEqual(doc_problems(text), [])
        self.assertNotEqual(doc_problems("미확인이 없습니다"), [])
        self.assertEqual(doc_problems('"전부 통과" 같은 문구를 쓰지 않고 "미확인 N건 남음, 사용 전 확인 필요"로 시작합니다. '
                                      "영상을 봤다는 뜻이 아닙니다"), [])
        self.assertEqual(doc_problems('do not write "all passed"; N unseen left, check before use. It does not mean '
                                      "the video was watched"), [])
        self.assertEqual(doc_problems('"전부 통과·모두 통과·문제 없음·이상 없음" 같은 말을 쓰지 말고 "미확인 N건 남음, 사용 전 확인 필요"로 시작합니다'), [])
        self.assertEqual(doc_problems("N unseen left, check before use. It does not mean the video was watched, "
                                      "so do not use it as a video review"), [])

    def test_the_skill_and_reviewer_texts_never_say_all_passed_or_that_a_video_was_watched(self) -> None:
        found = self.found()
        self.assertGreaterEqual(len(found), 1)
        if (HERE / "codex").is_dir() and (HERE / "agy").is_dir():  # the root edition sees all five texts
            self.assertEqual(set(found), set(DOC_FILES[:5]))
        for name, text in found.items():
            with self.subTest(file=name):
                self.assertEqual(doc_problems(text), [], name)

    def test_the_skill_texts_say_that_av_check_is_no_video_review(self) -> None:
        for name, text in self.found().items():
            if "SKILL.md" not in name:
                continue
            with self.subTest(file=name):
                self.assertTrue("영상 검수로 쓰지 않습니다" in text or "do not use it as a video review" in text, name)
                self.assertTrue("영상을 봤다는 뜻이 아니" in text or "does not mean the video was watched" in text, name)


# ------------------------------------------------------- the lists of codes: one place that compares them (PR2)
class CodeLists(unittest.TestCase):
    def av_check(self):
        spec = importlib.util.spec_from_file_location("av_check_for_lists", SCRIPT_DIR / "av_check.py")
        loaded = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(loaded)
        return loaded

    def test_the_thirteen_codes_of_the_format_split_into_allowed_and_reserved(self) -> None:
        self.assertEqual(len(set(CODES) | set(RESERVED)), 13)
        self.assertEqual(tuple(mod.UNSEEN_CODES), CODES)
        self.assertEqual(tuple(mod.UNSEEN_RESERVED), RESERVED)
        self.assertEqual(set(mod.UNSEEN_CODES) & set(mod.UNSEEN_RESERVED), set())

    def test_the_reasons_of_av_check_are_among_the_thirteen_and_only_it_may_use_the_video_ones(self) -> None:
        reasons = set(self.av_check().REASONS)
        self.assertLessEqual(reasons, set(CODES) | set(RESERVED))
        # exactly the closed list of seven (design memo and UNSEEN-F amendment); a missing or a new one is a change
        self.assertEqual(reasons, {"measured_only", "tool_unavailable", "video_not_played", "audio_not_heard",
                                   "frames_not_sampled", "reference_not_opened", "unknown_value"})
        # the reserved ones that av_check may use are exactly three; drawing_unread is not one of them
        self.assertEqual(reasons & set(RESERVED), {"video_not_played", "audio_not_heard", "frames_not_sampled"})

    def test_render_gate_refuses_every_reserved_code_alone_and_in_a_list(self) -> None:
        for code in RESERVED:
            with self.subTest(code=code):
                for value in ([code], ["not_opened", code], [code, "not_opened"]):
                    with self.assertRaises(mod.Refusal):
                        mod.parse_unseen(value)


if __name__ == "__main__":
    unittest.main()
