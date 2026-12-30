"""STYLE-PICK-1227, RB-PROPS: --photo-style keep_objects|photo_first|real_products on --prepare (the same file in tests/, codex/tests/, agy/tests/).

There is no default. Leaving it out keeps the old instruction (test_space.py holds those bytes), records nothing and
says on stderr that the user was not asked yet. Job files of earlier versions have no "photo_style" and still finalize.
Only small flat pictures drawn here are used. No picture is generated, so what is held here is the instruction text and
the written review rules, not what a generator or a reviewing AI does with them.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parents[1]
SCRIPT_DIRS = [path for path in (HERE / "scripts", HERE / "claude" / "plugins" / "sodam-renderboss" / "scripts",
                                 HERE / "plugins" / "architectural-render-guard" / "scripts",
                                 HERE / "plugins" / "sodam-renderboss" / "scripts")
               if (path / "builtin_guard.py").is_file()]
ENTRIES = ("builtin_guard.py", "render_guard.py")
STYLES = ("keep_objects", "photo_first", "real_products")
ASK = "--photo-style"

# photo_first: furniture and fixtures keep their design, nothing is added, only fine details of what is there may differ
FURNITURE = ("Furniture, built-in pieces and fixtures, down to parts such as seat backs, cushions and ceiling vents, keep "
             "the shape, construction and base colour shown in image 1: a solid part stays solid and an open part stays "
             "open, unless requested above.")
NOTHING_NEW = ("Add nothing to shelves, tables, floors, walls or ceilings that image 1 does not show, such as new "
               "flowers, plants, containers or decorations, and remove or replace nothing there, unless requested above.")
SMALL = ("Small things that image 1 already shows may differ a little in grain, wrinkles, leaf shapes and how they have "
         "settled; their number and kind stay the same, unless requested above.")
VIEW_INSIDE = "The view through windows, the sky and reflections in glass may change to look real."
STREET = ("Outside, add no vehicles, loose leaves, litter, planting or street objects that image 1 does not show, "
          "unless requested above.")
UNREQUESTED = ", unrequested new objects, unrequested changes to the shape or colour of furniture and fixtures"
REQUESTS_FIRST = ("The requests above come first: where a change they name differs from a standard rule below (keep, "
                  "do-not-add including people and text, or the standard Avoid list), make that change, and follow those "
                  "rules for everything the requests do not name. A style or mood word by itself names no new object, "
                  "person or change of shape.")
CAMERA = ("Photographic behaviour: a real full-frame camera that keeps the field of view, perspective and line directions "
          "of image 1 as they are (do not straighten, widen or recompose), a slightly soft far distance or near "
          "foreground, natural highlight roll-off, soft real shadows and gentle sensor grain.")
NO_EXTRAS = "Do not add text, lettering, logos, watermarks or people that image 1 does not show."
DIRECT = "Add two people and change the chair backs to slats"

# The whole keep_objects instruction as v0.16.0 (main b8ec79d) wrote it for this test's picture and words.
TOOL = "built-in tool" if HERE.name == "codex" else "image backend"
KEEP_HEAD = "Use case: sketch-to-render or precise-object-edit.\n"
KEEP_STYLE = (
    "Photo style: keep the objects. Image 1 is the authoritative visual reference: do not merely retouch it, and replace each simple shape with the real look of that same object.\n"
    "Apart from the requested changes, keep the on-screen position, count, silhouette and base colour of every object shown in image 1, large furniture or street elements and small things alike (cups, vases, books, pots and the like). Where image 1 hides an object partly or shows it small, keep it that way. Do not add new objects, and do not remove or move existing ones. If an imagined photographic detail disagrees with image 1, image 1 wins.\n")
KEEP_PHOTO = (
    "Make it an unretouched photograph of the real, built place, taken from exactly the same camera position. Redraw every computer-looking surface as its real material.\n"
    "Photographic behaviour: a real full-frame camera at about 24-35 mm, straight verticals, a slightly soft far distance or near foreground, natural highlight roll-off, soft real shadows and gentle sensor grain.\n")
KEEP_LIGHT = ("Do not add text, lettering, logos, watermarks or people that image 1 does not show.\n"
              "Lighting: neutral light with a neutral color temperature; keep the light direction of image 1. No dramatic, colored or added light sources unless requested above.\n")
KEEP_TAIL = ("Target composition: keep the exact width-to-height proportions of image 1 (1024x768); do not crop, pad or reframe to a preset ratio. Preserve the primary image framing when editing.\n"
             f"Requested output resolution: 2K when supported by the {TOOL}.\n"
             "Produce one photorealistic image.\n")
KEEP_V0160 = {
    "interior": (
        KEEP_HEAD
        + "Edit image 1. Images 2+ are references for style, material, environment, interior details, or requested composition only.\n"
        "Locked interior subject: the room of image 1\n"
        "Requested style and allowed changes: warm natural photograph\n"
        "Preserve the shape and position of the walls, windows, doors, columns and ceiling, the camera view, and the position of the large furniture of image 1.\n"
        + KEEP_STYLE
        + "Make the photographic feel with surface texture, reflections, light and small traces of use, not with new objects.\n"
        + KEEP_PHOTO
        + "Real places are never spotless or evenly lit: faint scuffs on the floor, smudges on glass and dark surfaces, slight creases in fabric, small irregularities in paint and joints.\n"
        + KEEP_LIGHT
        + "Avoid: different room shape, moved, extra or missing walls, windows, doors or columns, changed ceiling shape, changed camera view, moved large furniture, cartoon style, distorted perspective, added, removed or moved objects\n"
        + KEEP_TAIL),
    "exterior": (
        KEEP_HEAD
        + "Edit image 1. Images 2+ are references for style, material, environment, facade details, or requested composition only.\n"
        "Locked building subject: the room of image 1\n"
        "Requested style and allowed changes: warm natural photograph\n"
        "Preserve the building massing, footprint, floor count, roofline, camera view, facade proportions, door and window count, size, and position.\n"
        "Preserve stairs, ramps, platforms, railings, columns, canopy, balconies, terraces, entrances, and signage unless explicitly requested otherwise.\n"
        + KEEP_STYLE
        + "Make the photographic feel with surface texture, light, small traces of use and only the reflections image 1 already shows, not with new objects.\n"
        + KEEP_PHOTO
        + "Real places are never spotless or evenly lit: rain streaks under sills, dirt at the base of walls, slightly uneven joints and weathered surfaces, dust on glass.\n"
        + KEEP_LIGHT
        + "Do not add a background, skyline, distant buildings, water or waterfront, forest or tree reflections, or any reflection that image 1 does not already show, unless requested above.\n"
        "Keep fixed: building form, proportions, floor count, windows and camera view of image 1. Do not change the buildings or windows.\n"
        "Avoid: different building, extra floors, extra or missing windows, changed entrance, changed sign text, new signboards, cartoon style, distorted perspective, added, removed or moved objects\n"
        + KEEP_TAIL),
}

# The whole photo_first instruction as v0.16.3 (main 7353164) wrote it: RB-PROPS adds a style and changes neither old one.
FIRST_RULES = (
    "Photo style: photo feel first. Do not merely retouch image 1: show every simple or computer-looking surface as its real material, as in a photograph, without changing the design of the thing it belongs to.\n"
    "Keep the shape of the building or room, the position and number of doors and windows, the camera position, height, angle and framing, and the position and type of the large furniture or large street elements as in image 1.\n"
    + FURNITURE + "\n" + NOTHING_NEW + "\n"
    "Make the photographic feel with real materials, light, shadows, the lens and natural traces of use on surfaces, not with new or redesigned objects.\n"
    + SMALL + "\n")
PHOTO_ONE = "Make it an unretouched photograph of the real, built place, taken from exactly the same camera position. Redraw every computer-looking surface as its real material.\n"
OUTSIDE_THREE = (
    "The sky, the reflections in glass and the view through windows may change to look real, but do not add a background, skyline, distant buildings, water or waterfront, or forest or tree reflections that image 1 does not already show, unless requested above.\n"
    "Keep fixed: building form, proportions, floor count, the number, size and position of the windows, and the camera view of image 1.\n"
    + STREET + "\n")
PHOTO_FIRST_V0163 = {
    "interior": (
        KEEP_HEAD
        + "Edit image 1. Images 2+ are references for style, material, environment, interior details, or requested composition only.\n"
        "Locked interior subject: the room of image 1\n"
        "Requested style and allowed changes: warm natural photograph\n"
        + REQUESTS_FIRST + "\n"
        "Preserve the shape and position of the walls, windows, doors, columns and ceiling, the camera view, and the position of the large furniture of image 1.\n"
        + FIRST_RULES + VIEW_INSIDE + "\n" + PHOTO_ONE + CAMERA + "\n"
        + "Real places are never spotless or evenly lit: faint scuffs on the floor, smudges on glass and dark surfaces, slight creases in fabric, small irregularities in paint and joints.\n"
        + KEEP_LIGHT
        + "Avoid: different room shape, moved, extra or missing walls, windows, doors or columns, changed ceiling shape, changed camera view, moved large furniture, cartoon style, distorted perspective" + UNREQUESTED + "\n"
        + KEEP_TAIL),
    "exterior": (
        KEEP_HEAD
        + "Edit image 1. Images 2+ are references for style, material, environment, facade details, or requested composition only.\n"
        "Locked building subject: the room of image 1\n"
        "Requested style and allowed changes: warm natural photograph\n"
        + REQUESTS_FIRST + "\n"
        "Preserve the building massing, footprint, floor count, roofline, camera view, facade proportions, door and window count, size, and position.\n"
        "Preserve stairs, ramps, platforms, railings, columns, canopy, balconies, terraces, entrances, and signage unless explicitly requested otherwise.\n"
        + FIRST_RULES + PHOTO_ONE + CAMERA + "\n"
        + "Real places are never spotless or evenly lit: rain streaks under sills, dirt at the base of walls, slightly uneven joints and weathered surfaces, dust on glass.\n"
        + KEEP_LIGHT + OUTSIDE_THREE
        + "Avoid: different building, extra floors, extra or missing windows, changed entrance, changed sign text, new signboards, cartoon style, distorted perspective" + UNREQUESTED + "\n"
        + KEEP_TAIL),
}

# real_products: where things stand, how big and how many are kept; only how plainly they are drawn may change
REAL_HEAD = ("Photo style: real products. Image 1 fixes what stands where, how big it is and how many there are, not how "
             "simply it is drawn: show every plain or box-like piece of furniture, fitting and small object as the real "
             "manufactured item of that same kind, as in a photograph.")
REAL_STAYS = ("Keep the shape of the building or room, the position, size and number of doors and windows, the camera "
              "position, height, angle and framing, and the position and size of the large furniture or large street "
              "elements as in image 1.")
REAL_COUNT = ("Keep the kind, count, place, overall size, facing direction and base colour of every object in image 1, "
              "unless requested above: add none, remove none, move none and turn none into another kind of thing.")
REAL_SHAPE = ("Only its shape, construction, parts and material may change, as far as a real item of that kind and size "
              "has them, within the same footprint and height: thickness, rounded edges, seams, joints, legs, handles, "
              "and for books their covers, spines and page edges.")
REAL_NOT_PASTED = ("Draw each one inside the scene with the perspective, light and contact shadows of image 1: no cut-out "
                   "or pasted-on look, no product-catalogue lighting and nothing floating.")
REAL_LINES = (REAL_HEAD, REAL_STAYS, REAL_COUNT, REAL_SHAPE, REAL_NOT_PASTED)
REAL_AVOID = (", unrequested added, removed, moved or resized objects, objects turned into another kind, cut-out or "
              "pasted-on objects")


class Base(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.folder = Path(holder.name).resolve()
        self.count = 0
        Image.new("RGB", (1024, 768), (120, 110, 100)).save(self.folder / "primary.png")

    def run_script(self, script: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(script), *args], capture_output=True,
                              text=True, encoding="utf-8", check=False, cwd=self.folder)

    def edit_arguments(self, *more: str) -> list[str]:
        return ["--image", str(self.folder / "primary.png"), "--locked-subject", "the room of image 1",
                "--style", "warm natural photograph", *more]

    def prepare(self, script: Path, *args: str) -> tuple[str, dict, str, Path]:
        self.count += 1
        done = self.run_script(script, "--prepare", *args, "--out-dir", str(self.folder / f"o{self.count}"),
                               "--prefix", "p")
        self.assertEqual(done.returncode, 0, done.stderr)
        job_path = Path(json.loads(done.stdout)["job_file"])
        job = json.loads(job_path.read_text(encoding="utf-8"))
        return Path(job["prompt_file"]).read_text(encoding="utf-8"), job, done.stderr, job_path

    def every(self):
        for directory in SCRIPT_DIRS:
            for entry in ENTRIES:
                yield directory / entry


class TwoWordings(Base):
    def test_each_style_has_its_own_instruction_inside_and_outside(self) -> None:
        for script in self.every():
            for space in ((), ("--space", "interior")):
                with self.subTest(script=script, space=space):
                    keep, keep_job, _, _ = self.prepare(script, *self.edit_arguments(*space, ASK, "keep_objects"))
                    photo, photo_job, _, _ = self.prepare(script, *self.edit_arguments(*space, ASK, "photo_first"))
                    self.assertEqual((keep_job["photo_style"], photo_job["photo_style"]), STYLES[:2])
                    self.assertIn("Photo style: keep the objects.", keep)
                    self.assertIn("count, silhouette and base colour of every object", keep)
                    self.assertIn("cups, vases, books, pots", keep)
                    self.assertIn("Do not add new objects, and do not remove or move existing ones.", keep)
                    self.assertIn("added, removed or moved objects", keep.split("\nAvoid: ")[1])
                    self.assertIn("Photo style: photo feel first.", photo)
                    self.assertIn(FURNITURE, photo)
                    self.assertNotIn("Do not add new objects", photo)
                    self.assertNotIn("every object shown", photo)
                    # the old sentences that let small things change, or forbid anything else, would contradict a style
                    for old in ("small objects, and people's poses and faces may change",
                                "Change only requested materials, lighting, landscape"):
                        self.assertNotIn(old, keep)
                        self.assertNotIn(old, photo)

    def test_the_large_things_stay_fixed_in_both(self) -> None:
        for script in self.every():
            for style in STYLES:
                with self.subTest(script=script, style=style):
                    inside = self.prepare(script, *self.edit_arguments("--space", "interior", ASK, style))[0]
                    self.assertIn("position of the large furniture of image 1", inside)
                    outside = self.prepare(script, *self.edit_arguments(ASK, style))[0]
                    self.assertIn("Preserve the building massing", outside)

    def test_nothing_asks_the_generator_to_add_objects_and_no_scene_is_named(self) -> None:
        for script in self.every():
            for style in STYLES:
                with self.subTest(script=script, style=style):
                    text = self.prepare(script, *self.edit_arguments(ASK, style))[0].lower()
                    for word in ("you may add", "bicycle", "parked", "sofa", "fallen leaves", "tote bag"):
                        self.assertNotIn(word, text)


class OneAllowance(Base):
    """What may change and what is forbidden must not contradict each other, in every edition's real instruction."""

    BAN = "forest or tree reflections, or any reflection that image 1 does not already show, unless requested above."
    ONE = ("The sky, the reflections in glass and the view through windows may change to look real, but do not add a "
           "background, skyline, distant buildings, water or waterfront, or forest or tree reflections that image 1 "
           "does not already show, unless requested above.")

    def outputs(self, style: str, *space: str) -> list[tuple[Path, str]]:
        return [(script, self.prepare(script, *self.edit_arguments(*space, ASK, style))[0]) for script in self.every()]

    def test_outside_photo_first_says_what_may_change_in_one_sentence(self) -> None:
        for script, text in self.outputs("photo_first"):
            with self.subTest(script=script):
                self.assertIn(self.ONE, text)
                self.assertNotIn("any reflection that image 1 does not already show", text)
                self.assertNotIn("Do not change the buildings or windows", text)
                self.assertIn("the number, size and position of the windows", text)
                self.assertNotIn(VIEW_INSIDE, text)  # outside it is said once, with its limit

    def test_outside_keep_objects_keeps_every_ban_and_asks_for_no_other_reflection(self) -> None:
        for script, text in self.outputs("keep_objects"):
            with self.subTest(script=script):
                self.assertIn(self.BAN, text)
                self.assertIn("Do not change the buildings or windows.", text)
                self.assertIn("only the reflections image 1 already shows", text)
                self.assertNotIn("texture, reflections", text)
                self.assertNotIn("may change", text)

    def test_inside_has_no_outside_ban(self) -> None:
        for style, part in (("photo_first", VIEW_INSIDE), ("keep_objects", "surface texture, reflections, light")):
            for script, text in self.outputs(style, "--space", "interior"):
                with self.subTest(script=script, style=style):
                    self.assertIn(part, text)
                    self.assertNotIn("Do not add a background", text)
                    self.assertNotIn("any reflection that image 1", text)


