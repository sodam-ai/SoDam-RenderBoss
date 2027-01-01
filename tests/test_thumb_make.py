"""Tests of scripts/thumb_make.py (the same file runs in the Claude, Codex and Antigravity editions).

Only pictures drawn here are used. No font is in the repository: a copy of Arial of Windows whose own name table is
rewritten to name the SIL Open Font License stands in for such a font, only in the temporary folder of a test (it has
no Korean letters, so the tests write English words unless they say otherwise).
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parents[1]
SCRIPT_DIR = HERE / "scripts" if (HERE / "scripts" / "thumb_make.py").is_file() else \
    HERE / "plugins" / "sodam-renderboss" / "scripts"
_spec = importlib.util.spec_from_file_location("thumb_make_under_test", SCRIPT_DIR / "thumb_make.py")
mod = importlib.util.module_from_spec(_spec)
_keep = sys.dont_write_bytecode
sys.dont_write_bytecode = True
try:
    _spec.loader.exec_module(mod)
finally:
    sys.dont_write_bytecode = _keep

ARIAL = Path(os.environ.get("WINDIR") or "no-windows") / "Fonts" / "arial.ttf"
OFL = "This Font Software is licensed under the SIL Open Font License, Version 1.1."
NOTICE = "Copyright of a test font"
ALL = list(mod.PLACES)
CORNERS = ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0))  # top left, top right, bottom left, bottom right
WORDS = {"title": "Garden House", "line": "plan, model, picture"}


def renamed_font(data: bytes, terms: str | tuple, notice: str = NOTICE) -> bytes:
    """The same font with a name table of its own: only what these tests read.

    A term is a text (a Windows record) or (platform, text)."""
    terms = (terms,) if isinstance(terms, str) else terms  # a font can say it more than once
    terms = [(3, term) if isinstance(term, str) else term for term in terms]
    strings = [(3, 0, notice.encode("utf-16-be")),
               *((platform, 13, text.encode("utf-16-be" if platform == 3 else "latin-1")) for platform, text in terms)]
    records, storage = b"", b""
    for platform, name, raw in strings:
        records += struct.pack(">6H", platform, 1, 0x409, name, len(raw), len(storage))
        storage += raw
    table = struct.pack(">HHH", 0, len(strings), 6 + len(records)) + records + storage
    data = data + b"\0" * (-len(data) % 4)
    for number in range(struct.unpack_from(">H", data, 4)[0]):
        at = 12 + 16 * number
        if data[at:at + 4] == b"name":
            entry = struct.pack(">4sIII", b"name", 0, len(data), len(table))
            return data[:at] + entry + data[at + 16:] + table
    raise AssertionError("no name table")


def corner_picture(size: tuple[int, int]) -> Image.Image:
    picture = Image.new("RGB", size, (128, 96, 80))
    pen = ImageDraw.Draw(picture)
    wide, high = size
    side_x, side_y = wide // 6, high // 6
    for color, x, y in zip(CORNERS, (0, wide - side_x, 0, wide - side_x), (0, 0, high - side_y, high - side_y)):
        pen.rectangle((x, y, x + side_x - 1, y + side_y - 1), fill=color)
    return picture


def overlaps(one: dict, other: dict) -> bool:
    return (one["x"] < other["x"] + other["width"] and other["x"] < one["x"] + one["width"]
            and one["y"] < other["y"] + other["height"] and other["y"] < one["y"] + one["height"])


@unittest.skipUnless(ARIAL.is_file(), "Arial of Windows stands in for a font here")
class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.font_bytes = renamed_font(ARIAL.read_bytes(), OFL)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="thumb-")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()
        self.inputs, self.out = self.root / "in", self.root / "out"
        self.inputs.mkdir()
        self.out.mkdir()
        self.font = self.inputs / "font.ttf"
        self.font.write_bytes(self.font_bytes)
        self.after = self.picture("after.png", (1920, 1080))
        self.before = self.picture("before.png", (1920, 1080))
        self.words = self.write_words(WORDS)

    def picture(self, name: str, size: tuple[int, int]) -> Path:
        path = self.inputs / name
        corner_picture(size).save(path)
        return path

    def write_words(self, value: object, name: str = "words.json", encoding: str = "utf-8") -> Path:
        path = self.inputs / name
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        path.write_bytes(text.encode(encoding))
        return path

    def run_words(self, *words: object) -> tuple[int, dict]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = mod.main([str(word) for word in words])
        self.assertEqual(err.getvalue(), "")
        text = out.getvalue()
        self.assertNotIn(str(self.root), text)
        self.assertNotIn(self.root.name, text)
        return code, json.loads(text)

    def make(self, *places: str, words: Path | None = None, extra: tuple = (), after: Path | None = None,
             check: bool = False, font: Path | None = None) -> tuple[int, dict]:
        command = ["--words-file", words or self.words, "--for", *(places or ("youtube",)),
                   "--font", font or self.font]
        command += ["--after", after or self.after] if after is not False else []
        command += ["--check"] if check else ["--out-dir", self.out, "--name", "work"]
        return self.run_words(*command, *extra)

    def made(self) -> list[str]:
        return sorted(path.name for path in self.out.iterdir())

    def refused(self, answer: tuple[int, dict], cause: str) -> dict:
        code, report = answer
        self.assertEqual((code, report.get("cause")), (2, cause), report)
        self.assertEqual(self.made(), [])
        return report

    def check_room(self, report: dict) -> None:
        """Every picture and line is inside the draft, and nothing lies on anything else."""
        for output in report["outputs"]:
            wide, high = map(int, output["size"].split("x"))
            boxes = [*output["pictures"], *output["text_boxes"]]
            for number, box in enumerate(boxes):
                where = (output["place"], output["variant"], box)
                self.assertTrue(box["x"] >= 0 and box["y"] >= 0, where)
                self.assertTrue(box["x"] + box["width"] <= wide and box["y"] + box["height"] <= high, where)
                for other in boxes[number + 1:]:
                    self.assertFalse(overlaps(box, other), (*where, other))


class DraftTests(Base):
    def test_two_drafts_for_each_of_the_six_places_in_their_sizes(self) -> None:
        self.assertEqual(mod.PLACES, {"youtube": (1280, 720), "instagram": (1920, 1080), "linkedin": (1200, 627),
                                      "behance": (1616, 1264), "portfolio": (1600, 900), "litly": (1080, 1080)})
        code, report = self.make(*ALL, extra=("--before", self.before))
        self.assertEqual(code, 0, report)
        self.assertEqual(self.made(), sorted(f"work-{place}-{variant}.png" for place in ALL for variant in "ab"))
        for output in report["outputs"]:
            with Image.open(self.out / output["file"]) as picture:
                self.assertEqual(picture.size, mod.PLACES[output["place"]])
            self.assertEqual(output["bytes"], (self.out / output["file"]).stat().st_size)
        self.check_room(report)
        self.assertTrue(report["human_review_required"])
        self.assertIn("same_view_not_checked", report["notes"])

    def test_a_picture_is_never_cut_or_stretched(self) -> None:
        for size in ((1920, 1080), (1600, 1200), (1200, 1200), (1080, 1440), (3600, 1200)):
            with self.subTest(size=size):
                for path in self.out.iterdir():
                    path.unlink()
                after = self.picture("shape.png", size)
                code, report = self.make(*ALL, after=after)
                self.assertEqual(code, 0, report)
                self.check_room(report)
                for output in report["outputs"]:
                    spot = next(spot for spot in output["pictures"] if spot["role"] == "after")
                    self.assertLessEqual(abs(spot["width"] - spot["height"] * size[0] / size[1]), max(1, size[0] / size[1]))
                    with Image.open(self.out / output["file"]) as picture:
                        left, top = spot["x"] + 3, spot["y"] + 3
                        right, bottom = spot["x"] + spot["width"] - 4, spot["y"] + spot["height"] - 4
                        for color, at in zip(CORNERS, ((left, top), (right, top), (left, bottom), (right, bottom))):
                            seen = picture.convert("RGB").getpixel(at)
                            self.assertLess(max(abs(a - b) for a, b in zip(seen, color)), 30, (output["file"], at))

    def test_without_a_picture_of_before_there_is_no_pair(self) -> None:
        code, report = self.make(*ALL)
        self.assertEqual(code, 0, report)
        self.check_room(report)
        self.assertNotIn("same_view_not_checked", report["notes"])
        for output in report["outputs"]:
            self.assertEqual([spot["role"] for spot in output["pictures"]], ["after"])

    def test_before_of_another_shape_is_not_paired(self) -> None:
        before = self.picture("square.png", (1200, 1200))
        report = self.refused(self.make("youtube", extra=("--before", before)), "views_differ_in_shape")
        self.assertEqual((report["before_size"], report["picture_size"]), ("1200x1200", "1920x1080"))

    def test_only_the_stages_and_small_pictures_that_exist(self) -> None:
        model, plan = self.picture("model.png", (1600, 900)), self.picture("plan.png", (1600, 900))
        inside = [self.picture(f"inside{number}.png", (800, 600)) for number in (1, 2)]
        for extra, roles in (((), ["after"]), (("--plan", plan), ["plan", "after"]),
                             (("--plan", plan, "--model", model), ["plan", "model", "after"])):
            with self.subTest(roles=roles):
                code, report = self.make("linkedin", extra=extra, check=True)
                self.assertEqual(code, 0, report)
                self.assertEqual([spot["role"] for spot in report["outputs"][0]["pictures"]], roles)
                self.check_room(report)
        for count in (0, 1, 2):
            with self.subTest(details=count):
                extra = [word for path in inside[:count] for word in ("--detail", path)]
                code, report = self.make("youtube", "behance", extra=extra, check=True)
                self.assertEqual(code, 0, report)
                self.check_room(report)
                for output in report["outputs"]:
                    shown = sum(spot["role"] == "detail" for spot in output["pictures"])
                    self.assertEqual(shown, count if output["place"] == "youtube" else 0)
                    self.assertEqual(len(output["not_used"]), 0 if output["place"] == "youtube" else count)
        extra = [word for path in (*inside, self.picture("inside3.png", (800, 600))) for word in ("--detail", path)]
        self.refused(self.make("youtube", extra=extra), "too_many_details")

    def test_a_drawing_or_a_model_can_be_the_main_picture(self) -> None:
        plan = self.picture("plan.png", (1600, 900))
        code, report = self.make("behance", after=False, extra=("--plan", plan), check=True)
        self.assertEqual(code, 0, report)
        self.assertEqual(report["outputs"][0]["pictures"][0]["role"], "plan")
        self.refused(self.make("behance", after=False, extra=("--before", self.before)), "no_result_picture")

    def test_a_tall_picture_has_the_words_beside_it_when_that_shows_it_larger(self) -> None:
        after, words = self.picture("tall.png", (900, 1200)), self.write_words({"title": "Oak"})
        code, report = self.make("behance", "portfolio", "litly", after=after, words=words, check=True)
        self.assertEqual(code, 0, report)
        self.check_room(report)
        for output in report["outputs"]:
            if output["variant"] == "a":
                spot = output["pictures"][0]
                self.assertTrue(all(box["x"] + box["width"] <= spot["x"] for box in output["text_boxes"]), output)

    def test_a_title_too_wide_for_a_column_goes_over_or_under_the_picture(self) -> None:
        words = self.write_words({"title": "A remodeling concept of an old shop"})
        code, report = self.make("portfolio", words=words, extra=("--before", self.before), check=True)
        self.assertEqual(code, 0, report)
        self.check_room(report)

    def test_light_for_linkedin_dark_for_the_others_and_as_asked(self) -> None:
        def ground(name: str) -> int:
            with Image.open(self.out / name) as picture:
                return sum(picture.convert("RGB").getpixel((0, 0)))

        self.assertEqual(self.make("linkedin", "youtube")[0], 0)
        self.assertGreater(ground("work-linkedin-a.png"), 600)
        self.assertLess(ground("work-youtube-a.png"), 150)
        for path in self.out.iterdir():
            path.unlink()
        code, report = self.make("youtube", extra=("--tone", "light", "--format", "jpg", "--accent", "#FF00FF"))
        self.assertEqual(code, 0, report)
        self.assertEqual(self.made(), ["work-youtube-a.jpg", "work-youtube-b.jpg"])
        self.assertGreater(ground("work-youtube-a.jpg"), 600)

    def test_the_colours_come_from_the_picture_of_the_work(self) -> None:
        red, blue = Image.new("RGB", (64, 64), (200, 40, 30)), Image.new("RGB", (64, 64), (30, 60, 200))
        self.assertNotEqual(mod.palette(red, "dark", None), mod.palette(blue, "dark", None))
        self.assertEqual(mod.palette(red, "dark", None), mod.palette(red.copy(), "dark", None))
        for tone in mod.TONES:
            grey = mod.palette(Image.new("RGB", (64, 64), (128, 128, 128)), tone, None)
            self.assertGreaterEqual(abs(mod.luminance(grey["accent"]) - mod.luminance(grey["ground"])), 70)


class WordTests(Base):
    def drawn(self, *places: str, words: object, extra: tuple = ()) -> tuple[set[str], dict]:
        seen: list[str] = []
        real = ImageDraw.ImageDraw.text

        def text(pen, xy, content, *rest, **options):
            seen.append(content)
            return real(pen, xy, content, *rest, **options)

        with mock.patch.object(mod.vm, "missing_letters", return_value=[]), \
                mock.patch.object(ImageDraw.ImageDraw, "text", text):
            code, report = self.make(*places, words=self.write_words(words), extra=extra)
        self.assertEqual(code, 0, report)
        return set(seen), report

    def test_only_the_words_of_the_file_are_drawn(self) -> None:
        inside = self.picture("inside.png", (800, 600))
        words = {"title": ["Garden", "House"], "line": "a short line",
                 "labels": {"after": "picture", "before": "old"}}
        drawn, report = self.drawn("youtube", words=words, extra=("--before", self.before, "--detail", inside))
        self.assertEqual(drawn, {"Garden", "House", "a short line", "picture", "old"})
        self.check_room(report)
        for path in self.out.iterdir():
            path.unlink()
        drawn, _ = self.drawn("youtube", words={"title": "Only this"}, extra=("--before", self.before))
        self.assertEqual(drawn, {"Only this"})

    def test_instagram_has_as_few_words_as_can_be(self) -> None:
        drawn, report = self.drawn("instagram", words={"title": "Garden House", "line": "not here"})
        self.assertEqual(drawn, {"Garden House"})
        self.assertTrue(all(output["line_not_drawn"] for output in report["outputs"]))

    def test_a_place_can_have_words_of_its_own(self) -> None:
        words = {"title": ["Garden", "House"], "places": {"litly": {"title": "House", "line": None}}, "line": "x y"}
        drawn, _ = self.drawn("litly", words=words)
        self.assertEqual(drawn, {"House"})
        for path in self.out.iterdir():
            path.unlink()
        two = self.write_words({"title": ["Garden", "House"]})
        self.refused(self.make("youtube", "litly", words=two), "one_title_line_only")  # no file for youtube either

    def test_words_that_do_not_fit_are_not_shortened(self) -> None:
        words = self.write_words({"title": "W" * 60})
        report = self.refused(self.make("youtube", words=words), "text_too_wide")
        self.assertEqual(report["place"], "youtube")
        self.assertGreater(report["percent_of_room"], 100)
        self.refused(self.make("youtube", words=self.write_words({"title": "W" * 61})), "text_too_long")
        self.refused(self.make("youtube", words=self.write_words({"title": ["a", "b", "c"]})), "text_too_long")

    def test_what_is_not_understood_is_refused(self) -> None:
        for value, cause in (("[]", "words_not_understood"), ("{", "words_not_understood"),
                             ({"title": "a", "subtitle": "b"}, "words_not_understood"),
                             ({"title": "a", "labels": {"roof": "b"}}, "words_not_understood"),
                             ({"title": "a", "places": {"tiktok": {}}}, "words_not_understood"),
                             ({"title": "a", "places": {"litly": {"places": {}}}}, "words_not_understood"),
                             ('{"title": "a", "title": "b"}', "words_not_understood"),
                             ({"title": 7}, "words_not_understood"), ({"line": "a"}, "text_empty"),
                             ({"title": "  "}, "text_empty"), ({"title": "a\tb"}, "text_control_characters"),
                             ({"title": "a\u202eb"}, "text_control_characters"),
                             ('{"title": "' + "a" * mod.MAX_WORDS_BYTES + '"}', "file_too_large")):
            with self.subTest(value=str(value)[:60]):
                answer = self.make(words=self.write_words(value))
                self.assertEqual(answer[0], 2, answer)
                if cause != "file_too_large":  # the size limit has the cause of the shared file check
                    self.assertEqual(answer[1]["cause"], cause, answer)
                self.assertEqual(self.made(), [])
        self.refused(self.make(words=self.write_words('{"title": "é"}', encoding="latin-1")), "text_encoding_unknown")
        self.assertEqual(self.make(words=self.write_words(WORDS, "bom.json", "utf-8-sig"), check=True)[0], 0)

    def test_no_play_button(self) -> None:
        for sign in "▶►⏵▷":
            with self.subTest(sign=f"U+{ord(sign):04X}"):
                self.refused(self.make(words=self.write_words({"title": f"{sign} watch"})), "play_button_sign")

    def test_virtual_is_pointed_out_not_changed(self) -> None:
        drawn, report = self.drawn("youtube", words={"title": "가상 리모델링"})
        self.assertEqual(drawn, {"가상 리모델링"})
        self.assertIn("says_virtual", report["notes"])

    def test_letters_the_font_lacks_are_named(self) -> None:
        report = self.refused(self.make(words=self.write_words({"title": "정원"})), "letters_missing_in_font")
        self.assertEqual(report["code_points"], ["U+C6D0", "U+C815"])

    def test_only_the_letters_that_are_drawn_are_looked_for_in_the_font(self) -> None:
        # a place that is not asked for, a line a place does not draw, a label without its picture, a title replaced
        for place, words in (("youtube", {"title": "Garden", "places": {"litly": {"title": "Garden \U0001F600"}}}),
                             ("instagram", {"title": "Garden", "line": "a \U0001F600"}),
                             ("youtube", {"title": "Garden", "labels": {"before": "\uc815\uc6d0"}}),
                             ("youtube", {"title": "\uc815\uc6d0", "places": {"youtube": {"title": "Garden"}}})):
            with self.subTest(place=place, words=words):
                code, report = self.make(place, words=self.write_words(words), check=True)
                self.assertEqual(code, 0, report)
        for place, words in (("litly", {"title": "Garden", "places": {"litly": {"title": "Garden \U0001F600"}}}),
                             ("youtube", {"title": "Garden", "line": "a \U0001F600"}),
                             ("youtube", {"title": "Garden", "labels": {"after": "a \U0001F600"}})):
            with self.subTest(place=place, words=words):
                report = self.refused(self.make(place, words=self.write_words(words)), "letters_missing_in_font")
                self.assertEqual(report["code_points"], ["U+1F600"])

    def test_korean_typed_as_separate_letters_is_put_together(self) -> None:
        self.assertEqual(mod.clean_line("\u1100\u1167\u110b\u116e\u11af"), "겨울")


class FontTests(Base):
    def test_the_report_says_what_the_font_says_of_itself(self) -> None:
        code, report = self.make(check=True)
        self.assertEqual(code, 0, report)
        self.assertEqual((report["font"]["file"], report["font"]["copyright"], report["font"]["license"]),
                         ("font.ttf", NOTICE, OFL))
        self.assertIn("not compared", report["font"]["checked"])

    def test_a_font_without_such_words_is_not_used(self) -> None:
        arial = self.inputs / "arial.ttf"
        arial.write_bytes(ARIAL.read_bytes())
        self.refused(self.make(font=arial), "font_terms_not_confirmed")
        broken = self.inputs / "broken.ttf"
        broken.write_bytes(b"\x00\x01\x00\x00\x00\x09")
        self.refused(self.make(font=broken), "font_unreadable")
        empty = self.inputs / "nameless.ttf"
        empty.write_bytes(b"\x00\x01\x00\x00\x00\x00" + b"\0" * 16)
        self.refused(self.make(font=empty), "font_terms_not_confirmed")

    def font_saying(self, terms: str | tuple) -> Path:
        path = self.inputs / "said.ttf"
        path.write_bytes(renamed_font(ARIAL.read_bytes(), terms))
        return path

    def test_words_that_deny_or_contradict_the_license_are_not_enough(self) -> None:
        added = "Commercial use requires a separate license."
        faq = " This license is available with a FAQ at: "
        for terms in ("This font is NOT licensed under the SIL Open Font License. All rights reserved.",
                      "This Font Software is not licensed under the SIL Open Font License.",
                      "See the SIL Open Font License for other fonts.",
                      "Any other use is prohibited. The following license, based on the SIL Open Font license, applies.",
                      OFL + " All rights reserved.", (OFL, "All rights reserved."),
                      (OFL, "This font is NOT licensed for use outside the company."),
                      (OFL, "Any other use is prohibited."),
                      OFL + " " + added, (OFL, "For personal use only. " + added), added + " " + OFL,
                      (OFL, (1, added)), (OFL, (2, added)), (OFL, ""), (),
                      OFL + faq + "https://example.com/OFL", OFL + faq + "https://scripts.sil.org.example.com/OFL",
                      "Copyright 2019 A Maker, with Reserved Font Name A Font. " + OFL,
                      "This Font Software is licensed under the SIL Open Font License."):
            with self.subTest(terms=terms):
                self.refused(self.make(font=self.font_saying(terms), check=True), "font_terms_not_confirmed")
        cut = self.font_saying(OFL + " " + added)
        data = bytearray(cut.read_bytes())  # the table is said to end before the added sentence does
        at = next(12 + 16 * number for number in range(struct.unpack_from(">H", data, 4)[0])
                  if data[12 + 16 * number:16 + 16 * number] == b"name")
        length = struct.unpack_from(">I", data, at + 12)[0]
        struct.pack_into(">I", data, at + 12, length - len((" " + added).encode("utf-16-be")))
        cut.write_bytes(data)
        self.refused(self.make(font=cut, check=True), "font_unreadable")

    def test_the_usual_words_of_an_open_font_are_enough(self) -> None:
        faq = " This license is available with a FAQ at: "
        as_is = (" This Font Software is distributed on an {}AS IS{} BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY "
                 "KIND, either express or implied. See the SIL Open Font License for the specific language, "
                 "permissions and limitations governing your use of this Font Software.")
        for terms in (OFL, OFL + faq + "http://scripts.sil.org/OFL", OFL + faq + "https://scripts.sil.org/OFL",
                      OFL + faq + "https://openfontlicense.org", OFL + as_is.format('"', '"'),
                      OFL + faq + "http://scripts.sil.org/OFL." + as_is.format("\u2018", "\u2019"),
                      "THIS FONT SOFTWARE IS LICENSED UNDER THE\r\nSIL  OPEN FONT LICENSE, Version 1.1.\r\n",
                      (OFL, (1, OFL), (3, OFL + faq + "https://scripts.sil.org/OFL"))):
            with self.subTest(terms=terms):
                code, report = self.make(font=self.font_saying(terms), check=True)
                self.assertEqual(code, 0, report)

    def without_font_option(self) -> tuple[int, dict]:
        return self.run_words("--words-file", self.words, "--for", "youtube", "--after", self.after, "--check")

    def test_noto_sans_kr_is_looked_for_and_nothing_else(self) -> None:
        windows, local = self.root / "windows", self.root / "local"
        (windows / "Fonts").mkdir(parents=True)
        with mock.patch.dict(os.environ, {"WINDIR": str(windows), "LOCALAPPDATA": str(local)}):
            (windows / "Fonts" / "arial.ttf").write_bytes(self.font_bytes)
            report = self.refused(self.without_font_option(), "font_not_found")
            self.assertIn("--font", report["what_to_do"])
            (windows / "Fonts" / "NotoSansKR-Bold.ttf").write_bytes(ARIAL.read_bytes())  # says no such thing
            self.refused(self.without_font_option(), "font_not_found")
            own = local / "Microsoft" / "Windows" / "Fonts"
            own.mkdir(parents=True)
            (own / "NotoSansKR-VF.ttf").write_bytes(self.font_bytes)  # fonts installed for one user
            code, report = self.without_font_option()
            self.assertEqual((code, report["font"]["file"]), (0, "NotoSansKR-VF.ttf"), report)


class PictureTests(Base):
    def test_a_small_picture_is_enlarged_a_little_at_most(self) -> None:
        # instagram, one 16:9 picture: the height left under the title decides how large it is shown
        code, report = self.make("instagram", check=True)
        self.assertEqual(code, 0, report)
        shown = report["outputs"][0]["pictures"][0]["height"]
        enough = (int(shown / 1.25 / 9) + 2) * 9
        code, report = self.make("instagram", check=True, after=self.picture("enough.png", (enough // 9 * 16, enough)))
        self.assertEqual(code, 0, report)
        self.assertLessEqual(report["outputs"][0]["pictures"][0]["scale_percent"], 125.0)
        small = self.picture("small.png", (320, 180))
        report = self.refused(self.make("instagram", after=small), "picture_too_small")
        self.assertEqual(report["picture_size"], "320x180")
        self.assertGreater(int(report["least_size"].split("x")[0]), 1000)

    def test_too_many_pixels_and_other_files_are_refused(self) -> None:
        with mock.patch.object(mod.vs, "MAX_PHOTO_PIXELS", 1000):
            self.refused(self.make(), "image_too_many_pixels")
        text = self.inputs / "not.png"
        text.write_bytes(b"not a picture")
        self.refused(self.make(after=text), "image_unreadable")
        moving = self.inputs / "moving.webp"
        frames = [Image.new("RGB", (640, 360), color) for color in ("red", "blue")]
        frames[0].save(moving, save_all=True, append_images=frames[1:])
        self.refused(self.make(after=moving), "image_multi_frame")

    def test_a_see_through_drawing_and_a_turned_photo(self) -> None:
        plan = self.inputs / "plan.png"
        Image.new("RGBA", (1600, 900), (0, 0, 0, 0)).save(plan)
        turned = self.inputs / "turned.jpg"
        exif = Image.Exif()
        exif[0x0112] = 6  # stored on its side
        corner_picture((1200, 900)).save(turned, exif=exif)
        code, report = self.make("linkedin", after=turned, extra=("--plan", plan), check=True)
        self.assertEqual(code, 0, report)
        self.assertIn("plan:transparency_filled_white", report["notes"])
        spot = next(spot for spot in report["outputs"][0]["pictures"] if spot["role"] == "after")
        self.assertGreater(spot["height"], spot["width"])


class SafetyTests(Base):
    def digests(self) -> dict:
        return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in self.inputs.iterdir()}

    def test_check_makes_nothing(self) -> None:
        before = self.digests()
        code, report = self.make(*ALL, check=True)
        self.assertEqual((code, report["ready"], self.made()), (0, True, []), report)
        self.assertEqual(len(report["outputs"]), 12)
        self.assertEqual(self.digests(), before)

    def test_the_sources_are_only_read(self) -> None:
        before = self.digests()
        self.assertEqual(self.make(*ALL, extra=("--before", self.before))[0], 0)
        self.assertEqual(self.digests(), before)

    def test_a_file_that_is_there_is_never_replaced(self) -> None:
        there = self.out / "work-litly-b.png"
        there.write_bytes(b"mine")
        code, report = self.make("youtube", "litly")
        self.assertEqual((code, report["cause"], report["file"]), (2, "output_exists", "work-litly-b.png"), report)
        self.assertEqual((self.made(), there.read_bytes()), ([there.name], b"mine"))

    def test_a_command_line_that_is_not_complete_or_safe(self) -> None:
        for name in ("../work", "a\\b", ".hidden", "a" * 61, "c:work"):
            with self.subTest(name=name):
                command = ("--words-file", self.words, "--for", "youtube", "--after", self.after, "--font", self.font,
                           "--out-dir", self.out, "--name", name)
                self.refused(self.run_words(*command), "name_not_usable")
        base = ("--words-file", self.words, "--for", "youtube", "--after", self.after, "--font", self.font)
        self.refused(self.run_words(*base), "usage")
        self.refused(self.run_words(*base, "--out-dir", self.out), "usage")
        self.refused(self.run_words(*base, "--check", "--accent", "red"), "usage")
        self.refused(self.run_words(*base, "--chec"), "usage")
        self.refused(self.make("youtube", extra=("--before", self.after)), "same_picture_twice")
        self.refused(self.run_words(*base, "--out-dir", self.root / "none", "--name", "work"), "output_folder_missing")

    def test_paths_that_are_not_plain_local_files_are_refused(self) -> None:
        code, report = self.make(after=Path("after.png"))
        self.assertEqual((code, self.made()), (2, []), report)
        with mock.patch.object(mod.av, "is_remote_drive", return_value=True):
            self.refused(self.make(), "remote_drive_rejected")

    @unittest.skipUnless(os.name == "nt", "a junction of Windows")
    def test_a_link_on_the_way_is_refused(self) -> None:
        link = self.root / "link"
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(self.inputs)], check=True, capture_output=True)
        self.addCleanup(os.rmdir, link)
        self.refused(self.make(after=link / "after.png"), "link_rejected")
        command = ("--words-file", self.words, "--for", "youtube", "--after", self.after, "--font", self.font,
                   "--out-dir", link, "--name", "work")  # nothing is written through a link either
        self.refused(self.run_words(*command), "link_rejected")
        self.assertFalse(list(self.inputs.glob("work-*")))

    def test_a_failure_while_drawing_leaves_no_file(self) -> None:
        with mock.patch.object(mod, "draw", side_effect=OSError("disk")):
            code, report = self.make("youtube")
        self.assertEqual((code, report["cause"], self.made()), (3, "write_failed", []), report)

    def test_what_was_already_written_is_said(self) -> None:
        real, calls = mod.vs.publish, []

        def publish(made: str, out: str) -> None:
            calls.append(out)
            if len(calls) == 3:
                raise mod.Failed("publish_failed")
            real(made, out)

        with mock.patch.object(mod.vs, "publish", publish):
            code, report = self.make("youtube", "litly")
        self.assertEqual((code, report["cause"]), (3, "publish_failed"), report)
        self.assertEqual(report["files_written"], ["work-youtube-a.png", "work-youtube-b.png"])
        self.assertEqual(self.made(), report["files_written"])

    def test_a_work_folder_that_stays_is_named(self) -> None:
        with mock.patch.object(mod.vs.shutil, "rmtree"), mock.patch.object(mod, "draw", side_effect=KeyboardInterrupt):
            code, report = self.make("youtube")
        self.assertEqual((code, report["cause"]), (3, "interrupted"), report)
        self.assertEqual(self.made(), [report["leftover_work_folder"]])

    def test_an_interrupted_cleanup_still_says_what_was_written(self) -> None:
        with mock.patch.object(mod.vs.shutil, "rmtree", side_effect=KeyboardInterrupt):
            code, report = self.make("youtube")
        self.assertEqual((code, report["cause"]), (3, "interrupted"), report)
        self.assertEqual(report["files_written"], ["work-youtube-a.png", "work-youtube-b.png"])
        self.assertEqual(self.made(), sorted([*report["files_written"], report["leftover_work_folder"]]))

    def test_the_text_of_a_failure_never_reaches_the_screen(self) -> None:
        with mock.patch.object(mod, "lay_out", side_effect=RuntimeError(str(self.root))):
            code, report = self.make("youtube")
        self.assertEqual((code, report["cause"]), (3, "internal"), report)

    def test_run_as_a_program_without_leaving_anything_beside_the_scripts(self) -> None:
        held = sorted(str(path) for path in SCRIPT_DIR.rglob("*"))
        done = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT_DIR / "thumb_make.py"), "--words-file",
                               str(self.words), "--for", "litly", "--after", str(self.after), "--font", str(self.font),
                               "--check"], capture_output=True, text=True, encoding="utf-8", timeout=60, check=False,
                              env={**os.environ, "PYTHONDONTWRITEBYTECODE": ""})
        self.assertEqual((done.returncode, done.stderr), (0, ""), done.stdout)
        self.assertEqual(json.loads(done.stdout)["ready"], True)
        self.assertEqual(sorted(str(path) for path in SCRIPT_DIR.rglob("*")), held)


class SkillTests(unittest.TestCase):
    """The thumbnail skill of each edition names the command, and its script path leads to the file."""

    @staticmethod
    def skills() -> list[Path]:
        return [path for pattern in ("skills/renderboss-thumbnail/SKILL.md",
                                     "claude/plugins/*/skills/renderboss-thumbnail/SKILL.md",
                                     "plugins/*/skills/renderboss-thumbnail/SKILL.md") for path in HERE.glob(pattern)]

    def test_the_skill_of_each_edition(self) -> None:
        self.assertTrue(self.skills())
        options = {word for action in mod.build_parser()._actions for word in action.option_strings} - {"-h", "--help"}
        for path in self.skills():
            with self.subTest(skill=path):
                text = path.read_text(encoding="utf-8")
                self.assertTrue(text.startswith("---\nname: renderboss-thumbnail\ndescription: "))
                for word in ("thumb_make.py", *options, *mod.PLACES, *(f"{w}×{h}" for w, h in mod.PLACES.values())):
                    self.assertIn(word, text)
                said = "<plugin root>/scripts/thumb_make.py" if "<plugin root>" in text else "../../scripts/thumb_make.py"
                self.assertIn(said, text)
                self.assertTrue((path.parents[2] / "scripts" / "thumb_make.py").is_file())
                for word in ("image_gen", "generate_image", "--photo-style", "--send-copy", "--prepare"):
                    self.assertNotIn(word, text)
                # TEAM-RULES 2-2: Claude Code writes the instructions and checks; making is for Codex or Antigravity
                claude = (path.parents[2] / ".claude-plugin").is_dir()
                self.assertEqual("시안을 만드는 명령(`--check` 없는 실행)은 직접 실행하지 않습니다" in text, claude)
                if claude:
                    for word in ("Codex", "Antigravity", "지시서"):
                        self.assertIn(word, text)


class SkillWordTests(Base):
    def test_the_skill_names_the_places_that_draw_no_line(self) -> None:
        silent: set[str] = set()
        for extra in ((), ("--before", self.before)):
            code, report = self.make(*ALL, check=True, extra=extra)
            self.assertEqual(code, 0, report)
            silent |= {output["place"] for output in report["outputs"] if output["line_not_drawn"]}
        names = {"youtube": ("유튜브", "YouTube"), "instagram": ("인스타그램", "Instagram"),
                 "linkedin": ("링크드인", "LinkedIn"), "behance": ("비핸스", "Behance"),
                 "portfolio": ("홈페이지", "portfolio"), "litly": ("리틀리", "Litly")}
        for path in SkillTests.skills():
            with self.subTest(skill=path):
                text = path.read_text(encoding="utf-8")
                said = text.split("`line_not_drawn`", 1)[1].split("(", 1)[1].split(")", 1)[0]
                self.assertEqual({place for place, words in names.items() if any(word in said for word in words)},
                                 silent, said)


if __name__ == "__main__":
    unittest.main()
