#!/usr/bin/env python3
"""retouch_check.py: two read-only helpers for retouch work (nothing is generated, sent or changed).

  compare    Compare an original picture with a result of the same size and say whether the SHAPE may have changed
             (edge lines moved, many pixels changed). It is a hint for a person, never a proof. Lighting changes
             (brightness, contrast, a light gradient, a re-saved JPEG) are meant to pass; small objects, clipped
             exposure and a region that takes the colour of its neighbour are known limits (see the docs).
  preflight  Check EVERY request of a batch before anything starts (input exists, ratio fits, output folder is
             empty and does not overlap another one). One wrong request means the whole batch is not ready.
  run        Walk the same batch in order, re-checking every fact and every cross-check right before each step, and
             stop at the first problem (no retry). It only checks and records: no picture is made and no folder is
             created.

Everything is judged below one work folder (--root). Paths are short relative paths. The work folder and every folder
walked below it are held open (pinned) while the program runs, so a parent folder cannot be swapped after it was
checked. The program writes nothing, except a JSON report when --report is given (a new file, never an existing one,
never inside an output folder of the batch).
Exit code: 0 fine, 1 shape change suspected / a request is not ready / a step stopped, 2 refused or failed
(one fixed sentence, nothing typed is repeated), 3 not compared (the sizes or ratios differ).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import secrets
import stat
import sys
import warnings

try:
    from PIL import Image, ImageChops, ImageFilter, ImageOps

    try:
        from . import builtin_guard
    except ImportError:
        import builtin_guard
except ImportError:
    print("retouch_check.py: error: Pillow is missing; install requirements.txt first", file=sys.stderr)
    raise SystemExit(2) from None

PROGRAM_NAME = "retouch_check.py"
SCHEMA = 1
RATIOS = tuple(getattr(builtin_guard, "AGY_SUPPORTED_RATIOS", builtin_guard.RATIOS))

MAX_IMAGE_BYTES = 32 * 1024 * 1024  # one picture file: the same bytes are hashed and decoded
MAX_BATCH_BYTES = 512 * 1024 * 1024  # picture bytes read in one phase (the gate, and again all step checks of a run)
MAX_FOLDERS = 256  # folders held open at the same time
MAX_PIXELS = 12_000_000
MIN_EDGE, MAX_EDGE = 8, 8192
MAX_REQUESTS = 50
MAX_REQUEST_BYTES = 256 * 1024
MAX_PATH_CHARS = 240
MAX_PART_CHARS = 100
RATIO_TOLERANCE_PERCENT = 2
ALLOWED_FORMATS = ("PNG", "JPEG", "WEBP")
PIXEL_DELTA = 24  # a pixel counts as changed above this difference (0..255) in any colour
EDGE_FLOOR = 12  # an edge pixel is never weaker than this (0..255), however flat the picture is
EDGE_DIVISOR = 4  # an edge pixel is at least a quarter of the strong edges of ITS OWN picture
EDGE_PERCENTILE = 9999  # "strong edges" = the 99.99th percentile of the edge strength of the picture
DEFAULT_EDGE_LIMIT = 150  # per mille of the edge pixels that moved
DEFAULT_AREA_LIMIT = 100  # per mille of all pixels that changed
NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")
BAD_PART = re.compile(r'[\x00-\x1f<>:"|?*]')
RESERVED = frozenset({"con", "prn", "aux", "nul", *(f"com{n}" for n in range(1, 10)), *(f"lpt{n}" for n in range(1, 10))})

USAGE_SENTENCE = "the command line is not valid (the values typed are not repeated here); run with --help to see the options"
SENTENCES = {
    "root": "the work folder cannot be used (it, or a folder above it, is missing, is not a folder or is a link)",
    "path": "a path is not allowed (it must be a short relative path below the work folder, with no .., no drive, "
            "no special name)",
    "link": "a path goes through a link or junction, which is never followed",
    "not_file": "a file is not a plain single file inside the work folder (missing, a folder, special, or has "
                "another name)",
    "outside": "a file is not inside the work folder",
    "changed": "a file or folder changed while it was being read",
    "too_large": "a file is larger than the size limit",
    "batch_too_large": "the pictures of this batch together are larger than the size limit; reading stopped",
    "limits": "too many folders would have to be held open at the same time",
    "platform": "this system cannot hold folders open safely, so nothing is read or written",
    "format": "a picture is not PNG, JPEG or WEBP",
    "unreadable": "a picture cannot be read completely",
    "image_size": "a picture is smaller or larger than the allowed size",
    "frames": "a picture has more than one frame (animation); it is not compared",
    "depth": "a picture has more than 8 bits per colour or is not a colour or grey picture; it is not compared",
    "color": "a picture uses a colour model that is not compared (CMYK and similar)",
    "same_file": "the original and the result are the same file",
    "requests": "the request list is not valid (version 1 with named requests is required)",
    "report_path": "the report path is not allowed (a new .json file in an existing folder below the work folder)",
    "report_in_output": "the report would be written inside an output folder of the batch; it is refused so that "
                        "the folder stays empty",
    "report_exists": "the report file already exists; nothing was overwritten",
    "report_failed": "the report could not be written; nothing was left behind",
    "interrupted": "the run was interrupted",
    "internal": "the run failed for a reason that is not shown here",
}
FATAL = frozenset({"limits", "platform"})  # these end the whole command; every other code belongs to one request


class Refusal(Exception):
    """A refusal with a fixed code; the code selects one fixed sentence. No path or content is ever attached."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class SafeParser(argparse.ArgumentParser):
    """Argument errors never repeat anything typed: one fixed sentence and the option names this program knows."""

    def error(self, message: str):
        names = " ".join(sorted(self._option_string_actions))
        print(f"{PROGRAM_NAME}: error: {USAGE_SENTENCE}\n{PROGRAM_NAME}: options: {names}", file=sys.stderr)
        raise SystemExit(2)