class KeepObjectsUnchanged(Base):
    def test_the_instruction_is_the_one_of_v0160_to_the_letter(self) -> None:
        for script in self.every():
            for name, space in (("interior", ("--space", "interior")), ("exterior", ("--space", "exterior")),
                                ("exterior", ())):
                with self.subTest(script=script, space=space):
                    text = self.prepare(script, *self.edit_arguments(*space, ASK, "keep_objects"))[0]
                    self.assertEqual(text, KEEP_V0160[name])


class PhotoFirstUnchanged(Base):
    def test_the_instruction_is_the_one_of_v0163_to_the_letter(self) -> None:
        for script in self.every():
            for name, space in (("interior", ("--space", "interior")), ("exterior", ("--space", "exterior")),
                                ("exterior", ())):
                with self.subTest(script=script, space=space):
                    text = self.prepare(script, *self.edit_arguments(*space, ASK, "photo_first"))[0]
                    self.assertEqual(text, PHOTO_FIRST_V0163[name])


class RealProducts(Base):
    """RB-PROPS: place, size, count and kind stay; a plain shape may become the shape of the real product."""

    SPACES = (("--space", "interior"), ())

    def test_things_are_held_and_only_their_look_may_change(self) -> None:
        for script in self.every():
            for space in self.SPACES:
                with self.subTest(script=script, space=space):
                    text, job, errors, _ = self.prepare(script, *self.edit_arguments(*space, ASK, "real_products"))
                    self.assertEqual(job["photo_style"], "real_products")
                    self.assertNotIn("--photo-style", errors)
                    lines = text.splitlines()
                    start = lines.index(REAL_HEAD)
                    self.assertEqual(lines[start:start + len(REAL_LINES)], list(REAL_LINES))
                    for line in (CAMERA, NO_EXTRAS, REQUESTS_FIRST):
                        self.assertEqual(lines.count(line), 1, line)
                    self.assertLess(lines.index(REQUESTS_FIRST), start)
                    avoid = next(line for line in lines if line.startswith("Avoid: "))
                    self.assertTrue(avoid.endswith(REAL_AVOID), avoid)
                    # nothing of the two old styles, which hold the shapes, and no line that lets things change freely
                    for other in ("keep the objects", "photo feel first", FURNITURE, "silhouette", NOTHING_NEW, SMALL,
                                  "small objects, and people's poses and faces may change", "24-35 mm"):
                        self.assertNotIn(other, text)

    def test_inside_and_outside_keep_the_building(self) -> None:
        for script in self.every():
            with self.subTest(script=script):
                inside = self.prepare(script, *self.edit_arguments("--space", "interior", ASK, "real_products"))[0]
                self.assertIn(VIEW_INSIDE, inside.splitlines())
                self.assertIn("position of the large furniture of image 1", inside)
                self.assertNotIn("Outside,", inside)
                self.assertNotIn("Do not add a background", inside)
                outside = self.prepare(script, *self.edit_arguments(ASK, "real_products"))[0]
                self.assertIn(OUTSIDE_THREE, outside)
                self.assertIn("Preserve the building massing", outside)
                self.assertNotIn(VIEW_INSIDE, outside.splitlines())
                self.assertNotIn("Do not change the buildings or windows", outside)

    def test_what_the_user_asks_for_comes_first(self) -> None:
        for script in self.every():
            for space in self.SPACES:
                with self.subTest(script=script, space=space):
                    lines = self.prepare(script, *self.edit_arguments(
                        *space, "--prompt", "put a red door on the left", "--extra", DIRECT, ASK,
                        "real_products"))[0].splitlines()
                    said = lines.index(REQUESTS_FIRST)
                    for asked in ("Also requested: put a red door on the left", "Additional requirements: " + DIRECT):
                        self.assertEqual(lines.count(asked), 1)
                        self.assertLess(lines.index(asked), said)
                    self.assertLess(said, lines.index(REAL_COUNT))

    def test_the_question_and_the_help_name_it_without_a_promise(self) -> None:
        for script in self.every():
            with self.subTest(script=script):
                asked = self.prepare(script, *self.edit_arguments())[2]
                self.assertIn("real_products (only place, size and count are kept", asked)
                done = self.run_script(script, "--help")
                self.assertEqual(done.returncode, 0, done.stderr)
                said = " ".join(done.stdout.split())
                self.assertIn("real_products: place, size, count and kind of things are kept", said)

    def test_every_skill_offers_it(self) -> None:
        skills = [path for pattern in ("skills/*/SKILL.md", "claude/plugins/*/skills/*/SKILL.md",
                                       "plugins/*/skills/*/SKILL.md") for path in HERE.glob(pattern)]
        self.assertTrue(skills)
        for path in skills:
            with self.subTest(skill=path):
                text = path.read_text(encoding="utf-8")
                said = [line for line in text.splitlines() if "(`real_products`" in line
                        or line.lstrip().startswith("- `real_products`")]
                self.assertEqual(len(said), 1)
                korean = "실제 제품처럼" in said[0]
                for word in (("자리", "크기", "개수", "오려 붙인") if korean else ("place", "size", "count", "cut-out")):
                    self.assertIn(word, said[0])
                self.assertIn("[--photo-style keep_objects|photo_first|real_products]" if "--photo-style keep_objects|"
                              in text else "real_products", text)


