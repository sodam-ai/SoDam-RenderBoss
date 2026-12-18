#!/usr/bin/env python3
"""retouch_check.py: two read-only helpers for retouch work (nothing is generated, sent or changed).

  compare    Compare an original picture with a result of the same size and say whether the SHAPE may have changed
             (edge lines moved, many pixels changed). It is a hint for a person, never a proof.
  preflight  Check EVERY request of a batch before anything starts (input exists, ratio fits, output folder is
             empty and does not overlap another one). One wrong request means the whole batch is not ready.
  run        Walk the same batch in order, re-checking each request right before its step, and stop at the first
             problem (no retry). It only checks and records: no picture is made and no folder is created.

Everything is judged below one work folder (--root). Paths are short relative paths. The program writes nothing,
except a JSON report when --report is given (a new file, never an existing one).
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
MAX_BATCH_BYTES = 512 * 1024 * 1024  # all pictures of one batch together
MAX_PIXELS = 12_000_000
MIN_EDGE, MAX_EDGE = 8, 8192
MAX_REQUESTS = 50
MAX_REQUEST_BYTES = 256 * 1024
MAX_PATH_CHARS = 240
MAX_PART_CHARS = 100
RATIO_TOLERANCE_PERCENT = 2
ALLOWED_FORMATS = ("PNG", "JPEG", "WEBP")
PIXEL_DELTA = 24  # a pixel counts as changed above this difference (0..255) in any colour
EDGE_LEVEL = 32  # an edge pixel has an edge strength above this (0..255)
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
    "changed": "a file changed while it was being read",
    "too_large": "a file is larger than the size limit",
    "format": "a picture is not PNG, JPEG or WEBP",
    "unreadable": "a picture cannot be read completely",
    "image_size": "a picture is smaller or larger than the allowed size",
    "frames": "a picture has more than one frame (animation); it is not compared",
    "depth": "a picture has more than 8 bits per colour or is not a colour or grey picture; it is not compared",
    "color": "a picture uses a colour model that is not compared (CMYK and similar)",
    "same_file": "the original and the result are the same file",
    "requests": "the request list is not valid (version 1 with named requests is required)",
    "report_path": "the report path is not allowed (a new .json file in an existing folder below the work folder)",
    "report_exists": "the report file already exists; nothing was overwritten",
    "report_failed": "the report could not be written; nothing was left behind",
    "interrupted": "the run was interrupted",
    "internal": "the run failed for a reason that is not shown here",
}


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

def _link_like(status: os.stat_result) -> bool:
    """True for symbolic links and for Windows reparse points (directory junctions, mount points)."""
    return stat.S_ISLNK(status.st_mode) or bool(getattr(status, "st_file_attributes", 0) & 0x400)


def _same_file(first: os.stat_result, second: os.stat_result) -> bool:
    """Identity (device + index). A zero index means the system cannot tell: never the same."""
    return bool(first.st_ino) and os.path.samestat(first, second)


def _stat_or_none(path: str) -> os.stat_result | None:
    try:
        return os.stat(path)
    except (OSError, ValueError):
        return None


def _handle_location(descriptor: int) -> str | None:
    """The real path the OPEN file has (final path of the handle), or None when this system cannot tell."""
    try:
        if os.name == "nt":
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


def check_root(text: str) -> tuple[str, os.stat_result]:
    """The work folder and every folder above it must be real folders, not links or junctions."""
    if not isinstance(text, str) or not text or "\x00" in text:
        raise Refusal("root")
    try:
        path = os.path.abspath(text)
        current = path
        while True:
            status = os.lstat(current)
            if _link_like(status) or not stat.S_ISDIR(status.st_mode):
                raise Refusal("root")
            parent = os.path.dirname(current)
            if parent == current:
                break
            current = parent
        root_status = os.stat(path)
    except (OSError, ValueError):
        raise Refusal("root") from None
    if not root_status.st_ino:
        raise Refusal("root")
    return path, root_status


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


def walk(root: str, parts: list[str]) -> tuple[str, os.stat_result | None]:
    """Go down from the root one part at a time with lstat. A link or junction is refused. Returns the full path and
    the status of the last part, or None as the status when the path stops existing (a missing part)."""
    current = root
    status = None
    for index, part in enumerate(parts):
        current = os.path.join(current, part)
        try:
            status = os.lstat(current)
        except FileNotFoundError:
            return current, None
        except (OSError, ValueError):
            raise Refusal("not_file") from None
        if _link_like(status):
            raise Refusal("link")
        if index < len(parts) - 1 and not stat.S_ISDIR(status.st_mode):
            raise Refusal("not_file")
    return current, status


def read_inside(root: str, root_status: os.stat_result, text: object, limit: int) -> tuple[bytes, os.stat_result]:
    """Read one plain file below the work folder, at most `limit` bytes. The same boundary check is made before
    opening, on the open handle, and again after reading, so a path swapped in between is caught."""
    path, before = walk(root, split_relative(text))
    if before is None or not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not before.st_ino:
        raise Refusal("not_file")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        descriptor = os.open(path, flags)
    except (OSError, ValueError):
        raise Refusal("not_file") from None
    try:
        opened = os.fstat(descriptor)
        if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1 or not _same_file(before, opened):
            raise Refusal("changed")
        require_inside(descriptor, opened, root_status)
        with os.fdopen(descriptor, "rb", closefd=False) as handle:
            data = handle.read(limit + 1)
        if len(data) > limit:
            raise Refusal("too_large")
        after = os.lstat(path)
        again = os.fstat(descriptor)
        if (_link_like(after) or not _same_file(after, opened) or again.st_size != len(data)
                or again.st_mtime_ns != opened.st_mtime_ns):
            raise Refusal("changed")
        require_inside(descriptor, again, root_status)
    except (OSError, ValueError):
        raise Refusal("not_file") from None
    finally:
        os.close(descriptor)
    return data, opened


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


def load_picture(root: str, root_status: os.stat_result, text: object) -> tuple[Picture, os.stat_result]:
    data, status = read_inside(root, root_status, text, MAX_IMAGE_BYTES)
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


def _edges(rgb: Image.Image) -> Image.Image:
    """255 where the picture has an edge line (the border row and column are cut off: they are not filtered)."""
    grey = rgb.convert("L")
    filtered = grey.filter(ImageFilter.FIND_EDGES)
    width, height = filtered.size
    inner = filtered.crop((1, 1, width - 1, height - 1))
    return inner.point([255 if value > EDGE_LEVEL else 0 for value in range(256)])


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


def compare(root: str, root_status: os.stat_result, original: str, result: str,
            edge_limit: int, area_limit: int) -> tuple[dict, int]:
    first, first_status = load_picture(root, root_status, original)
    second, second_status = load_picture(root, root_status, result)
    if _same_file(first_status, second_status):
        raise Refusal("same_file")
    notes = []
    if first.icc != second.icc:
        notes.append("icc_differs")
    if first.alpha != second.alpha:
        notes.append("alpha_differs")
    report = {"tool": "retouch_check", "schema": SCHEMA, "command": "compare", "original": describe(first),
              "result": describe(second), "same_bytes": first.digest == second.digest, "notes": notes,
              "limits": {"edge_per_mille": edge_limit, "area_per_mille": area_limit,
                         "pixel_delta": PIXEL_DELTA, "edge_level": EDGE_LEVEL}}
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


def check_request(root: str, root_status: os.stat_result, request: dict) -> tuple[set, int, tuple | None, tuple | None]:
    """Everything that can be looked at for one request, read-only. Returns the problem codes, the number of picture
    bytes, the identity of the input file and of an existing output folder."""
    codes: set[str] = set()
    size_bytes = 0
    input_id = output_id = None
    try:
        picture, status = load_picture(root, root_status, request["input"])
        size_bytes = picture.size_bytes
        input_id = (status.st_dev, status.st_ino)
        if not ratio_fits(picture.size, request["ratio"]):
            codes.add("ratio_mismatch")
    except Refusal as refusal:
        codes.add(refusal.code)
    try:
        path, status = walk(root, split_relative(request["out_dir"]))
        if status is not None:
            if not stat.S_ISDIR(status.st_mode):
                codes.add("out_not_directory")
            else:
                output_id = (status.st_dev, status.st_ino)
                try:
                    with os.scandir(path) as entries:
                        if next(entries, None) is not None:
                            codes.add("out_not_empty")
                except OSError:
                    codes.add("out_unreadable")
    except Refusal as refusal:
        codes.add("out_" + refusal.code)
    return codes, size_bytes, input_id, output_id


def _key(text: str) -> tuple[str, ...]:
    return tuple(part.casefold() for part in text.replace("\\", "/").split("/"))


def _within(inner: tuple[str, ...], outer: tuple[str, ...]) -> bool:
    return inner[:len(outer)] == outer


def preflight(root: str, root_status: os.stat_result, requests: list[dict]) -> tuple[dict, int]:
    """Look at ALL requests first (read-only). The batch is ready only when no request has a problem."""
    problems: dict[int, set] = {}
    batch_bytes = 0
    seen_inputs: dict[tuple, int] = {}
    seen_outputs: dict[tuple, int] = {}
    keys = []
    for index, request in enumerate(requests, start=1):
        codes, size_bytes, input_id, output_id = check_request(root, root_status, request)
        batch_bytes += size_bytes
        if input_id is not None:
            if input_id in seen_inputs:
                codes.add("duplicate_input")
            seen_inputs.setdefault(input_id, index)
        if output_id is not None:
            if output_id in seen_outputs:
                codes.add("duplicate_output")
            seen_outputs.setdefault(output_id, index)
        try:
            keys.append((_key(request["input"]), _key(request["out_dir"])))
        except (ValueError, TypeError):
            keys.append(((), ()))
        problems[index] = codes
    for first in range(len(keys)):
        for second in range(len(keys)):
            if first == second:
                continue
            if keys[first][1] and keys[second][1] and _within(keys[first][1], keys[second][1]):
                problems[first + 1].add("outputs_overlap")
                problems[second + 1].add("outputs_overlap")
            if keys[first][0] and keys[second][1] and _within(keys[first][0], keys[second][1]):
                problems[first + 1].add("input_inside_output")
                problems[second + 1].add("input_inside_output")
    batch = ["batch_too_large"] if batch_bytes > MAX_BATCH_BYTES else []
    listed = [{"request": index, "codes": sorted(codes)} for index, codes in problems.items() if codes]
    ready = not listed and not batch
    report = {"tool": "retouch_check", "schema": SCHEMA, "command": "preflight", "ready": ready,
              "requests": len(requests), "batch": batch, "problems": listed}
    return report, 0 if ready else 1


def run_steps(root: str, root_status: os.stat_result, requests: list[dict]) -> tuple[dict, int]:
    """Check only. First the whole batch; then each request again right before its step. The first problem stops
    the walk (no retry). Nothing is generated, nothing is written, no folder is reserved."""
    gate, _ = preflight(root, root_status, requests)
    steps: list[dict] = []
    stopped = None
    codes: list[str] = []
    if not gate["ready"]:
        stopped = 0
        codes = sorted({code for item in gate["problems"] for code in item["codes"]} | set(gate["batch"]))
    else:
        for index, request in enumerate(requests, start=1):
            now, _, _, _ = check_request(root, root_status, request)
            if now:
                stopped, codes = index, sorted(now)
                break
            steps.append({"request": index, "state": "checked"})
    report = {"tool": "retouch_check", "schema": SCHEMA, "command": "run", "ok": stopped is None,
              "requests": len(requests), "steps": steps, "stopped_at": stopped, "codes": codes,
              "note": "checked only: nothing was generated and nothing was written"}
    return report, 0 if stopped is None else 1


# -------------------------------------------------------------------------------------------------- report

def publish_report(root: str, text: str, payload: str) -> None:
    """Publish a NEW file without ever overwriting: write a hidden temporary file next to it (created exclusively),
    then give it its final name with a hard link, which fails if the name exists. The final name never shows a
    partial report."""
    parts = split_relative(text)
    if not parts[-1].casefold().endswith(".json") or len(parts[-1]) <= 5:
        raise Refusal("report_path")
    try:
        parent, status = walk(root, parts[:-1]) if parts[:-1] else (root, os.lstat(root))
        if status is None or not stat.S_ISDIR(status.st_mode):
            raise Refusal("report_path")
    except Refusal as refusal:
        raise Refusal("report_path" if refusal.code != "report_path" else refusal.code) from None
    final = os.path.join(parent, parts[-1])
    if os.path.lexists(final):
        raise Refusal("report_exists")
    temporary = os.path.join(parent, f".retouch-{secrets.token_hex(8)}.tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    created = None
    try:
        descriptor = os.open(temporary, flags, 0o600)
        try:
            created = os.fstat(descriptor)
            with os.fdopen(descriptor, "wb", closefd=False) as handle:
                handle.write(payload.encode("ascii"))
                handle.flush()
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        try:
            os.link(temporary, final)
        except FileExistsError:
            raise Refusal("report_exists") from None
    except Refusal:
        raise
    except (OSError, ValueError):
        raise Refusal("report_failed") from None
    finally:
        if created is not None:
            try:
                if _same_file(created, os.lstat(temporary)):
                    os.unlink(temporary)
            except OSError:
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
    root, root_status = check_root(args.root)
    if args.command == "compare":
        report, code = compare(root, root_status, args.original, args.result, args.edge_limit, args.area_limit)
    else:
        data, _ = read_inside(root, root_status, args.requests, MAX_REQUEST_BYTES)
        requests = parse_requests(data)
        work = preflight if args.command == "preflight" else run_steps
        report, code = work(root, root_status, requests)
    text = json.dumps(report, sort_keys=True)
    if args.report is not None:
        publish_report(root, args.report, text + "\n")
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
