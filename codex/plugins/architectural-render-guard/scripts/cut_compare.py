#!/usr/bin/env python3
"""cut_compare.py: put cuts of one space side by side and list the objects that do not match.

  sheet  --root FOLDER --cuts A B [C ...] --out NAME.png
         Write ONE new picture directly into the work folder (2..6 cuts side by side, numbered 1, 2, ...) and print
         the record skeleton with the sha256 of every cut. An existing file is never replaced.

  table  --root FOLDER --record FILE.json
         Read the record you typed (whether each object is the same in shape, colour and position) and print the
         mismatches as a table. Nothing is written.

The record:
  {"version": 1,
   "cuts": [{"id": "1-3f2a9c0b7d41", "image": "out/01.png", "sha256": "..."},
            {"id": "2-b08e5d1a44c7", "image": "out/02.png", "sha256": "..."}],
   "objects": [{"name": "green chair", "cuts": ["1-3f2a9c0b7d41", "2-b08e5d1a44c7"], "shape": "same",
                "color": "different", "position": "not_seen", "note": "darker in cut 2"}]}
Copy "cuts" from the skeleton as printed. An object names the cuts it was compared in by their ids (the number on the
sheet, then the start of the picture's sha256), so what was written for one picture is never read as another's: a
record with moved, replaced or retyped cuts is refused.
shape, color and position are same, different or not_seen. A name (1..60) and a note (0..120 characters) hold only
letters, digits, spaces and , . - ( ) %; 1..60 objects, each in at least two cuts.

The program never looks at the objects: what it prints is a summary of the record, filled in by whoever looked
(usually the AI). It is not a person's confirmation, not a check that the pictures show the same space, and objects
that are not in the record were not compared. Nothing is generated again and nothing is sent: the user decides.

Every path is a short relative path below --root (no drive, no .., no link). The pictures and the record are only read.
Exit code: 0 no mismatch recorded and every listed object judged in every cut, 1 a mismatch is recorded,
3 no mismatch recorded but something is unjudged, 2 refused (one fixed sentence, nothing typed is repeated).
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # before any import below: loading render_gate must not leave a __pycache__ folder

import argparse
import importlib.util
import io
import json
import os
import re
import secrets
import unicodedata
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("renderboss_render_gate", Path(__file__).resolve().with_name("render_gate.py"))
gate = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(gate)  # the held folders, the bounded readers and the picture decoder are render_gate's

from PIL import (
    Image,
    ImageDraw,
    ImageFont,
)

PROGRAM_NAME = "cut_compare.py"
MIN_CUTS, MAX_CUTS = 2, 6
MAX_OBJECTS = 60
MAX_NAME, MAX_NOTE = 60, 120
MAX_RECORD_BYTES = 256 * 1024
MAX_TOTAL_BYTES = 96 * 1024 * 1024  # all files of one command together
CELL, LABEL, COLUMNS = 640, 32, 3  # the sheet is at most 3 x 640 wide and 2 x (640 + 32) high
ASPECTS = ("shape", "color", "position")
JUDGEMENTS = ("same", "different", "not_seen")
PUNCTUATION = frozenset(" ,.-()%")  # no character that could make a link, a tag or a table cell of its own
SHEET_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.png")
SHA256 = re.compile(r"[0-9a-f]{64}")
SOURCE = ("a summary of the record typed by the caller; this program did not look at any object. Not a person's "
          "confirmation, not a check that the pictures show the same space, and objects that are not in the record "
          "were not compared")
NEXT = "the user decides whether a picture is made again; nothing is regenerated"
SENTENCES = {
    "record": "the record is not valid (see --help: version 1, 2..6 cuts with id, image and sha256, 1..60 objects with "
              "name, cuts (ids of this record's cuts), shape, color, position and, when wanted, note; allowed "
              "characters only; every object once, in at least two different cuts)",
    "cuts": "give 2..6 different cuts",
    "same_picture": "two cuts are the same picture",
    "hash": "a cut is not the file the record was made for (changed, replaced, moved or its id retyped); make the sheet "
            "and the record again",
    "sheet_name": "--out is not allowed (a name ending in .png with letters, digits, _ and - only, directly in the "
                  "work folder)",
    "exists": "the file named by --out already exists; give another name",
    "write": "the side by side picture could not be saved in the work folder",
}


def cut_id(number: int, digest: str) -> str:
    """The number on the sheet and the start of the picture's sha256."""
    return f"{number}-{digest[:12]}"


class SafeParser(argparse.ArgumentParser):
    """Argument errors never repeat anything typed."""

    def error(self, message: str):
        print(f"{PROGRAM_NAME}: error: {gate.USAGE_SENTENCE}", file=sys.stderr)
        raise SystemExit(2)


