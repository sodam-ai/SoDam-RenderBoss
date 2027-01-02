"""Tests of scripts/intent_page.py (the same file runs in the Claude, Codex and Antigravity editions).

Only pictures drawn here are used: a house with windows, and the same house "finished". Arial of Windows stands in for a
font whose terms are the SIL Open Font License notice. Arial has no Korean letters, so the missing-letter check is
answered by the test except where it is the thing tested.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parents[1]
SCRIPT_DIR = HERE / "scripts" if (HERE / "scripts" / "intent_page.py").is_file() else \
    HERE / "plugins" / "sodam-renderboss" / "scripts"
_spec = importlib.util.spec_from_file_location("intent_page_under_test", SCRIPT_DIR / "intent_page.py")
mod = importlib.util.module_from_spec(_spec)
_keep = sys.dont_write_bytecode
sys.dont_write_bytecode = True
try:
    _spec.loader.exec_module(mod)
finally:
    sys.dont_write_bytecode = _keep

ARIAL = Path(os.environ.get("WINDIR") or "no-windows") / "Fonts" / "arial.ttf"
OFL = "This Font Software is licensed under the SIL Open Font License, Version 1.1."
OWN = ("--work-kind", "own", "--last-page", "넣기", "--finish", "ai")
INTENT = "아침 빛이 마루 끝까지 들어오는 집"
FOUR_WINDOWS = {"windows": 4, "doors": 1}
OPENINGS = {**FOUR_WINDOWS,
            "window_details": [{"position": f"외벽 {number}", "size": "140x160"} for number in range(1, 5)],
            "door_details": [{"position": "현관", "size": "120x250"}]}


def renamed_font(data: bytes, terms: str) -> bytes:
    """The font with a name table that states only these terms of use (name 13)."""
    text = terms.encode("utf-16-be")
    table = struct.pack(">HHH", 0, 1, 18) + struct.pack(">6H", 3, 1, 0x409, 13, len(text), 0) + text
    count = struct.unpack_from(">H", data, 4)[0]
    for number in range(count):
        at = 12 + 16 * number
        if data[at:at + 4] == b"name":
            end = len(data) + (-len(data)) % 4
            new = bytearray(data + b"\x00" * (end - len(data)) + table)
            struct.pack_into(">II", new, at + 8, end, len(table))
            return bytes(new)
    raise AssertionError("no name table")


def house(path: Path, wall: tuple[int, int, int], windows: int = 4, size: tuple[int, int] = (1600, 900)) -> Path:
    picture = Image.new("RGB", size, (200, 220, 235))
    pen = ImageDraw.Draw(picture)
    pen.rectangle((200, 250, 1400, 850), fill=wall)
    for number in range(windows):
        pen.rectangle((260 + 220 * number, 360, 400 + 220 * number, 520), fill=(40, 60, 90))
    pen.rectangle((1180, 600, 1300, 850), fill=(90, 60, 40))
    picture.save(path)
    return path


def same(value: object, result: str = "일치", note: str = "") -> dict:
    return {"result": result, "model": value, "finished": value, "model_visible": True, "finished_visible": True,
            "note": note}


@unittest.skipUnless(ARIAL.is_file(), "Arial of Windows stands in for a font here")
class Base(unittest.TestCase):
    letters_are_there = True

    @classmethod
    def setUpClass(cls) -> None:
        cls.font_bytes = renamed_font(ARIAL.read_bytes(), OFL)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="intent-")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()
        self.inputs, self.out = self.root / "in", self.root / "out"
        self.inputs.mkdir()
        self.out.mkdir()
        self.brief = self.inputs / "02_Brief.md"
        self.brief.write_text(f"| 의도 한 줄 | {INTENT} |\n| 마지막 한 장 | 넣기 |\n", encoding="utf-8")
        self.font = self.inputs / "font.ttf"
        self.font.write_bytes(self.font_bytes)
        self.sketch = house(self.inputs / "sketch.png", (255, 255, 255))
        self.model = house(self.inputs / "model.png", (190, 190, 190))
        self.after = house(self.inputs / "after.png", (180, 110, 80))
        self.page = self.out / "page.png"
        if self.letters_are_there:
            patcher = mock.patch.object(mod.tm.Typeface, "missing", return_value=[])
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_words(self, *words: object) -> tuple[int, dict]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = mod.main([str(word) for word in words])
        self.assertEqual(err.getvalue(), "")
        text = out.getvalue()
        self.assertNotIn(str(self.root), text)
        self.assertNotIn(self.root.name, text)
        return code, json.loads(text)

    def skeleton(self) -> dict:
        code, answer = self.run_words("record", *OWN, "--model", self.model, "--after", self.after)
        self.assertEqual(code, 0, answer)
        return answer["record_skeleton"]

    def filled(self, **changes: object) -> dict:
        """The record of a person who saw the same four things in both pictures."""
        record = self.skeleton()
        record.update({"intent": INTENT, "same_view": "일치", "checks": {
            "floors": same(1), "openings": same(OPENINGS), "materials": same([{"name": "벽돌", "location": "외벽"}]),
            "furniture": same([], "해당 없음")}})
        record.update(changes)
        return record

    def make(self, record: dict | str | None = None, *extra: object, check: bool = False) -> tuple[int, dict]:
        record = self.filled() if record is None else record
        path = self.inputs / "record.json"
        path.write_text(record if isinstance(record, str) else json.dumps(record, ensure_ascii=False), encoding="utf-8")
        drawing = () if self.sketch is None else ("--sketch", self.sketch)
        command = ["make", "--brief", self.brief, "--record", path, *drawing, "--model", self.model,
                   "--after", self.after, "--font", self.font]
        if check:
            return self.run_words(*command, "--check", *extra)
        if "--checked-snapshot" not in extra:
            dry = self.run_words(*command, "--check")
            if dry[0]:
                return dry
            extra = ("--checked-snapshot", dry[1]["checked_snapshot"], *extra)
        return self.run_words(*command, "--out", self.page, *extra)

    def made(self) -> list[str]:
        return sorted(path.name for path in self.out.iterdir())

    def refused(self, answer: tuple[int, dict], cause: str) -> dict:
        code, report = answer
        self.assertEqual((code, report.get("cause")), (2, cause), report)
        self.assertEqual(self.made(), [])
        return report

    def words_on_the_page(self, answer: tuple[int, dict]) -> bool:
        """What the answer says, checked against the pixels of the page it made."""
        code, report = answer
        self.assertEqual(code, 0, report)
        box = report["badge_box"]
        with Image.open(self.page) as page:
            self.assertEqual(page.size, (1920, 1080))
            drawn = page.convert("RGB").getpixel((box["x"] + 3, box["y"] + box["height"] // 2))
        self.page.unlink()
        self.assertIn(drawn, (mod.FRAME, mod.GROUND))
        self.assertEqual(report["badge"], drawn == mod.FRAME)
        return report["badge"]


class PageTests(Base):
    def test_make_requires_the_checked_snapshot(self) -> None:
        record = self.filled()
        path = self.inputs / "record.json"
        path.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
        answer = self.run_words("make", "--brief", self.brief, "--record", path, "--sketch", self.sketch, "--model", self.model,
                                "--after", self.after, "--font", self.font, "--out", self.page)
        self.refused(answer, "checked_snapshot_required")

    def test_changed_inputs_invalidate_the_checked_snapshot(self) -> None:
        record = self.filled()
        code, checked = self.make(record, check=True)
        self.assertEqual(code, 0, checked)
        token = checked.get("checked_snapshot")
        self.assertRegex(token or "", r"^[0-9a-f]{64}$")
        for key, value in (("intent", "건물"), ("same_view", "다름"),
                           ("checks", {**record["checks"], "floors": same(2)})):
            with self.subTest(key=key):
                self.refused(self.make({**record, key: value}, "--checked-snapshot", token), "checked_snapshot_changed")
        for role in ("sketch", "model", "after"):
            with self.subTest(role=role):
                old = getattr(self, role)
                copy = old.with_stem(role + "-copy")
                copy.write_bytes(old.read_bytes())
                setattr(self, role, copy)
                try:
                    self.refused(self.make(record, "--checked-snapshot", token), "checked_snapshot_changed")
                finally:
                    setattr(self, role, old)
        original_brief = self.brief.read_bytes()
        self.brief.write_bytes(original_brief + b"\n| finish | AGY |\n")
        self.refused(self.make(record, "--checked-snapshot", token), "checked_snapshot_changed")
        self.brief.write_bytes(original_brief)
        self.refused(self.make(record, "--checked-snapshot", "0" * 64), "checked_snapshot_changed")
        self.assertTrue(self.words_on_the_page(self.make(record, "--checked-snapshot", token)))
        house(self.sketch, (100, 100, 100))
        self.refused(self.make(record, "--checked-snapshot", token), "checked_snapshot_changed")

    def test_unobserved_openings_are_not_an_observed_absence(self) -> None:
        record = self.filled()
        empty = {"windows": 0, "doors": 0, "window_details": [], "door_details": []}
        record["checks"]["openings"] = {**same(empty, "해당 없음"), "finished_visible": False}
        code, checked = self.make(record, check=True)
        self.assertEqual(code, 0, checked)
        self.assertFalse(checked["badge"])
        self.assertEqual(checked["checks"]["openings"]["value"], "확인 못 함")
        record["checks"]["openings"]["finished_visible"] = True
        self.assertTrue(self.words_on_the_page(self.make(record)))
        record["checks"]["openings"] = same(FOUR_WINDOWS)
        self.assertFalse(self.words_on_the_page(self.make(record)))

    def test_structured_disagreement_overrides_the_same_label(self) -> None:
        for item, before, after in (
            ("openings",
             {"windows": 1, "doors": 0, "window_details": [{"position": "좌측", "size": "중간"}], "door_details": []},
             {"windows": 1, "doors": 0, "window_details": [{"position": "우측", "size": "큰"}], "door_details": []}),
            ("materials", [{"name": "벽돌", "location": "벽"}], [{"name": "벽돌", "location": "바닥"}]),
            ("furniture", [{"name": "식탁", "count": 1, "placement": "창 앞"}],
             [{"name": "식탁", "count": 1, "placement": "문 앞"}]),
        ):
            with self.subTest(item=item):
                record = self.filled()
                record["checks"][item] = {"result": "일치", "model": before, "finished": after,
                                          "model_visible": True, "finished_visible": True}
                code, checked = self.make(record, check=True)
                self.assertEqual(code, 0, checked)
                self.assertFalse(checked["badge"])
                self.assertEqual(checked["checks"][item]["value"], "다름")

    def test_notes_require_a_difference_or_an_unverified_observation(self) -> None:
        record = self.filled()
        code, checked = self.make(record, check=True)
        self.assertEqual(code, 0, checked)
        for item, note in (("openings", "왼쪽 창이 아래로 이동"), ("furniture", "가구 일부가 가려짐")):
            with self.subTest(item=item):
                record["checks"][item]["note"] = note
                checks = (self.make(record, check=True),
                          self.make(record, "--checked-snapshot", checked["checked_snapshot"]))
                for answer in checks:
                    report = self.refused(answer, "note_requires_difference_or_unverified")
                    self.assertEqual(report["field"], item)
                    self.assertIn("note", report["what_to_do"])
                record["checks"][item]["note"] = ""

    def test_the_png_draws_view_shape_and_reasons(self) -> None:
        house(self.after, (180, 110, 80), size=(1600, 1200))
        record = self.filled(same_view="다름")
        record["checks"]["openings"] = same(OPENINGS, "다름", "왼쪽 창 이동")
        record["checks"]["materials"] = {"result": "확인 못 함", "note": "나무에 가려짐"}
        drawn = []
        draw_text = ImageDraw.ImageDraw.text

        def watch(pen, at, text, **kwargs):
            drawn.append(text)
            return draw_text(pen, at, text, **kwargs)

        with mock.patch.object(ImageDraw.ImageDraw, "text", watch):
            answer = self.make(record)
        self.assertFalse(self.words_on_the_page(answer))
        for phrase in ("시점: 다름", "비율: 다름", "왼쪽 창 이동", "나무에 가려짐"):
            self.assertTrue(any(phrase in line for line in drawn), drawn)
        record["checks"]["materials"]["note"] = "W" * 200
        self.refused(self.make(record), "text_too_wide")
        record["checks"]["materials"]["note"] = "설계는 그대로"
        self.refused(self.make(record), "note_says_the_check_words")

    def test_four_things_alike_set_the_words(self) -> None:
        before = {path: path.read_bytes() for path in (self.sketch, self.model, self.after)}
        record = self.filled()
        record["checks"]["openings"]["note"] = " \t\n "
        answer = self.make(record)
        report = answer[1]
        self.assertTrue(self.words_on_the_page(answer), report)
        self.assertEqual(report["checks"]["openings"]["note"], "")
        self.assertEqual(report["reasons"], [])
        self.assertIn("did not look at what the pictures show", report["source"])
        self.assertTrue(report["human_review_required"])
        self.assertEqual({path: path.read_bytes() for path in before}, before)
        self.assertEqual([spot["role"] for spot in report["pictures"]], ["sketch", "model", "after"])
        for spot in report["pictures"]:  # whole, in its own shape
            self.assertLessEqual(abs(spot["width"] - spot["height"] * 1600 / 900), 2)

    def test_a_window_taken_out_of_the_picture_gets_no_words(self) -> None:
        record = self.filled()
        house(self.after, (180, 110, 80), windows=3)  # the made-up finished picture loses one window
        report = self.refused(self.make(record), "record_is_for_other_pictures")
        self.assertEqual(report["picture"], "after")
        record = self.filled()  # made again for the new picture, and what is seen is written down
        record["checks"]["openings"] = {**same(OPENINGS), "finished": {
            **OPENINGS, "windows": 3, "window_details": OPENINGS["window_details"][:3]}}
        answer = self.make(record)
        self.assertFalse(self.words_on_the_page(answer))
        self.assertEqual((answer[1]["checks"]["openings"]["value"], answer[1]["checks"]["openings"]["typed"]),
                         ("다름", "일치"))
        self.assertEqual(answer[1]["reasons"], [{"item": "openings", "why": "differs"}])

    def test_the_other_picture_is_bound_too(self) -> None:
        record = self.filled()
        house(self.model, (190, 190, 190), windows=5)
        self.assertEqual(self.refused(self.make(record), "record_is_for_other_pictures")["picture"], "model")

    def test_another_place_hidden_or_unsaid_gets_no_words(self) -> None:
        moved = same(OPENINGS, "다름", "왼쪽 창이 아래로 내려감")
        cases = {"openings": (moved, "다름"),
                 "materials": ({"result": "확인 못 함", "note": "나무에 가려짐"}, "확인 못 함"),
                 "floors": ({"result": "일치", "model": 1}, "확인 못 함"),
                 "furniture": ({"result": "해당 없음"}, "확인 못 함"),
                 }
        for item, (entry, value) in cases.items():
            with self.subTest(item=item):
                record = self.filled()
                record["checks"][item] = entry
                answer = self.make(record)
                self.assertFalse(self.words_on_the_page(answer))
                self.assertEqual(answer[1]["checks"][item]["value"], value)
        record = self.filled()
        del record["checks"]["materials"]
        answer = self.make(record)
        self.assertFalse(self.words_on_the_page(answer))
        self.assertEqual(answer[1]["reasons"], [{"item": "materials", "why": "missing"}])

    def test_names_are_compared_whatever_their_order_and_spacing(self) -> None:
        record = self.filled()
        brick, wood = {"name": "벽돌", "location": "외벽"}, {"name": "나무", "location": "바닥"}
        record["checks"]["materials"] = {**same([brick, {**wood, "location": " 바닥 "}]), "finished": [wood, brick]}
        self.assertTrue(self.words_on_the_page(self.make(record)))
        record["checks"]["materials"]["finished"] = [{**wood, "location": "벽"}, brick]
        self.assertFalse(self.words_on_the_page(self.make(record)))

    def test_another_view_or_shape_gets_no_words(self) -> None:
        for view in ("다름", "확인 못 함", None):
            with self.subTest(view=view):
                record = self.filled()
                if view is None:
                    del record["same_view"]
                else:
                    record["same_view"] = view
                self.assertFalse(self.words_on_the_page(self.make(record)))
        house(self.after, (180, 110, 80), size=(1600, 1200))
        answer = self.make()
        self.assertFalse(self.words_on_the_page(answer))
        self.assertEqual(answer[1]["reasons"], [{"item": "pictures", "why": "shapes_differ"}])

    def test_a_record_that_contradicts_itself_is_refused(self) -> None:
        cases = (("floors", same(1, "해당 없음")), ("floors", same(0)), ("furniture", same([])),
                 ("furniture", same(["소파 1: 거실"], "해당 없음")), ("floors", same(True)), ("floors", same("2")),
                 ("openings", same({"windows": 4})), ("materials", same("벽돌")), ("materials", same([""])),
                 ("floors", {"result": "맞음"}), ("floors", {"reslut": "일치"}))
        for item, entry in cases:
            with self.subTest(item=item, entry=entry):
                record = self.filled()
                record["checks"][item] = entry
                self.assertEqual(self.refused(self.make(record), "record_not_understood")["field"], item)
        for record in (self.filled(schema=2), self.filled(confirmed=True), self.filled(same_view="yes"),
                       self.filled(checks={"roof": same(1)}), '{"schema": 1, "schema": 1}', "not json", "[]"):
            with self.subTest(record=record):
                self.refused(self.make(record), "record_not_understood")

    def test_the_intent_line(self) -> None:
        for intent, cause in (("", "text_empty"), ("두 줄\n집", "text_control_characters"), ("가" * 61, "text_too_long"),
                              ("W" * 60, "text_too_wide"), ("AI로 완성, 설계는 그대로", "intent_says_the_check_words"),
                              ("설계 는 그 대 로", "intent_says_the_check_words")):
            with self.subTest(intent=intent):
                self.refused(self.make(self.filled(intent=intent)), cause)

    def test_only_an_own_work_with_an_ai_finish_that_is_wanted(self) -> None:
        cases = (("work_kind", "client", "page_is_for_own_work_only"), ("last_page", "빼기", "last_page_not_wanted"),
                 ("finish", "render", "finished_picture_not_made_with_ai"),
                 ("work_kind", "Own", "conditions_not_understood"), ("last_page", "", "conditions_not_understood"),
                 ("finish", None, "conditions_not_understood"), ("finish", ["ai"], "conditions_not_understood"))
        record = self.filled()
        for key, value, cause in cases:
            with self.subTest(key=key, value=value):
                for check in (False, True):
                    self.refused(self.make({**record, key: value}, check=check), cause)
                if not isinstance(value, list):
                    options = dict(zip(OWN[::2], OWN[1::2]))
                    options["--" + key.replace("_", "-")] = value
                    words = [word for pair in options.items() if pair[1] is not None for word in pair]
                    self.refused(self.run_words("record", *words, "--model", self.model, "--after", self.after), cause)
        del record["last_page"]
        self.refused(self.make(record), "conditions_not_understood")
        self.refused(self.run_words("record", *OWN, "--finish", "ai", "--model", self.model, "--after", self.after),
                     "usage")

    def test_record_and_check_write_nothing(self) -> None:
        before = sorted(self.root.rglob("*"))
        skeleton = self.skeleton()
        self.assertEqual(sorted(self.root.rglob("*")), before)
        self.assertEqual(skeleton["after_sha256"], hashlib.sha256(self.after.read_bytes()).hexdigest())
        self.refused(self.make(skeleton), "text_empty")
        answer = self.make({**skeleton, "intent": INTENT})  # nothing looked at yet: no words
        self.assertFalse(self.words_on_the_page(answer))
        self.assertEqual({result["value"] for result in answer[1]["checks"].values()}, {"확인 못 함"})
        before = sorted(self.root.rglob("*"))
        code, report = self.make(check=True)
        self.assertEqual((code, report["badge"], report["check"]), (0, True, True), report)
        self.assertEqual(sorted(self.root.rglob("*")), before)

    def test_the_hashed_bytes_are_the_ones_decoded(self) -> None:
        record, decoded, real = self.filled(), [], mod.vs.load_photo

        def watch(path: str, data: bytes | None = None):
            decoded.append(hashlib.sha256(data).hexdigest())
            return real(path, data)

        with mock.patch.object(mod.vs, "load_photo", side_effect=watch):
            code, report = self.make(record, check=True)
        self.assertEqual(code, 0, report)
        self.assertEqual(decoded[1:], [record["model_sha256"], record["after_sha256"]])

    def test_one_picture_under_two_names_is_refused(self) -> None:
        record = self.filled()
        for copy, source in (("after", "model"), ("sketch", "model")):
            with self.subTest(copy=copy):
                kept = getattr(self, copy).read_bytes()
                getattr(self, copy).write_bytes(getattr(self, source).read_bytes())
                self.refused(self.make(record), "same_picture_twice")
                getattr(self, copy).write_bytes(kept)

    def test_a_file_that_is_there_is_not_replaced(self) -> None:
        self.page.write_bytes(b"mine")
        code, report = self.make()
        self.assertEqual((code, report["cause"]), (2, "output_exists"), report)
        self.assertEqual(self.page.read_bytes(), b"mine")

    def test_the_sketch_is_a_png(self) -> None:
        with Image.open(self.sketch) as picture:
            picture.save(self.inputs / "sketch.jpg")
        self.sketch = self.inputs / "sketch.jpg"
        self.refused(self.make(), "extension_not_allowed")


class LinesTests(Base):
    """RB-LINES: the chosen line drawing arrives as coordinates in the record, or not at all."""

    NOTE = "남쪽 창으로 빛이 드는 선"
    FLOOR = ([100, 250, 700, 250],)

    def setUp(self) -> None:
        super().setUp()
        self.sketch_file, self.sketch = self.sketch, None

    def with_lines(self, lines: object = None, note: object = NOTE, **changes: object) -> dict:
        return self.filled(lines=self.FLOOR if lines is None else lines, lines_note=note, **changes)

    def drawn_words(self, record: dict) -> tuple[tuple[int, dict], list[str]]:
        drawn = []
        draw_text = ImageDraw.ImageDraw.text

        def watch(pen, at, text, **kwargs):
            drawn.append(text)
            return draw_text(pen, at, text, **kwargs)

        with mock.patch.object(ImageDraw.ImageDraw, "text", watch):
            answer = self.make(record)
        return answer, drawn

    def darkness(self, page: Image.Image, spot: dict, x: float, y: float) -> int:
        """The darkest pixel next to the canvas point (x, y): the canvas is 800x500 with a margin of 4 around it."""
        scale = spot["width"] / (800 + 2 * 4)
        at = spot["x"] + round((x + 4) * scale), spot["y"] + round((y + 4) * scale)
        return min(sum(page.getpixel((at[0] + right, at[1] + down))) // 3
                   for right in (-1, 0, 1) for down in (-1, 0, 1))

    def test_the_lines_are_drawn_in_the_sketch_cell(self) -> None:
        answer, drawn = self.drawn_words(self.with_lines([[100, 250, 700, 250], [400, 50, 400, 450]]))
        code, report = answer
        self.assertEqual(code, 0, report)
        self.assertEqual((report["sketch_source"], report["lines_count"], report["lines_note"]),
                         ("lines", 2, self.NOTE))
        spot = report["pictures"][0]
        self.assertEqual((spot["role"], spot["source"]), ("sketch", "lines"))
        self.assertLessEqual(abs(spot["width"] / spot["height"] - 808 / 508), 0.02)
        self.assertIn("한 순간 선 그림", drawn)
        self.assertIn(self.NOTE, drawn)
        with Image.open(self.page) as made:
            page = made.convert("RGB")
        for x, y in ((200, 250), (600, 250), (400, 100), (400, 400)):
            self.assertLess(self.darkness(page, spot, x, y), 140, (x, y))
        for x, y in ((200, 100), (600, 400)):
            self.assertGreater(self.darkness(page, spot, x, y), 240, (x, y))

    def test_the_edges_of_the_canvas_are_whole(self) -> None:
        border = [[0, 0, 800, 0], [800, 0, 800, 500], [800, 500, 0, 500], [0, 500, 0, 0], [0.5, 0.5, 0.5, 0.5]]
        code, report = self.make(self.with_lines(border))
        self.assertEqual(code, 0, report)
        with Image.open(self.page) as made:
            page = made.convert("RGB")
        for x, y in ((400, 0), (800, 250), (400, 500), (0, 250)):
            self.assertLess(self.darkness(page, report["pictures"][0], x, y), 170, (x, y))

    def test_the_number_of_lines(self) -> None:
        for number in (1, 200):
            with self.subTest(number=number):
                code, report = self.make(self.with_lines(self.FLOOR * number), check=True)
                self.assertEqual((code, report.get("lines_count")), (0, number), report)
        for number in (0, 201):
            with self.subTest(number=number):
                report = self.refused(self.make(self.with_lines(self.FLOOR * number)), "record_not_understood")
                self.assertEqual(report["field"], "lines")

    def test_lines_that_are_not_understood(self) -> None:
        bad_values = (-1, -0.1, 800.5, "1", True, None, float("nan"), float("inf"), 10 ** 400, [1])
        cases = [[[value, 0, 10, 10]] for value in bad_values] + [[[0, 0, 801, 0]], [[0, 501, 0, 0]],
                 [[0, 0, 0, 500.5]], [[0, 0, 10]], [[0, 0, 10, 10, 10]], [[0, 0, 10, 10], "0,0,1,1"], [0, 0, 10, 10],
                 {"0": [0, 0, 1, 1]}, "[[0,0,1,1]]", 5]
        for lines in cases:
            with self.subTest(lines=repr(lines)[:60]):
                report = self.refused(self.make(self.with_lines(lines)), "record_not_understood")
                self.assertEqual(report["field"], "lines")
        code, report = self.make(self.with_lines([[0, 0, 800, 500], [800.0, 0, 0, 500.0]]), check=True)
        self.assertEqual(code, 0, report)

    def test_the_line_note(self) -> None:
        missing = self.with_lines()
        del missing["lines_note"]
        for record in (missing, self.with_lines(note=""), self.with_lines(note=None)):
            with self.subTest(note=record.get("lines_note", "absent")):
                self.refused(self.make(record), "lines_note_required")
        for note, cause in (("   ", "text_empty"), ("두 줄\n설명", "text_control_characters"),
                            ("가" * 61, "text_too_long"), ("W" * 60, "text_too_wide"), (5, "words_not_understood")):
            with self.subTest(note=note):
                report = self.refused(self.make(self.with_lines(note=note)), cause)
                self.assertEqual(report["field"], "lines_note")
        for note in ("AI로 완성한 선", "설계 는 그 대 로"):
            with self.subTest(note=note):
                self.refused(self.make(self.with_lines(note=note)), "lines_note_says_the_check_words")
        for lines in (None, "absent"):  # a note for a drawing that is not there
            with self.subTest(lines=lines):
                record = self.filled(lines=None, lines_note=self.NOTE)
                if lines == "absent":
                    del record["lines"]
                self.assertEqual(self.refused(self.make(record), "record_not_understood")["field"], "lines_note")

    def test_a_sketch_file_and_lines_together(self) -> None:
        jpg = self.inputs / "sketch.jpg"
        with Image.open(self.sketch_file) as picture:
            picture.save(jpg)
        for sketch in (self.sketch_file, jpg):
            with self.subTest(sketch=sketch.name):
                self.sketch = sketch
                for check in (False, True):
                    self.refused(self.make(self.with_lines(), check=check), "sketch_and_lines_both")

    def test_without_a_drawing_the_cell_shows_the_intent_alone(self) -> None:
        answer, drawn = self.drawn_words(self.filled())
        code, report = answer
        self.assertEqual(code, 0, report)
        self.assertEqual((report["sketch_source"], [spot["role"] for spot in report["pictures"]]),
                         ("none", ["model", "after"]))
        self.assertNotIn("한 순간 선 그림", drawn)
        self.assertEqual(drawn.count(INTENT), 4)  # the title and the cell, in the check run and in the making run
        self.assertTrue(self.words_on_the_page(answer))

    def test_a_long_intent_is_broken_into_lines_and_never_cut(self) -> None:
        draw_text, fonts = ImageDraw.ImageDraw.text, []

        def watch(pen, at, text, **kwargs):
            fonts.append((at, text, kwargs["font"]))
            return draw_text(pen, at, text, **kwargs)

        for intent in ("아침 빛이 " * 9 + "마루", "가" * 60):
            with self.subTest(intent=intent):
                fonts.clear()
                with mock.patch.object(ImageDraw.ImageDraw, "text", watch), \
                        mock.patch.object(mod.tm.Typeface, "at", lambda _self, size, weight: ImageFont.truetype(
                            str(ARIAL), size)):
                    code, report = self.make(self.filled(intent=intent), check=True)
                self.assertEqual(code, 0, report)
                rows = [(at, line, font) for at, line, font in fonts if at[0] < 960 and 200 < at[1] < 560
                        and line != "실사화 전 3D"]
                self.assertEqual("".join(line for _, line, _ in rows).replace(" ", ""), intent.replace(" ", ""))
                for _, line, font in rows:
                    self.assertLessEqual(font.getlength(line), 896)

    def test_a_changed_line_needs_a_new_check(self) -> None:
        code, checked = self.make(self.with_lines(), check=True)
        self.assertEqual(code, 0, checked)
        token = checked["checked_snapshot"]
        for record in (self.with_lines([[100, 251, 700, 250]]), self.with_lines(note="다른 설명"), self.filled()):
            self.refused(self.make(record, "--checked-snapshot", token), "checked_snapshot_changed")
        code, report = self.make(self.with_lines(), "--checked-snapshot", token)
        self.assertEqual(code, 0, report)

    def test_the_record_to_fill_in_has_the_two_places(self) -> None:
        skeleton = self.skeleton()
        self.assertEqual((skeleton["lines"], skeleton["lines_note"]), (None, ""))

    def test_two_hundred_written_out_lines_fit_in_a_record(self) -> None:
        record = self.with_lines([[799.125, 499.125, 700.125, 400.125]] * 200)
        code, report = self.make(json.dumps(record, ensure_ascii=False, indent=4), check=True)
        self.assertEqual(code, 0, report)

    def test_the_letters_of_the_note_are_looked_for(self) -> None:
        with mock.patch.object(mod.tm.Typeface, "missing", return_value=[]) as missing:
            code, report = self.make(self.with_lines(), check=True)
        self.assertEqual(code, 0, report)
        self.assertIn(self.NOTE, missing.call_args.args[0])


class LetterTests(Base):
    letters_are_there = False

    def test_a_font_without_korean_letters_makes_no_page(self) -> None:
        self.refused(self.make(), "letters_missing_in_font")


class SkillTests(unittest.TestCase):
    """The intent page skill of each edition names the commands, and its script path leads to the file."""

    def test_the_skill_of_each_edition(self) -> None:
        skills = [path for pattern in ("skills/renderboss-intent/SKILL.md",
                                       "claude/plugins/*/skills/renderboss-intent/SKILL.md",
                                       "plugins/*/skills/renderboss-intent/SKILL.md") for path in HERE.glob(pattern)]
        self.assertTrue(skills)
        commands = mod.build_parser()._subparsers._group_actions[0].choices
        options = {word for command in commands.values() for action in command._actions
                   for word in action.option_strings} - {"-h", "--help"}
        for path in skills:
            with self.subTest(skill=path):
                text = path.read_text(encoding="utf-8")
                self.assertTrue(text.startswith("---\nname: renderboss-intent\ndescription: "))
                for word in ("intent_page.py", *commands, *options, *mod.ITEMS, *mod.VALUES, mod.BADGE,
                             *mod.NOT_THIS, "02_Brief", "의도 한 줄", "한 순간 선 그림", "마지막 한 장"):
                    self.assertIn(word.replace("_", "-") if word in mod.NOT_THIS else word, text)
                said = "<plugin root>/scripts/intent_page.py" if "<plugin root>" in text else "../../scripts/intent_page.py"
                self.assertIn(said, text)
                self.assertTrue((path.parents[2] / "scripts" / "intent_page.py").is_file())
                self.assertLess(text.index("02_Brief"), text.index(" record --work-kind"))  # the conditions come first
                permission = "read permission" if "<plugin root>" in text else "열람 권한"
                self.assertIn(permission, text)
                self.assertLess(text.index(permission), text.index("02_Brief"))
                self.assertIn("--checked-snapshot", text)
                rule = "Leave `note` empty" if "<plugin root>" in text else "`note`를 비웁니다"
                self.assertIn(rule, text)
                for word in ("`lines`", "`lines_note`", "800×500", "1~200" if "<plugin root>" not in text else "1 to 200"):
                    self.assertIn(word, text)
                for word in ("image_gen", "generate_image", "--photo-style", "--send-copy", "--prepare"):
                    self.assertNotIn(word, text)
                # TEAM-RULES 2-2: Claude Code writes the instructions and checks; making is for Codex or Antigravity
                claude = (path.parents[2] / ".claude-plugin").is_dir()
                self.assertEqual("만드는 명령(`--check` 없는 `make`)은 직접 실행하지 않습니다" in text, claude)
                if claude:
                    for word in ("Codex", "Antigravity", "지시서"):
                        self.assertIn(word, text)


if __name__ == "__main__":
    unittest.main()