def refuse_exit(code: str) -> int:
    print(f"{PROGRAM_NAME}: error: {SENTENCES[code]}", file=sys.stderr)
    return 2


# ---------------------------------------------------------------------------------------------- paths and files

_NT = os.name == "nt"
_DIR_FD = (not _NT and os.open in os.supports_dir_fd and os.stat in os.supports_dir_fd
           and os.link in os.supports_dir_fd and os.unlink in os.supports_dir_fd and os.scandir in os.supports_fd)


def _link_like(status: os.stat_result) -> bool:
    """True for symbolic links and for Windows reparse points (directory junctions, mount points)."""
    return stat.S_ISLNK(status.st_mode) or bool(getattr(status, "st_file_attributes", 0) & 0x400)


def _same_file(first: os.stat_result, second: os.stat_result) -> bool:
    """Identity (device + index). A zero index means the system cannot tell: never the same."""
    return bool(first.st_ino) and os.path.samestat(first, second)


def _ident(status: os.stat_result) -> tuple[int, int]:
    return status.st_dev, status.st_ino


def _stat_or_none(path: str) -> os.stat_result | None:
    try:
        return os.stat(path)
    except (OSError, ValueError):
        return None


def _handle_location(descriptor: int) -> str | None:
    """The real path the OPEN file has (final path of the handle), or None when this system cannot tell."""
    try:
        if _NT:
            import ctypes
            import msvcrt

            buffer = ctypes.create_unicode_buffer(32768)
            handle = ctypes.c_void_p(msvcrt.get_osfhandle(descriptor))
            length = ctypes.windll.kernel32.GetFinalPathNameByHandleW(handle, buffer, len(buffer), 0)
            return buffer.value if 0 < length < len(buffer) else None
        proc = f"/proc/self/fd/{descriptor}"
        return os.readlink(proc) if os.path.exists(proc) else None
    except (OSError, ValueError, AttributeError):
        return None


def require_inside(descriptor: int, opened: os.stat_result, root_status: os.stat_result) -> None:
    """The open file must have the work folder (by identity, never by path text) among its parents."""
    location = _handle_location(descriptor)
    if location is None or not opened.st_ino or not root_status.st_ino:
        raise Refusal("outside")
    named = _stat_or_none(location)
    if named is None or not _same_file(named, opened):
        raise Refusal("changed")
    current = os.path.dirname(location)
    while True:
        status = _stat_or_none(current)
        if status is None:
            break
        if _same_file(status, root_status):
            return
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    raise Refusal("outside")


def _pin_windows(path: str) -> int:
    """Open a folder itself (not what a junction points to) so that Windows will not let it, or any folder above it,
    be renamed or removed while it is held. The share mode leaves out DELETE on purpose; reading and writing
    below it stay possible."""
    import ctypes
    import msvcrt
    from ctypes import wintypes

    extended = path if path.startswith("\\\\?\\") else (
        "\\\\?\\UNC\\" + path[2:] if path.startswith("\\\\") else "\\\\?\\" + path)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = ctypes.c_void_p
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                   wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    # GENERIC_READ, share read+write, OPEN_EXISTING, BACKUP_SEMANTICS (a folder) | OPEN_REPARSE_POINT (no follow)
    handle = kernel.CreateFileW(extended, 0x80000000, 3, None, 3, 0x02000000 | 0x00200000, None)
    if handle in (None, 0xFFFFFFFFFFFFFFFF, 0xFFFFFFFF, -1):
        raise OSError(ctypes.get_last_error(), "cannot open the folder")
    try:
        return msvcrt.open_osfhandle(handle, os.O_RDONLY)
    except OSError:
        kernel.CloseHandle(handle)
        raise


class Folder:
    """A folder held open. Its identity was compared with what lstat showed; everything below it is reached through
    it (on POSIX by descriptor, on Windows by its path, which cannot change while the folder is held)."""

    def __init__(self, descriptor: int, status: os.stat_result, path: str) -> None:
        self.descriptor = descriptor
        self.status = status
        self.path = path

    @property
    def ident(self) -> tuple[int, int]:
        return _ident(self.status)


def _open_directory(parent: Folder | None, name: str | None, path: str) -> int:
    if _NT:
        return _pin_windows(path)
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    if parent is None:
        return os.open(path, flags)
    return os.open(name, flags, dir_fd=parent.descriptor)