class Refused(Exception):
    def __init__(self, code: str, cut: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.cut = cut


def read_cut(guard, text: object, number: int):
    """One cut, read and decoded completely; a refusal names the cut by its number only."""
    try:
        data, _ = gate.read_inside(guard, text, gate.MAX_IMAGE_BYTES)
        return gate.decode(data)
    except gate.Refusal as exc:
        raise Refused(exc.code, number) from None


def publish(guard, name: str, data: bytes) -> None:
    """Save `data` as the new file `name` in the work folder: complete or not at all, never over another file.

    It is written under a name of this run first and then given its real name by a step that fails when that name
    exists. Only the file this run made is ever removed."""
    folder = guard.root
    if gate._lstat_in(folder, name) is not None:
        raise Refused("exists")
    temporary = f".{name}.{secrets.token_hex(8)}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    created = None
    try:
        with os.fdopen(gate._open_in(folder, temporary, flags, 0o600), "wb") as handle:
            created = os.fstat(handle.fileno())
            gate.require_inside(handle.fileno(), created, folder.status)
            handle.write(data)
        if gate._NT:  # on Windows a rename never replaces an existing name
            os.rename(os.path.join(folder.path, temporary), os.path.join(folder.path, name))
        else:  # elsewhere a rename would replace it, a hard link does not
            os.link(temporary, name, src_dir_fd=folder.descriptor, dst_dir_fd=folder.descriptor)
    except FileExistsError:
        raise Refused("exists") from None
    except (OSError, ValueError):
        raise Refused("write") from None
    finally:
        if created is not None:
            left = gate._lstat_in(folder, temporary)
            if left is not None and gate._same_file(created, left):
                try:
                    if gate._NT:
                        os.unlink(os.path.join(folder.path, temporary))
                    else:
                        os.unlink(temporary, dir_fd=folder.descriptor)
                except OSError:
                    print(f"{PROGRAM_NAME}: warning: a temporary .tmp file of this run is left in the work folder",
                          file=sys.stderr)


def draw_sheet(thumbnails: list) -> bytes:
    columns = min(len(thumbnails), COLUMNS)
    rows = (len(thumbnails) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * CELL, rows * (CELL + LABEL)), (64, 64, 64))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.load_default(size=24)
    except TypeError:  # Pillow 10.0 has one size only
        font = ImageFont.load_default()
    for index, picture in enumerate(thumbnails):
        left, top = (index % columns) * CELL, (index // columns) * (CELL + LABEL)
        draw.text((left + 8, top + 2), f"CUT {index + 1}", fill=(255, 255, 0), font=font)
        sheet.paste(picture, (left + (CELL - picture.width) // 2, top + LABEL + (CELL - picture.height) // 2))
    buffer = io.BytesIO()
    sheet.save(buffer, "PNG")
    return buffer.getvalue()


def sheet(guard, args: argparse.Namespace) -> tuple[dict, int]:
    if not SHEET_NAME.fullmatch(args.out):
        raise Refused("sheet_name")
    try:
        gate.split_relative(args.out)  # also refuses the names Windows keeps for devices
    except gate.Refusal:
        raise Refused("sheet_name") from None
    if not MIN_CUTS <= len(args.cuts) <= MAX_CUTS:
        raise Refused("cuts")
    cuts, thumbnails = [], []
    for number, text in enumerate(args.cuts, 1):
        picture = read_cut(guard, text, number)
        if any(item["sha256"] == picture.digest for item in cuts):
            raise Refused("same_picture", number)
        cuts.append({"id": cut_id(number, picture.digest), "image": text, "sha256": picture.digest})
        small = picture.rgb
        small.thumbnail((CELL, CELL), Image.LANCZOS)
        thumbnails.append(small)
    publish(guard, args.out, draw_sheet(thumbnails))
    return {"sheet": args.out, "record_skeleton": {"version": 1, "cuts": cuts, "objects": []}, "next": NEXT}, 0


def clean_text(value: object, low: int, high: int) -> str:
    if (not isinstance(value, str) or not low <= len(value) <= high or value != value.strip()
            or "www." in value.casefold()
            or any(c not in PUNCTUATION and unicodedata.category(c)[0] not in "LMN" for c in value)):
        raise Refused("record")
    return value


def parse_record(data: bytes) -> tuple[list[dict], list[dict]]:
    """The record with exactly the keys of --help; anything else is one fixed refusal."""
    def pairs(items):
        found = dict(items)
        if len(found) != len(items):
            raise ValueError
        return found

    def refuse_constant(_text):
        raise ValueError

    try:
        record = json.loads(data.decode("utf-8-sig"), object_pairs_hook=pairs, parse_constant=refuse_constant)
    except (ValueError, RecursionError):
        raise Refused("record") from None
    if (not isinstance(record, dict) or set(record) != {"version", "cuts", "objects"}
            or type(record["version"]) is not int or record["version"] != 1):
        raise Refused("record")
    cuts, objects = record["cuts"], record["objects"]
    if not isinstance(cuts, list) or not MIN_CUTS <= len(cuts) <= MAX_CUTS:
        raise Refused("record")
    for cut in cuts:
        if (not isinstance(cut, dict) or set(cut) != {"id", "image", "sha256"} or not isinstance(cut["image"], str)
                or not isinstance(cut["id"], str)
                or not isinstance(cut["sha256"], str) or not SHA256.fullmatch(cut["sha256"])):
            raise Refused("record")
    if not isinstance(objects, list) or not 1 <= len(objects) <= MAX_OBJECTS:
        raise Refused("record")
    names = set()
    for item in objects:
        if not isinstance(item, dict) or set(item) - {"note"} != {"name", "cuts", *ASPECTS}:
            raise Refused("record")
        name = clean_text(item["name"], 1, MAX_NAME)
        clean_text(item.get("note", ""), 0, MAX_NOTE)
        key = " ".join(unicodedata.normalize("NFKC", name).split()).casefold()  # one object, however it is typed
        refs = item["cuts"]
        if (key in names or not isinstance(refs, list) or len(refs) < 2
                or any(not isinstance(ref, str) for ref in refs)  # table() checks that each is a cut of this record
                or len(set(refs)) != len(refs)
                or any(item[aspect] not in JUDGEMENTS for aspect in ASPECTS)):
            raise Refused("record")
        names.add(key)
    return cuts, objects


def summarize(cuts: list[dict], objects: list[dict]) -> tuple[dict, int]:
    mismatches, unjudged = [], []
    numbers = {cut["id"]: number for number, cut in enumerate(cuts, 1)}
    for item in objects:
        compared = sorted(numbers[ref] for ref in item["cuts"])
        different = [aspect for aspect in ASPECTS if item[aspect] == "different"]
        not_seen = [aspect for aspect in ASPECTS if item[aspect] == "not_seen"]
        left_out = [n for n in range(1, len(cuts) + 1) if n not in compared]
        if different:
            mismatches.append({"name": item["name"], "cuts": compared, "different": different,
                               "note": item.get("note", "")})
        if not_seen or left_out:
            unjudged.append({"name": item["name"], "not_seen": not_seen, "cuts_not_compared": left_out})
    lines = []
    if mismatches:
        lines = ["| Object | Cuts | Shape | Color | Position | Note |", "| --- | --- | --- | --- | --- | --- |"]
        by_name = {item["name"]: item for item in objects}
        for row in mismatches:
            judged = " | ".join(by_name[row["name"]][aspect] for aspect in ASPECTS)
            lines.append(f"| {row['name']} | {', '.join(map(str, row['cuts']))} | {judged} | {row['note']} |")
    report = {"result": "mismatch_recorded" if mismatches else "no_mismatch_recorded",
              "coverage": "incomplete" if unjudged else "every_listed_object_judged",
              "source": SOURCE,
              "cuts": [{"cut": n, **cut} for n, cut in enumerate(cuts, 1)],
              "objects_listed": len(objects), "mismatches": mismatches, "unjudged": unjudged,
              "table": "\n".join(lines), "next": NEXT}
    return report, 1 if mismatches else 3 if unjudged else 0


def table(guard, args: argparse.Namespace) -> tuple[dict, int]:
    data, _ = gate.read_inside(guard, args.record, MAX_RECORD_BYTES)
    cuts, objects = parse_record(data)
    seen = set()
    for number, cut in enumerate(cuts, 1):
        if read_cut(guard, cut["image"], number).digest != cut["sha256"]:
            raise Refused("hash", number)
        if cut["sha256"] in seen:
            raise Refused("same_picture", number)
        if cut["id"] != cut_id(number, cut["sha256"]):  # the whole entry was moved, or the id was retyped
            raise Refused("hash", number)
        seen.add(cut["sha256"])
    ids = {cut["id"] for cut in cuts}
    if any(ref not in ids for item in objects for ref in item["cuts"]):  # written for another picture or order
        raise Refused("record")
    return summarize(cuts, objects)


def emit(report: dict) -> None:
    text = json.dumps(report, ensure_ascii=False, indent=2)
    try:
        text.encode(getattr(sys.stdout, "encoding", None) or "utf-8")
    except (UnicodeEncodeError, LookupError):
        text = json.dumps(report, indent=2)
    print(text)


def refuse(code: str, cut: int | None = None) -> int:
    label = "" if cut is None else f"cut {cut}: "
    print(f"{PROGRAM_NAME}: error: {label}{SENTENCES.get(code) or gate.SENTENCES[code]}", file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    parser = SafeParser(prog=PROGRAM_NAME, description=__doc__, allow_abbrev=False,
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("sheet", help="write the cuts side by side into one new picture", allow_abbrev=False)
    one.add_argument("--root", required=True, help="the work folder")
    one.add_argument("--cuts", required=True, nargs="+", help="2..6 pictures, relative to --root, in order")
    one.add_argument("--out", required=True, help="name of the new .png directly in --root")
    two = commands.add_parser("table", help="print the mismatches of a record as a table", allow_abbrev=False)
    two.add_argument("--root", required=True, help="the work folder")
    two.add_argument("--record", required=True, help="the record (JSON), relative to --root")
    args = parser.parse_args(argv)
    try:
        with gate.Guard() as guard:
            guard.budget = gate.Budget(MAX_TOTAL_BYTES)
            guard.open_root(args.root)
            report, code = sheet(guard, args) if args.command == "sheet" else table(guard, args)
    except Refused as exc:
        return refuse(exc.code, exc.cut)
    except gate.Refusal as exc:
        return refuse(exc.code)
    except (OSError, ValueError, MemoryError):
        return refuse("internal")
    emit(report)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
