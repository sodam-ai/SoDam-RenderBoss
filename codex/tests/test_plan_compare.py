"""Tests of scripts/plan_compare.py (the same file runs in the Claude, Codex and Antigravity editions).

Only tables drawn in this file are used: nothing is read from a file, generated, sent or installed. The cases are tables
(input -> expected exit class and numbers) written by hand from the contract, not computed by the program under test.
The answer is also checked for what it must never contain: a verdict word, a typed text, a path.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import math
import os
import re
import subprocess
import sys
import threading
import time
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
SCRIPT_DIR = HERE / "scripts" if (HERE / "scripts" / "plan_compare.py").is_file() else \
    HERE / "plugins" / "sodam-renderboss" / "scripts"
SCRIPT = SCRIPT_DIR / "plan_compare.py"
_spec = importlib.util.spec_from_file_location("plan_compare_under_test", SCRIPT)
mod = importlib.util.module_from_spec(_spec)
_keep = sys.dont_write_bytecode
sys.dont_write_bytecode = True  # loading the program under test must not leave a __pycache__ next to it
try:
    _spec.loader.exec_module(mod)
finally:
    sys.dont_write_bytecode = _keep

CANON_WHAT = {"image", "video", "audio", "text", "drawing", "region", "mask", "reference", "other"}
CANON_HOW = {"viewed", "measured_only", "not_checked"}
OWN_REASONS = {"measured_only", "unknown_value"}
RESERVED = {"video_not_played", "audio_not_heard", "frames_not_sampled", "drawing_unread"}
FORBIDDEN_WORDS = {"verdict", "pass", "fail", "ok", "passed", "complete", "all_seen", "headline"}
SCOPE_FORM = re.compile(r"(drawing|model)\.(walls|doors|windows|rooms)#[1-9][0-9]*")


def K(value):
    return {"state": "known", "value": value}


U = {"state": "unknown"}
N = {"state": "not_in_key"}


def wall(ident, y, x2=6000, floor="1F", dx=0, dy=0, thickness=None):
    return {"id": ident, "floor": floor, "segment_mm": K([dx, y + dy, x2 + dx, y + dy]),
            "thickness_mm": thickness or K(200)}


def door(ident, x, y, width=900, floor="1F"):
    return {"id": ident, "floor": floor, "position_mm": K([x, y]), "width_mm": K(width), "wall_direction": K("x")}


def table(**over):
    base = {"tool": "plan_evidence", "schema": 1, "unit": "mm", "units_source": "confirmed", "scale": 100,
            "floors": [{"id": "1F", "level_mm": K(0)}], "walls": [], "rooms": [], "doors": [], "windows": []}
    base.update(over)
    return base


def digest(tab):
    return hashlib.sha256(json.dumps(tab, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def align(drawing, model, pairs, floor="1F"):
    return {"floor": floor, "drawing_digest": digest(drawing), "model_digest": digest(model),
            "points": [{"drawing": list(a), "model": list(b)} for a, b in pairs]}


A, B, C = (0, 0), (6000, 0), (0, 4000)


def moved(points, dx, dy):
    return [(p, (p[0] + dx, p[1] + dy)) for p in points]


def run_raw(data: bytes, argv=None):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = mod.main([] if argv is None else argv, io.BytesIO(data))
    text = out.getvalue()
    return code, (json.loads(text) if text.strip().startswith("{") else text)


def run(drawing, model, plan_align):
    return run_raw(json.dumps({"drawing": drawing, "model": model, "plan_align": plan_align}).encode("utf-8"))


def run_pairs(pairs, drawing=None, model=None):
    drawing = drawing or table()
    model = model or table()
    return run(drawing, model, align(drawing, model, pairs))


def words_of(report: dict) -> set[str]:
    found: set[str] = set()

    def walk(node, key=None):
        if isinstance(node, dict):
            for k, v in node.items():
                found.update(re.split(r"[^a-z0-9]+", k.lower()))
                walk(v, k)
        elif isinstance(node, list):
            for v in node:
                walk(v, key)
        elif isinstance(node, str) and key not in ("notice", "drawing", "model"):
            found.update(re.split(r"[^a-z0-9]+", node.lower()))

    walk({k: v for k, v in report.items() if k != "digests"})
    return found


def consume(report, code):
    """What a consumer of the answer may take from it: numbers, or nothing. It can never return a pass."""
    if code == 2 or not isinstance(report, dict) or "state" not in report:
        return "refused"
    if code == 0 and report["state"] in ("compared", "compared_empty") and "compare" in report:
        return "numbers" if report["compare"]["pairs_total"] else "no_numbers"
    return "unknown"


# --------------------------------------------------------------------- alignment cases (input -> expected)
ALIGN_CASES = [
    # name, drawing points, model points, expected reason (None = accepted), expected shift, expected max residual
    ("shifted_plus_noise", [A, B, C], [(1005, 495), (7000, 500), (995, 4505)], None, (1000, 500), 8),
    ("y_plus_minus_20", [(-3000, 0), (3000, 0), (0, 3000)], [(-3000, 20), (3000, -20), (0, 3000)], None, (0, 0), 20),
    ("y_plus_minus_21", [(-3000, 0), (3000, 0), (0, 3000)], [(-3000, 21), (3000, -21), (0, 3000)],
     "align_residual_too_large", (0, 0), 21),
    ("p1_only_y_21", [(-3000, 0), (3000, 0), (0, 3000)], [(-3000, 21), (3000, 0), (0, 3000)], None, (0, 7), 14),
    ("p1_only_x_20", [(-3000, 0), (3000, 0), (0, 3000)], [(-2980, 0), (3000, 0), (0, 3000)], None, (7, 0), 13),
    ("p1_only_x_21", [(-3000, 0), (3000, 0), (0, 3000)], [(-2979, 0), (3000, 0), (0, 3000)], "align_scale_anomaly",
     None, None),
    ("p1_only_x_minus_21", [(-3000, 0), (3000, 0), (0, 3000)], [(-3021, 0), (3000, 0), (0, 3000)],
     "align_scale_anomaly", None, None),
    ("too_close", [(0, 0), (1000, 0), (0, 1000)], [(0, 0), (1000, 0), (0, 1000)], "align_points_too_close", None, None),
    ("min_pair_exactly_2000", [(0, 0), (2000, 0), (0, 2000)], [(0, 0), (2000, 0), (0, 2000)], None, (0, 0), 0),
    ("min_pair_1999", [(0, 0), (1999, 0), (0, 2000)], [(0, 0), (1999, 0), (0, 2000)], "align_points_too_close", None,
     None),
    ("double_scale", [A, B, C], [(0, 0), (12000, 0), (0, 8000)], "align_scale_anomaly", None, None),
    ("one_percent_on_6000", [A, B, C], [(0, 0), (6060, 0), (0, 4040)], "align_scale_anomaly", None, None),
    ("rotation_5_deg", [A, B, C], [(0, 0), (5977, 523), (-349, 3985)], "align_residual_too_large", None, None),
    ("rotation_90_deg", [A, B, C], [(0, 0), (0, 6000), (-4000, 0)], "align_residual_too_large", None, None),
    ("mirror", [A, B, C], [(0, 0), (6000, 0), (0, -4000)], "align_residual_too_large", None, None),
    ("rotation_0_1_deg", [A, B, C], [(0, 0), (6000, 10), (-7, 4000)], None, (-2, 3), 8),
    ("collinear", [(0, 0), (3000, 0), (6000, 0)], [(0, 0), (3000, 0), (6000, 0)], "align_collinear", None, None),
    ("collinear_model_only", [A, B, C], [(0, 0), (3000, 0), (6000, 0)], "align_collinear", None, None),
    ("zero_points", [], [], "align_too_few", None, None),
    ("one_point", [A], [A], "align_too_few", None, None),
    ("two_points", [A, B], [A, B], "align_too_few", None, None),
    ("duplicate_drawing_point", [A, A, B, C], [(0, 0), (1, 0), (6000, 0), (0, 4000)], "align_duplicate", None, None),
    ("duplicate_model_point", [A, B, C, (6000, 4000)], [(0, 0), (6000, 0), (0, 4000), (6000, 0)], "align_duplicate",
     None, None),
    ("half_up_positive", [(0, 0), (4000, 0), (0, 4000), (4000, 4000)], [(1, 0), (4001, 0), (0, 4000), (4000, 4000)],
     None, (1, 0), 1),
    ("half_away_negative", [(0, 0), (4000, 0), (0, 4000), (4000, 4000)], [(-1, 0), (3999, 0), (0, 4000), (4000, 4000)],
     None, (-1, 0), 1),
]


class AlignCases(unittest.TestCase):
    def test_case_table(self) -> None:
        for name, drawn, built, reason, shift, residual in ALIGN_CASES:
            with self.subTest(case=name):
                code, report = run_pairs(list(zip(drawn, built)))
                self.assertEqual(code, 0 if reason is None else 1)
                if reason is None:
                    self.assertEqual(report["align"]["numbers"]["shift_mm"], list(shift))
                    self.assertEqual(report["align"]["numbers"]["residual_mm"], residual)
                    self.assertEqual(report["align"]["numbers"]["points_used"], len(drawn))
                else:
                    self.assertEqual(report["state"], "align_rejected")
                    self.assertEqual(report["align"]["reason"], reason)
                    self.assertNotIn("compare", report)

    def test_boundary_residual_twenty_is_accepted_twenty_one_is_not(self) -> None:
        accepted = next(c for c in ALIGN_CASES if c[0] == "y_plus_minus_20")
        refused = next(c for c in ALIGN_CASES if c[0] == "y_plus_minus_21")
        self.assertIsNone(accepted[3])
        self.assertEqual(refused[3], "align_residual_too_large")

    def test_other_floor_and_wrong_digest_are_a_mismatch(self) -> None:
        drawing, model = table(), table()
        good = align(drawing, model, moved([A, B, C], 0, 0))
        for name, change in (("other_floor", {"floor": "2F"}), ("drawing_digest", {"drawing_digest": "0" * 64}),
                             ("model_digest", {"model_digest": "f" * 64}), ("unknown_floor_name", {"floor": "nope"})):
            with self.subTest(case=name):
                code, report = run(drawing, model, {**good, **change})
                self.assertEqual((code, report["align"]["reason"]), (1, "align_mismatch"))

    def test_alignment_of_another_pair_of_tables_is_a_mismatch(self) -> None:
        drawing, model = table(), table()
        other = table(walls=[wall("w1", 0)])
        _code, report = run(drawing, model, align(other, model, moved([A, B, C], 0, 0)))
        self.assertEqual(report["align"]["reason"], "align_mismatch")

    def test_alignment_shape(self) -> None:
        drawing, model = table(), table()
        good = align(drawing, model, moved([A, B, C], 0, 0))
        broken = {
            "extra_key": {**good, "more": 1}, "points_not_list": {**good, "points": "x"},
            "point_missing_side": {**good, "points": [{"drawing": [0, 0]}] * 3},
            "point_bool": {**good, "points": [{"drawing": [True, 0], "model": [0, 0]}] * 3},
            "digest_upper": {**good, "drawing_digest": good["drawing_digest"].upper()},
            "too_many_points": {**good, "points": [{"drawing": [i * 3000, 0], "model": [i * 3000, 0]} for i in range(65)]},
            "not_an_object": [1, 2, 3], "floor_number": {**good, "floor": 1},
        }
        for name, bad in broken.items():
            with self.subTest(case=name):
                code, report = run(drawing, model, bad)
                self.assertEqual((code, report["state"], report["align"]["reason"]), (1, "align_rejected", "align_shape"))

    def test_exact_arithmetic_helpers(self) -> None:
        self.assertEqual([mod.rounded_mean(v) for v in ([1, 0, 0, 0], [-1, 0, 0, 0], [1, 1, 0, 0], [-1, -1, 0, 0], [3])],
                         [0, 0, 1, -1, 3])
        self.assertFalse(mod.spread_exceeds(5980 ** 2, 6000 ** 2, 20))  # exactly 20: not more
        self.assertTrue(mod.spread_exceeds(5979 ** 2, 6000 ** 2, 20))
        self.assertTrue(mod.spread_exceeds(6021 ** 2, 6000 ** 2, 20))
        self.assertFalse(mod.spread_exceeds(6020 ** 2, 6000 ** 2, 20))
        self.assertEqual([mod.ceil_root(v) for v in (0, 1, 2, 400, 401)], [0, 1, 2, 20, 21])


# --------------------------------------------------------------------- reading the input
def with_extra(extra, key="x"):
    drawing = table()
    drawing[key] = extra
    model = table()
    return json.dumps({"drawing": drawing, "model": model,
                       "plan_align": align(table(), model, moved([A, B, C], 0, 0))}).encode("utf-8")


def nested(depth):
    return "[" * depth + "]" * depth


def raw_input(drawing_text, model_text="null", align_text="{}"):
    return f'{{"drawing":{drawing_text},"model":{model_text},"plan_align":{align_text}}}'.encode()


class ReadingTheInput(unittest.TestCase):
    def refused(self, data, cause):
        code, report = run_raw(data)
        self.assertEqual((code, report.get("error"), report.get("cause")), (2, "input_rejected", cause))
        self.assertEqual(set(report), {"schema", "tool", "command", "error", "cause"})

    def test_refusals_with_a_fixed_cause(self) -> None:
        cases = {
            "empty": (b"", "stdin_empty"), "bom": (b"\xef\xbb\xbf{}", "encoding"), "bad_utf8": (b'{"a":"\xff"}', "encoding"),
            "control_char": (b'{"a":"x\x01"}', "encoding"), "escaped_control": (b'{"a":"\\u0001"}', "encoding"),
            "trailing": (raw_input("{}") + b" x", "json_syntax"), "array_on_top": (b"[]", "json_syntax"),
            "text_on_top": (b"hello", "json_syntax"), "truncated": (raw_input("{")[:-3], "json_syntax"),
            "proto_key": (raw_input('{"__proto__":1}'), "json_syntax"), "single_quote": (b"{'a':1}", "json_syntax"),
            "missing_part": (b'{"drawing":{},"model":{}}', "input_shape"),
            "extra_part": (b'{"drawing":{},"model":{},"plan_align":{},"more":1}', "input_shape"),
            "drawing_not_object": (raw_input("[]", "{}"), "input_shape"),
            "dup_key": (b'{"drawing":{},"drawing":{},"model":{},"plan_align":{}}', "duplicate_key"),
            "dup_case": (raw_input('{"a":1,"A":2}'), "duplicate_key"),
            "dup_space": (raw_input('{"ab":1,"a b":2}'), "duplicate_key"),
            "dup_zero_width": (raw_input('{"ab":1,"a\\u200bb":2}'), "duplicate_key"),
            "dup_fullwidth": (raw_input('{"ab":1,"\\uff41b":2}'), "duplicate_key"),
            "float": (raw_input('{"a":1.5}'), "integer_form"), "exponent": (raw_input('{"a":1e3}'), "integer_form"),
            "minus_zero": (raw_input('{"a":-0}'), "integer_form"), "leading_zero": (raw_input('{"a":01}'), "json_syntax"),
            "plus_sign": (raw_input('{"a":+1}'), "json_syntax"), "nan": (raw_input('{"a":NaN}'), "integer_form"),
            "infinity": (raw_input('{"a":Infinity}'), "integer_form"),
            "eleven_digits": (raw_input('{"a":12345678901}'), "integer_form"),
            "string_65": (raw_input('{"a":"' + "x" * 65 + '"}'), "string_too_long"),
            "string_long_escapes": (raw_input('{"a":"' + "\\n" * 200 + '"}'), "string_too_long"),
            "array_1025": (raw_input('{"a":[' + ",".join("1" * 1 for _ in range(1025)) + "]}"), "too_many_items"),
            "depth_10": (raw_input('{"a":' + nested(8) + "}"), "depth"),
            "bad_escape": (raw_input('{"a":"\\q"}'), "json_syntax"),
        }
        for name, (data, cause) in cases.items():
            with self.subTest(case=name):
                self.refused(data, cause)

    def test_limits_are_inclusive(self) -> None:
        for name, text in (("string_64", '{"a":"' + "x" * 64 + '"}'), ("ten_digits", '{"a":-1234567890}'),
                           ("array_1024", '{"a":[' + ",".join("1" for _ in range(1024)) + "]}"),
                           ("depth_9", '{"a":' + nested(7) + "}")):
            with self.subTest(case=name):
                code, report = run_raw(raw_input(text, "{}"))
                self.assertEqual(report["state"], "shape_invalid")  # read fine, the table is not a table
                self.assertEqual(code, 1)

    def test_size_boundaries(self) -> None:
        drawing = json.dumps(table(), separators=(",", ":"))
        model = json.dumps(table(), separators=(",", ":"))
        pad = lambda text, size: text[:-1] + " " * (size - len(text)) + "}"
        align_text = json.dumps(align(table(), table(), moved([A, B, C], 0, 0)), separators=(",", ":"))
        code, report = run_raw(raw_input(pad(drawing, mod.MAX_TABLE_BYTES), model, align_text))
        self.assertEqual(code, 0)
        self.assertEqual(report["inputs"][0]["bytes"], 262144)
        self.refused(raw_input(pad(drawing, mod.MAX_TABLE_BYTES + 1), model, align_text), "table_too_big")
        self.refused(raw_input(drawing, pad(model, mod.MAX_TABLE_BYTES + 1), align_text), "table_too_big")
        padded_align = pad(align_text, mod.MAX_ALIGN_BYTES)
        self.assertEqual(run_raw(raw_input(drawing, model, padded_align))[1]["inputs"][2]["bytes"], 16384)
        self.refused(raw_input(drawing, model, pad(align_text, mod.MAX_ALIGN_BYTES + 1)), "table_too_big")
        whole = raw_input(drawing, model, align_text)
        self.assertEqual(mod.MAX_STDIN_BYTES, 540672)
        self.assertEqual(run_raw(whole + b" " * (540672 - len(whole)))[0], 0)
        self.refused(whole + b" " * (540673 - len(whole)), "stdin_too_big")

    def test_arguments_are_not_taken(self) -> None:
        for argv in (["file.json"], ["--x"], ["-h", "-h"], ["a", "b"]):
            with self.subTest(argv=argv):
                code, report = run_raw(b"{}", argv)
                self.assertEqual((code, report["cause"]), (2, "usage"))

    def test_help_prints_the_description_and_exits_zero(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(mod.main(["-h"], io.BytesIO(b"")), 0)
        self.assertIn("plan_compare.py", out.getvalue())

    def test_terminal_input_is_refused(self) -> None:
        class Tty(io.BytesIO):
            def isatty(self):
                return True

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = mod.main([], Tty(b"{}"))
        self.assertEqual((code, json.loads(out.getvalue())["cause"]), (2, "stdin_is_terminal"))

    def test_a_silent_input_times_out(self) -> None:
        release = threading.Event()

        class Silent:
            def read(self, size=-1):
                release.wait(5)
                return b""

        old = mod.READ_SECONDS
        mod.READ_SECONDS = 0.2
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                code = mod.main([], Silent())
        finally:
            mod.READ_SECONDS = old
            release.set()
            mod._stalled = False
        self.assertEqual((code, json.loads(out.getvalue())["cause"]), (2, "stdin_timeout"))

    def test_the_computing_time_is_bounded(self) -> None:
        old = mod.COMPUTE_SECONDS
        mod.COMPUTE_SECONDS = -1
        try:
            drawing = table(walls=[wall(f"w{i}", i * 3000) for i in range(40)])
            code, report = run(drawing, drawing, align(drawing, drawing, moved([A, B, C], 0, 0)))
        finally:
            mod.COMPUTE_SECONDS = old
        self.assertEqual((code, report["cause"]), (2, "compute_timeout"))

    def test_runs_as_a_program_without_leaving_files(self) -> None:
        before = set(SCRIPT_DIR.iterdir())
        done = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT)], input=b"", capture_output=True, timeout=30, check=False)
        self.assertEqual(done.returncode, 2)
        self.assertEqual(json.loads(done.stdout)["cause"], "stdin_empty")
        done = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), "-h"], capture_output=True, timeout=30, check=False)
        self.assertEqual(done.returncode, 0)
        self.assertEqual(set(SCRIPT_DIR.iterdir()), before)  # no __pycache__ and nothing else


# --------------------------------------------------------------------- the shape of a table
def shape_of(drawing):
    code, report = run(drawing, table(), align(table(), table(), moved([A, B, C], 0, 0)))
    if report.get("state") != "shape_invalid":
        return code, report.get("state"), None
    return code, "shape_invalid", [(r["code"], r["where"]) for r in report["reasons"]["drawing"]]


def with_(base=None, **over):
    out = dict(base or table())
    out.update(over)
    return out


def without(*names):
    return {k: v for k, v in table().items() if k not in names}


GOOD_ROOM = {"id": "r1", "floor": "1F", "outline_mm": K([[0, 0], [1000, 0], [0, 1000]]), "name": K("Hall"), "use": K("hall")}

SHAPE_CASES = [
    ("wrong_tool", with_(tool="x"), [("FORMAT", "top")]),
    ("wrong_schema", with_(schema=2), [("FORMAT", "top")]),
    ("schema_bool", with_(schema=True), [("FORMAT", "top")]),
    ("wrong_unit", with_(unit="cm"), [("FORMAT", "top")]),
    ("missing_walls", without("walls"), [("TOP_KEYS", "top")]),
    ("missing_unit_only", without("unit"), [("TOP_KEYS", "top")]),
    ("extra_top_key", with_(more=1), [("TOP_KEYS", "top")]),
    ("units_source_bad", with_(units_source="maybe"), [("UNITS_SOURCE", "top")]),
    ("scale_zero", with_(scale=0), [("SCALE", "top")]),
    ("scale_text", with_(scale="auto"), [("SCALE", "top")]),
    ("scale_bool", with_(scale=True), [("SCALE", "top")]),
    ("scale_too_big", with_(scale=100001), [("SCALE", "top")]),
    ("independent_text", with_(independent_sources="yes"), [("INDEPENDENT_TYPE", "top")]),
    ("category_not_list", with_(walls={}), [("CATEGORY_TYPE", "walls")]),
    ("item_not_object", with_(walls=[1]), [("ITEM_KEYS", "walls")]),
    ("item_extra_key", with_(walls=[{**wall("w1", 0), "more": 1}]), [("ITEM_KEYS", "walls")]),
    ("item_missing_key", with_(walls=[{k: v for k, v in wall("w1", 0).items() if k != "thickness_mm"}]),
     [("ITEM_KEYS", "walls")]),
    ("item_id_blank", with_(walls=[wall("W 1", 0)]), [("ITEM_ID", "walls")]),
    ("item_id_number", with_(walls=[wall(5, 0)]), [("ITEM_ID", "walls")]),
    ("item_id_upper", with_(walls=[wall("W1", 0)]), [("ITEM_ID", "walls")]),
    ("item_id_dup", with_(walls=[wall("w1", 0), wall("w1", 3000)]), [("ID_DUP", "walls")]),
    ("floor_name_bad", with_(floors=[{"id": "99F", "level_mm": K(0)}]), [("FLOOR_NAME", "floors")]),
    ("floor_dup", with_(floors=[{"id": "1F", "level_mm": K(0)}, {"id": "1F", "level_mm": K(3000)}]),
     [("FLOOR_DUP", "floors")]),
    ("floor_mixed", with_(floors=[{"id": "?", "level_mm": U}, {"id": "1F", "level_mm": K(0)}]),
     [("FLOOR_MIXED", "floors")]),
    ("floor_question_with_level", with_(floors=[{"id": "?", "level_mm": K(0)}]), [("FLOOR_LEVEL", "floors")]),
    ("floor_ref_unknown_floor", with_(walls=[wall("w1", 0, floor="2F")]), [("FLOOR_REF", "walls")]),
    ("floor_ref_number", with_(walls=[wall("w1", 0, floor=1)]), [("FLOOR_REF", "walls")]),
    ("cell_without_value", with_(walls=[{**wall("w1", 0), "thickness_mm": {"state": "known"}}]), [("CELL_FORM", "walls")]),
    ("cell_bare_number", with_(walls=[{**wall("w1", 0), "thickness_mm": 200}]), [("CELL_FORM", "walls")]),
    ("cell_unknown_with_value", with_(walls=[{**wall("w1", 0), "thickness_mm": {"state": "unknown", "value": 0}}]),
     [("CELL_FORM", "walls")]),
    ("cell_bad_state", with_(walls=[{**wall("w1", 0), "thickness_mm": {"state": "seen", "value": 1}}]),
     [("CELL_FORM", "walls")]),
    ("cell_value_zero", with_(walls=[wall("w1", 0, thickness=K(0))]), [("CELL_VALUE", "walls")]),
    ("cell_value_bool", with_(walls=[wall("w1", 0, thickness=K(True))]), [("CELL_VALUE", "walls")]),
    ("cell_segment_three", with_(walls=[{**wall("w1", 0), "segment_mm": K([0, 0, 1])}]), [("CELL_VALUE", "walls")]),
    ("cell_beyond_limit", with_(floors=[{"id": "1F", "level_mm": K(10 ** 9 + 1)}]), [("CELL_VALUE", "floors")]),
    ("door_direction", with_(doors=[{**door("d1", 0, 0), "wall_direction": K("z")}]), [("CELL_VALUE", "doors")]),
    ("room_name_slash", with_(rooms=[{**GOOD_ROOM, "name": K("a/b")}]), [("TEXT_FORM", "rooms")]),
    ("room_name_dots", with_(rooms=[{**GOOD_ROOM, "name": K("a..b")}]), [("TEXT_FORM", "rooms")]),
    ("room_name_blank", with_(rooms=[{**GOOD_ROOM, "name": K("   ")}]), [("TEXT_FORM", "rooms")]),
    ("room_name_fraction_slash", with_(rooms=[{**GOOD_ROOM, "name": K("a\u2044b")}]), [("TEXT_FORM", "rooms")]),
    ("room_name_number", with_(rooms=[{**GOOD_ROOM, "name": K(5)}]), [("CELL_VALUE", "rooms")]),
    ("room_outline_two", with_(rooms=[{**GOOD_ROOM, "outline_mm": K([[0, 0], [1, 1]])}]), [("OUTLINE_SIZE", "rooms")]),
    ("room_outline_65", with_(rooms=[{**GOOD_ROOM, "outline_mm": K([[i, i] for i in range(65)])}]),
     [("OUTLINE_SIZE", "rooms")]),
    # mixed cases (expected lists written by hand from the fixed order of the codes and the categories)
    ("two_errors_in_two_places", with_(tool="x", windows=[1]), [("FORMAT", "top"), ("ITEM_KEYS", "windows")]),
    ("same_category_twice", with_(walls=[1, 2, 3]), [("ITEM_KEYS", "walls")]),
    ("same_code_two_categories", with_(doors=[1], walls=[1]), [("ITEM_KEYS", "walls"), ("ITEM_KEYS", "doors")]),
    ("three_codes_fixed_order", with_(units_source="x", scale=0, walls=[wall("w1", 0), wall("w1", 3000)], rooms=[1]),
     [("UNITS_SOURCE", "top"), ("SCALE", "top"), ("ITEM_KEYS", "rooms"), ("ID_DUP", "walls")]),
    ("shape_with_unknown_is_shape_only", with_(tool="x", units_source="unknown"), [("FORMAT", "top")]),
]

GOOD_TABLES = {
    "plain": table(), "with_room": table(rooms=[GOOD_ROOM]), "units_header": table(units_source="header"),
    "scale_unknown_is_not_a_shape_problem": table(scale="unknown"), "independent_true": table(independent_sources=True),
    "two_floors": table(floors=[{"id": "1F", "level_mm": K(0)}, {"id": "2F", "level_mm": U}]),
    "outline_64": table(rooms=[{**GOOD_ROOM, "outline_mm": K([[i, i * 2] for i in range(64)])}]),
    "unknown_and_absent_cells": table(walls=[{**wall("w1", 0), "segment_mm": U, "thickness_mm": N}]),
}


class TableShape(unittest.TestCase):
    def test_case_table(self) -> None:
        for name, tab, expected in SHAPE_CASES:
            with self.subTest(case=name):
                self.assertEqual(shape_of(tab), (1, "shape_invalid", expected))

    def test_good_tables_are_not_shape_problems(self) -> None:
        for name, tab in GOOD_TABLES.items():
            with self.subTest(case=name):
                _code, state, _reasons = shape_of(tab)
                self.assertNotEqual(state, "shape_invalid")

    def test_both_tables_are_checked_and_listed_apart(self) -> None:
        _code, report = run(with_(tool="x"), with_(scale=0), {})
        self.assertEqual(report["state"], "shape_invalid")
        self.assertEqual(report["reasons"]["drawing"], [{"code": "FORMAT", "where": "top"}])
        self.assertEqual(report["reasons"]["model"], [{"code": "SCALE", "where": "top"}])
        self.assertNotIn("compare", report)

    def test_typed_text_is_never_repeated(self) -> None:
        secret = "GEMINI_API" + "_KEY=" + "AI" + "za" + "Sy" + "FAKE" * 8  # built in parts: no secret-looking text in the source
        tab = with_(tool=secret, rooms=[{**GOOD_ROOM, "id": "r1", "name": K(secret), "use": K("C" + ":" + "\\" + "Users" + "\\x")}],
                    walls=[wall("secret-wall-id", 0)])
        raw = json.dumps({"drawing": tab, "model": table(), "plan_align": {}}).encode("utf-8")
        _code, report = run_raw(raw)
        text = json.dumps(report)
        for fragment in ("AIza", "GEMINI", "secret-wall-id", "Users", "FAKEFAKE"):
            self.assertNotIn(fragment, text)
        self.assertEqual(report["state"], "shape_invalid")


# --------------------------------------------------------------------- stops
def lone_floor(tab, level=U):
    return with_(tab, floors=[{"id": "?", "level_mm": level}])


class Stops(unittest.TestCase):
    def stop_of(self, drawing, model):
        code, report = run(drawing, model, {})
        self.assertEqual(code, 1)
        self.assertEqual(report["state"], "stopped_unknown")
        self.assertNotIn("compare", report)
        self.assertNotIn("align", report)
        return report["stop"]

    def test_each_stop(self) -> None:
        self.assertEqual(self.stop_of(lone_floor(table()), table()), {"reason": "floor_unknown", "tables": ["drawing"]})
        self.assertEqual(self.stop_of(table(), with_(walls=[wall("w1", 0, floor="?")])),
                         {"reason": "floor_unknown", "tables": ["model"]})
        self.assertEqual(self.stop_of(table(units_source="unknown"), table()),
                         {"reason": "units_unknown", "tables": ["drawing"]})
        self.assertEqual(self.stop_of(table(), table(scale="unknown")), {"reason": "scale_unknown", "tables": ["model"]})

    def test_the_highest_priority_stop_wins_and_lists_its_tables(self) -> None:
        self.assertEqual(self.stop_of(table(units_source="unknown", scale="unknown"), lone_floor(table())),
                         {"reason": "floor_unknown", "tables": ["model"]})
        self.assertEqual(self.stop_of(table(scale="unknown"), table(units_source="unknown")),
                         {"reason": "units_unknown", "tables": ["model"]})
        self.assertEqual(self.stop_of(table(units_source="unknown"), table(units_source="unknown")),
                         {"reason": "units_unknown", "tables": ["drawing", "model"]})

    def test_a_shape_problem_beats_a_stop(self) -> None:
        _code, report = run(table(units_source="unknown"), with_(tool="x"), {})
        self.assertEqual(report["state"], "shape_invalid")

    def test_a_stop_beats_a_bad_alignment(self) -> None:
        self.assertEqual(self.stop_of(table(scale="unknown"), table())["reason"], "scale_unknown")

    def test_units_from_the_header_are_shown_as_low_trust_and_scale_as_display_only(self) -> None:
        drawing = table(units_source="header", scale=50)
        model = table()
        _code, report = run(drawing, model, align(drawing, model, moved([A, B, C], 0, 0)))
        self.assertEqual(report["tables"]["drawing"]["units_trust"], "low")
        self.assertEqual(report["tables"]["model"]["units_trust"], "confirmed")
        self.assertEqual(report["tables"]["drawing"]["scale_use"], "display_only")
        self.assertIn("scale_is_display_only", report["limits"])


# --------------------------------------------------------------------- the comparison
def wall_pair_input(count=10, mutate=None):
    shift = (1000, 500)
    drawing = table(walls=[wall(f"w{i}", i * 3000) for i in range(count)])
    model = table(walls=[wall(f"m{i}", i * 3000, dx=shift[0], dy=shift[1]) for i in range(count)])
    if mutate:
        mutate(drawing, model)
    return drawing, model, moved([A, B, C], *shift)


def walls_of(report):
    return report["compare"]["categories"]["walls"]


class Comparison(unittest.TestCase):
    def go(self, drawing, model, pairs):
        return run(drawing, model, align(drawing, model, pairs))

    def test_ten_wall_pairs_exact_numbers(self) -> None:
        drawing, model, pairs = wall_pair_input()
        code, report = self.go(drawing, model, pairs)
        walls = walls_of(report)
        self.assertEqual((code, report["state"], walls["pairs"]), (0, "compared", 10))
        self.assertEqual(walls["items"]["drawing"], {"items": 10, "other_floor": 0, "cell_unknown": 0,
                                                     "cell_absent": 0, "unmatched": 0, "paired": 10})
        self.assertEqual(walls["items"]["model"], walls["items"]["drawing"])
        self.assertEqual(report["align"]["numbers"]["shift_mm"], [1000, 500])

    def test_an_unknown_cell_changes_the_numbers_and_an_absent_cell_is_counted_apart(self) -> None:
        def set_unknown(drawing, model):
            drawing["walls"][3]["segment_mm"] = U

        def set_absent(drawing, model):
            drawing["walls"][3]["segment_mm"] = N

        for name, mutate, key in (("unknown", set_unknown, "cell_unknown"), ("absent", set_absent, "cell_absent")):
            with self.subTest(case=name):
                drawing, model, pairs = wall_pair_input(mutate=mutate)
                _code, report = self.go(drawing, model, pairs)
                walls = walls_of(report)
                self.assertEqual(walls["pairs"], 9)
                self.assertEqual(walls["items"]["drawing"][key], 1)
                self.assertEqual(walls["items"]["model"]["unmatched"], 1)
                for table_name in ("drawing", "model"):  # every item is counted exactly once
                    side = walls["items"][table_name]
                    self.assertEqual(side["items"], side["paired"] + side["unmatched"] + side["cell_unknown"]
                                     + side["cell_absent"] + side["other_floor"])
                causes = {c["cause"]: c for c in report["unseen_causes"]}
                self.assertEqual(causes[key]["scope"], ["drawing.walls#4"])
                self.assertEqual(causes["unmatched"]["scope"], ["model.walls#4"])

    def test_a_stretched_wall_is_still_a_pair_and_no_distance_is_reported(self) -> None:
        def stretch(drawing, model):
            model["walls"][2]["segment_mm"] = K([1000, 6500, 7100, 6500])

        drawing, model, pairs = wall_pair_input(3, stretch)
        _code, report = self.go(drawing, model, pairs)
        walls = walls_of(report)
        self.assertEqual(walls["pairs"], 3)
        self.assertEqual(set(walls), {"pairs", "items"})  # counts only: no offset, length or width numbers

    def test_the_wall_radius_edge(self) -> None:
        # the middles of the two walls are exactly MATCH_RADIUS_MM apart (still a pair) or one more (not a pair)
        for gap, pairs in ((mod.MATCH_RADIUS_MM, 1), (mod.MATCH_RADIUS_MM + 1, 0)):
            with self.subTest(gap=gap):
                _code, report = run_pairs(moved([A, B, C], 0, 0), table(walls=[wall("w1", 0)]), table(walls=[wall("w1", gap)]))
                self.assertEqual(walls_of(report)["pairs"], pairs)

    def test_a_door_with_an_unknown_width_is_still_paired(self) -> None:
        drawing = table(doors=[door("d1", 1000, 0)])
        model = table(doors=[{**door("d1", 1000, 0), "width_mm": U}])
        _code, report = self.go(drawing, model, moved([A, B, C], 0, 0))
        self.assertEqual(report["compare"]["categories"]["doors"]["pairs"], 1)  # the width is not looked at in this version

    def test_the_nearest_on_both_sides_and_the_radius(self) -> None:
        drawing = table(doors=[door("d1", 1000, 0), door("d2", 1400, 0)])
        model = table(doors=[door("d1", 1100, 0)])  # nearest to d1 (100), d2 is nearer to nobody
        _code, report = self.go(drawing, model, moved([A, B, C], 0, 0))
        doors = report["compare"]["categories"]["doors"]
        self.assertEqual((doors["pairs"], doors["items"]["drawing"]["unmatched"], doors["items"]["model"]["unmatched"]), (1, 1, 0))
        far = table(doors=[door("d1", 1000, 0)])
        farther = table(doors=[door("d1", 1000 + mod.MATCH_RADIUS_MM + 1, 0)])
        self.assertEqual(self.go(far, farther, moved([A, B, C], 0, 0))[1]["compare"]["pairs_total"], 0)
        edge = table(doors=[door("d1", 1000 + mod.MATCH_RADIUS_MM, 0)])
        self.assertEqual(self.go(far, edge, moved([A, B, C], 0, 0))[1]["compare"]["pairs_total"], 1)

    def test_other_floor_items_are_left_out(self) -> None:
        floors = [{"id": "1F", "level_mm": K(0)}, {"id": "2F", "level_mm": K(3000)}]
        drawing = table(floors=floors, doors=[door("d1", 1000, 0), door("d2", 1000, 0, floor="2F")])
        model = table(floors=floors, doors=[door("d1", 1000, 0)])
        _code, report = self.go(drawing, model, moved([A, B, C], 0, 0))
        doors = report["compare"]["categories"]["doors"]
        self.assertEqual((doors["pairs"], doors["items"]["drawing"]["other_floor"]), (1, 1))

    def test_empty_results_say_why(self) -> None:
        code, report = run_pairs(moved([A, B, C], 0, 0))
        self.assertEqual((code, report["state"], report["compare"]["empty_reason"]), (0, "compared_empty", "table_empty"))
        code, report = self.go(table(doors=[door("d1", 0, 0)]), table(doors=[door("d1", 9000, 0)]), moved([A, B, C], 0, 0))
        self.assertEqual((code, report["state"], report["compare"]["empty_reason"]), (0, "compared_empty", "no_pairs"))
        self.assertEqual(consume(report, code), "no_numbers")
        # nothing was paired: nothing was measured against anything, so neither table is called "measured"
        self.assertEqual([(i["id"], i["reason"], i["how"]) for i in report["unseen_report"]["unseen_items"]],
                         [(1, "unknown_value", "not_checked"), (2, "unknown_value", "not_checked")])

    def test_rooms_are_counted_not_compared(self) -> None:
        drawing = table(rooms=[GOOD_ROOM])
        model = table(rooms=[GOOD_ROOM, {**GOOD_ROOM, "id": "r2"}])
        _code, report = self.go(drawing, model, moved([A, B, C], 0, 0))
        causes = {c["cause"]: c for c in report["unseen_causes"]}
        self.assertEqual(causes["rooms_not_compared"]["scope"], ["drawing.rooms#1", "model.rooms#1", "model.rooms#2"])
        self.assertNotIn("rooms", report["compare"]["categories"])

    def test_scope_lists_are_capped_and_hold_only_places(self) -> None:
        drawing = table(doors=[door(f"d{i}", i * 3000, 0) for i in range(60)])
        model = table()
        _code, report = self.go(drawing, model, moved([A, B, C], 0, 0))
        causes = {c["cause"]: c for c in report["unseen_causes"]}
        self.assertEqual(causes["unmatched"]["count"], 60)
        self.assertEqual(len(causes["unmatched"]["scope"]), mod.MAX_SCOPE_LISTED)
        self.assertTrue(causes["unmatched"]["scope_truncated"])
        for cause in report["unseen_causes"]:
            for scope in cause["scope"]:
                self.assertRegex(scope, SCOPE_FORM)


# --------------------------------------------------------------------- what the answer may and may not say
class Answers(unittest.TestCase):
    def finished(self):
        drawing, model, pairs = wall_pair_input(3)
        return run(drawing, model, align(drawing, model, pairs))

    def all_answers(self):
        yield self.finished()
        yield run(table(scale="unknown"), table(), {})
        yield run(with_(tool="x"), table(), {})
        yield run(table(), table(), {})
        yield run_raw(b"")

    def test_no_verdict_words_and_the_fixed_notice(self) -> None:
        for code, report in self.all_answers():
            with self.subTest(state=report.get("state") or report.get("error")):
                self.assertFalse(words_of(report) & FORBIDDEN_WORDS)
                if "state" in report:
                    self.assertEqual(report["notice"], "hints only, never a verdict or a block")
                    self.assertIs(report["human_review_required"], True)

    def test_exit_zero_is_not_a_pass(self) -> None:
        for code, report in self.all_answers():
            self.assertNotIn(consume(report, code), ("pass", "PASS", "ok"))
        code, report = self.finished()
        self.assertEqual(consume(report, code), "numbers")
        for blocked in (run(table(scale="unknown"), table(), {}), run(with_(tool="x"), table(), {}),
                        run(table(), table(), {"floor": "1F"})):
            self.assertEqual(consume(blocked[1], blocked[0]), "unknown")
            self.assertEqual(blocked[0], 1)
            self.assertFalse({"compare", "offset_mm", "pairs_total"} & set(blocked[1]))
        self.assertEqual(consume(*run_raw(b"")[::-1]), "refused")

    def test_independent_sources_is_always_false_and_unconfirmed_is_listed(self) -> None:
        for name, extra in (("true", {"independent_sources": True}), ("false", {"independent_sources": False}), ("missing", {})):
            with self.subTest(case=name):
                drawing, model = table(**extra), table(**extra)
                _code, report = run(drawing, model, align(drawing, model, moved([A, B, C], 0, 0)))
                self.assertIs(report["independent_sources"], False)
                self.assertIn("independent_sources_unconfirmed", {c["cause"] for c in report["unseen_causes"]})
                text = json.dumps(report).lower()
                for wording in ("same source", "copied", "not independent", "guarantee", "detected"):
                    self.assertNotIn(wording, text)

    def test_the_headline_counts_what_remains(self) -> None:
        _code, report = self.finished()
        total = sum(c["count"] for c in report["unseen_causes"])
        self.assertEqual(report["unconfirmed_total"], total)
        self.assertEqual(report["summary"], f"unconfirmed {total} remain, check before use")
        self.assertGreaterEqual(total, 3)  # the three that are always there

    def test_unseen_report_uses_only_the_existing_format(self) -> None:
        _code, report = self.finished()
        sheet = report["unseen_report"]
        self.assertEqual((sheet["schema"], sheet["unreviewed_total"], sheet["contradictions_total"], sheet["coverage"]),
                         (1, None, 0, "incomplete"))
        self.assertEqual(sheet["unseen_total"], len(sheet["unseen_items"]))
        for item in sheet["unseen_items"]:
            self.assertEqual(set(item), {"id", "what", "reason", "how"})
            self.assertIn(item["reason"], OWN_REASONS)
            self.assertFalse({item["reason"]} & RESERVED)
            self.assertIn(item["what"], CANON_WHAT)
            self.assertIn(item["how"], CANON_HOW)
            self.assertIn(item["id"], (1, 2))

    def test_the_thresholds_are_printed(self) -> None:
        _code, report = self.finished()
        self.assertEqual(report["thresholds"], {"align_residual_mm": 20, "align_min_pair_mm": 2000, "match_radius_mm": 1000,
                                                "max_stdin_bytes": 540672, "read_seconds": 10, "compute_seconds": 10})
        self.assertIn("20 mm", report["align"]["note"])

    def test_the_help_text_names_exactly_the_printed_values(self) -> None:
        printed = ("align_residual_mm", "align_min_pair_mm", "match_radius_mm", "max_stdin_bytes", "read_seconds",
                   "compute_seconds")
        self.assertEqual(set(self.finished()[1]["thresholds"]), set(printed))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(mod.main(["-h"]), 0)
        text = " ".join(out.getvalue().split())
        for name in printed:
            self.assertIn(name, text)
        self.assertIn("The six values printed", text)
        self.assertIn("the other limits", text.lower())
        self.assertIn("are not printed", text)
        self.assertNotIn("All limits and thresholds below are START VALUES", text)

    def test_digest_is_printed_and_stable(self) -> None:
        drawing, model, pairs = wall_pair_input(1)
        first = run(drawing, model, align(drawing, model, pairs))[1]
        again = run(drawing, model, align(drawing, model, pairs))[1]
        self.assertEqual(first["digests"], again["digests"])
        self.assertEqual(first["digests"]["drawing"], digest(drawing))
        self.assertEqual(digest(table()), "1e1570d8c1f78aaf0bfcd4395e894d5fc06f7955e6bf4d630ffe22ad3dc2291e")

    def test_the_answer_has_no_personal_path_or_mail(self) -> None:
        text = json.dumps(self.finished()[1])
        self.assertIsNone(re.search(r"[A-Za-z]:[\\/]|@|\\\\|/home/|/Users/", text))

    def test_constants_are_exactly_the_closed_lists(self) -> None:
        self.assertEqual(mod.STOP_CODES, ("floor_unknown", "units_unknown", "scale_unknown"))
        self.assertEqual(mod.SHAPE_CODES, ("FORMAT", "TOP_KEYS", "UNITS_SOURCE", "SCALE", "INDEPENDENT_TYPE", "CATEGORY_TYPE",
                                           "ITEM_KEYS", "ITEM_ID", "ID_DUP", "FLOOR_NAME", "FLOOR_DUP", "FLOOR_MIXED",
                                           "FLOOR_LEVEL", "FLOOR_REF", "CELL_FORM", "CELL_VALUE", "TEXT_FORM", "OUTLINE_SIZE"))
        self.assertEqual(mod.ALIGN_REASONS, ("align_shape", "align_mismatch", "align_too_few", "align_duplicate",
                                             "align_points_too_close", "align_collinear", "align_scale_anomaly",
                                             "align_residual_too_large"))
        self.assertEqual(mod.CAUSES, ("cell_unknown", "cell_absent", "unmatched", "other_floor", "rooms_not_compared",
                                      "wall_reference_unknown", "no_door_window_height_in_contract",
                                      "difference_numbers_not_reported", "independent_sources_unconfirmed"))
        self.assertEqual(set(mod.UNSEEN_REASONS), OWN_REASONS)
        self.assertEqual((mod.ALIGN_RESIDUAL_MM, mod.ALIGN_MIN_PAIR_MM, mod.MATCH_RADIUS_MM), (20, 2000, 1000))
        self.assertEqual(mod.REFUSALS, ("usage", "stdin_is_terminal", "stdin_empty", "stdin_timeout", "stdin_too_big",
                                        "encoding", "json_syntax", "duplicate_key", "depth", "string_too_long",
                                        "integer_form", "too_many_items", "input_shape", "table_too_big",
                                        "compute_timeout", "interrupted", "internal"))

    def test_every_refusal_cause_in_the_code_is_in_the_closed_list(self) -> None:
        used = set(re.findall(r'Refusal\("([a-z_]+)"\)|refuse\("([a-z_]+)"\)', SCRIPT.read_text(encoding="utf-8")))
        names = {a or b for a, b in used}
        self.assertTrue(names <= set(mod.REFUSALS), names - set(mod.REFUSALS))


class SourceScan(unittest.TestCase):
    def test_the_program_opens_nothing_and_sends_nothing(self) -> None:
        source = SCRIPT.read_text(encoding="utf-8")
        code = re.sub(r'""".*?"""', "", source, count=1, flags=re.DOTALL)  # the description at the top is not code
        for pattern in (r"\bopen\s*\(", r"io\.open", r"os\.open", r"pathlib", r"\bPath\b", r"subprocess", r"socket",
                        r"urllib", r"http", r"requests", r"write_text", r"write_bytes", r"__import__", r"\beval\s*\(",
                        r"\bexec\s*\(", r"\bpickle\b", r"tempfile", r"shutil", r"os\.(remove|rename|system|popen)",
                        r"environ", r"getenv"):
            with self.subTest(pattern=pattern):
                self.assertIsNone(re.search(pattern, code), pattern)

    def test_only_the_standard_library_is_imported(self) -> None:
        imported = set(re.findall(r"^(?:import|from) ([a-z_]+)", SCRIPT.read_text(encoding="utf-8"), flags=re.MULTILINE))
        self.assertTrue(imported <= {"sys", "hashlib", "json", "math", "os", "re", "threading", "time", "unicodedata",
                                     "__future__"}, imported)

    def test_no_edition_or_machine_wording(self) -> None:
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"[A-Za-z]:[\\/]{1,2}(Users|AI_)", source))
        self.assertTrue(source.startswith("#!/usr/bin/env python3"))
        self.assertTrue(math.isqrt(16) == 4)


# --------------------------------------------------------------------- the difference numbers are not reported in this version
def keys_of(node) -> set[str]:
    found: set[str] = set()
    if isinstance(node, dict):
        for key, value in node.items():
            found.add(key)
            found |= keys_of(value)
    elif isinstance(node, list):
        for value in node:
            found |= keys_of(value)
    return found


class NoDifferenceNumbers(unittest.TestCase):
    def test_no_distance_length_or_width_number_is_in_the_answer(self) -> None:
        drawing, model, pairs = wall_pair_input(3)
        drawing["doors"] = [door("d1", 1000, 0)]
        model["doors"] = [door("d1", 2000, 500, width=950)]
        code, report = run(drawing, model, align(drawing, model, pairs))
        self.assertEqual((code, report["state"]), (0, "compared"))
        self.assertFalse(keys_of(report) & {"offset_mm", "length_diff_mm", "width_diff_mm", "width_not_compared", "stats",
                                            "refs", "align_used", "stats_held"})
        self.assertEqual(report["compare"]["difference_numbers"], "not_reported_in_this_version")
        causes = {c["cause"]: c for c in report["unseen_causes"]}
        self.assertEqual(causes["difference_numbers_not_reported"]["count"], 1)
        self.assertIn("difference_numbers_not_reported_in_this_version", report["limits"])
        self.assertEqual(report["unconfirmed_total"], sum(c["count"] for c in report["unseen_causes"]))

    def test_the_reason_is_the_same_whether_or_not_anything_was_paired(self) -> None:
        for name, (drawing, model) in {"paired": (table(doors=[door("d1", 1000, 0)]), table(doors=[door("d1", 1000, 0)])),
                                       "none": (table(), table())}.items():
            with self.subTest(case=name):
                _code, report = run(drawing, model, align(drawing, model, moved([A, B, C], 0, 0)))
                self.assertEqual(report["compare"]["difference_numbers"], "not_reported_in_this_version")
                self.assertIn("difference_numbers_not_reported", {c["cause"] for c in report["unseen_causes"]})

    def test_alignment_points_take_no_refs_any_more(self) -> None:
        drawing, model, pairs = wall_pair_input(1)
        plan = align(drawing, model, pairs)
        plan["points"][0]["refs"] = {"drawing": "walls:w0", "model": "walls:m0"}
        code, report = run(drawing, model, plan)
        self.assertEqual((code, report["state"], report["align"]["reason"]), (1, "align_rejected", "align_shape"))

    def test_the_help_text_does_not_claim_digests_or_limits_in_every_answer(self) -> None:
        self.assertNotIn("in every answer", mod.__doc__)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(mod.main(["--help"]), 0)
        self.assertNotIn('"digests"', out.getvalue().split("exit 0 and 1")[0])
        code, refused = run_raw(b"")
        self.assertEqual(code, 2)
        self.assertFalse({"digests", "thresholds", "limits"} & set(refused))


# --------------------------------------------------------------------- what the sheet of unseen things says
class UnseenSheet(unittest.TestCase):
    def sheet(self, report):
        return [(i["id"], i["what"], i["reason"], i["how"]) for i in report["unseen_report"]["unseen_items"]]

    def test_pairs_without_unread_cells_mean_both_sides_measured(self) -> None:
        drawing, model, pairs = wall_pair_input(2)
        _code, report = run(drawing, model, align(drawing, model, pairs))
        self.assertEqual(self.sheet(report), [(1, "drawing", "measured_only", "measured_only"),
                                              (2, "other", "measured_only", "measured_only")])

    def test_an_unread_cell_on_the_model_side_only_marks_the_model_side(self) -> None:
        drawing, model, pairs = wall_pair_input(2)
        model["walls"][1]["segment_mm"] = U
        _code, report = run(drawing, model, align(drawing, model, pairs))
        self.assertEqual(self.sheet(report), [(1, "drawing", "measured_only", "measured_only"),
                                              (2, "other", "unknown_value", "not_checked")])

    def test_an_unread_cell_on_the_drawing_side_only_marks_the_drawing_side(self) -> None:
        drawing, model, pairs = wall_pair_input(2)
        drawing["walls"][1]["segment_mm"] = N
        _code, report = run(drawing, model, align(drawing, model, pairs))
        self.assertEqual(self.sheet(report), [(1, "drawing", "unknown_value", "not_checked"),
                                              (2, "other", "measured_only", "measured_only")])

    def test_a_cut_place_list_does_not_hide_the_side_that_was_cut_away(self) -> None:
        # more unread cells than places that are listed (MAX_SCOPE_LISTED): the sides come from the full counts
        limit = mod.MAX_SCOPE_LISTED

        def unread(count, offset=0):
            return [{**wall(f"u{i + offset}", 20000 + i * 100), "segment_mm": U} for i in range(count)]

        cases = {
            "drawing_only": (limit + 1, 0, [(1, "unknown_value"), (2, "measured_only")]),
            "model_only": (0, limit + 1, [(1, "measured_only"), (2, "unknown_value")]),
            "both_across_the_limit": (limit, 1, [(1, "unknown_value"), (2, "unknown_value")]),
            "both_across_the_limit_reversed": (1, limit, [(1, "unknown_value"), (2, "unknown_value")]),
            "each_below_the_limit": (3, 2, [(1, "unknown_value"), (2, "unknown_value")]),
        }
        for name, (drawn, built, expected) in cases.items():
            with self.subTest(case=name):
                drawing = table(walls=[wall("n1", 0)] + unread(drawn))
                model = table(walls=[wall("n1", 0)] + unread(built))
                code, report = run(drawing, model, align(drawing, model, moved([A, B, C], 0, 0)))
                self.assertEqual((code, report["state"]), (0, "compared"))
                unknown = {c["cause"]: c for c in report["unseen_causes"]}["cell_unknown"]
                self.assertEqual(unknown["count"], drawn + built)
                self.assertEqual(len(unknown["scope"]), min(limit, drawn + built))
                self.assertEqual(unknown["scope_truncated"], drawn + built > limit)
                self.assertEqual([(i["id"], i["reason"]) for i in report["unseen_report"]["unseen_items"]], expected)
                for item in report["unseen_report"]["unseen_items"]:
                    self.assertEqual(item["how"], "measured_only" if item["reason"] == "measured_only" else "not_checked")

    def test_no_pair_at_all_is_not_checked_on_both_sides(self) -> None:
        other_floor = [{"id": "1F", "level_mm": K(0)}, {"id": "2F", "level_mm": K(3000)}]
        cases = {"all_far_apart": (table(doors=[door("d1", 0, 0)]), table(doors=[door("d1", 9000, 0)])),
                 "all_on_another_floor": (table(floors=other_floor, doors=[door("d1", 0, 0, floor="2F")]),
                                          table(floors=other_floor, doors=[door("d1", 0, 0, floor="2F")])),
                 "nothing_in_the_tables": (table(), table())}
        for name, (drawing, model) in cases.items():
            with self.subTest(case=name):
                code, report = run(drawing, model, align(drawing, model, moved([A, B, C], 0, 0)))
                self.assertEqual((code, report["state"]), (0, "compared_empty"))
                self.assertEqual(self.sheet(report), [(1, "drawing", "unknown_value", "not_checked"),
                                                      (2, "other", "unknown_value", "not_checked")])
                self.assertGreaterEqual(report["unconfirmed_total"], 3)

    def test_states_without_numbers_do_not_read_as_zero_left(self) -> None:
        answers = [run(table(scale="unknown"), table(), {}), run(with_(tool="x"), table(), {}),
                   run(table(), table(), {"floor": "1F"})]
        for code, report in answers:
            with self.subTest(state=report["state"]):
                self.assertEqual(code, 1)
                self.assertIsNone(report["unconfirmed_total"])
                self.assertNotIn("0 remain", report["summary"])
                self.assertEqual(self.sheet(report), [(1, "drawing", "unknown_value", "not_checked"),
                                                      (2, "other", "unknown_value", "not_checked")])
                self.assertIs(report["independent_sources"], False)


# --------------------------------------------------------------------- the reader
class Reader(unittest.TestCase):
    def test_a_matching_escaped_pair_is_the_same_as_the_character_written_directly(self) -> None:
        def with_name(raw_name):
            base = json.dumps({"drawing": table(rooms=[GOOD_ROOM]), "model": table(), "plan_align": {}})
            return base.replace('"Hall"', raw_name).encode("utf-8")

        direct = run_raw(with_name('"\U0001F600"'))
        escaped = run_raw(with_name('"\\ud83d\\ude00"'))
        bmp_direct = run_raw(with_name('"\u00e9"'))
        bmp_escaped = run_raw(with_name('"\\u00e9"'))
        # the byte sizes of the two inputs differ by design; everything else must be the same
        for left, right in ((direct, escaped), (bmp_direct, bmp_escaped)):
            self.assertEqual(left[0], right[0])
            self.assertEqual(left[1]["state"], right[1]["state"])
            self.assertEqual(left[1].get("align"), right[1].get("align"))
            self.assertEqual(left[1]["digests"], right[1]["digests"])
        self.assertNotEqual(direct[1]["state"], "shape_invalid")
        for lone in ('"\\ud83d"', '"\\ude00"', '"\\ud83dx"', '"\\ude00\\ud83d"'):
            with self.subTest(lone=lone):
                self.assertEqual(run_raw(with_name(lone))[1]["cause"], "encoding")

    def test_the_standard_reader_is_called_once_and_only_with_every_strict_hook(self) -> None:
        source = SCRIPT.read_text(encoding="utf-8")
        calls = re.findall(r"json\.loads\((.*?)\)\n", source, flags=re.DOTALL)
        self.assertEqual(len(calls), 1)  # the reasons: whole numbers only, repeated keys refused, no NaN
        for hook in ("object_pairs_hook=", "parse_int=", "parse_float=", "parse_constant="):
            self.assertIn(hook, calls[0])

    def test_a_pipe_that_stays_open_after_the_limit_is_a_too_big_input_not_a_silent_one(self) -> None:
        class OpenPipe:
            """Gives the bytes at once, then waits for more (as an open pipe does)."""

            def __init__(self, size):
                self.first, self.release = size, threading.Event()

            def read1(self, size=-1):
                if self.first:
                    piece, self.first = b" " * min(size, self.first), self.first - min(size, self.first)
                    return piece
                self.release.wait(10)
                return b""

        old = mod.READ_SECONDS
        mod.READ_SECONDS = 8
        pipe = OpenPipe(mod.MAX_STDIN_BYTES + 1)
        out = io.StringIO()
        started = time.monotonic()
        try:
            with contextlib.redirect_stdout(out):
                code = mod.main([], pipe)
        finally:
            mod.READ_SECONDS = old
            pipe.release.set()
            mod._stalled = False
        self.assertEqual((code, json.loads(out.getvalue())["cause"]), (2, "stdin_too_big"))
        self.assertLess(time.monotonic() - started, 4)

    def test_the_end_of_the_input_seen_at_the_time_limit(self) -> None:
        # the end of the input is seen (the thread has finished) but the clock says it was late: that is a time out
        def read_with_clock(finished_at):
            ticks = iter([100.0, finished_at])  # the start, then the moment the end was seen

            def now():
                return next(ticks, finished_at)

            with unittest.mock.patch.object(mod.time, "monotonic", now):
                return mod.read_bytes(io.BytesIO(b"{}"))

        self.assertEqual(read_with_clock(100.0 + mod.READ_SECONDS), b"{}")  # exactly at the limit is still in time
        with self.assertRaises(mod.Refusal) as caught:
            read_with_clock(100.0 + mod.READ_SECONDS + 0.001)
        self.assertEqual(caught.exception.cause, "stdin_timeout")

    def test_a_real_open_pipe(self) -> None:
        env = {k: v for k, v in os.environ.items() if k not in ("GEMINI_API_KEY",)}
        process = subprocess.Popen([sys.executable, "-X", "utf8", str(SCRIPT)], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        try:
            process.stdin.write(b" " * (mod.MAX_STDIN_BYTES + 1))
            process.stdin.flush()  # the pipe stays open: no end of input is ever sent
            started = time.monotonic()
            process.wait(timeout=8)  # a silent-input timeout would take 10 seconds
            took = time.monotonic() - started
            answer = json.loads(process.stdout.read())
        finally:
            if process.poll() is None:
                process.kill()
            for handle in (process.stdin, process.stdout, process.stderr):
                with contextlib.suppress(OSError):
                    handle.close()
        self.assertEqual((process.returncode, answer["cause"]), (2, "stdin_too_big"))
        self.assertLess(took, 6)


class Deadline(unittest.TestCase):
    def parsed(self, drawing, model):
        raw = json.dumps({"drawing": drawing, "model": model, "plan_align": align(drawing, model, moved([A, B, C], 0, 0))})
        return mod.parse_input(raw.encode("utf-8"))

    def clock(self, late):
        calls = {"n": 0}

        def now():
            calls["n"] += 1
            return 100.0 if calls["n"] == 1 else 100.0 + mod.COMPUTE_SECONDS + late

        return now

    def test_the_last_check_is_after_the_last_piece_of_work(self) -> None:
        cases = {"empty": (table(), table()), "all_unknown": (table(doors=[{**door("d1", 0, 0), "position_mm": U}]), table()),
                 "no_candidates": (table(walls=[wall("w1", 0)]), table())}
        for name, (drawing, model) in cases.items():
            root, sizes = self.parsed(drawing, model)
            with self.subTest(case=name, late=0), unittest.mock.patch.object(mod.time, "monotonic", self.clock(0)):
                mod.compare(root, sizes)  # exactly at the end of the time: still fine
            with self.subTest(case=name, late=0.001):
                with unittest.mock.patch.object(mod.time, "monotonic", self.clock(0.001)), \
                        self.assertRaises(mod.Refusal) as caught:
                    mod.compare(root, sizes)
                self.assertEqual(caught.exception.cause, "compute_timeout")

    def test_only_the_very_last_check_is_late(self) -> None:
        # the clock jumps past the end only once the last piece of work (the judging) is over: the check after it must refuse
        cases = {"empty": (table(), table()), "walls": (table(walls=[wall("w1", 0)]), table())}
        for name, (drawing, model) in cases.items():
            root, sizes = self.parsed(drawing, model)
            clock = {"now": 100.0}
            real = mod.compare_aligned

            def judged(*args, clock=clock, real=real):
                result = real(*args)
                clock["now"] = 100.0 + mod.COMPUTE_SECONDS + 0.001
                return result

            with self.subTest(case=name), unittest.mock.patch.object(mod.time, "monotonic", lambda clock=clock: clock["now"]), \
                    unittest.mock.patch.object(mod, "compare_aligned", judged), self.assertRaises(mod.Refusal) as caught:
                mod.compare(root, sizes)
            self.assertEqual(caught.exception.cause, "compute_timeout")

    def test_stopped_and_shape_answers_are_also_bounded(self) -> None:
        for name, drawing in (("stopped", table(scale="unknown")), ("shape", with_(tool="x"))):
            root, sizes = self.parsed(table(), table())
            root["drawing"] = drawing
            with self.subTest(case=name), unittest.mock.patch.object(mod.time, "monotonic", self.clock(0.001)), \
                    self.assertRaises(mod.Refusal):
                mod.compare(root, sizes)

    def test_the_time_starts_at_the_first_step(self) -> None:
        root, sizes = self.parsed(table(), table())
        calls = []
        real = mod.time.monotonic

        def spy():
            calls.append(real())
            return calls[-1]

        with unittest.mock.patch.object(mod.time, "monotonic", spy):
            mod.compare(root, sizes)
        self.assertGreaterEqual(len(calls), 3)  # the start, and checks after the shape check and after the last work


if __name__ == "__main__":
    unittest.main()
