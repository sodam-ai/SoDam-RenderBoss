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
PADS = (SCRIPT_DIR / "agy_ratio.py").is_file()  # only the Antigravity edition attaches a padded picture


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


def deep_tiff(size: tuple[int, int] = SIZE) -> bytes:
    """A TIFF with 16 bits per colour, written by hand: Pillow reads it as 8 bits without saying so."""
    width, height = size
    body = b"".join((x * 257 + y + 1).to_bytes(2, "little") for y in range(height) for x in range(width) for _ in range(3))
    entries = 9
    depths = 8 + 2 + entries * 12 + 4
    start = depths + 6

    def entry(tag: int, kind: int, count: int, value: int) -> bytes:
        return tag.to_bytes(2, "little") + kind.to_bytes(2, "little") + count.to_bytes(4, "little") + \
            value.to_bytes(4, "little")

    directory = (entry(256, 3, 1, width) + entry(257, 3, 1, height) + entry(258, 3, 3, depths) + entry(259, 3, 1, 1)
                 + entry(262, 3, 1, 2) + entry(273, 4, 1, start) + entry(277, 3, 1, 3) + entry(278, 3, 1, height)
                 + entry(279, 4, 1, len(body)))
    return (b"II*\0" + (8).to_bytes(4, "little") + entries.to_bytes(2, "little") + directory + bytes(4)
            + (16).to_bytes(2, "little") * 3 + body)


def profiled_bmp() -> bytes:
    """A BMP that carries its own colour profile, which Pillow does not read."""
    plain = saved(drawing(), "BMP")
    pixels_start = 14 + 124
    header = (124).to_bytes(4, "little") + plain[18:54] + bytes(16) + b"DEBM" + bytes(48) + bytes(4) + \
        (124 + len(plain) - 54).to_bytes(4, "little") + len(PROFILE).to_bytes(4, "little") + bytes(4)
    return (b"BM" + (pixels_start + len(plain) - 54 + len(PROFILE)).to_bytes(4, "little") + bytes(4)
            + pixels_start.to_bytes(4, "little") + header + plain[54:] + PROFILE)


def profiled_gif() -> bytes:
    """A GIF with a colour profile in an application block, which Pillow does not read."""
    data = saved(drawing(), "GIF")
    block = b"!\xff\x0bICCRGBG1012" + bytes((200,)) + PROFILE[:200] + b"\0"
    return data[:-1] + block + data[-1:]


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

    def test_a_format_whose_colours_are_not_confirmed_to_stay_is_refused(self) -> None:
        deep_ppm = b"P6\n96 64\n65535\n" + b"\x01\x02" * (96 * 64 * 3)
        refused = {"deep.tif": deep_tiff(), "deep.ppm": deep_ppm, "plain.tga": saved(drawing(), "TGA"),
                   "profiled.bmp": profiled_bmp(), "profiled.gif": profiled_gif()}
        with tempfile.TemporaryDirectory() as folder:
            for name, data in refused.items():
                with self.subTest(picture=name):
                    with Image.open(io.BytesIO(data)) as image:
                        image.load()  # the sample is a picture Pillow reads, or this proves nothing
                    path = Path(folder) / name
                    path.write_bytes(data)
                    with self.assertRaisesRegex(ValueError, "do not send the original instead"):
                        self.mod.copy_of(path)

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


class Guard(unittest.TestCase):
    """Drawn pictures in their own folder, and the way to run this edition's render_guard on them."""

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


class RunTests(Guard):
    def test_prepare_hands_over_only_clean_copies(self) -> None:
        before = self.originals()
        done = self.prepare(self.photo, self.reference, extra=("--mask", self.mask))
        self.assertEqual(done.returncode, 0, done.stderr)
        job = json.loads(done.stdout)
        attached = job["tool_call"]["referenced_image_paths"]
        copies = [Path(item) for item in job["send_images"] + [job["send_mask"]]]
        self.assertEqual([path.name for path in copies], ["input.jpg", "ref1.png", "mask.png"])
        if PADS:
            self.assertEqual(attached, [job["send_padded"], job["send_images"][1]])
            self.assertEqual(Path(job["send_padded"]).name, "input_padded.png")
        else:
            self.assertEqual(attached, [str(path) for path in copies])
        self.assertLessEqual(set(attached), set(job["send_files"]), "nothing is attached without its hash")
        for path, original in zip(copies, (self.photo, self.reference, self.mask)):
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


