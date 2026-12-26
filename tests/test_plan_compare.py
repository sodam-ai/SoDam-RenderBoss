"""Tests of scripts/plan_compare.py (the same file runs in the Claude, Codex and Antigravity editions).

Only tables drawn in this file are used: nothing is read from a file, generated, sent or installed. The cases are tables
(input -> expected exit class and numbers) written by hand from the contract, not computed by the program under test.
The answer is also checked for what it must never contain: a verdict word, a typed text, a path.
"""

from __future__ import annotations

import contextlib
import decimal
import hashlib
import importlib.util
import io
import json
import math
import os
import random
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
import xml.parsers.expat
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


def align(drawing, model, pairs, floor="1F", refs=None):
    """The alignment input. refs: None (no point names its elements) or one entry per point (None, or its "refs" object)."""
    points = [{"drawing": list(a), "model": list(b)} for a, b in pairs]
    for point, ref in zip(points, refs or [], strict=False):
        if ref is not None:
            point["refs"] = ref
    return {"floor": floor, "drawing_digest": digest(drawing), "model_digest": digest(model), "points": points}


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
        self.assertEqual((mod.MAX_TABLE_BYTES, mod.MAX_ALIGN_BYTES, mod.OUTER_JSON_BYTES), (262144, 24576, 1024))
        code, report = run_raw(raw_input(pad(drawing, mod.MAX_TABLE_BYTES), model, align_text))
        self.assertEqual(code, 0)
        self.assertEqual(report["inputs"][0]["bytes"], 262144)
        self.refused(raw_input(pad(drawing, mod.MAX_TABLE_BYTES + 1), model, align_text), "table_too_big")
        self.refused(raw_input(drawing, pad(model, mod.MAX_TABLE_BYTES + 1), align_text), "table_too_big")
        padded_align = pad(align_text, mod.MAX_ALIGN_BYTES)
        self.assertEqual(run_raw(raw_input(drawing, model, padded_align))[1]["inputs"][2]["bytes"], 24576)
        self.refused(raw_input(drawing, model, pad(align_text, mod.MAX_ALIGN_BYTES + 1)), "table_too_big")

    def test_the_whole_input_limit_counts_the_wrapping_object(self) -> None:
        self.assertEqual(mod.MAX_STDIN_BYTES, 2 * 262144 + 24576 + 1024)
        self.assertEqual(mod.MAX_STDIN_BYTES, 549888)
        drawing = json.dumps(table(), separators=(",", ":"))
        model = json.dumps(table(), separators=(",", ":"))
        pad = lambda text, size: text[:-1] + " " * (size - len(text)) + "}"
        align_text = json.dumps(align(table(), table(), moved([A, B, C], 0, 0)), separators=(",", ":"))
        # every part exactly at its own limit: the wrapping object (35 bytes without any white space) must still fit
        parts = (pad(drawing, mod.MAX_TABLE_BYTES), pad(model, mod.MAX_TABLE_BYTES), pad(align_text, mod.MAX_ALIGN_BYTES))
        full = raw_input(*parts)
        self.assertEqual(len(full), 2 * 262144 + 24576 + 35)
        code, report = run_raw(full)
        self.assertEqual(code, 0)
        self.assertEqual([i["bytes"] for i in report["inputs"]], [262144, 262144, 24576])
        # white space between the parts of the wrapping object brings the whole to the limit exactly, and one more
        whole = raw_input(drawing, model, align_text)
        self.assertEqual(run_raw(whole + b" " * (mod.MAX_STDIN_BYTES - len(whole)))[0], 0)
        self.refused(whole + b" " * (mod.MAX_STDIN_BYTES + 1 - len(whole)), "stdin_too_big")
        lead = b" " * (mod.MAX_STDIN_BYTES - len(whole))
        self.assertEqual(run_raw(lead + whole)[0], 0)
        self.refused(b" " + lead + whole, "stdin_too_big")

    def test_a_table_of_the_largest_size_with_distinct_ids(self) -> None:
        # 1024 items with 1024 different ids (a repeated id is refused before the size is looked at); padded to the limit
        walls = [wall(f"w{i:04d}", i * 3000) for i in range(1024)]
        drawing = table(walls=walls)
        self.assertEqual(len({w["id"] for w in walls}), 1024)
        text = json.dumps(drawing, separators=(",", ":"))
        pad = lambda size: text[:-1] + " " * (size - len(text)) + "}"
        self.assertLess(len(text), mod.MAX_TABLE_BYTES)
        plan = json.dumps(align(drawing, drawing, moved([A, B, C], 0, 0)), separators=(",", ":"))
        code, report = run_raw(raw_input(pad(mod.MAX_TABLE_BYTES), text, plan))
        self.assertEqual((code, report["state"], report["inputs"][0]["bytes"]), (0, "compared", 262144))
        self.refused(raw_input(pad(mod.MAX_TABLE_BYTES + 1), text, plan), "table_too_big")

    def test_the_largest_alignment_input_with_references_fits(self) -> None:
        ident = "a" * 64
        point = {"drawing": [-10 ** 9, -10 ** 9], "model": [-10 ** 9, -10 ** 9],
                 "refs": {"category": "windows", "drawing": ident, "model": ident}}
        # 64 points, each with two 64-character ids and the largest coordinates; every spelling of it stays below the limit
        worst = {"floor": "1F", "drawing_digest": "0" * 64, "model_digest": "0" * 64, "points": [point] * 64}
        sizes = {name: len(json.dumps(worst, **kwargs).encode("ascii")) for name, kwargs in (
            ("compact", {"separators": (",", ":")}), ("spaced", {}), ("indented", {"indent": 1}))}
        self.assertEqual(sizes["compact"], 16447)
        self.assertEqual(sizes["spaced"], 17285)
        self.assertLessEqual(max(sizes.values()), mod.MAX_ALIGN_BYTES)
        for name, kwargs in (("compact", {"separators": (",", ":")}), ("spaced", {}), ("indented", {"indent": 1})):
            with self.subTest(spelling=name):
                data = json.dumps({"drawing": table(), "model": table(), "plan_align": worst}, **kwargs).encode("ascii")
                code, report = run_raw(data)
                self.assertEqual((code, report["state"], report["align"]["reason"]), (1, "align_rejected", "align_mismatch"))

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
    ("wrong_schema", with_(schema=3), [("FORMAT", "top")]),
    ("schema_two_without_coverage", with_(schema=2), [("COVERAGE", "top")]),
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

    def test_a_confirmed_unit_is_not_called_read_from_the_drawing(self) -> None:
        # "confirmed" can be a person saying "read this as mm" and the table does not tell: the note claims neither
        # who confirmed it nor what it rests on; the verdicts and exit codes stay
        for source, trust, state, exit_code in (("confirmed", "confirmed", "compared_empty", 0), ("header", "low", "compared_empty", 0),
                                                ("unknown", "none", "stopped_unknown", 1)):
            with self.subTest(units_source=source):
                drawing = table(units_source=source)
                model = table()
                code, report = run(drawing, model, align(drawing, model, moved([A, B, C], 0, 0)))
                self.assertEqual((code, report["state"]), (exit_code, state))
                facts = report["tables"]["drawing"]
                self.assertEqual((facts["units_source"], facts["units_trust"]), (source, trust))
                if source != "confirmed":
                    self.assertNotIn("units_note", facts)
                    continue
                for words in ("may be a declaration by the user", "the table alone does not show what it rests on",
                              "check one wall thickness or dimension against the drawing"):
                    self.assertIn(words, facts["units_note"])
                for claim in ("set or confirmed", "confirmed by", "from the drawing", "verified"):
                    self.assertNotIn(claim, facts["units_note"])
                self.assertTrue(facts["units_note"].isascii())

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

    def test_a_stretched_wall_is_still_a_pair(self) -> None:
        def stretch(drawing, model):
            model["walls"][2]["segment_mm"] = K([1000, 6500, 7100, 6500])

        drawing, model, pairs = wall_pair_input(3, stretch)
        _code, report = self.go(drawing, model, pairs)
        walls = walls_of(report)
        self.assertEqual(walls["pairs"], 3)
        self.assertEqual(set(walls), {"pairs", "pairs_on_alignment_points", "items"})  # counts only; numbers are in "stats"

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
        self.assertEqual(report["compare"]["categories"]["doors"]["pairs"], 1)  # the unknown width does not stop the pairing
        causes = {c["cause"]: c for c in report["unseen_causes"]}
        self.assertEqual(causes["width_not_compared"]["scope"], ["model.doors#1"])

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
                                                "max_stdin_bytes": 549888, "read_seconds": 10, "compute_seconds": 10})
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
                                           "FLOOR_LEVEL", "FLOOR_REF", "CELL_FORM", "CELL_VALUE", "TEXT_FORM", "OUTLINE_SIZE",
                                           "COVERAGE", "ROUNDED"))
        self.assertEqual(mod.ALIGN_REASONS, ("align_shape", "align_mismatch", "align_too_few", "align_duplicate",
                                             "align_points_too_close", "align_collinear", "align_scale_anomaly",
                                             "align_residual_too_large"))
        self.assertEqual(mod.CAUSES, ("cell_unknown", "cell_absent", "width_not_compared", "unmatched", "align_used",
                                      "other_floor", "rooms_not_compared", "stats_withheld", "wall_reference_unknown",
                                      "no_door_window_height_in_contract", "independent_sources_unconfirmed",
                                      "category_not_read", "category_partly_read", "other_side_not_read"))
        self.assertEqual(mod.STATS_WITHHELD, ("align_refs_missing", "align_refs_unverifiable"))
        self.assertEqual(mod.ALWAYS, ("wall_reference_unknown", "no_door_window_height_in_contract",
                                      "independent_sources_unconfirmed"))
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
        # The one address in the code is the fixed name of the SVG language in the picture: it is printed, never fetched.
        name_of_svg = 'SVG_NAMESPACE = "http://www.w3.org/2000/svg"\n'
        self.assertEqual(code.count(name_of_svg), 1)
        code = code.replace(name_of_svg, "")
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


# --------------------------------------------------------------------- the difference numbers of the pairs
def window(ident, x, y, width=1200, floor="1F"):
    return {"id": ident, "floor": floor, "position_mm": K([x, y]), "width_mm": K(width), "wall_direction": K("x"),
            "outward_deg": K(0)}


def seg_wall(ident, segment, floor="1F"):
    return {"id": ident, "floor": floor, "segment_mm": K(list(segment)), "thickness_mm": K(200)}


FULL = object()


def with_anchors(drawing_over=None, model_over=None, shift=(0, 0), refs=FULL, mutate=None):
    """Two tables whose alignment stands on three doors (a1..a3 / b1..b3 at the points A, B, C) that the points name.
    Everything else in the over-lists is the sample. Returns (drawing, model, plan)."""
    d_over, m_over = dict(drawing_over or {}), dict(model_over or {})
    drawing = table(**{**d_over, "doors": [door(f"a{n}", *p) for n, p in enumerate((A, B, C), 1)] + d_over.get("doors", [])})
    model = table(**{**m_over, "doors": [door(f"b{n}", p[0] + shift[0], p[1] + shift[1]) for n, p in enumerate((A, B, C), 1)]
                     + m_over.get("doors", [])})
    if mutate:
        mutate(drawing, model)
    named = [{"category": "doors", "drawing": f"a{n}", "model": f"b{n}"} for n in (1, 2, 3)] if refs is FULL else refs
    return drawing, model, align(drawing, model, moved([A, B, C], *shift), refs=named)


def numbers(summary):
    return (summary["n"], summary["median"], summary["max"])


WALL_CASES = [
    # name, drawing segment, model segment, expected offset, expected length (all worked out by hand, mm, rounded up)
    ("half_a_mm_rounds_up_to_25", (0, 20000, 4000, 20000), (0, 20000, 4050, 20000), 25, 50),
    ("one_mm_is_one", (0, 30000, 4000, 30000), (0, 30000, 4001, 30000), 1, 1),
    ("diagonal_two_and_a_half_rounds_up", (0, 40000, 3000, 44000), (0, 40000, 3003, 44004), 3, 5),
    ("four_and_eight", (0, 50000, 4000, 50000), (0, 50000, 4008, 50000), 4, 8),
]


