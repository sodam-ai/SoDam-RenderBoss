"""MASK-BLEND-1228: the local merge of a masked edit keeps every fully protected pixel as it was and reduces the seam
that a slightly different overall colour in the generated picture left around the edited area."""

from __future__ import annotations

import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageOps

_ISOLATE = Path(__file__).resolve().parents[2] / "tests" / "edition_isolation.py"
exec(compile(_ISOLATE.read_bytes(), str(_ISOLATE), "exec"))  # noqa: S102 (our own file)

SCRIPT = Path(__file__).resolve().parents[1] / "plugins" / "sodam-renderboss" / "scripts" / "render_guard.py"
SIZE = (640, 360)
BASE = (100, 120, 140)
OFFSET = (-3, -6, -9)  # what the generator did to the colours of the whole picture
RED = (200, 30, 30)


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), *args],
                          capture_output=True, text=True, encoding="utf-8", check=False)


def flat(colour=BASE, size=SIZE) -> Image.Image:
    return Image.new("RGB", size, colour)


def noise(seed: int, low: int = 0, high: int = 256) -> Image.Image:
    source = random.Random(seed)
    return Image.frombytes("RGB", SIZE, bytes(source.randrange(low, high) for _ in range(SIZE[0] * SIZE[1] * 3)))


def shifted(image: Image.Image, offset=OFFSET) -> Image.Image:
    return Image.merge("RGB", [band.point(lambda value, step=step: value + step)
                               for band, step in zip(image.split(), offset)])


def mask_alpha(*boxes, fill: int = 0, size=SIZE) -> Image.Image:
    """255 is protected; `boxes` (inclusive corners) are painted with `fill` (0 = editable)."""
    alpha = Image.new("L", size, 255)
    draw = ImageDraw.Draw(alpha)
    for box in boxes:
        draw.rectangle(box, fill=fill)
    return alpha