# What the review of a result is told: builtin_guard writes it into the job file from the photo style and the space
REVIEW_KEYS = {"rule", "asked", "may_change", "fail_unless_asked"}
HELD_PLACE = "place of the large furniture or large street elements"
NEW_BACKGROUND = "an added background, skyline, distant buildings, water or waterfront"
NEW_VIEW = "a new view outside the windows"
NEW_REFLECTIONS = "new forest or tree reflections"
ANY_REFLECTION = "any reflection image 1 does not show, glass included"
REVIEW_SPACES = (("--space", "interior"), ("--space", "exterior"), ())
REVIEW_STYLE_ARGUMENTS = ((), *((ASK, style) for style in STYLES))
MOVE_SOFA = "소파를 창가로 옮겨 주세요"
ADD_MOUNTAIN = "외관에 산 배경을 추가해 주세요"
DOCS = ("agents/renderboss-reviewer.md", "claude/plugins/*/agents/renderboss-reviewer.md",
        "skills/architectural-render-guard/SKILL.md", "plugins/architectural-render-guard/skills/*/SKILL.md",
        "plugins/sodam-renderboss/skills/*/SKILL.md")


def verdict(review: dict, change: str, request: str) -> str:
    """The rule of the review block applied to one change: what was asked passes, else its line in the list fails."""
    if any(request in line for line in review["asked"]):
        return "pass"
    return "fail" if change in review["fail_unless_asked"] else "not listed"