def _lstat_in(folder: Folder, name: str) -> os.stat_result | None:
    try:
        if _NT:
            return os.lstat(os.path.join(folder.path, name))
        return os.stat(name, dir_fd=folder.descriptor, follow_symlinks=False)
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        raise Refusal("not_file") from None


def _open_in(folder: Folder, name: str, flags: int, mode: int = 0o600) -> int:
    if _NT:
        return os.open(os.path.join(folder.path, name), flags, mode)
    return os.open(name, flags, mode, dir_fd=folder.descriptor)


def _unlink_in(folder: Folder, name: str) -> None:
    if _NT:
        os.unlink(os.path.join(folder.path, name))
    else:
        os.unlink(name, dir_fd=folder.descriptor)


def _link_in(folder: Folder, source: str, target: str) -> None:
    if _NT:
        os.link(os.path.join(folder.path, source), os.path.join(folder.path, target))
    else:
        os.link(source, target, src_dir_fd=folder.descriptor, dst_dir_fd=folder.descriptor, follow_symlinks=False)


def _has_entries(folder: Folder) -> bool:
    with os.scandir(folder.path if _NT else folder.descriptor) as entries:
        return next(entries, None) is not None


class Budget:
    """Picture bytes still allowed in one phase. The size is checked BEFORE a file is read, and what was really read
    is taken off at once."""

    def __init__(self, total: int) -> None:
        self.left = total

    def reserve(self, size: int) -> None:
        if size > self.left:
            raise Refusal("batch_too_large")

    def spend(self, size: int) -> None:
        self.left = max(0, self.left - size)


class Spot:
    """Where a relative path leads, found through held folders.
    chain: identities of the existing folders from the work folder down (the last part included when it is a folder).
    tail: the parts that do not exist yet, case-folded. final: lstat of the last part, or None when it is missing.
    folder: the deepest held folder ABOVE the last existing part; name: the part typed after it."""

    def __init__(self, chain: tuple, tail: tuple, final: os.stat_result | None, folder: Folder, name: str) -> None:
        self.chain = chain
        self.tail = tail
        self.final = final
        self.folder = folder
        self.name = name


class Guard:
    """Holds the work folder and every folder walked below it open until the end of the command."""

    def __init__(self) -> None:
        if not (_NT or _DIR_FD):
            raise Refusal("platform")
        self.folders: dict[tuple[int, int], Folder] = {}
        self.root: Folder | None = None
        self.budget = Budget(MAX_BATCH_BYTES)
        self.protected: set[tuple[int, int]] = set()  # existing output folders of the batch

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    def close(self) -> None:
        for folder in self.folders.values():
            try:
                os.close(folder.descriptor)
            except OSError:
                pass
        self.folders.clear()

    def _keep(self, folder: Folder) -> Folder:
        if len(self.folders) >= MAX_FOLDERS:
            os.close(folder.descriptor)
            raise Refusal("limits")
        self.folders[folder.ident] = folder
        return folder

    def open_root(self, text: str) -> Folder:
        """The work folder is opened FIRST and its identity compared with lstat; only then are the folders above it
        looked at (links and junctions are refused). From then on the work folder cannot be moved."""
        if not isinstance(text, str) or not text or "\x00" in text:
            raise Refusal("root")
        try:
            path = os.path.abspath(text)
            descriptor = _open_directory(None, None, path)
        except (OSError, ValueError):
            raise Refusal("root") from None
        try:
            status = os.fstat(descriptor)
            named = os.lstat(path)
            if (_link_like(status) or _link_like(named) or not stat.S_ISDIR(status.st_mode) or not status.st_ino
                    or not _same_file(named, status)):
                raise Refusal("root")
            current = path
            while True:
                parent = os.path.dirname(current)
                if parent == current:
                    break
                current = parent
                above = os.lstat(current)
                if _link_like(above) or not stat.S_ISDIR(above.st_mode):
                    raise Refusal("root")
        except Refusal:
            os.close(descriptor)
            raise
        except (OSError, ValueError):
            os.close(descriptor)
            raise Refusal("root") from None
        self.root = self._keep(Folder(descriptor, status, path))
        return self.root

    def pin_child(self, parent: Folder, name: str, status: os.stat_result) -> Folder:
        """Hold the folder `name` of a held folder. `status` is what lstat showed; the opened folder must be it."""
        if not status.st_ino:
            raise Refusal("not_file")
        known = self.folders.get(_ident(status))
        if known is not None:
            return known
        try:
            descriptor = _open_directory(parent, name, os.path.join(parent.path, name))
        except (OSError, ValueError):
            raise Refusal("not_file") from None
        try:
            opened = os.fstat(descriptor)
            if _link_like(opened) or not stat.S_ISDIR(opened.st_mode) or not _same_file(status, opened):
                raise Refusal("changed")
        except Refusal:
            os.close(descriptor)
            raise
        except (OSError, ValueError):
            os.close(descriptor)
            raise Refusal("not_file") from None
        return self._keep(Folder(descriptor, opened, os.path.join(parent.path, name)))

    def locate(self, parts: list[str]) -> Spot:
        """Go down from the work folder one part at a time through held folders. A link or junction is refused."""
        folder = self.root
        chain = [folder.ident]
        for index, part in enumerate(parts):
            status = _lstat_in(folder, part)
            if status is None:
                return Spot(tuple(chain), tuple(item.casefold() for item in parts[index:]), None, folder, part)
            if _link_like(status):
                raise Refusal("link")
            last = index == len(parts) - 1
            if stat.S_ISDIR(status.st_mode):
                if last:
                    chain.append(_ident(status))
                    return Spot(tuple(chain), (), status, folder, part)
                folder = self.pin_child(folder, part, status)
                chain.append(folder.ident)
            else:
                if not last:
                    raise Refusal("not_file")
                return Spot(tuple(chain), (), status, folder, part)
        raise Refusal("path")

    def read(self, spot: Spot, limit: int) -> tuple[bytes, os.stat_result]:
        """Read one plain file found by locate, at most `limit` bytes and never more than the budget allows. The
        boundary is checked before opening, on the open handle, and again after reading."""
        before = spot.final
        if before is None or not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not before.st_ino:
            raise Refusal("not_file")
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        try:
            descriptor = _open_in(spot.folder, spot.name, flags)
        except (OSError, ValueError):
            raise Refusal("not_file") from None
        try:
            opened = os.fstat(descriptor)
            if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1 or not _same_file(before, opened):
                raise Refusal("changed")
            if opened.st_size > limit:
                raise Refusal("too_large")
            self.budget.reserve(opened.st_size)
            require_inside(descriptor, opened, self.root.status)
            allowed = min(limit, self.budget.left)
            with os.fdopen(descriptor, "rb", closefd=False) as handle:
                data = handle.read(allowed + 1)
            self.budget.spend(len(data))
            if len(data) > allowed:
                raise Refusal("too_large" if allowed == limit else "batch_too_large")
            after = _lstat_in(spot.folder, spot.name)
            again = os.fstat(descriptor)
            if (after is None or _link_like(after) or not _same_file(after, opened) or again.st_size != len(data)
                    or again.st_mtime_ns != opened.st_mtime_ns):
                raise Refusal("changed")
            require_inside(descriptor, again, self.root.status)
        except (OSError, ValueError):
            raise Refusal("not_file") from None
        finally:
            os.close(descriptor)
        return data, opened

    def has_entries(self, spot: Spot) -> bool:
        return _has_entries(self.pin_child(spot.folder, spot.name, spot.final))


