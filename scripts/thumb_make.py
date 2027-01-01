"""thumb_make.py: draft thumbnails of an architectural work, for six places.

The pictures given (drawing, 3D, finished picture, before) are placed whole - never cut, never stretched, never under
words - and the words of a .json file, written by the user, are set on a plain background. Two drafts (a and b) are made
for each place and the user picks one. No picture is made by an AI, and nothing is posted or sent. One JSON line is the
answer (exit 0 done, 2 refused, 3 no result).

The words file: {"title": "one line" or ["two", "lines"], "line": "one short description",
"labels": {"plan": ..., "model": ..., "after": ..., "before": ...}, "places": {"litly": {"title": ...}}}
Only "title" is needed. Nothing is added to these words, broken into lines or shortened.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # before any import below: loading video_motion must not leave a __pycache__ folder

import argparse
import importlib.util
import json
import math
import os
import re
import struct
import unicodedata
import warnings
from io import BytesIO
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("renderboss_video_motion",
                                               Path(__file__).resolve().with_name("video_motion.py"))
vm = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(vm)  # the font, picture, file and work folder helpers are the video tools'
vs, av = vm.vs, vm.av
Refusal, Failed, Rejected = vm.Refusal, vm.Failed, vm.Rejected

PROGRAM_NAME = "thumb_make.py"
SCHEMA = 1
PLACES = {"youtube": (1280, 720), "instagram": (1920, 1080), "linkedin": (1200, 627), "behance": (1616, 1264),
          "portfolio": (1600, 900), "litly": (1080, 1080)}  # sizes chosen by the user
VARIANTS = ("a", "b")
STEPS = ("plan", "model", "after")
ROLES = (*STEPS, "before")
MAX_DETAILS = 2
FORMATS = ("png", "jpg")
TONES = ("dark", "light")
LIGHT_PLACES = ("linkedin",)  # "bright and calm"

MAX_WORDS_BYTES = 4096
MAX_LINE_CHARS = 60
MAX_TITLE_LINES = 2
PLAY_SIGNS = "▶▷►▻⏵⏯"  # a play button, or what looks like one
FONT_NAMES = ("NotoSansKR-Bold.ttf", "NotoSansKR-VF.ttf")  # looked for; no font comes with this program
# The license's own notice in the forms that installed OFL fonts carry, spacing aside. Every record of the terms of use
# has to be one of them from its first character to its last: an added sentence or another record refuses the font.
OFL_NOTICE = re.compile(
    r"This Font Software is licensed under the SIL Open Font License, Version 1\.1\."
    r"(?: This license is available with a FAQ at: https?://(?:scripts\.sil\.org/OFL|openfontlicense\.org)\.?)?"
    r"(?: This Font Software is distributed on an (?:\"AS IS\"|‘AS IS’) BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY "
    r"KIND, either express or implied\. See the SIL Open Font License for the specific language, permissions and "
    r"limitations governing your use of this Font Software\.)?", re.IGNORECASE | re.ASCII)

MAX_UPSCALE = 1.25  # a small picture is enlarged this much at most
SHAPE_TOLERANCE = 0.02  # before and after must have the same shape within this
KEPT_SIDE = 3000  # a larger picture is made smaller in memory once; no draft needs more
MARGIN_RATIO, GAP_RATIO = 0.045, 0.028  # of the shorter side of the draft, as are all text sizes
TITLE_RATIO = {"youtube": 0.11, "instagram": 0.075, "linkedin": 0.09, "behance": 0.065, "portfolio": 0.075,
               "litly": 0.105}
TITLE_LEAST = 0.06
LINE_RATIO, LINE_LEAST = 0.042, 0.03
LABEL_RATIO, LABEL_LEAST = 0.034, 0.024
LINE_HEIGHT = 1.35
SMALL_BESIDE = 0.6  # a picture in the column beside the main one is at most this much of the room's height
LEAST_PICTURE_ROOM = 0.35  # of the height: words that leave less than this to the pictures are too much


# ---------------------------------------------------------------- words

def clean_line(value: object) -> str:
    if not isinstance(value, str):
        raise Refusal("words_not_understood")
    # composed letters: without it, Korean typed as separate jamo is drawn spread out
    text = unicodedata.normalize("NFC", value).strip()
    if not text:
        raise Refusal("text_empty")
    for letter in text:
        category = unicodedata.category(letter)
        if category.startswith("C") or category in ("Zl", "Zp"):
            raise Rejected("text_control_characters", code_points=[f"U+{ord(letter):04X}"])
        if letter in PLAY_SIGNS:
            raise Rejected("play_button_sign", code_points=[f"U+{ord(letter):04X}"])
    if len(text) > MAX_LINE_CHARS:
        raise Rejected("text_too_long", most_characters_in_a_line=MAX_LINE_CHARS)
    return text


def clean_words(raw: object, allowed: tuple[str, ...]) -> dict:
    if not isinstance(raw, dict) or not set(raw) <= set(allowed):
        raise Refusal("words_not_understood")
    words: dict = {}
    if "title" in raw:
        lines = raw["title"] if isinstance(raw["title"], list) else [raw["title"]]
        if not 1 <= len(lines) <= MAX_TITLE_LINES:
            raise Rejected("text_too_long", most_title_lines=MAX_TITLE_LINES)
        words["title"] = [clean_line(line) for line in lines]
    if "line" in raw:
        words["line"] = None if raw["line"] is None else clean_line(raw["line"])
    if "labels" in raw:
        labels = raw["labels"]
        if not isinstance(labels, dict) or not set(labels) <= set(ROLES):
            raise Refusal("words_not_understood")
        words["labels"] = {role: clean_line(text) for role, text in labels.items()}
    return words


def read_words(path: str) -> tuple[dict, dict]:
    """The words of every place, and the words a place has of its own."""
    handle, _, _ = av.open_input(path, (".json",), MAX_WORDS_BYTES)
    with handle:
        data = handle.read(MAX_WORDS_BYTES + 1)
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Refusal("text_encoding_unknown") from None

    def once(items):
        if len(items) != len({key for key, _ in items}):
            raise Refusal("words_not_understood")
        return dict(items)

    try:
        raw = json.loads(text, object_pairs_hook=once)
    except (ValueError, RecursionError):
        raise Refusal("words_not_understood") from None
    own = raw.pop("places", {}) if isinstance(raw, dict) else {}
    common = clean_words(raw, ("title", "line", "labels"))
    if "title" not in common:
        raise Refusal("text_empty")
    if not isinstance(own, dict) or not set(own) <= set(PLACES):
        raise Refusal("words_not_understood")
    return common, {place: clean_words(words, ("title", "line", "labels")) for place, words in own.items()}


def every_line(common: dict, own: dict) -> list[str]:
    lines: list[str] = []
    for words in (common, *own.values()):
        lines += words.get("title", [])
        lines += [words["line"]] if words.get("line") else []
        lines += words.get("labels", {}).values()
    return lines


# ---------------------------------------------------------------- font

def font_names(data: bytes) -> dict:
    """What the font file says about itself: copyright (name 0) and terms of use (name 13)."""
    found: dict = {0: [], 13: []}
    try:
        start = struct.unpack_from(">I", data, 12)[0] if data[:4] == b"ttcf" else 0
        for number in range(struct.unpack_from(">H", data, start + 4)[0]):
            tag, _, offset, length = struct.unpack_from(">4sIII", data, start + 12 + 16 * number)
            if tag == b"name":
                break
        else:
            return found
        table = data[offset:offset + length]
        _, records, strings = struct.unpack_from(">HHH", table, 0)
        for number in range(records):
            platform, _, _, name, size, at = struct.unpack_from(">6H", table, 6 + 12 * number)
            if name == 13 or name == 0 and platform in (0, 1, 3):  # terms of use: a record of any platform counts
                raw = table[strings + at:strings + at + size]
                if len(raw) != size:  # a record cut short would be judged by its beginning only
                    raise Refusal("font_unreadable")
                encoding = "mac_roman" if platform == 1 else "utf-16-be" if platform in (0, 3) else "latin-1"
                found[name].append(raw.decode(encoding, "replace"))
    except struct.error:
        raise Refusal("font_unreadable") from None
    return found


def printable(text: str, most: int = 200) -> str:
    return "".join(letter if letter.isprintable() else " " for letter in text)[:most].strip()


def confirmed_font(path: str) -> tuple[bytes, dict] | None:
    """The font and what it says, only when its terms of use are the SIL Open Font License notice and nothing else."""
    data = vm.load_font_file(path)
    names = font_names(data)
    if not names[13] or not all(OFL_NOTICE.fullmatch(" ".join(text.split())) for text in names[13]):
        return None
    return data, {"file": av.shown_name(path), "copyright": printable(names[0][0]) if names[0] else "",
                  "license": printable(names[13][0]),
                  "checked": "the font file's own words; not compared with the publisher of the font"}


def find_font(given: str | None) -> tuple[bytes, dict]:
    if given:
        found = confirmed_font(given)
        if found is None:
            raise Rejected("font_terms_not_confirmed", file=av.shown_name(given))
        return found
    windows = os.environ.get("WINDIR") or os.environ.get("SYSTEMROOT")
    local = os.environ.get("LOCALAPPDATA")
    folders = ([os.path.join(windows, "Fonts")] if windows else []) + (
        [os.path.join(local, "Microsoft", "Windows", "Fonts")] if local else [])
    for name in FONT_NAMES:
        for folder in folders:
            try:
                found = confirmed_font(os.path.join(folder, name))
            except Refusal:
                continue
            if found is not None:
                return found
    raise Rejected("font_not_found", looked_for=list(FONT_NAMES),
                   what_to_do="get Noto Sans KR (SIL Open Font License) yourself and give it with --font")


class Typeface:
    """One font file at any size; a variable font also gives its named weight."""

    def __init__(self, data: bytes) -> None:
        self.data, self.made = data, {}

    def at(self, size: int, weight: str):
        if (size, weight) not in self.made:
            _, _, ImageFont = vm.drawing_tools()
            try:
                font = ImageFont.truetype(BytesIO(self.data), size)
            except Exception:  # noqa: BLE001 - whatever the font reader says stays inside
                raise Refusal("font_unreadable") from None
            try:
                if weight.encode() in font.get_variation_names():
                    font.set_variation_by_name(weight)
            except Exception:  # noqa: BLE001, S110 - a font with one weight only
                pass
            self.made[(size, weight)] = font
        return self.made[(size, weight)]

    def missing(self, lines: list[str]) -> list[str]:
        """The letters of these lines the font has no shape for."""
        try:
            return vm.missing_letters(self.at(40, "Regular"), 40, lines)
        except Refusal:
            raise
        except Exception:  # noqa: BLE001 - whatever the font reader says stays inside
            raise Refusal("font_unreadable") from None


# ---------------------------------------------------------------- pictures

def load_picture(path: str) -> dict:
    picture, notes = vs.load_photo(vs.input_file(path, vs.PHOTO_EXTENSIONS, vs.MAX_PHOTO_BYTES))
    size = picture.size
    Image = vm.drawing_tools()[0]
    picture.thumbnail((KEPT_SIDE, KEPT_SIDE), Image.Resampling.LANCZOS)
    return {"image": picture, "size": size, "notes": notes}


# ---------------------------------------------------------------- layout

class Part:
    """Something measured and not yet placed: its size, and how to put it down with its top left corner at x, y."""

    def __init__(self, width: int, height: int, put) -> None:
        self.width, self.height, self.put = width, height, put


class Draft:
    """One draft of one place: where each picture and each line goes. Nothing is drawn or written here."""

    def __init__(self, place: str, words: dict, pictures: dict, typeface: Typeface) -> None:
        self.place, self.words, self.pictures, self.typeface = place, words, pictures, typeface
        self.width, self.height = PLACES[place]
        self.short = min(self.width, self.height)
        self.margin, self.gap = round(self.short * MARGIN_RATIO), round(self.short * GAP_RATIO)
        self.placed: list[dict] = []
        self.texts: list[dict] = []
        self.bars: list[tuple[int, int, int, int]] = []
        self.title_size = 0
        self.line_drawn = False
        self.main = next(role for role in reversed(STEPS) if role in pictures)  # after, else model, else plan
        self.details = [key for key in pictures if key.startswith("detail")]

    # ---------------------------------------- words

    def sized(self, lines: list[str], ratio: float, least: float, weight: str, room: int) -> tuple:
        """The largest size, from `ratio` down to `least`, at which every line fits in `room`."""
        missing = self.typeface.missing(lines)  # here: only words that a draft asked for is going to draw
        if missing:
            raise Rejected("letters_missing_in_font", code_points=missing[:20])
        smallest = max(1, round(self.short * least))
        size = max(smallest, round(self.short * ratio))
        while True:
            font = self.typeface.at(size, weight)
            widest = max(font.getlength(line) for line in lines)
            if widest <= room:
                return font, size, math.ceil(widest)
            if size <= smallest:
                raise Rejected("text_too_wide", place=self.place,
                               percent_of_room=round(100 * widest / max(1, room)))
            size -= 1

    def text(self, lines: list[str], sized: tuple, align: str, kind: str, room: int) -> Part:
        """A block of lines inside a column `room` wide, aligned to its middle or its left side."""
        font, size, widest = sized
        high = round(size * LINE_HEIGHT)

        def put(x: int, y: int) -> None:
            left = x + (room - widest) // 2 if align == "middle" else x
            self.texts.append({"x": left, "y": y, "width": widest, "height": high * len(lines), "lines": lines,
                               "font": font, "high": high, "align": align, "kind": kind})

        return Part(room, high * len(lines), put)

    def heading(self, room: int, align: str, line: bool) -> Part:
        """The title, a short accent bar, and the description line when this place has room for one."""
        title_words = self.words["title"]
        if self.place == "litly" and len(title_words) > 1:
            raise Rejected("one_title_line_only", place=self.place)
        title = self.sized(title_words, TITLE_RATIO[self.place], TITLE_LEAST, "Bold", room)
        self.title_size = title[1]
        parts = [self.text(title_words, title, align, "title", room)]
        bar_high, bar_wide = max(4, title[1] // 11), min(room, round(self.short * 0.09))
        parts.append(Part(room, bar_high, lambda x, y: self.bars.append(
            (x + (room - bar_wide) // 2 if align == "middle" else x, y, bar_wide, bar_high))))
        if line and self.words.get("line"):
            parts.append(self.description(room, align))
        return self.below(parts, self.gap // 2)

    def description(self, room: int, align: str) -> Part:
        words = [self.words["line"]]
        part = self.text(words, self.sized(words, LINE_RATIO, LINE_LEAST, "Regular", room), align, "line", room)

        def put(x: int, y: int) -> None:
            self.line_drawn = True
            part.put(x, y)

        return Part(part.width, part.height, put)

    def below(self, parts: list[Part], gap: int | None = None) -> Part:
        """The parts one under another, each in the middle of the widest."""
        gap = self.gap if gap is None else gap
        wide = max((part.width for part in parts), default=0)
        high = sum(part.height for part in parts) + gap * max(0, len(parts) - 1)

        def put(x: int, y: int) -> None:
            for part in parts:
                part.put(x + (wide - part.width) // 2, y)
                y += part.height + gap

        return Part(wide, high, put)

    # ---------------------------------------- pictures

    def label_high(self, keys: list[str]) -> int:
        labels = self.words.get("labels", {})
        if not any(key in labels for key in keys):
            return 0
        return round(round(self.short * LABEL_RATIO) * LINE_HEIGHT) + self.gap // 3

    def picture(self, key: str, room_wide: int, room_high: int) -> Part:
        """One whole picture as large as the room allows, with its label (if the user wrote one) under it."""
        source_wide, source_high = self.pictures[key]["size"]
        role = "detail" if key.startswith("detail") else key
        if key == "before":
            self.check_same_shape()
        label = self.words.get("labels", {}).get(key)
        label_room = self.label_high([key])
        factor = min(room_wide / source_wide, (room_high - label_room) / source_high)
        if factor > MAX_UPSCALE:
            least = factor / MAX_UPSCALE
            raise Rejected("picture_too_small", place=self.place, role=role,
                           picture_size=f"{source_wide}x{source_high}",
                           least_size=f"{math.ceil(source_wide * least)}x{math.ceil(source_high * least)}")
        wide, high = int(source_wide * factor + 1e-6), int(source_high * factor + 1e-6)
        if min(wide, high) < vs.MIN_SIDE:
            raise Rejected("picture_shape_does_not_fit", place=self.place, role=role,
                           picture_size=f"{source_wide}x{source_high}")
        words = None
        if label:
            words = self.text([label], self.sized([label], LABEL_RATIO, LABEL_LEAST, "Regular", wide), "middle",
                              "label", wide)

        def put(x: int, y: int) -> None:
            self.placed.append({"key": key, "role": role, "x": x, "y": y, "width": wide, "height": high,
                                "scale_percent": round(100 * wide / source_wide, 1)})
            if words:
                words.put(x, y + high + self.gap // 3)

        return Part(wide, high + label_room, put)

    def check_same_shape(self) -> None:
        before, after = self.pictures["before"]["size"], self.pictures[self.main]["size"]
        if abs((before[0] / before[1]) / (after[0] / after[1]) - 1) > SHAPE_TOLERANCE:
            raise Rejected("views_differ_in_shape", place=self.place, before_size=f"{before[0]}x{before[1]}",
                           picture_size=f"{after[0]}x{after[1]}",
                           what_to_do="give pictures of one view, or leave out --before")

    def beside_each_other(self, parts: list[Part]) -> Part:
        high = max(part.height for part in parts)
        wide = sum(part.width for part in parts) + self.gap * (len(parts) - 1)

        def put(x: int, y: int) -> None:
            for part in parts:
                part.put(x, y + (high - part.height) // 2)
                x += part.width + self.gap

        return Part(wide, high, put)

    def row(self, keys: list[str], wide: int, high: int) -> Part:
        slot = (wide - self.gap * (len(keys) - 1)) // len(keys)
        return self.beside_each_other([self.picture(key, slot, high) for key in keys])

    def column(self, keys: list[str], wide: int, high: int) -> Part:
        slot = min((high - self.gap * (len(keys) - 1)) // len(keys), round(high * SMALL_BESIDE))  # they stay small
        return self.below([self.picture(key, wide, slot) for key in keys])

    def large(self, wide: int, high: int) -> Part:
        """The main picture alone, as large as the room allows."""
        return self.row([self.main], wide, high)

    def with_column(self, side: list[str], wide: int, high: int) -> Part:
        """The main picture large, the others small in a column to its right."""
        if not side:
            return self.row([self.main], wide, high)
        column = self.column(side, round(wide * 0.27), high)
        return self.beside_each_other([self.row([self.main], wide - column.width - self.gap, high), column])

    def small(self, keys: list[str]) -> Part | None:
        """Small pictures side by side (the before picture, the details)."""
        if not keys:
            return None
        room_high = round(self.height * 0.17) + self.label_high(keys)
        return self.beside_each_other([self.picture(key, round(self.width * 0.24), room_high) for key in keys])

    def band(self, words: Part | None, keys: list[str]) -> Part | None:
        """A strip across the draft: the words on the left (in the middle when alone), small pictures on the right."""
        small = self.small(keys)
        if small is None:
            return words
        wide = self.width - 2 * self.margin
        high = max(small.height, words.height if words else 0)

        def put(x: int, y: int) -> None:
            if words:
                words.put(x, y + (high - words.height) // 2)
                small.put(x + wide - small.width, y + high - small.height)
            else:
                small.put(x + (wide - small.width) // 2, y)

        return Part(wide, high, put)

    def room_beside(self, keys: list[str]) -> int:
        """The width left for words next to small pictures in a band."""
        wide = self.width - 2 * self.margin
        small = self.small(keys)
        return wide if small is None else wide - small.width - self.gap

    # ---------------------------------------- whole pages

    def stacked(self, head: Part | None, body, foot: Part | None) -> None:
        """Words at the top and the bottom, the pictures in the middle of what is left."""
        wide = self.width - 2 * self.margin
        top = self.margin + (head.height + self.gap if head else 0)
        bottom = self.height - self.margin - (foot.height + self.gap if foot else 0)
        if bottom - top < self.height * LEAST_PICTURE_ROOM:
            raise Rejected("text_takes_too_much", place=self.place)
        group = body(wide, bottom - top)
        # what is not needed is shared out, so that the words stay near the pictures
        spare = (bottom - top - group.height) // 2
        if head:
            head.put(self.margin + (wide - head.width) // 2, self.margin + spare // 2)
        group.put(self.margin + (wide - group.width) // 2, top + spare)
        if foot:
            foot.put(self.margin + (wide - foot.width) // 2, self.height - self.margin - foot.height - spare // 2)

    def edge_to_edge(self, foot: Part) -> None:
        """The main picture from side to side at the top when it fits so; otherwise inside the margins."""
        room = self.height - foot.height - 2 * self.margin
        wide, high = self.pictures[self.main]["size"]
        if self.width * high / wide + self.label_high([self.main]) > room:
            self.stacked(None, self.large, foot)
            return
        picture = self.picture(self.main, self.width, room)
        picture.put(0, 0)
        foot.put(self.margin, picture.height + (self.height - picture.height - foot.height) // 2)

    def side_by_side(self, words_left: bool, keys_under_words: list[str], body, line: bool) -> None:
        """A column of words next to the pictures."""
        wide, high = self.width - 2 * self.margin, self.height - 2 * self.margin
        column = round(wide * 0.34)
        parts = [self.heading(column, "middle", line)]
        if keys_under_words:
            parts.append(self.column(keys_under_words, round(column * 0.7), round(high * 0.4)))
        words = self.below(parts)
        if words.height > high:
            raise Rejected("text_takes_too_much", place=self.place)
        group = body(wide - column - self.gap * 2, high)
        spare = (wide - column - self.gap * 2 - group.width) // 2
        group_x = self.margin + spare + (column + self.gap * 2 if words_left else 0)
        words_x = self.margin if words_left else self.margin + wide - column
        words.put(words_x + (column - words.width) // 2, self.margin + (high - words.height) // 2)
        group.put(group_x, self.margin + (high - group.height) // 2)


# Each of these sets one draft of one place. `beside` asks for the words in a column next to the pictures.

def youtube(draft: Draft, variant: str, beside: bool) -> None:
    wide = draft.width - 2 * draft.margin
    before = ["before"] if "before" in draft.pictures else []
    if variant == "a":
        line = draft.description(draft.room_beside(draft.details), "middle") if draft.words.get("line") else None
        draft.stacked(draft.heading(wide, "middle", False),
                      lambda w, h: draft.row([*before, draft.main], w, h), draft.band(line, draft.details))
    elif beside:
        draft.side_by_side(False, draft.details, draft.large, True)
    else:
        words = draft.heading(draft.room_beside(draft.details), "left" if draft.details else "middle", True)
        draft.stacked(None, lambda w, h: draft.with_column(before, w, h), draft.band(words, draft.details))


def instagram(draft: Draft, variant: str, beside: bool) -> None:
    head = draft.heading(draft.width - 2 * draft.margin, "middle", False)  # as few words as can be: no line
    keys = (["before"] if "before" in draft.pictures else []) + [draft.main]
    draft.stacked(head if variant == "a" else None, lambda w, h: draft.row(keys, w, h),
                  head if variant == "b" else None)


def linkedin(draft: Draft, variant: str, beside: bool) -> None:
    wide = draft.width - 2 * draft.margin
    steps = [role for role in STEPS if role in draft.pictures]
    keys = steps if len(steps) > 1 else (["before"] if "before" in draft.pictures else []) + [draft.main]
    if beside:
        draft.side_by_side(False, [], lambda w, h: draft.row(keys, w, h), True)
        return
    line = draft.description(wide, "middle") if draft.words.get("line") else None
    head = draft.heading(wide, "middle", False)
    if variant == "a":
        draft.stacked(head, lambda w, h: draft.row(keys, w, h), line)
    elif len(steps) > 1:
        draft.stacked(head, lambda w, h: draft.with_column([role for role in steps if role != draft.main], w, h), line)
    else:
        draft.stacked(None, lambda w, h: draft.row(keys, w, h), draft.below([head, line] if line else [head]))


def behance(draft: Draft, variant: str, beside: bool) -> None:
    body = draft.large
    if beside:
        draft.side_by_side(True, [], body, False)
    elif variant == "a":
        draft.edge_to_edge(draft.heading(draft.width - 2 * draft.margin, "middle", False))
    else:
        draft.margin = round(draft.short * 0.065)  # a frame around the picture
        draft.stacked(None, body, draft.heading(draft.width - 2 * draft.margin, "left", False))


def portfolio(draft: Draft, variant: str, beside: bool) -> None:
    before = ["before"] if "before" in draft.pictures else []
    body = draft.large
    if beside:
        draft.side_by_side(variant == "a", before, body, True)
    elif variant == "a":
        words = draft.heading(draft.room_beside(before), "left" if before else "middle", True)
        draft.stacked(None, body, draft.band(words, before))
    else:  # no room for a column: the strip goes to the top
        words = draft.heading(draft.room_beside(before), "left" if before else "middle", True)
        draft.stacked(draft.band(words, before), body, None)


def litly(draft: Draft, variant: str, beside: bool) -> None:
    wide = draft.width - 2 * draft.margin
    before = ["before"] if "before" in draft.pictures else []
    body = draft.large
    if beside:
        draft.side_by_side(True, before, body, False)
        return
    head = draft.heading(wide, "middle", False)
    source_wide, source_high = draft.pictures[draft.main]["size"]
    if variant == "b" and before and source_high > source_wide:  # a tall picture is larger with "before" beside it
        draft.stacked(head, lambda w, h: draft.with_column(before, w, h), None)
        return
    small = draft.small(before)
    if variant == "a":
        draft.stacked(None, body, draft.below([head, small] if small else [head]))
    else:
        draft.stacked(head, body, small)


PAGES = {"youtube": youtube, "instagram": instagram, "linkedin": linkedin, "behance": behance,
         "portfolio": portfolio, "litly": litly}


def hero_area(draft: Draft) -> int:
    return next(spot["width"] * spot["height"] for spot in draft.placed if spot["key"] == draft.main)


def lay_out(place: str, variant: str, words: dict, pictures: dict, typeface: Typeface) -> Draft:
    """The draft of one place. Where words can also stand next to the pictures, that is tried as well:
    an a-draft takes the way that shows the main picture larger; a b-draft that is meant to have a column
    does without it when the words are too wide for one (a title is never broken into lines by this program)."""
    def made(beside: bool) -> Draft:
        draft = Draft(place, words, pictures, typeface)
        PAGES[place](draft, variant, beside)
        return draft

    column_b = variant == "b" and (
        place == "portfolio"
        or (place == "youtube" and "before" not in pictures)
        or (place == "linkedin" and sum(role in pictures for role in STEPS) < 2))
    if column_b:
        try:
            return made(True)
        except Refusal:
            return made(False)
    if variant == "a" and place in ("behance", "portfolio", "litly"):
        found, refused = [], []
        for beside in (False, True):
            try:
                found.append(made(beside))
            except Refusal as refusal:
                refused.append(refusal)
        if not found:
            raise refused[0]
        return max(found, key=hero_area)  # equal: the plain way
    return made(False)


# ---------------------------------------------------------------- colours and drawing

def luminance(color) -> float:
    return 0.2126 * color[0] + 0.7152 * color[1] + 0.0722 * color[2]


def palette(picture, tone: str, accent: tuple[int, int, int] | None) -> dict:
    """The background and the accent come from the main picture of the work, so that two works do not look alike."""
    data = picture.resize((48, 48)).tobytes()
    pixels = [tuple(data[at:at + 3]) for at in range(0, len(data), 3)]
    mean = [sum(pixel[part] for pixel in pixels) / len(pixels) for part in range(3)]
    dark = tone == "dark"
    ground = tuple(round(12 + part * 0.14) if dark else round(234 + part * 0.07) for part in mean)
    text = (255, 255, 255) if dark else (24, 24, 24)
    if accent is None:
        vivid = sorted(pixels, key=lambda pixel: max(pixel) - min(pixel), reverse=True)[:len(pixels) // 20]
        accent = tuple(round(sum(pixel[part] for pixel in vivid) / len(vivid)) for part in range(3))
        while abs(luminance(accent) - luminance(ground)) < 70:  # it has to be seen
            accent = tuple((part + goal + 1) // 2 for part, goal in zip(accent, text))
    return {"ground": ground, "title": text, "line": (212, 212, 212) if dark else (72, 72, 72),
            "label": (212, 212, 212) if dark else (72, 72, 72), "accent": accent}


def draw(draft: Draft, colors: dict, target: str, kind: str) -> None:
    Image, ImageDraw, _ = vm.drawing_tools()
    page = Image.new("RGB", (draft.width, draft.height), colors["ground"])
    for spot in draft.placed:
        picture = draft.pictures[spot["key"]]["image"]
        page.paste(picture.resize((spot["width"], spot["height"]), Image.Resampling.LANCZOS), (spot["x"], spot["y"]))
    pen = ImageDraw.Draw(page)
    for x, y, wide, high in draft.bars:
        pen.rectangle((x, y, x + wide - 1, y + high - 1), fill=colors["accent"])
    for block in draft.texts:
        middle = block["align"] == "middle"
        across = block["x"] + (block["width"] / 2 if middle else 0)
        for number, line in enumerate(block["lines"]):
            pen.text((across, block["y"] + block["high"] * (number + 0.5)), line, font=block["font"],
                     fill=colors[block["kind"]], anchor="mm" if middle else "lm")
    if kind == "jpg":
        page.save(target, quality=92, subsampling=0)
    else:
        page.save(target)


# ---------------------------------------------------------------- the run

def color_value(text: str) -> tuple[int, int, int]:
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", text):
        raise Refusal("usage")
    return int(text[1:3], 16), int(text[3:5], 16), int(text[5:7], 16)


def check_name(name: str) -> str:
    if not re.fullmatch(r'[^\\/:*?"<>|\x00-\x1f]{1,60}', name) or name.startswith("."):
        raise Refusal("name_not_usable")
    return name


def given_pictures(args: argparse.Namespace) -> dict:
    paths = {role: getattr(args, role) for role in ROLES if getattr(args, role)}
    if not any(role in paths for role in STEPS):
        raise Rejected("no_result_picture", give_one_of=["--after", "--model", "--plan"])
    details = args.detail or []
    if len(details) > MAX_DETAILS:
        raise Rejected("too_many_details", most=MAX_DETAILS)
    paths.update({f"detail{number}": path for number, path in enumerate(details, 1)})
    if len({os.path.normcase(os.path.abspath(path)) for path in paths.values()}) != len(paths):
        raise Refusal("same_picture_twice")
    return {key: load_picture(path) for key, path in paths.items()}


def target_paths(args: argparse.Namespace, places: list[str]) -> dict:
    targets = {}
    for place in places:
        for variant in VARIANTS:
            name = f"{args.name}-{place}-{variant}.{args.format}"
            try:
                targets[(place, variant)] = vs.output_file(os.path.join(args.out_dir, name), ("." + args.format,))
            except Refusal as refusal:
                if str(refusal.cause) != "output_exists":
                    raise
                raise Rejected("output_exists", file=name) from None
    return targets


def described(draft: Draft, variant: str) -> dict:
    used = {spot["key"] for spot in draft.placed}
    unused = [key for key in draft.pictures if key not in used]
    labels = draft.words.get("labels", {})
    return {"place": draft.place, "variant": variant, "size": f"{draft.width}x{draft.height}",
            "title_size": draft.title_size,
            "pictures": [{key: value for key, value in spot.items() if key != "key"} for spot in draft.placed],
            "text_boxes": [{key: block[key] for key in ("kind", "x", "y", "width", "height")}
                           for block in draft.texts],
            "not_used": unused,
            "line_not_drawn": bool(draft.words.get("line")) and not draft.line_drawn,
            "labels_not_drawn": [role for role in labels if role not in used]}


def run(args: argparse.Namespace) -> int:
    vm.drawing_tools()
    if args.name:
        check_name(args.name)
    if not args.check and not (args.out_dir and args.name):
        raise Refusal("usage")
    places = list(dict.fromkeys(args.places))
    common, own = read_words(args.words_file)
    data, font = find_font(args.font)
    typeface = Typeface(data)
    targets = target_paths(args, places) if args.out_dir and args.name else {}
    pictures = given_pictures(args)
    # every draft is laid out before anything is written: what cannot be done for one place leaves no file at all
    drafts = [(lay_out(place, variant, {**common, **own.get(place, {})}, pictures, typeface), variant)
              for place in places for variant in VARIANTS]
    notes = [f"{key}:{note}" for key, picture in pictures.items() for note in picture["notes"]]
    if any("가상" in line for line in every_line(common, own)):
        notes.append("says_virtual")
    if any(spot["key"] == "before" for draft, _ in drafts for spot in draft.placed):
        notes.append("same_view_not_checked")
    report: dict = {"schema": SCHEMA, "tool": "thumb_make", "font": font, "format": args.format, "notes": notes,
                    "outputs": [described(draft, variant) for draft, variant in drafts],
                    "human_review_required": True}
    if args.check:
        report.update({"check": True, "ready": True})
        av.emit(report)
        return 0
    order = [targets[(draft.place, variant)] for draft, variant in drafts]
    written: list[str] = []
    try:
        with vs.work_folder(order[0], report) as folder:
            made = []
            for number, (draft, variant) in enumerate(drafts):
                tone = args.tone or ("light" if draft.place in LIGHT_PLACES else "dark")
                colors = palette(pictures[draft.main]["image"], tone, args.accent)
                made.append(os.path.join(folder, f"{number}.{args.format}"))
                try:
                    draw(draft, colors, made[-1], args.format)
                except OSError:
                    raise Failed("write_failed") from None
                report["outputs"][number]["bytes"] = os.path.getsize(made[-1])
            for number, (source, target) in enumerate(zip(made, order)):
                vs.publish(source, target)
                written.append(av.shown_name(target))
                report["outputs"][number]["file"] = written[-1]
    except BaseException as stopped:  # Ctrl+C too, also while the work folder is removed: what is there is said
        stopped.files_written = written
        raise
    av.emit(report)
    return 0


# ---------------------------------------------------------------- command line

def build_parser() -> argparse.ArgumentParser:
    parser = av.QuietParser(prog=PROGRAM_NAME, description=__doc__, allow_abbrev=False,
                            formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--words-file", required=True, help="absolute path of a UTF-8 .json file with the words")
    parser.add_argument("--for", dest="places", nargs="+", required=True, choices=tuple(PLACES), help="the places")
    parser.add_argument("--after", help="absolute path of the finished picture (.png, .jpg or .webp; only read)")
    parser.add_argument("--model", help="absolute path of a picture of the 3D model")
    parser.add_argument("--plan", help="absolute path of a picture of the drawing")
    parser.add_argument("--before", help="absolute path of a picture of the same view before the work")
    parser.add_argument("--detail", action="append", help="absolute path of a small picture of the inside (up to 2)")
    parser.add_argument("--out-dir", help="absolute path of an existing folder for the drafts (not needed with --check)")
    parser.add_argument("--name", help="the start of the file names: <name>-<place>-<a|b>.<format>")
    parser.add_argument("--format", choices=FORMATS, default="png", help="png (default) or jpg")
    parser.add_argument("--tone", choices=TONES, help="background (default: light for linkedin, dark for the others)")
    parser.add_argument("--accent", type=color_value, help="#RRGGBB of the accent bar (default: from the main picture)")
    parser.add_argument("--font", help="absolute path of a font whose terms of use are the SIL Open Font License notice")
    parser.add_argument("--check", action="store_true", help="only check that everything fits; no file is made")
    return parser


def answer(fields: dict) -> None:
    try:
        av.emit({"schema": SCHEMA, "tool": "thumb_make", **fields})
    except (OSError, KeyboardInterrupt):
        pass  # the answer could not be sent whole: the exit code still says it


def left_behind(stopped: BaseException) -> dict:
    written = getattr(stopped, "files_written", None)
    return {**vs.left_behind(stopped), **({"files_written": written} if written else {})}


def main(argv: list[str] | None = None) -> int:
    av._started = av._broken = False
    words = list(sys.argv[1:] if argv is None else argv)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        try:
            return run(build_parser().parse_args(words))
        except Refusal as refusal:
            answer({"error": "input_rejected", "cause": refusal.cause, **getattr(refusal, "detail", {}),
                    **left_behind(refusal)})
            return 2
        except Failed as failure:
            answer({"error": "no_result", "cause": failure.cause, **left_behind(failure)})
            return 3
        except KeyboardInterrupt as stopped:
            if not av._started:
                answer({"error": "no_result", "cause": "interrupted", **left_behind(stopped)})
            return 3
        except Exception as stopped:  # noqa: BLE001 - one fixed answer: no text of the failure can reach the screen
            if not av._started:
                answer({"error": "no_result", "cause": "internal", **left_behind(stopped)})
            return 3


if __name__ == "__main__":
    result = main()
    if av._broken:
        os._exit(result)  # never flush after a cut answer
    raise SystemExit(result)