class ReviewRules(Base):
    """The review of a result is done by an AI. What it is told to accept and to reject is made in one place, the job
    file, so it is held there and the review documents only point at it."""

    def review(self, script: Path, *more: str) -> dict:
        return self.prepare(script, *self.edit_arguments(*more))[1]["review"]

    def test_each_style_says_what_may_differ_and_what_fails(self) -> None:
        wanted = {  # style: (in what may differ, in what fails)
            "keep_objects": (("material",), ("position", "count", "outline", "colour", "added", "removed")),
            "photo_first": (("grain", "wrinkles"), ("shape", "construction", "colour", "added", "removed")),
            "real_products": (("outline", "construction", "parts", "material"),
                              ("added", "removed", "moved", "kind", "count", "size", "facing", "colour", "cut-out",
                               "floating")),
        }
        for script in self.every():
            for style, (may, must_not) in wanted.items():
                for space in REVIEW_SPACES:
                    with self.subTest(script=script, style=style, space=space):
                        review = self.review(script, *space, ASK, style)
                        self.assertEqual(set(review), REVIEW_KEYS)  # no list that fails a change even when asked for
                        allowed, rejected = (" / ".join(review[key]) for key in ("may_change", "fail_unless_asked"))
                        for word in may:
                            self.assertIn(word, allowed)
                        for word in must_not:
                            self.assertIn(word, rejected)
                        for never in ("count", "size", "added", "removed", "moved", "position"):
                            self.assertNotIn(never, allowed)

    def test_no_style_lets_the_building_or_the_large_furniture_move_unasked(self) -> None:
        for script in self.every():
            for style in REVIEW_STYLE_ARGUMENTS:
                for space in REVIEW_SPACES:
                    with self.subTest(script=script, style=style, space=space):
                        fails = self.review(script, *space, *style)["fail_unless_asked"]
                        for line in ("number, size or position of doors, windows and columns",
                                     "camera position, height, angle and framing", HELD_PLACE):
                            self.assertIn(line, fails)

    def test_outside_what_the_instruction_bans_fails_the_review(self) -> None:
        for script in self.every():
            for style in REVIEW_STYLE_ARGUMENTS:
                with self.subTest(script=script, style=style):
                    text, job, _, _ = self.prepare(script, *self.edit_arguments(*style))
                    outside = job["review"]
                    inside = self.review(script, "--space", "interior", *style)
                    self.assertIn(NEW_BACKGROUND, outside["fail_unless_asked"])
                    self.assertNotIn(NEW_BACKGROUND, inside["fail_unless_asked"])
                    photo = bool(style) and style[1] in ("photo_first", "real_products")
                    self.assertEqual("forest or tree reflections" in text, photo or not style or style[1] == "keep_objects")
                    self.assertEqual(NEW_REFLECTIONS in outside["fail_unless_asked"], photo)
                    # an old glass reflection is fine, a new one is not: outside none is allowed for keep_objects
                    self.assertEqual(ANY_REFLECTION in outside["fail_unless_asked"],
                                     bool(style) and style[1] == "keep_objects")
                    for line in (NEW_REFLECTIONS, ANY_REFLECTION):
                        self.assertNotIn(line, inside["fail_unless_asked"])

    def test_the_same_change_passes_when_asked_for_and_fails_when_not(self) -> None:
        for script in self.every():
            for style in REVIEW_STYLE_ARGUMENTS:
                for space in REVIEW_SPACES:
                    plain = self.review(script, *space, *style)
                    interior = "interior" in space
                    changes = [(MOVE_SOFA, HELD_PLACE)]
                    if not interior:
                        changes.append((ADD_MOUNTAIN, NEW_BACKGROUND))
                    elif style and style[1] == "keep_objects":
                        changes.append((ADD_MOUNTAIN, NEW_VIEW))
                    for request, change in changes:
                        with self.subTest(script=script, style=style, space=space, request=request):
                            asked = self.review(script, *space, *style, "--extra", request)
                            self.assertEqual(verdict(plain, change, request), "fail")
                            self.assertEqual(verdict(asked, change, request), "pass")
                            # asking excuses that change only: the lists are the same, so the rest stays as strict
                            for key in ("rule", "may_change", "fail_unless_asked"):
                                self.assertEqual(plain[key], asked[key], key)

    def test_the_rule_speaks_of_unrequested_changes_only(self) -> None:
        for script in self.every():
            with self.subTest(script=script):
                rule = self.review(script)["rule"]
                for words in ("Fail only a change that nobody asked for", "even where a line of fail_unless_asked covers it",
                              "is about unrequested changes only", "A style or mood word by itself asks for no new object",
                              "any other unrequested change to what image 1 shows fails"):
                    self.assertIn(words, rule)

    def test_asked_holds_every_request_the_instruction_prints(self) -> None:
        more = ("--prompt", "put a red door on the left", "--edit-area", "the back wall", "--keep-text", "OPEN",
                "--extra", MOVE_SOFA)
        for script in self.every():
            for style in REVIEW_STYLE_ARGUMENTS:
                with self.subTest(script=script, style=style):
                    text, job, _, _ = self.prepare(script, *self.edit_arguments(*more, *style))
                    lines, asked = text.splitlines(), job["review"]["asked"]
                    for line in asked:
                        self.assertIn(line, lines)
                    labels = ("Requested style and allowed changes: ", "Also requested: ", "Edit area: ",
                              "Visible text or signage, verbatim: ", "Additional requirements: ")
                    self.assertEqual(sorted(asked), sorted(line for line in lines if line.startswith(labels)))

    def test_a_job_without_a_picture_has_nothing_to_compare(self) -> None:
        for script in self.every():
            with self.subTest(script=script):
                job = self.prepare(script, "--prompt", "a small house")[1]
                self.assertNotIn("review", job)

    def documents(self) -> list[Path]:
        found = [path for pattern in DOCS for path in HERE.glob(pattern)]
        self.assertTrue(found)
        return found

    def test_the_documents_follow_the_job_file_and_hold_no_list_of_their_own(self) -> None:
        for path in self.documents():
            text = path.read_text(encoding="utf-8")
            korean = "판정 기준" in text
            principle = "실패는 **요청하지 않은 변경**에만" if korean else "Fail only changes the user did not ask for"
            with self.subTest(path=path):
                for word in (principle, "`review`", "`rule`", "`asked`", "`may_change`", "`fail_unless_asked`"):
                    self.assertIn(word, text)
                for old in ("결과 판정 `", "Result check `", "자리가 바뀌면 실패", "In every style reject",
                            "원본에 없는 바깥 배경이 생겨도 실패", "and an added outside background"):
                    self.assertNotIn(old, text)

    def test_every_caller_hands_the_reviewer_the_criteria_and_the_request(self) -> None:
        found = 0
        for pattern, start, request in (
                ("skills/renderboss/SKILL.md", "5. **검수**", "사용자 요청 원문"),
                ("claude/plugins/*/skills/renderboss/SKILL.md", "5. **검수**", "사용자 요청 원문"),
                ("skills/architectural-render-guard/SKILL.md", "6. Check `aspect_ratio_pass`", "the user's request verbatim"),
                ("plugins/architectural-render-guard/skills/*/SKILL.md", "6. Check `aspect_ratio_pass`",
                 "the user's request verbatim"),
                ("plugins/sodam-renderboss/skills/*/SKILL.md", "   다른 AI 에게 넘길 때는", "사용자 요청 원문")):
            for path in HERE.glob(pattern):
                lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.startswith(start)]
                with self.subTest(path=path):
                    self.assertEqual(len(lines), 1)
                    for word in ("`review`", request):
                        self.assertIn(word, lines[0])
                found += 1
        self.assertTrue(found)