def split_relative(text: object) -> list[str]:
    """A short relative path as parts. No drive, no UNC, no .., no empty part, no special Windows name."""
    if not isinstance(text, str) or not text or len(text) > MAX_PATH_CHARS or "\x00" in text:
        raise Refusal("path")
    if text[0] in "/\\":
        raise Refusal("path")
    parts = text.replace("\\", "/").split("/")
    for part in parts:
        if (not part or part in (".", "..") or len(part) > MAX_PART_CHARS or BAD_PART.search(part)
                or part != part.rstrip(" .") or part.split(".")[0].rstrip().casefold() in RESERVED):
            raise Refusal("path")
    return parts


def read_inside(guard: Guard, text: object, limit: int) -> tuple[bytes, os.stat_result]:
    """Read one plain file below the work folder, at most `limit` bytes."""
    return guard.read(guard.locate(split_relative(text)), limit)


# ------------------------------------------------------------------------------------------------- pictures

class Picture:
    """A decoded picture reduced to what is compared: RGB pixels, size, the sha256 of the file bytes."""

    def __init__(self, rgb: Image.Image, digest: str, size_bytes: int, alpha: bool, icc: str | None) -> None:
        self.rgb = rgb
        self.digest = digest
        self.size_bytes = size_bytes
        self.alpha = alpha
        self.icc = icc

    @property
    def size(self) -> tuple[int, int]:
        return self.rgb.size


