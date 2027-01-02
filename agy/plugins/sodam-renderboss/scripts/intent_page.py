"""intent_page.py: one 1920x1080 page "from the intent to the scene" for the user's own work, made with an AI finish.

  record  --work-kind own --last-page 넣기 --finish ai --model <3D picture> --after <finished picture>
          prints the record to fill in, bound to the two pictures. Nothing is written.
  make    --record <record.json> --sketch <line drawing.png> --model <3D> --after <finished> --out <page.png>
          [--font <font>] [--check]

The page has the one line of intent, the line drawing, the 3D before the finish, the finished scene and four checks
(floors, windows and doors, materials, large furniture). The words "AI로 완성, 설계는 그대로" are set only when the record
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
MAX_RECORD_BYTES = 16384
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
RECORD_KEYS = ("schema", "intent", *CONDITIONS, "model_sha256", "after_sha256", "same_view", "checks")
SOURCE = ("this program did not look at what the pictures show: it only compared the values typed in the record. The "
          "record and its hashes are no proof that a person confirmed it or that the finished picture was made from "
          "this 3D. Other views and hidden sides are not compared")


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


def load(path: str, extensions: tuple[str, ...]) -> tuple:
    """The picture, the sha256 of the very bytes it was decoded from, and notes."""
    handle, _, _ = av.open_input(path, extensions, vs.MAX_PHOTO_BYTES)
    with handle:
        data = handle.read(vs.MAX_PHOTO_BYTES + 1)
    if len(data) > vs.MAX_PHOTO_BYTES:
        raise Refusal("changed_while_reading")
    picture, notes = vs.load_photo(path, data)
    return picture, hashlib.sha256(data).hexdigest(), notes


def loaded(paths: dict) -> dict:
    found = {role: load(path, (".png",) if role == "sketch" else vs.PHOTO_EXTENSIONS) for role, path in paths.items()}
    if len({digest for _, digest, _ in found.values()}) != len(found):
        raise Refusal("same_picture_twice")
    return found


def shapes_differ(found: dict) -> bool:
    (model_wide, model_high), (wide, high) = found["model"][0].size, found["after"][0].size
    return abs((model_wide / model_high) / (wide / high) - 1) > tm.SHAPE_TOLERANCE


# ---------------------------------------------------------------- the record

def read_record(path: str) -> dict:
    handle, _, _ = av.open_input(path, (".json",), MAX_RECORD_BYTES)
    with handle:
        data = handle.read(MAX_RECORD_BYTES + 1)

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


def intent_line(record: dict) -> str:
    text = tm.clean_line(record.get("intent", ""))
    squeezed = "".join(letter for letter in unicodedata.normalize("NFKC", text) if letter.isalnum()).casefold()
    if "설계는그대로" in squeezed or "ai로완성" in squeezed:  # only the checks may say this
        raise Rejected("intent_says_the_check_words")
    return text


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


def seen(item: str, value: object):
    """What was written down as seen in one picture: None, a number, two numbers, or names in one order."""
    if value is None:
        return None
    if item == "floors":
        return count(value, item)
    if item == "openings":
        if not isinstance(value, dict) or set(value) != {"windows", "doors"}:
            raise not_understood(item)
        return {key: count(value[key], item) for key in ("windows", "doors")}
    if not isinstance(value, list) or len(value) > MAX_NAMES:
        raise not_understood(item)
    names = [words(name, item, MAX_NAME_CHARS) for name in value]
    if not all(names):
        raise not_understood(item)
    return sorted(names)


def judged(item: str, entry: object) -> dict:
    """The value shown for one item. What was written for the two pictures counts over the typed result."""
    if entry is None:
        return {"value": UNSEEN, "why": "missing", "note": ""}
    if not isinstance(entry, dict) or not set(entry) <= {"result", "model", "finished", "note"}:
        raise not_understood(item)
    typed = entry.get("result", UNSEEN)
    if typed not in VALUES or (item == "floors" and typed == NOTHING):
        raise not_understood(item)
    model, finished = seen(item, entry.get("model")), seen(item, entry.get("finished"))
    both = model is not None and finished is not None
    if both and model != finished or typed == OTHER:
        value = OTHER
    elif not both or typed == UNSEEN:
        value = UNSEEN
    else:
        nothing = not (any(model.values()) if isinstance(model, dict) else model)
        if nothing != (typed == NOTHING):  # 해당 없음 is for nothing on both sides, 일치 for something on both
            raise not_understood(item)
        value = typed
    answer = {"value": value, "note": words(entry.get("note", ""), item, MAX_NOTE_CHARS)}
    if value != typed:
        answer["typed"] = typed
    if value in (OTHER, UNSEEN):
        answer["why"] = "differs" if value == OTHER else "not_seen"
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


# ---------------------------------------------------------------- the page

def page_of(intent: str, results: dict, badge: bool, found: dict, typeface) -> tuple:
    """The drawn page (in memory) and where its parts are. A line that does not fit is refused, never cut."""
    missing = typeface.missing([intent, BADGE, UNDER_BADGE, *PANELS, *ITEMS.values(), *VALUES, ":"])
    if missing:
        raise Rejected("letters_missing_in_font", code_points=missing[:20])
    Image, ImageDraw, _ = vm.drawing_tools()
    page = Image.new("RGB", SIZE, GROUND)
    pen = ImageDraw.Draw(page)

    def text(at: tuple, line: str, size: int, weight: str, room: int, anchor: str, color: tuple = INK) -> None:
        font = typeface.at(size, weight)
        if font.getlength(line) > room:
            raise Rejected("text_too_wide", percent_of_room=round(100 * font.getlength(line) / room))
        pen.text(at, line, font=font, fill=color, anchor=anchor)

    wide, _ = SIZE
    room = wide - 2 * MARGIN
    size = next((size for size in range(56, 35, -2) if typeface.at(size, "Bold").getlength(intent) <= room), 36)
    text((wide // 2, MARGIN + 38), intent, size, "Bold", room, "mm")
    top = MARGIN + 76 + GAP
    cell_wide, cell_high = (room - GAP) // 2, (SIZE[1] - MARGIN - top - GAP) // 2
    cells = [(MARGIN + column * (cell_wide + GAP), top + row * (cell_high + GAP)) for row in (0, 1) for column in (0, 1)]
    for (x, y), name in zip(cells, PANELS):
        text((x + cell_wide // 2, y + 19), name, 28, "Bold", cell_wide, "mm")
    spots = []
    for (x, y), role in zip(cells, ("sketch", "model", "after")):
        picture = found[role][0]
        high_room = cell_high - 46
        factor = min(cell_wide / picture.width, high_room / picture.height, MAX_UPSCALE)
        shown = max(1, int(picture.width * factor + 1e-6)), max(1, int(picture.height * factor + 1e-6))
        at = x + (cell_wide - shown[0]) // 2, y + 46 + (high_room - shown[1]) // 2
        page.paste(picture.resize(shown, Image.Resampling.LANCZOS), at)
        spots.append({"role": role, "x": at[0], "y": at[1], "width": shown[0], "height": shown[1],
                      "scale_percent": round(100 * factor, 1)})
    x, y = cells[3]
    for number, (item, label) in enumerate(ITEMS.items()):
        value = results[item]["value"]
        text((x + cell_wide // 2, y + 70 + 48 * number), f"{label}: {value}", 32, "Regular", cell_wide, "mm", COLORS[value])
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
    empty = {"result": UNSEEN, "model": None, "finished": None, "note": ""}
    skeleton = {"schema": SCHEMA, "intent": "", **given, "model_sha256": found["model"][1],
                "after_sha256": found["after"][1], "same_view": UNSEEN, "checks": {item: empty for item in ITEMS}}
    av.emit({"schema": SCHEMA, "tool": "intent_page", "command": "record", "record_skeleton": skeleton,
             "shapes_differ": shapes_differ(found), "source": SOURCE})
    return 0


def make_command(args: argparse.Namespace) -> int:
    vm.drawing_tools()
    if not args.check and not args.out:
        raise Refusal("usage")
    record = read_record(args.record)
    check_conditions(record)
    intent = intent_line(record)
    target = None
    if args.out:
        try:
            target = vs.output_file(args.out, (".png",))
        except Refusal as refusal:
            if str(refusal.cause) != "output_exists":
                raise
            raise Rejected("output_exists", file=av.shown_name(args.out)) from None
    data, font = tm.find_font(args.font)
    found = loaded({"sketch": args.sketch, "model": args.model, "after": args.after})
    for role in ("model", "after"):
        if record.get(f"{role}_sha256") != found[role][1]:
            raise Rejected("record_is_for_other_pictures", picture=role,
                           what_to_do="run record again, look at both pictures again and ask the user again")
    results, reasons = judge(record, found)
    badge = not reasons
    page, spots, box = page_of(intent, results, badge, found, tm.Typeface(data))
    report = {"schema": SCHEMA, "tool": "intent_page", "command": "make", "size": f"{SIZE[0]}x{SIZE[1]}",
              "badge": badge, "badge_box": box, "checks": results, "reasons": reasons, "pictures": spots, "font": font,
              "notes": [f"{role}:{note}" for role, (_, _, notes) in found.items() for note in notes],
              "source": SOURCE, "human_review_required": True}
    if args.check:
        av.emit({**report, "check": True, "ready": True})
        return 0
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
    make.add_argument("--record", action=Once, required=True, help="absolute path of the filled record (.json)")
    make.add_argument("--sketch", action=Once, required=True, help="absolute path of the line drawing (.png)")
    make.add_argument("--out", action=Once, help="absolute path of the new .png (not needed with --check)")
    make.add_argument("--font", action=Once,
                      help="absolute path of a font whose terms of use are the SIL Open Font License notice")
    make.add_argument("--check", action="store_true", help="only check; no file is made")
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