class MaskBlendTests(unittest.TestCase):
    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.root = Path(self._folder.name)
        self.count = 0

    def merge(self, original: Image.Image, generated: Image.Image, alpha: Image.Image):
        """--prepare and --finalize with a mask; returns (result, manifest, stderr of --finalize)."""
        self.count += 1
        prefix = f"m{self.count}"
        source, drawn, mask = (self.root / f"{prefix}_{name}.png" for name in ("source", "drawn", "mask"))
        original.save(source)
        generated.save(drawn)
        layer = Image.new("RGBA", original.size, (0, 0, 0, 255))
        layer.putalpha(alpha)
        layer.save(mask)
        out = self.root / "out"
        done = run("--prepare", "--image", str(source), "--mask", str(mask), "--locked-subject", "Three floors",
                   "--style", "daylight", "--no-preview", "--out-dir", str(out), "--prefix", prefix)
        self.assertEqual(done.returncode, 0, done.stderr)
        done = run("--finalize", "--job", str(out / f"{prefix}_attempt1_job.json"), "--output", str(drawn), "--no-preview")
        self.assertEqual(done.returncode, 0, done.stderr)
        manifest = json.loads((out / f"{prefix}_attempt1_manifest.json").read_text(encoding="utf-8"))
        with Image.open(manifest["outputs"]["gpt"]) as file:
            result = file.convert("RGB")
        return result, manifest, done.stderr

    def assertProtectedUnchanged(self, result, original, alpha) -> None:
        protected = alpha.point(lambda value: 255 if value == 255 else 0)
        nothing = Image.new("L", original.size)
        for band, difference in zip("RGB", ImageChops.difference(result, original).split()):
            self.assertIsNone(Image.composite(difference, nothing, protected).getbbox(),
                              f"a protected pixel changed in channel {band}")

    def assertClose(self, pixel, wanted, within: int, where="") -> None:
        self.assertLessEqual(max(abs(a - b) for a, b in zip(pixel, wanted)), within, f"{where} {pixel} != {wanted}")

    def assertSamePicture(self, first, second) -> None:
        self.assertIsNone(ImageChops.difference(first, second).getbbox())

    def test_fully_protected_pixels_stay_byte_for_byte(self) -> None:
        original = noise(1, 60, 190)
        generated = shifted(original, (7, -5, 4))
        cases = {
            "center": mask_alpha((250, 130, 390, 230)),
            "left edge": mask_alpha((0, 100, 80, 200)),
            "right edge": mask_alpha((560, 100, 639, 200)),
            "top edge": mask_alpha((200, 0, 300, 60)),
            "bottom edge": mask_alpha((200, 300, 300, 359)),
            "corner": mask_alpha((0, 0, 90, 70)),
            "one pixel": mask_alpha((320, 180, 320, 180)),
            "half transparent": mask_alpha((250, 130, 390, 230), fill=128),
        }
        for name, alpha in cases.items():
            with self.subTest(mask=name):
                result, manifest, _ = self.merge(original, generated, alpha)
                self.assertProtectedUnchanged(result, original, alpha)
                self.assertEqual(manifest["mask_blend"]["color_match"], "applied")

    def test_fully_editable_and_fully_protected_masks(self) -> None:
        original, generated = noise(2, 60, 190), noise(3, 60, 190)
        for fill, wanted in ((0, generated), (255, original)):
            with self.subTest(alpha=fill):
                result, manifest, stderr = self.merge(original, generated, Image.new("L", SIZE, fill))
                self.assertSamePicture(result, wanted)
                self.assertEqual(manifest["mask_blend"],
                                 {"color_match": "skipped", "usable_share": None, "max_correction": 0, "inward_px": 0})
                self.assertNotIn("Warning", stderr)

    def test_an_overall_colour_offset_leaves_no_step(self) -> None:
        original, alpha = flat(), mask_alpha((200, 100, 439, 259))
        result, manifest, stderr = self.merge(original, shifted(original), alpha)
        self.assertProtectedUnchanged(result, original, alpha)
        for band, (low, high), wanted in zip("RGB", result.getextrema(), BASE):
            self.assertTrue(wanted - 1 <= low and high <= wanted + 1, f"{band}: {low}..{high}, original {wanted}")
        blend = manifest["mask_blend"]
        self.assertEqual((blend["color_match"], blend["usable_share"], blend["max_correction"]), ("applied", 1.0, 9))
        self.assertNotIn("Warning", stderr)

    def test_different_offsets_on_two_sides_are_each_matched(self) -> None:
        original, alpha = flat(), mask_alpha((200, 100, 439, 259))
        generated = shifted(original, (-6, -6, -6))
        generated.paste(shifted(original, (10, 10, 10)).crop((0, 0, 320, 360)), (0, 0))
        result, _, _ = self.merge(original, generated, alpha)
        self.assertProtectedUnchanged(result, original, alpha)
        for x in (200, 439):
            for y in (130, 180, 230):
                self.assertClose(result.getpixel((x, y)), BASE, 2, f"boundary ({x}, {y})")

    def test_a_thin_part_joined_to_a_wide_area_is_not_mixed(self) -> None:
        size = (100, 100)  # the inward ramp is 2 px here, so parts up to 4 px thick have no inside
        original = flat((100, 100, 100), size)
        for name, line in (("1 px", (31, 20, 40, 20)), ("4 px", (31, 19, 40, 22))):
            with self.subTest(line=name):
                alpha = mask_alpha((10, 10, 30, 30), line, size=size)
                generated = original.copy()
                generated.paste((220, 220, 220), mask=ImageOps.invert(alpha))
                result, manifest, _ = self.merge(original, generated, alpha)
                self.assertProtectedUnchanged(result, original, alpha)
                self.assertEqual(manifest["mask_blend"]["inward_px"], 2)
                self.assertEqual(result.crop((line[0], line[1], line[2] + 1, line[3] + 1)).getextrema(),
                                 ((220, 220),) * 3)
                self.assertEqual(result.getpixel((10, 20)), (140, 140, 140), "the wide part is still mixed")

    def test_a_share_just_below_half_is_not_reported_as_half(self) -> None:
        original, alpha = flat(), mask_alpha((200, 100, 279, 139))  # 3456 protected pixels within 12 px
        ring = [(x, y) for y in range(88, 152) for x in range(188, 292) if alpha.getpixel((x, y)) == 255]
        self.assertEqual(len(ring), 3456)
        generated = original.copy()
        for point in ring[:1729]:  # 1727 samples stay usable: 49.97%
            generated.putpixel(point, RED)
        _, manifest, stderr = self.merge(original, generated, alpha)
        blend = manifest["mask_blend"]
        self.assertEqual((blend["color_match"], blend["usable_share"]), ("skipped", 0.499))
        self.assertIn("only 49% of the pixels", stderr)

    def test_a_new_object_inside_the_mask_stays(self) -> None:
        original, alpha = flat(), mask_alpha((200, 100, 439, 259))
        generated = shifted(original)
        ImageDraw.Draw(generated).rectangle((290, 150, 350, 210), fill=RED)
        result, _, _ = self.merge(original, generated, alpha)
        self.assertClose(result.getpixel((320, 180)), RED, 10, "object")

    def test_a_very_different_colour_is_not_matched_and_is_reported(self) -> None:
        original, alpha = flat(), mask_alpha((200, 100, 439, 259))
        result, manifest, stderr = self.merge(original, flat((220, 40, 40)), alpha)
        self.assertProtectedUnchanged(result, original, alpha)
        self.assertEqual(result.getpixel((320, 180)), (220, 40, 40))
        edge = result.getpixel((200, 180))
        self.assertTrue(BASE[0] < edge[0] < 220, f"the outermost pixels are mixed with the original: {edge}")
        blend = manifest["mask_blend"]
        self.assertEqual((blend["color_match"], blend["usable_share"], blend["max_correction"]), ("skipped", 0.0, 0))
        self.assertIn("Warning: colour matching skipped", stderr)

    def test_a_line_that_is_in_only_one_picture_does_not_tint_the_edit(self) -> None:
        original, alpha = flat(), mask_alpha((200, 100, 439, 259))
        generated = shifted(original)
        ImageDraw.Draw(original).line((193, 60, 193, 300), fill=(0, 0, 0), width=3)
        ImageDraw.Draw(generated).line((446, 60, 446, 300), fill=(0, 0, 0), width=3)
        result, _, _ = self.merge(original, generated, alpha)
        self.assertProtectedUnchanged(result, original, alpha)
        for point in ((200, 180), (320, 180), (439, 180)):
            self.assertClose(result.getpixel(point), BASE, 1, f"at {point}")

    def test_a_very_small_editable_area_is_not_faded_away(self) -> None:
        original, alpha = flat(), mask_alpha((319, 179, 321, 181))
        generated = flat()
        ImageDraw.Draw(generated).rectangle((319, 179, 321, 181), fill=RED)
        result, _, _ = self.merge(original, generated, alpha)
        self.assertEqual([result.getpixel((x, 180)) for x in (319, 320, 321)], [RED] * 3)

    def test_an_editable_area_on_the_picture_border_does_not_fade_there(self) -> None:
        original, alpha = flat(), mask_alpha((0, 100, 59, 259))
        generated = shifted(original)
        ImageDraw.Draw(generated).rectangle((0, 100, 59, 259), fill=RED)
        result, _, _ = self.merge(original, generated, alpha)
        self.assertProtectedUnchanged(result, original, alpha)
        for x in (0, 1, 30):
            self.assertClose(result.getpixel((x, 180)), (203, 36, 39), 1, f"x={x}")

    def test_a_generated_picture_of_another_size_is_matched_too(self) -> None:
        original, alpha = flat(), mask_alpha((200, 100, 439, 259))
        result, _, _ = self.merge(original, shifted(flat(size=(960, 540))), alpha)
        self.assertProtectedUnchanged(result, original, alpha)
        for point in ((200, 180), (320, 100), (439, 259)):
            self.assertClose(result.getpixel(point), BASE, 1, f"at {point}")


if __name__ == "__main__":
    unittest.main()
