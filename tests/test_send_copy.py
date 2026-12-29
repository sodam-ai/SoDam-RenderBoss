"""Pictures that may be sent to another AI carry no hidden information (the same file runs in all three editions).

Every picture here is drawn by the test. The folder path planted in it is made up, and nothing is sent.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

from PIL import Image, ImageCms, PngImagePlugin

HERE = Path(__file__).resolve().parents[1]
SCRIPT_DIR = HERE / "scripts" if (HERE / "scripts" / "render_guard.py").is_file() else \
    HERE / "plugins" / "sodam-renderboss" / "scripts"
FAKE = "Z:\\RB-FAKE\\holder\\secret-folder\\draft.skp"
PROFILE = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
SIZE = (96, 64)


def load():
    spec = importlib.util.spec_from_file_location("send_copy_under_test", SCRIPT_DIR / "send_copy.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def drawing(mode: str = "RGB", size: tuple[int, int] = SIZE) -> Image.Image:
    image = Image.new("RGB", size)
    image.putdata([((x * 7) % 256, (y * 5) % 256, (x + y) % 256) for y in range(size[1]) for x in range(size[0])])
    return image.convert(mode)


def exif(orientation: int | None = None) -> bytes:
    tags = Image.Exif()
    tags[0x010E] = FAKE
    tags[0x9C9B] = FAKE.encode("utf-16le")
    if orientation:
        tags[0x0112] = orientation
    return tags.tobytes()


XMP = f'<x:xmpmeta xmlns:x="adobe:ns:meta/"><p>{FAKE}</p></x:xmpmeta>'.encode()


def png_chunk(kind: bytes, body: bytes) -> bytes:
    return len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big")


def saved(image: Image.Image, fmt: str, **options: object) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, fmt, **options)
    return buffer.getvalue()


def png(mode: str = "RGB", orientation: int | None = None) -> bytes:
    info = PngImagePlugin.PngInfo()
    info.add_text("Source", FAKE)
    info.add_text("Comment", FAKE, zip=True)
    info.add_itxt("XML:com.adobe.xmp", XMP.decode())
    data = saved(drawing(mode), "PNG", pnginfo=info, exif=exif(orientation), icc_profile=PROFILE)
    return data + FAKE.encode()  # and something after the end


def jpeg(orientation: int | None = None, **options: object) -> bytes:
    data = saved(drawing(), "JPEG", quality=90, exif=exif(orientation), icc_profile=PROFILE,
                 comment=FAKE.encode(), xmp=XMP, **options)
    extra = b"".join(b"\xff" + bytes((marker,)) + (len(body) + 2).to_bytes(2, "big") + body for marker, body in (
        (0xED, b"Photoshop 3.0\0" + FAKE.encode()), (0xE2, b"MPF\0" + FAKE.encode()), (0xEB, FAKE.encode())))
    return data[:2] + extra + data[2:] + FAKE.encode()


def webp(mode: str = "RGB", orientation: int | None = None, **options: object) -> bytes:
    return saved(drawing(mode), "WEBP", exif=exif(orientation), xmp=XMP, icc_profile=PROFILE, **options)


def samples() -> dict[str, bytes]:
    return {"photo.png": png(), "see_through.png": png("RGBA"), "turned.png": png(orientation=6),
            "photo.jpg": jpeg(), "turned.jpg": jpeg(orientation=3), "parts.jpg": jpeg(progressive=True),
            "photo.webp": webp(quality=80), "exact.webp": webp("RGBA", lossless=True),
            "turned.webp": webp(orientation=8, quality=80)}


def hidden(data: bytes) -> list[str]:
    """What the file still carries besides the picture itself."""
    found = [name for name in ("utf-8", "utf-16le", "utf-16be") if "RB-FAKE".encode(name) in data]
    if data.startswith(b"\x89PNG"):
        found += [kind.decode() for kind in (b"tEXt", b"zTXt", b"iTXt", b"tIME") if kind in data]
    with Image.open(io.BytesIO(data)) as image:
        image.load()
        found += [f"exif {tag}" for tag in image.getexif() if tag != 0x0112]
        found += [key for key in ("comment", "xmp", "XML:com.adobe.xmp", "photoshop") if key in image.info]
    return found


def pixels(data: bytes) -> tuple:
    with Image.open(io.BytesIO(data)) as image:
        image.load()
        return (image.size, image.mode, image.tobytes(), image.info.get("icc_profile"),
                image.getexif().get(0x0112, 1))


class CopyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.mod = load()

    def test_nothing_hidden_is_left_and_the_picture_is_the_same(self) -> None:
        for name, data in samples().items():
            with self.subTest(picture=name):
                self.assertTrue(hidden(data), "the sample must carry something, or this proves nothing")
                copy, extension = self.mod.clean(data)
                self.assertEqual(extension, Path(name).suffix)
                self.assertEqual(hidden(copy), [])
                self.assertEqual(pixels(copy), pixels(data))
                self.assertLess(len(copy), len(data))
                self.assertEqual(self.mod.clean(copy)[0], copy)

    def test_the_name_of_a_colour_profile_is_replaced(self) -> None:
        plain = saved(drawing(), "PNG")
        named = png_chunk(b"iCCP", FAKE.encode() + b"\0\0" + zlib.compress(PROFILE))
        data = plain[:33] + named + plain[33:]
        copy = self.mod.clean(data)[0]
        self.assertEqual(hidden(copy), [])
        self.assertEqual(pixels(copy), pixels(data))

    def test_every_frame_of_a_moving_picture_stays(self) -> None:
        frames = [drawing(), drawing().rotate(180)]
        for fmt in ("PNG", "WEBP"):
            with self.subTest(format=fmt):
                data = saved(frames[0], fmt, save_all=True, append_images=frames[1:], exif=exif(), duration=100)
                copy = self.mod.clean(data)[0]
                self.assertNotIn(b"RB-FAKE", copy)
                with Image.open(io.BytesIO(data)) as before, Image.open(io.BytesIO(copy)) as after:
                    self.assertEqual(after.n_frames, 2)
                    for frame in range(2):
                        before.seek(frame)
                        after.seek(frame)
                        self.assertEqual(after.convert("RGBA").tobytes(), before.convert("RGBA").tobytes())

    def test_another_still_format_becomes_png(self) -> None:
        for fmt in ("BMP", "TIFF", "GIF"):
            with self.subTest(format=fmt):
                options = {"description": FAKE} if fmt == "TIFF" else {"comment": FAKE.encode()} if fmt == "GIF" else {}
                data = saved(drawing(), fmt, **options)
                copy, extension = self.mod.clean(data)
                self.assertEqual(extension, ".png")
                self.assertEqual(hidden(copy), [])
                with Image.open(io.BytesIO(data)) as before, Image.open(io.BytesIO(copy)) as after:
                    self.assertEqual(after.convert("RGB").tobytes(), before.convert("RGB").tobytes())

    def test_no_copy_means_a_stop_that_says_not_to_send_the_original(self) -> None:
        frames = [drawing(), drawing().rotate(180)]
        broken = {"moving.gif": saved(frames[0], "GIF", save_all=True, append_images=frames[1:]),
                  "print.tif": saved(drawing("CMYK"), "TIFF"),
                  "cut.png": png()[:200], "cut.jpg": jpeg()[:-len(FAKE) - 2], "not_a_picture.png": FAKE.encode()}
        with tempfile.TemporaryDirectory() as folder:
            for name, data in broken.items():
                with self.subTest(picture=name):
                    path = Path(folder) / name
                    path.write_bytes(data)
                    with self.assertRaisesRegex(ValueError, "do not send the original instead"):
                        self.mod.copy_of(path)
                    self.assertFalse(self.mod.is_clean(path))


class RunTests(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name).resolve()
        self.out = self.root / "out"
        self.photo = self.write("photo.jpg", jpeg())
        self.reference = self.write("wood.png", png())
        mask = drawing("RGBA")
        mask.paste((0, 0, 0, 0), (8, 8, 40, 40))
        info = PngImagePlugin.PngInfo()
        info.add_text("Source", FAKE)
        self.mask = self.write("mask.png", saved(mask, "PNG", pnginfo=info))

    def write(self, name: str, data: bytes) -> Path:
        path = self.root / name
        path.write_bytes(data)
        return path

    def run_guard(self, *args: object) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT_DIR / "render_guard.py"),
                               *map(str, args)], capture_output=True, text=True, encoding="utf-8", cwd=self.root,
                              env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, check=False)

    def prepare(self, *images: Path, extra: tuple = ()) -> subprocess.CompletedProcess:
        return self.run_guard("--prepare", "--image", *images, "--locked-subject", "the house", "--style", "photo",
                              "--out-dir", self.out, "--prefix", "t", *extra)

    def originals(self) -> list[bytes]:
        return [path.read_bytes() for path in (self.photo, self.reference, self.mask)]

    def test_prepare_hands_over_only_clean_copies(self) -> None:
        before = self.originals()
        done = self.prepare(self.photo, self.reference, extra=("--mask", self.mask))
        self.assertEqual(done.returncode, 0, done.stderr)
        job = json.loads(done.stdout)
        sent = [Path(item) for item in job["tool_call"]["referenced_image_paths"]]
        self.assertEqual([path.name for path in sent], ["input.jpg", "ref1.png", "mask.png"])
        self.assertEqual([str(path) for path in sent], job["send_images"] + [job["send_mask"]])
        for path, original in zip(sent, (self.photo, self.reference, self.mask)):
            with self.subTest(copy=path.name):
                self.assertEqual(path.parent, self.out / "t_attempt1_send")
                self.assertEqual(hidden(path.read_bytes()), [])
                self.assertEqual(pixels(path.read_bytes()), pixels(original.read_bytes()))
        # the originals are not touched, and the local steps still work from them
        self.assertEqual(self.originals(), before)
        self.assertEqual(job["images"], [str(self.photo), str(self.reference)])
        self.assertEqual(job["mask_reference"], str(self.mask))
        for preview in job["input_previews"].values():
            self.assertEqual(hidden(Path(preview).read_bytes()), [])

    def test_prepare_stops_and_writes_nothing_when_a_copy_cannot_be_made(self) -> None:
        frames = [drawing(), drawing().rotate(180)]
        moving = self.write("moving.gif", saved(frames[0], "GIF", save_all=True, append_images=frames[1:]))
        done = self.prepare(self.photo, moving)
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertIn("do not send the original instead", done.stderr)
        self.assertEqual(done.stdout, "")
        self.assertFalse(self.out.exists())

    def test_prepare_does_not_write_into_a_folder_that_is_already_there(self) -> None:
        (self.out / "t_attempt1_send").mkdir(parents=True)
        done = self.prepare(self.photo)
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertIn("already exists", done.stderr)
        self.assertEqual([path.name for path in self.out.rglob("*")], ["t_attempt1_send"])

    def test_copies_can_be_made_before_prepare(self) -> None:
        before = self.originals()
        done = self.run_guard("--send-copy", "--image", self.photo, self.reference, "--out-dir", self.out,
                              "--prefix", "look")
        self.assertEqual(done.returncode, 0, done.stderr)
        sent = [Path(item) for item in json.loads(done.stdout)["send_images"]]
        self.assertEqual(sent, [self.out / "look_send" / "input.jpg", self.out / "look_send" / "ref1.png"])
        for path in sent:
            self.assertEqual(hidden(path.read_bytes()), [])
        self.assertEqual(self.originals(), before)

    def test_send_copy_needs_a_picture_and_a_plain_prefix(self) -> None:
        for args in (("--send-copy", "--out-dir", self.out),
                     ("--send-copy", "--image", self.photo, "--out-dir", self.out, "--prefix", "..\\away")):
            with self.subTest(args=args[1]):
                done = self.run_guard(*args)
                self.assertEqual(done.returncode, 2, done.stdout)
        self.assertFalse(self.out.exists())


class ProcedureTests(unittest.TestCase):
    def test_every_procedure_of_this_edition_names_the_copies(self) -> None:
        folders = [path for path in (HERE / "skills", HERE / "plugins",
                                     HERE / "claude" / "plugins" / "sodam-renderboss" / "skills") if path.is_dir()]
        documents = sorted(path for folder in folders for path in folder.rglob("*.md")
                           if path.name in ("SKILL.md", "generators.md"))
        self.assertTrue(documents)
        for path in documents:
            with self.subTest(document=path.relative_to(HERE).as_posix()):
                self.assertIn("send_images", path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