class DifferenceNumbers(unittest.TestCase):
    def go(self, drawing, model, plan):
        return run(drawing, model, plan)

    def wall_input(self, cases):
        drawing, model, plan = with_anchors(
            {"walls": [seg_wall(f"w{n}", d) for n, (_, d, _, _, _) in enumerate(cases, 1)]},
            {"walls": [seg_wall(f"m{n}", m) for n, (_, _, m, _, _) in enumerate(cases, 1)]})
        return drawing, model, plan

    def test_each_wall_case_alone(self) -> None:
        for case in WALL_CASES:
            with self.subTest(case=case[0]):
                code, report = self.go(*self.wall_input([case]))
                self.assertEqual((code, report["state"]), (0, "compared"))
                walls = report["compare"]["stats"]["walls"]
                self.assertEqual((numbers(walls["offset"]), numbers(walls["length"])),
                                 ((1, case[3], case[3]), (1, case[4], case[4])))

    def test_the_median_of_an_even_count_is_rounded_away_from_zero(self) -> None:
        _code, report = self.go(*self.wall_input(WALL_CASES))
        walls = report["compare"]["stats"]["walls"]
        self.assertEqual(report["compare"]["categories"]["walls"]["pairs"], 4)
        self.assertEqual(numbers(walls["offset"]), (4, 4, 25))  # 1 3 4 25: the middle two are 3 and 4, 3.5 rounds to 4
        self.assertEqual(numbers(walls["length"]), (4, 7, 50))  # 1 5 8 50: 6.5 rounds to 7
        self.assertEqual(numbers(walls["endpoint"]), (4, 7, 50))  # 1 5 8 50, here the same as the lengths
        self.assertEqual(set(walls), {"offset", "length", "endpoint"})

    def test_the_odd_median_is_the_middle_value(self) -> None:
        _code, report = self.go(*self.wall_input(WALL_CASES[:3]))
        walls = report["compare"]["stats"]["walls"]
        self.assertEqual((numbers(walls["offset"]), numbers(walls["length"])), ((3, 3, 25), (3, 5, 50)))
        self.assertEqual(numbers(walls["endpoint"]), (3, 5, 50))

    def test_the_radius_is_in_whole_mm_on_the_doubled_places(self) -> None:
        # the middles are 1000 mm apart (the doubled places 2000): a pair with offset 1000; 1000.5 mm (2001): no pair
        for gap_text, model_segment, pairs in (("2000", (1000, 20000, 5000, 20000), 1), ("2001", (1000, 20000, 5001, 20000), 0)):
            with self.subTest(doubled_gap=gap_text):
                drawing, model, plan = with_anchors({"walls": [seg_wall("w1", (0, 20000, 4000, 20000))]},
                                                    {"walls": [seg_wall("m1", model_segment)]})
                _code, report = self.go(drawing, model, plan)
                self.assertEqual(report["compare"]["categories"]["walls"]["pairs"], pairs)
                if pairs:
                    self.assertEqual(numbers(report["compare"]["stats"]["walls"]["offset"]), (1, 1000, 1000))
                    self.assertEqual(numbers(report["compare"]["stats"]["walls"]["length"]), (1, 0, 0))
                else:
                    self.assertEqual(numbers(report["compare"]["stats"]["walls"]["offset"]), (0, None, None))

    def test_doors_and_windows_have_offset_and_width_and_no_length(self) -> None:
        drawing, model, plan = with_anchors(
            {"doors": [door("d1", 1000, 20000, width=900)], "windows": [window("v1", 3000, 20000, width=1200)]},
            {"doors": [door("e1", 1000, 20030, width=950)], "windows": [window("x1", 3024, 20032, width=1100)]})
        _code, report = self.go(drawing, model, plan)
        stats = report["compare"]["stats"]
        self.assertEqual(set(stats), {"walls", "doors", "windows"})
        self.assertEqual(set(stats["doors"]), {"offset", "width"})
        self.assertEqual((numbers(stats["doors"]["offset"]), numbers(stats["doors"]["width"])), ((1, 30, 30), (1, 50, 50)))
        # the move (24, 32) is 40 mm; the width is a plain difference, never negative
        self.assertEqual((numbers(stats["windows"]["offset"]), numbers(stats["windows"]["width"])), ((1, 40, 40), (1, 100, 100)))
        self.assertEqual(numbers(stats["walls"]["offset"]), (0, None, None))

    def test_a_width_nobody_read_leaves_the_width_sample_and_marks_its_side(self) -> None:
        for name, cell, side, expected_scope in (("unknown_on_model", U, "model", "model.doors#4"),
                                                 ("absent_on_drawing", N, "drawing", "drawing.doors#4")):
            with self.subTest(case=name):
                drawing, model, plan = with_anchors({"doors": [door("d1", 1000, 20000)]}, {"doors": [door("e1", 1000, 20010)]},
                                                    mutate=lambda d, m, side=side, cell=cell: (d if side == "drawing" else m)["doors"][3]
                                                    .__setitem__("width_mm", cell))
                _code, report = self.go(drawing, model, plan)
                doors = report["compare"]["stats"]["doors"]
                self.assertEqual((numbers(doors["offset"]), numbers(doors["width"])), ((1, 10, 10), (0, None, None)))
                causes = {c["cause"]: c for c in report["unseen_causes"]}
                self.assertEqual(causes["width_not_compared"]["scope"], [expected_scope])
                sheet = {i["id"]: i["reason"] for i in report["unseen_report"]["unseen_items"]}
                self.assertEqual(sheet, {1: "unknown_value" if side == "drawing" else "measured_only",
                                         2: "unknown_value" if side == "model" else "measured_only"})

    def test_the_side_of_an_unread_width_comes_from_the_full_list_not_the_cut_one(self) -> None:
        # 51 unread widths on the drawing and 1 on the model in ONE input: the listed places are cut at 50 (all drawing),
        # and the model side must still be called unread
        limit = mod.MAX_SCOPE_LISTED
        drawing_doors = [{**door(f"d{n}", 30000 + n * 3000, 60000), "width_mm": U} for n in range(limit + 1)]
        model_doors = [{**door("e1", 900000, 60000), "width_mm": U}]
        drawing, model, plan = with_anchors({"doors": drawing_doors}, {"doors": model_doors})
        code, report = self.go(drawing, model, plan)
        self.assertEqual((code, report["state"]), (0, "compared"))
        cause = {c["cause"]: c for c in report["unseen_causes"]}["width_not_compared"]
        self.assertEqual((cause["count"], len(cause["scope"]), cause["scope_truncated"]), (limit + 2, limit, True))
        self.assertTrue(all(scope.startswith("drawing.") for scope in cause["scope"]))
        self.assertEqual([(i["id"], i["reason"], i["how"]) for i in report["unseen_report"]["unseen_items"]],
                         [(1, "unknown_value", "not_checked"), (2, "unknown_value", "not_checked")])
        # and the same with the roles turned round
        drawing, model, plan = with_anchors({"doors": model_doors}, {"doors": drawing_doors})
        report = self.go(drawing, model, plan)[1]
        self.assertEqual([i["reason"] for i in report["unseen_report"]["unseen_items"]], ["unknown_value", "unknown_value"])

    def test_extreme_coordinates_give_the_same_whole_numbers_twice(self) -> None:
        big = 10 ** 9
        spots = [(-big, -big), (big, -big), (-big, big)]
        drawing = table(doors=[door(f"a{n}", *p) for n, p in enumerate(spots, 1)],
                        walls=[seg_wall("w1", (-big, 0, big, 0))])
        model = table(doors=[door(f"b{n}", *p) for n, p in enumerate(spots, 1)], walls=[seg_wall("m1", (-big, 0, big - 3, 0))])
        refs = [{"category": "doors", "drawing": f"a{n}", "model": f"b{n}"} for n in (1, 2, 3)]
        plan = align(drawing, model, [(p, p) for p in spots], refs=refs)
        first, second = self.go(drawing, model, plan), self.go(drawing, model, plan)
        self.assertEqual(first, second)
        walls = first[1]["compare"]["stats"]["walls"]
        # the middles are 1.5 mm apart (rounded up to 2) and the lengths differ by 3
        self.assertEqual((numbers(walls["offset"]), numbers(walls["length"])), ((1, 2, 2), (1, 3, 3)))

    def test_the_pairs_are_nearest_neighbours_and_the_answer_says_so(self) -> None:
        # the real counterpart (e1) is farther than 1000 mm: the other model door (e2) is paired instead, with a small number
        drawing, model, plan = with_anchors({"doors": [door("d1", 1000, 20000)]},
                                            {"doors": [door("e1", 1000, 22000), door("e2", 1000, 20900)]})
        _code, report = self.go(drawing, model, plan)
        doors = report["compare"]["categories"]["doors"]
        self.assertEqual((numbers(report["compare"]["stats"]["doors"]["offset"]), doors["items"]["model"]["unmatched"]),
                         ((1, 900, 900), 1))
        note = report["compare"]["pairing_note"]
        self.assertEqual(note, "pairs are nearest neighbours within 1000 mm, not known counterparts; a wrong neighbour can be "
                               "paired and a real counterpart farther away can stay unmatched; the angle between the two walls "
                               "of a pair is not reported, so a turned wall can look close")
        for wording in ("guarantee", "always", "never matched", "ensure", "certain"):
            self.assertNotIn(wording, json.dumps(report).lower())
        self.assertIn("pairs_are_nearest_neighbours_not_known_counterparts", report["limits"])
        self.assertNotIn("difference_numbers_not_reported_in_this_version", report["limits"])

    def test_no_tolerance_or_verdict_is_in_the_numbers(self) -> None:
        drawing, model, plan = self.wall_input(WALL_CASES)
        code, report = self.go(drawing, model, plan)
        self.assertEqual(consume(report, code), "numbers")
        keys = keys_of(report["compare"]["stats"])
        self.assertEqual(keys, {"walls", "doors", "windows", "offset", "length", "endpoint", "width", "n", "median", "max"})
        self.assertFalse(words_of(report) & FORBIDDEN_WORDS)
        self.assertNotIn("difference_numbers", report["compare"])

    def test_the_numbers_never_use_the_alignment_points(self) -> None:
        _code, report = self.go(*with_anchors())
        doors = report["compare"]["categories"]["doors"]
        self.assertEqual((doors["pairs"], doors["pairs_on_alignment_points"]), (3, 3))
        self.assertEqual(numbers(report["compare"]["stats"]["doors"]["offset"]), (0, None, None))  # nothing left, not "0 mm"
        self.assertEqual(numbers(report["compare"]["stats"]["doors"]["width"]), (0, None, None))
        cause = {c["cause"]: c for c in report["unseen_causes"]}["align_used"]
        self.assertEqual(cause["scope"], ["drawing.doors#1", "model.doors#1", "drawing.doors#2", "model.doors#2",
                                          "drawing.doors#3", "model.doors#3"])
        self.assertEqual(cause["count"], 6)
        self.assertIsNone(report["compare"]["stats_withheld"])
        self.assertNotIn("stats_withheld", {c["cause"] for c in report["unseen_causes"]})
        self.assertEqual(report["unconfirmed_total"], sum(c["count"] for c in report["unseen_causes"]))


class EndDistance(unittest.TestCase):
    """compare.stats.walls.endpoint: the smaller of the farther end gaps of both end matchings."""

    def stats(self, drawn, built, shift=(137, -59)):
        dx, dy = shift
        drawing, model, plan = with_anchors(
            {"walls": [seg_wall(f"w{n}", d) for n, d in enumerate(drawn, 1)]},
            {"walls": [seg_wall(f"m{n}", (m[0] + dx, m[1] + dy, m[2] + dx, m[3] + dy)) for n, m in enumerate(built, 1)]},
            shift=shift)
        _code, report = run(drawing, model, plan)
        return report["compare"]["stats"]["walls"]

    def one(self, drawn, built):
        walls = self.stats([drawn], [built])
        return tuple(numbers(walls[key]) for key in ("offset", "length", "endpoint"))

    def test_a_turned_wall_with_the_same_middle_and_length_shows_in_the_end_distance(self) -> None:
        # half of the model wall, about 3000 long, at 0, 1, 5, about 37, 30 and 45 degrees; the middles are one point
        for half, length, end in (((3000, 0), 0, 0), ((3000, 52), 1, 52), ((2989, 261), 1, 262), ((2400, 1800), 0, 1898),
                                  ((2598, 1500), 1, 1553), ((2121, 2121), 1, 2296)):
            with self.subTest(half=half):
                x, y = half
                self.assertEqual(self.one((0, 20000, 6000, 20000), (3000 - x, 20000 - y, 3000 + x, 20000 + y)),
                                 ((1, 0, 0), (1, length, length), (1, end, end)))

    def test_the_end_a_wall_is_written_from_does_not_matter(self) -> None:
        drawn, built = (0, 20000, 6000, 20000), (400, 18200, 5600, 21800)
        flip = lambda s: s[2:] + s[:2]
        found = {self.one(d, m) for d in (drawn, flip(drawn)) for m in (built, flip(built))}
        self.assertEqual(found, {((1, 0, 0), (1, 325, 325), (1, 1844, 1844))})  # ends 400 and 1800 apart each way

    def test_it_is_a_whole_number_rounded_up_once_without_floating_point(self) -> None:
        far = 10 ** 8  # the square of the gap is 10**16 + 1: a float root would say exactly far
        self.assertEqual(self.one((0, 20000, 2 * far, 20000), (-far, 19999, 3 * far, 20001))[2], (1, far + 1, far + 1))

    def test_it_matches_its_definition_and_is_never_below_the_offset(self) -> None:
        def up(square):
            return math.isqrt(square - 1) + 1 if square else 0

        def defined(a, b):
            gap = lambda i, j: (a[i] - b[j]) ** 2 + (a[i + 1] - b[j + 1]) ** 2
            return up(min(max(gap(0, 0), gap(2, 2)), max(gap(0, 2), gap(2, 0))))

        chance, seen = random.Random(7001), 0
        for trial in range(300):
            x, y, turn = chance.randrange(-9000, 9000), chance.randrange(20000, 30000), chance.uniform(0, 7)
            size = chance.randrange(1, 9000)
            drawn = (x, y, x + round(size * math.cos(turn)), y + round(size * math.sin(turn)))
            built = tuple(value + chance.randrange(-400, 401) for value in drawn)
            built = built[2:] + built[:2] if trial % 2 else built
            walls = self.stats([drawn], [built])
            if walls["endpoint"]["n"]:
                seen += 1
                self.assertEqual(walls["endpoint"]["max"], defined(drawn, built), (drawn, built))
                self.assertGreaterEqual(walls["endpoint"]["max"], walls["offset"]["max"], (drawn, built))
        self.assertGreater(seen, 200)

    def test_the_samples_are_those_of_the_offset_and_only_walls_have_it(self) -> None:
        walls = self.stats([(0, 0, 4000, 0), (0, 20000, 4000, 20000)], [(0, 0, 4040, 0), (0, 20000, 4030, 20000)])
        self.assertEqual((walls["offset"]["n"], numbers(walls["endpoint"])), (1, (1, 30, 30)))  # one wall is on a point
        drawing, model, plan = with_anchors({"windows": [window("n1", 2000, 9000)]}, {"windows": [window("n1", 2000, 9000)]})
        found = run(drawing, model, plan)[1]["compare"]["stats"]
        self.assertEqual({name: set(found[name]) for name in found},
                         {"walls": {"offset", "length", "endpoint"}, "doors": {"offset", "width"},
                          "windows": {"offset", "width"}})
        self.assertEqual(numbers(found["walls"]["endpoint"]), (0, None, None))


def refs_for(count=3):
    return [{"category": "doors", "drawing": f"a{n}", "model": f"b{n}"} for n in range(1, count + 1)]


