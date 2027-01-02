"""intent_page.py: one 1920x1080 page "from the intent to the scene" for the user's own work, made with an AI finish.

  record  --work-kind own --last-page 넣기 --finish ai --model <3D picture> --after <finished picture>
          prints the record to fill in, bound to the two pictures. Nothing is written.
  make    --brief <02_Brief.md> --record <record.json> [--sketch <line drawing.png>] --model <3D> --after <finished>
          [--font <font>] --check
          After review, make with --checked-snapshot <value from --check> --out <new page.png> instead of --check.

The page has the one line of intent, the line drawing, the 3D before the finish, the finished scene and four checks
(floors, windows and doors, materials, large furniture). The line drawing is a PNG (--sketch) or, never both, the
record's "lines": 1 to 200 [x1, y1, x2, y2] on an 800x500 canvas (origin at the top left) with one "lines_note", drawn
here. With neither, that cell holds the intent line alone. The words "AI로 완성, 설계는 그대로" are set only when the record
says for all four that both pictures show the same. This program does NOT recognize what a picture shows: it compares
only what is typed in the record. Pictures are shown whole and are never cut or stretched. No AI makes any picture and
nothing is sent. One JSON line is the answer (exit 0 done, 2 refused, 3 no result).
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # before any import below: loading thumb_make must not leave a __pycache__ folder

import argparse
import hashlib
import importlib.util
import json
import os
import re
import unicodedata
import warnings
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("renderboss_thumb_make", Path(__file__).resolve().with_name("thumb_make.py"))
tm = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(tm)  # the words, font, file and work folder helpers are the thumbnail tool's
vm, vs, av = tm.vm, tm.vs, tm.av
Refusal, Failed, Rejected = tm.Refusal, tm.Failed, tm.Rejected

PROGRAM_NAME = "intent_page.py"
SCHEMA = 1
SIZE = (1920, 1080)
MARGIN, GAP = 48, 32
GROUND, INK, FRAME = (245, 245, 242), (24, 24, 24), (20, 60, 110)
MAX_RECORD_BYTES = 65536
CANVAS, MAX_LINES = (800, 500), 200
# canvas units: the stroke, and a margin so that a line on the edge stays whole; the drawing is made twice as large
STROKE, EDGE, FINE = 3, 4, 2
NOTE_ROOM = 34
MAX_BRIEF_BYTES = 256 * 1024
MAX_COUNT, MAX_NAMES, MAX_NAME_CHARS, MAX_NOTE_CHARS = 999, 20, 80, 200
MAX_UPSCALE = tm.MAX_UPSCALE

# the first value of each is the only one this page is made for; there is no default
CONDITIONS = {"work_kind": ("own", "client"), "last_page": ("넣기", "빼기"), "finish": ("ai", "render")}
NOT_THIS = {"work_kind": "page_is_for_own_work_only", "last_page": "last_page_not_wanted",
            "finish": "finished_picture_not_made_with_ai"}
ITEMS = {"floors": "층수", "openings": "창과 문", "materials": "재료", "furniture": "큰 가구"}
SAME, OTHER, UNSEEN, NOTHING = "일치", "다름", "확인 못 함", "해당 없음"
VALUES = (SAME, OTHER, UNSEEN, NOTHING)
COLORS = {SAME: INK, NOTHING: INK, OTHER: (176, 0, 32), UNSEEN: (140, 85, 0)}
BADGE = "AI로 완성, 설계는 그대로"
UNDER_BADGE = "보이는 네 항목을 원본 3D와 대조"
PANELS = ("한 순간 선 그림", "실사화 전 3D", "완성 장면", "확인")
RECORD_KEYS = ("schema", "intent", *CONDITIONS, "model_sha256", "after_sha256", "same_view", "checks",
               "lines", "lines_note")
SOURCE = ("this program did not look at what the pictures show: it only compared the values typed in the record. The "
          "record and the checked snapshot are no proof that a person confirmed it or that the finished picture was made from "
          "this 3D. Other views and hidden sides are not compared")
DIFFERENCES = {"floors": "층수 기록이 다름", "openings": "개수·위치·크기 기록이 다름",
               "materials": "이름·적용 위치 기록이 다름", "furniture": "이름·개수·배치 기록이 다름"}


def not_understood(field: str) -> Rejected:
    return Rejected("record_not_understood", field=field)


def check_conditions(given: dict) -> None:
    """The page is for an own work, wanted as the last page, with an AI finish. All three have to be said."""
    for key, allowed in CONDITIONS.items():
        if given.get(key) not in allowed:
            raise Rejected("conditions_not_understood", field=key, allowed=list(allowed))
    for key, allowed in CONDITIONS.items():
        if given[key] != allowed[0]:
            raise Rejected(NOT_THIS[key])


def read_bytes(path: str, extensions: tuple[str, ...], limit: int) -> tuple[bytes, str]:
    handle, _, checked = av.open_input(path, extensions, limit)
    with handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise Refusal("changed_while_reading")
    return data, checked


def load(path: str, extensions: tuple[str, ...]) -> tuple:
    """The picture and the identity of the very bytes it was decoded from."""
    data, checked = read_bytes(path, extensions, vs.MAX_PHOTO_BYTES)
    picture, notes = vs.load_photo(path, data)
    return picture, hashlib.sha256(data).hexdigest(), notes, checked


def loaded(paths: dict) -> dict:
    found = {role: load(path, (".png",) if role == "sketch" else vs.PHOTO_EXTENSIONS) for role, path in paths.items()}
    if len({picture[1] for picture in found.values()}) != len(found):
        raise Refusal("same_picture_twice")
    return found


def shapes_differ(found: dict) -> bool:
    (model_wide, model_high), (wide, high) = found["model"][0].size, found["after"][0].size
    return abs((model_wide / model_high) / (wide / high) - 1) > tm.SHAPE_TOLERANCE


# ---------------------------------------------------------------- the record

def read_record(data: bytes) -> dict:
    def once(items):
        if len(items) != len({key for key, _ in items}):
            raise not_understood("written twice")
        return dict(items)

    try:
        record = json.loads(data.decode("utf-8-sig"), object_pairs_hook=once)
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise not_understood("file") from None
    if not isinstance(record, dict) or not set(record) <= set(RECORD_KEYS) or record.get("schema") != SCHEMA:
        raise not_understood("keys")
    return record


def contains_check_words(text: str) -> bool:
    squeezed = "".join(letter for letter in unicodedata.normalize("NFKC", text) if letter.isalnum()).casefold()
    return "설계는그대로" in squeezed or "ai로완성" in squeezed


def words(value: object, field: str, most: int) -> str:
    if not isinstance(value, str):
        raise not_understood(field)
    text = " ".join(unicodedata.normalize("NFC", value).split())
    if len(text) > most or any(unicodedata.category(letter).startswith("C") for letter in text):
        raise not_understood(field)
    return text


def count(value: object, field: str) -> int:
    if type(value) is not int or not 0 <= value <= MAX_COUNT:
        raise not_understood(field)
    return value


def descriptors(item: str, value: object, fields: tuple[str, ...]) -> list[dict]:
    if not isinstance(value, list) or len(value) > MAX_NAMES:
        raise not_understood(item)
    result = []
    for entry in value:
        if not isinstance(entry, dict) or set(entry) != set(fields):
            raise not_understood(item)
        row = {key: count(entry[key], item) if key == "count" else words(entry[key], item, MAX_NAME_CHARS)
               for key in fields}
        if not all(row.values()):
            raise not_understood(item)
        result.append(row)
    return sorted(result, key=lambda row: tuple(row.values()))


def seen(item: str, value: object):
    """Normalize the observations so that their order does not decide the comparison."""
    if value is None:
        return None
    if item == "floors":
        return count(value, item)
    if item == "openings":
        if not isinstance(value, dict) or not {"windows", "doors"} <= set(value) <= {
                "windows", "doors", "window_details", "door_details"}:
            raise not_understood(item)
        result = {}
        for name in ("window", "door"):
            amount = count(value[name + "s"], item)
            key = name + "_details"
            details = descriptors(item, value[key], ("position", "size")) if key in value else None
            if details is not None and len(details) > amount:
                raise not_understood(item)
            result.update({name + "s": amount, key: details})
        return result
    fields = ("name", "location") if item == "materials" else ("name", "count", "placement")
    return descriptors(item, value, fields)


def complete(item: str, observation: object) -> bool:
    if observation is None:
        return False
    if item != "openings":
        return True
    return all(observation[name + "_details"] is not None
               and len(observation[name + "_details"]) == observation[name + "s"] for name in ("window", "door"))


def judged(item: str, entry: object) -> dict:
    """The value shown for one item. What was written for the two pictures counts over the typed result."""
    missing = entry is None
    if missing:
        entry = {}
    fields = {"result", "model", "finished", "note", "model_visible", "finished_visible"}
    if not isinstance(entry, dict) or not set(entry) <= fields:
        raise not_understood(item)
    typed = entry.get("result", UNSEEN)
    if typed not in VALUES or (item == "floors" and typed == NOTHING):
        raise not_understood(item)
    model, finished = seen(item, entry.get("model")), seen(item, entry.get("finished"))
    visible = [entry.get(side + "_visible", False) for side in ("model", "finished")]
    if any(type(value) is not bool for value in visible):
        raise not_understood(item)
    both = all(visible) and model is not None and finished is not None
    fully_seen = both and complete(item, model) and complete(item, finished)
    counts_differ = both and item == "openings" and any(model[key] != finished[key] for key in ("windows", "doors"))
    if typed == OTHER or counts_differ or (fully_seen and model != finished):
        value = OTHER
    elif not fully_seen or typed == UNSEEN:
        value = UNSEEN
    else:
        nothing = not (model["windows"] or model["doors"]) if item == "openings" else not model
        if nothing != (typed == NOTHING):  # 해당 없음 is for nothing on both sides, 일치 for something on both
            raise not_understood(item)
        value = typed
    note = words(entry.get("note", ""), item, MAX_NOTE_CHARS)
    if typed in (SAME, NOTHING) and note:
        raise Rejected("note_requires_difference_or_unverified", field=item,
                       what_to_do="leave note empty for 일치 or 해당 없음, or set result to what was observed")
    if contains_check_words(note):
        raise Rejected("note_says_the_check_words", field=item)
    answer = {"value": value, "note": note, "model": model, "finished": finished,
              "model_visible": visible[0], "finished_visible": visible[1]}
    if value != typed:
        answer["typed"] = typed
    if value in (OTHER, UNSEEN):
        answer["why"] = "differs" if value == OTHER else "missing" if missing else "not_seen"
    return answer


def judge(record: dict, found: dict) -> tuple[dict, list[dict]]:
    checks = record.get("checks", {})
    if not isinstance(checks, dict) or not set(checks) <= set(ITEMS):
        raise not_understood("checks")
    view = record.get("same_view", UNSEEN)
    if view not in (SAME, OTHER, UNSEEN):
        raise not_understood("same_view")
    results = {item: judged(item, checks.get(item)) for item in ITEMS}
    reasons = [{"item": item, "why": result["why"]} for item, result in results.items() if "why" in result]
    if view != SAME:
        reasons.append({"item": "same_view", "why": "differs" if view == OTHER else "not_seen"})
    if shapes_differ(found):
        reasons.append({"item": "pictures", "why": "shapes_differ"})
    return results, reasons


# ---------------------------------------------------------------- the line drawing given as coordinates

def chosen_lines(record: dict) -> tuple[list | None, str]:
    """The lines of the record and their one line of words, or (None, "") when no drawing was given that way."""
    lines, note = record.get("lines"), record.get("lines_note")
    if lines is None:
        if note not in (None, ""):
            raise not_understood("lines_note")
        return None, ""
    if not isinstance(lines, list) or not 1 <= len(lines) <= MAX_LINES:
        raise not_understood("lines")
    for line in lines:  # a comparison with NaN is false, so it is refused with everything outside the canvas
        if not isinstance(line, list) or len(line) != 4 or not all(
                type(value) in (int, float) and 0 <= value <= most for value, most in zip(line, CANVAS * 2)):
            raise not_understood("lines")
    if note in (None, ""):
        raise Rejected("lines_note_required")
    try:
        note = tm.clean_line(note)
    except Refusal as refusal:
        refusal.detail = {"field": "lines_note"}  # clean_line gives no detail of its own
        raise
    if contains_check_words(note):
        raise Rejected("lines_note_says_the_check_words")
    return lines, note


def line_drawing(lines: list):
    """The lines in ink on white, with round ends: a line of no length is still a dot."""
    Image, ImageDraw, _ = vm.drawing_tools()
    picture = Image.new("RGB", tuple((side + 2 * EDGE) * FINE for side in CANVAS), (255, 255, 255))
    pen = ImageDraw.Draw(picture)
    reach = STROKE * FINE / 2
    for line in lines:
        x1, y1, x2, y2 = ((value + EDGE) * FINE for value in line)
        pen.line((x1, y1, x2, y2), fill=INK, width=STROKE * FINE)
        for x, y in ((x1, y1), (x2, y2)):
            pen.ellipse((x - reach, y - reach, x + reach, y + reach), fill=INK)
    return picture


# ---------------------------------------------------------------- the page

def wrapped(line: str, font, room: int) -> list[str]:
    """The whole line in rows that fit: broken at spaces, and inside a word only when the word alone is too wide."""
    rows = [""]
    for word in line.split(" "):
        joined = f"{rows[-1]} {word}" if rows[-1] else word
        if font.getlength(joined) <= room:
            rows[-1] = joined
            continue
        if rows[-1]:
            rows.append("")
        for letter in word:
            if rows[-1] and font.getlength(rows[-1] + letter) > room:
                rows.append("")
            rows[-1] += letter
    return rows


def page_of(intent: str, results: dict, view: str, shape: str, badge: bool, found: dict, sketch, note: str,
            typeface) -> tuple:
    """The drawn page (in memory) and where its parts are. A line that does not fit is refused, never cut."""
    geometry = f"시점: {view} / 비율: {shape}"
    details = {}
    for item, result in results.items():
        if "why" in result:
            reason = {"differs": DIFFERENCES[item], "missing": "기록 없음", "not_seen": "양쪽 관찰 기록이 충분하지 않음"}
            details[item] = reason[result["why"]] + (f" / {result['note']}" if result["note"] else "")
    lines = [f"{label}: {results[item]['value']}" for item, label in ITEMS.items()]
    missing = typeface.missing([intent, note, geometry, *PANELS, *lines, *details.values(),
                                *([BADGE, UNDER_BADGE] if badge else [])])
    if missing:
        raise Rejected("letters_missing_in_font", code_points=missing[:20])
    Image, ImageDraw, _ = vm.drawing_tools()
    page = Image.new("RGB", SIZE, GROUND)
    pen = ImageDraw.Draw(page)

    def text(at: tuple, line: str, size: int, weight: str, room: int, anchor: str, color: tuple = INK,
             **where: str) -> None:
        font = typeface.at(size, weight)
        if font.getlength(line) > room:
            raise Rejected("text_too_wide", percent_of_room=round(100 * font.getlength(line) / room), **where)
        pen.text(at, line, font=font, fill=color, anchor=anchor)

    wide, _ = SIZE
    room = wide - 2 * MARGIN
    size = next((size for size in range(56, 35, -2) if typeface.at(size, "Bold").getlength(intent) <= room), 36)
    text((wide // 2, MARGIN + 38), intent, size, "Bold", room, "mm")
    top = MARGIN + 76 + GAP
    cell_wide, cell_high = (room - GAP) // 2, (SIZE[1] - MARGIN - top - GAP) // 2
    cells = [(MARGIN + column * (cell_wide + GAP), top + row * (cell_high + GAP)) for row in (0, 1) for column in (0, 1)]
    for number, ((x, y), name) in enumerate(zip(cells, PANELS)):
        if number or sketch is not None:
            text((x + cell_wide // 2, y + 19), name, 28, "Bold", cell_wide, "mm")
    spots = []
    for (x, y), role in zip(cells, ("sketch", "model", "after")):
        picture = sketch if role == "sketch" else found[role][0]
        if picture is None:  # no drawing: the cell holds the intent line alone
            rows = wrapped(intent, typeface.at(36, "Regular"), cell_wide - 32)
            for number, row in enumerate(rows):
                middle = y + cell_high // 2 + 52 * number - 26 * (len(rows) - 1)
                text((x + cell_wide // 2, middle), row, 36, "Regular", cell_wide - 32, "mm")
            continue
        under = note if role == "sketch" else ""
        high_room = cell_high - 46 - (NOTE_ROOM if under else 0)
        factor = min(cell_wide / picture.width, high_room / picture.height, MAX_UPSCALE)
        shown = max(1, int(picture.width * factor + 1e-6)), max(1, int(picture.height * factor + 1e-6))
        at = x + (cell_wide - shown[0]) // 2, y + 46 + (high_room - shown[1]) // 2
        page.paste(picture.resize(shown, Image.Resampling.LANCZOS), at)
        spot = {"role": role, "x": at[0], "y": at[1], "width": shown[0], "height": shown[1]}
        if role in found:
            spot.update(scale_percent=round(100 * factor, 1), file=av.shown_name(found[role][3]), sha256=found[role][1])
        else:
            spot["source"] = "lines"
        spots.append(spot)
        if under:
            text((x + cell_wide // 2, y + cell_high - 17), under, 24, "Regular", cell_wide, "mm", field="lines_note")
    x, y = cells[3]
    for number, (item, line) in enumerate(zip(ITEMS, lines)):
        value = results[item]["value"]
        row = y + 67 + (42 if badge else 63) * number
        text((x + cell_wide // 2, row), line, 30, "Regular", cell_wide, "mm", COLORS[value])
        if item in details:
            text((x + cell_wide // 2, row + 27), details[item], 22, "Regular", cell_wide - 32, "mm", COLORS[value])
    text((x + cell_wide // 2, y + (229 if badge else 328)), geometry, 24, "Regular", cell_wide, "mm")
    box = {"x": x, "y": y + 258, "width": cell_wide, "height": 80}
    if badge:
        pen.rectangle((box["x"], box["y"], box["x"] + box["width"] - 1, box["y"] + box["height"] - 1), fill=FRAME)
        text((x + cell_wide // 2, box["y"] + 40), BADGE, 44, "Bold", cell_wide - 32, "mm", (255, 255, 255))
        text((x + cell_wide // 2, box["y"] + 106), UNDER_BADGE, 26, "Regular", cell_wide, "mm")
    return page, spots, box


# ---------------------------------------------------------------- the two commands

def record_command(args: argparse.Namespace) -> int:
    given = {key: getattr(args, key) for key in CONDITIONS}
    check_conditions(given)
    found = loaded({"model": args.model, "after": args.after})
    empty = {"result": UNSEEN, "model": None, "finished": None, "model_visible": False,
             "finished_visible": False, "note": ""}
    skeleton = {"schema": SCHEMA, "intent": "", **given, "model_sha256": found["model"][1],
                "after_sha256": found["after"][1], "same_view": UNSEEN, "checks": {item: empty for item in ITEMS},
                "lines": None, "lines_note": ""}
    av.emit({"schema": SCHEMA, "tool": "intent_page", "command": "record", "record_skeleton": skeleton,
             "shapes_differ": shapes_differ(found), "source": SOURCE})
    return 0


def make_command(args: argparse.Namespace) -> int:
    if not args.check and not args.out:
        raise Refusal("usage")
    raw_record, record_path = read_bytes(args.record, (".json",), MAX_RECORD_BYTES)
    record = read_record(raw_record)
    check_conditions(record)
    if not args.check and not re.fullmatch("[0-9a-f]{64}", args.checked_snapshot or ""):
        raise Rejected("checked_snapshot_required")
    if args.check and args.checked_snapshot is not None:
        raise Refusal("usage")
    intent = tm.clean_line(record.get("intent", ""))
    if contains_check_words(intent):
        raise Rejected("intent_says_the_check_words")
    lines, note = chosen_lines(record)
    if lines is not None and args.sketch is not None:
        raise Rejected("sketch_and_lines_both", what_to_do="give --sketch or the record's lines, not both")
    brief, brief_path = read_bytes(args.brief, (".md",), MAX_BRIEF_BYTES)
    target = None
    if args.out:
        try:
            target = vs.output_file(args.out, (".png",))
        except Refusal as refusal:
            if str(refusal.cause) != "output_exists":
                raise
            raise Rejected("output_exists", file=av.shown_name(args.out)) from None
    data, font = tm.find_font(args.font)
    given = {} if args.sketch is None else {"sketch": args.sketch}
    found = loaded({**given, "model": args.model, "after": args.after})
    source = "png" if given else "none" if lines is None else "lines"
    sketch = found["sketch"][0] if given else None if lines is None else line_drawing(lines)
    for role in ("model", "after"):
        if record.get(f"{role}_sha256") != found[role][1]:
            raise Rejected("record_is_for_other_pictures", picture=role,
                           what_to_do="run record again, look at both pictures again and ask the user again")
    results, reasons = judge(record, found)
    badge = not reasons
    view = record.get("same_view", UNSEEN)
    shape = OTHER if shapes_differ(found) else SAME
    page, spots, box = page_of(intent, results, view, shape, badge, found, sketch, note, tm.Typeface(data))
    snapshot_inputs = {
        "format": SCHEMA,
        "brief": (os.path.normcase(brief_path), hashlib.sha256(brief).hexdigest()),
        "record": (os.path.normcase(record_path), hashlib.sha256(raw_record).hexdigest()),
        "pictures": {role: (os.path.normcase(path), digest) for role, (_, digest, _, path) in found.items()},
        "font": hashlib.sha256(data).hexdigest(),
        "pixels": hashlib.sha256(page.tobytes()).hexdigest(),
    }
    checked_snapshot = hashlib.sha256(json.dumps(snapshot_inputs, sort_keys=True).encode("utf-8")).hexdigest()
    report = {"schema": SCHEMA, "tool": "intent_page", "command": "make", "size": f"{SIZE[0]}x{SIZE[1]}",
              "badge": badge, "badge_box": box, "checks": results, "reasons": reasons, "pictures": spots, "font": font,
              "intent": intent, "same_view": view, "picture_ratio": shape, "checked_snapshot": checked_snapshot,
              "notes": [f"{role}:{note}" for role, (_, _, notes, _) in found.items() for note in notes],
              "source": SOURCE, "human_review_required": True, "sketch_source": source}
    if lines is not None:
        report.update(lines_count=len(lines), lines_note=note)
    if args.check:
        av.emit({**report, "check": True, "ready": True})
        return 0
    if args.checked_snapshot != checked_snapshot:
        raise Rejected("checked_snapshot_changed", what_to_do="run make --check and ask the user again")
    written: list[str] = []
    try:
        with vs.work_folder(target, report) as folder:
            made = os.path.join(folder, "page.png")
            try:
                page.save(made)
            except OSError:
                raise Failed("write_failed") from None
            report["bytes"] = os.path.getsize(made)
            vs.publish(made, target)
            written.append(av.shown_name(target))
            report["file"] = written[0]
    except BaseException as stopped:  # what is there is said, also when the work folder could not be removed
        stopped.files_written = written
        raise
    av.emit(report)
    return 0


class Once(argparse.Action):
    """An option given a second time is refused: the last one must not win without a word."""

    def __call__(self, parser, namespace, value, option_string=None) -> None:
        if getattr(namespace, self.dest) is not None:
            raise Refusal("usage")
        setattr(namespace, self.dest, value)


def build_parser() -> argparse.ArgumentParser:
    parser = av.QuietParser(prog=PROGRAM_NAME, description=__doc__, allow_abbrev=False,
                            formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True, parser_class=av.QuietParser)
    record = commands.add_parser("record", allow_abbrev=False, help="print the record to fill in")
    record.set_defaults(run=record_command)
    for key, allowed in CONDITIONS.items():
        record.add_argument("--" + key.replace("_", "-"), action=Once, help=" or ".join(allowed))
    make = commands.add_parser("make", allow_abbrev=False, help="check the record and make the page")
    make.set_defaults(run=make_command)
    make.add_argument("--brief", action=Once, required=True, help="absolute path of the current planning brief (.md)")
    make.add_argument("--record", action=Once, required=True, help="absolute path of the filled record (.json)")
    make.add_argument("--sketch", action=Once,
                      help="absolute path of the line drawing (.png); leave out when the record has lines")
    make.add_argument("--out", action=Once, help="absolute path of the new .png (not needed with --check)")
    make.add_argument("--font", action=Once,
                      help="absolute path of a font whose terms of use are the SIL Open Font License notice")
    make.add_argument("--check", action="store_true", help="only check; no file is made")
    make.add_argument("--checked-snapshot", action=Once, help="snapshot from the reviewed make --check answer")
    for command in (record, make):
        command.add_argument("--model", action=Once, required=True, help="absolute path of the 3D before the finish")
        command.add_argument("--after", action=Once, required=True, help="absolute path of the finished picture")
    return parser


def answer(fields: dict) -> None:
    try:
        av.emit({"schema": SCHEMA, "tool": "intent_page", **fields})
    except (OSError, KeyboardInterrupt):
        pass  # the answer could not be sent whole: the exit code still says it


def main(argv: list[str] | None = None) -> int:
    av._started = av._broken = False
    given = list(sys.argv[1:] if argv is None else argv)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        try:
            args = build_parser().parse_args(given)
            return args.run(args)
        except Refusal as refusal:
            answer({"error": "input_rejected", "cause": refusal.cause, **getattr(refusal, "detail", {}),
                    **tm.left_behind(refusal)})
            return 2
        except Failed as failure:
            answer({"error": "no_result", "cause": failure.cause, **tm.left_behind(failure)})
            return 3
        except KeyboardInterrupt as stopped:
            if not av._started:
                answer({"error": "no_result", "cause": "interrupted", **tm.left_behind(stopped)})
            return 3
        except Exception as stopped:  # noqa: BLE001 - one fixed answer: no text of the failure can reach the screen
            if not av._started:
                answer({"error": "no_result", "cause": "internal", **tm.left_behind(stopped)})
            return 3


if __name__ == "__main__":
    result = main()
    if av._broken:
        os._exit(result)  # never flush after a cut answer
    raise SystemExit(result)
