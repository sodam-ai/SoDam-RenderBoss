#!/usr/bin/env python3
"""Copies of pictures that may be sent to another AI, without the hidden information a file can carry.

PNG text pieces, EXIF, XMP, comments and data after the end of a picture can hold folder paths, user names and
places. PNG, JPEG and WebP are copied piece by piece, so the picture is not compressed again: only what is needed
to draw it is kept, with the colour profile and the orientation. A single still BMP, GIF or TIFF with at most 8 bits
per colour is saved as PNG; any other format is refused, because nothing here shows that its colours would stay.
Every copy is opened and compared with its original before it is used. The original is only read, and this file
never sends anything.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import os
import re
import stat
import zlib
from pathlib import Path

# Pillow is imported where it is used: without it, running this file alone must not end in a traceback.

MAX_PICTURE_BYTES = 512 * 1024 * 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
# pieces that change how the picture looks; every other piece is left out
PNG_KEEP = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"cHRM", b"gAMA", b"iCCP", b"sBIT", b"sRGB", b"cICP",
            b"mDCv", b"cLLi", b"bKGD", b"pHYs", b"acTL", b"fcTL", b"fdAT"}
WEBP_KEEP = {b"VP8 ", b"VP8L", b"VP8X", b"ALPH", b"ANIM", b"ANMF", b"ICCP"}
WEBP_FRAME_KEEP = {b"VP8 ", b"VP8L", b"ALPH"}
CONVERTIBLE_MODES = {"1", "L", "LA", "P", "RGB", "RGBA"}
JPEG_NEXT_MARKER = re.compile(rb"\xff(?![\x00\xd0-\xd7\xff])")  # inside picture data, FF 00 and restarts go on
CUT_SHORT = "the file ends before the picture does"


def _orientation(image) -> int:
    value = image.getexif().get(0x0112, 1)
    return value if value in (2, 3, 4, 5, 6, 7, 8) else 1


def _orientation_tiff(orientation: int) -> bytes:
    """An EXIF block with one entry, the orientation."""
    return (b"MM\x00\x2a\x00\x00\x00\x08\x00\x01\x01\x12\x00\x03\x00\x00\x00\x01"
            + orientation.to_bytes(2, "big") + b"\x00\x00\x00\x00\x00\x00")


def _png_chunk(kind: bytes, body: bytes) -> bytes:
    return len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big")


def _png(data: bytes, orientation: int) -> bytes:
    parts, position, turned = [PNG_SIGNATURE], len(PNG_SIGNATURE), orientation == 1
    while position + 12 <= len(data):
        kind = data[position + 4:position + 8]
        end = position + 12 + int.from_bytes(data[position:position + 4], "big")
        if end > len(data):
            break
        if kind == b"IDAT" and not turned:
            parts.append(_png_chunk(b"eXIf", _orientation_tiff(orientation)))
            turned = True
        if kind == b"iCCP":  # the profile's name is free text
            body = data[position + 8:end - 4]
            parts.append(_png_chunk(kind, b"ICC" + body[body.index(b"\0"):]))
        elif kind in PNG_KEEP:
            parts.append(data[position:end])
        if kind == b"IEND":
            return b"".join(parts)
        position = end
    raise ValueError(CUT_SHORT)


def _jpeg_segment(marker: int, body: bytes) -> bytes | None:
    """The segment as it goes into the copy, or None when it is left out."""
    if marker == 0xE0:
        if not (body.startswith(b"JFIF\0") and len(body) >= 14):
            return None
        body = body[:12] + b"\0\0"  # without the small second picture JFIF can carry
    elif marker == 0xE2:
        if not body.startswith(b"ICC_PROFILE\0"):
            return None
    elif marker == 0xEE:  # says how the colours are stored
        if not (body.startswith(b"Adobe") and len(body) >= 12):
            return None
        body = body[:12]
    elif marker >= 0xE0:  # EXIF, XMP, other application data and comments
        return None
    return bytes((0xFF, marker)) + (len(body) + 2).to_bytes(2, "big") + body


def _jpeg(data: bytes, orientation: int) -> bytes:
    parts, position = [data[:2]], 2
    turn = None if orientation == 1 else _jpeg_exif(orientation)
    while position + 1 < len(data):
        if data[position] != 0xFF:
            raise ValueError("a part of the file is not readable")
        marker = data[position + 1]
        if marker == 0xFF:
            position += 1
        elif marker == 0xD9:  # the end; anything after it (such as a second picture) is left out
            parts.append(b"\xff\xd9")
            return b"".join(parts)
        elif marker == 0x01 or 0xD0 <= marker <= 0xD7:
            parts.append(data[position:position + 2])
            position += 2
        else:
            length = int.from_bytes(data[position + 2:position + 4], "big")
            end = position + 2 + length
            if length < 2 or end > len(data):
                break
            segment = _jpeg_segment(marker, data[position + 4:end])
            if segment is not None:
                if turn and marker != 0xE0:
                    parts.append(turn)
                    turn = None
                parts.append(segment)
            position = end
            if marker == 0xDA:  # picture data follows the header of a scan
                found = JPEG_NEXT_MARKER.search(data, end)
                if not found:
                    break
                parts.append(data[end:found.start()])
                position = found.start()
    raise ValueError(CUT_SHORT)


def _jpeg_exif(orientation: int) -> bytes:
    body = b"Exif\0\0" + _orientation_tiff(orientation)
    return b"\xff\xe1" + (len(body) + 2).to_bytes(2, "big") + body


def _riff_chunks(data: bytes):
    position = 0
    while position + 8 <= len(data):
        size = int.from_bytes(data[position + 4:position + 8], "little")
        end = position + 8 + size
        if end > len(data):
            raise ValueError(CUT_SHORT)
        yield data[position:position + 4], data[position + 8:end]
        position = end + (size & 1)


def _riff_chunk(kind: bytes, body: bytes) -> bytes:
    return kind + len(body).to_bytes(4, "little") + body + b"\0" * (len(body) & 1)


def _webp(data: bytes, orientation: int) -> bytes:
    end = 8 + int.from_bytes(data[4:8], "little")
    if end > len(data):
        raise ValueError(CUT_SHORT)
    parts, extended = [b"WEBP"], False
    for kind, body in _riff_chunks(data[12:end]):
        if kind not in WEBP_KEEP:
            continue
        if kind == b"VP8X":  # the flags: EXIF (0x08) only for the orientation below, never XMP (0x04)
            extended = True
            body = bytes(((body[0] & ~0x0C) | (0 if orientation == 1 else 0x08), 0, 0, 0)) + body[4:10]
        elif kind == b"ANMF":
            body = body[:16] + b"".join(_riff_chunk(name, piece) for name, piece in _riff_chunks(body[16:])
                                        if name in WEBP_FRAME_KEEP)
        parts.append(_riff_chunk(kind, body))
    if orientation != 1:
        if not extended:
            raise ValueError("its orientation could not be kept")
        parts.append(_riff_chunk(b"EXIF", _orientation_tiff(orientation)))
    whole = b"".join(parts)
    return b"RIFF" + len(whole).to_bytes(4, "little") + whole


def _colours_confirmed(image, data: bytes) -> bool:
    """True for the few other formats Pillow is known to read without dropping any colour information.

    Pillow reads 16 bits per colour as 8 without saying so, and does not read the colour profile of a BMP or a GIF.
    """
    if image.format == "GIF":
        return b"ICCRGBG1012" not in data
    if image.format == "BMP":
        header = int.from_bytes(data[14:18], "little")
        # the newer headers only when they say the colours are the usual ones (sRGB or the Windows default)
        return header in (12, 40, 52, 56) or (header in (108, 124) and data[70:74] in (b"BGRs", b" niW"))
    if image.format == "TIFF":
        tags = image.tag_v2  # 258 bits per colour; 301, 318, 319 colour curves and points that a PNG copy would drop
        return (image.mode != "P" and max(tags.get(258, (1,))) <= 8 and not any(tag in tags for tag in (301, 318, 319)))
    return False


def _converted(image, data: bytes) -> bytes:
    from PIL import ImageOps

    if (getattr(image, "n_frames", 1) != 1 or image.mode not in CONVERTIBLE_MODES
            or not _colours_confirmed(image, data)):
        raise ValueError(f"this {image.format} picture cannot be saved as PNG without a change")
    upright = ImageOps.exif_transpose(image)
    profile = upright.info.get("icc_profile")
    upright.info = {key: value for key, value in upright.info.items() if key == "transparency"}
    buffer = io.BytesIO()
    upright.save(buffer, "PNG", icc_profile=profile)
    return _png(buffer.getvalue(), 1)


def _open(data: bytes):
    from PIL import Image

    image = Image.open(io.BytesIO(data))
    image.load()
    return image


def _looks(image) -> tuple:
    return (image.size, image.mode, image.tobytes(), image.getpalette(), image.info.get("transparency"),
            _orientation(image))


def clean(data: bytes) -> tuple[bytes, str]:
    """The bytes of the copy and its file extension. Raises when a copy that looks the same cannot be made."""
    from PIL import ImageOps

    original = _open(data)
    if data.startswith(PNG_SIGNATURE):
        copy, extension = _png(data, _orientation(original)), ".png"
    elif data.startswith(b"\xff\xd8\xff"):
        copy, extension = _jpeg(data, _orientation(original)), ".jpg"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        copy, extension = _webp(data, _orientation(original)), ".webp"
    else:
        copy, extension = _converted(original, data), ".png"
        upright = ImageOps.exif_transpose(original)
        result = _open(copy)
        same = (upright.size == result.size and upright.convert("RGBA").tobytes() == result.convert("RGBA").tobytes()
                and upright.info.get("icc_profile") == result.info.get("icc_profile"))
        if not same:
            raise ValueError("the copy would not look the same")
        return copy, extension
    result = _open(copy)
    if _looks(result) != _looks(original) or result.info.get("icc_profile") != original.info.get("icc_profile"):
        raise ValueError("the copy would not look the same")
    return copy, extension


def _read(path: Path) -> bytes:
    info = path.stat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("it is not a plain file")
    with path.open("rb") as handle:
        data = handle.read(MAX_PICTURE_BYTES + 1)
    if len(data) > MAX_PICTURE_BYTES:
        raise ValueError(f"it is larger than {MAX_PICTURE_BYTES} bytes")
    return data


def copy_of(path: Path) -> tuple[bytes, str]:
    try:
        return clean(_read(path))
    except Exception as exc:  # whatever went wrong, the original must not be sent in the copy's place
        raise ValueError(f"Could not make a copy without hidden information of {path} ({exc}). No copy was made, so "
                         "do not send the original instead. Save the picture again as PNG or JPEG and retry.") from exc


def make_copies(images: list, mask: Path | None = None) -> list[tuple[str, bytes]]:
    """(file name, bytes) for every picture, in memory: image 1 is `input`, then `ref1`, `ref2` ... and `mask`."""
    named = list(zip(["input", *(f"ref{number}" for number in range(1, len(images)))], images))
    if mask:
        named.append(("mask", mask))
    result = []
    for name, path in named:
        data, extension = copy_of(Path(path))
        result.append((name + extension, data))
    return result


def refuse_existing(folder: Path) -> None:
    if os.path.lexists(folder):  # a link too: nothing is written through it
        raise ValueError(f"Folder for the copies to send already exists: {folder}; use a new --attempt or --prefix")


def write_copies(folder: Path, copies: list[tuple[str, bytes]], made: dict | None = None) -> list[str]:
    """Write into a new folder of their own. On a failure only what this call made is removed.

    `made` receives, for every file this call created, what identifies that very file (see remove_copies).
    """
    made = {} if made is None else made
    if not copies:
        return []
    refuse_existing(folder)
    folder.parent.mkdir(parents=True, exist_ok=True)
    folder.mkdir()
    try:
        for name, data in copies:
            target = folder / name
            with target.open("xb") as handle:
                made[target] = os.fstat(handle.fileno())
                handle.write(data)
    except BaseException:
        remove_copies(made)
        raise
    return [str(path.resolve()) for path in made]


def remove_copies(made: dict) -> None:
    """Remove the files write_copies made, then their folder if it is empty. A file that another run or program
    has put in the place of one of them is not that file, and stays."""
    for path, identity in made.items():
        with contextlib.suppress(OSError):
            if os.path.samestat(identity, path.lstat()):
                path.unlink()
    if made:
        with contextlib.suppress(OSError):
            next(iter(made)).parent.rmdir()


def fingerprints(paths: list[str], copies: list[tuple[str, bytes]]) -> dict[str, str]:
    """What --prepare notes in the job: every file that may be attached and what it held when it was made."""
    return {path: hashlib.sha256(data).hexdigest() for path, (_, data) in zip(paths, copies, strict=True)}


def check_job_copies(job: dict, job_path: Path, needs_padded: bool = False) -> list[str]:
    """Right before pictures are handed over: stop unless every file is one --prepare made and is unchanged.

    "send_files" names all of them with their hashes, and only those may be attached. Returns what to attach, in
    order: the padded picture (Antigravity edits, `needs_padded`) then the reference copies, otherwise the copies of
    the pictures and then of the mask. An empty list for a job without pictures. A job of an older version, an
    original path, a file not on the list, a missing file and a file changed after --prepare all stop here.
    """
    images, mask, sent_mask = job.get("images"), job.get("mask_reference"), job.get("send_mask")
    tool = job.get("tool_call") if isinstance(job.get("tool_call"), dict) else {}
    listed, sent = tool.get("referenced_image_paths"), job.get("send_images")
    padded, record = job.get("send_padded"), job.get("send_files")
    if not (images or mask or listed or sent or sent_mask or padded or record):
        return []
    problem, attach, files = "", [], []
    if not (isinstance(images, list) and isinstance(sent, list) and len(sent) == len(images)
            and bool(mask) == bool(sent_mask)):
        problem = "it does not list a copy for every picture"
    elif needs_padded and not padded:
        problem = "it has no padded picture made by --prepare"
    else:
        copies = [*sent, *([sent_mask] if mask else [])]
        attach = [padded, *sent[1:]] if padded else copies
        files = [*copies, *([padded] if padded else [])]
        if listed != attach:
            problem = "its list to hand over is not its list of copies"
        elif not (isinstance(record, dict) and all(isinstance(item, str) for item in files)
                  and set(record) == set(files)):
            problem = "it has no record of what exactly these files held"
    if not problem:
        name = job_path.name
        base = name[:-len("_job.json")] if name.endswith("_job.json") else job_path.stem
        folder = os.path.realpath(job_path.parent / f"{base}_send")
        for item in files:
            if os.path.dirname(os.path.realpath(item)) != folder:
                problem = "a path to hand over is not in this job's own folder of copies"
                break
            try:
                data = _read(Path(item))
            except (OSError, ValueError):
                problem = f"the copy {Path(item).name} cannot be read"
                break
            if hashlib.sha256(data).hexdigest() != record[item]:
                problem = f"the copy {Path(item).name} changed after --prepare"
                break
    if problem:
        raise ValueError(f"The pictures of this job cannot be handed over: {problem}. Do not open or pass a picture "
                         "of this job, and do not send the originals instead. Run --prepare again with a new --attempt "
                         "(or --prefix) and use the new --job.")
    return attach


def is_clean(path: Path) -> bool:
    """True when the file is already such a copy: copying it again gives the same bytes."""
    try:
        data = _read(path)
        return clean(data)[0] == data
    except Exception:  # noqa: BLE001 (whatever fails, it is not a copy that may be sent)
        return False