class AlignmentReferences(unittest.TestCase):
    """What the alignment points name: the elements the alignment stands on, which are not samples."""

    def stats_state(self, report):
        return report["compare"]["stats"] is None, (report["compare"]["stats_withheld"] or {}).get("reason")

    def sample(self):
        return {"doors": [door("d1", 1000, 20000)]}, {"doors": [door("e1", 1000, 20010)]}

    def test_the_pairs_are_the_same_with_and_without_references(self) -> None:
        with_refs = run(*with_anchors(*self.sample()))[1]
        without = run(*with_anchors(*self.sample(), refs=None))[1]
        self.assertEqual(with_refs["compare"]["categories"], without["compare"]["categories"])  # the pairing is made first
        self.assertEqual(with_refs["compare"]["pairs_total"], without["compare"]["pairs_total"])
        self.assertEqual(self.stats_state(with_refs), (False, None))
        self.assertEqual(numbers(with_refs["compare"]["stats"]["doors"]["offset"]), (1, 10, 10))

    def test_missing_references_withhold_the_numbers_and_say_why(self) -> None:
        d_over, m_over = self.sample()
        full = refs_for()
        cases = {
            "none_at_all": None,
            "empty_list": [],
            "one_point_has_none": [full[0], full[1], None],
            "empty_refs_object": [full[0], full[1], {}],
            "one_sided_drawing_only": [full[0], full[1], {"category": "doors", "drawing": "a3"}],
            "one_sided_model_only": [full[0], full[1], {"category": "doors", "model": "b3"}],
            "no_category": [full[0], full[1], {"drawing": "a3", "model": "b3"}],
        }
        for name, refs in cases.items():
            with self.subTest(case=name):
                drawing, model, plan = with_anchors(d_over, m_over, refs=refs)
                code, report = run(drawing, model, plan)
                self.assertEqual((code, report["state"]), (0, "compared"))
                self.assertEqual(self.stats_state(report), (True, "align_refs_missing"))
                # the counts stay: the withheld part is only the numbers
                self.assertEqual(report["compare"]["categories"]["doors"]["pairs"], 4)
                withheld = {c["cause"]: c for c in report["unseen_causes"]}["stats_withheld"]
                self.assertEqual((withheld["count"], withheld["scope"]), (1, []))
                self.assertEqual(report["unconfirmed_total"], sum(c["count"] for c in report["unseen_causes"]))
                # the elements on the points are still taken out of the pairs that are counted as "on alignment points"
                self.assertEqual(report["compare"]["categories"]["doors"]["pairs_on_alignment_points"], 3)

    def test_a_withheld_answer_does_not_mark_a_side_unread(self) -> None:
        _code, report = run(*with_anchors(*self.sample(), refs=None))
        self.assertEqual([(i["id"], i["reason"]) for i in report["unseen_report"]["unseen_items"]],
                         [(1, "measured_only"), (2, "measured_only")])

    def test_a_reference_that_is_given_in_a_wrong_form_is_a_shape_problem(self) -> None:
        full = refs_for()
        cases = {
            "not_an_object": "a1", "list": ["a1", "b1"], "extra_name": {**full[0], "more": 1},
            "category_rooms": {**full[0], "category": "rooms"}, "category_floors": {**full[0], "category": "floors"},
            "category_number": {**full[0], "category": 1}, "id_upper": {**full[0], "drawing": "A1"},
            "id_number": {**full[0], "model": 5}, "id_blank": {**full[0], "model": ""},
            "id_slash": {**full[0], "drawing": "a/1"},
            "id_alone_bad_without_the_other": {"category": "doors", "drawing": "A1"},
            "null": None,
        }
        for name, refs in cases.items():
            with self.subTest(case=name):
                drawing, model, plan = with_anchors(refs=[refs, full[1], full[2]])
                plan["points"][0]["refs"] = refs  # None stays a value that is given
                code, report = run(drawing, model, plan)
                self.assertEqual((code, report["state"], report["align"]["reason"]), (1, "align_rejected", "align_shape"))

    def test_an_id_of_65_characters_is_refused_by_the_reader_before_anything_else(self) -> None:
        drawing, model, plan = with_anchors()
        plan["points"][0]["refs"] = {**refs_for()[0], "drawing": "a" * 65}
        code, report = run(drawing, model, plan)
        self.assertEqual((code, report["cause"]), (2, "string_too_long"))
        plan["points"][0]["refs"] = {**refs_for()[0], "drawing": "a" * 64}  # 64 is the longest id: a form that is fine
        self.assertEqual(run(drawing, model, plan)[1]["align"]["reason"], "align_mismatch")  # but there is no such element

    def test_a_reference_that_is_wrong_in_value_is_a_mismatch(self) -> None:
        full = refs_for()
        cases = {
            "no_such_id_on_drawing": [{**full[0], "drawing": "zz"}, full[1], full[2]],
            "no_such_id_on_model": [{**full[0], "model": "zz"}, full[1], full[2]],
            "id_of_another_category": [{**full[0], "category": "windows"}, full[1], full[2]],
            "another_element_of_the_category": [{**full[0], "drawing": "a2"}, full[1], full[2]],
            "same_element_twice_on_drawing": [full[0], {**full[1], "drawing": "a1"}, full[2]],
            "same_element_twice_on_model": [full[0], {**full[1], "model": "b1"}, full[2]],
        }
        for name, refs in cases.items():
            with self.subTest(case=name):
                code, report = run(*with_anchors(refs=refs))
                self.assertEqual((code, report["state"], report["align"]["reason"]), (1, "align_rejected", "align_mismatch"))

    def test_a_reference_that_is_given_on_one_side_only_is_checked_and_the_other_side_is_withheld(self) -> None:
        d_over, m_over = self.sample()
        floors = [{"id": "1F", "level_mm": K(0)}, {"id": "2F", "level_mm": K(3000)}]

        def other_floor(side):
            def change(drawing, model):
                (drawing if side == "drawing" else model)["doors"][2]["floor"] = "2F"
            return change

        def off_the_point(side):
            def change(drawing, model):
                (drawing if side == "drawing" else model)["doors"][2]["position_mm"] = K([1, 1])
            return change

        for side in ("drawing", "model"):
            prefix = "a" if side == "drawing" else "b"
            named = {"category": "doors", side: f"{prefix}3"}
            full = refs_for()
            with self.subTest(case=f"valid_{side}_only"):
                code, report = run(*with_anchors(d_over, m_over, refs=[full[0], full[1], named]))
                self.assertEqual((code, report["state"]), (0, "compared"))
                self.assertEqual(self.stats_state(report), (True, "align_refs_missing"))
            wrong = {
                "no_such_id": ({**named, side: "zz"}, None, {}),
                "named_twice": ({**named, side: f"{prefix}1"}, None, {}),
                "another_floor": (named, other_floor(side), {"floors": floors}),
                "not_on_the_point": (named, off_the_point(side), {}),
            }
            for name, (refs, mutate, extra) in wrong.items():
                with self.subTest(case=f"{name}_{side}_only"):
                    code, report = run(*with_anchors({**d_over, **extra}, {**m_over, **extra},
                                                     refs=[full[0], full[1], refs], mutate=mutate))
                    self.assertEqual((code, report["state"], report["align"]["reason"]),
                                     (1, "align_rejected", "align_mismatch"))

    def test_the_largest_valid_references_are_accepted_and_keep_the_numbers(self) -> None:
        spots = [(n * 2500, (n % 3) * 2500) for n in range(mod.MAX_ALIGN_POINTS)]
        names = {side: [f"{side[0]}{n:02d}".ljust(64, "x") for n in range(len(spots))] for side in ("drawing", "model")}
        drawing = table(doors=[door(i, *s) for i, s in zip(names["drawing"], spots, strict=True)])
        model = table(doors=[door(i, *s) for i, s in zip(names["model"], spots, strict=True)])
        refs = [{"category": "doors", "drawing": d, "model": m} for d, m in zip(names["drawing"], names["model"], strict=True)]
        plan = align(drawing, model, [(s, s) for s in spots], refs=refs)
        self.assertEqual(len(plan["points"]), mod.MAX_ALIGN_POINTS)
        self.assertLessEqual(len(json.dumps(plan).encode("ascii")), mod.MAX_ALIGN_BYTES)
        code, report = run(drawing, model, plan)
        self.assertEqual((code, report["state"]), (0, "compared"))
        self.assertEqual(self.stats_state(report), (False, None))
        self.assertEqual(report["compare"]["categories"]["doors"]["pairs_on_alignment_points"], mod.MAX_ALIGN_POINTS)

    def test_a_reference_on_another_floor_is_a_mismatch(self) -> None:
        floors = [{"id": "1F", "level_mm": K(0)}, {"id": "2F", "level_mm": K(3000)}]

        def other_floor(drawing, model):
            drawing["doors"][0]["floor"] = "2F"

        drawing, model, plan = with_anchors({"floors": floors}, {"floors": floors}, mutate=other_floor)
        code, report = run(drawing, model, plan)
        self.assertEqual((code, report["align"]["reason"]), (1, "align_mismatch"))

    def test_a_reference_must_sit_exactly_on_the_point(self) -> None:
        def move(drawing, model):
            model["doors"][0]["position_mm"] = K([1, 0])  # 1 mm from the place of the point

        code, report = run(*with_anchors(mutate=move))
        self.assertEqual((code, report["align"]["reason"]), (1, "align_mismatch"))

    def test_both_ends_of_a_wall_can_be_the_place_of_a_point(self) -> None:
        walls = [seg_wall("w1", (0, 0, 6000, 0)), seg_wall("w2", (0, 0, 0, 4000)), seg_wall("w3", (0, 4000, 6000, 4000))]
        copy = [seg_wall(w["id"].replace("w", "m"), w["segment_mm"]["value"]) for w in walls]
        drawing, model = table(walls=walls), table(walls=copy)
        refs = [{"category": "walls", "drawing": "w2", "model": "m2"}, {"category": "walls", "drawing": "w1", "model": "m1"},
                {"category": "walls", "drawing": "w3", "model": "m3"}]
        code, report = run(drawing, model, align(drawing, model, moved([A, B, C], 0, 0), refs=refs))
        self.assertEqual((code, report["state"]), (0, "compared"))
        self.assertIsNotNone(report["compare"]["stats"])
        refs[1] = {"category": "walls", "drawing": "w1", "model": "m3"}  # model m3 is not on the model point (6000, 0)
        code, report = run(drawing, model, align(drawing, model, moved([A, B, C], 0, 0), refs=refs))
        self.assertEqual(report["align"]["reason"], "align_mismatch")
        # one wall has both ends on points (0, 0) and (6000, 0): naming it for both points is still naming it twice
        twice = [{"category": "walls", "drawing": "w1", "model": "m2"}, {"category": "walls", "drawing": "w1", "model": "m1"},
                 {"category": "walls", "drawing": "w3", "model": "m3"}]
        code, report = run(drawing, model, align(drawing, model, moved([A, B, C], 0, 0), refs=twice))
        self.assertEqual(report["align"]["reason"], "align_mismatch")

    def test_an_element_that_shares_the_place_of_a_point_is_taken_out_too(self) -> None:
        # w4 is not named by any point but has an end on the corner A: the alignment stands on it as well
        names = ("w1", (0, 0, 6000, 0)), ("w2", (0, 0, 0, 4000)), ("w3", (0, 4000, 6000, 4000)), ("w4", (0, 0, 0, -3000)), \
            ("w5", (0, 20000, 4000, 20000))
        drawing = table(walls=[seg_wall(n, s) for n, s in names])
        model = table(walls=[seg_wall(n.replace("w", "m"), s if n != "w5" else (0, 20000, 4010, 20000)) for n, s in names])
        refs = [{"category": "walls", "drawing": "w2", "model": "m2"}, {"category": "walls", "drawing": "w1", "model": "m1"},
                {"category": "walls", "drawing": "w3", "model": "m3"}]
        _code, report = run(drawing, model, align(drawing, model, moved([A, B, C], 0, 0), refs=refs))
        walls = report["compare"]["categories"]["walls"]
        self.assertEqual((walls["pairs"], walls["pairs_on_alignment_points"]), (5, 4))
        self.assertEqual(numbers(report["compare"]["stats"]["walls"]["offset"]), (1, 5, 5))
        self.assertEqual(numbers(report["compare"]["stats"]["walls"]["length"]), (1, 10, 10))
        cause = {c["cause"]: c for c in report["unseen_causes"]}["align_used"]
        self.assertEqual(cause["count"], 8)
        self.assertEqual(cause["scope"], [f"{side}.walls#{n}" for n in (1, 2, 3, 4) for side in ("drawing", "model")])

    def test_two_elements_on_the_same_place_are_both_out(self) -> None:
        # the model door b1 is paired with the first drawing door on the place, the one that is named stays alone
        def second(drawing, model):
            drawing["doors"].insert(0, door("x0", 0, 0))

        drawing, model, plan = with_anchors(mutate=second)
        for number, name in enumerate(("a1", "a2", "a3"), 1):
            plan["points"][number - 1]["refs"]["drawing"] = name
        _code, report = run(drawing, model, plan)
        doors = report["compare"]["categories"]["doors"]
        self.assertEqual((doors["pairs"], doors["pairs_on_alignment_points"], doors["items"]["drawing"]["unmatched"]), (3, 3, 1))
        scope = {c["cause"]: c for c in report["unseen_causes"]}["align_used"]["scope"]
        self.assertEqual(scope[:2], ["drawing.doors#1", "model.doors#1"])

    def test_references_that_are_not_each_others_pair_take_out_both_pairs(self) -> None:
        # the point A is 15 mm off on the model side (the shift becomes 5): a1 pairs with a model door that is closer
        # (m9) than the model door the point names (b1), which stays alone; both are on the alignment
        def noise(drawing, model):
            model["doors"][0]["position_mm"] = K([15, 0])
            model["doors"].append(door("m9", 5, 0))

        drawing = None
        d_over = {"doors": [door("d1", 1000, 20000)]}
        m_over = {"doors": [door("e1", 1005, 20000)]}
        drawing, model, _plan = with_anchors(d_over, m_over, mutate=noise)
        plan = align(drawing, model, [(A, (15, 0)), (B, B), (C, C)], refs=refs_for())
        code, report = run(drawing, model, plan)
        self.assertEqual((code, report["state"], report["align"]["numbers"]["shift_mm"]), (0, "compared", [5, 0]))
        doors = report["compare"]["categories"]["doors"]
        self.assertEqual((doors["pairs"], doors["pairs_on_alignment_points"]), (4, 3))
        self.assertEqual(doors["items"]["model"]["unmatched"], 1)  # b1: named by the point, paired with nobody
        causes = {c["cause"]: c for c in report["unseen_causes"]}
        self.assertEqual(causes["unmatched"]["scope"], ["model.doors#1"])
        self.assertEqual(causes["align_used"]["scope"], ["drawing.doors#1", "model.doors#5", "drawing.doors#2", "model.doors#2",
                                                         "drawing.doors#3", "model.doors#3"])
        self.assertEqual(numbers(report["compare"]["stats"]["doors"]["offset"]), (1, 0, 0))

    def test_a_named_element_with_an_unread_place_withholds_the_numbers(self) -> None:
        def unread(drawing, model):
            drawing["doors"][0]["position_mm"] = U

        d_over, m_over = self.sample()
        code, report = run(*with_anchors(d_over, m_over, mutate=unread))
        self.assertEqual((code, report["state"]), (0, "compared"))
        self.assertEqual(self.stats_state(report), (True, "align_refs_unverifiable"))
        refs = refs_for()
        refs[1] = None  # a missing reference is named before an unreadable one
        drawing, model, plan = with_anchors(d_over, m_over, mutate=unread, refs=refs)
        self.assertEqual(self.stats_state(run(drawing, model, plan)[1]), (True, "align_refs_missing"))

    def test_the_old_input_without_references_is_still_accepted(self) -> None:
        drawing, model, pairs = wall_pair_input(3)
        code, report = run(drawing, model, align(drawing, model, pairs))
        self.assertEqual((code, report["state"], report["align"]["reason"]), (0, "compared", None))
        self.assertEqual(self.stats_state(report), (True, "align_refs_missing"))
        self.assertEqual(walls_of(report)["pairs"], 3)


class SourceOrder(unittest.TestCase):
    def test_the_program_stops_writing_compiled_files_before_it_imports_anything(self) -> None:
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertLess(source.index("sys.dont_write_bytecode = True"), source.index("\nimport hashlib"))
        self.assertLess(source.index("import sys"), source.index("sys.dont_write_bytecode = True"))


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


# --------------------------------------------------------------------- complete tables: the answer stays byte for byte
def schema_one_inputs() -> dict[str, tuple[bytes, list[str]]]:
    """Inputs with complete (schema 1) tables only, one for each kind of answer: name -> (standard input, arguments)."""
    def raw(drawing, model, plan):
        return json.dumps({"drawing": drawing, "model": model, "plan_align": plan}).encode("utf-8"), []

    def on_points(drawing, model, **kw):
        return raw(drawing, model, align(drawing, model, moved([A, B, C], 0, 0), **kw))

    walls = table(walls=[wall("w1", 0), wall("w2", 3000)], rooms=[GOOD_ROOM], doors=[door("d1", 100, 0)],
                  windows=[window("n1", 2000, 0)])
    floors = [{"id": "1F", "level_mm": K(0)}, {"id": "2F", "level_mm": K(3000)}]
    mixed = table(floors=floors, walls=[wall("w1", 0), {**wall("w2", 3000), "segment_mm": U},
                                        {**wall("w3", 5000), "segment_mm": N}, wall("w4", 0, floor="2F")],
                  doors=[{**door("d1", 100, 0), "width_mm": U}])
    many = table(walls=[{**wall(f"u{i}", 9000 + i * 100), "segment_mm": U} for i in range(60)])
    found = {
        "compared_without_refs": on_points(walls, walls),
        "compared_with_refs": raw(*with_anchors({"walls": [wall("w1", 7000)]}, {"walls": [wall("w1", 7040)]})),
        "compared_unread_and_other_floor": on_points(mixed, mixed),
        "compared_cut_scope_list": on_points(many, many),
        "empty_tables": on_points(table(), table()),
        "no_pairs": on_points(table(doors=[door("d1", 0, 0)]), table(doors=[door("d1", 9000, 0)])),
        "stopped_floor": raw(table(floors=[{"id": "?", "level_mm": U}]), table(), {}),
        "stopped_units": raw(table(units_source="unknown"), table(), {}),
        "stopped_scale": raw(table(), table(scale="unknown"), {}),
        "shape_tool": raw(table(tool="x"), table(), {}),
        "shape_schema_three": raw(table(schema=3), table(), {}),
        "shape_schema_bool": raw(table(schema=True), table(), {}),
        "shape_coverage_on_schema_one": raw(table(coverage={"walls": "partial"}), table(), {}),
        "shape_many": raw(table(walls=[1], doors=[1], scale=0), table(units_source="x"), {}),
        "align_shape": raw(table(), table(), {"floor": "1F"}),
        "align_digest": raw(walls, walls, align(table(), walls, moved([A, B, C], 0, 0))),
        "align_too_few": raw(walls, walls, align(walls, walls, moved([A, B], 0, 0))),
        "align_scale": raw(walls, walls, align(walls, walls, list(zip([A, B, C], [A, B, (500, 4000)])))),
        "refused_usage": (b"", ["x"]),
        "refused_empty": (b"", []),
        "refused_syntax": (b"{", []),
        "refused_shape": (b'{"drawing": {}}', []),
        "refused_duplicate": (b'{"a": 1, "A": 2}', []),
    }
    return found


def stdout_of(data: bytes, argv: list[str]) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = mod.main(argv, io.BytesIO(data))
    return code, out.getvalue()


# R-069 added this clause to pairing_note. The pinned bytes are older: they are compared with it taken out again, so that
# the clause stays the only difference the hashes allow.
NOTE_CLAUSE_R069 = b"; the angle between the two walls of a pair is not reported, so a turned wall can look close"


# R-070 added one number for walls. In these inputs only "compared_with_refs" has a wall sample (40 mm longer): exactly
# these bytes are taken out, so another value, place or name would change the hash.
END_DISTANCE_R070 = b'"endpoint": {"max": 40, "median": 40, "n": 1}, '


# UNITS-LABEL: a table with units_source "confirmed" gained one key. Only these exact bytes are taken out.
UNITS_NOTE_CLAUSE = (b'"units_note": "confirmed may be a declaration by the user, and the table alone does not show '
                     b'what it rests on; check one wall thickness or dimension against the drawing", ')


def hash_without_the_new_clause(text: str) -> str:
    old = text.encode("ascii").replace(NOTE_CLAUSE_R069, b"").replace(END_DISTANCE_R070, b"", 1)
    old = old.replace(UNITS_NOTE_CLAUSE, b"")
    return hashlib.sha256(old).hexdigest()


SCHEMA_ONE_OUTPUT = {
    # name: (exit code, SHA-256 of the whole standard output), taken from the program before incomplete tables were read
    "compared_without_refs": (0, "a250ecb0c36c75866274ac4ad580df0d8f4d5e01aca25d3d79dcc478652b7f7f"),
    "compared_with_refs": (0, "e8da682bf4639c18c429516fb64a1ef6f278460b82579a8f670acc0006f5d9f8"),
    "compared_unread_and_other_floor": (0, "c1c9e1922a89265861f4189df9dc98d445f17ccdbca7d8fd6b9c4fe818ae93ac"),
    "compared_cut_scope_list": (0, "a1bfd2b97233961767b8a1aa37fc42c7dec6ce4388f8b423af779807ab44a3ad"),
    "empty_tables": (0, "2a992dc45acd2d593074a23deb34f4f320f25d528f90f58730ae3edd31f7025b"),
    "no_pairs": (0, "f29bb15ccb3000ff6bc31cf87e856ad8da87e4612590e0dd6c1d307e33d0059e"),
    "stopped_floor": (1, "02801877ef8f94cb14a120b861b9444730cb1cb90b605047c80fe3319ab82335"),
    "stopped_units": (1, "e65ad5bfd35271b5fa95452fc612f93249759ded5870e262cdc3f5801b5e1dd3"),
    "stopped_scale": (1, "ff64f0ba58e5ef4bf5e4e0937b5447b41f9d4d86f5a51d8c6978b10e9232a0bf"),
    "shape_tool": (1, "4d9d7531e30bc63137110f4d92ccd396b60f36654b24349b2d5d28183a3e4439"),
    "shape_schema_three": (1, "9970745bc96a141ed3d87ced3c9490276689495a98bd90bcdf6b4a49f28329d2"),
    "shape_schema_bool": (1, "25244e3a433d28070c272195202819b57ac4a48195d486a620a11b974d4b2f7c"),
    "shape_coverage_on_schema_one": (1, "c834335a1904e796ca71b744eacd0e7f034dec1aab605f9820c12397d4822af4"),
    "shape_many": (1, "496223736773a72f184822808a8f7ddc5f49f6b3c73e16178cda5abfcffc7354"),
    "align_shape": (1, "c1f6b75db4d621c29fc22755e8d4def9ac36f1f507a9ddbaccf5488d6685538a"),
    "align_digest": (1, "30568590e68657bf7ea38d4b57af66b692be607fb9bb43f29ea131b17dbf8310"),
    "align_too_few": (1, "06d0397dbcc12b90f82e492eede49863ee4d32e8e1833f37e329834dc4f4a5b9"),
    "align_scale": (1, "a5978a02338decaf131573f00b6d5af5f5a7274463c5c2f02e4428ea78389cdc"),
    "refused_usage": (2, "0c2c8fd86d9c7a3d1865b7845da9dc1b8c80350e9396a288fa59a59ea30f596f"),
    "refused_empty": (2, "d9521abe2b93cbec99c85c4f8db8ab5c7813105e49f7fef234f1b228ce547ada"),
    "refused_syntax": (2, "00f76d3d9406b4484294628a577540312a3262dc1ed35dd9070625a6c1410f0e"),
    "refused_shape": (2, "71fcbbf82272c235ae75178e44a20c6c24d64dfbe7dd89f9f6cd64180cc1b101"),
    "refused_duplicate": (2, "1ca481b8643d54edf1f50712d0e236b7268d4603c0ac575ff537abf74ba58973"),
}


