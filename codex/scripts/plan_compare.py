#!/usr/bin/env python3
"""plan_compare.py: compares two plan tables of the same shape and prints numbers (nothing is judged, written or sent).

One JSON object arrives on the standard input (nothing else is read and no file is opened; the only arguments are -h,
--help and --picture):

    {"drawing": <plan_evidence v1 table>, "model": <plan_evidence v1 table>, "plan_align": <alignment input>}

"drawing" is the table read from the drawing, "model" is the table read again from the 3D model. Both have the shape of
the plan_evidence v1 contract (unit mm, whole numbers only). A table of an incomplete reading has "schema": 2 and a
"coverage" that says for each category "complete", "partial" (only what was read) or "unread" (unknown, never 0).
"plan_align" says which points of the two tables are the same
place: {"floor": "1F", "drawing_digest": <hex>, "model_digest": <hex>, "points": [{"drawing": [x, y], "model": [x, y],
"refs": {"category": "walls", "drawing": <id>, "model": <id>}}, ...]}. A point's "refs" names the element of each table
that the point sits on (the end of a wall, the position of a door or window); the point must lie exactly there.
The digests are printed in every finished report (exit 0 and 1, "digests"), not in the help text and not in a refusal
(exit 2): they only tie the alignment input to this very pair of tables.

What it does: reads the input strictly, checks the shape of both tables (all reasons are listed, never repeating a typed
text), stops with a closed reason when the floor, the units or the scale is unknown, checks the alignment (at least 3
points, the shift only: no scaling, no rotation, nothing is corrected) and, if all of that holds, pairs walls, doors and
windows of the aligned floor that lie next to each other (the nearest on both sides, within a start-value radius). Two
walls are candidates only when their lines are within 45 degrees of each other (exactly 45 included), so walls that cross
at more than 45 degrees are not paired; a wall of no length has no direction and may be paired with any. Two walls run
another way when they part by more than 20 mm sideways over the shorter one. A wall whose nearest candidates all run
another way may also take a wall of its own direction that is at most 20 mm farther, when the ends of that one lie closer
to its own ends and that one takes it back; it takes that one before a turned one, unless that would give fewer pairs;
the angle between the two walls of a pair is not reported, so a turned wall can look close. Where several candidates are equally near, as many pairs as they allow are made, then the most alike (walls: run and length; doors,
windows: width; in a competing group of more than 64 on one side the most alike are only tried first); the order of the
tables' lists does not decide how many pairs there are or what numbers they give. It
prints how many are paired and how many are not, with a list of what stays unconfirmed. Rooms are not compared. For the
pairs it also prints whole-number differences (offset, wall length, door and window width: how many, the median and the
largest, in mm). A pair that stands on an alignment point (one side of it is an element of a point, or shares its place)
is not a sample: it is counted and listed. When every point does not name its elements in both tables, or a named
element has no known place, the differences are not given and the reason is printed. The pairs are nearest neighbours, not
known counterparts. Every number is a HINT for a person, never a verdict or a block.

With the one argument --picture the same input is checked in the same way and, instead of the numbers, an SVG picture of
the two tables is printed on the standard output: the drawing red and thick, the model blue and thin on top of it, moved
by the accepted shift, both at the same scale. Walls are lines, doors circles, windows squares. Kind, width, direction and
thickness are not shown, rooms are not drawn, nothing is paired and no text, name or id is in the picture. The four places
in the top band stand for walls, doors, windows and the alignment, in this order: a cross means that one side did not read
that category (nothing of it is drawn), a circle that it was read in part, a bar in the fourth place that the alignment
points do not all name their elements in both tables (or a named element has no known place). A yellow frame means that
something of the floor was left out. A picture is not a result of a comparison and not a pass. Without a picture the exit
code is 1: the report of the normal mode when no comparison can be made, or one fixed line ("no_picture",
"nothing_to_draw") when one side has nothing to draw. It is 2 also when the picture could not be sent. An answer that was
cut off while it was sent (a picture, a report or a refusal) is followed by nothing more.

To keep a picture, in this order:
1. In a folder outside the folder of the drawing and 3D model data, make a new temporary file by exclusive creation and
   send the picture into it.
2. Go on only after exit code 0, and only when the whole file parses as XML and ends with </svg>.
3. Publish it under the new name in a way that fails when that name already exists (a hard link does). Looking first
   whether the name exists is not enough: a file made in between would be replaced.
If a step fails, delete only the temporary file.

A door may carry "door_type" (hinged or sliding with its basis, or unknown): its form is checked, it is never compared,
and the report says so.

A table may carry, at its top, "rounded": {"walls": [wall ids], "max_shift_um": 1 to 500}: some wall coordinates or thicknesses were
rounded to whole millimetres before the table was made. Each id is listed once and names a wall of that table whose
segment_mm is known; any other form rejects the whole table. It changes no number and no limit of the comparison and it
does not show in the picture. A report on two well-formed tables copies it as typed for both sides (null for a side
without it); a person should check those walls.

When a table is incomplete (schema 2) the answer is schema 2: the state of a made comparison is "compared_partial", it
says which categories were compared, read in part or not compared, gives no total number of pairs, copies the coverage and
carries "baseline_use": "withheld" (it is not to be kept as a baseline). A category that one side did not read is not paired.

Exit code: 0 the comparison was made (state "compared", "compared_partial", or "compared_empty" when there was nothing
to pair); the number 0 only says the report is finished, it is not a pass. 1 the report is finished but nothing was compared (state
"stopped_unknown", "shape_invalid" or "align_rejected": the whole answer is UNKNOWN). 2 the input was refused (one short
JSON line with a fixed cause, nothing typed is repeated).

Uses only the standard library and no network. Opens no file and writes no file (not even compiled Python files).
The six values printed in every finished report under "thresholds" (align_residual_mm, align_min_pair_mm,
match_radius_mm, max_stdin_bytes, read_seconds, compute_seconds) are START VALUES (estimates); they are not printed in the
help text or in a refusal. The other limits (the size of each table and of the alignment input, the depth, the length of a
text, the number of items, the size of the answer) are fixed in the program and are not printed.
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
INCOMPLETE_SCHEMA = 2  # a table of an incomplete reading, and every report made with one
COVERAGE_VALUES = ("complete", "partial", "unread")
INCOMPLETE_NOTE = "incomplete input: only what was read, not the whole drawing"
INCOMPLETE_PAIR_NOTE = "; with an incomplete table the counterpart of an unmatched element may be unread"
NOTICE = "hints only, never a verdict or a block"
EXIT_NOTE = "exit 0 only says that the report is finished"
ALIGN_NOTE = ("a gap of 20 mm or less is not caught by the alignment check; "
              "an accepted alignment does not mean that the two tables are aligned")

MAX_TABLE_BYTES = 262144
MAX_ALIGN_BYTES = 24576
OUTER_JSON_BYTES = 1024  # the wrapping object itself (its three names, the colons, commas and any white space around the parts)
MAX_STDIN_BYTES = 2 * MAX_TABLE_BYTES + MAX_ALIGN_BYTES + OUTER_JSON_BYTES
READ_SECONDS = 10
COMPUTE_SECONDS = 10
MAX_DEPTH = 9  # the table limit 8 plus the one level of the wrapping object
MAX_STRING = 64
MAX_ABS = 10 ** 9
MAX_DIGITS = 10
MAX_ITEMS = 1024
EXACT_GROUP = 64  # up to this many on each side of a competing group, the most alike of all choices is searched
TURNED_COST = 1 << 80  # added for a pair of walls that run another way: more than all other costs of a group together
SCALE_MAX = 100000
OUTLINE_MIN, OUTLINE_MAX = 3, 64
MAX_ALIGN_POINTS = 64
MAX_SCOPE_LISTED = 50
MAX_OUTPUT_BYTES = 256 * 1024
MAX_PICTURE_BYTES = 512 * 1024

# ---- start values (estimates, not pass lines); the first three are printed under "thresholds" ----
ALIGN_RESIDUAL_MM = 20
ALIGN_MIN_PAIR_MM = 2000
MATCH_RADIUS_MM = 1000

TOP_REQUIRED = ("tool", "schema", "unit", "units_source", "scale", "floors", "walls", "rooms", "doors", "windows")
TOP_OPTIONAL = ("independent_sources", "rounded")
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
DOOR_TYPES = ("hinged", "sliding")  # "door_type": the one optional cell, of a door only; accepted and never compared
DOOR_TYPE_BASES = ("drawing", "user")
ROUNDED_MAX_UM = 500  # "rounded": the largest shift a table may declare (less than half a millimetre, rounded up)
FLOOR_NAMES = ("B3", "B2", "B1", *(f"{n}F" for n in range(1, 31)), "M", "RF", "PH", "\uc625\ud0d1")
UNITS_SOURCES = ("confirmed", "header", "unknown")
ID_PATTERN = re.compile(r"[a-z0-9_-]{1,64}")
HEX64 = re.compile(r"[0-9a-f]{64}")
STOP_CODES = ("floor_unknown", "units_unknown", "scale_unknown")
SHAPE_CODES = ("FORMAT", "TOP_KEYS", "UNITS_SOURCE", "SCALE", "INDEPENDENT_TYPE", "CATEGORY_TYPE", "ITEM_KEYS",
               "ITEM_ID", "ID_DUP", "FLOOR_NAME", "FLOOR_DUP", "FLOOR_MIXED", "FLOOR_LEVEL", "FLOOR_REF", "CELL_FORM",
               "CELL_VALUE", "TEXT_FORM", "OUTLINE_SIZE", "COVERAGE", "ROUNDED")
ALIGN_REASONS = ("align_shape", "align_mismatch", "align_too_few", "align_duplicate", "align_points_too_close",
                 "align_collinear", "align_scale_anomaly", "align_residual_too_large")
REFUSALS = ("usage", "stdin_is_terminal", "stdin_empty", "stdin_timeout", "stdin_too_big", "encoding", "json_syntax",
            "duplicate_key", "depth", "string_too_long", "integer_form", "too_many_items", "input_shape", "table_too_big",
            "compute_timeout", "interrupted", "internal")
CAUSES = ("cell_unknown", "cell_absent", "width_not_compared", "unmatched", "align_used", "other_floor",
          "rooms_not_compared", "stats_withheld", "wall_reference_unknown", "no_door_window_height_in_contract",
          "independent_sources_unconfirmed", "category_not_read", "category_partly_read", "other_side_not_read")
REF_KEYS = ("category", "drawing", "model")
STATS_WITHHELD = ("align_refs_missing", "align_refs_unverifiable")
PAIR_NOTE = (f"pairs are nearest neighbours within {MATCH_RADIUS_MM} mm, not known counterparts; a wrong neighbour can "
             "be paired and a real counterpart farther away can stay unmatched; the angle between the two walls of a pair "
             "is not reported, so a turned wall can look close")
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
            box["finished"] = time.monotonic()  # when the end of the input was seen, judged against the same limit below
        except Exception:  # noqa: BLE001 - a fixed cause below
            box["failed"] = True

    end = time.monotonic() + READ_SECONDS  # before the reader starts: the time is counted from the first byte asked for
    reader = threading.Thread(target=work, daemon=True)
    reader.start()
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
    if box["finished"] > end:  # the end came in time for the loop above only by a race: late is late
        raise Refusal("stdin_timeout")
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


def door_type_problem(cell) -> str | None:
    """The "door_type" cell: unknown alone, or known with a listed value and a listed basis. No "not_in_key"."""
    if cell == {"state": "unknown"}:
        return None
    if not isinstance(cell, dict) or sorted(cell) != ["basis", "state", "value"] or cell["state"] != "known":
        return "CELL_FORM"
    return None if cell["value"] in DOOR_TYPES and cell["basis"] in DOOR_TYPE_BASES else "CELL_VALUE"


def has_door_type(table: dict) -> bool:
    doors = table.get("doors")
    return isinstance(doors, list) and any(isinstance(door, dict) and "door_type" in door for door in doors)


def rounded_ok(table: dict) -> bool:
    """The "rounded" cell: exactly the two keys; the walls are walls of this very table with a known place, each once."""
    cell, walls = table["rounded"], table.get("walls")
    if not isinstance(cell, dict) or sorted(cell) != ["max_shift_um", "walls"] or not isinstance(walls, list):
        return False
    named = cell["walls"]
    if not is_int(cell["max_shift_um"], 1, ROUNDED_MAX_UM) or not isinstance(named, list) or not named:
        return False
    placed = {wall["id"] for wall in walls
              if isinstance(wall, dict) and isinstance(wall.get("id"), str) and ID_PATTERN.fullmatch(wall["id"])
              and isinstance(wall.get("segment_mm"), dict) and wall["segment_mm"].get("state") == "known"}
    # only an id that passed the id form can be listed, so a copy of the cell never carries another text
    return all(isinstance(name, str) and name in placed for name in named) and len(set(named)) == len(named)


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


def is_incomplete(table: dict) -> bool:
    return is_int(table.get("schema"), INCOMPLETE_SCHEMA, INCOMPLETE_SCHEMA)


def coverage_form_ok(coverage) -> bool:
    """Exactly the five categories, each with one of the three words. Only such a coverage is ever copied into an answer."""
    return (isinstance(coverage, dict) and sorted(coverage) == sorted(CATEGORIES)
            and all(isinstance(value, str) and value in COVERAGE_VALUES for value in coverage.values()))


def coverage_places(table: dict) -> list[str]:
    """Where the coverage of an incomplete table breaks the contract (empty when it does not)."""
    coverage = table.get("coverage")
    if not coverage_form_ok(coverage):
        return ["top"]
    places = ["top"] if all(value == "complete" for value in coverage.values()) else []  # nothing incomplete: schema 1
    for category in CATEGORIES:
        items = table.get(category)
        if not isinstance(items, list):
            continue  # said by CATEGORY_TYPE or TOP_KEYS
        value = coverage[category]
        wrong = value == "unread" and bool(items) or value == "partial" and not items
        if category == "floors":
            wrong = value != "complete"
        elif category == "walls":  # read in part at least, with a wall whose place is known
            wrong = value == "unread" or not any(
                isinstance(wall, dict) and isinstance(wall.get("segment_mm"), dict)
                and wall["segment_mm"].get("state") == "known" for wall in items)
        if wrong:
            places.append(category)
    return places


def judge(table: dict) -> tuple[list[tuple[str, str]], str | None]:
    """Returns the shape problems as (code, where) pairs in the fixed order and, only when there are none, the stop."""
    found: dict[str, list[str]] = {}

    def add(code: str, where: str = "top") -> None:
        places = found.setdefault(code, [])
        if where not in places:
            places.append(where)

    keys = list(table)
    incomplete = is_incomplete(table)
    allowed = TOP_REQUIRED + TOP_OPTIONAL + (("coverage",) if incomplete else ())
    if not (all(k in keys for k in TOP_REQUIRED) and all(k in allowed for k in keys)):
        add("TOP_KEYS")
    if (("tool" in table and table["tool"] != "plan_evidence")
            or ("schema" in table and not is_int(table["schema"], SCHEMA, INCOMPLETE_SCHEMA))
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
        optional = ("door_type",) if category == "doors" else ()
        for item in items:
            if not isinstance(item, dict) or sorted(k for k in item if k not in optional) != sorted(ITEM_KEYS[category]):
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
            if "door_type" in item:  # only a door gets this far with it
                problem = door_type_problem(item["door_type"])
                if problem:
                    add(problem, category)
            if category == "floors" and item["id"] == "?" and item["level_mm"] != {"state": "unknown"}:
                add("FLOOR_LEVEL", "floors")
    if floors_bad is not None and "floors" in table:
        add(floors_bad, "floors")
    if incomplete:
        for where in coverage_places(table):
            add("COVERAGE", where)
    if "rounded" in table and not rounded_ok(table):
        add("ROUNDED")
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


def ceil_root(square: int) -> int:
    root = math.isqrt(square)
    return root if root * root == square else root + 1


def spread_exceeds(near_square: int, far_square: int, limit: int) -> bool:
    """True when |sqrt(near) - sqrt(far)| > limit, decided with whole numbers only."""
    low, high = sorted((near_square, far_square))
    gap = high - low - limit * limit
    return gap > 0 and gap * gap > 4 * limit * limit * low



# ---------------------------------------------------------------- the alignment input

def refs_form_ok(refs) -> bool:
    """The form of the optional "refs" of one point: only the three known names, a known category, ids of the contract
    form. A name that is simply absent is not a form problem (see check_refs)."""
    if not isinstance(refs, dict) or not set(refs) <= set(REF_KEYS):
        return False
    if "category" in refs and not (isinstance(refs["category"], str) and refs["category"] in COMPARED_CATEGORIES):
        return False
    return all(isinstance(refs[k], str) and ID_PATTERN.fullmatch(refs[k]) for k in ("drawing", "model") if k in refs)


def element_corners(category: str, item: dict) -> set[tuple[int, int]] | None:
    """The places of an element that an alignment point can sit on (the ends of a wall, the position of a door or a
    window), or None when the cell is not known."""
    cell = item["segment_mm" if category == "walls" else "position_mm"]
    if cell["state"] != "known":
        return None
    value = cell["value"]
    return {(value[0], value[1]), (value[2], value[3])} if category == "walls" else {(value[0], value[1])}


def check_refs(points: list, refs_list: list, floor: str, tables: dict[str, dict]) -> tuple[str | None, str | None]:
    """Returns (reason, withheld). A reference that is given and wrong is a mismatch (the alignment is rejected); a
    reference that is absent, one-sided or on a cell nobody read does not reject the alignment, it only means that the
    difference numbers cannot be given (withheld), because the elements the alignment stands on are not all known."""
    missing = unverifiable = False
    seen: dict[str, set[tuple[str, str]]] = {"drawing": set(), "model": set()}
    for (drawn, built), refs in zip(points, refs_list, strict=True):
        if refs is None or "category" not in refs:
            missing = True
            continue
        category = refs["category"]
        for side, spot in (("drawing", drawn), ("model", built)):
            if side not in refs:
                missing = True  # the other side is not named: only the numbers are withheld, what is named is checked
                continue
            item = next((it for it in tables[side][category] if it["id"] == refs[side]), None)
            if item is None or item["floor"] != floor or (category, refs[side]) in seen[side]:
                return "align_mismatch", None
            seen[side].add((category, refs[side]))
            corners = element_corners(category, item)
            if corners is None:
                unverifiable = True
            elif spot not in corners:
                return "align_mismatch", None
    return None, "align_refs_missing" if missing else ("align_refs_unverifiable" if unverifiable else None)


def check_align(align, tables: dict[str, dict], digests: dict[str, str]):
    """Returns (reason, numbers, withheld). reason is None when the alignment holds; withheld is why the difference
    numbers cannot be given although it holds (or None)."""
    if not (isinstance(align, dict) and sorted(align) == ["drawing_digest", "floor", "model_digest", "points"]
            and isinstance(align["floor"], str) and isinstance(align["points"], list)
            and len(align["points"]) <= MAX_ALIGN_POINTS
            and all(isinstance(align[k], str) and HEX64.fullmatch(align[k]) for k in ("drawing_digest", "model_digest"))):
        return "align_shape", None, None
    points, refs_list = [], []
    for entry in align["points"]:
        if not (isinstance(entry, dict) and set(entry) in ({"drawing", "model"}, {"drawing", "model", "refs"})
                and is_number_list(entry["drawing"], 2) and is_number_list(entry["model"], 2)
                and ("refs" not in entry or refs_form_ok(entry["refs"]))):
            return "align_shape", None, None
        points.append((tuple(entry["drawing"]), tuple(entry["model"])))
        refs_list.append(entry.get("refs"))
    floor = align["floor"]
    if (floor not in FLOOR_NAMES or any(floor not in {f["id"] for f in t["floors"]} for t in tables.values())
            or align["drawing_digest"] != digests["drawing"] or align["model_digest"] != digests["model"]):
        return "align_mismatch", None, None
    reason, withheld = check_refs(points, refs_list, floor, tables)
    if reason:
        return reason, None, None
    if len(points) < 3:
        return "align_too_few", None, None
    for side in (0, 1):
        spots = [p[side] for p in points]
        if len(set(spots)) != len(spots):
            return "align_duplicate", None, None
    pairs = [(a, b) for a in range(len(points)) for b in range(a + 1, len(points))]
    minimum = ALIGN_MIN_PAIR_MM ** 2

    def square(side: int, a: int, b: int) -> int:
        return sum((points[a][side][k] - points[b][side][k]) ** 2 for k in (0, 1))

    if any(square(side, a, b) < minimum for side in (0, 1) for a, b in pairs):
        return "align_points_too_close", None, None
    for side in (0, 1):
        first, second = points[0][side], points[1][side]
        if all((second[0] - first[0]) * (p[side][1] - first[1]) == (second[1] - first[1]) * (p[side][0] - first[0])
               for p in points):
            return "align_collinear", None, None
    if any(spread_exceeds(square(0, a, b), square(1, a, b), ALIGN_RESIDUAL_MM) for a, b in pairs):
        return "align_scale_anomaly", None, None
    shift = tuple(rounded_mean([m[k] - d[k] for d, m in points]) for k in (0, 1))
    worst = max((m[0] - d[0] - shift[0]) ** 2 + (m[1] - d[1] - shift[1]) ** 2 for d, m in points)
    numbers = {"floor": floor, "points_used": len(points), "shift_mm": list(shift), "residual_mm": ceil_root(worst)}
    if worst > ALIGN_RESIDUAL_MM ** 2:
        return "align_residual_too_large", numbers, None
    return None, numbers, withheld


# ---------------------------------------------------------------- pairing and the numbers

def check_time(deadline: float) -> None:
    if time.monotonic() > deadline:
        raise Refusal("compute_timeout")


def pair_numbers(category: str, drawn_entry: tuple, built_entry: tuple, gap: int) -> dict[str, int | None]:
    """The whole-number differences of one pair: the offset (the distance of the two middles or positions, the gap is the
    squared distance of the doubled places, rounded up to a whole mm), the length of a wall, the width of a door or window."""
    numbers: dict[str, int | None] = {"offset": ceil_root((gap + 3) // 4)}
    if category == "walls":
        near, far = drawn_entry[3], built_entry[3]
        low, high = 0, ceil_root(max(near, far)) + 1  # the smallest k that |sqrt(near) - sqrt(far)| > k is false for
        while low < high:
            mid = (low + high) // 2
            if spread_exceeds(near, far, mid):
                low = mid + 1
            else:
                high = mid
        numbers["length"] = low
    else:
        known = drawn_entry[3] is not None and built_entry[3] is not None
        numbers["width"] = abs(built_entry[3] - drawn_entry[3]) if known else None
    return numbers


def summary_of(values: list[int]) -> dict:
    if not values:
        return {"n": 0, "median": None, "max": None}
    ordered = sorted(values)
    middle = len(ordered) // 2
    median = ordered[middle] if len(ordered) % 2 else rounded_mean(ordered[middle - 1:middle + 1])
    return {"n": len(ordered), "median": median, "max": ordered[-1]}


def lines_agree(drawn_line: tuple, built_line: tuple) -> bool:
    """True when two walls run within 45 degrees of each other, whichever way each was written (whole numbers only). A
    wall of no length has no direction and agrees with any."""
    (ax, ay), (bx, by) = drawn_line, built_line
    return abs(ax * bx + ay * by) >= abs(ax * by - ay * bx)


def unlikeness(category: str, drawn_entry: tuple, built_entry: tuple) -> int:
    """How unlike two candidates are, to choose among equally near ones (walls with one middle, doors on one place): the
    smaller, the more alike in run and length (walls) or width (doors, windows; a width read on one side only is last)."""
    if category == "walls":
        (ax, ay), (bx, by) = drawn_entry[4], built_entry[4]
        return min((ax - bx) ** 2 + (ay - by) ** 2, (ax + bx) ** 2 + (ay + by) ** 2)
    drawn_width, built_width = drawn_entry[3], built_entry[3]
    if drawn_width is None or built_width is None:
        return 0 if drawn_width is built_width else 2 * MAX_ABS
    return abs(drawn_width - built_width)


def runs_aside(first: tuple, second: tuple) -> bool:
    """True when two walls with a length run another way: over the shorter one they part by more than ALIGN_RESIDUAL_MM
    (whole numbers only). A wall of no length runs no way."""
    (ax, ay), (bx, by) = first, second
    shorter, longer = sorted((ax * ax + ay * ay, bx * bx + by * by))
    return shorter > 0 and (ax * by - ay * bx) ** 2 > ALIGN_RESIDUAL_MM ** 2 * longer


def doubled_gap(first: tuple, second: tuple) -> int:
    """The squared distance of the doubled places of two elements (walls: of their middles)."""
    (ax, ay), (bx, by) = first[1], second[1]
    return (ax - bx) ** 2 + (ay - by) ** 2


def takes(entry: tuple, other: tuple, gap: int, nearest: int, turned: bool, alike: int) -> bool:
    """Whether a wall takes another wall of its own direction, as far as this wall goes: that one is one of its nearest,
    or every nearest one runs another way and that one is at most ALIGN_RESIDUAL_MM farther, with ends that lie closer to
    its own than those of every nearest one (gap + unlikeness is twice the sum of the squared distances of the ends)."""
    if not turned:
        return gap == nearest
    return (not spread_exceeds(nearest, gap, 2 * ALIGN_RESIDUAL_MM)
            and gap + unlikeness("walls", entry, other) < nearest + alike)


def own_way_candidates(entries: tuple, nearest: tuple, turned: tuple, alike: tuple, deadline: float) -> set[int]:
    """The candidates besides the nearest ones, each as drawn place * number of built walls + built place: two walls of
    one direction, within the radius, that each take the other. Both conditions are read from the two walls and their own
    nearest ones only, never from who was chosen for whom. entries, nearest (the gap), turned (every nearest one runs
    another way) and alike (the smallest unlikeness among the nearest) are given for the drawing and the model."""
    found: set[int] = set()
    width = len(entries[1])
    for side in (0, 1):
        if not any(turned[side]):  # doors and windows have no line and never turn
            continue
        answers: dict[tuple, list] = {}  # walls that say the same get the same answer: it is searched once
        others = [(n, other) for n, other in enumerate(entries[1 - side])  # a turned drawn wall was searched already
                  if any(other[4]) and not (side and turned[0][n])]
        for place, entry in enumerate(entries[side]):
            if not turned[side][place]:
                continue
            check_time(deadline)
            asked = (entry[1], entry[4], nearest[side][place], alike[side][place])
            if asked not in answers:
                answers[asked] = [
                    n for n, other in others
                    if (gap := doubled_gap(entry, other)) <= (2 * MATCH_RADIUS_MM) ** 2
                    and lines_agree(entry[4], other[4]) and not runs_aside(entry[4], other[4])
                    and takes(entry, other, gap, nearest[side][place], True, alike[side][place])
                    and takes(other, entry, gap, nearest[1 - side][n], turned[1 - side][n], alike[1 - side][n])]
            found.update(n * width + place if side else place * width + n for n in answers[asked])
    return found


def content_order(entry: tuple) -> tuple:
    """Orders usable elements by what they say, not by their place in the list (a wall written from either end is one)."""
    _index, spot, anchored, extra, line = entry
    run = () if line is None else max(line, (-line[0], -line[1]))
    return spot, run, extra is None, extra or 0, anchored


def competing_groups(choices: list):
    """The sets of elements that compete for partners through shared candidates, as (drawn places, built places)."""
    owners: dict[int, list[int]] = {}
    for a, found in enumerate(choices):
        for b in found:
            owners.setdefault(b, []).append(a)
    seen: set[int] = set()
    for start, found in enumerate(choices):
        if not found or start in seen:
            continue
        seen.add(start)
        drawn, built, waiting = [start], set(), [start]
        while waiting:
            for b in choices[waiting.pop()]:
                if b not in built:
                    built.add(b)
                    for a in owners[b]:
                        if a not in seen:
                            seen.add(a)
                            drawn.append(a)
                            waiting.append(a)
        yield sorted(drawn), sorted(built)


def pair_exactly(choices: list, drawn: list, built: list, deadline: float) -> dict[int, int]:
    """The most pairs of one group and, among all such choices, the smallest sum of unlikeness (the assignment method with
    potentials; two that are no candidates cost more than all real candidates together)."""
    turned = len(drawn) > len(built)  # the shorter side makes the rows
    rows, columns = (built, drawn) if turned else (drawn, built)
    barred = (max(max(choices[a].values()) for a in drawn) + 1) * (len(rows) + 1)
    cost = [[choices[c].get(r, barred) if turned else choices[r].get(c, barred) for c in columns] for r in rows]
    width = len(columns)
    row_part, column_part = [0] * (len(rows) + 1), [0] * (width + 1)
    holder, way = [0] * (width + 1), [0] * (width + 1)  # holder: the row (from 1) that has each column (from 1)
    for row in range(1, len(rows) + 1):
        check_time(deadline)
        holder[0], column = row, 0
        slack, used = [None] * (width + 1), [False] * (width + 1)
        while holder[column]:
            used[column] = True
            current, step, following = holder[column], None, 0
            for j in range(1, width + 1):
                if used[j]:
                    continue
                reduced = cost[current - 1][j - 1] - row_part[current] - column_part[j]
                if slack[j] is None or reduced < slack[j]:
                    slack[j], way[j] = reduced, column
                if step is None or slack[j] < step:
                    step, following = slack[j], j
            for j in range(width + 1):
                if used[j]:
                    row_part[holder[j]] += step
                    column_part[j] -= step
                elif slack[j] is not None:
                    slack[j] -= step
            column = following
        while column:
            holder[column] = holder[way[column]]
            column = way[column]
    found: dict[int, int] = {}
    for j in range(width):
        row = holder[j + 1]
        if row and cost[row - 1][j] < barred:
            a, b = (columns[j], rows[row - 1]) if turned else (rows[row - 1], columns[j])
            found[a] = b
    return found


def grow_pairs(choices: list, drawn: list, partner: dict, deadline: float) -> None:
    """Adds pairs to partner ({drawn: built}) until no chain of exchanges in this group gives one more (augmenting paths,
    without recursion). Nobody who has a partner is left without one."""
    holder = {b: a for a, b in partner.items()}
    grew = True
    while grew:
        grew = False
        tried: set[int] = set()
        for start in drawn:
            if start in partner:
                continue
            check_time(deadline)
            walk, taken = [(start, iter(choices[start]))], []
            while walk:
                b = next((b for b in walk[-1][1] if b not in tried), None)
                if b is None:
                    walk.pop()
                    if taken:
                        taken.pop()
                    continue
                tried.add(b)
                taken.append(b)
                if b not in holder:
                    for (a, _rest), to in zip(walk, taken):
                        partner[a] = to
                        holder[to] = a
                    grew = True
                    break
                walk.append((holder[b], iter(choices[holder[b]])))


def most_pairs(choices: list, partner: dict, deadline: float) -> dict[int, int]:
    """choices[a] is {b: cost}, the most alike (smallest cost) first; partner is a first choice {a: b} made in that order. Gives as
    many pairs as the candidates allow and, in a group of up to EXACT_GROUP on each side, the most alike of all such
    choices. A bigger group keeps its first choice and only adds what that lacks."""
    for drawn, built in competing_groups(choices):
        check_time(deadline)
        if max(len(drawn), len(built)) <= EXACT_GROUP:
            for a in drawn:
                partner.pop(a, None)
            partner.update(pair_exactly(choices, drawn, built, deadline))
        else:
            grow_pairs(choices, drawn, partner, deadline)
    return partner


def compare_category(category: str, tables: dict[str, dict], floor: str, shift: tuple[int, int], deadline: float,
                     causes: dict[str, list[str]], anchors: dict[str, set]) -> tuple[dict, dict]:
    """Pairs the elements of one category, counts them and gives the differences of the pairs that do not stand on an
    alignment point. The pairs are made first, on every usable element; the elements of the alignment points are only
    marked afterwards (taking them away first would pair their neighbours differently). Returns (counts, differences)."""
    field = "segment_mm" if category == "walls" else "position_mm"
    usable: dict[str, list] = {}
    counts: dict = {}
    for name in ("drawing", "model"):
        items = tables[name][category]
        counts[name] = {"items": len(items), "other_floor": 0, "cell_unknown": 0, "cell_absent": 0}
        usable[name] = []
        for index, item in enumerate(items, 1):
            if index % 64 == 0:
                check_time(deadline)
            scope = f"{name}.{category}#{index}"
            if item["floor"] != floor:
                cause = "other_floor"
            else:
                if category != "walls" and item["width_mm"]["state"] != "known":
                    causes["width_not_compared"].append(scope)
                if item[field]["state"] == "unknown":
                    cause = "cell_unknown"
                elif item[field]["state"] == "not_in_key":
                    cause = "cell_absent"
                else:
                    value = item[field]["value"]
                    line = None
                    if category == "walls":
                        spot = (value[0] + value[2], value[1] + value[3])
                        line = (value[2] - value[0], value[3] - value[1])
                        extra = line[0] ** 2 + line[1] ** 2  # the squared length
                    else:
                        spot = (2 * value[0], 2 * value[1])
                        cell = item["width_mm"]
                        extra = cell["value"] if cell["state"] == "known" else None
                    anchored = any(corner in anchors[name] for corner in element_corners(category, item))
                    if name == "model":
                        spot = (spot[0] - 2 * shift[0], spot[1] - 2 * shift[1])  # the shift is applied once, to the model side
                    usable[name].append((index, spot, anchored, extra, line))
                    continue
            counts[name][cause] += 1
            causes[cause].append(scope)
    check_time(deadline)
    drawn, built = (sorted(usable[name], key=content_order) for name in ("drawing", "model"))
    best_d: list = [None] * len(drawn)  # the (doubled, squared) distance to the nearest candidate of each one
    best_m: list = [None] * len(built)
    radius = (2 * MATCH_RADIUS_MM) ** 2  # the places are doubled, so are the distances
    total = len(drawn) * len(built)
    walls = category == "walls"
    turned_d, turned_m = [False] * len(drawn), [False] * len(built)  # every nearest candidate runs another way
    alike_d, alike_m = [0] * len(drawn), [0] * len(built)  # the smallest unlikeness among the nearest candidates
    near: list[int] = []  # candidates nearest to both when seen, each packed into one number: unlikeness, a, b
    for a, drawn_entry in enumerate(drawn):
        check_time(deadline)
        ax, ay = drawn_entry[1]
        for b, built_entry in enumerate(built):
            bx, by = built_entry[1]
            gap = (ax - bx) ** 2 + (ay - by) ** 2
            if gap > radius or (best_d[a] is not None and gap > best_d[a]
                                and best_m[b] is not None and gap > best_m[b]):
                continue  # farther than what both already have: it cannot change either
            if walls and not lines_agree(drawn_entry[4], built_entry[4]):
                continue
            new_d, new_m = best_d[a] is None or gap < best_d[a], best_m[b] is None or gap < best_m[b]
            if new_d:
                best_d[a] = gap
            if new_m:
                best_m[b] = gap
            at_d, at_m = gap == best_d[a], gap == best_m[b]
            if not (at_d or at_m):
                continue
            unlike = unlikeness(category, drawn_entry, built_entry)
            if walls:
                asked = (at_d and (new_d or turned_d[a])) or (at_m and (new_m or turned_m[b]))  # can one stay True?
                aside = asked and runs_aside(drawn_entry[4], built_entry[4])
                if at_d:
                    turned_d[a] = aside and (new_d or turned_d[a])
                    alike_d[a] = unlike if new_d else min(alike_d[a], unlike)
                if at_m:
                    turned_m[b] = aside and (new_m or turned_m[b])
                    alike_m[b] = unlike if new_m else min(alike_m[b], unlike)
            if at_d and at_m:
                near.append(unlike * total + a * len(built) + b)
    check_time(deadline)
    added = own_way_candidates((drawn, built), (best_d, best_m), (turned_d, turned_m), (alike_d, alike_m), deadline)
    if added:  # gaps now differ between candidates, so the cost is gap + unlikeness
        for number, packed in enumerate(near):
            if number % 65536 == 0:
                check_time(deadline)
            if packed % total not in added:  # (one of the added ones may have looked nearest when it was seen)
                a, b = divmod(packed % total, len(built))
                near[number] = packed + doubled_gap(drawn[a], built[b]) * total
            else:
                near[number] = -1  # it is added below
        near = [packed for packed in near if packed >= 0]
        for number, place in enumerate(added, 1):
            if number % 65536 == 0:
                check_time(deadline)
            a, b = divmod(place, len(built))
            near.append((doubled_gap(drawn[a], built[b]) + unlikeness(category, drawn[a], built[b])) * total + place)
    near.sort()  # the most alike first, then the places in the two ordered lists
    choices: list[dict[int, int]] = [{} for _ in drawn]
    for number, packed in enumerate(near, 1):
        if number % 65536 == 0:
            check_time(deadline)
        a, b = divmod(packed % total, len(built))
        if doubled_gap(drawn[a], built[b]) == best_d[a] == best_m[b] or packed % total in added:  # still a candidate
            choices[a][b] = packed // total
    check_time(deadline)
    if added:  # (in a group without an added candidate this leaves the unlikeness: all its gaps are one and the same)
        widened = {place // len(built) for place in added}  # the drawn walls of the added candidates
        line: tuple = ()
        aside: dict[tuple, bool] = {}  # by the model wall's run, for the drawn run in line (walls alike stand together)
        for places, _built in competing_groups(choices):
            base = min(doubled_gap(drawn[a], built[b]) for a in places for b in choices[a])
            marked = not widened.isdisjoint(places)  # here a pair of walls that run another way comes after the others
            for a in places:
                check_time(deadline)
                row = {b: cost - base for b, cost in choices[a].items()}
                if marked:  # by the two walls alone, wherever the candidate came from
                    if drawn[a][4] != line:
                        line, aside = drawn[a][4], {}
                    for b in list(row):
                        other = built[b][4]
                        turned = aside.get(other)
                        if turned is None:
                            turned = aside[other] = runs_aside(line, other)
                        if turned:  # to the end of the row, the most alike of the turned ones still first
                            row[b] = row.pop(b) + TURNED_COST
                choices[a] = row
    partner: dict[int, int] = {}
    held: set[int] = set()
    most = min(len(drawn), len(built))
    for later in (False, True) if added else (False,):  # the first choice takes no turned pair before all the others
        for number, packed in enumerate(near if len(partner) < most else (), 1):
            if number % 65536 == 0:
                check_time(deadline)
            a, b = divmod(packed % total, len(built))
            if a not in partner and b not in held and b in choices[a] and (choices[a][b] >= TURNED_COST) == later:
                partner[a] = b
                held.add(b)
                if len(partner) == most:
                    break
    most_pairs(choices, partner, deadline)
    pairs = sorted(((a, b, doubled_gap(drawn[a], built[b])) for a, b in partner.items()),
                   key=lambda pair: drawn[pair[0]][0])
    paired_d, paired_m = set(partner), set(partner.values())
    for name, entries, paired in (("drawing", drawn, paired_d), ("model", built, paired_m)):
        left = sorted(entries[n][0] for n in range(len(entries)) if n not in paired)
        counts[name]["unmatched"] = len(left)
        counts[name]["paired"] = len(paired)
        causes["unmatched"].extend(f"{name}.{category}#{index}" for index in left)
    check_time(deadline)
    values: dict[str, list[int]] = {"offset": [], "length" if category == "walls" else "width": []}
    excluded = 0
    for number, (a, b, gap) in enumerate(pairs, 1):
        if number % 64 == 0:
            check_time(deadline)
        if drawn[a][2] or built[b][2]:  # one side of the pair stands on an alignment point: not a sample
            excluded += 1
            causes["align_used"].extend((f"drawing.{category}#{drawn[a][0]}", f"model.{category}#{built[b][0]}"))
            continue
        for key, value in pair_numbers(category, drawn[a], built[b], gap).items():
            if value is not None:
                values[key].append(value)
    check_time(deadline)
    result = {"pairs": len(pairs), "pairs_on_alignment_points": excluded,
              "items": {name: counts[name] for name in ("drawing", "model")}}
    return result, {key: summary_of(found) for key, found in values.items()}


def coverage_of(table: dict) -> dict:
    """The coverage of a table that passed the shape check (a complete table has none and counts as complete)."""
    return table["coverage"] if is_incomplete(table) else dict.fromkeys(CATEGORIES, "complete")


def category_status(tables: dict[str, dict], category: str) -> str:
    """The weaker side decides."""
    values = {coverage_of(table)[category] for table in tables.values()}
    if "unread" in values:
        return "not_compared"
    return "read_items_only" if "partial" in values else "compared"


def not_compared(category: str, tables: dict[str, dict], causes: dict[str, list[str]]) -> dict:
    """A category that one side did not read: nothing is paired and nothing is counted as unmatched. What the other side
    read stays unconfirmed, place by place."""
    counts = {}
    for name in ("drawing", "model"):
        read = coverage_of(tables[name])[category] != "unread"
        items = tables[name][category]
        if read:
            causes["other_side_not_read"].extend(f"{name}.{category}#{index}" for index in range(1, len(items) + 1))
        counts[name] = {"items_read": len(items) if read else None,
                        **dict.fromkeys(("other_floor", "cell_unknown", "cell_absent", "unmatched", "paired"))}
    return {"pairs": None, "pairs_on_alignment_points": None, "items": counts}


ALWAYS = ("wall_reference_unknown", "no_door_window_height_in_contract", "independent_sources_unconfirmed")


def unseen_numbers(causes: dict[str, list[str]], tables: dict[str, dict]) -> tuple[list[dict], int, set[str]]:
    """The listed causes (each place list cut at MAX_SCOPE_LISTED), the total, and the sides that have a cell nobody read.
    The sides are taken from the full lists, before any cut: a cut list must never hide a side."""
    causes["rooms_not_compared"] = [f"{name}.rooms#{i}" for name in ("drawing", "model")
                                    for i in range(1, len(tables[name]["rooms"]) + 1)]
    listed, total = [], 0
    unknown_sides = {scope.split(".")[0] for cause in ("cell_unknown", "cell_absent", "width_not_compared")
                     for scope in causes[cause]}
    for cause in CAUSES:
        scopes = causes.get(cause, [])
        count = 1 if cause in ALWAYS else len(scopes)
        if not count:
            continue
        if cause == "stats_withheld":
            scopes = []  # one cause for the whole answer, it has no place to list
        total += count
        listed.append({"cause": cause, "count": count, "scope": scopes[:MAX_SCOPE_LISTED],
                       "scope_truncated": len(scopes) > MAX_SCOPE_LISTED})
    return listed, total, unknown_sides


# ---------------------------------------------------------------- the report

def table_facts(table: dict, incomplete: bool) -> dict:
    facts = {"units_source": table["units_source"], "units_trust": "low" if table["units_source"] == "header" else
             ("none" if table["units_source"] == "unknown" else "confirmed"), "scale": table["scale"],
             "scale_use": "display_only"}
    if not incomplete:
        facts["items"] = {c: len(table[c]) for c in CATEGORIES}
    else:  # another name, so that a count of what was read is not taken for the count of the whole drawing
        coverage = coverage_of(table)
        facts["items_read"] = {c: None if coverage[c] == "unread" else len(table[c]) for c in CATEGORIES}
    return facts


def unseen_sheet(measured: bool, unknown_sides: set[str]) -> dict:
    """One line per producer of numbers: input 1 is the drawing table, input 2 the model table. A side that has cells
    nobody read, or any answer in which no pair was made (nothing was measured against anything), is "not checked", never
    "measured"."""
    items = []
    for ident, what, side in ((1, "drawing", "drawing"), (2, "other", "model")):
        read = measured and side not in unknown_sides
        items.append({"id": ident, "what": what, "reason": "measured_only" if read else "unknown_value",
                      "how": "measured_only" if read else "not_checked"})
    return {"schema": 1, "unseen_total": len(items), "unreviewed_total": None, "contradictions_total": 0,
            "coverage": "incomplete", "unseen_items": items}


def mark_incomplete(report: dict, table_coverage: dict) -> None:
    """What every report made with an incomplete table carries, also one with no comparison in it."""
    report.update(schema=INCOMPLETE_SCHEMA, incomplete_input=True, table_coverage=table_coverage,
                  baseline_use="withheld", summary=f"{INCOMPLETE_NOTE}; {report['summary']}")
    report["limits"].append("incomplete_input_not_for_baseline")


def build_report(state: str, sizes: dict, digests: dict, **extra) -> dict:
    measured = state in ("compared", "compared_partial", "compared_empty")  # was a comparison made at all
    paired = state == "compared"  # at least one pair: only then did a measurement reach a result
    causes = extra.pop("unseen_causes", [])
    total = extra.pop("unseen_total", None)
    unknown_sides = extra.pop("unknown_sides", set())
    table_coverage = extra.pop("table_coverage", None)  # given when at least one table is incomplete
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
        "unseen_report": unseen_sheet(paired, unknown_sides),
        "thresholds": {"align_residual_mm": ALIGN_RESIDUAL_MM, "align_min_pair_mm": ALIGN_MIN_PAIR_MM,
                       "match_radius_mm": MATCH_RADIUS_MM, "max_stdin_bytes": MAX_STDIN_BYTES,
                       "read_seconds": READ_SECONDS, "compute_seconds": COMPUTE_SECONDS},
        "limits": ["rooms_not_compared", "wall_reference_plane_unknown", "no_door_window_height_in_contract",
                   "independent_sources_unconfirmed", "thresholds_are_start_values", "scale_is_display_only",
                   "pairs_are_nearest_neighbours_not_known_counterparts"],
    }
    report.update(extra)
    if table_coverage is not None:
        mark_incomplete(report, table_coverage)
    return report


def compare(root: dict, sizes: dict, picture: bool = False) -> tuple[dict | bytes | None, int]:
    """Returns (report, exit code). With picture, a comparison that could be made gives the picture instead of its report
    (bytes, or None when one side has nothing to draw)."""
    deadline = time.monotonic() + COMPUTE_SECONDS  # from the first step on, not from the pairing
    tables = {"drawing": root["drawing"], "model": root["model"]}
    digests = {name: digest_of(table) for name, table in tables.items()}
    verdicts = {name: judge(table) for name, table in tables.items()}
    table_coverage = None
    if any(is_incomplete(table) for table in tables.values()):
        table_coverage = {name: table["coverage"] if is_incomplete(table) and coverage_form_ok(table.get("coverage")) else None
                          for name, table in tables.items()}
    check_time(deadline)
    if any(problems for problems, _ in verdicts.values()):
        reasons = {name: [{"code": code, "where": where} for code, where in problems] for name, (problems, _) in verdicts.items()}
        report, code = build_report("shape_invalid", sizes, digests, reasons=reasons, table_coverage=table_coverage), 1
    else:
        stops = {name: stop for name, (_, stop) in verdicts.items() if stop}
        facts = {name: table_facts(table, table_coverage is not None) for name, table in tables.items()}
        if stops:
            chosen = next(code for code in STOP_CODES if code in stops.values())
            listed = sorted(name for name, stop in stops.items() if stop == chosen)
            report, code = build_report("stopped_unknown", sizes, digests, stop={"reason": chosen, "tables": listed},
                                        tables=facts, table_coverage=table_coverage), 1
        else:
            report, code = compare_aligned(root, sizes, tables, digests, facts, table_coverage, deadline, picture)
    if isinstance(report, dict) and any(has_door_type(table) for table in tables.values()):  # every finished report, also one without a comparison
        report["limits"].append("door_type_not_compared")
        report["summary"] += "; door types were not compared"
    if (isinstance(report, dict) and report["state"] != "shape_invalid"  # nothing is copied from a rejected table
            and any("rounded" in table for table in tables.values())):
        report["rounded"] = {name: table.get("rounded") for name, table in tables.items()}
    check_time(deadline)  # after the last piece of work too
    return report, code


def compare_aligned(root: dict, sizes: dict, tables: dict, digests: dict, facts: dict, table_coverage: dict | None,
                    deadline: float, picture: bool):
    reason, numbers, withheld = check_align(root["plan_align"], tables, digests)
    check_time(deadline)
    if reason:
        return build_report("align_rejected", sizes, digests, align={"reason": reason, "note": ALIGN_NOTE, "numbers": numbers},
                            tables=facts, table_coverage=table_coverage), 1
    if picture:  # the same checks up to here; the picture pairs nothing
        drawn = draw_picture(tables, numbers, withheld)
        return drawn, 1 if drawn is None else 0
    causes: dict[str, list[str]] = {cause: [] for cause in CAUSES}
    anchors = {side: {tuple(point[side]) for point in root["plan_align"]["points"]} for side in ("drawing", "model")}
    incomplete = table_coverage is not None
    status = {category: category_status(tables, category) for category in CATEGORIES}
    results, stats = {}, {}
    for category in COMPARED_CATEGORIES:
        if status[category] == "not_compared":
            results[category], stats[category] = not_compared(category, tables, causes), None
            continue
        results[category], stats[category] = compare_category(category, tables, numbers["floor"], tuple(numbers["shift_mm"]),
                                                              deadline, causes, anchors)
        if incomplete:
            for counts in results[category]["items"].values():
                counts["items_read"] = counts.pop("items")
    for name, table in tables.items():
        for category, value in coverage_of(table).items():
            if value != "complete":
                causes["category_not_read" if value == "unread" else "category_partly_read"].append(f"{name}.{category}")
    if withheld:
        causes["stats_withheld"].append("plan_align")  # one cause: the numbers are not given, the counts above still are
    pairs_total = sum(r["pairs"] for r in results.values() if r["pairs"] is not None)
    empty = None
    if not pairs_total:
        emptied = any(not any(tables[name][c] for c in ("walls", "rooms", "doors", "windows")) for name in tables)
        empty = "table_empty" if emptied else "no_pairs"
    listed, total, unknown_sides = unseen_numbers(causes, tables)
    answer = {"floor": numbers["floor"], "pairs_total": pairs_total, "categories": results,
              "stats": None if withheld else stats, "stats_withheld": {"reason": withheld} if withheld else None,
              "pairing_note": PAIR_NOTE, "empty_reason": empty}
    state = "compared" if pairs_total else "compared_empty"
    if incomplete:  # no total, no "empty": what was not read may hold more
        state = "compared_partial"
        whole = {category: {name: len(tables[name][category]) for name in tables} if status[category] == "compared" else None
                 for category in CATEGORIES}
        answer.update(pairs_total=None, pairs_among_read_items=pairs_total, pairing_note=PAIR_NOTE + INCOMPLETE_PAIR_NOTE,
                      empty_reason=None if pairs_total else "no_pairs_among_read_items", count_status=status,
                      geometry_status={**{c: status[c] for c in COMPARED_CATEGORIES}, "rooms": "not_compared"},
                      whole_counts=whole)
    extra = {"align": {"reason": None, "note": ALIGN_NOTE, "numbers": numbers}, "tables": facts, "compare": answer,
             "unseen_causes": listed, "unseen_total": total, "unknown_sides": unknown_sides}
    return build_report(state, sizes, digests, table_coverage=table_coverage, **extra), 0


# ---------------------------------------------------------------- the picture (--picture)

SVG_NAMESPACE = "http://www.w3.org/2000/svg"
# the two sources in drawing order: colour, line width and half size of a door or window mark (both in steps)
PICTURE_STYLES = (("drawing", "#d62728", 6, 9, 8), ("model", "#1f4fd8", 2, 5, 4))


def picture_shapes(tables: dict[str, dict], floor: str, shift: tuple[int, int]) -> tuple[dict[str, list], bool]:
    """What can be drawn: per side the (category, places) of the floor, the model side moved by the shift, and whether
    something of the floor is left out. A category that one side did not read is left out on both sides."""
    shapes: dict[str, list] = {"drawing": [], "model": []}
    left_out = False
    for category in COMPARED_CATEGORIES:
        if category_status(tables, category) == "not_compared":
            left_out = True
            continue
        field = "segment_mm" if category == "walls" else "position_mm"
        for side, found in shapes.items():
            move = shift if side == "model" else (0, 0)
            for item in tables[side][category]:
                if item["floor"] != floor:
                    continue
                if item[field]["state"] != "known":
                    left_out = True  # an unknown place is not drawn anywhere, and it is not zero
                    continue
                found.append((category, [value - move[k % 2] for k, value in enumerate(item[field]["value"])]))
    return shapes, left_out


def draw_picture(tables: dict[str, dict], numbers: dict, withheld: str | None) -> bytes | None:
    """The SVG picture, or None when one side has nothing to draw. Only fixed words and whole numbers go into it."""
    shapes, left_out = picture_shapes(tables, numbers["floor"], tuple(numbers["shift_mm"]))
    if not all(shapes.values()):
        return None
    places = [values for found in shapes.values() for _category, values in found]
    xs = [x for values in places for x in values[0::2]]
    ys = [y for values in places for y in values[1::2]]
    left, top = min(xs), max(ys)
    step = max(1, max(max(xs) - left, top - min(ys), 1000) // 1200)  # one step is about one dot of a 1200 wide picture
    margin, band = 30 * step, 40 * step
    width = max(max(xs) - left + 2 * margin, 2 * margin + 4 * 28 * step)
    height = top - min(ys) + 2 * margin + band
    longer = max(width, height)

    def x_of(x: int) -> int:
        return x - left + margin

    def y_of(y: int) -> int:  # up in the table is up in the picture
        return top - y + margin + band

    def line(x1: int, y1: int, x2: int, y2: int) -> str:
        return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"/>'

    def group(stroke: str, thick: int, body: list[str]) -> list[str]:
        return [f'<g fill="none" stroke="{stroke}" stroke-width="{thick}" stroke-linecap="round">', *body, "</g>"]

    shown = f'width="{max(1, width * 1200 // longer)}" height="{max(1, height * 1200 // longer)}"'
    parts = [f'<svg xmlns="{SVG_NAMESPACE}" viewBox="0 0 {width} {height}" {shown}>',
             f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>']
    slots, marks = [], []
    states = [category_status(tables, category) for category in COMPARED_CATEGORIES]
    states.append("unverified" if withheld else "compared")
    for number, state in enumerate(states):
        x, y, size = margin + number * 28 * step, 8 * step, 24 * step
        slots.append(f'<rect x="{x}" y="{y}" width="{size}" height="{size}"/>')
        low, high, middle = 6 * step, 18 * step, 12 * step
        if state == "not_compared":
            marks += [line(x + low, y + low, x + high, y + high), line(x + low, y + high, x + high, y + low)]
        elif state == "read_items_only":
            marks.append(f'<circle cx="{x + middle}" cy="{y + middle}" r="{low}"/>')
        elif state == "unverified":
            marks.append(line(x + low, y + middle, x + high, y + middle))
    parts += group("#999999", 2 * step, slots) + group("#000000", 3 * step, marks)
    if left_out:
        edge = 4 * step
        inside = f'width="{width - 2 * edge}" height="{height - band - edge}"'
        parts += group("#e6a700", edge, [f'<rect x="{edge}" y="{band}" {inside}/>'])
    for side, colour, thick, radius, half in PICTURE_STYLES:
        body = []
        for category, values in shapes[side]:
            if category == "walls":
                body.append(line(x_of(values[0]), y_of(values[1]), x_of(values[2]), y_of(values[3])))
            elif category == "doors":
                body.append(f'<circle cx="{x_of(values[0])}" cy="{y_of(values[1])}" r="{radius * step}"/>')
            else:
                body.append(f'<rect x="{x_of(values[0]) - half * step}" y="{y_of(values[1]) - half * step}" '
                            f'width="{2 * half * step}" height="{2 * half * step}"/>')
        parts += group(colour, thick * step, body)
    parts.append("</svg>")
    return ("\n".join(parts) + "\n").encode("ascii")


NOTHING_TO_DRAW = {"schema": SCHEMA, "tool": "plan_compare", "command": "picture", "error": "no_picture",
                   "reason": "nothing_to_draw"}
_started = False  # an answer has begun to go out: nothing more may follow it
_broken = False  # ... and it was cut off: nothing more may be flushed either


def send(write) -> None:
    """The one place where an answer goes out. Whatever stops it, Ctrl+C too, leaves it marked as cut off."""
    global _started, _broken
    _started = True
    try:
        write()
    except BaseException:
        _broken = True
        raise


def send_picture(data: bytes) -> int:
    """The whole picture or a failure. Its size is checked before the first byte, so a refusal never follows a part of it."""
    if len(data) > MAX_PICTURE_BYTES:
        raise Refusal("internal")

    def write() -> None:
        sys.stdout.flush()
        rest = memoryview(data)
        while rest:
            written = sys.stdout.buffer.write(rest)  # may take only a part
            if not written:
                raise OSError
            rest = rest[written:]
        sys.stdout.buffer.flush()

    send(write)
    return 0


def emit(report: dict) -> None:
    text = json.dumps(report, sort_keys=True)  # ASCII only
    if len(text) > MAX_OUTPUT_BYTES:
        raise Refusal("internal")

    def write() -> None:
        sys.stdout.write(text + "\n")
        sys.stdout.flush()

    send(write)


def refuse(cause: str) -> int:
    try:
        emit({"schema": SCHEMA, "tool": "plan_compare", "command": "compare", "error": "input_rejected", "cause": cause})
    except (OSError, KeyboardInterrupt):
        pass  # the refusal could not be sent whole: the exit code still says it
    return 2


def main(argv: list[str] | None = None, stream=None) -> int:
    global _started, _broken
    _started = _broken = False
    words = list(sys.argv[1:] if argv is None else argv)
    if words in (["-h"], ["--help"]):
        sys.stdout.write(__doc__)
        return 0
    try:
        if words not in ([], ["--picture"]):
            raise Refusal("usage")
        data = read_bytes(sys.stdin.buffer if stream is None else stream)
        root, sizes = parse_input(data)
        report, code = compare(root, sizes, picture=bool(words))
        if isinstance(report, bytes):
            return send_picture(report)
        emit(NOTHING_TO_DRAW if report is None else report)
        return code
    except Refusal as refusal:
        return refuse(refusal.cause)
    except KeyboardInterrupt:
        return 2 if _started else refuse("interrupted")
    except Exception:  # noqa: BLE001 - one fixed answer: no text of the failure can reach the screen
        return 2 if _started else refuse("internal")


if __name__ == "__main__":
    result = main()
    # a reader thread still waiting for the input must not be waited for; after a cut answer nothing more may be flushed
    if _stalled or _broken:
        if not _broken:
            sys.stdout.flush()
        os._exit(result)
    raise SystemExit(result)