class PhotoFirstKeepsThings(Base):
    def test_furniture_fixtures_and_the_set_of_objects_are_held(self) -> None:
        for script in self.every():
            for space in (("--space", "interior"), ()):
                with self.subTest(script=script, space=space):
                    text = self.prepare(script, *self.edit_arguments(*space, ASK, "photo_first"))[0]
                    for line in (FURNITURE, NOTHING_NEW, SMALL):
                        self.assertIn(line, text)
                    self.assertIn(UNREQUESTED, text.split("\nAvoid: ")[1].split("\n")[0])
                    self.assertIn("not with new or redesigned objects", text)
                    for old in ("Everything else may change", "detailed shapes", "newly", "layout guide"):
                        self.assertNotIn(old, text)

    def test_street_things_are_named_only_outside(self) -> None:
        for script in self.every():
            with self.subTest(script=script):
                self.assertIn(STREET, self.prepare(script, *self.edit_arguments(ASK, "photo_first"))[0])
                inside = self.prepare(script, *self.edit_arguments("--space", "interior", ASK, "photo_first"))[0]
                self.assertNotIn("Outside,", inside)

    def test_what_the_user_asks_for_comes_first(self) -> None:
        wanted = "add a vase of flowers on the table and change the chair to a bench"
        for script in self.every():
            for space in (("--space", "interior"), ()):
                with self.subTest(script=script, space=space):
                    text = self.prepare(script, "--image", str(self.folder / "primary.png"), "--locked-subject",
                                        "the room of image 1", "--style", wanted, *space, ASK, "photo_first")[0]
                    for line in (FURNITURE, NOTHING_NEW, SMALL):
                        self.assertTrue(line.endswith("unless requested above."))
                        self.assertIn(line, text)
                        self.assertLess(text.index(wanted), text.index(line))
                    avoid = text.split("\nAvoid: ")[1].split("\n")[0]
                    for ban in ("new objects", "changes to the shape or colour of furniture"):
                        self.assertIn("unrequested " + ban, avoid)

    def test_the_question_and_the_help_promise_no_result(self) -> None:
        for script in self.every():
            with self.subTest(script=script):
                asked = self.prepare(script, *self.edit_arguments())[2]
                self.assertIn("furniture and fixtures keep their design and nothing is added", asked)
                self.assertIn("may not follow any of them", asked)
                self.assertNotIn("small things may change", asked)
                done = self.run_script(script, "--help")
                self.assertEqual(done.returncode, 0, done.stderr)
                said = " ".join(done.stdout.split())
                self.assertIn("may not follow", said)
                self.assertIn("furniture and fixtures in the same design and no new objects", said)
                self.assertNotIn("small things may change", said)

    def test_every_skill_says_the_same(self) -> None:
        skills = [path for pattern in ("skills/*/SKILL.md", "claude/plugins/*/skills/*/SKILL.md",
                                       "plugins/*/skills/*/SKILL.md") for path in HERE.glob(pattern)]
        self.assertTrue(skills)
        for path in skills:
            with self.subTest(skill=path):
                lines = path.read_text(encoding="utf-8").splitlines()
                said = [line for line in lines if line.lstrip().startswith("- ") and "(`photo_first`" in line
                        or line.lstrip().startswith("- `photo_first`")]
                self.assertEqual(len(said), 1)
                korean = "물건 그대로" in said[0] or "사진 느낌" in said[0]
                self.assertIn("가구·붙박이·설비" if korean else "furniture, built-ins and fixtures", said[0])
                for old in ("새로 보일", "newly appear", "small things may change"):
                    self.assertNotIn(old, said[0])
                self.assertIn("어길 수" if korean else "may not follow", "\n".join(lines))
                # what may change inside and outside is said per photo style, not as one blanket sentence
                guide = [line for line in lines if "`--space interior`" in line]
                self.assertEqual(len(guide), 1)
                for word in ("`keep_objects`", "`photo_first`", "`real_products`", "`--photo-style`"):
                    self.assertIn(word, guide[0])