def decode(data: bytes) -> Picture:
    """Decode the SAME bytes that were hashed, completely, with every Pillow warning turned into a refusal.
    Policy: PNG/JPEG/WEBP only; one frame; 8 bits per colour (a 16-bit RGB PNG is already reduced to 8 bits by
    Pillow and is compared like that); CMYK and similar are refused; the ICC profile is not applied, the stored
    values are compared; a transparent picture is laid over white."""
    digest = hashlib.sha256(data).hexdigest()
    previous_limit = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            try:
                with Image.open(io.BytesIO(data)) as image:
                    if image.format not in ALLOWED_FORMATS:
                        raise Refusal("format")
                    width, height = image.size
                    if not (MIN_EDGE <= width <= MAX_EDGE and MIN_EDGE <= height <= MAX_EDGE
                            and width * height <= MAX_PIXELS):
                        raise Refusal("image_size")
                    if getattr(image, "n_frames", 1) != 1 or getattr(image, "is_animated", False):
                        raise Refusal("frames")
                    image.load()
                    mode = image.mode
                    if mode in ("I", "F") or mode.startswith("I;"):
                        raise Refusal("depth")
                    if mode in ("CMYK", "YCbCr", "LAB", "HSV"):
                        raise Refusal("color")
                    icc = image.info.get("icc_profile")
                    icc_digest = hashlib.sha256(icc).hexdigest() if isinstance(icc, bytes) else None
                    upright = ImageOps.exif_transpose(image)
                    alpha = (upright.mode in ("LA", "PA", "RGBA", "La", "RGBa")
                             or "transparency" in upright.info)
                    if alpha:
                        top = upright.convert("RGBA")
                        rgb = Image.alpha_composite(Image.new("RGBA", top.size, (255, 255, 255, 255)), top)
                        rgb = rgb.convert("RGB")
                    else:
                        rgb = upright.convert("RGB")
                    width, height = rgb.size
                    if not (MIN_EDGE <= width <= MAX_EDGE and MIN_EDGE <= height <= MAX_EDGE):
                        raise Refusal("image_size")
            except Refusal:
                raise
            except (Image.DecompressionBombError, Image.DecompressionBombWarning):
                raise Refusal("image_size") from None
            except Exception:  # noqa: BLE001 - every decoder failure, warning or damaged EXIF is one fixed refusal
                raise Refusal("unreadable") from None
    finally:
        Image.MAX_IMAGE_PIXELS = previous_limit
    return Picture(rgb, digest, len(data), alpha, icc_digest)


def load_picture(guard: Guard, text: object) -> tuple[Picture, os.stat_result]:
    data, status = read_inside(guard, text, MAX_IMAGE_BYTES)
    return decode(data), status


# ----------------------------------------------------------------------------------------------- measuring

def exceeds(changed: int, whole: int, limit_permille: int) -> bool:
    """Strictly above the limit; equal to the limit is fine. Integers only, so nothing is rounded."""
    return changed * 1000 > limit_permille * whole


def decide(edge_changed: int, edge_union: int, area_changed: int, area_total: int,
           edge_limit: int, area_limit: int) -> tuple[bool, bool, bool]:
    """(edges over the limit, area over the limit, shape change suspected).
    Edge lines moving is the main sign. Many pixels changing alone (a lighting or colour change) is not; it counts
    only together with more than half of the edge limit."""
    edge_over = edge_union > 0 and exceeds(edge_changed, edge_union, edge_limit)
    area_over = area_total > 0 and exceeds(area_changed, area_total, area_limit)
    half = edge_union > 0 and edge_changed * 2000 > edge_limit * edge_union
    return edge_over, area_over, edge_over or (area_over and half)


def _count(mask: Image.Image) -> int:
    return mask.histogram()[255]