class SchemaOneBytes(unittest.TestCase):
    def test_complete_tables_give_the_same_bytes_as_before(self) -> None:
        inputs = schema_one_inputs()
        self.assertEqual(sorted(inputs), sorted(SCHEMA_ONE_OUTPUT))
        for name, (data, argv) in inputs.items():
            with self.subTest(case=name):
                code, text = stdout_of(data, argv)
                self.assertEqual((code, hash_without_the_new_clause(text)), SCHEMA_ONE_OUTPUT[name])


# --------------------------------------------------------------------- incomplete tables (schema 2 with "coverage")
def coverage(**over) -> dict:
    return {**dict.fromkeys(("floors", "walls", "rooms", "doors", "windows"), "complete"), **over}


def incomplete(read=None, **over) -> dict:
    """An incomplete table: two walls unless given, and the walls "partial" unless the coverage is given."""
    over.setdefault("walls", [wall("w1", 0), wall("w2", 3000)])
    return table(schema=2, coverage=coverage(walls="partial") if read is None else read, **over)


def on_abc(drawing, model, refs=None):
    return run(drawing, model, align(drawing, model, moved([A, B, C], 0, 0), refs=refs))


def mixed_pair():
    """Drawing: incomplete (walls read in part, doors not read). Model: complete, two walls and one door."""
    drawing = incomplete(coverage(walls="partial", doors="unread"))
    model = table(walls=[wall("w1", 0), wall("w2", 3000)], doors=[door("d1", 100, 0)])
    return drawing, model


def words_outside_coverage(report) -> set[str]:
    """The words of an answer without the copied coverage, whose three values are the contract's own words."""
    return words_of({k: v for k, v in report.items() if k != "table_coverage"})


NOTE = "incomplete input: only what was read, not the whole drawing; "

# (name, the drawing table, the expected shape reasons of that table)
COVERAGE_CASES = [
    ("missing", table(schema=2, walls=[wall("w1", 0)]), [("COVERAGE", "top")]),
    ("not_an_object", incomplete("partial"), [("COVERAGE", "top")]),
    ("list_instead", incomplete(["partial"]), [("COVERAGE", "top")]),
    ("key_missing", incomplete({k: v for k, v in coverage(walls="partial").items() if k != "rooms"}), [("COVERAGE", "top")]),
    ("key_extra", incomplete({**coverage(walls="partial"), "stairs": "unread"}), [("COVERAGE", "top")]),
    ("value_unknown", incomplete(coverage(walls="some")), [("COVERAGE", "top")]),
    ("value_number", incomplete(coverage(walls=1)), [("COVERAGE", "top")]),
    ("value_list", incomplete(coverage(walls=["partial"])), [("COVERAGE", "top")]),
    ("value_object", incomplete(coverage(walls={"is": "partial"})), [("COVERAGE", "top")]),
    ("unread_with_items", incomplete(coverage(doors="unread"), doors=[door("d1", 0, 0)]), [("COVERAGE", "doors")]),
    ("partial_without_items", incomplete(coverage(windows="partial")), [("COVERAGE", "windows")]),
    ("all_complete", incomplete(coverage()), [("COVERAGE", "top")]),
    ("floors_partial", incomplete(coverage(floors="partial")), [("COVERAGE", "floors")]),
    ("floors_unread", incomplete(coverage(floors="unread"), floors=[], walls=[]),
     [("COVERAGE", "floors"), ("COVERAGE", "walls")]),
    ("walls_unread", incomplete(coverage(walls="unread"), walls=[]), [("COVERAGE", "walls")]),
    ("walls_partial_no_known_place", incomplete(walls=[{**wall("w1", 0), "segment_mm": U}]), [("COVERAGE", "walls")]),
    ("walls_complete_no_known_place", incomplete(coverage(doors="unread"), walls=[{**wall("w1", 0), "segment_mm": N}]),
     [("COVERAGE", "walls")]),
    ("walls_complete_empty", incomplete(coverage(doors="unread"), walls=[]), [("COVERAGE", "walls")]),
]


class IncompleteTables(unittest.TestCase):
    def test_a_mixed_report_is_compared_partial_and_says_what_was_read(self) -> None:
        code, report = on_abc(*mixed_pair())
        self.assertEqual((code, report["schema"], report["state"]), (0, 2, "compared_partial"))
        self.assertIs(report["incomplete_input"], True)
        self.assertEqual(report["baseline_use"], "withheld")
        self.assertEqual(report["table_coverage"], {"drawing": coverage(walls="partial", doors="unread"), "model": None})
        answer = report["compare"]
        self.assertIsNone(answer["pairs_total"])
        self.assertEqual(answer["pairs_among_read_items"], 2)
        self.assertEqual(answer["count_status"], {"floors": "compared", "walls": "read_items_only", "rooms": "compared",
                                                  "doors": "not_compared", "windows": "compared"})
        self.assertEqual(answer["geometry_status"], {"walls": "read_items_only", "rooms": "not_compared",
                                                     "doors": "not_compared", "windows": "compared"})
        self.assertEqual(answer["whole_counts"], {"floors": {"drawing": 1, "model": 1}, "walls": None,
                                                  "rooms": {"drawing": 0, "model": 0}, "doors": None,
                                                  "windows": {"drawing": 0, "model": 0}})
        for side, doors in (("drawing", None), ("model", 1)):
            facts = report["tables"][side]
            self.assertNotIn("items", facts)  # a count of an incomplete report is never offered under the old name
            self.assertEqual(facts["items_read"], {"floors": 1, "walls": 2, "rooms": 0, "doors": doors, "windows": 0})
        door_answer = answer["categories"]["doors"]
        self.assertEqual((door_answer["pairs"], door_answer["pairs_on_alignment_points"]), (None, None))
        nothing = dict.fromkeys(("other_floor", "cell_unknown", "cell_absent", "unmatched", "paired"))
        self.assertEqual(door_answer["items"], {"drawing": {"items_read": None, **nothing},
                                                "model": {"items_read": 1, **nothing}})
        self.assertEqual(answer["categories"]["walls"]["items"]["drawing"]["items_read"], 2)
        self.assertNotIn("items", answer["categories"]["walls"]["items"]["drawing"])

    def test_what_was_not_read_stays_unconfirmed(self) -> None:
        _code, report = on_abc(*mixed_pair())
        found = {c["cause"]: (c["count"], c["scope"]) for c in report["unseen_causes"]}
        self.assertEqual(found["category_not_read"], (1, ["drawing.doors"]))
        self.assertEqual(found["category_partly_read"], (1, ["drawing.walls"]))
        self.assertEqual(found["other_side_not_read"], (1, ["model.doors#1"]))
        self.assertNotIn("unmatched", found)
        self.assertEqual(report["unconfirmed_total"], sum(count for count, _scope in found.values()))
        self.assertEqual(report["summary"],
                         f"{NOTE}unconfirmed {report['unconfirmed_total']} remain, check before use")
        self.assertIn("incomplete_input_not_for_baseline", report["limits"])
        self.assertIn("may be unread", report["compare"]["pairing_note"])
        self.assertEqual([(i["id"], i["reason"], i["how"]) for i in report["unseen_report"]["unseen_items"]],
                         [(1, "unknown_value", "not_checked"), (2, "unknown_value", "not_checked")])

    def test_stats_are_given_only_for_categories_that_were_paired(self) -> None:
        drawing = incomplete(coverage(walls="partial", windows="unread"), walls=[wall("w1", 7000)],
                             doors=[door(f"a{n}", *p) for n, p in enumerate((A, B, C), 1)])
        model = table(walls=[wall("w1", 7040)], doors=[door(f"b{n}", *p) for n, p in enumerate((A, B, C), 1)],
                      windows=[window("n1", 3000, 3000)])
        named = [{"category": "doors", "drawing": f"a{n}", "model": f"b{n}"} for n in (1, 2, 3)]
        code, report = on_abc(drawing, model, refs=named)
        self.assertEqual((code, report["state"]), (0, "compared_partial"))
        stats = report["compare"]["stats"]
        self.assertEqual(numbers(stats["walls"]["offset"]), (1, 40, 40))
        self.assertIsNone(stats["windows"])
        self.assertEqual(report["compare"]["pairs_among_read_items"], 4)

    def test_no_pair_is_still_partial_and_never_empty(self) -> None:
        code, report = on_abc(incomplete(), table(walls=[wall("w9", 90000)]))
        self.assertEqual((code, report["state"]), (0, "compared_partial"))
        self.assertEqual(report["compare"]["pairs_among_read_items"], 0)
        self.assertIsNone(report["compare"]["pairs_total"])
        self.assertEqual(report["compare"]["empty_reason"], "no_pairs_among_read_items")
        self.assertEqual(consume(report, code), "unknown")  # a reader of complete reports takes no number from this one

    def test_either_side_or_both_sides_may_be_incomplete(self) -> None:
        full = table(walls=[wall("w1", 0), wall("w2", 3000)])
        for name, drawing, model in (("drawing", incomplete(), full), ("model", full, incomplete()),
                                     ("both", incomplete(), incomplete())):
            with self.subTest(case=name):
                code, report = on_abc(drawing, model)
                self.assertEqual((code, report["schema"], report["state"]), (0, 2, "compared_partial"))
                for side, tab in (("drawing", drawing), ("model", model)):
                    self.assertEqual(report["table_coverage"][side], tab.get("coverage"))
                self.assertEqual(report["compare"]["count_status"]["walls"], "read_items_only")
                self.assertIsNone(report["compare"]["whole_counts"]["walls"])

    def test_every_finished_state_carries_the_incomplete_mark(self) -> None:
        part = incomplete()
        answers = {
            "shape_invalid": on_abc(incomplete(tool="x"), table()),
            "shape_of_the_other_table": on_abc(table(tool="x"), part),
            "stopped_unknown": on_abc(part, table(scale="unknown")),
            "stopped_incomplete_side": on_abc(incomplete(units_source="unknown"), table()),
            "align_rejected": run(part, table(), {"floor": "1F"}),
        }
        for name, (code, report) in answers.items():
            with self.subTest(case=name):
                self.assertEqual((code, report["schema"], report["baseline_use"], report["incomplete_input"]),
                                 (1, 2, "withheld", True))
                self.assertIn("table_coverage", report)
                self.assertIsNone(report["unconfirmed_total"])
                self.assertEqual(report["summary"],
                                 f"{NOTE}nothing was compared: everything stays unconfirmed, check before use")
                self.assertIn("incomplete_input_not_for_baseline", report["limits"])
                self.assertNotIn("compare", report)
                if "tables" in report:
                    self.assertNotIn("items", report["tables"]["drawing"])

    def test_a_refusal_is_the_same_for_every_table(self) -> None:
        code, report = run_raw(json.dumps({"drawing": incomplete(), "model": table()}).encode("utf-8"))
        self.assertEqual((code, report["schema"], report["cause"]), (2, 1, "input_shape"))

    def test_coverage_that_breaks_the_contract_rejects_the_whole_table(self) -> None:
        for name, drawing, expected in COVERAGE_CASES:
            with self.subTest(case=name):
                code, report = run(drawing, table(), {})
                self.assertEqual((code, report.get("state"), report.get("schema")), (1, "shape_invalid", 2), report)
                self.assertEqual([(r["code"], r["where"]) for r in report["reasons"]["drawing"]], expected)
                self.assertEqual(report["reasons"]["model"], [])

    def test_a_broken_coverage_is_never_repeated_and_a_good_one_is_copied(self) -> None:
        bad = incomplete({**coverage(walls="typedvalue"), "typedkey": "unread"})
        code, report = run(bad, incomplete(tool="x"), {})
        self.assertEqual(code, 1)
        self.assertEqual(report["table_coverage"], {"drawing": None, "model": coverage(walls="partial")})
        text = json.dumps(report)
        self.assertNotIn("typedvalue", text)
        self.assertNotIn("typedkey", text)

    def test_a_shape_problem_comes_before_a_stop(self) -> None:
        drawing = incomplete(coverage(windows="partial"), scale="unknown", units_source="unknown")
        code, report = run(drawing, table(floors=[{"id": "?", "level_mm": U}]), {})
        self.assertEqual((code, report["state"]), (1, "shape_invalid"))
        code, report = run(incomplete(scale="unknown"), table(units_source="unknown"), {})
        self.assertEqual((code, report["stop"]), (1, {"reason": "units_unknown", "tables": ["model"]}))

    def test_a_reference_into_a_category_that_was_not_read_is_a_mismatch(self) -> None:
        drawing = incomplete(coverage(walls="partial", doors="unread"))
        model = table(walls=[wall("w1", 0)], doors=[door("b1", 0, 0)])
        refs = [{"category": "doors", "drawing": "b1", "model": "b1"}, None, None]
        code, report = on_abc(drawing, model, refs=refs)
        self.assertEqual((code, report["state"], report["align"]["reason"]), (1, "align_rejected", "align_mismatch"))

    def test_no_verdict_word_outside_the_copied_coverage(self) -> None:
        answers = [on_abc(*mixed_pair()), on_abc(incomplete(), table()), on_abc(incomplete(tool="x"), table()),
                   on_abc(incomplete(scale="unknown"), table()), run(incomplete(), table(), {})]
        for code, report in answers:
            with self.subTest(state=report["state"]):
                self.assertFalse(words_outside_coverage(report) & FORBIDDEN_WORDS)

    def test_the_largest_tables_still_give_a_bounded_answer(self) -> None:
        # as many walls as fit in one table on each side, nothing read for doors on one side
        def many(count, **over):
            return [seg_wall(f"w{i}", (0, i * 3000, 6000, i * 3000), **over) for i in range(count)]

        drawing = incomplete(coverage(walls="partial", rooms="unread", doors="unread", windows="unread"), walls=many(1000))
        doors = [door(f"d{i}", i * 10, 0) for i in range(1024)]
        model = table(walls=many(100), doors=doors)
        self.assertLess(len(json.dumps(drawing)), mod.MAX_TABLE_BYTES)
        self.assertLess(len(json.dumps(model)), mod.MAX_TABLE_BYTES)
        data = json.dumps({"drawing": drawing, "model": model,
                           "plan_align": align(drawing, model, moved([A, B, C], 0, 0))}).encode("utf-8")
        code, text = stdout_of(data, [])
        report = json.loads(text)
        self.assertEqual((code, report["state"]), (0, "compared_partial"), report)
        self.assertLessEqual(len(text), mod.MAX_OUTPUT_BYTES + 1)
        found = {c["cause"]: c for c in report["unseen_causes"]}
        self.assertEqual((found["other_side_not_read"]["count"], found["other_side_not_read"]["scope_truncated"]), (1024, True))
        self.assertEqual(found["category_not_read"]["count"], 3)


# --------------------------------------------------------------------- the optional door_type cell (contract G)
def typed(cell) -> dict:
    return {**door("d1", 100, 0), "door_type": cell}


HINGED = {"state": "known", "value": "hinged", "basis": "drawing"}
SLIDING = {"state": "known", "value": "sliding", "basis": "user"}
BAD_DOOR_TYPES = [
    ("not_an_object", "hinged", "CELL_FORM"), ("null", None, "CELL_FORM"), ("empty", {}, "CELL_FORM"),
    ("not_in_key", N, "CELL_FORM"), ("other_state", {**HINGED, "state": "maybe"}, "CELL_FORM"),
    ("no_basis", {"state": "known", "value": "hinged"}, "CELL_FORM"),
    ("no_value", {"state": "known", "basis": "user"}, "CELL_FORM"),
    ("unknown_with_value", {"state": "unknown", "value": "hinged"}, "CELL_FORM"),
    ("unknown_with_basis", {"state": "unknown", "basis": "user"}, "CELL_FORM"),
    ("extra_key", {**HINGED, "note": "x"}, "CELL_FORM"),
    ("other_value", {**HINGED, "value": "folding"}, "CELL_VALUE"),
    ("value_list", {**HINGED, "value": ["hinged"]}, "CELL_VALUE"),
    ("other_basis", {**HINGED, "basis": "guess"}, "CELL_VALUE"),
    ("basis_number", {**HINGED, "basis": 1}, "CELL_VALUE"),
]
DOOR_NOTE = "; door types were not compared"


