"""STYLE-PICK-1227, RB-PROPS: --photo-style keep_objects|photo_first|real_products on --prepare (the same file in tests/, codex/tests/, agy/tests/).

There is no default. Leaving it out keeps the old instruction (test_space.py holds those bytes), records nothing and
says on stderr that the user was not asked yet. Job files of earlier versions have no "photo_style" and still finalize.
Only small flat pictures drawn here are used. No picture is generated, so what is held here is the instruction text and
the written review rules, not what a generator or a reviewing AI does with them.
"""

from __future__ import annotations

import hashlib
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
# skills that make no picture with an AI (video work and thumbnail layout): held by test_video_motion.SkillTests
# and test_thumb_make.SkillTests, test_intent_page.SkillTests
NO_PICTURE_SKILLS = ("renderboss-video", "renderboss-motion", "renderboss-thumbnail", "renderboss-intent")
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
REAL_ALWAYS = ("Even where a request above says otherwise: draw nothing with a cut-out or pasted-on look, and keep the "
               "number of windows, floors and buildings of image 1 (a background that a request asks for is not counted).")
REAL_LINES = (REAL_HEAD, REAL_STAYS, REAL_COUNT, REAL_SHAPE, REAL_NOT_PASTED, REAL_ALWAYS)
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
                                       "plugins/*/skills/*/SKILL.md") for path in HERE.glob(pattern)
                  if path.parent.name not in NO_PICTURE_SKILLS]  # no pictures are made there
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


# RB-PROPS: a result is reviewed by an AI that reads these documents. For the old styles, and for a job with none, what
# they say is what v0.16.3 (main 7353164) said; real_products has an item of its own, read for its jobs only.
# A document may keep that item in a file under references/ (the Antigravity skill has a size limit), and the root
# review step hands the reviewer one more path, for real_products only.
# 2027-01-01 RB-PHYS: every job's review also makes the support, overlap, facing and shadow checks and is handed the
# instruction file for every style, so three of the hashes are new. Taking those additions out gives the 7353164
# hashes back: nothing else of these parts changed.
# (documents, first line of the review part, start of the line after it, sha256 of that part, has the item)
REVIEWS = (
    (("agents/renderboss-reviewer.md", "claude/plugins/*/agents/renderboss-reviewer.md"), None, None,
     "b2bdb43ab41bc7f80ee66e891ed9f40cd9df89690242f2a9322ffa76025b32dd", True),
    (("skills/renderboss/SKILL.md", "claude/plugins/*/skills/renderboss/SKILL.md"), "5. **검수**", None,
     "898422fc6d0cfc867a018495d012fed2866ea849957da5fade0d412eb1cccd80", False),
    (("skills/architectural-render-guard/SKILL.md", "plugins/architectural-render-guard/skills/*/SKILL.md"),
     "6. Check `aspect_ratio_pass`", "## ", "260e6af2bd155c2a4d472c8e96f7ebb1755ab5e6fed7c889b02448d005710354", True),
    (("plugins/sodam-renderboss/skills/*/SKILL.md",), "8. **검수", "## ",
     "68c8a217670cad07f58cdd407fdd7310f09552066123b5e68d0eec833dcd95df", True),
)
ITEM = ("`real_products` 전용", "Only for `real_products`")
ITEM_FILE = "references/real-products-review.md"
HAND_OVER = "·`prompt_file` 경로"


def split_item(lines: list[str]) -> tuple[list[str], list[str]]:
    """The lines without the real_products item, and the item."""
    rest, item, depth = [], [], None
    for line in lines:
        indent = len(line) - len(line.lstrip(" "))
        if depth is not None and line.strip() and indent > depth:
            item.append(line.strip())
            continue
        depth = None
        if any(mark in line for mark in ITEM):
            depth, item = indent, [*item, line.strip()]
        else:
            rest.append(line.replace(HAND_OVER, ""))
    return rest, item