class GateTests(Guard):
    """Right before pictures are handed over, --check-job takes only the copies this --prepare made."""

    def job(self, attempt: int = 1) -> tuple[Path, dict]:
        done = self.prepare(self.photo, self.reference, extra=("--mask", self.mask, "--attempt", attempt))
        self.assertEqual(done.returncode, 0, done.stderr)
        job = json.loads(done.stdout)
        return Path(job.pop("job_file")), job

    def check(self, path: Path) -> subprocess.CompletedProcess:
        return self.run_guard("--check-job", "--job", path)

    def refused(self, path: Path) -> None:
        done = self.check(path)
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertEqual(done.stdout, "")
        self.assertIn("Run --prepare again", done.stderr)

    def test_the_copies_of_this_prepare_pass(self) -> None:
        path, _ = self.job()
        done = self.check(path)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_a_job_that_names_anything_else_is_refused(self) -> None:
        path, job = self.job()
        _, other = self.job(2)
        listed = job["tool_call"]["referenced_image_paths"]
        originals = [str(self.photo), str(self.reference), str(self.mask)]
        older = {key: value for key, value in job.items()
                 if key not in ("send_images", "send_mask", "send_files", "send_padded")}
        older["tool_call"] = {**job["tool_call"], "referenced_image_paths": originals}
        changes = {
            "a job from before there were copies": older,
            "originals in the list to hand over": {**job, "tool_call": {**job["tool_call"],
                                                                        "referenced_image_paths": originals}},
            "originals everywhere": {**job, "send_images": originals[:2], "send_mask": originals[2],
                                     "tool_call": {**job["tool_call"], "referenced_image_paths": originals}},
            "a picture missing from the list": {**job, "send_images": job["send_images"][:1]},
            "no list to hand over": {key: value for key, value in job.items() if key != "tool_call"},
            "no mask copy": {**job, "send_mask": None,
                             "tool_call": {**job["tool_call"], "referenced_image_paths": listed[:2]}},
            "the copies of another attempt": {**job, "send_images": other["send_images"],
                                              "send_mask": other["send_mask"], "send_files": other["send_files"],
                                              "send_padded": other.get("send_padded"),
                                              "tool_call": other["tool_call"]},
        }
        for name, changed in changes.items():
            with self.subTest(job=name):
                path.write_text(json.dumps(changed), encoding="utf-8")
                self.refused(path)

    def test_a_copy_that_is_gone_or_changed_after_prepare_is_refused(self) -> None:
        path, job = self.job()
        listed = job["send_images"] + [job["send_mask"]] + ([job["send_padded"]] if PADS else [])
        self.assertEqual(list(job["send_files"]), listed)
        for copy, original in zip(map(Path, listed), [*self.originals(), self.originals()[0]]):
            made = copy.read_bytes()
            other = saved(drawing().rotate(180), "PNG")  # clean, but not the picture that was prepared
            for name, data in (("gone", None), ("the original", original), ("another picture", other)):
                with self.subTest(copy=copy.name, now=name):
                    if data is None:
                        copy.unlink()
                    else:
                        copy.write_bytes(data)
                    self.refused(path)
                    copy.write_bytes(made)
        self.assertEqual(self.check(path).returncode, 0)

    def test_a_job_without_pictures_needs_no_copies(self) -> None:
        done = self.run_guard("--prepare", "--prompt", "a house", "--out-dir", self.out, "--prefix", "n")
        self.assertEqual(done.returncode, 0, done.stderr)
        done = self.check(Path(json.loads(done.stdout)["job_file"]))
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_a_prepare_that_fails_late_leaves_nothing_behind(self) -> None:
        self.out.mkdir()
        (self.out / "_previews").write_text("in the way", encoding="utf-8")
        done = self.prepare(self.photo, self.reference)
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertEqual([path.name for path in self.out.rglob("*")], ["_previews"])

    def test_a_prepare_that_fails_removes_only_what_it_made(self) -> None:
        """Another run puts files where this one works, after this one looked: they stay as they are."""
        theirs = [self.out / "_previews" / "t_attempt1_input2_preview.jpg",
                  self.out / "t_attempt1_send" / "input.jpg", self.out / "t_attempt1_prompt.txt"]
        program = (
            "import os, runpy, sys\n"
            "from pathlib import Path\n"
            "scripts, targets = sys.argv[1], sys.argv[2].split('|')\n"
            "sys.path.insert(0, scripts)\n"
            "import send_copy\n"
            "real = send_copy.write_copies\n"
            "def racing(*args, **kwargs):\n"
            "    sent = real(*args, **kwargs)\n"
            "    for target in map(Path, targets):\n"
            "        target.parent.mkdir(parents=True, exist_ok=True)\n"
            "        other = target.with_name(target.name + '.other')\n"
            "        other.write_bytes(b'theirs')\n"
            "        os.replace(other, target)\n"
            "    return sent\n"
            "send_copy.write_copies = racing\n"
            "sys.argv = [str(Path(scripts) / 'render_guard.py'), *sys.argv[3:]]\n"
            "runpy.run_path(sys.argv[0], run_name='__main__')\n")
        done = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", "-c", program, str(SCRIPT_DIR), "|".join(map(str, theirs)),
             "--prepare", "--image", str(self.photo), str(self.reference), "--locked-subject", "the house",
             "--style", "photo", "--out-dir", str(self.out), "--prefix", "t"],
            capture_output=True, text=True, encoding="utf-8", cwd=self.root,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, check=False)
        self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
        for path in theirs:
            with self.subTest(file=path.name):
                self.assertTrue(path.is_file(), "a file of another run was removed")
                self.assertEqual(path.read_bytes(), b"theirs")
        self.assertEqual(sorted(path.name for path in self.out.rglob("*") if path.is_file()),
                         sorted(path.name for path in theirs), "what this run made is gone")