class PhotoFirstDirectRequests(Base):
    """What the user asks for by name wins over the standard rules; a mood word alone allows nothing."""

    SPACES = (("--space", "interior"), ())

    def test_every_request_is_printed_above_the_rules_it_wins_over(self) -> None:
        asked = ("Requested style and allowed changes: warm natural photograph", "Also requested: put a red door on the left",
                 "Edit area: the back wall", "Visible text or signage, verbatim: OPEN",
                 "Additional requirements: " + DIRECT)
        more = ("--prompt", "put a red door on the left", "--edit-area", "the back wall", "--keep-text", "OPEN",
                "--extra", DIRECT, ASK, "photo_first")
        for script in self.every():
            for space in self.SPACES:
                with self.subTest(script=script, space=space):
                    lines = self.prepare(script, *self.edit_arguments(*space, *more))[0].splitlines()
                    for line in (*asked, REQUESTS_FIRST):
                        self.assertEqual(lines.count(line), 1, line)
                    said = lines.index(REQUESTS_FIRST)
                    for line in asked:
                        self.assertLess(lines.index(line), said)
                    avoid = next(line for line in lines if line.startswith("Avoid: "))
                    for rule in (FURNITURE, NOTHING_NEW, SMALL, NO_EXTRAS, avoid):
                        self.assertLess(said, lines.index(rule))

    def test_without_a_named_change_nothing_is_allowed(self) -> None:
        for script in self.every():
            for space in self.SPACES:
                with self.subTest(script=script, space=space):
                    text = self.prepare(script, *self.edit_arguments(*space, ASK, "photo_first"))[0]
                    self.assertIn(REQUESTS_FIRST, text)
                    for added in ("Also requested:", "Additional requirements:", "Edit area:", "two people"):
                        self.assertNotIn(added, text)
                    for rule in (FURNITURE, NOTHING_NEW, SMALL, NO_EXTRAS):
                        self.assertIn(rule, text.splitlines())

    def test_a_prompt_alone_or_repeated_is_said_once_and_the_users_avoid_stays(self) -> None:
        for script in self.every():
            with self.subTest(script=script):
                image = ("--image", str(self.folder / "primary.png"), "--locked-subject", "the room of image 1")
                alone = self.prepare(script, *image, "--prompt", DIRECT, ASK, "photo_first")[0]
                self.assertIn("Requested style and allowed changes: " + DIRECT, alone)
                self.assertNotIn("Also requested:", alone)
                both = self.prepare(script, *image, "--prompt", DIRECT, "--style", DIRECT, "--avoid", "neon signs",
                                    ASK, "photo_first")[0]
                self.assertNotIn("Also requested:", both)
                self.assertEqual([line for line in both.splitlines() if line.startswith("Avoid: ")], ["Avoid: neon signs"])

    def test_the_camera_line_gives_no_reason_to_recompose(self) -> None:
        for script in self.every():
            for space in self.SPACES:
                with self.subTest(script=script, space=space):
                    text = self.prepare(script, *self.edit_arguments(*space, ASK, "photo_first"))[0]
                    self.assertIn(CAMERA, text.splitlines())
                    for old in ("24-35 mm", "straight verticals"):
                        self.assertNotIn(old, text)

    def test_keep_objects_prints_the_same_requests_as_before(self) -> None:
        for script in self.every():
            for name, space in (("interior", ("--space", "interior")), ("exterior", ())):
                with self.subTest(script=script, space=space):
                    text = self.prepare(script, *self.edit_arguments(
                        *space, "--prompt", "put a red door on the left", "--extra", DIRECT, ASK, "keep_objects"))[0]
                    self.assertEqual(text, KEEP_V0160[name].replace(
                        "\nAvoid: ", f"\nAdditional requirements: {DIRECT}\nAvoid: "))