class DoorType(unittest.TestCase):
    def check_marked(self, report) -> None:
        self.assertIn("door_type_not_compared", report["limits"])
        self.assertTrue(report["summary"].endswith(DOOR_NOTE))

    def test_a_door_type_is_accepted_and_changes_no_number(self) -> None:
        plain = table(walls=[wall("w1", 0), wall("w2", 3000)], doors=[door("d1", 100, 0)])
        _code, base = on_abc(plain, plain)
        self.assertNotIn("door_type_not_compared", base["limits"])
        hinged, sliding, unknown = ({**plain, "doors": [typed(cell)]} for cell in (HINGED, SLIDING, U))
        pairs = [(unknown, plain), (hinged, plain), (plain, sliding), (hinged, sliding)]
        for number, pair in enumerate(pairs):
            with self.subTest(case=number):
                code, report = on_abc(*pair)
                self.assertEqual((code, report["state"]), (0, "compared"))
                self.check_marked(report)
                for word in ("hinged", "sliding", "basis"):
                    self.assertNotIn(word, json.dumps(report))
                report["limits"].remove("door_type_not_compared")
                report["summary"] = report["summary"].removesuffix(DOOR_NOTE)
                self.assertEqual({k: v for k, v in report.items() if k not in ("digests", "inputs")},
                                 {k: v for k, v in base.items() if k not in ("digests", "inputs")})

    def test_every_finished_report_says_door_types_were_not_compared(self) -> None:
        tab = table(walls=[wall("w1", 0), wall("w2", 3000)], doors=[typed(HINGED)])
        cases = {
            "compared_partial": on_abc(incomplete(doors=[typed(SLIDING)]), tab),
            "stopped_unknown": run(tab, table(units_source="unknown"), {}),
            "align_rejected": run(tab, tab, {}),
            "shape_invalid": run(table(tool="x"), tab, {}),
        }
        for state, (code, report) in cases.items():
            with self.subTest(case=state):
                self.assertEqual((code, report["state"]), (0 if state == "compared_partial" else 1, state))
                self.check_marked(report)
        _code, report = run(table(doors=1), table(doors=[1]), {})
        self.assertNotIn("door_type_not_compared", report["limits"])

    def test_a_wrong_cell_rejects_the_whole_table(self) -> None:
        for name, cell, code in BAD_DOOR_TYPES:
            for tab in (table(doors=[typed(cell)]), incomplete(doors=[typed(cell)])):
                with self.subTest(case=name, schema=tab["schema"]):
                    self.assertEqual(shape_of(tab), (1, "shape_invalid", [(code, "doors")]))

    def test_the_cell_outside_doors_rejects_the_whole_table(self) -> None:
        items = {"floors": {"id": "1F", "level_mm": K(0)}, "walls": wall("w1", 0), "rooms": GOOD_ROOM,
                 "windows": window("n1", 2000, 0)}
        for category, item in items.items():
            over = {category: [{**item, "door_type": U}]}
            for tab in (table(**over), incomplete(**over)):
                with self.subTest(case=category, schema=tab["schema"]):
                    self.assertEqual(shape_of(tab), (1, "shape_invalid", [("ITEM_KEYS", category)]))

    def test_an_incomplete_answer_without_the_cell_keeps_its_bytes(self) -> None:
        drawing, model = mixed_pair()
        plan = align(drawing, model, moved([A, B, C], 0, 0))
        code, text = stdout_of(json.dumps({"drawing": drawing, "model": model, "plan_align": plan}).encode("utf-8"), [])
        self.assertEqual((code, hash_without_the_new_clause(text)), (0, "10bfd13019828e391cb3fd29aa295d8f278e1e72e513022b8b6fc21a0c0ea396"))


# --------------------------------------------------------------------- the picture (--picture)
SVG_NS = "http://www.w3.org/2000/svg"
SVG_ATTRIBUTES = {
    "svg": {"xmlns", "viewBox", "width", "height"}, "g": {"fill", "stroke", "stroke-width", "stroke-linecap"},
    "rect": {"x", "y", "width", "height", "fill", "stroke", "stroke-width"}, "line": {"x1", "y1", "x2", "y2"},
    "circle": {"cx", "cy", "r"},
}
SVG_FIXED = {"xmlns": (SVG_NS,), "fill": ("none", "#ffffff"), "stroke-linecap": ("round",),
             "stroke": ("#999999", "#000000", "#e6a700", "#d62728", "#1f4fd8")}
RED, BLUE, YELLOW, BLACK = "#d62728", "#1f4fd8", "#e6a700", "#000000"


def picture_bytes(drawing, model, plan_align=None, argv=("--picture",)):
    if plan_align is None:
        plan_align = align(drawing, model, moved([A, B, C], 0, 0))
    data = json.dumps({"drawing": drawing, "model": model, "plan_align": plan_align}).encode("utf-8")
    raw = io.BytesIO()
    out = io.TextIOWrapper(raw, encoding="utf-8", newline="")
    with contextlib.redirect_stdout(out):
        code = mod.main(list(argv), io.BytesIO(data))
    out.flush()
    return code, raw.getvalue()


def read_svg(case, data: bytes) -> dict:
    """Parses the picture strictly (only the listed elements and attributes, numbers and fixed values, no text, nothing
    that can load or run anything) and returns its shapes by group colour."""
    case.assertTrue(data.startswith(b"<svg ") and data.endswith(b"</svg>\n"), data[:80])
    case.assertNotIn(b"\r", data)
    data.decode("ascii")
    found = {"elements": [], "size": None}
    colors = []
    parser = xml.parsers.expat.ParserCreate()

    def forbidden(*_args):
        case.fail("a doctype, processing instruction, comment, CDATA or declaration in the picture")

    def start(tag, attributes):
        case.assertIn(tag, SVG_ATTRIBUTES)
        case.assertTrue(set(attributes) <= SVG_ATTRIBUTES[tag], (tag, attributes))
        for name, value in attributes.items():
            if name in SVG_FIXED:
                case.assertIn(value, SVG_FIXED[name])
            elif name == "viewBox":
                case.assertRegex(value, r"\A0 0 [1-9][0-9]* [1-9][0-9]*\Z")
            else:
                case.assertRegex(value, r"\A(0|[1-9][0-9]*)\Z")
        if tag == "svg":
            found["size"] = tuple(int(v) for v in attributes["viewBox"].split()[2:])
        if tag == "g":
            colors.append(attributes["stroke"])
        elif tag != "svg":
            numbers = {k: int(v) for k, v in attributes.items() if k not in SVG_FIXED}
            found["elements"].append((attributes.get("stroke") or (colors[-1] if colors else None), tag, numbers))

    def end(tag):
        if tag == "g":
            colors.pop()

    parser.StartElementHandler, parser.EndElementHandler = start, end
    parser.CharacterDataHandler = lambda text: case.assertEqual(text.strip(), "")
    for name in ("StartDoctypeDeclHandler", "ProcessingInstructionHandler", "CommentHandler", "StartCdataSectionHandler",
                 "XmlDeclHandler", "EntityDeclHandler"):
        setattr(parser, name, forbidden)
    parser.Parse(data, True)
    return found


def of_colour(found, colour):
    return [(tag, numbers) for stroke, tag, numbers in found["elements"] if stroke == colour]


def marks_of(found):
    """The marks in the top band: {slot number: "unread" | "partial" | "unverified"}."""
    slots = [n for _tag, n in of_colour(found, "#999999")]
    result = {}
    for tag, numbers in of_colour(found, BLACK):
        x = numbers.get("cx", numbers.get("x1"))
        slot = next(i for i, box in enumerate(slots) if box["x"] <= x <= box["x"] + box["width"])
        kind = "partial" if tag == "circle" else ("unverified" if numbers["y1"] == numbers["y2"] else "unread")
        result[slot] = kind
    return result


def plan_with_refs(drawing, model):
    """Three alignment points, each on the end of its own wall of three_walls()."""
    points = [((0, 0), "w1"), ((6000, 3000), "w2"), ((0, 6000), "w3")]
    refs = [{"category": "walls", "drawing": ident, "model": ident} for _spot, ident in points]
    return align(drawing, model, moved([spot for spot, _ident in points], 0, 0), refs=refs)


def two_walls(**over):
    over.setdefault("walls", [wall("w1", 0), wall("w2", 3000)])
    return table(**over)


def three_walls(**over):
    over.setdefault("walls", [wall("w1", 0), wall("w2", 3000), wall("w3", 6000)])
    return table(**over)