def edge_level(histogram: list[int]) -> int:
    """The weakest edge strength that still counts as an edge, for ONE picture: a quarter of its strong edges (the
    99.99th percentile), but never below EDGE_FLOOR. A brightness or contrast change moves the strong edges and the
    level together, so the same lines are found again."""
    total = sum(histogram)
    running = 0
    strong = 0
    for value, count in enumerate(histogram):
        running += count
        if running * 10000 >= total * EDGE_PERCENTILE:
            strong = value
            break
    return max(EDGE_FLOOR, strong // EDGE_DIVISOR)


def _edges(rgb: Image.Image) -> Image.Image:
    """255 where the picture has an edge line. Every colour is filtered on its own (a Laplacian: a smooth ramp of
    light gives nothing), the strongest colour counts, the border row and column are cut off (not filtered)."""
    red, green, blue = rgb.filter(ImageFilter.FIND_EDGES).split()
    strongest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    width, height = strongest.size
    inner = strongest.crop((1, 1, width - 1, height - 1))
    level = edge_level(inner.histogram())
    return inner.point([255 if value > level else 0 for value in range(256)])


def measure(first: Image.Image, second: Image.Image) -> dict:
    """Counts only. `first` and `second` have the same size."""
    difference = ImageChops.difference(first, second)
    red, green, blue = difference.split()
    strongest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    changed_mask = strongest.point([255 if value > PIXEL_DELTA else 0 for value in range(256)])
    area_changed = _count(changed_mask)
    area_total = first.size[0] * first.size[1]
    del difference, red, green, blue, strongest, changed_mask
    edges_first, edges_second = _edges(first), _edges(second)
    near_first = edges_first.filter(ImageFilter.MaxFilter(3))
    near_second = edges_second.filter(ImageFilter.MaxFilter(3))
    only_first = ImageChops.subtract(edges_first, near_second)
    only_second = ImageChops.subtract(edges_second, near_first)
    edge_changed = _count(ImageChops.lighter(only_first, only_second))
    edge_union = _count(ImageChops.lighter(edges_first, edges_second))
    return {"edge_changed": edge_changed, "edge_union": edge_union,
            "area_changed": area_changed, "area_total": area_total}


def per_mille(changed: int, whole: int) -> int:
    return changed * 1000 // whole if whole else 0


def limit_argument(value: str) -> int:
    """A whole number 0..1000 written with digits only (per mille: 150 means 15 percent)."""
    if not re.fullmatch(r"[0-9]{1,4}", value) or int(value) > 1000:
        raise argparse.ArgumentTypeError("not a valid limit")
    return int(value)


def describe(picture: Picture) -> dict:
    return {"width": picture.size[0], "height": picture.size[1], "bytes": picture.size_bytes, "sha256": picture.digest}


def compare(guard: Guard, original: str, result: str, edge_limit: int, area_limit: int) -> tuple[dict, int]:
    first, first_status = load_picture(guard, original)
    second, second_status = load_picture(guard, result)
    if _same_file(first_status, second_status):
        raise Refusal("same_file")
    notes = []
    if first.icc != second.icc:
        notes.append("icc_differs")
    if first.alpha != second.alpha:
        notes.append("alpha_differs")
    report = {"tool": "retouch_check", "schema": SCHEMA, "command": "compare", "original": describe(first),
              "result": describe(second), "same_bytes": first.digest == second.digest, "notes": notes,
              "limits": {"edge_per_mille": edge_limit, "area_per_mille": area_limit, "pixel_delta": PIXEL_DELTA,
                         "edge_floor": EDGE_FLOOR, "edge_relative_divisor": EDGE_DIVISOR,
                         "edge_percentile": EDGE_PERCENTILE}}
    (fw, fh), (sw, sh) = first.size, second.size
    if (fw, fh) != (sw, sh):
        report.update(verdict="not_compared", reason="ratio_differs" if fw * sh != sw * fh else "size_differs",
                      metrics=None)
        return report, 3
    if report["same_bytes"]:
        counts = {"edge_changed": 0, "edge_union": 0, "area_changed": 0, "area_total": fw * fh}
    else:
        counts = measure(first.rgb, second.rgb)
    edge_over, area_over, suspected = decide(counts["edge_changed"], counts["edge_union"], counts["area_changed"],
                                             counts["area_total"], edge_limit, area_limit)
    report["metrics"] = {**counts, "edge_change_per_mille": per_mille(counts["edge_changed"], counts["edge_union"]),
                         "area_change_per_mille": per_mille(counts["area_changed"], counts["area_total"]),
                         "edge_over_limit": edge_over, "area_over_limit": area_over}
    report.update(verdict="shape_change_suspected" if suspected else "no_shape_change_found", reason=None)
    return report, 1 if suspected else 0


# ------------------------------------------------------------------------------------------------- batches

def parse_requests(data: bytes) -> list[dict]:
    """The request list: one fixed schema. Unknown or repeated keys, NaN, big numbers, deep nesting, an empty
    list, too many requests, a wrong ratio or an unsafe name are all the same refusal."""
    def pairs(items):
        keys = [key for key, _ in items]
        if len(set(keys)) != len(keys):
            raise Refusal("requests")
        return dict(items)

    def refuse_value(_text):
        raise Refusal("requests")

    def small_int(text):
        if len(text) > 6:
            raise Refusal("requests")
        return int(text)

    try:
        document = json.loads(data.decode("utf-8"), object_pairs_hook=pairs, parse_constant=refuse_value,
                              parse_float=refuse_value, parse_int=small_int)
    except Refusal:
        raise
    except (ValueError, RecursionError):
        raise Refusal("requests") from None
    if not isinstance(document, dict) or set(document) != {"version", "requests"}:
        raise Refusal("requests")
    if type(document["version"]) is not int or document["version"] != SCHEMA:
        raise Refusal("requests")
    requests = document["requests"]
    if not isinstance(requests, list) or not 1 <= len(requests) <= MAX_REQUESTS:
        raise Refusal("requests")
    names = set()
    for request in requests:
        if not isinstance(request, dict) or set(request) != {"name", "input", "ratio", "out_dir"}:
            raise Refusal("requests")
        if not all(isinstance(value, str) for value in request.values()):
            raise Refusal("requests")
        if not NAME.fullmatch(request["name"]) or request["ratio"] not in RATIOS:
            raise Refusal("requests")
        if request["name"] in names:
            raise Refusal("requests")
        names.add(request["name"])
        if len(request["input"]) > MAX_PATH_CHARS or len(request["out_dir"]) > MAX_PATH_CHARS:
            raise Refusal("requests")
    return requests


def ratio_fits(size: tuple[int, int], ratio: str) -> bool:
    """The picture ratio is within RATIO_TOLERANCE_PERCENT of the requested ratio (integers only)."""
    ratio_w, ratio_h = (int(part) for part in ratio.split(":"))
    width, height = size
    return abs(width * ratio_h - height * ratio_w) * 100 <= RATIO_TOLERANCE_PERCENT * height * ratio_w


class Facts:
    """What the paths of one request show, without reading any picture."""

    def __init__(self) -> None:
        self.codes: set[str] = set()
        self.input: Spot | None = None
        self.input_ident: tuple[int, int] | None = None
        self.output: Spot | None = None


def _keep_code(codes: set, refusal: Refusal, prefix: str) -> None:
    if refusal.code in FATAL:
        raise refusal
    codes.add(prefix + refusal.code)


def look(guard: Guard, request: dict) -> Facts:
    """The cheap, path-level facts of one request (read-only): where the input and the output folder are, by
    identity, whether the input is a plain file and whether the output folder exists and is empty."""
    facts = Facts()
    try:
        spot = guard.locate(split_relative(request["input"]))
        status = spot.final
        if status is None or not stat.S_ISREG(status.st_mode) or status.st_nlink != 1 or not status.st_ino:
            raise Refusal("not_file")
        facts.input, facts.input_ident = spot, _ident(status)
    except Refusal as refusal:
        _keep_code(facts.codes, refusal, "")
    try:
        spot = guard.locate(split_relative(request["out_dir"]))
        if spot.final is None:
            facts.output = spot
        elif not stat.S_ISDIR(spot.final.st_mode):
            facts.codes.add("out_not_directory")
        else:
            facts.output = spot
            guard.protected.add(spot.chain[-1])
            try:
                if guard.has_entries(spot):
                    facts.codes.add("out_not_empty")
            except OSError:
                facts.codes.add("out_unreadable")
    except Refusal as refusal:
        _keep_code(facts.codes, refusal, "out_")
    return facts


def inspect(guard: Guard, request: dict, facts: Facts) -> set[str]:
    """The heavy check of one request: the input picture is read (within the budget) and decoded, the ratio fits."""
    codes: set[str] = set()
    if facts.input is None:
        return codes
    try:
        data, _ = guard.read(facts.input, MAX_IMAGE_BYTES)
        if not ratio_fits(decode(data).size, request["ratio"]):
            codes.add("ratio_mismatch")
    except Refusal as refusal:
        _keep_code(codes, refusal, "")
    return codes


def below(inner_chain: tuple, inner_tail: tuple, outer_chain: tuple, outer_tail: tuple) -> bool:
    """True when the inner place is the outer place or lies inside it. Places are compared by the identities of
    their existing folders; only the parts that do not exist yet are compared by (case-folded) name."""
    count = len(outer_chain)
    if inner_chain[:count] != outer_chain:
        return False
    if len(inner_chain) == count:
        return inner_tail[:len(outer_tail)] == outer_tail
    return not outer_tail


def cross(all_facts: list[Facts]) -> list[set[str]]:
    """The constraints between requests, by identity: the same input, the same or overlapping output folders, an
    input inside any output folder (its own included)."""
    found: list[set[str]] = [set() for _ in all_facts]
    for first, one in enumerate(all_facts):
        for second, other in enumerate(all_facts):
            if one.input is not None and other.output is not None and below(
                    one.input.chain, (), other.output.chain, other.output.tail):
                found[first].add("input_inside_output")
                found[second].add("input_inside_output")
            if second <= first:
                continue
            if one.input_ident is not None and one.input_ident == other.input_ident:
                found[second].add("duplicate_input")
            if one.output is not None and other.output is not None:
                a, b = one.output, other.output
                if a.chain == b.chain and a.tail == b.tail:
                    found[second].add("duplicate_output")
                elif below(a.chain, a.tail, b.chain, b.tail) or below(b.chain, b.tail, a.chain, a.tail):
                    found[first].add("outputs_overlap")
                    found[second].add("outputs_overlap")
    return found


def preflight(guard: Guard, requests: list[dict]) -> tuple[dict, int]:
    """Look at ALL requests first (read-only). The batch is ready only when no request has a problem. The pictures
    are read within one budget; when it is used up the rest of the batch is not read."""
    guard.budget = Budget(MAX_BATCH_BYTES)
    facts = [look(guard, request) for request in requests]
    found = cross(facts)
    problems = []
    for index, request in enumerate(requests):
        codes = facts[index].codes | found[index] | inspect(guard, request, facts[index])
        if codes:
            problems.append({"request": index + 1, "codes": sorted(codes)})
    batch = ["batch_too_large"] if any("batch_too_large" in item["codes"] for item in problems) else []
    ready = not problems
    report = {"tool": "retouch_check", "schema": SCHEMA, "command": "preflight", "ready": ready,
              "requests": len(requests), "batch": batch, "problems": problems}
    return report, 0 if ready else 1


def run_steps(guard: Guard, requests: list[dict]) -> tuple[dict, int]:
    """Check only. First the whole batch; then, right before each step, EVERY path fact and cross-check again (by
    identity, like the gate) and the picture of that step. The first problem stops the walk (no retry). Nothing is
    generated, nothing is written, no folder is reserved. The step checks have a size budget of their own."""
    gate, _ = preflight(guard, requests)
    steps: list[dict] = []
    stopped = None
    codes: list[str] = []
    if not gate["ready"]:
        stopped = 0
        codes = sorted({code for item in gate["problems"] for code in item["codes"]} | set(gate["batch"]))
    else:
        guard.budget = Budget(MAX_BATCH_BYTES)
        for index, request in enumerate(requests, start=1):
            facts = [look(guard, other) for other in requests]
            now = facts[index - 1].codes | cross(facts)[index - 1]
            if not now:
                now = inspect(guard, request, facts[index - 1])
            if now:
                stopped, codes = index, sorted(now)
                break
            steps.append({"request": index, "state": "checked"})
    report = {"tool": "retouch_check", "schema": SCHEMA, "command": "run", "ok": stopped is None,
              "requests": len(requests), "steps": steps, "stopped_at": stopped, "codes": codes,
              "note": "checked only: nothing was generated and nothing was written"}
    return report, 0 if stopped is None else 1


# -------------------------------------------------------------------------------------------------- report

def publish_report(guard: Guard, text: str, payload: str) -> None:
    """Publish a NEW file without ever overwriting, inside a folder that is held open: write a hidden temporary file
    (created exclusively), then give it its final name with a hard link, which fails if the name exists. The final
    name never shows a partial report. A report is never put inside an output folder of the batch."""
    parts = split_relative(text)
    if not parts[-1].casefold().endswith(".json") or len(parts[-1]) <= 5:
        raise Refusal("report_path")
    try:
        if len(parts) == 1:
            parent, chain = guard.root, (guard.root.ident,)
        else:
            spot = guard.locate(parts[:-1])
            if spot.final is None or not stat.S_ISDIR(spot.final.st_mode):
                raise Refusal("report_path")
            parent, chain = guard.pin_child(spot.folder, spot.name, spot.final), spot.chain
    except Refusal as refusal:
        raise Refusal("report_path" if refusal.code not in FATAL else refusal.code) from None
    if any(item in guard.protected for item in chain):
        raise Refusal("report_in_output")
    if _lstat_in(parent, parts[-1]) is not None:
        raise Refusal("report_exists")
    temporary = f".retouch-{secrets.token_hex(8)}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    created = None
    try:
        descriptor = _open_in(parent, temporary, flags, 0o600)
        try:
            created = os.fstat(descriptor)
            with os.fdopen(descriptor, "wb", closefd=False) as handle:
                handle.write(payload.encode("ascii"))
                handle.flush()
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        try:
            _link_in(parent, temporary, parts[-1])
        except FileExistsError:
            raise Refusal("report_exists") from None
    except Refusal:
        raise
    except (OSError, ValueError):
        raise Refusal("report_failed") from None
    finally:
        if created is not None:
            try:
                left = _lstat_in(parent, temporary)
                if left is not None and _same_file(created, left):
                    _unlink_in(parent, temporary)
            except (OSError, Refusal):
                pass


# ----------------------------------------------------------------------------------------------- command line

EXAMPLES = """examples:
  retouch_check.py compare --original before.png --result after.png
  retouch_check.py compare --original before.png --result after.png --edge-limit 100 --report check.json
  retouch_check.py preflight --requests requests.json
  retouch_check.py run --requests requests.json

requests.json (version 1, every key is required, at most 50 requests):
  {"version": 1, "requests": [{"name": "view-a", "input": "in/a.png", "ratio": "16:9", "out_dir": "out/view-a"}]}
"""


def build_parser() -> argparse.ArgumentParser:
    parser = SafeParser(prog=PROGRAM_NAME, description=__doc__, epilog=EXAMPLES, allow_abbrev=False,
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True, parser_class=SafeParser)

    def common(sub: argparse.ArgumentParser) -> None:
        sub.add_argument("--root", default=".", help="the work folder (default: the current folder)")
        sub.add_argument("--report", help="also write the answer as a NEW .json file below the work folder")

    first = commands.add_parser("compare", help="compare an original with a result", allow_abbrev=False)
    common(first)
    first.add_argument("--original", required=True, help="the original picture (relative path)")
    first.add_argument("--result", required=True, help="the result picture (relative path)")
    first.add_argument("--edge-limit", type=limit_argument, default=DEFAULT_EDGE_LIMIT,
                       help="per mille 0..1000 of moved edge pixels allowed (default 150)")
    first.add_argument("--area-limit", type=limit_argument, default=DEFAULT_AREA_LIMIT,
                       help="per mille 0..1000 of changed pixels allowed (default 100)")
    for name, text in (("preflight", "check every request of a batch before anything starts"),
                       ("run", "walk a batch in order, check only, stop at the first problem")):
        sub = commands.add_parser(name, help=text, allow_abbrev=False)
        common(sub)
        sub.add_argument("--requests", required=True, help="the request list (relative path to a .json file)")
    return parser


def execute(args: argparse.Namespace) -> int:
    with Guard() as guard:
        guard.open_root(args.root)
        if args.command == "compare":
            report, code = compare(guard, args.original, args.result, args.edge_limit, args.area_limit)
        else:
            data, _ = read_inside(guard, args.requests, MAX_REQUEST_BYTES)
            requests = parse_requests(data)
            work = preflight if args.command == "preflight" else run_steps
            report, code = work(guard, requests)
        text = json.dumps(report, sort_keys=True)
        if args.report is not None:
            publish_report(guard, args.report, text + "\n")
    sys.stdout.write(text + "\n")
    sys.stdout.flush()
    return code


def main(argv: list[str] | None = None) -> int:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        try:
            return execute(build_parser().parse_args(argv))
        except Refusal as refusal:
            return refuse_exit(refusal.code)
        except KeyboardInterrupt:
            return refuse_exit("interrupted")
        except Exception:  # noqa: BLE001 - one fixed exit: no text of the failure can reach the screen
            return refuse_exit("internal")


if __name__ == "__main__":
    raise SystemExit(main())
