#!/usr/bin/env python3
"""plan_compare.py: compares two plan tables of the same shape and prints numbers (nothing is judged, written or sent).

One JSON object arrives on the standard input (nothing else is read, no file is opened, no argument is taken):

    {"drawing": <plan_evidence v1 table>, "model": <plan_evidence v1 table>, "plan_align": <alignment input>}

"drawing" is the table read from the drawing, "model" is the table read again from the 3D model. Both have the shape of
the plan_evidence v1 contract (unit mm, whole numbers only). "plan_align" says which points of the two tables are the same
place: {"floor": "1F", "drawing_digest": <hex>, "model_digest": <hex>, "points": [{"drawing": [x, y], "model": [x, y]}, ...]}.
The digests are printed in every answer ("digests"): they only tie the alignment input to this very pair of tables.
A point may also carry "refs": {"drawing": "walls:w1", "model": "walls:m1"} (category:id, walls doors or windows) naming the
element that stands at that point. Elements named by the alignment are left out of the numbers (the alignment was fitted on
them); when some point names no element, the difference numbers are held back ("stats": "held_points_not_linked").

What it does: reads the input strictly, checks the shape of both tables (all reasons are listed, never repeating a typed
text), stops with a closed reason when the floor, the units or the scale is unknown, checks the alignment (at least 3
points, the shift only: no scaling, no rotation, nothing is corrected) and, if all of that holds, pairs walls, doors and
windows of the aligned floor that lie next to each other (the nearest on both sides, within a start-value radius) and
prints how far apart the pairs are. Rooms are not compared. Every number is a HINT for a person, never a verdict or a block.

Exit code: 0 the comparison was made (state "compared", or "compared_empty" when there was nothing to pair); the number
0 only says the report is finished, it is not a pass. 1 the report is finished but nothing was compared (state
"stopped_unknown", "shape_invalid" or "align_rejected": the whole answer is UNKNOWN). 2 the input was refused (one short
JSON line with a fixed cause, nothing typed is repeated).

Uses only the standard library and no network. Opens no file and writes no file (not even compiled Python files).
All limits and thresholds below are START VALUES (estimates), printed again in every answer under "thresholds".
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # before any import below: this program must not leave a __pycache__ folder

import hashlib
import json
import math
import os
import re
import threading
import time
import unicodedata

PROGRAM_NAME = "plan_compare.py"
SCHEMA = 1
NOTICE = "hints only, never a verdict or a block"
EXIT_NOTE = "exit 0 only says that the report is finished"
ALIGN_NOTE = ("a gap of 20 mm or less is not caught by the alignment check; "
              "an accepted alignment does not mean that the two tables are aligned")

MAX_TABLE_BYTES = 262144
MAX_ALIGN_BYTES = 16384
MAX_STDIN_BYTES = 2 * MAX_TABLE_BYTES + MAX_ALIGN_BYTES
READ_SECONDS = 10
COMPUTE_SECONDS = 10
MAX_DEPTH = 9  # the table limit 8 plus the one level of the wrapping object
MAX_STRING = 64
MAX_ABS = 10 ** 9
MAX_DIGITS = 10
MAX_ITEMS = 1024
SCALE_MAX = 100000
OUTLINE_MIN, OUTLINE_MAX = 3, 64
MAX_ALIGN_POINTS = 64
MAX_SCOPE_LISTED = 50
MAX_OUTPUT_BYTES = 256 * 1024

# ---- start values (estimates, not pass lines); printed again under "thresholds" ----
ALIGN_RESIDUAL_MM = 20
ALIGN_MIN_PAIR_MM = 2000
MATCH_RADIUS_MM = 1000

TOP_REQUIRED = ("tool", "schema", "unit", "units_source", "scale", "floors", "walls", "rooms", "doors", "windows")
TOP_OPTIONAL = ("independent_sources",)
CATEGORIES = ("floors", "walls", "rooms", "doors", "windows")
ITEM_KEYS = {
    "floors": ("id", "level_mm"),
    "walls": ("id", "floor", "segment_mm", "thickness_mm"),
    "rooms": ("id", "floor", "outline_mm", "name", "use"),
    "doors": ("id", "floor", "position_mm", "width_mm", "wall_direction"),
    "windows": ("id", "floor", "position_mm", "width_mm", "wall_direction", "outward_deg"),
}
# the kind of value a measurement or description cell holds
CELL_KINDS = {
    "level_mm": ("int", -MAX_ABS, MAX_ABS), "thickness_mm": ("int", 1, MAX_ABS), "width_mm": ("int", 1, MAX_ABS),
    "outward_deg": ("int", 0, 359), "segment_mm": ("ints", 4, 0), "position_mm": ("ints", 2, 0),
    "outline_mm": ("poly", 0, 0), "name": ("text", 0, 0), "use": ("text", 0, 0), "wall_direction": ("dir", 0, 0),
}
CELL_STATES = ("known", "unknown", "not_in_key")
FLOOR_NAMES = ("B3", "B2", "B1", *(f"{n}F" for n in range(1, 31)), "M", "RF", "PH", "\uc625\ud0d1")
UNITS_SOURCES = ("confirmed", "header", "unknown")
ID_PATTERN = re.compile(r"[a-z0-9_-]{1,64}")
HEX64 = re.compile(r"[0-9a-f]{64}")
STOP_CODES = ("floor_unknown", "units_unknown", "scale_unknown")
SHAPE_CODES = ("FORMAT", "TOP_KEYS", "UNITS_SOURCE", "SCALE", "INDEPENDENT_TYPE", "CATEGORY_TYPE", "ITEM_KEYS",
               "ITEM_ID", "ID_DUP", "FLOOR_NAME", "FLOOR_DUP", "FLOOR_MIXED", "FLOOR_LEVEL", "FLOOR_REF", "CELL_FORM",
               "CELL_VALUE", "TEXT_FORM", "OUTLINE_SIZE")
ALIGN_REASONS = ("align_shape", "align_mismatch", "align_too_few", "align_duplicate", "align_points_too_close",
                 "align_collinear", "align_scale_anomaly", "align_residual_too_large")
REFUSALS = ("usage", "stdin_is_terminal", "stdin_empty", "stdin_timeout", "stdin_too_big", "encoding", "json_syntax",
            "duplicate_key", "depth", "string_too_long", "integer_form", "too_many_items", "input_shape", "table_too_big",
            "compute_timeout", "interrupted", "internal")
CAUSES = ("cell_unknown", "cell_absent", "unmatched", "other_floor", "align_used", "rooms_not_compared",
          "wall_reference_unknown", "no_door_window_height_in_contract", "stats_held", "independent_sources_unconfirmed")
COMPARED_CATEGORIES = ("walls", "doors", "windows")
UNSEEN_REASONS = ("measured_only", "unknown_value")

_stalled = False  # set when the standard input did not answer: the process must then end without waiting for it


class Refusal(Exception):
    """A refusal with a fixed cause code. No path or content is ever attached."""

    def __init__(self, cause: str) -> None:
        super().__init__(cause)
        self.cause = cause


# ---------------------------------------------------------------- reading: bytes, then text, then values

def read_bytes(stream) -> bytes:
    """Reads the whole input in pieces. The size limit is judged first, as soon as the bytes are there (a pipe that stays
    open after more than the limit has arrived is a too big input, not a silent one); silence is judged after READ_SECONDS."""
    global _stalled
    if getattr(stream, "isatty", lambda: False)():
        raise Refusal("stdin_is_terminal")
    box: dict = {"total": 0}
    pull = getattr(stream, "read1", None) or stream.read  # read1 gives what has arrived instead of waiting for a full piece

    def work() -> None:
        try:
            chunks = []
            while True:
                piece = pull(65536)
                if not piece:
                    break
                chunks.append(piece)
                box["total"] += len(piece)
                if box["total"] > MAX_STDIN_BYTES:
                    return
            box["data"] = b"".join(chunks)
        except Exception:  # noqa: BLE001 - a fixed cause below
            box["failed"] = True

    reader = threading.Thread(target=work, daemon=True)
    reader.start()
    end = time.monotonic() + READ_SECONDS
    while True:
        reader.join(0.02)
        if box["total"] > MAX_STDIN_BYTES:
            _stalled = reader.is_alive()
            raise Refusal("stdin_too_big")
        if not reader.is_alive():
            break
        if time.monotonic() > end:
            _stalled = True
            raise Refusal("stdin_timeout")
    if box.get("failed"):
        raise Refusal("internal")
    return box["data"]


BAD_TEXT_CHARS = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")


def decode(data: bytes) -> str:
    if not data:
        raise Refusal("stdin_empty")
    if data[:3] == b"\xef\xbb\xbf":
        raise Refusal("encoding")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Refusal("encoding") from None
    if BAD_TEXT_CHARS.search(text):
        raise Refusal("encoding")
    return text


def fold_key(key: str) -> str:
    """Two keys that look the same after this folding are the same key (a hidden duplicate)."""
    text = unicodedata.normalize("NFKC", key).lower()
    return "".join(ch for ch in text if not ch.isspace() and unicodedata.category(ch) != "Cf")


def scan_shape(text: str) -> tuple[int, list[tuple[int, int]]]:
    """Before parsing: the deepest nesting, and where each member value of the outer object starts and ends."""
    depth = peak = 0
    in_string = escaped = False
    start = None
    spans: list[tuple[int, int]] = []
    for pos, ch in enumerate(text):
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch in "{[":
            depth += 1
            peak = max(peak, depth)
        elif ch in "}]":
            if depth == 1 and ch == "}" and start is not None:
                spans.append((start, pos))
                start = None
            depth -= 1
        elif depth == 1 and ch == ":":
            start = pos + 1
        elif depth == 1 and ch == "," and start is not None:
            spans.append((start, pos))
            start = None
    return peak, spans


def members_hook(pairs: list) -> dict:
    """Called by the standard json module for every object: refuses a repeated key, also one that only looks the same."""
    result: dict = {}
    seen: set[str] = set()
    for key, value in pairs:
        if key == "__proto__":
            raise Refusal("json_syntax")
        folded = fold_key(key)
        if key in result or folded in seen:
            raise Refusal("duplicate_key")
        seen.add(folded)
        result[key] = value
    return result


def whole_number_hook(token: str) -> int:
    if token == "-0" or len(token.lstrip("-")) > MAX_DIGITS:
        raise Refusal("integer_form")
    return int(token)


def not_a_whole_number(_token: str):
    raise Refusal("integer_form")  # fractions, exponents, NaN and Infinity


def check_values(node) -> None:
    """After parsing (at most MAX_DEPTH levels deep): string length, item count, characters."""
    if isinstance(node, dict):
        for key, value in node.items():
            check_text(key)
            check_values(value)
    elif isinstance(node, list):
        if len(node) > MAX_ITEMS:
            raise Refusal("too_many_items")
        for value in node:
            check_values(value)
    elif isinstance(node, str):
        check_text(node)


def check_text(value: str) -> None:
    if len(value) > MAX_STRING:
        raise Refusal("string_too_long")
    if BAD_TEXT_CHARS.search(value) or any(0xD800 <= ord(ch) <= 0xDFFF for ch in value):
        raise Refusal("encoding")  # a lone half of a surrogate pair; a matching pair is one ordinary character


def parse_input(data: bytes) -> tuple[dict, dict[str, int]]:
    """Returns the wrapping object and the byte size of each of its three parts."""
    text = decode(data)
    peak, spans = scan_shape(text)
    if peak > MAX_DEPTH:
        raise Refusal("depth")
    try:
        root = json.loads(text, object_pairs_hook=members_hook, parse_int=whole_number_hook,
                          parse_float=not_a_whole_number, parse_constant=not_a_whole_number)
    except (ValueError, RecursionError):
        raise Refusal("json_syntax") from None
    if not isinstance(root, dict):
        raise Refusal("json_syntax")
    check_values(root)
    if sorted(root) != ["drawing", "model", "plan_align"]:
        raise Refusal("input_shape")
    if len(spans) != len(root):
        raise Refusal("internal")
    sizes = {name: len(text[a:b].strip(" \t\n\r").encode("utf-8")) for name, (a, b) in zip(root, spans, strict=True)}
    if sizes["drawing"] > MAX_TABLE_BYTES or sizes["model"] > MAX_TABLE_BYTES or sizes["plan_align"] > MAX_ALIGN_BYTES:
        raise Refusal("table_too_big")
    if not isinstance(root["drawing"], dict) or not isinstance(root["model"], dict):
        raise Refusal("input_shape")
    return root, sizes


# ---------------------------------------------------------------- the shape of one table (contract plan_evidence v1)

def is_int(value, low: int, high: int) -> bool:
    return type(value) is int and low <= value <= high


def text_ok(value: str) -> bool:
    text = unicodedata.normalize("NFKC", value)
    if len(text) > MAX_STRING or not text.strip():
        return False
    if any(unicodedata.category(ch)[0] == "C" or unicodedata.category(ch) in ("Zl", "Zp") for ch in text):
        return False
    return not (set(text) & set("/\\:~\u2044\u2215\u2216") or ".." in text)


def cell_problem(field: str, cell) -> str | None:
    """One cell: the code of its shape problem, or None."""
    if not isinstance(cell, dict) or cell.get("state") not in CELL_STATES or not isinstance(cell.get("state"), str):
        return "CELL_FORM"
    if cell["state"] != "known":
        return None if list(cell) == ["state"] else "CELL_FORM"  # unknown / not_in_key carry no value, no 0, no empty text
    if sorted(cell) != ["state", "value"]:
        return "CELL_FORM"
    value = cell["value"]
    kind, low, high = CELL_KINDS[field]
    if kind == "int":
        return None if is_int(value, low, high) else "CELL_VALUE"
    if kind == "ints":
        return None if is_number_list(value, low) else "CELL_VALUE"
    if kind == "dir":
        return None if value in ("x", "y") and isinstance(value, str) else "CELL_VALUE"
    if kind == "text":
        if not isinstance(value, str):
            return "CELL_VALUE"
        return None if text_ok(value) else "TEXT_FORM"
    if not isinstance(value, list):
        return "CELL_VALUE"
    if not OUTLINE_MIN <= len(value) <= OUTLINE_MAX:
        return "OUTLINE_SIZE"
    return None if all(is_number_list(point, 2) for point in value) else "CELL_VALUE"


def is_number_list(value, count: int) -> bool:
    return isinstance(value, list) and len(value) == count and all(is_int(v, -MAX_ABS, MAX_ABS) for v in value)


def floors_problem(floors) -> str | None:
    if not isinstance(floors, list):
        return "CATEGORY_TYPE"
    seen: set[str] = set()
    for entry in floors:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            return "ITEM_KEYS"
        name = entry["id"]
        if name != "?" and name not in FLOOR_NAMES:
            return "FLOOR_NAME"
        if name in seen:
            return "FLOOR_DUP"
        seen.add(name)
    if "?" in seen and len(floors) != 1:
        return "FLOOR_MIXED"  # "?" stands for a building with one physical floor, never next to a named floor
    return None


def judge(table: dict) -> tuple[list[tuple[str, str]], str | None]:
    """Returns the shape problems as (code, where) pairs in the fixed order and, only when there are none, the stop."""
    found: dict[str, list[str]] = {}

    def add(code: str, where: str = "top") -> None:
        places = found.setdefault(code, [])
        if where not in places:
            places.append(where)

    keys = list(table)
    if not (all(k in keys for k in TOP_REQUIRED) and all(k in TOP_REQUIRED + TOP_OPTIONAL for k in keys)):
        add("TOP_KEYS")
    if (("tool" in table and table["tool"] != "plan_evidence") or ("schema" in table and not is_int(table["schema"], 1, 1))
            or ("unit" in table and table["unit"] != "mm")):
        add("FORMAT")
    source, scale = table.get("units_source"), table.get("scale")
    if "units_source" in table and not (isinstance(source, str) and source in UNITS_SOURCES):
        add("UNITS_SOURCE")
    if "scale" in table and not (is_int(scale, 1, SCALE_MAX) or scale == "unknown" and isinstance(scale, str)):
        add("SCALE")
    if "independent_sources" in table and not isinstance(table["independent_sources"], bool):
        add("INDEPENDENT_TYPE")
    floors = table.get("floors")
    floors_bad = floors_problem(floors)
    floor_ids = {f["id"] for f in floors} if floors_bad is None else set()
    any_item_unknown_floor = False
    for category in CATEGORIES:
        if category not in table:
            continue
        items = table[category]
        if not isinstance(items, list):
            add("CATEGORY_TYPE", category)
            continue
        ids: set[str] = set()
        for item in items:
            if not isinstance(item, dict) or sorted(item) != sorted(ITEM_KEYS[category]):
                add("ITEM_KEYS", category)
                continue
            if category != "floors":
                item_id = item["id"]
                if not isinstance(item_id, str) or not ID_PATTERN.fullmatch(item_id):
                    add("ITEM_ID", category)
                elif item_id in ids:
                    add("ID_DUP", category)
                else:
                    ids.add(item_id)
                floor = item["floor"]
                if not isinstance(floor, str):
                    add("FLOOR_REF", category)
                elif floor == "?":
                    any_item_unknown_floor = True
                elif floors_bad is None and floor not in floor_ids:
                    add("FLOOR_REF", category)
            for field in ITEM_KEYS[category]:
                if field not in ("id", "floor"):
                    problem = cell_problem(field, item[field])
                    if problem:
                        add(problem, category)
            if category == "floors" and item["id"] == "?" and item["level_mm"] != {"state": "unknown"}:
                add("FLOOR_LEVEL", "floors")
    if floors_bad is not None and "floors" in table:
        add(floors_bad, "floors")
    stop = None
    if not found:
        if "?" in floor_ids or any_item_unknown_floor:
            stop = STOP_CODES[0]
        elif table["units_source"] == "unknown":
            stop = STOP_CODES[1]
        elif isinstance(table["scale"], str):
            stop = STOP_CODES[2]
    return [(code, where) for code in SHAPE_CODES for where in found.get(code, [])], stop


def digest_of(table: dict) -> str:
    return hashlib.sha256(json.dumps(table, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


# ---------------------------------------------------------------- whole-number arithmetic

def rounded_mean(values: list[int]) -> int:
    """The mean of whole numbers as a whole number: exact, then half away from zero."""
    total, count = sum(values), len(values)
    quotient = (2 * abs(total) + count) // (2 * count)
    return -quotient if total < 0 else quotient


def nearest_root(square: int) -> int:
    """The whole number nearest to sqrt(square / 4); call it with 4 * s for sqrt(s), with the doubled square for halves."""
    return (math.isqrt(square) + 1) // 2


def ceil_root(square: int) -> int:
    root = math.isqrt(square)
    return root if root * root == square else root + 1


def spread_exceeds(near_square: int, far_square: int, limit: int) -> bool:
    """True when |sqrt(near) - sqrt(far)| > limit, decided with whole numbers only."""
    low, high = sorted((near_square, far_square))
    gap = high - low - limit * limit
    return gap > 0 and gap * gap > 4 * limit * limit * low


def median_of(values: list[int]) -> int:
    ordered = sorted(values)
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle] + 1) // 2


# ---------------------------------------------------------------- the alignment input

REF_FORM = re.compile(r"(walls|doors|windows):([a-z0-9_-]{1,64})")


def ref_spots(category: str, item: dict) -> list[tuple[int, int]]:
    """The places of an element that an alignment point may name: both ends and the middle of a wall, the place of a door or window."""
    cell = item["segment_mm"] if category == "walls" else item["position_mm"]
    if cell["state"] != "known":
        return []
    value = cell["value"]
    if category != "walls":
        return [(value[0], value[1])]
    spots = [(value[0], value[1]), (value[2], value[3])]
    if (value[0] + value[2]) % 2 == 0 and (value[1] + value[3]) % 2 == 0:
        spots.append(((value[0] + value[2]) // 2, (value[1] + value[3]) // 2))
    return spots


def check_align(align, tables: dict[str, dict], digests: dict[str, str]):
    """Returns (reason, numbers, linked). reason is None when the alignment holds. linked: the elements that the
    alignment points name, per table, as (category, id); they are left out of the comparison."""
    linked: dict[str, set] = {"drawing": set(), "model": set()}
    if not (isinstance(align, dict) and sorted(align) == ["drawing_digest", "floor", "model_digest", "points"]
            and isinstance(align["floor"], str) and isinstance(align["points"], list)
            and len(align["points"]) <= MAX_ALIGN_POINTS
            and all(isinstance(align[k], str) and HEX64.fullmatch(align[k]) for k in ("drawing_digest", "model_digest"))):
        return "align_shape", None, linked
    points, refs = [], []
    for entry in align["points"]:
        if not (isinstance(entry, dict) and sorted(entry) in (["drawing", "model"], ["drawing", "model", "refs"])
                and is_number_list(entry["drawing"], 2) and is_number_list(entry["model"], 2)):
            return "align_shape", None, linked
        ref = entry.get("refs")
        if "refs" in entry and not (isinstance(ref, dict) and sorted(ref) == ["drawing", "model"]
                                    and all(isinstance(ref[s], str) and REF_FORM.fullmatch(ref[s]) for s in ref)):
            return "align_shape", None, linked
        points.append((tuple(entry["drawing"]), tuple(entry["model"])))
        refs.append(ref)
    floor = align["floor"]
    if (floor not in FLOOR_NAMES or any(floor not in {f["id"] for f in t["floors"]} for t in tables.values())
            or align["drawing_digest"] != digests["drawing"] or align["model_digest"] != digests["model"]):
        return "align_mismatch", None, linked
    for side, name in ((0, "drawing"), (1, "model")):
        for point, ref in zip(points, refs, strict=True):
            if ref is None:
                continue
            category, ident = REF_FORM.fullmatch(ref[name]).groups()
            found = [i for i in tables[name][category] if i["id"] == ident and i["floor"] == floor]
            if not found or point[side] not in ref_spots(category, found[0]):
                return "align_mismatch", None, linked  # a name that is not there, or not at the place of the point
            linked[name].add((category, ident))
    if len(points) < 3:
        return "align_too_few", None, linked
    for side in (0, 1):
        spots = [p[side] for p in points]
        if len(set(spots)) != len(spots):
            return "align_duplicate", None, linked
    pairs = [(a, b) for a in range(len(points)) for b in range(a + 1, len(points))]
    minimum = ALIGN_MIN_PAIR_MM ** 2

    def square(side: int, a: int, b: int) -> int:
        return sum((points[a][side][k] - points[b][side][k]) ** 2 for k in (0, 1))

    if any(square(side, a, b) < minimum for side in (0, 1) for a, b in pairs):
        return "align_points_too_close", None, linked
    for side in (0, 1):
        first, second = points[0][side], points[1][side]
        if all((second[0] - first[0]) * (p[side][1] - first[1]) == (second[1] - first[1]) * (p[side][0] - first[0])
               for p in points):
            return "align_collinear", None, linked
    if any(spread_exceeds(square(0, a, b), square(1, a, b), ALIGN_RESIDUAL_MM) for a, b in pairs):
        return "align_scale_anomaly", None, linked
    shift = tuple(rounded_mean([m[k] - d[k] for d, m in points]) for k in (0, 1))
    worst = max((m[0] - d[0] - shift[0]) ** 2 + (m[1] - d[1] - shift[1]) ** 2 for d, m in points)
    numbers = {"floor": floor, "points_used": len(points), "points_linked": sum(1 for r in refs if r is not None),
               "shift_mm": list(shift), "residual_mm": ceil_root(worst)}
    if worst > ALIGN_RESIDUAL_MM ** 2:
        return "align_residual_too_large", numbers, linked
    return None, numbers, linked


# ---------------------------------------------------------------- pairing and the numbers

def check_time(deadline: float) -> None:
    if time.monotonic() > deadline:
        raise Refusal("compute_timeout")


def compare_category(category: str, tables: dict[str, dict], floor: str, shift: tuple[int, int], deadline: float,
                     causes: dict[str, list[str]], linked: dict[str, set], held: bool) -> dict:
    field = "segment_mm" if category == "walls" else "position_mm"
    usable: dict[str, list] = {}
    counts: dict = {}
    for name in ("drawing", "model"):
        items = tables[name][category]
        counts[name] = {"items": len(items), "other_floor": 0, "align_used": 0, "cell_unknown": 0, "cell_absent": 0}
        usable[name] = []
        for index, item in enumerate(items, 1):
            if index % 64 == 0:
                check_time(deadline)
            scope = f"{name}.{category}#{index}"
            if item["floor"] != floor:
                cause = "other_floor"
            elif (category, item["id"]) in linked[name]:
                cause = "align_used"  # the alignment was fitted on this element: it cannot also be a sample of the gap
            elif item[field]["state"] == "unknown":
                cause = "cell_unknown"
            elif item[field]["state"] == "not_in_key":
                cause = "cell_absent"
            else:
                value = item[field]["value"]
                spot = (value[0] + value[2], value[1] + value[3]) if category == "walls" else (2 * value[0], 2 * value[1])
                if name == "model":
                    spot = (spot[0] - 2 * shift[0], spot[1] - 2 * shift[1])  # the shift is applied once, to the model side
                usable[name].append((index, item, spot))
                continue
            counts[name][cause] += 1
            causes[cause].append(scope)
    check_time(deadline)
    drawn, built = usable["drawing"], usable["model"]
    best_d: list = [None] * len(drawn)
    best_m: list = [None] * len(built)
    for a, (_, _, (ax, ay)) in enumerate(drawn):
        check_time(deadline)
        for b, (_, _, (bx, by)) in enumerate(built):
            gap = (ax - bx) ** 2 + (ay - by) ** 2
            if best_d[a] is None or gap < best_d[a][0]:
                best_d[a] = (gap, b)
            if best_m[b] is None or gap < best_m[b][0]:
                best_m[b] = (gap, a)
    offsets: list[int] = []
    sizes: list[int] = []
    paired_d: set[int] = set()
    paired_m: set[int] = set()
    width_unread = 0
    for a, nearest in enumerate(best_d):
        if nearest is None or best_m[nearest[1]][1] != a or nearest[0] > (2 * MATCH_RADIUS_MM) ** 2:
            continue
        b = nearest[1]
        paired_d.add(a)
        paired_m.add(b)
        offsets.append(nearest_root(nearest[0]))
        first, second = drawn[a][1], built[b][1]
        if category == "walls":
            lengths = []
            for wall in (first, second):
                x1, y1, x2, y2 = wall["segment_mm"]["value"]
                lengths.append(nearest_root(4 * ((x2 - x1) ** 2 + (y2 - y1) ** 2)))
            sizes.append(abs(lengths[0] - lengths[1]))
        else:
            widths = []
            for name, entry, index in (("drawing", first, drawn[a][0]), ("model", second, built[b][0])):
                state = entry["width_mm"]["state"]
                if state == "known":
                    widths.append(entry["width_mm"]["value"])
                else:
                    cause = "cell_unknown" if state == "unknown" else "cell_absent"
                    causes[cause].append(f"{name}.{category}#{index}")
            if len(widths) == 2:
                sizes.append(abs(widths[0] - widths[1]))
            else:
                width_unread += 1
    for name, entries, paired in (("drawing", drawn, paired_d), ("model", built, paired_m)):
        left = [entries[n][0] for n in range(len(entries)) if n not in paired]
        counts[name]["unmatched"] = len(left)
        counts[name]["paired"] = len(paired)
        causes["unmatched"].extend(f"{name}.{category}#{index}" for index in left)
    check_time(deadline)
    result = {"pairs": len(offsets), "items": {name: counts[name] for name in ("drawing", "model")}}
    if held:  # the alignment points are not tied to elements: no sample can be called independent of the fit
        result["offset_mm"] = None
        result["length_diff_mm" if category == "walls" else "width_diff_mm"] = None
    else:
        result["offset_mm"] = {"median": median_of(offsets), "max": max(offsets)} if offsets else None
        result["length_diff_mm" if category == "walls" else "width_diff_mm"] = (
            {"median": median_of(sizes), "max": max(sizes)} if sizes else None)
    if category != "walls":
        result["width_not_compared"] = width_unread
    return result


ALWAYS = ("wall_reference_unknown", "no_door_window_height_in_contract", "independent_sources_unconfirmed")


def unseen_numbers(causes: dict[str, list[str]], tables: dict[str, dict], held: bool) -> tuple[list[dict], int]:
    causes["rooms_not_compared"] = [f"{name}.rooms#{i}" for name in ("drawing", "model")
                                    for i in range(1, len(tables[name]["rooms"]) + 1)]
    listed, total = [], 0
    for cause in CAUSES:
        scopes = causes.get(cause, [])
        if cause in ALWAYS or (cause == "stats_held" and held):
            count = 1
        else:
            count = len(scopes)
        if not count:
            continue
        total += count
        listed.append({"cause": cause, "count": count, "scope": scopes[:MAX_SCOPE_LISTED],
                       "scope_truncated": len(scopes) > MAX_SCOPE_LISTED})
    return listed, total


# ---------------------------------------------------------------- the report

def table_facts(table: dict) -> dict:
    return {"units_source": table["units_source"], "units_trust": "low" if table["units_source"] == "header" else
            ("none" if table["units_source"] == "unknown" else "confirmed"), "scale": table["scale"],
            "scale_use": "display_only", "items": {c: len(table[c]) for c in CATEGORIES}}


def unseen_sheet(measured: bool, unknown_sides: set[str]) -> dict:
    """One line per producer of numbers: input 1 is the drawing table, input 2 the model table. A side that has cells
    nobody read (or that was not compared at all) is "not checked", never "measured"."""
    items = []
    for ident, what, side in ((1, "drawing", "drawing"), (2, "other", "model")):
        read = measured and side not in unknown_sides
        items.append({"id": ident, "what": what, "reason": "measured_only" if read else "unknown_value",
                      "how": "measured_only" if read else "not_checked"})
    return {"schema": 1, "unseen_total": len(items), "unreviewed_total": None, "contradictions_total": 0,
            "coverage": "incomplete", "unseen_items": items}


def build_report(state: str, sizes: dict, digests: dict, **extra) -> dict:
    measured = state in ("compared", "compared_empty")
    causes = extra.pop("unseen_causes", [])
    total = extra.pop("unseen_total", None)
    unknown_sides = {s.split(".")[0] for c in causes if c["cause"] in ("cell_unknown", "cell_absent") for s in c["scope"]}
    if extra.pop("held", False):
        unknown_sides = {"drawing", "model"}
    report = {
        "schema": SCHEMA, "tool": "plan_compare", "command": "compare", "state": state, "human_review_required": True,
        "notice": NOTICE, "exit_note": EXIT_NOTE,
        "inputs": [{"id": 1, "role": "drawing", "bytes": sizes["drawing"]}, {"id": 2, "role": "model", "bytes": sizes["model"]},
                   {"id": 3, "role": "plan_align", "bytes": sizes["plan_align"]}],
        "digests": digests,
        "independent_sources": False,  # never raised from the input: "not confirmed as independent", not "the same source"
        "unconfirmed_total": total if measured else None,
        "summary": (f"unconfirmed {total} remain, check before use" if measured
                    else "nothing was compared: everything stays unconfirmed, check before use"),
        "unseen_causes": causes,
        "unseen_report": unseen_sheet(measured, unknown_sides),
        "thresholds": {"align_residual_mm": ALIGN_RESIDUAL_MM, "align_min_pair_mm": ALIGN_MIN_PAIR_MM,
                       "match_radius_mm": MATCH_RADIUS_MM, "max_stdin_bytes": MAX_STDIN_BYTES,
                       "read_seconds": READ_SECONDS, "compute_seconds": COMPUTE_SECONDS},
        "limits": ["rooms_not_compared", "wall_reference_plane_unknown", "no_door_window_height_in_contract",
                   "independent_sources_unconfirmed", "thresholds_are_start_values", "scale_is_display_only"],
    }
    report.update(extra)
    return report


def compare(root: dict, sizes: dict) -> tuple[dict, int]:
    deadline = time.monotonic() + COMPUTE_SECONDS  # from the first step on, not from the pairing
    tables = {"drawing": root["drawing"], "model": root["model"]}
    digests = {name: digest_of(table) for name, table in tables.items()}
    verdicts = {name: judge(table) for name, table in tables.items()}
    check_time(deadline)
    if any(problems for problems, _ in verdicts.values()):
        reasons = {name: [{"code": code, "where": where} for code, where in problems] for name, (problems, _) in verdicts.items()}
        report, code = build_report("shape_invalid", sizes, digests, reasons=reasons), 1
    else:
        stops = {name: stop for name, (_, stop) in verdicts.items() if stop}
        facts = {name: table_facts(table) for name, table in tables.items()}
        if stops:
            chosen = next(code for code in STOP_CODES if code in stops.values())
            listed = sorted(name for name, stop in stops.items() if stop == chosen)
            report, code = build_report("stopped_unknown", sizes, digests, stop={"reason": chosen, "tables": listed},
                                        tables=facts), 1
        else:
            report, code = compare_aligned(root, sizes, tables, digests, facts, deadline)
    check_time(deadline)  # after the last piece of work too
    return report, code


def compare_aligned(root: dict, sizes: dict, tables: dict, digests: dict, facts: dict, deadline: float):
    reason, numbers, linked = check_align(root["plan_align"], tables, digests)
    check_time(deadline)
    if reason:
        return build_report("align_rejected", sizes, digests, align={"reason": reason, "note": ALIGN_NOTE, "numbers": numbers},
                            tables=facts), 1
    held = numbers["points_linked"] != numbers["points_used"]
    causes: dict[str, list[str]] = {cause: [] for cause in CAUSES}
    results = {category: compare_category(category, tables, numbers["floor"], tuple(numbers["shift_mm"]), deadline, causes,
                                          linked, held)
               for category in COMPARED_CATEGORIES}
    pairs_total = sum(r["pairs"] for r in results.values())
    empty = None
    if not pairs_total:
        emptied = any(not any(tables[name][c] for c in ("walls", "rooms", "doors", "windows")) for name in tables)
        empty = "table_empty" if emptied else "no_pairs"
    listed, total = unseen_numbers(causes, tables, held)
    extra = {"align": {"reason": None, "note": ALIGN_NOTE, "numbers": numbers}, "tables": facts,
             "compare": {"floor": numbers["floor"], "pairs_total": pairs_total, "categories": results,
                         "stats": "held_points_not_linked" if held else "reported", "empty_reason": empty},
             "unseen_causes": listed, "unseen_total": total, "held": held}
    return build_report("compared" if pairs_total else "compared_empty", sizes, digests, **extra), 0


def emit(report: dict) -> None:
    text = json.dumps(report, sort_keys=True)  # ASCII only
    if len(text) > MAX_OUTPUT_BYTES:
        raise Refusal("internal")
    sys.stdout.write(text + "\n")
    sys.stdout.flush()


def refuse(cause: str) -> int:
    emit({"schema": SCHEMA, "tool": "plan_compare", "command": "compare", "error": "input_rejected", "cause": cause})
    return 2


def main(argv: list[str] | None = None, stream=None) -> int:
    words = list(sys.argv[1:] if argv is None else argv)
    if words in (["-h"], ["--help"]):
        sys.stdout.write(__doc__)
        return 0
    try:
        if words:
            raise Refusal("usage")
        data = read_bytes(sys.stdin.buffer if stream is None else stream)
        root, sizes = parse_input(data)
        report, code = compare(root, sizes)
        emit(report)
        return code
    except Refusal as refusal:
        return refuse(refusal.cause)
    except KeyboardInterrupt:
        return refuse("interrupted")
    except Exception:  # noqa: BLE001 - one fixed answer: no text of the failure can reach the screen
        return refuse("internal")


if __name__ == "__main__":
    result = main()
    if _stalled:  # a reader thread is still waiting for the input: do not wait for it at the end of the process
        sys.stdout.flush()
        os._exit(result)
    raise SystemExit(result)