class Picture(unittest.TestCase):
    def drawn(self, drawing, model, plan_align=None):
        code, data = picture_bytes(drawing, model, plan_align)
        self.assertEqual(code, 0, data)
        return read_svg(self, data)

    def not_drawn(self, drawing, model, plan_align=None):
        code, data = picture_bytes(drawing, model, plan_align)
        self.assertEqual(code, 1, data)
        self.assertNotIn(b"<", data)
        return json.loads(data)

    def test_exact_places_shift_once_same_scale_and_up_is_up(self) -> None:
        drawing = table(walls=[wall("w1", 0), wall("w2", 3000)], doors=[door("d1", 1000, 0)],
                        windows=[window("n1", 2000, 3000)])
        model = table(walls=[wall("w1", 0, dx=1000, dy=500), wall("w2", 3000, dx=1000, dy=500)],
                      doors=[door("d1", 2000, 500)], windows=[window("n1", 3000, 3500)])
        found = self.drawn(drawing, model, align(drawing, model, moved([A, B, C], 1000, 500)))
        # span 6000 -> one step is 5; margin 150, top band 200; y is turned over: 3000 is above 0
        self.assertEqual(found["size"], (6300, 3500))
        lines = [("line", {"x1": 150, "y1": 3350, "x2": 6150, "y2": 3350}),
                 ("line", {"x1": 150, "y1": 350, "x2": 6150, "y2": 350})]
        self.assertEqual(of_colour(found, RED), lines + [("circle", {"cx": 1150, "cy": 3350, "r": 45}),
                                                         ("rect", {"x": 2110, "y": 310, "width": 80, "height": 80})])
        self.assertEqual(of_colour(found, BLUE), lines + [("circle", {"cx": 1150, "cy": 3350, "r": 25}),
                                                          ("rect", {"x": 2130, "y": 330, "width": 40, "height": 40})])
        strokes = [stroke for stroke, _tag, _numbers in found["elements"] if stroke in (RED, BLUE)]
        self.assertEqual(strokes, [RED] * 4 + [BLUE] * 4)  # the drawing first, the model on top of it
        self.assertEqual(of_colour(found, YELLOW), [])

    def test_the_marks_stay_above_every_shape(self) -> None:
        found = self.drawn(incomplete(doors=[door("d1", 0, 3000)]), two_walls(doors=[door("d1", 0, 3000)]))
        bottom = max(n["y"] + n["height"] for _tag, n in of_colour(found, "#999999"))
        for stroke, _tag, n in found["elements"]:
            if stroke in (RED, BLUE, YELLOW):
                tops = [n[k] - n.get("r", 0) for k in ("y", "y1", "y2", "cy") if k in n]
                self.assertGreater(min(tops), bottom)

    def test_each_coverage_of_each_category(self) -> None:
        items = {"walls": [wall("w9", 1500)], "doors": [door("d1", 100, 0)], "windows": [window("n1", 200, 0)]}
        shapes = {"walls": "line", "doors": "circle", "windows": "rect"}
        words = ("complete", "partial", "unread")
        for slot, category in enumerate(("walls", "doors", "windows")):
            for first in words if category != "walls" else words[:2]:
                for second in words if category != "walls" else words[:2]:
                    with self.subTest(category=category, drawing=first, model=second):
                        tables = []
                        for value in (first, second):
                            over = {} if category == "walls" else {category: [] if value == "unread" else items[category]}
                            tables.append(two_walls(**over) if value == "complete"
                                          else incomplete(coverage(**{category: value}), **over))
                        found = self.drawn(*tables)
                        unread = "unread" in (first, second)
                        partial = not unread and "partial" in (first, second)
                        expected = {slot: "unread" if unread else "partial"} if unread or partial else {}
                        self.assertEqual(marks_of(found), {**expected, 3: "unverified"})
                        for colour in (RED, BLUE):
                            count = sum(tag == shapes[category] for tag, _n in of_colour(found, colour))
                            self.assertEqual(count, 2 if category == "walls" else (0 if unread else 1))
                        self.assertEqual(bool(of_colour(found, YELLOW)), unread)

    def test_no_pair_is_still_drawn(self) -> None:
        drawing, model = two_walls(), table(walls=[wall("w1", 9000), wall("w2", 12000)])
        _code, report = on_abc(drawing, model)
        self.assertEqual(report["compare"]["pairs_total"], 0)
        found = self.drawn(drawing, model)
        self.assertEqual((len(of_colour(found, RED)), len(of_colour(found, BLUE))), (2, 2))

    def test_references_that_are_missing_or_unread_are_marked(self) -> None:
        drawing = three_walls()
        self.assertEqual(marks_of(self.drawn(drawing, drawing, plan_with_refs(drawing, drawing))), {})
        self.assertEqual(marks_of(self.drawn(drawing, drawing)), {3: "unverified"})
        unread = three_walls(walls=[wall("w1", 0), {**wall("w2", 3000), "segment_mm": U}, wall("w3", 6000)])
        found = self.drawn(drawing, unread, plan_with_refs(drawing, unread))
        self.assertEqual(marks_of(found), {3: "unverified"})

    def test_an_unknown_place_is_not_zero(self) -> None:
        spot = door("d1", 0, 0)
        found = self.drawn(two_walls(doors=[spot]), two_walls(doors=[spot]))
        self.assertEqual([tag for tag, _n in of_colour(found, BLUE)].count("circle"), 1)
        self.assertEqual(of_colour(found, YELLOW), [])
        for cell in (U, N):
            with self.subTest(cell=cell["state"]):
                found = self.drawn(two_walls(doors=[spot]), two_walls(doors=[{**spot, "position_mm": cell}]))
                self.assertEqual([tag for tag, _n in of_colour(found, BLUE)].count("circle"), 0)
                self.assertEqual([tag for tag, _n in of_colour(found, RED)].count("circle"), 1)
                self.assertEqual(len(of_colour(found, YELLOW)), 1)

    def test_nothing_to_draw_on_one_side_is_a_fixed_answer(self) -> None:
        floors = [{"id": "1F", "level_mm": K(0)}, {"id": "2F", "level_mm": K(3000)}]
        walls = two_walls(floors=floors)
        upstairs = table(floors=floors, walls=[wall("w1", 0, floor="2F")])
        doors_only = table(doors=[door("d1", 100, 0)])
        unread = incomplete(coverage(walls="partial", doors="unread"))
        unplaced = table(doors=[{**door("d1", 100, 0), "position_mm": U}])
        for name, pair in {"other_floor_model": (walls, upstairs), "other_floor_drawing": (upstairs, walls),
                           "unread_takes_the_rest": (doors_only, unread), "unread_takes_the_rest_swapped": (unread, doors_only),
                           "unknown_places_only": (two_walls(), unplaced), "empty": (two_walls(), table())}.items():
            with self.subTest(case=name):
                self.assertEqual(self.not_drawn(*pair), {"schema": 1, "tool": "plan_compare", "command": "picture",
                                                         "error": "no_picture", "reason": "nothing_to_draw"})

    def test_states_without_a_comparison_give_the_report_and_no_picture(self) -> None:
        good = two_walls()
        cases = {"shape_invalid": (table(tool="x"), good, {}), "align_rejected": (good, good, {}),
                 "stopped_unknown": (good, table(units_source="unknown"), {})}
        for state, (drawing, model, plan) in cases.items():
            with self.subTest(case=state):
                report = self.not_drawn(drawing, model, plan)
                self.assertEqual(report["state"], state)
                self.assertEqual(report, run(drawing, model, plan)[1])  # the same checks, the same answer

    def test_the_picture_does_not_pair(self) -> None:
        with unittest.mock.patch.object(mod, "compare_category", side_effect=AssertionError("paired")):
            self.drawn(two_walls(), two_walls())

    def test_kind_width_direction_and_thickness_are_not_drawn(self) -> None:
        plain = two_walls(doors=[door("d1", 100, 0)], windows=[window("n1", 2000, 0)])
        other = two_walls(walls=[wall("w1", 0, thickness=K(900)), wall("w2", 3000, thickness=U)],
                          doors=[{**door("d1", 100, 0, width=1800), "wall_direction": K("y"), "door_type": SLIDING}],
                          windows=[{**window("n1", 2000, 0, width=2400), "wall_direction": U, "outward_deg": K(90)}])
        first = picture_bytes(plain, plain)
        self.assertEqual(first, picture_bytes(plain, plain))
        self.assertEqual((first[0], picture_bytes(other, other)), (0, first))

    def test_no_typed_text_reaches_the_picture(self) -> None:
        secret = "sk-live-" + "0a1b2c3d4e5f"
        room = {**GOOD_ROOM, "id": secret, "name": K(secret), "use": K(secret)}
        tab = table(walls=[wall(secret, 0), wall("w2", 3000)], doors=[door(secret, 100, 0)], rooms=[room])
        code, data = picture_bytes(tab, tab)
        self.assertEqual(code, 0, data)
        for word in (b"sk-live", b"0a1b2c", b"w2"):
            self.assertNotIn(word, data)

    def test_only_the_one_argument_is_taken(self) -> None:
        for argv in (["--picture", "x"], ["x", "--picture"], ["--Picture"], ["--picture=a.svg"], ["--picture", "--picture"]):
            with self.subTest(argv=argv):
                code, report = run_raw(b"{}", argv)
                self.assertEqual((code, report["cause"]), (2, "usage"))

    def test_the_size_limit_is_inclusive_and_nothing_partial_leaves(self) -> None:
        tab = two_walls()
        code, data = picture_bytes(tab, tab)
        self.assertEqual(code, 0)
        with unittest.mock.patch.object(mod, "MAX_PICTURE_BYTES", len(data)):
            self.assertEqual(picture_bytes(tab, tab), (0, data))
        with unittest.mock.patch.object(mod, "MAX_PICTURE_BYTES", len(data) - 1):
            code, data = picture_bytes(tab, tab)
        self.assertEqual((code, json.loads(data)["cause"]), (2, "internal"))

    def test_a_late_picture_is_not_started(self) -> None:
        with unittest.mock.patch.object(mod, "COMPUTE_SECONDS", -1):
            code, data = picture_bytes(two_walls(), two_walls())
        self.assertEqual((code, json.loads(data)["cause"]), (2, "compute_timeout"))
        tab, clock = two_walls(), [100.0]
        real = mod.draw_picture

        def slow(*args):
            data = real(*args)
            clock[0] += mod.COMPUTE_SECONDS + 1
            return data

        with unittest.mock.patch.object(mod, "draw_picture", slow), \
                unittest.mock.patch.object(mod.time, "monotonic", lambda: clock[0]):
            code, data = picture_bytes(tab, tab)
        self.assertEqual((code, json.loads(data)["cause"]), (2, "compute_timeout"))

    def test_a_large_picture_of_far_apart_places_fits(self) -> None:
        far = 10 ** 9
        walls = [{"id": f"w{i}", "floor": "1F", "segment_mm": K([-far, i - far, far, far - i]), "thickness_mm": U}
                 for i in range(800)]
        doors = [door(f"d{i}", far - i, -far) for i in range(600)]
        tab = table(walls=walls, doors=doors)
        self.assertLess(len(json.dumps(tab)), mod.MAX_TABLE_BYTES)
        plan = align(tab, tab, moved([(-far, -far), (far, far), (far, -far)], 0, 0))
        code, data = picture_bytes(tab, tab, plan)
        self.assertEqual(code, 0, data[:200])
        self.assertLess(len(data), mod.MAX_PICTURE_BYTES)
        found = read_svg(self, data)
        self.assertEqual((len(of_colour(found, RED)), len(of_colour(found, BLUE))), (1400, 1400))

    def test_a_picture_cut_off_while_sending_gets_nothing_more(self) -> None:
        """A broken pipe or Ctrl+C after a part of the picture went out: no refusal line may follow that part."""

        class Cut:  # the binary side of the output: takes ten bytes and fails on the next write, or fails on flush
            def __init__(self, error, at):
                self.calls, self.error, self.at = [], error, at

            def write(self, part):
                self.calls.append(bytes(part[:10]))
                if self.at == "flush":
                    return len(part)
                if len(self.calls) > 1:
                    raise self.error
                return 10

            def flush(self):
                if self.at == "flush":
                    self.calls.append(b"flush")
                    raise self.error

        tab = two_walls()
        data = json.dumps({"drawing": tab, "model": tab, "plan_align": align(tab, tab, moved([A, B, C], 0, 0))})
        for error in (BrokenPipeError, KeyboardInterrupt):
            for at in ("second write", "flush"):
                with self.subTest(error=error.__name__, at=at):
                    out = io.StringIO()
                    out.buffer = Cut(error, at)
                    with contextlib.redirect_stdout(out):
                        code = mod.main(["--picture"], io.BytesIO(data.encode("utf-8")))
                    self.assertEqual((code, out.getvalue(), len(out.buffer.calls)), (2, "", 2))
                    self.assertEqual(out.buffer.calls[0], b"<svg xmlns")

    def test_a_report_or_refusal_cut_off_while_sending_gets_nothing_more(self) -> None:
        tab = two_walls()
        good = json.dumps({"drawing": tab, "model": tab, "plan_align": align(tab, tab, moved([A, B, C], 0, 0))})
        nothing = json.dumps({"drawing": tab, "model": table(), "plan_align": align(tab, table(), moved([A, B, C], 0, 0))})

        class Cutting(io.StringIO):
            def __init__(self, error):
                super().__init__()
                self.calls, self.error = 0, error

            def write(self, text):
                self.calls += 1
                super().write(text[:10])
                raise self.error

        not_aligned = json.dumps({"drawing": tab, "model": tab, "plan_align": {}})
        cases = {"report": ([], good), "picture_report": (["--picture"], not_aligned), "nothing": (["--picture"], nothing),
                 "refusal": ([], "{")}
        for error in (BrokenPipeError, KeyboardInterrupt):
            for name, (argv, data) in cases.items():
                with self.subTest(error=error.__name__, case=name):
                    out = Cutting(error)
                    try:
                        with contextlib.redirect_stdout(out):
                            code = mod.main(argv, io.BytesIO(data.encode("utf-8")))
                    except (KeyboardInterrupt, OSError):
                        self.fail("the failure of the writing escaped")
                    self.assertEqual((code, out.calls, len(out.getvalue())), (2, 1, 10))

    def test_the_help_text_says_how_to_keep_a_picture(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(mod.main(["-h"]), 0)
        text = " ".join(out.getvalue().split())
        advice = text[text.index("To keep a picture"):text.index("A door may carry")]
        steps = ("outside the folder of the drawing and 3D model data", "exclusive creation", "exit code 0",
                 "parses as XML", "fails when that name already exists", "Looking first whether the name exists is not enough")
        places = [advice.find(step) for step in steps]
        self.assertNotIn(-1, places, dict(zip(steps, places, strict=True)))
        self.assertEqual(places, sorted(places))

    def test_a_reader_that_left_gets_a_quiet_failure(self) -> None:
        tab = two_walls()
        data = json.dumps({"drawing": tab, "model": tab, "plan_align": align(tab, tab, moved([A, B, C], 0, 0))})
        env = {k: v for k, v in os.environ.items() if k != "GEMINI_API_KEY"}
        process = subprocess.Popen([sys.executable, "-X", "utf8", str(SCRIPT), "--picture"], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        try:
            process.stdout.close()  # the reader leaves before the first byte of the picture
            process.stdin.write(data.encode("utf-8"))
            process.stdin.close()
            process.wait(timeout=30)
            errors = process.stderr.read()
        finally:
            if process.poll() is None:
                process.kill()
            process.stderr.close()
        self.assertEqual((process.returncode, errors), (2, b""))


def save_picture(data: bytes, folder: Path, name: str, command=None) -> bool:
    """The documented way for a caller to keep a picture: a new temporary file in a folder of its own, kept only after
    exit 0 and a complete SVG, then published under a name that does not exist yet. Nothing is ever replaced."""
    handle, temporary = tempfile.mkstemp(dir=folder, suffix=".part")
    try:
        with os.fdopen(handle, "wb") as out:
            done = subprocess.run(command or [sys.executable, "-B", "-X", "utf8", str(SCRIPT), "--picture"], input=data,
                                  stdout=out, stderr=subprocess.DEVNULL, timeout=30, check=False)
        kept = Path(temporary).read_bytes()
        if done.returncode != 0 or not kept.endswith(b"</svg>\n"):
            return False
        try:
            xml.parsers.expat.ParserCreate().Parse(kept, True)
            os.link(temporary, folder / name)  # one step: fails when the name is taken, and never shows a part
        except (xml.parsers.expat.ExpatError, FileExistsError):
            return False
        return True
    finally:
        os.remove(temporary)


class CallerSaving(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.folder = Path(holder.name)
        tab = two_walls()
        self.good = json.dumps({"drawing": tab, "model": tab,
                                "plan_align": align(tab, tab, moved([A, B, C], 0, 0))}).encode("utf-8")

    def files(self):
        return {p.name: p.read_bytes() for p in self.folder.iterdir()}

    def test_a_new_name_is_published_and_a_taken_name_is_never_replaced(self) -> None:
        self.assertTrue(save_picture(self.good, self.folder, "one.svg"))
        kept = self.files()
        self.assertEqual(list(kept), ["one.svg"])
        self.assertFalse(save_picture(self.good, self.folder, "one.svg"))
        (self.folder / "mine.svg").write_bytes(b"user data")
        self.assertFalse(save_picture(self.good, self.folder, "mine.svg"))
        self.assertEqual(self.files(), {**kept, "mine.svg": b"user data"})

    def test_a_failed_run_or_a_cut_picture_is_not_published_and_an_older_one_stays_old(self) -> None:
        self.assertTrue(save_picture(self.good, self.folder, "old.svg"))
        older = self.files()
        cut = [sys.executable, "-c", "import sys; sys.stdout.write('<svg xmlns=\"x\">\\n<rect/>\\n')"]
        failed = [sys.executable, "-c", "import sys; sys.stdout.write('<svg></svg>\\n'); sys.exit(2)"]
        for name, data, command in (("refused", b"{}", None), ("not_aligned", b'{"drawing":{},"model":{},"plan_align":{}}', None),
                                    ("cut_off", self.good, cut), ("bad_exit", self.good, failed)):
            with self.subTest(case=name):
                self.assertFalse(save_picture(data, self.folder, "new.svg", command))
                self.assertEqual(self.files(), older)  # no new.svg, no leftover, and old.svg is as it was


# --------------------------------------------------------------------- the optional top-level "rounded" cell (contract I)
def rounded(*walls, shift=250) -> dict:
    return {"walls": list(walls), "max_shift_um": shift}


def marked(tab: dict, cell) -> dict:
    return {**tab, "rounded": cell}


def rounded_base() -> dict:
    return table(walls=[wall("w1", 0), wall("w2", 3000)], doors=[door("d1", 100, 0)], windows=[window("n1", 2000, 3000)])


def without_the_cell(report: dict) -> dict:
    """What must not change: the whole report but the copy, and the two values that follow the bytes of the tables."""
    return {k: v for k, v in report.items() if k not in ("digests", "inputs", "rounded")}


BAD_ROUNDED = [
    ("null", None), ("list", ["w1"]), ("text", "w1"), ("number", 1), ("empty", {}),
    ("no_walls", {"max_shift_um": 1}), ("no_shift", {"walls": ["w1"]}), ("extra_key", {**rounded("w1"), "note": "x"}),
    ("other_key", {"walls": ["w1"], "max_shift_mm": 1}),
    ("walls_empty", rounded()), ("walls_text", {"walls": "w1", "max_shift_um": 1}),
    ("walls_object", {"walls": {"w1": 1}, "max_shift_um": 1}), ("walls_null", {"walls": None, "max_shift_um": 1}),
    ("twice", rounded("w1", "w1")), ("unknown_id", rounded("w1", "w9")), ("a_door_id", rounded("d1")),
    ("a_window_id", rounded("n1")), ("number_id", rounded(1)), ("null_id", rounded(None)), ("list_id", rounded(["w1"])),
    ("object_id", rounded({"id": "w1"})), ("other_case", rounded("W1")), ("space_after", rounded("w1 ")),
    ("newline_after", rounded("w1\n")),
    ("shift_0", rounded("w1", shift=0)), ("shift_501", rounded("w1", shift=501)), ("shift_negative", rounded("w1", shift=-1)),
    ("shift_bool", rounded("w1", shift=True)), ("shift_text", rounded("w1", shift="1")),
    ("shift_null", rounded("w1", shift=None)), ("shift_list", rounded("w1", shift=[1])),
]


class Rounded(unittest.TestCase):
    def test_the_cell_is_copied_for_both_sides_and_changes_nothing_else(self) -> None:
        plain = rounded_base()
        _code, base = on_abc(plain, plain)
        self.assertNotIn("rounded", base)
        one, two = rounded("w2", "w1", shift=500), rounded("w1", shift=1)
        for drawn, built in ((one, None), (None, one), (one, two)):
            with self.subTest(drawing=drawn, model=built):
                drawing = plain if drawn is None else marked(plain, drawn)
                model = plain if built is None else marked(plain, built)
                code, report = on_abc(drawing, model)
                self.assertEqual((code, report["state"], report["schema"]), (0, "compared", 1))
                self.assertEqual(report["rounded"], {"drawing": drawn, "model": built})  # as typed, the order kept
                self.assertEqual(without_the_cell(report), without_the_cell(base))
                self.assertFalse(words_of(report) & FORBIDDEN_WORDS)

    def test_no_limit_of_the_comparison_is_widened(self) -> None:
        drawing = table(walls=[wall("w1", 0), wall("w2", 3000)], doors=[door("d1", 100, 0)])
        far = table(walls=drawing["walls"], doors=[door("d1", 100 + mod.MATCH_RADIUS_MM + 1, 0)])
        for pair in ((drawing, far), (marked(drawing, rounded("w1", "w2")), marked(far, rounded("w1", "w2")))):
            code, report = on_abc(*pair)
            self.assertEqual((code, report["compare"]["categories"]["doors"]["pairs"]), (0, 0))

    def test_every_finished_report_of_two_well_formed_tables_copies_it(self) -> None:
        tab = marked(rounded_base(), rounded("w1"))
        partial = marked(incomplete(), rounded("w2"))
        cases = {
            "compared_partial": on_abc(partial, tab),
            "stopped_unknown": run(tab, {**tab, "units_source": "unknown"}, {}),
            "align_rejected": run(tab, tab, {}),
        }
        for state, (code, report) in cases.items():
            with self.subTest(case=state):
                self.assertEqual((code, report["state"]), (0 if state == "compared_partial" else 1, state))
                self.assertIn("rounded", report)
        self.assertEqual(cases["compared_partial"][1]["rounded"], {"drawing": rounded("w2"), "model": rounded("w1")})
        self.assertEqual(cases["compared_partial"][1]["schema"], 2)

    def test_the_bounds_and_the_three_states_that_are_accepted(self) -> None:
        for shift in (1, 500):
            with self.subTest(shift=shift):
                self.assertEqual(on_abc(marked(rounded_base(), rounded("w1", shift=shift)), rounded_base())[0], 0)
        thick = marked(table(walls=[wall("w1", 0, thickness=U), wall("w2", 3000)]), rounded("w1"))
        self.assertEqual(on_abc(thick, thick)[0], 0)  # only the place of the wall must be known

    def test_a_wrong_cell_rejects_the_whole_table(self) -> None:
        for name, cell in BAD_ROUNDED:
            for tab in (rounded_base(), incomplete(doors=[door("d1", 100, 0)], windows=[window("n1", 2000, 3000)])):
                with self.subTest(case=name, schema=tab["schema"]):
                    self.assertEqual(shape_of(marked(tab, cell)), (1, "shape_invalid", [("ROUNDED", "top")]))

    def test_a_wall_without_a_known_place_cannot_be_listed(self) -> None:
        for place in (U, N):
            walls = [{**wall("w1", 0), "segment_mm": place}, wall("w2", 3000)]
            with self.subTest(place=place):
                self.assertEqual(shape_of(marked(table(walls=walls), rounded("w1"))),
                                 (1, "shape_invalid", [("ROUNDED", "top")]))
        for tab in (table(walls=1), table(walls=[1]), {k: v for k, v in table().items() if k != "walls"}):
            code, state, reasons = shape_of(marked(tab, rounded("w1")))
            self.assertEqual((code, state, reasons[-1]), (1, "shape_invalid", ("ROUNDED", "top")))

    def test_a_typed_text_in_the_cell_never_reaches_an_answer(self) -> None:
        typed_text = "c:/users/someone/plan"
        named = table(walls=[{**wall("w1", 0), "id": typed_text}])
        code, state, reasons = shape_of(marked(named, rounded(typed_text)))
        self.assertEqual((code, state, reasons), (1, "shape_invalid", [("ITEM_ID", "walls"), ("ROUNDED", "top")]))
        for tab in (marked(named, rounded(typed_text)), marked(rounded_base(), rounded(typed_text))):
            self.assertNotIn("someone", json.dumps(run(tab, tab, {})[1]))

    def test_nothing_is_copied_when_a_table_is_rejected(self) -> None:
        good = marked(rounded_base(), rounded("w1"))
        for pair in ((good, table(tool="x")), (table(tool="x"), good), (marked(rounded_base(), rounded()), good)):
            code, report = run(*pair, {})
            self.assertEqual((code, report["state"]), (1, "shape_invalid"))
            self.assertNotIn("rounded", report)

    def test_another_spelling_stays_an_unknown_key(self) -> None:
        for key in ("Rounded", "rounded ", "snapped"):
            with self.subTest(key=key):
                self.assertEqual(shape_of({**rounded_base(), key: rounded("w1")}),
                                 (1, "shape_invalid", [("TOP_KEYS", "top")]))

    def test_a_fraction_is_refused_as_every_fraction_is(self) -> None:
        code, report = on_abc(marked(rounded_base(), rounded("w1", shift=1.5)), rounded_base())
        self.assertEqual((code, report["cause"]), (2, "integer_form"))

    def test_the_largest_two_lists_still_fit_in_one_answer(self) -> None:
        names = [f"w{index:059d}" for index in range(mod.MAX_ITEMS)]  # as long as one table of 256 KiB still takes
        walls = [wall(name, index * 10) for index, name in enumerate(names)]
        tab = marked(table(walls=walls), rounded(*names, shift=500))
        data = json.dumps({"drawing": tab, "model": tab, "plan_align": {}}, separators=(",", ":")).encode("ascii")
        code, text = stdout_of(data, [])
        self.assertEqual(code, 1, text[:200])
        self.assertEqual(json.loads(text)["rounded"]["model"]["walls"], names)
        self.assertLessEqual(len(text), mod.MAX_OUTPUT_BYTES + 1)

    def test_the_picture_is_the_same_with_the_cell(self) -> None:
        plain = rounded_base()
        cell = marked(plain, rounded("w1", "w2"))
        self.assertEqual(picture_bytes(cell, plain), picture_bytes(plain, plain))
        self.assertEqual(picture_bytes(plain, cell), picture_bytes(plain, plain))
        self.assertEqual(picture_bytes(cell, cell)[0], 0)
        code, data = picture_bytes(cell, plain, {})
        self.assertEqual((code, json.loads(data)["rounded"]), (1, {"drawing": rounded("w1", "w2"), "model": None}))

    def test_a_picture_without_the_cell_keeps_its_bytes(self) -> None:
        """Taken from the program before the cell was read (main c44cad3)."""
        drawing = table(walls=[wall("w1", 0), wall("w2", 3000)], doors=[door("d1", 1000, 0)],
                        windows=[window("n1", 2000, 3000)])
        kept = {"whole": ((drawing, drawing), "ebe1a26db20fda082d70b4757741515afa03302af3008c4ef68f24b09338e958"),
                "partial": ((incomplete(), two_walls()), "e7f68f5f469e5ef859c59188df913983f826b2df29f8e2dd848aa0db532f205a")}
        for name, (pair, expected) in kept.items():
            with self.subTest(case=name):
                code, data = picture_bytes(*pair)
                self.assertEqual((code, hashlib.sha256(data).hexdigest()), (0, expected))

    def test_the_help_text_says_what_the_cell_is(self) -> None:
        code, text = stdout_of(b"", ["-h"])
        self.assertEqual(code, 0)
        text = " ".join(text.split())
        for part in ('"rounded": {"walls":', '"max_shift_um": 1 to 500', "rejects the whole table"):
            self.assertIn(part, text)


class CrossingWalls(unittest.TestCase):
    """Walls can have one and the same middle (a cross, or one wall lying on another): each must find its own."""

    H = (18000, 20000, 22000, 20000)  # 4000 long, the middle at (20000, 20000)
    V = (20000, 19000, 20000, 21000)  # 2000 long, the same middle
    H30 = (17985, 20000, 22015, 20000)  # H, 30 mm longer about the same middle
    V70 = (20000, 18965, 20000, 21035)  # V, 70 mm longer about the same middle

    def go(self, drawn, built, shift=(0, 0)):
        """(pairs, unmatched in the drawing, unmatched in the model, offset numbers, length numbers) of the walls."""
        over = ({"walls": [seg_wall(f"w{n}", s) for n, s in enumerate(drawn, 1)]},
                {"walls": [seg_wall(f"m{n}", (s[0] + shift[0], s[1] + shift[1], s[2] + shift[0], s[3] + shift[1]))
                           for n, s in enumerate(built, 1)]})
        _code, report = run(*with_anchors(*over, shift=shift))
        walls, stats = walls_of(report), report["compare"]["stats"]["walls"]
        return (walls["pairs"], walls["items"]["drawing"]["unmatched"], walls["items"]["model"]["unmatched"],
                numbers(stats["offset"]), numbers(stats["length"]))

    def test_both_walls_of_a_cross_are_paired_in_any_order(self) -> None:
        # the lengths show who was paired with whom: the other way round they would differ by about 2000 mm
        for name, built in (("same order", (self.H30, self.V70)), ("turned", (self.V70, self.H30))):
            with self.subTest(order=name):
                self.assertEqual(self.go((self.H, self.V), built), (2, 0, 0, (2, 0, 0), (2, 50, 70)))

    def test_a_cross_with_one_wall_moved_a_little_keeps_each_wall(self) -> None:
        moved_h = (18000, 20005, 22000, 20005)
        for name, built in (("same order", (moved_h, self.V)), ("turned", (self.V, moved_h))):
            with self.subTest(order=name):
                self.assertEqual(self.go((self.H, self.V), built), (2, 0, 0, (2, 3, 5), (2, 0, 0)))

    def test_the_way_a_wall_is_written_and_the_shift_change_nothing(self) -> None:
        back = ((*self.V[2:], *self.V[:2]), (*self.H[2:], *self.H[:2]))
        self.assertEqual(self.go((self.H, self.V), back, shift=(1000, 500)), (2, 0, 0, (2, 0, 0), (2, 0, 0)))

    def test_walls_across_each_other_are_never_a_pair(self) -> None:
        cases = {
            "cross": (self.H, self.V),
            "slanted cross": ((19000, 19000, 21000, 21000), (19000, 21000, 21000, 19000)),
            "through wall and stem of a T": (self.H, (20000, 20000, 20000, 20800)),
            "the two walls of a corner": ((20000, 20000, 21000, 20000), (20000, 20000, 20000, 21000)),
        }
        for name, (drawn, built) in cases.items():
            with self.subTest(case=name):
                self.assertEqual(self.go((drawn,), (built,))[:3], (0, 1, 1))
                self.assertEqual(self.go((built,), (drawn,))[:3], (0, 1, 1))

    def test_a_missing_wall_of_a_cross_stays_unmatched(self) -> None:
        for name, kept in (("the upright one", self.V), ("the level one", self.H)):
            with self.subTest(kept=name):
                self.assertEqual(self.go((self.H, self.V), (kept,)), (1, 1, 0, (1, 0, 0), (1, 0, 0)))
                self.assertEqual(self.go((kept,), (self.H, self.V)), (1, 0, 1, (1, 0, 0), (1, 0, 0)))

    def test_the_edge_is_forty_five_degrees(self) -> None:
        level = (20000, 20000, 21000, 20000)
        self.assertEqual(self.go((level,), ((20000, 19500, 21000, 20500),))[0], 1)  # exactly 45 degrees
        self.assertEqual(self.go((level,), ((20000, 19499, 21000, 20501),))[0], 0)  # a little steeper

    def test_a_wall_whose_nearest_is_taken_does_not_move_on_to_a_farther_one(self) -> None:
        low, above, far = (20000, 20000, 22000, 20000), (20000, 20300, 22000, 20300), (20000, 20800, 22000, 20800)
        self.assertEqual(self.go((low, far), (low, above))[:3], (1, 1, 1))
        self.assertEqual(self.go((low, above), (low, far))[:3], (1, 1, 1))

    def test_of_two_equally_near_walls_the_free_one_is_taken(self) -> None:
        level = (20000, 21000, 21000, 21000)  # 100 mm from a long wall below it and from its own likeness above it
        above = (20000, 21100, 21000, 21100)  # that likeness belongs to the wall drawn exactly there
        below = (19000, 20900, 22000, 20900)
        self.assertEqual(self.go((above, level), (below, above))[:3], (2, 0, 0))
        self.assertEqual(self.go((below, above), (above, level))[:3], (2, 0, 0))

    def test_a_wall_that_a_later_one_is_nearer_to_is_not_taken_by_an_earlier_one(self) -> None:
        level = (20000, 21000, 21000, 21000)  # 300 mm from the model wall, and of its very length
        longer = (19000, 20800, 22000, 20800)  # listed after it, 100 mm from the model wall
        self.assertEqual(self.go((level, longer), ((20000, 20700, 21000, 20700),))[:4], (1, 1, 0, (1, 100, 100)))

    def test_the_places_of_the_alignment_are_listed_in_the_order_of_the_drawing(self) -> None:
        def widen(_drawing, model):
            model["doors"][0]["width_mm"] = K(1000)  # the first pair is now less alike than the other two

        _code, report = run(*with_anchors(mutate=widen))
        cause = {c["cause"]: c for c in report["unseen_causes"]}["align_used"]
        self.assertEqual(cause["scope"], ["drawing.doors#1", "model.doors#1", "drawing.doors#2", "model.doors#2",
                                          "drawing.doors#3", "model.doors#3"])

    def test_t_corner_and_four_arm_junctions_are_all_paired(self) -> None:
        walls = ((20000, 20000, 24000, 20000), (22000, 20000, 22000, 23000),  # a T: the stem ends on the through wall
                 (30000, 20000, 30800, 20000), (30000, 20000, 30000, 20800),  # a corner of two short walls
                 (40000, 20000, 41000, 20000), (40000, 20000, 39000, 20000),  # four walls end on one point
                 (40000, 20000, 40000, 21000), (40000, 20000, 40000, 19000))
        self.assertEqual(self.go(walls, walls[::-1]), (8, 0, 0, (8, 0, 0), (8, 0, 0)))

    def test_walls_on_top_of_each_other_are_all_paired(self) -> None:
        short = (19900, 20000, 20100, 20000)  # on H, about the same middle
        walls = (self.H, short, self.H, self.V, self.V)  # two of them drawn twice
        self.assertEqual(self.go(walls, walls[::-1]), (5, 0, 0, (5, 0, 0), (5, 0, 0)))

    def test_identical_tables_leave_no_wall_unmatched(self) -> None:
        pick = random.Random(67)  # a fixed seed: the same made-up tables on every run
        halves = ((500, 0), (0, 500), (1000, 0), (0, 1000), (500, 500), (500, -500), (500, 100), (100, 500), (0, 0))
        for trial in range(20):
            walls = []
            for _ in range(30):
                x, y = pick.choice((20000, 24000, 24001)), pick.choice((20000, 20001, 26000))
                dx, dy = pick.choice(halves)
                walls.append((x - dx, y - dy, x + dx, y + dy))
            built = [w if pick.random() < 0.5 else (*w[2:], *w[:2]) for w in pick.sample(walls, len(walls))]
            with self.subTest(trial=trial):
                self.assertEqual(self.go(walls, built), (30, 0, 0, (30, 0, 0), (30, 0, 0)))

    def test_doors_and_windows_on_one_place_are_all_paired(self) -> None:
        def pair_up(category, drawn, built):
            _code, report = run(*with_anchors({category: drawn}, {category: built}))
            found, stats = report["compare"]["categories"][category], report["compare"]["stats"][category]
            unmatched = [found["items"][side]["unmatched"] for side in ("drawing", "model")]
            return unmatched, numbers(stats["width"])

        low, high = door("d1", 20000, 20000, 800), door("d2", 20000, 20000, 1200)
        self.assertEqual(pair_up("doors", [low, high], [{**high, "id": "e1"}, {**low, "id": "e2"}])[0], [0, 0])
        self.assertEqual(pair_up("doors", [low, high], [{**high, "id": "e1"}, {**low, "id": "e2"}])[1][1:], (0, 0))
        unread = {**high, "width_mm": U}
        self.assertEqual(pair_up("doors", [low, unread], [{**unread, "id": "e1"}, {**low, "id": "e2"}]),
                         ([0, 0], (1, 0, 0)))
        twice = [window("n1", 20000, 20000), window("n2", 20000, 20000)]
        self.assertEqual(pair_up("windows", twice, [{**w, "id": f"e{n}"} for n, w in enumerate(twice, 1)])[0], [0, 0])

    @staticmethod
    def level(y, length):
        """A level wall of this length about the middle (20000, y)."""
        return (20000 - length // 2, y, 20000 + length // 2, y)

    def in_every_order(self, drawn, built, expected) -> None:
        for d_name, d in (("as listed", drawn), ("reversed", drawn[::-1])):
            for m_name, m in (("as listed", built), ("reversed", built[::-1])):
                with self.subTest(drawing=d_name, model=m_name):
                    self.assertEqual(self.go(d, m), expected)

    def test_likeness_never_costs_a_pair(self) -> None:
        # the two alike walls are 100 mm apart, but pairing them would leave the other two without a partner
        drawn = (self.level(20200, 1100), self.level(20000, 1000))
        built = (self.level(19900, 1200), self.level(20100, 1000))
        self.in_every_order(drawn, built, (2, 0, 0, (2, 100, 100), (2, 150, 200)))

    def test_the_order_of_the_lists_does_not_change_the_number_of_pairs(self) -> None:
        drawn = (self.level(20200, 1000), self.level(20000, 1000))
        built = (self.level(19900, 1000), self.level(20100, 1000))
        self.in_every_order(drawn, built, (2, 0, 0, (2, 100, 100), (2, 0, 0)))

    def test_doors_keep_the_most_pairs_too(self) -> None:
        def pair_up(drawn, built):
            _code, report = run(*with_anchors({"doors": drawn}, {"doors": built}))
            found, stats = report["compare"]["categories"]["doors"], report["compare"]["stats"]["doors"]
            return found["items"]["drawing"]["unmatched"], found["items"]["model"]["unmatched"], numbers(stats["width"])

        drawn = [door("d1", 20000, 20200, 1100), door("d2", 20000, 20000, 1000)]
        built = [door("e1", 20000, 19900, 1200), door("e2", 20000, 20100, 1000)]
        for d in (drawn, drawn[::-1]):
            for m in (built, built[::-1]):
                self.assertEqual(pair_up(d, m), (0, 0, (2, 150, 200)))

    def test_shuffled_tables_give_the_same_numbers(self) -> None:
        pick = random.Random(671)  # a fixed seed: the same made-up tables on every run
        for trial in range(25):
            sides = []
            for _side in range(2):
                walls = []
                for _ in range(pick.randint(3, 14)):
                    x, y = pick.choice((20000, 20100, 20200)), pick.choice((20000, 20100, 20200, 20300))
                    dx, dy = pick.choice(((500, 0), (600, 0), (0, 500), (500, 500), (500, -400), (0, 0)))
                    walls.append((x - dx, y - dy, x + dx, y + dy))
                sides.append(walls)
            first = self.go(*sides)
            for turn in range(3):
                drawn, built = (pick.sample(walls, len(walls)) for walls in sides)
                built = [w if pick.random() < 0.5 else (*w[2:], *w[:2]) for w in built]
                with self.subTest(trial=trial, turn=turn):
                    self.assertEqual(self.go(drawn, built), first)

    def test_a_long_row_of_equally_near_walls_is_paired_to_the_last_one(self) -> None:
        # drawn and model walls take turns, 100 mm apart; every drawn one is most like the model wall on its far side
        for count in (5, 100):  # a small group and one above the size that is searched exactly
            drawn = tuple(self.level(20100 + 200 * k, 1000 + 10 * k) for k in range(count))
            built = tuple(self.level(20000 + 200 * k, 990 + 10 * k) for k in range(count))
            with self.subTest(count=count):
                first = self.go(drawn, built)
                self.assertEqual(first[:4], (count, 0, 0, (count, 100, 100)))
                self.assertEqual(self.go(drawn[::-1], built[::-1]), first)

    def test_the_pairs_are_as_many_and_as_alike_as_any_choice(self) -> None:
        def every_matching(choices, a=0, taken=frozenset()):
            if a == len(choices):
                yield 0, 0
                return
            yield from every_matching(choices, a + 1, taken)
            for b, cost in choices[a].items():
                if b not in taken:
                    for found, total in every_matching(choices, a + 1, taken | {b}):
                        yield found + 1, total + cost

        def judge(choices):
            first: dict[int, int] = {}
            for a, found in enumerate(choices):  # any start will do: here the first free one of each
                for b in found:
                    if b not in first.values():
                        first[a] = b
                        break
            partner = mod.most_pairs(choices, first, time.monotonic() + 60)
            self.assertEqual(len(set(partner.values())), len(partner))
            self.assertTrue(all(b in choices[a] for a, b in partner.items()))
            return len(partner), sum(choices[a][b] for a, b in partner.items())

        pick = random.Random(672)
        for trial in range(300):
            width = pick.randint(1, 6)
            choices = [{b: pick.choice((0, 1, 2, 10, 50)) for b in pick.sample(range(width), pick.randint(0, width))}
                       for _ in range(pick.randint(1, 6))]
            most, least = max(every_matching(choices), key=lambda found: (found[0], -found[1]))
            with self.subTest(trial=trial):
                self.assertEqual(judge(choices), (most, least))
                with unittest.mock.patch.object(mod, "EXACT_GROUP", 1):  # the way of the big groups
                    self.assertEqual(judge(choices)[0], most)

    def test_the_end_a_wall_was_written_from_does_not_choose_between_two_alike(self) -> None:
        longer = (17950, 20000, 22050, 20000)  # as unlike H as the slanted one, but 100 mm longer
        slanted = (18000, 19950, 22000, 20050)
        first = self.go((self.H,), (longer, slanted))
        for built in ((longer, slanted), (slanted, longer)):
            for turned in ((), (0,), (1,), (0, 1)):
                written = tuple((*w[2:], *w[:2]) if n in turned else w for n, w in enumerate(built))
                with self.subTest(built=written):
                    self.assertEqual(self.go((self.H,), written), first)

    def test_unmatched_walls_are_listed_in_the_order_of_their_list(self) -> None:
        walls = [seg_wall("w1", (0, 30000, 1000, 30000)), seg_wall("w2", (0, 10000, 1000, 10000))]
        _code, report = run(*with_anchors({"walls": walls}))
        cause = {c["cause"]: c for c in report["unseen_causes"]}["unmatched"]
        self.assertEqual(cause["scope"], ["drawing.walls#1", "drawing.walls#2"])

    def test_a_big_group_is_grown_until_nothing_more_can_be_added(self) -> None:
        with unittest.mock.patch.object(mod, "EXACT_GROUP", 1):
            partner = mod.most_pairs([{0: 0, 1: 1}, {0: 0}], {}, time.monotonic() + 60)
        self.assertEqual(partner, {0: 1, 1: 0})

    def test_a_wall_of_no_length_has_no_direction_and_is_paired_with_any(self) -> None:
        point = (20000, 20000, 20000, 20000)
        for name, other in (("level", self.H), ("upright", self.V), ("slanted", (19000, 19000, 21000, 21000)),
                            ("of no length", point)):
            with self.subTest(other=name):
                self.assertEqual(self.go((point,), (other,))[:3], (1, 0, 0))
                self.assertEqual(self.go((other,), (point,))[:3], (1, 0, 0))

    def test_walls_that_cross_at_forty_five_degrees_are_a_pair(self) -> None:
        self.assertEqual(self.go((self.H,), ((19000, 19000, 21000, 21000),))[:3], (1, 0, 0))

    def test_the_help_text_says_where_the_direction_rule_ends(self) -> None:
        code, text = stdout_of(b"", ["-h"])
        self.assertEqual(code, 0)
        said = " ".join(text.split())
        for part in ("cross at more than 45 degrees", "a wall of no length has no direction", "as many pairs as"):
            self.assertIn(part, said)

    def test_the_help_text_says_that_walls_across_each_other_are_not_paired(self) -> None:
        code, text = stdout_of(b"", ["-h"])
        self.assertEqual(code, 0)
        self.assertIn("within 45 degrees", " ".join(text.split()))


def every_choice_the_rule_allows(drawn, built):
    """The wall rule read on its own and searched in full (small tables only): every (pairs, unmatched in the drawing,
    unmatched in the model, offset numbers, length numbers, names of the unmatched) a best choice of pairs can give."""
    ctx = decimal.Context(prec=60)

    def run_of(w):
        return w[2] - w[0], w[3] - w[1]

    def gap(a, b):  # the squared distance of the doubled middles
        return (a[0] + a[2] - b[0] - b[2]) ** 2 + (a[1] + a[3] - b[1] - b[3]) ** 2

    def ends(a, b):  # twice the sum of the squared distances of the ends, whichever way round
        return 2 * min(sum((p - q) ** 2 for p, q in zip(a, other)) for other in (b, (*b[2:], *b[:2])))

    def near_enough(a, b):
        (ux, uy), (vx, vy) = run_of(a), run_of(b)
        return gap(a, b) <= 2000 ** 2 and abs(ux * vx + uy * vy) >= abs(ux * vy - uy * vx)

    def aside(a, b):
        (ux, uy), (vx, vy) = run_of(a), run_of(b)
        squares = (ux * ux + uy * uy, vx * vx + vy * vy)
        return min(squares) > 0 and (ux * vy - uy * vx) ** 2 > 400 * max(squares)

    def nearest(a, others):
        found = [b for b in others if near_enough(a, b)]
        least = min((gap(a, b) for b in found), default=None)
        return [b for b in found if gap(a, b) == least]

    def takes(a, b, others):
        best = nearest(a, others)
        if not best:
            return False
        if gap(a, b) == gap(a, best[0]):
            return True
        if not all(aside(a, other) for other in best):
            return False
        farther = ctx.sqrt(decimal.Decimal(gap(a, b))) - ctx.sqrt(decimal.Decimal(gap(a, best[0])))
        return farther <= 40 and ends(a, b) < min(ends(a, other) for other in best)

    cost, added = {}, set()
    for i, a in enumerate(drawn):
        for j, b in enumerate(built):
            if not near_enough(a, b):
                continue
            mutual = b in nearest(a, built) and a in nearest(b, drawn)
            own = any(run_of(a)) and any(run_of(b)) and not aside(a, b) and takes(a, b, built) and takes(b, a, drawn)
            if mutual or own:
                cost[i, j] = ends(a, b)
                if not mutual:
                    added.add((i, j))
    # a pair counts as turned by the way its two walls run alone, wherever it came from; only in a set of walls joined
    # by candidates that holds an added one
    turned_pairs = set()
    waiting = set(cost)
    while waiting:
        group, left, right = [waiting.pop()], set(), set()
        for i, j in group:
            left.add(i)
            right.add(j)
            joined = {pair for pair in waiting if pair[0] in left or pair[1] in right}
            waiting -= joined
            group += joined
        if added.intersection(group):
            turned_pairs.update((i, j) for i, j in group if aside(drawn[i], built[j]))

    def choices(i, used):
        if i == len(drawn):
            yield ()
            return
        yield from choices(i + 1, used)
        for j in range(len(built)):
            if (i, j) in cost and j not in used:
                for rest in choices(i + 1, used | {j}):
                    yield ((i, j), *rest)

    def rank(chosen):
        return -len(chosen), len(turned_pairs.intersection(chosen)), sum(cost[pair] for pair in chosen)

    def numbers_of(squares):  # each value is the root of a square, or the difference of two, rounded up to a whole mm
        values = sorted(int(v.to_integral_value(rounding=decimal.ROUND_CEILING)) for v in squares)
        if not values:
            return 0, None, None
        middle = len(values) // 2
        median = values[middle] if len(values) % 2 else (values[middle - 1] + values[middle] + 1) // 2
        return len(values), median, values[-1]

    def length(w):
        (ux, uy) = run_of(w)
        return ctx.sqrt(decimal.Decimal(ux * ux + uy * uy))

    every = list(choices(0, frozenset()))
    best = min(map(rank, every))
    found = set()
    for chosen in (c for c in every if rank(c) == best):
        left = [f"drawing.walls#{i + 1}" for i in range(len(drawn)) if i not in {i for i, _j in chosen}]
        left += [f"model.walls#{j + 1}" for j in range(len(built)) if j not in {j for _i, j in chosen}]
        offsets = numbers_of(ctx.sqrt(decimal.Decimal(gap(drawn[i], built[j]))) / 2 for i, j in chosen)
        lengths = numbers_of(abs(length(drawn[i]) - length(built[j])) for i, j in chosen)
        found.add((len(chosen), len(drawn) - len(chosen), len(built) - len(chosen), offsets, lengths, frozenset(left)))
    return found


class SlantedWalls(unittest.TestCase):
    """Walls that cross at 45 degrees or less, with middles a few mm apart: the direction tells them apart, and it is
    asked only when every nearest candidate of a wall runs another way."""

    go = CrossingWalls.go
    MID = 20000

    @classmethod
    def at(cls, degrees, dy=0, length=6000, cx=None):
        """A wall of this length and slant about the middle (cx, 20000 + dy)."""
        cx = cls.MID if cx is None else cx
        hx, hy = (round(length / 2 * f(math.radians(degrees))) for f in (math.cos, math.sin))
        return (cx - hx, cls.MID + dy - hy, cx + hx, cls.MID + dy + hy)

    def test_a_slanted_cross_keeps_each_wall(self) -> None:
        for degrees in (1, 5, 15, 30, 45):
            for dy in (0, 1, 3, 5, 20):
                for length in (6000, 4000):
                    drawn = (self.at(0), self.at(degrees, dy, length))
                    built = (self.at(0, dy), self.at(degrees, 0, length))
                    expected = (2, 0, 0, (2, dy, dy), (2, 0, 0))
                    with self.subTest(degrees=degrees, dy=dy, length=length):
                        self.assertEqual(self.go(drawn, built), expected)
                        back = tuple((*w[2:], *w[:2]) for w in built[::-1])
                        self.assertEqual(self.go(drawn[::-1], back), expected)

    def test_a_missing_wall_of_a_slanted_cross_does_not_take_the_other_one(self) -> None:
        for degrees in (1, 5, 15, 30, 45):
            for dy in (1, 3, 5, 20):
                drawn, built = (self.at(0), self.at(degrees, dy)), (self.at(degrees, 0),)
                with self.subTest(degrees=degrees, dy=dy):
                    self.assertEqual(self.go(drawn, built), (1, 1, 0, (1, dy, dy), (1, 0, 0)))
                    self.assertEqual(self.go(built, drawn), (1, 0, 1, (1, dy, dy), (1, 0, 0)))

    def test_parallel_walls_a_few_mm_apart_are_paired_as_before(self) -> None:
        for apart in (1, 5, 10, 19, 20):
            here, up, down = self.at(0), self.at(0, apart), self.at(0, -apart)
            with self.subTest(apart=apart):  # one exact pair, never two pairs that are both off
                self.assertEqual(self.go((here, up), (here, down)), (1, 1, 1, (1, 0, 0), (1, 0, 0)))
                self.assertEqual(self.go((here, up), (here,)), (1, 1, 0, (1, 0, 0), (1, 0, 0)))
                self.assertEqual(self.go((here,), (here, up)), (1, 0, 1, (1, 0, 0), (1, 0, 0)))
                # a length that differs by a rounding step does not send a wall to its neighbour
                self.assertEqual(self.go((here, self.at(0, apart, 6002)), (self.at(0, 0, 6002), up)),
                                 (2, 0, 0, (2, 0, 0), (2, 2, 2)))

    def test_parallel_walls_with_the_alignment_on_one_of_them(self) -> None:
        def side(extra):
            segments = ((0, 0, 6000, 0), (8000, 0, 11000, 0), (0, 4000, 0, 7000), extra)
            return table(walls=[seg_wall(f"w{n}", s) for n, s in enumerate(segments, 1)])

        drawing, model = side((0, 10, 6000, 10)), side((0, -10, 6000, -10))
        refs = [{"category": "walls", "drawing": f"w{n}", "model": f"w{n}"} for n in (1, 2, 3)]
        _code, report = run(drawing, model, align(drawing, model, moved([(0, 0), (8000, 0), (0, 4000)], 0, 0), refs=refs))
        walls = walls_of(report)
        self.assertEqual((walls["pairs"], walls["pairs_on_alignment_points"],
                          walls["items"]["drawing"]["unmatched"], walls["items"]["model"]["unmatched"]), (3, 3, 1, 1))

    def test_the_likeness_is_asked_only_within_twenty_mm_of_the_nearest_and_inside_the_radius(self) -> None:
        level, turned = self.at(0), self.at(30)
        for name, dy_twice, offset in (("19.5", 39, 20), ("20", 40, 20), ("20.5", 41, 0)):
            y = self.MID + dy_twice // 2
            own = (17000, y, 23000, y + dy_twice % 2)
            with self.subTest(apart=name):
                self.assertEqual(self.go((level,), (turned, own))[3], (1, offset, offset))
        for name, near, far, offset in (("inside", 980, 1000, 1000), ("outside", 990, 1005, 990)):
            with self.subTest(radius=name):
                self.assertEqual(self.go((level,), (self.at(30, near), self.at(0, far)))[3], (1, offset, offset))

    def test_a_wall_is_turned_only_when_it_runs_more_than_twenty_mm_aside(self) -> None:
        level, own = self.at(0), self.at(0, 5)
        for name, aside, offset in (("20 mm", 20, 0), ("21 mm", 21, 5)):
            other = (17000, self.MID - aside // 2, 23000, self.MID - aside // 2 + aside)
            with self.subTest(aside=name):
                self.assertEqual(self.go((level,), (other, own))[3], (1, offset, offset))

    def test_a_wall_that_is_not_taken_back_keeps_its_nearest(self) -> None:
        # the upper drawn wall has the upper model wall for itself, so the lower one stays with the slanted wall it had
        self.assertEqual(self.go((self.at(0), self.at(0, 15)), (self.at(30), self.at(0, 15))),
                         (2, 0, 0, (2, 0, 0), (2, 1, 1)))

    def test_a_much_shorter_wall_does_not_draw_a_wall_away_from_a_slightly_turned_one(self) -> None:
        self.assertEqual(self.go((self.at(0),), (self.at(1), self.at(0, 15, 200)))[:4], (1, 0, 1, (1, 0, 0)))

    def test_a_wall_of_no_length_neither_moves_nor_is_left(self) -> None:
        point = (self.MID, self.MID, self.MID, self.MID)
        self.assertEqual(self.go((self.at(0),), (point, self.at(0, 3)))[:4], (1, 0, 1, (1, 0, 0)))
        self.assertEqual(self.go((point,), (self.at(30), self.at(0, 3)))[:4], (1, 0, 1, (1, 0, 0)))

    def test_many_walls_on_one_middle_each_find_their_own(self) -> None:
        for count in (5, 64, 65, 100):
            lengths = [3000 + 10 * k for k in range(count)]
            drawn = tuple(w for n in lengths for w in (self.at(0, 0, n), self.at(30, 3, n)))
            built = tuple(w for n in lengths for w in (self.at(0, 3, n), self.at(30, 0, n)))
            with self.subTest(count=count):
                self.assertEqual(self.go(drawn, built[::-1]), (2 * count, 0, 0, (2 * count, 3, 3), (2 * count, 0, 0)))

    def test_turned_walls_keep_their_pair_when_only_one_can_move(self) -> None:
        # several walls would rather have the one wall of their direction: the others must not be left without a partner
        for count in (2, 3, 65):
            drawn = [self.at(0)] * count
            built = [self.at(30)] * (count - 1) + [self.at(0, 10)]
            with self.subTest(count=count):
                self.assertEqual(self.go(drawn, built)[:3], (count, 0, 0))
                self.assertEqual(self.go(drawn, built[::-1])[:3], (count, 0, 0))

    def test_a_wall_seen_as_nearest_before_a_nearer_one_still_gets_its_own_direction(self) -> None:
        drawn = [(3286, 3984, 6750, 5984), (1996, 4977, 7996, 4977)]
        built = [(3291, 3974, 6753, 5978), (2009, 4998, 8009, 4986), (5089, 4886, 4877, 5098), (4822, 5007, 5120, 5033)]
        expected = (2, 0, 2, (2, 15, 20), (2, 1, 1))
        self.assertEqual(self.go(drawn, built), expected)
        self.assertEqual(self.go(drawn[::-1], built[::-1]), expected)

    def go_named(self, drawn, built):
        """go, and the names of the walls that were left without a partner."""
        over = ({"walls": [seg_wall(f"w{n}", s) for n, s in enumerate(drawn, 1)]},
                {"walls": [seg_wall(f"m{n}", s) for n, s in enumerate(built, 1)]})
        _code, report = run(*with_anchors(*over))
        left = [scope for cause in report["unseen_causes"] if cause["cause"] == "unmatched" for scope in cause["scope"]]
        return (*self.go(drawn, built), frozenset(left))

    def test_a_wall_refused_by_its_best_one_takes_the_next_one_that_accepts_it(self) -> None:
        # the lower drawn wall is closest to the upper model wall, which has its own partner; the one 15 mm below takes it
        drawn = (self.at(0), self.at(0, 10))
        built = (self.at(0, 10), self.at(0, -15), self.at(30))
        self.assertEqual(self.go_named(drawn, built), (2, 0, 1, (2, 8, 15), (2, 0, 0), frozenset({"model.walls#3"})))
        self.assertEqual(self.go_named(built, drawn), (2, 1, 0, (2, 8, 15), (2, 0, 0), frozenset({"drawing.walls#3"})))
        self.assertEqual(self.go(drawn[::-1], built[::-1]), (2, 0, 1, (2, 8, 15), (2, 0, 0)))

    def test_a_pair_of_one_direction_is_not_marked_down_for_where_the_other_candidate_came_from(self) -> None:
        # the level model wall and the level drawn wall of its length are nearest to each other; a longer drawn wall on
        # the turned pair takes the same model wall besides its own nearest: the equal lengths still go together
        drawn = (self.at(0), self.at(0, 20, 6100), self.at(30, 20))
        built = (self.at(0, 10), self.at(30, 20))
        self.assertEqual(self.go_named(drawn, built), (2, 1, 0, (2, 5, 10), (2, 0, 0), frozenset({"drawing.walls#2"})))
        self.assertEqual(self.go_named(built, drawn), (2, 0, 1, (2, 5, 10), (2, 0, 0), frozenset({"model.walls#2"})))
        back = tuple((*w[2:], *w[:2]) for w in built[::-1])
        self.assertEqual(self.go(drawn[::-1], back), (2, 1, 0, (2, 5, 10), (2, 0, 0)))

    def test_near_walls_of_other_lengths_with_turned_ones_match_a_full_search_of_the_rule(self) -> None:
        pick = random.Random(6903)  # a fixed seed: the same made-up tables on every run
        for trial in range(600):
            drawn, built = ([self.at(30, pick.choice((0, 20)), pick.choice((5900, 6000, 6000)))
                             if pick.random() < 0.35 else
                             self.at(0, pick.choice((0, 10, 20)), pick.choice((5900, 6000, 6100)))
                             for _ in range(pick.randint(1, 4))] for _side in range(2))
            with self.subTest(trial=trial, drawn=drawn, built=built):
                self.assertIn(self.go_named(drawn, built), every_choice_the_rule_allows(drawn, built))

    def test_small_tables_give_what_a_full_search_of_the_rule_gives(self) -> None:
        pick = random.Random(6902)  # a fixed seed: the same made-up tables on every run
        for trial in range(600):
            drawn, built = ([self.at(pick.choice((0, 0, 0, 1, 30, 45)), pick.choice((-15, 0, 5, 10, 20, 25)),
                                     pick.choice((4000, 6000, 6000)), pick.choice((20000, 20000, 20010)))
                             for _ in range(pick.randint(1, 4))] for _side in range(2))
            with self.subTest(trial=trial, drawn=drawn, built=built):
                self.assertIn(self.go_named(drawn, built), every_choice_the_rule_allows(drawn, built))

    def test_shuffled_slanted_tables_give_the_same_numbers(self) -> None:
        pick = random.Random(69)  # a fixed seed: the same made-up tables on every run
        for trial in range(40):
            sides = [[self.at(pick.choice((0, 1, 5, 30, 45)), pick.choice((0, 1, 3, 20, 21)),
                              pick.choice((4000, 4001, 6000)), pick.choice((20000, 20010, 20500)))
                      for _ in range(pick.randint(2, 12))] for _side in range(2)]
            first = self.go(*sides)
            for turn in range(3):
                drawn, built = (pick.sample(walls, len(walls)) for walls in sides)
                built = [w if pick.random() < 0.5 else (*w[2:], *w[:2]) for w in built]
                with self.subTest(trial=trial, turn=turn):
                    self.assertEqual(self.go(drawn, built), first)

    def test_the_note_and_the_help_say_that_the_angle_is_not_reported(self) -> None:
        _code, report = run(*with_anchors())
        self.assertIn("the angle between the two walls of a pair is not reported", report["compare"]["pairing_note"])
        said = " ".join(stdout_of(b"", ["-h"])[1].split())
        self.assertIn("the angle between the two walls of a pair is not reported", said)


if __name__ == "__main__":
    unittest.main()