class ReviewRules(Base):
    def documents(self) -> list[tuple[Path, list[str], list[str], str, bool]]:
        """For each review document: its review part without the real_products item, the item, and what to expect."""
        found = []
        for patterns, start, stop, was, has_item in REVIEWS:
            for path in [path for pattern in patterns for path in HERE.glob(pattern)
                         if path.parent.name not in NO_PICTURE_SKILLS]:  # no picture is reviewed there
                lines = path.read_text(encoding="utf-8").splitlines()
                if start:
                    first = next(i for i, line in enumerate(lines) if line.startswith(start))
                    last = first + 1
                    if stop:
                        last = next(i for i in range(last, len(lines)) if lines[i].startswith(stop))
                    lines = lines[first:last]
                rest, item = split_item(lines)
                if len(item) == 1 and ITEM_FILE in item[0]:
                    self.assertIn("확인 못 함", item[0])  # a file that cannot be read passes nothing
                    item = split_item((path.parent / ITEM_FILE).read_text(encoding="utf-8").splitlines())[1]
                found.append((path, rest, item, was, has_item))
        self.assertTrue(found)
        return found

    def items(self) -> list[tuple[Path, list[str], bool]]:
        return [(path, item, "전용" in item[0]) for path, _, item, _, has_item in self.documents() if has_item]

    def test_the_review_of_the_other_styles_is_that_of_main(self) -> None:
        for path, rest, item, was, has_item in self.documents():
            with self.subTest(path=path):
                self.assertEqual(hashlib.sha256("\n".join(rest).encode("utf-8")).hexdigest(), was)
                self.assertEqual(len(item), 6 if has_item else 0)

    def test_the_item_is_read_for_real_products_only(self) -> None:
        for path, item, korean in self.items():
            with self.subTest(path=path):
                for word in (("`photo_style`", "일 때만", "다른 방식과 미선택에는 쓰지 않습니다") if korean
                             else ("`photo_style`", "only when", "never for another style or none")):
                    self.assertIn(word, item[0])
        for script in self.every():
            with self.subTest(script=script):  # the job file carries no review rules of its own
                self.assertNotIn("review", self.prepare(script, *self.edit_arguments())[1])

    def test_what_is_allowed_and_what_is_held_do_not_overlap(self) -> None:
        for path, item, korean in self.items():
            allow, held, priority = item[2:5]
            if korean:
                may = ("윤곽", "구조", "부품", "재질", "빛", "사용 흔적", "창밖 풍경", "하늘", "유리 반사")
                must_not = ("크기", "개수", "종류", "방향", "바탕색", "건물", "카메라", "로고", "배경", "나무 반사")
                within, first = "같은 자리와 높이 안에서", "고정 줄이 허용 줄보다 먼저"
                asked = "직접 말한 위치 이동·배경 추가는 그 대상에 한해 통과"
            else:
                may = ("outline", "construction", "parts", "material", "light", "traces of use", "window view", "sky",
                       "glass reflections")
                must_not = ("size", "count", "kind", "facing direction", "base colour", "building", "camera", "logos",
                            "background", "tree reflections")
                within, first = "within the same footprint and height", "the held line wins over the allow line"
                asked = "a move or an added background that the user named in the request passes"
            with self.subTest(path=path):
                said = (lambda word: word) if korean else (lambda word: rf"\b{word}\b")  # "sky" is not "skyline"
                for word in may:
                    self.assertRegex(allow, said(word))
                    self.assertNotRegex(held, said(word))
                for word in must_not:
                    self.assertRegex(held, said(word))
                    self.assertNotRegex(allow, said(word))
                self.assertIn(within, allow)
                self.assertIn(first, priority)
                self.assertIn(asked, priority)

    def test_these_fail_whatever_was_asked(self) -> None:
        for path, item, korean in self.items():
            with self.subTest(path=path):
                for word in (("요청과 상관없이 실패(예외 없음)", "오려 붙인 자국", "마스크 경계", "용도 밖 복사", "요청한 변경의 미반영")
                             if korean else ("regardless of any request, no exception", "cut-out or pasted-on",
                                             "mask seams", "outside its role", "a requested change that is missing")):
                    self.assertIn(word, item[-1])

    def test_the_review_reads_the_request_from_the_instruction_file(self) -> None:
        for path, item, korean in self.items():
            with self.subTest(path=path):
                for word in ("`prompt_file`", "`Requested style and allowed changes`", "`Additional requirements`",
                             "확인 못 함" if korean else '"not checked"'):
                    self.assertIn(word, item[1])
        for path, *_ in self.documents():
            if path.name == "SKILL.md" and path.parent.name == "renderboss" and "5. **검수**" in path.read_text(
                    encoding="utf-8"):
                with self.subTest(path=path):
                    self.assertIn("manifest 경로" + HAND_OVER, path.read_text(encoding="utf-8"))
        for directory in SCRIPT_DIRS:
            with self.subTest(directory=directory):  # the path the documents name is in the manifest
                script = directory / "render_guard.py"
                job_path = self.prepare(script, *self.edit_arguments("--extra", DIRECT, ASK, "real_products"))[3]
                done = self.run_script(script, "--finalize", "--job", str(job_path), "--output",
                                       str(self.folder / "primary.png"), "--no-preview")
                self.assertEqual(done.returncode, 0, done.stderr)
                said = Path(json.loads(done.stdout)["prompt_file"]).read_text(encoding="utf-8").splitlines()
                self.assertIn("Additional requirements: " + DIRECT, said)
                self.assertTrue(any(line.startswith("Requested style and allowed changes: ") for line in said))

    def test_a_named_move_or_background_passes_and_is_read_first(self) -> None:
        for path, item, korean in self.items():
            with self.subTest(path=path):
                for word in (("그 대상에 한해 통과, 말하지 않은 이동·배경은 실패", "기존 점검의 고정 줄과 위의 고정 줄보다 먼저")
                             if korean else ("passes, for that thing only", "a move or background not named fails",
                                             "read before the held items of the existing list and of the line above")):
                    self.assertIn(word, item[4])

    def test_no_request_lifts_the_paste_ban_or_the_counts(self) -> None:
        for script in self.every():
            for space in (("--space", "interior"), ()):
                with self.subTest(script=script, space=space):
                    asked = ("--extra", "paste a catalogue photo of a chair and add a window", *space)
                    lines = self.prepare(script, *self.edit_arguments(*asked, ASK, "real_products"))[0].splitlines()
                    self.assertEqual(lines.count(REAL_ALWAYS), 1)
                    self.assertLess(lines.index(REQUESTS_FIRST), lines.index(REAL_ALWAYS))
                    for other in ((ASK, "keep_objects"), (ASK, "photo_first"), ()):
                        self.assertNotIn(REAL_ALWAYS, self.prepare(script, *self.edit_arguments(*asked, *other))[0])
        for path, item, korean in self.items():
            with self.subTest(path=path):
                for word in (("원본의 창·층·건물 개수가 바뀜", "오려 붙인 자국") if korean else
                             ("a changed number of windows, floors or buildings of image 1", "cut-out or pasted-on")):
                    self.assertIn(word, item[-1])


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
                                       "plugins/*/skills/*/SKILL.md") for path in HERE.glob(pattern)
                  if path.parent.name not in NO_PICTURE_SKILLS]  # no pictures are made there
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