class ProcedureTests(Guard):
    def documents(self) -> list[Path]:
        folders = [path for path in (HERE / "skills", HERE / "plugins",
                                     HERE / "claude" / "plugins" / "sodam-renderboss" / "skills") if path.is_dir()]
        return sorted(path for folder in folders for path in folder.rglob("*.md")
                      if path.name in ("SKILL.md", "generators.md")
                      and path.parent.name not in ("renderboss-video", "renderboss-motion", "renderboss-thumbnail",
                                                  "renderboss-intent"))  # no picture to an AI

    def test_every_procedure_of_this_edition_names_the_copies(self) -> None:
        documents = self.documents()
        self.assertTrue(documents)
        for path in documents:
            with self.subTest(document=path.relative_to(HERE).as_posix()):
                self.assertIn("send_images", path.read_text(encoding="utf-8"))

    def copies_of(self, masked: bool, prefix: str) -> None:
        """Run --send-copy and look at what it wrote: a clean copy of every picture it was given."""
        done = self.run_guard("--send-copy", "--image", self.photo, *(["--mask", self.mask] if masked else []),
                              "--out-dir", self.out, "--prefix", prefix)
        self.assertEqual(done.returncode, 0, done.stderr)
        result = json.loads(done.stdout)
        copies = result["send_images"] + ([result.get("send_mask")] if masked else [])
        self.assertEqual(len(copies), 2 if masked else 1, result)
        self.assertNotIn(None, copies, result)
        for copy, original in zip(map(Path, copies), (self.photo, self.mask)):
            self.assertEqual(hidden(copy.read_bytes()), [])
            self.assertEqual(pixels(copy.read_bytes()), pixels(original.read_bytes()))

    def test_send_copy_with_a_mask_gives_a_mask_copy(self) -> None:
        self.copies_of(True, "with_mask")

    def test_every_documented_send_copy_command_does_what_it_shows(self) -> None:
        documents = self.documents() + sorted(HERE.glob("README*.md"))
        forms = {"--mask" in line for path in documents for line in path.read_text(encoding="utf-8").splitlines()
                 if "--send-copy" in line and "--image" in line}
        self.assertTrue(forms, "no document shows the command")
        for number, masked in enumerate(sorted(forms)):
            with self.subTest(mask=masked):
                self.copies_of(masked, f"doc{number}")

    def test_send_copy_refuses_a_mask_that_does_not_fit(self) -> None:
        small = self.write("small.png", saved(drawing("RGBA", (10, 10)), "PNG"))
        done = self.run_guard("--send-copy", "--image", self.photo, "--mask", small,
                              "--out-dir", self.out, "--prefix", "m")
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertFalse(self.out.exists())

    def test_the_reviewer_gets_the_mask_copy_and_copies_of_the_results(self) -> None:
        reviewers = [path for path in (HERE / "agents" / "renderboss-reviewer.md",
                                       HERE / "claude" / "plugins" / "sodam-renderboss" / "agents" /
                                       "renderboss-reviewer.md") if path.is_file()]
        for path in reviewers:  # only the Claude edition has a reviewer agent
            with self.subTest(document=path.relative_to(HERE).as_posix()):
                inputs = path.read_text(encoding="utf-8").split("## 검수 순서")[0]
                for word in ("send_mask", "_raw.png", "--send-copy"):
                    self.assertIn(word, inputs)


if __name__ == "__main__":
    unittest.main()