class Choosing(Base):
    def test_not_chosen_is_said_and_nothing_is_recorded(self) -> None:
        for script in self.every():
            with self.subTest(script=script):
                text, job, errors, _ = self.prepare(script, *self.edit_arguments())
                self.assertNotIn("Photo style:", text)
                self.assertNotIn("photo_style", job)
                self.assertIn("warning: no --photo-style", errors)
                self.assertIn("ask the user", errors)
                for style in STYLES:
                    self.assertIn(style, errors)

    def test_chosen_is_not_asked_again(self) -> None:
        for script in self.every():
            with self.subTest(script=script):
                errors = self.prepare(script, *self.edit_arguments(ASK, "photo_first"))[2]
                self.assertNotIn("--photo-style", errors)

    def test_a_new_picture_from_words_has_no_style(self) -> None:
        words = ["--prompt", "a quiet room with a wooden table"]
        for script in self.every():
            with self.subTest(script=script):
                errors = self.prepare(script, *words)[2]
                self.assertNotIn("--photo-style", errors)
                out = self.folder / "refused"
                done = self.run_script(script, "--prepare", *words, ASK, "keep_objects", "--out-dir", str(out))
                self.assertEqual(done.returncode, 2)
                self.assertIn("--photo-style needs --image", done.stderr)
                self.assertFalse(out.exists())

    def test_an_unknown_style_and_a_wrong_mode_are_refused(self) -> None:
        for script in self.every():
            with self.subTest(script=script):
                done = self.run_script(script, "--prepare", *self.edit_arguments(ASK, "both"))
                self.assertEqual(done.returncode, 2)
                mode = "--finalize" if script.name == "render_guard.py" else "--verify"
                done = self.run_script(script, mode, ASK, "keep_objects", "--job", "x_job.json", "--output", "x.png")
                self.assertEqual(done.returncode, 2)
                self.assertIn("--photo-style is only for --prepare", done.stderr)