class RealProductsLimits(Base):
    """A request that real_products can never pass is told before generating, and the --avoid text reaches the review."""

    ALWAYS_HELD = ("keep the number of windows, floors and buildings of image 1", "cut-out or pasted-on look")
    AVOID = "red chairs, ceiling lamps"
    documents, items = ReviewRules.documents, ReviewRules.items

    def rules(self, job: dict) -> str:
        limits = job.get("request_limits", [])
        for limit in limits:
            self.assertEqual(sorted(limit), ["instead", "rule"])
            self.assertTrue(limit["rule"].strip() and limit["instead"].strip())
        return "\n".join(limit["rule"] for limit in limits)

    def test_the_job_lists_what_no_request_lifts_with_what_to_use_instead(self) -> None:
        for script in self.every():
            with self.subTest(script=script):
                _, job, _, _ = self.prepare(script, *self.edit_arguments(ASK, "real_products"))
                said = self.rules(job)
                for word in self.ALWAYS_HELD:
                    self.assertIn(word, said)
                self.assertEqual(len(job["request_limits"]), 2)
                self.assertIn("photo_first", job["request_limits"][0]["instead"])
                self.assertNotIn("user_avoid", job)
                for other in ((ASK, "keep_objects"), (ASK, "photo_first"), ()):
                    _, job, _, _ = self.prepare(script, *self.edit_arguments("--avoid", self.AVOID, *other))
                    self.assertNotIn("request_limits", job)
                    self.assertNotIn("user_avoid", job)

    def test_a_reference_a_mask_and_the_avoid_text_add_their_own_limit(self) -> None:
        picture = self.folder / "primary.png"
        Image.new("RGB", (1024, 768), (90, 90, 90)).save(self.folder / "reference.png")
        Image.new("RGBA", (1024, 768), (0, 0, 0, 0)).save(self.folder / "mask.png")
        for script in self.every():
            with self.subTest(script=script):
                _, job, _, _ = self.prepare(
                    script, "--image", str(picture), str(self.folder / "reference.png"), "--mask",
                    str(self.folder / "mask.png"), "--locked-subject", "the room of image 1", "--style",
                    "warm natural photograph", "--avoid", self.AVOID, ASK, "real_products")
                said = self.rules(job)
                for word in (*self.ALWAYS_HELD, "from a reference picture", "outside the editable area of the mask",
                             self.AVOID):
                    self.assertIn(word, said)
                self.assertEqual(len(job["request_limits"]), 5)

    def test_the_avoid_text_reaches_the_instruction_and_the_review(self) -> None:
        for directory in SCRIPT_DIRS:
            with self.subTest(directory=directory):
                script = directory / "render_guard.py"
                text, job, _, job_path = self.prepare(
                    script, *self.edit_arguments("--avoid", self.AVOID, ASK, "real_products"))
                self.assertIn("Avoid: " + self.AVOID, text.splitlines())
                self.assertEqual(job.get("user_avoid"), self.AVOID)
                done = self.run_script(script, "--finalize", "--job", str(job_path), "--output",
                                       str(self.folder / "primary.png"), "--no-preview")
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(json.loads(done.stdout).get("user_avoid"), self.AVOID)
        for path, item, korean in self.items():
            with self.subTest(path=path):
                self.assertIn("`user_avoid`", item[1])
                self.assertIn("`user_avoid`", item[-1])

    def test_a_review_fail_from_the_request_is_not_generated_again(self) -> None:
        for path, item, korean in self.items():
            with self.subTest(path=path):
                for word in ("`request_limits`", "`instead`",
                             *(("이 방식에서는 안 됨",) if korean else
                               ("do not go on to step 7", "never generate again with the same conditions"))):
                    self.assertIn(word, item[-1])

    def test_every_procedure_compares_before_generating(self) -> None:
        skills = [path for pattern in ("skills/*/SKILL.md", "claude/plugins/*/skills/*/SKILL.md",
                                       "plugins/*/skills/*/SKILL.md") for path in HERE.glob(pattern)
                  if path.parent.name not in NO_PICTURE_SKILLS]  # no pictures are made there
        self.assertTrue(skills)
        for path in skills:
            with self.subTest(skill=path):
                text = path.read_text(encoding="utf-8")
                korean = "실제 제품처럼" in text
                steps = text[text.index("## 절차" if korean else "## Workflow"):].splitlines()
                said = [index for index, line in enumerate(steps) if "`request_limits`" in line]
                self.assertTrue(said)
                check = steps[said[0]]
                for word in (("생성하지", "이 방식에서는 안 됩니다", "`instead`", "재생성 금지") if korean else
                             ("do not call `image_gen`", "cannot be done in this style", "`instead`", "stop")):
                    self.assertIn(word, check)
                if korean:  # one step, above the step that generates
                    self.assertEqual(len(said), 1)
                    self.assertLess(said[0], next(index for index, line in enumerate(steps)
                                                  if line.startswith(("3. **생성**", "4. **생성**"))))
                else:  # the same step generates: the comparison is written before the call
                    self.assertTrue(check.startswith("4. "))
                    self.assertLess(check.index("`request_limits`"), check.index("call built-in `image_gen`"))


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