class Records(Base):
    def finalize(self, script: Path, job_path: Path) -> subprocess.CompletedProcess:
        return self.run_script(script, "--finalize", "--job", str(job_path), "--output",
                               str(self.folder / "primary.png"), "--no-preview")

    def test_the_manifest_keeps_the_choice(self) -> None:
        for directory in SCRIPT_DIRS:
            script = directory / "render_guard.py"
            for style in STYLES:
                with self.subTest(script=script, style=style):
                    job_path = self.prepare(script, *self.edit_arguments(ASK, style))[3]
                    done = self.finalize(script, job_path)
                    self.assertEqual(done.returncode, 0, done.stderr)
                    self.assertEqual(json.loads(done.stdout)["photo_style"], style)

    def test_a_job_without_the_field_still_finalizes_and_gets_none(self) -> None:
        for directory in SCRIPT_DIRS:
            script = directory / "render_guard.py"
            with self.subTest(script=script):
                job, job_path = self.prepare(script, *self.edit_arguments())[1::2]
                for key in ("photo_style", "job_dir"):  # as an earlier version wrote it
                    job.pop(key, None)
                job_path.write_text(json.dumps(job), encoding="utf-8")
                done = self.finalize(script, job_path)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertNotIn("photo_style", json.loads(done.stdout))

    def test_a_job_with_another_value_is_refused(self) -> None:
        for directory in SCRIPT_DIRS:
            script = directory / "render_guard.py"
            for value in ("both", "", 1, ["keep_objects"]):
                with self.subTest(script=script, value=value):
                    job, job_path = self.prepare(script, *self.edit_arguments())[1::2]
                    job["photo_style"] = value
                    job_path.write_text(json.dumps(job), encoding="utf-8")
                    done = self.finalize(script, job_path)
                    self.assertEqual(done.returncode, 2)
                    self.assertIn("invalid photo style", done.stderr)


# Runs a script as `python script.py ...` would, on a Python where Pillow cannot be imported.
HIDE_PILLOW = ("import os, runpy, sys; sys.modules['PIL'] = None; sys.argv = sys.argv[1:]; "
               "sys.path.insert(0, os.path.dirname(sys.argv[0])); runpy.run_path(sys.argv[0], run_name='__main__')")


class WithoutPillow(Base):
    """Pillow is hidden, so this runs on every machine. Nothing is installed: --init is only given with --no-install."""

    def run_without_pillow(self, script: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", HIDE_PILLOW, str(script), *args],
                              capture_output=True, text=True, encoding="utf-8", check=False, cwd=self.folder)

    def test_the_guard_stops_with_one_message_however_it_is_started(self) -> None:
        starts = (("--init", "--no-install"), ("--prepare", "--photo-style", "keep_objects"),
                  ("--finalize",))
        for directory in SCRIPT_DIRS:
            for args in starts:
                with self.subTest(script=directory / "render_guard.py", args=args):
                    done = self.run_without_pillow(directory / "render_guard.py", *args)
                    self.assertEqual((done.returncode, done.stderr.strip()), (
                        1, "Pillow is missing. Run --init to install it, or install requirements.txt."))

    def test_help_ends_without_a_traceback(self) -> None:  # the agy guard answers --help itself, without Pillow
        # builtin_guard.py is the library of the guard and comfy_connector.py needs it: neither has a message of its own.
        for directory in SCRIPT_DIRS:
            for script in sorted(directory.glob("*.py")):
                if script.name not in ("builtin_guard.py", "comfy_connector.py"):
                    with self.subTest(script=script):
                        done = self.run_without_pillow(script, "--help")
                        self.assertNotIn("Traceback", done.stderr)


if __name__ == "__main__":
    unittest.main()
