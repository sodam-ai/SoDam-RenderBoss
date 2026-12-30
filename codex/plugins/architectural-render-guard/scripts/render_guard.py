#!/usr/bin/env python3
"""Keyless architectural render workflow around Codex's built-in image tool.

The agent runs image_gen between --prepare and --finalize. This script never
contacts an image API, reads API keys, or invokes Gemini.
"""

from __future__ import annotations

import argparse
import array
import contextlib
import importlib.util
import io
import json
import math
import os
import re
import site
import stat
import subprocess
import sys
from pathlib import Path

SUMMARY_DEFAULT_LIMIT = 1000
SUMMARY_MAX_BYTES = 1_000_000
SUMMARY_LIMIT_DIGITS = 4300  # counted on the text of --limit, whatever int_max_str_digits is set to
SUMMARY_PLANNED_MAX = 1_000_000  # a planned count above this is not believable: counted as unknown, never summed
CLOSED_SET_HELP = ("-h", "--help")


def closed_set_refused(argv: list[str]) -> str | None:
    """Closed allow-lists read from the raw argument tokens, the same before and after Pillow is installed.
    With the exact token `--init` only `--init`, `--no-install` and `-h/--help` may appear. With `--summarize-sends`
    only `--summarize-sends <folder>`, `--limit <number>`, `--no-install` and `-h/--help` may appear (also in the
    `--flag=value` form). Anything else is returned (to be refused with exit code 2). `argv[0]` is the program."""
    tokens = list(argv[1:] if argv and not argv[0].startswith("-") else argv)
    if "--init" in tokens:
        return next((token for token in tokens if token not in ("--init", "--no-install", *CLOSED_SET_HELP)), None)
    if not summary_mode(tokens):  # also a mistyped prefix of the option: it is then refused as a token below
        return None
    expect_value = False
    for token in tokens:
        if expect_value:
            expect_value = False
            if token.startswith("--"):
                return token
            continue
        name, equals, _ = token.partition("=")
        if name in ("--summarize-sends", "--limit"):
            expect_value = not equals
        elif token not in ("--no-install", *CLOSED_SET_HELP):
            return token
    return None


REASON_CODES = ("too_large", "not_regular", "changed", "outside", "unconfirmed_location", "unconfirmed_file",
                "not_json", "not_object", "depth", "unreadable", "listing", "link", "other")


class ManifestProblem(ValueError):
    """Why one manifest file was not counted. Only a code from REASON_CODES: `unreadable[].reason` is always one of
    these codes, never the text of an exception (that text can hold a path)."""

    def __init__(self, code: str) -> None:
        assert code in REASON_CODES, code
        super().__init__(code)
        self.code = code


def reason_of(exc: BaseException) -> str:
    """The closed code for any exception met while reading one file; the exception text is never used."""
    if type(exc) is ManifestProblem:
        return exc.code
    if isinstance(exc, RecursionError):
        return "depth"
    if isinstance(exc, OSError):
        return "unreadable"
    return "other"


class SummaryRefusal(ValueError):
    """A fixed sentence written for the user by --summarize-sends. Only this class may have its text printed;
    every other exception in that mode is named by its type only, because system or library text can hold a path."""


SUMMARY_SYNTAX = ("--summarize-sends takes only: --summarize-sends FOLDER [--limit N] [--no-install] "
                  "(FOLDER must not be empty, N is a whole number of 1 or more); the values typed are not repeated here")


def summary_mode(argv: list[str]) -> bool:
    """True when ANY token is --summarize-sends or a prefix of it (`--su` and longer, with or without `=value`): a
    mistyped spelling counts as an attempt too. Abbreviations are never accepted (allow_abbrev=False), only refused."""
    for token in argv:
        name = token.partition("=")[0]
        if len(name) >= 4 and "--summarize-sends".startswith(name):
            return True
    return False


def summary_exit(prog: str = "render_guard.py") -> None:
    """The ONE exit for every refusal in --summarize-sends mode (syntax, closed list, missing Pillow): one fixed
    sentence on stderr and exit code 2. Nothing typed, no token and no value, is ever part of it."""
    print(f"{prog}: error: {SUMMARY_SYNTAX}", file=sys.stderr)
    raise SystemExit(2)


ARGUMENT_ERROR_FIXED = "the command line is not valid (the values typed are not repeated here); run with --help to see the options"
PROGRAM_NAME = "render_guard.py"


class SafeParser(argparse.ArgumentParser):
    """An argument error of this program never repeats anything the user typed, in any mode. The text that argparse
    made is thrown away (it echoes tokens, values, quoted pieces, choices and prefixes in too many shapes to clean
    afterwards); what is printed comes from this code only: one fixed sentence and the option names the parser knows.
    Exit code 2. In --summarize-sends mode the fixed sentence is the more exact one of summary_exit.
    `refuse(text)` is for text this code wrote itself (a fixed sentence, or the cause of a failed run)."""

    def error(self, message: str):
        if summary_mode(sys.argv):
            summary_exit(PROGRAM_NAME)
        names = " ".join(sorted(self._option_string_actions))
        print(f"{PROGRAM_NAME}: error: {ARGUMENT_ERROR_FIXED}\n{PROGRAM_NAME}: options: {names}", file=sys.stderr)
        raise SystemExit(2)

    def refuse(self, message: str):
        super().error(message)


def folder_argument(value: str) -> Path:
    """The folder given to --summarize-sends: an empty or blank value is refused before it can become `.`."""
    if not value.strip():
        raise argparse.ArgumentTypeError("a folder is required (the value is empty)")
    return Path(value)


def _link_like(status: os.stat_result) -> bool:
    """True for symbolic links and for Windows reparse points (directory junctions, mount points)."""
    return stat.S_ISLNK(status.st_mode) or bool(getattr(status, "st_file_attributes", 0) & 0x400)


def _handle_location(descriptor: int) -> str | None:
    """The raw path the OPEN file really has (final path of the handle), or None when this system cannot tell."""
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


def _same_file(first: os.stat_result, second: os.stat_result) -> bool:
    """File identity (device + index), never a path string. A zero index means the system cannot tell: not the same."""
    return bool(first.st_ino) and os.path.samestat(first, second)


def _stat_or_none(path: str) -> os.stat_result | None:
    """os.stat that answers None instead of raising: some Python versions raise WinError 161 above an extended UNC share."""
    try:
        return os.stat(path)
    except (OSError, ValueError):
        return None


def _require_inside(descriptor: int, opened: os.stat_result, root_status: os.stat_result) -> None:
    """The open file must have the folder (by identity) among its parents; no path text is ever compared.
    Walking up ends at a drive or share root, or at the first parent the system cannot stat: the folder was not reached."""
    location = _handle_location(descriptor)
    if location is None:
        raise ManifestProblem("unconfirmed_location")
    if not opened.st_ino or not root_status.st_ino:
        raise ManifestProblem("unconfirmed_file")
    named = _stat_or_none(location)
    if named is None:
        raise ManifestProblem("unconfirmed_location")
    if not _same_file(named, opened):
        raise ManifestProblem("changed")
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
    raise ManifestProblem("outside")


def limit_argument(value: str) -> int:
    """`--limit`: the digits are counted here, so the answer does not depend on Python's int_max_str_digits setting."""
    digits = value.strip().lstrip("+-")
    if len(digits) > SUMMARY_LIMIT_DIGITS:
        raise argparse.ArgumentTypeError(f"the number has more than {SUMMARY_LIMIT_DIGITS} digits")
    try:
        return int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("the value must be a whole number") from None


def _read_manifest(path: str, root_status: os.stat_result) -> bytes:
    """Open one file without following a link, check on the OPEN handle that it is a regular file inside the root,
    and read at most SUMMARY_MAX_BYTES + 1 bytes. Raises OSError/ValueError with a short reason."""
    before = os.lstat(path)
    if _link_like(before) or not stat.S_ISREG(before.st_mode):
        raise ManifestProblem("not_regular")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    descriptor = os.open(path, flags)
    try:
        opened = os.fstat(descriptor)
        if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(before, opened):
            raise ManifestProblem("changed")
        _require_inside(descriptor, opened, root_status)
        with os.fdopen(descriptor, "rb", closefd=False) as handle:
            data = handle.read(SUMMARY_MAX_BYTES + 1)
    finally:
        os.close(descriptor)
    if len(data) > SUMMARY_MAX_BYTES:
        raise ManifestProblem("too_large")
    return data


def summarize_sends(folder: Path, limit: int | None = None) -> dict:
    """Read-only: add up `external_sends` of the *manifest*.json files below a folder. Nothing is sent, created, run
    or changed. Links and junctions below the folder are not followed, every file is checked on its open handle and
    read with a size cap, and anything not read is listed; `complete` is false when the numbers may be partial."""
    limit = SUMMARY_DEFAULT_LIMIT if limit is None else limit
    if limit < 1:
        raise SummaryRefusal("--limit must be 1 or more")
    if not str(folder).strip():
        raise SummaryRefusal("--summarize-sends needs a folder (the value is empty)")
    given = Path(folder)
    try:
        if _link_like(os.lstat(given)) or not given.is_dir():
            raise ValueError
    except (OSError, ValueError):
        raise SummaryRefusal("--summarize-sends needs an existing folder (not a link)") from None
    root = os.path.realpath(given)  # links above the folder are resolved once; everything below must stay inside
    try:
        root_status = os.stat(root)
    except (OSError, ValueError):  # the system message would repeat the path that was typed
        raise SummaryRefusal("--summarize-sends cannot read the identity of the folder; check that it exists and can be opened, then try again") from None
    if not root_status.st_ino:
        raise SummaryRefusal("--summarize-sends cannot tell this folder apart from others on this file system")
    unreadable: list[dict] = []
    walk_problems = 0

    def walk_error(error: OSError) -> None:
        nonlocal walk_problems
        walk_problems += 1
        name = getattr(error, "filename", None)
        try:
            shown = os.path.relpath(name, root).replace(os.sep, "/")
        except (TypeError, ValueError):
            shown = "(a folder)"
        if shown.startswith(".."):
            shown = "(a folder)"
        unreadable.append({"file": shown, "reason": "listing"})

    found: list[str] = []
    total_found = 0
    for current, directories, files in os.walk(root, followlinks=False, onerror=walk_error):
        kept = []
        for name in sorted(directories):
            try:
                linked = _link_like(os.lstat(os.path.join(current, name)))
            except OSError as exc:
                walk_error(exc)
                continue
            if linked:
                walk_problems += 1
                shown = os.path.relpath(os.path.join(current, name), root).replace(os.sep, "/")
                unreadable.append({"file": shown, "reason": "link"})
            else:
                kept.append(name)
        directories[:] = kept
        for name in sorted(files):
            if name.lower().endswith(".json") and "manifest" in name.lower():
                total_found += 1
                if len(found) < limit:
                    found.append(os.path.join(current, name))
    counts = {"manifest_count": 0, "planned_total": 0, "planned_unknown_count": 0, "actual_unknown_count": 0,
              "actual_other_count": 0, "no_record_count": 0}
    for path in found:
        relative = os.path.relpath(path, root).replace(os.sep, "/")
        try:
            raw = _read_manifest(path, root_status)
        except Exception as exc:  # noqa: BLE001 - mapped to a closed code; the text is never used
            unreadable.append({"file": relative, "reason": reason_of(exc)})
            continue
        try:
            data = json.loads(raw.decode("utf-8-sig"))
        except RecursionError:
            unreadable.append({"file": relative, "reason": "depth"})
            continue
        except Exception:  # noqa: BLE001 - bad bytes, bad JSON, huge numbers, memory: all "not_json"
            unreadable.append({"file": relative, "reason": "not_json"})
            continue
        if not isinstance(data, dict):
            unreadable.append({"file": relative, "reason": "not_object"})
            continue
        counts["manifest_count"] += 1
        record = data.get("external_sends")
        if not isinstance(record, dict):
            counts["no_record_count"] += 1
            continue
        planned = record.get("planned")
        if type(planned) is int and 0 <= planned <= SUMMARY_PLANNED_MAX:
            counts["planned_total"] += planned
        else:
            counts["planned_unknown_count"] += 1
        counts["actual_unknown_count" if record.get("actual") == "unknown" else "actual_other_count"] += 1
    warnings = []
    if total_found > limit:
        warnings.append(f"limit reached: {total_found} manifest files found, only the first {limit} found were read")
    if walk_problems:
        warnings.append(f"{walk_problems} folder(s) could not be listed or were links; their manifests are not counted")
    complete = not warnings and not unreadable  # unreadable files are listed; their numbers are left out
    return {"ok": True, "read_only": True, "complete": complete,
            "basis": "planned numbers come from --prepare; they are not evidence of what was sent",
            **counts, "manifests_found": total_found, "limit": limit, "unreadable": unreadable, "warnings": warnings}


def ensure_pillow(argv: list[str] | None = None, module: str = "PIL") -> None:
    """Make Pillow importable, or stop with one short message (never a traceback).

    `--init` may install it for the user. That same run must then be able to import it: on a brand-new Python
    the user's package folder does not exist when Python starts, so it is not on sys.path until it is added here.
    """
    argv = sys.argv if argv is None else argv
    if importlib.util.find_spec(module) is not None:
        return
    refused = closed_set_refused(argv)
    if refused is not None:
        if summary_mode(argv):
            summary_exit()
        print(f"error: {ARGUMENT_ERROR_FIXED}", file=sys.stderr)
        raise SystemExit(2)
    if "--init" not in argv or "--no-install" in argv or any(token in CLOSED_SET_HELP for token in argv):
        raise SystemExit("Pillow is missing. Run --init to install it, or install requirements.txt.")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--user", "Pillow>=10,<13"])
    except (subprocess.CalledProcessError, OSError) as exc:
        reason = (f"pip exited with code {exc.returncode}" if isinstance(exc, subprocess.CalledProcessError)
                  else str(exc))
        raise SystemExit(f"Pillow could not be installed automatically ({reason}). "
                         "Install it yourself with: python -m pip install -r requirements.txt") from exc
    user_site = site.getusersitepackages()
    if user_site not in sys.path and Path(user_site).is_dir():
        site.addsitedir(user_site)
    importlib.invalidate_caches()
    if importlib.util.find_spec(module) is None:
        raise SystemExit("Pillow was installed, but this run cannot see it yet. Run the same command again.")


ensure_pillow()
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

try:
    from . import builtin_guard, send_copy
except ImportError:
    import builtin_guard
    import send_copy


PREVIEW_EDGE = 960
PREVIEW_QUALITY = 72


class Written(tuple):
    """Claim of a file this run has started to write: only its identity (device and file number) is kept, because a
    failed write leaves the size and time unknown. Cleanup then removes that very file and nothing else."""


def remove_claimed(path: Path, claim: object) -> None:
    if isinstance(claim, Written):
        try:
            if os.path.samestat(claim[0], path.lstat()):
                path.unlink()
        except FileNotFoundError:
            pass
        except OSError:
            print(f"warning: could not check or remove {path}", file=sys.stderr)
    else:
        builtin_guard.remove_if_unchanged(path, claim)


def write_claimed(path: Path, claims: dict, data: bytes) -> None:
    """Write `data` into a claimed output with one write on one open file.

    The file is opened once and identified through that open file; the identity is kept before the write, so any
    failure afterwards (write, flush, a later check) removes only this same file and a retry stays possible.
    """
    created, claims[path] = claims[path], None  # until the file is identified, a failure must not remove anything
    with path.open("r+b") as handle:
        info = os.fstat(handle.fileno())
        if not builtin_guard.same_output(created, info):
            raise OSError(f"Cannot identify claimed output: {path}")
        claims[path] = Written((info,))
        handle.write(data)
        handle.flush()
        claims[path] = os.fstat(handle.fileno())


def encoded(image: Image.Image, fmt: str, **options: object) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, fmt, **options)
    return buffer.getvalue()


def preview(path: Path, out_dir: Path, name: str, edge: int, quality: int, claimed: dict | None = None) -> Path:
    if edge < 128 or not 20 <= quality <= 95:
        raise ValueError("Preview edge must be >= 128 and JPEG quality must be 20..95")
    destination = out_dir / "_previews" / f"{name}_preview.jpg"
    if os.path.lexists(destination) and claimed is None:  # a dangling link too
        raise ValueError(f"Preview already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(path) as file:
        image = ImageOps.exif_transpose(file)
        image.thumbnail((edge, edge), Image.Resampling.LANCZOS)
        if image.mode in {"RGBA", "LA"} or "transparency" in image.info:
            image = Image.alpha_composite(
                Image.new("RGBA", image.size, "white"), image.convert("RGBA")
            ).convert("RGB")
        else:
            image = image.convert("RGB")
        image.info.clear()  # a JPEG comment would go into the preview with its words
        data = encoded(image, "JPEG", quality=quality, optimize=True)
        if claimed is None:  # taken "only if absent" here too: a file that appeared meanwhile is not written over
            with claimed_outputs([destination]) as own:
                write_claimed(destination, own, data)
        else:
            write_claimed(destination, claimed, data)
    return destination.resolve()


@contextlib.contextmanager
def claimed_outputs(claim: list):
    """Take the output files exclusively before writing them; if the block does not finish, remove only
    what this run took, so the same job can be retried.

    Each path in `claim` is created with "only if absent", so a file (or link) that appeared meanwhile, for
    example from a second finalize of the same job, is refused and never touched. The first path acts as the
    lock for the job, which is why it is removed last. A link whose target is missing needs its own check:
    Windows lets "only if absent" through it and creates the file at the far end.
    """
    refused = ValueError("Output, manifest or preview already exists; use a new --attempt")
    mine = {}
    try:
        for path in claim:
            if os.path.lexists(path):
                raise refused
            try:
                with path.open("xb") as handle:
                    mine[path] = os.fstat(handle.fileno())
            except FileExistsError as exc:
                raise refused from exc
        yield mine
    except BaseException:
        for path in reversed(mine):
            remove_claimed(path, mine[path])
        raise


def validate_mask(mask: Path, primary: Path) -> None:
    with Image.open(mask) as file:
        if file.mode != "RGBA":
            raise ValueError("Mask must be RGBA: transparent pixels are editable")
        if file.size != builtin_guard.dimensions(primary):
            raise ValueError("Mask dimensions must match the primary image")


MASK_RING_PX = 12  # protected pixels this close to the editable area are the colour samples
MASK_MAX_OFFSET = 32  # a sample that differs more in any channel is a moved or new thing, not a colour shift
MASK_MIN_USABLE = 0.5  # with a smaller share of usable samples the colours are left as generated


def grown(lit: Image.Image, radius: int) -> Image.Image:
    """A 0/255 picture grown by `radius` pixels: small box blurs, so any lit pixel in a window lights its centre."""
    for step in [3] * (radius // 3) + [radius % 3]:
        if step:
            lit = lit.filter(ImageFilter.BoxBlur(step)).point(lambda value: 255 if value else 0)
    return lit


def colour_shift(original: Image.Image, generated: Image.Image, sample: Image.Image) -> list:
    """Per RGB band, what to add to and subtract from `generated` so it matches `original` at the sample pixels:
    means over small cells, cells with few or no samples filled smoothly from coarser levels, then enlarged.
    Every value is a weighted mean of sample differences, so it stays within MASK_MAX_OFFSET."""
    width, height = original.size
    cell = max(4, math.ceil(max(width, height) / 512))
    grid = ((width + cell - 1) // cell, (height + cell - 1) // cell)
    areas = [min(cell, width - x * cell) * min(cell, height - y * cell) for y in range(grid[1]) for x in range(grid[0])]
    nothing = Image.new("L", original.size)

    def cell_sums(layer: Image.Image) -> list[float]:
        means = array.array("f")
        for top in range(0, height, cell * 16):  # in strips: a float copy of the whole picture is four times its size
            strip = layer.crop((0, top, width, min(height, top + cell * 16)))
            means.frombytes(strip.convert("F").reduce(cell).tobytes())
        return [mean * area for mean, area in zip(means, areas)]

    counts = [total / 255 for total in cell_sums(sample)]
    shifts = []
    for first, second in zip(original.split(), generated.split()):
        more, less = (cell_sums(Image.composite(ImageChops.subtract(a, b), nothing, sample))
                      for a, b in ((first, second), (second, first)))
        levels = [(grid, counts, [plus - minus for plus, minus in zip(more, less)])]
        while levels[-1][0] != (1, 1):
            (wide, high), count, total = levels[-1]
            size = ((wide + 1) // 2, (high + 1) // 2)
            joined = [[0.0] * (size[0] * size[1]) for _ in range(2)]
            for index, (number, value) in enumerate(zip(count, total)):
                target = index // wide // 2 * size[0] + index % wide // 2
                joined[0][target] += number
                joined[1][target] += value
            levels.append((size, joined[0], joined[1]))
        values, previous = [0.0], (1, 1)
        for size, count, total in reversed(levels):
            coarse = Image.frombytes("F", previous, array.array("f", values).tobytes())
            filled = array.array("f", coarse.resize(size, Image.Resampling.BILINEAR).tobytes())
            values = [value + min(1.0, number / (cell * 2)) * (summed / number - value) if number else value
                      for value, number, summed in zip(filled, count, total)]
            previous = size
        shifts.append(tuple(
            Image.frombytes("L", grid, bytes(int(max(0.0, sign * value) + 0.5) for value in values))
            .resize((grid[0] * cell, grid[1] * cell), Image.Resampling.BILINEAR).crop((0, 0, width, height))
            for sign in (1, -1)))
    return shifts


def blend_masked(primary: Image.Image, generated: Image.Image, alpha: Image.Image) -> tuple[Image.Image, dict]:
    """Put the editable area of `generated` into `primary` (RGBA pictures of one size; mask alpha 255 = protected).

    Fully protected pixels keep the original bytes. Inside the editable area the generated colours are first shifted
    to match the protected pixels around it, and the outermost few pixels are mixed with the original."""
    report = {"color_match": "skipped", "usable_share": None, "max_correction": 0, "inward_px": 0}
    editable = alpha.point(lambda value: 0 if value == 255 else 255)
    area = editable.getbbox()
    if not area or alpha.getextrema()[1] < 255:  # no edit, or nothing around it to match or to mix with
        return Image.composite(generated, primary, ImageOps.invert(alpha)), report

    # Only the editable area and a margin around it can change, so only that part is worked on.
    width = max(2, min(12, round(max(primary.size) / 500)))  # of the inward ramp, from the whole picture
    margin = MASK_RING_PX + 1  # holds the sample band and is wider than the ramp
    box = (max(0, area[0] - margin), max(0, area[1] - margin),
           min(primary.width, area[2] + margin), min(primary.height, area[3] + margin))
    result = primary.copy()
    result.paste(blend_part(primary.crop(box), generated.crop(box), alpha.crop(box), width, report), box[:2])
    return result, report


def blend_part(primary: Image.Image, generated: Image.Image, alpha: Image.Image, width: int, report: dict) -> Image.Image:
    """The colour match and the inward ramp on a part that has both protected and editable pixels; fills `report`."""
    weight = ImageOps.invert(alpha)
    protected = alpha.point(lambda value: 255 if value == 255 else 0)
    editable = ImageOps.invert(protected)
    original_rgb, generated_rgb = primary.convert("RGB"), generated.convert("RGB")
    ring = ImageChops.darker(grown(editable, MASK_RING_PX), protected)
    red, green, blue = ImageChops.difference(original_rgb, generated_rgb).split()
    close = ImageChops.lighter(ImageChops.lighter(red, green), blue).point(
        lambda value: 255 if value <= MASK_MAX_OFFSET else 0)
    sample = ImageChops.darker(ring, close)
    usable = sample.histogram()[255] / ring.histogram()[255]
    report["usable_share"] = int(usable * 1000) / 1000  # rounded down: a skipped share never reads as the limit
    if usable >= MASK_MIN_USABLE:
        bands = list(generated.split())
        nothing = Image.new("L", primary.size)
        for index, (up, down) in enumerate(colour_shift(original_rgb, generated_rgb, sample)):
            bands[index] = ImageChops.subtract(ImageChops.add(bands[index], up), down)
            report["max_correction"] = max(report["max_correction"], *(
                Image.composite(layer, nothing, editable).getextrema()[1] for layer in (up, down)))
        generated = Image.merge("RGBA", bands)
        report["color_match"] = "applied"

    # Inward ramp: an editable pixel d pixels from the protected area takes d/(width+1) of the generated picture.
    # A part thinner than twice the width has no inside left, so it is not mixed at all, also where it joins a wide part.
    ramp = Image.new("L", primary.size, 255)
    ramp.paste(0, mask=protected)
    reached = protected
    for distance in range(1, width + 1):
        wider = grown(reached, 1)
        ramp.paste(round(255 * distance / (width + 1)), mask=ImageChops.subtract(wider, reached))
        reached = wider
    inside = grown(ImageOps.invert(reached), width)  # not wider: it would reach into a thin part next to the inside
    ramp.paste(255, mask=ImageOps.invert(inside))
    report["inward_px"] = width
    return Image.composite(generated, primary, ImageChops.darker(weight, ramp))


def send_copies(args: argparse.Namespace) -> dict:
    """--send-copy: copies to look at or attach before --prepare. Only writes files; nothing is sent."""
    if not args.image:
        raise ValueError("--send-copy requires --image")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", args.prefix):
        raise ValueError("--prefix must contain only letters, digits, underscores, or hyphens")
    folder = args.out_dir / f"{args.prefix}_send"
    send_copy.refuse_existing(folder)
    copies = send_copy.make_copies(args.image, args.mask)
    if args.mask:
        validate_mask(args.mask, args.image[0])
    sent = send_copy.write_copies(folder, copies)
    count = len(args.image)
    return {"send_images": sent[:count], "send_mask": sent[count] if args.mask else None, "ok": True}


def prepare(args: argparse.Namespace) -> dict:
    if args.attempt < 1:
        raise ValueError("--attempt must be >= 1")
    if not args.no_preview and (args.preview_max_edge < 128 or not 20 <= args.preview_quality <= 95):
        raise ValueError("Preview edge must be >= 128 and JPEG quality must be 20..95")
    if args.mask:
        if not args.image:
            raise ValueError("--mask requires --image")
        validate_mask(args.mask, args.image[0])
        requested_size = builtin_guard.parse_pixel_size(args.size)
        if requested_size and requested_size != builtin_guard.dimensions(args.image[0]):
            raise ValueError("Masked local compositing keeps primary-image dimensions; --size must match the primary image")
    original_prefix = args.prefix
    if not args.no_preview:
        for index in range(1, len(args.image) + 1):
            path = (args.out_dir / "_previews" /
                    f"{original_prefix}_attempt{args.attempt}_input{index}_preview.jpg")
            if os.path.lexists(path):
                raise ValueError(
                    f"Preview already exists: {path}; use a new --attempt or --prefix"
                )
    # made in memory first: when a picture cannot be copied without its hidden information, nothing is written
    send_dir = args.out_dir / f"{original_prefix}_attempt{args.attempt}_send"
    send_copy.refuse_existing(send_dir)
    given = [*args.image, *([args.mask] if args.mask else [])]
    copies = send_copy.make_copies(args.image, args.mask) if all(path.is_file() for path in given) else []
    args.prefix = f"{original_prefix}_attempt{args.attempt}"
    try:
        result = builtin_guard.prepare(args)
    finally:
        args.prefix = original_prefix
    job_path = Path(result["job_file"])
    job = json.loads(job_path.read_text(encoding="utf-8"))
    # builtin_guard has just created these two "only if absent": kept by identity, so only these files are removed
    own = {path: Written((path.lstat(),)) for path in (job_path, Path(job["prompt_file"]))}
    preview_names = [] if args.no_preview else [
        f"{original_prefix}_attempt{args.attempt}_input{index}" for index in range(1, len(args.image) + 1)]
    preview_paths = [args.out_dir / "_previews" / f"{name}_preview.jpg" for name in preview_names]
    made: dict = {}
    try:
        sent = send_copy.write_copies(send_dir, copies, made)
        job["send_images"] = sent[:len(args.image)]
        job["send_mask"] = sent[len(args.image)] if args.mask else None
        attach = sent
        job["send_files"] = send_copy.fingerprints(sent, copies)  # every file that may be attached
        job["attempt"] = args.attempt
        job["input_previews"] = {}
        if preview_paths:
            preview_paths[0].parent.mkdir(parents=True, exist_ok=True)
        with claimed_outputs(preview_paths) as claims:  # "only if absent": another run's preview is never taken
            for index, (path, name) in enumerate(zip(args.image, preview_names), 1):
                item = preview(path, args.out_dir, name, args.preview_max_edge, args.preview_quality, claimed=claims)
                job["input_previews"][f"image_{index}"] = str(item)
            job["tool_call"] = {
                "tool": "Codex built-in image_gen",
                "prompt_file": job["prompt_file"],
                "referenced_image_paths": attach,  # files made by this run, never the originals
                "transparent_background": False,
            }
            job_path.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
    except BaseException:  # what this run made goes, so the same --attempt can be used again; nothing else does
        for path, claim in own.items():
            remove_claimed(path, claim)
        send_copy.remove_copies(made)
        raise
    return {"job_file": str(job_path), **job}


SIZE_METHOD = "output fitted inside the original size; aspect ratio kept, never stretched"


def comparison_image(generated: Image.Image, original: tuple[int, int]) -> Image.Image:
    """The output scaled to fit inside the original's size on gray, marked so nobody takes it for the real result."""
    width, height = original
    scale = min(width / generated.width, height / generated.height)
    fitted = generated.resize((max(1, round(generated.width * scale)), max(1, round(generated.height * scale))),
                              Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", original, (128, 128, 128, 255))
    left, top = (width - fitted.width) // 2, (height - fitted.height) // 2
    canvas.alpha_composite(fitted.convert("RGBA"), (left, top))
    draw = ImageDraw.Draw(canvas)
    if fitted.size != original:
        draw.rectangle((left, top, left + fitted.width - 1, top + fitted.height - 1), outline=(255, 0, 0, 255), width=3)
    draw.text((8, 8), f"COMPARE ONLY, FITTED NOT STRETCHED: output {generated.width}x{generated.height} in original {width}x{height}",
              fill=(255, 255, 0, 255))
    return canvas.convert("RGB")


# Edition fact: whether the file given to --finalize is the generator's own result. The Antigravity flow restores the
# original size first (unpad), so there the generator's real size is unknown unless --generated-size reports it.
OUTPUT_FILE_IS_RAW = True


def source_comparison(job: dict, generated_size: tuple[int, int] | None, final_size: tuple[int, int], basis: str) -> dict | None:
    """Sizes kept apart: the original, what the generator produced (None = unknown) and what is finally saved."""
    if not job["images"]:
        return None
    original = builtin_guard.dimensions(Path(job["images"][0]))
    known = generated_size is not None
    return {"original_size": list(original),
            "generated_size": list(generated_size) if known else "unknown",
            "generated_size_basis": basis,
            "final_size": list(final_size),
            "aspect_ratio_difference_pct": round((generated_size[0] / generated_size[1]) / (original[0] / original[1]) * 100 - 100, 2) if known else "unknown",
            "size_differs": generated_size != original if known else "unknown",
            "compare_file": None, "method": SIZE_METHOD}


def finalize(args: argparse.Namespace) -> dict:
    job = builtin_guard.parse_job(args.job.read_text(encoding="utf-8"))
    if not isinstance(job, dict):
        raise TypeError("Job file must contain a JSON object")
    for field in ("mode", "images", "mask_reference", "target_aspect_ratio",
                  "requested_resolution", "prompt_file"):
        if field not in job:
            raise ValueError(f"Job file is missing required field: {field}")
    if job["mode"] not in ("generation", "edit"):
        raise ValueError("Job file has an invalid mode")
    if not isinstance(job["images"], list) or not all(
        isinstance(path, str) for path in job["images"]
    ):
        raise ValueError("Job file images must be a list of paths")
    if job["mode"] == "edit" and not job["images"]:
        raise ValueError("Edit job must include a primary image")
    if job["mask_reference"] is not None and (
        not isinstance(job["mask_reference"], str) or not job["images"]
    ):
        raise ValueError("Job file mask requires a primary image path")
    if job["target_aspect_ratio"] not in builtin_guard.RATIOS:
        raise ValueError("Job file has an invalid target aspect ratio")
    if job["requested_resolution"] not in ("native", "1K", "2K"):
        raise ValueError("Job file has an invalid requested resolution")
    if not isinstance(job["prompt_file"], str):
        raise TypeError("Job file prompt path must be a string")
    builtin_guard.check_job_place(job, args.job)
    builtin_guard.validate_references(job)
    if "photo_style" in job and job["photo_style"] not in builtin_guard.PHOTO_STYLES:
        raise ValueError("Job file has an invalid photo style")
    requested_size = job.get("requested_size")
    if requested_size is not None and (
        not isinstance(requested_size, list) or len(requested_size) != 2 or
        any(type(edge) is not int or edge <= 0 for edge in requested_size)
    ):
        raise ValueError("Job file requested size must contain two positive integers")
    for image_path in job["images"]:
        source = Path(image_path)
        if not source.is_file():
            raise ValueError(f"Input image does not exist: {source}; "
                             "run --prepare again with its current path and a new --attempt")
        builtin_guard.dimensions(source)
    if not args.output.is_file():
        raise ValueError(
            f"Built-in image output does not exist: {args.output}; "
            "pass the actual saved image file with --output"
        )
    destination = args.job.with_name(args.job.stem.removesuffix("_job") + "_gpt.png")
    manifest_path = args.job.with_name(args.job.stem.removesuffix("_job") + "_manifest.json")
    if destination.exists() or manifest_path.exists():
        raise ValueError(
            "Output or manifest already exists; run --prepare with a new --attempt and pass the new --job"
        )
    compare_target = destination.with_name(destination.stem.removesuffix("_gpt") + "_compare.png")
    preview_target = (destination.parent / "_previews" /
                      f"{destination.stem}_preview.jpg")
    if not args.no_preview and preview_target.exists():
        raise ValueError(
            f"Preview already exists: {preview_target}; "
            "run --prepare with a new --attempt (or --prefix) and pass the new --job"
        )
    with Image.open(args.output) as file:
        generated = ImageOps.exif_transpose(file).convert("RGBA")
    raw_size = generated.size
    compare_source = generated  # what the generator drew, before any local mask compositing
    reported = builtin_guard.parse_pixel_size(getattr(args, "generated_size", None))
    generated_image = getattr(args, "generated_image", None)
    if generated_image is not None:
        if not generated_image.is_file():
            raise ValueError(f"--generated-image does not exist: {generated_image}")
        with Image.open(generated_image) as file:
            compare_source = ImageOps.exif_transpose(file).convert("RGBA")
        if reported and reported != compare_source.size:
            raise ValueError("--generated-size does not match --generated-image; give only the image")
        generated_size, size_basis = compare_source.size, "generated_image"
    elif reported:
        generated_size, size_basis = reported, "reported"
    elif OUTPUT_FILE_IS_RAW:
        generated_size, size_basis = raw_size, "output_file"
    else:
        generated_size, size_basis = None, "unknown"
    mask_applied = False
    if job.get("mask_reference"):
        primary_path = Path(job["images"][0])
        mask_path = Path(job["mask_reference"])
        validate_mask(mask_path, primary_path)
        with Image.open(primary_path) as file:
            primary = ImageOps.exif_transpose(file).convert("RGBA")
        if abs(math.log((raw_size[0] / raw_size[1]) /
                        (primary.width / primary.height))) > 0.03:
            raise ValueError("Masked edit output aspect ratio differs from the primary image")
        with Image.open(mask_path) as file:
            alpha = file.getchannel("A")
        generated = generated.resize(primary.size, Image.Resampling.LANCZOS)
        generated, mask_blend = blend_masked(primary, generated, alpha)
        mask_applied = True
        if mask_blend["color_match"] == "skipped" and mask_blend["usable_share"] is not None:
            print(f"Warning: colour matching skipped: only {round(mask_blend['usable_share'] * 1000) // 10}% of the pixels around the "
                  "mask are close to the original. Look at the edit boundary.", file=sys.stderr)
    comparison = source_comparison(job, generated_size, generated.size, size_basis)
    if comparison and generated_image is not None:
        comparison["generated_image"] = str(generated_image.resolve())
    need_compare = bool(comparison and comparison["size_differs"] is True and
                        (generated_image is not None or generated_size == raw_size))
    if comparison and comparison["size_differs"] is False and size_basis == "reported":
        comparison["compare_note"] = (
            "sizes match only as reported with --generated-size, not checked against the generator's file; "
            "if the picture was padded or restored before saving, pass --generated-image (the generator's own PNG)")
    if comparison and not need_compare and comparison["size_differs"] is not False:
        comparison["compare_note"] = (
            "compare file not made: the generated size is unknown; pass --generated-image (the generator's own PNG, "
            "before any restore)" if generated_size is None else
            "compare file not made: generated image not provided; pass --generated-image (the generator's own PNG, "
            "before any restore)")
    if not args.no_preview:
        preview_target.parent.mkdir(parents=True, exist_ok=True)
    with claimed_outputs([destination, manifest_path] + ([compare_target] if need_compare else []) +
                         ([] if args.no_preview else [preview_target])) as claims:
        write_claimed(destination, claims, encoded(generated, "PNG"))
        if need_compare:
            write_claimed(compare_target, claims, encoded(comparison_image(compare_source, tuple(comparison["original_size"])), "PNG"))
            comparison["compare_file"] = str(compare_target.resolve())
        width, height = generated.size
        ratio = job["target_aspect_ratio"]
        ratio_pass = abs(math.log((width / height) / builtin_guard.expected_ratio(job))) <= 0.03
        size_pass = list(raw_size) == requested_size if requested_size else None
        result_preview = None
        preview_error = None
        if not args.no_preview:
            try:
                result_preview = preview(destination, destination.parent, destination.stem,
                                         args.preview_max_edge, args.preview_quality, claimed=claims)
            except (ValueError, OSError) as exc:
                preview_error = str(exc)
                remove_claimed(preview_target, claims.pop(preview_target))
        engine = builtin_guard.resolve_engine(job, getattr(args, "engine", None), "Codex built-in image_gen")
        if engine == "Codex built-in image_gen tool":  # the job default keeps its old manifest name
            engine = "Codex built-in image_gen"
        manifest = {
            "mode": job["mode"],
            "input_images": job["images"],
            "primary_image": job["images"][0] if job["images"] else None,
            "mask": job["mask_reference"],
            **({"references": job["references"]} if job.get("references") else {}),
            **({"photo_style": job["photo_style"]} if "photo_style" in job else {}),
            **({"user_avoid": job["user_avoid"]} if "user_avoid" in job else {}),
            "attempt": job.get("attempt", 1),
            "engine": engine,
            "api_key_required": False,
            "output_geometry": {"aspect_ratio": ratio,
                                "resolution_requested": job["requested_resolution"],
                                "resolution_guaranteed": False,
                                "requested_size": requested_size,
                                "reference_size": job.get("reference_size"),
                                "selection_reason": job.get("geometry_selection_reason")},
            "raw_output_dimensions": {"width": raw_size[0], "height": raw_size[1]},
            "output_dimensions": {"gpt": {"width": width, "height": height}},
            "aspect_ratio_pass": ratio_pass,
            "requested_size_pass": size_pass,
            "mask_applied_locally": mask_applied,
            **({"mask_blend": mask_blend} if mask_applied else {}),
            "prompt_file": job["prompt_file"],
            "prompt": builtin_guard.prompt_record(job["prompt_file"], args.job.parent),
            "external_sends": builtin_guard.external_sends_record(job),
            **({"source_comparison": comparison,
                "result_smaller_than_source": builtin_guard.smaller_than_source(
                    comparison["original_size"], generated_size, generated.size)} if comparison else {}),
            "outputs": {"gpt": str(destination.resolve())},
            "previews": {"gpt": str(result_preview)} if result_preview else {},
            "errors": (["Output aspect ratio differs from target"] if not ratio_pass else []) +
                      (["Output pixel size differs from explicit --size"] if size_pass is False else []) +
                      ([f"Preview failed: {preview_error}"] if preview_error else []),
            "semantic_review": "pending_visual_inspection",
        }
        write_claimed(manifest_path, claims, json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))
    return {"manifest_file": str(manifest_path.resolve()), **manifest}


def run_summary(parser: argparse.ArgumentParser, args: argparse.Namespace) -> dict:
    """Run --summarize-sends. Exit 2 with a fixed sentence (SummaryRefusal) or with the error type only; nothing
    the user typed, and no system text, is ever printed on this path."""
    try:
        return summarize_sends(args.summarize_sends, args.limit)
    except SummaryRefusal as exc:
        parser.exit(2, f"{parser.prog}: error: {exc}\n")
    except Exception as exc:  # noqa: BLE001 - every other failure is named by type only
        parser.exit(2, f"{parser.prog}: error: --summarize-sends failed ({type(exc).__name__}); "
                       "check that the folder exists and can be read, then try again\n")


def next_step(exc: BaseException) -> str:
    """One thing to do after a system error whose own text does not say it."""
    if isinstance(exc, PermissionError):
        return ("\nNext: check that you may open and write that path and that no other program is holding it, "
                "or choose another folder, then run the same command again.")
    if isinstance(exc, FileNotFoundError):
        return "\nNext: check that the drive, folder and file in that path exist, then run the same command again."
    return ""


def main() -> int:
    parser = SafeParser(description=__doc__, allow_abbrev=False)
    actions = parser.add_mutually_exclusive_group(required=True)
    for name in ("init", "list-formats", "preview-only", "prepare", "finalize", "check-job", "send-copy"):
        actions.add_argument(f"--{name}", action="store_true")
    actions.add_argument("--summarize-sends", type=folder_argument, metavar="FOLDER", help="Read-only: add up external_sends of the *manifest*.json files below FOLDER")
    parser.add_argument("--limit", type=limit_argument, default=None, help="With --summarize-sends: read at most this many manifest files (default 1000); more only adds a warning")
    parser.add_argument("--image", type=Path, nargs="+", default=[])
    parser.add_argument("--mask", type=Path)
    parser.add_argument("--prompt", default="")
    parser.add_argument("--locked-subject", default="")
    parser.add_argument("--space", choices=("interior", "exterior"), default=None, help="With --prepare only. interior: keep the walls, windows, doors, columns, ceiling, camera view and large furniture; materials, small things and people may change (with --photo-style, its rules about furniture and things apply instead). exterior, or leaving it out: the wording for the outside of a building")
    parser.add_argument("--photo-style", choices=builtin_guard.PHOTO_STYLES, default=None, help="With --prepare and --image only. How image 1 becomes a photograph, chosen by the user (no default). All are requests the generator may not follow, so check the result. keep_objects: no object is moved, added or removed. photo_first: furniture and fixtures in the same design and no new objects; fine details of small things, the window view, sky and reflections may differ. real_products: place, size, count and kind of things are kept; plain shapes are redrawn as real products")
    parser.add_argument("--style", default="")
    parser.add_argument("--edit-area", default="")
    parser.add_argument("--keep-text", default="")
    parser.add_argument("--extra", default="")
    parser.add_argument("--avoid", default="")
    for name, text in (("role", "purpose of one reference image (lighting, mood, material; color means material): " + ", ".join(builtin_guard.REFERENCE_ROLES)),
                       ("take", "what to take from that reference (optional)"),
                       ("avoid", "what not to copy from that reference (optional)"),
                       ("source", "where that reference came from (optional, default: the unconfirmed marker)"),
                       ("license", "usage terms of that reference (optional, default: the unconfirmed marker)")):
        parser.add_argument(f"--ref-{name}", action="append", default=[], help=f"Repeat once per reference image, in order: {text}")
    parser.add_argument("--aspect-ratio", choices=("auto", *builtin_guard.RATIOS), default="auto")
    parser.add_argument("--resolution", choices=("native", "1K", "2K"), default="2K")
    parser.add_argument("--size", default=None, help="Original GPT pixel-size override; checked after built-in generation, not guaranteed")
    parser.add_argument("--out-dir", type=Path, default=Path("outputs/architectural-render-guard"))
    parser.add_argument("--prefix", default="render_guard")
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--preview-max-edge", type=int, default=PREVIEW_EDGE)
    parser.add_argument("--preview-quality", type=int, default=PREVIEW_QUALITY)
    parser.add_argument("--no-preview", action="store_true")
    parser.add_argument("--job", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--engine", default=None, help="Name of the tool that drew the picture, recorded in the job (--prepare) or manifest (--finalize); unknown when not given")
    parser.add_argument("--generated-size", default=None, help="WIDTHxHEIGHT the generator itself produced, before any restore to the original size (the Antigravity unpad step prints it); used for the size comparison")
    parser.add_argument("--generated-image", type=Path, default=None, help="The generator's own PNG before any restore to the original size (for the Antigravity flow: the file given to unpad); its size and picture are used for the size comparison")
    parser.add_argument("--landmarks", type=Path, help="Optional text file, one landmark per line: name: x=12.5%%, y=40%% (percent of image 1); kept fixed in the edit instruction")
    parser.add_argument("--no-install", action="store_true")
    refused = closed_set_refused(sys.argv)
    if refused is not None:
        parser.error("")  # the text is thrown away: a fixed sentence (summary mode: its own)
    args = parser.parse_args()
    if args.limit is not None and args.summarize_sends is None:
        parser.refuse("--limit is only for --summarize-sends")
    if args.space is not None and not args.prepare:
        parser.refuse("--space is only for --prepare")
    if args.photo_style is not None and not args.prepare:
        parser.refuse("--photo-style is only for --prepare")
    try:
        if args.summarize_sends is not None:
            result = run_summary(parser, args)
        elif args.init:
            skill_present = (Path(__file__).resolve().parents[1] /
                             "skills/architectural-render-guard/SKILL.md").is_file()
            result = {"skill_file_exists": skill_present,
                      "pillow_available": True, "api_key_required": False,
                      "image_gen_check": "Agent must confirm built-in image_gen availability",
                      "ok": skill_present}
        elif args.list_formats:
            result = {"default": {"resolution_requested": "2K", "aspect_ratio": "16:9"},
                      "aspect_ratios": list(builtin_guard.RATIOS),
                      "resolutions_requested": ["1K", "2K"],
                      "original_gpt_reference_dimensions": {
                          level: {ratio: f"{width}x{height}"
                                  for ratio, (width, height) in sizes.items()}
                          for level, sizes in builtin_guard.OUTPUT_DIMENSIONS.items()},
                      "native_output_size_guaranteed": False}
        elif args.preview_only:
            if not args.image:
                raise ValueError("--preview-only requires --image")
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", args.prefix):
                raise ValueError("--prefix must contain only letters, digits, underscores, or hyphens")
            if args.preview_max_edge < 128 or not 20 <= args.preview_quality <= 95:
                raise ValueError("Preview edge must be >= 128 and JPEG quality must be 20..95")
            size = builtin_guard.parse_pixel_size(args.size)
            if size:
                builtin_guard.validate_gpt_size(*size)
            for index, path in enumerate(args.image, 1):
                builtin_guard.dimensions(path)
                preview_path = (args.out_dir / "_previews" /
                                f"{args.prefix}_input{index}_preview.jpg")
                if os.path.lexists(preview_path):
                    raise ValueError(
                        f"Preview already exists: {preview_path}; choose a new --prefix or --out-dir"
                    )
            source_size = builtin_guard.dimensions(args.image[0])
            ratio = (args.aspect_ratio if args.aspect_ratio != "auto" else
                     builtin_guard.nearest_ratio(*(size or source_size)))
            if size and args.aspect_ratio != "auto" and builtin_guard.nearest_ratio(*size) != ratio:
                raise ValueError("--size and --aspect-ratio describe different output proportions")
            result = {
                "previews": {str(path): str(preview(path, args.out_dir,
                    f"{args.prefix}_input{i}", args.preview_max_edge,
                    args.preview_quality)) for i, path in enumerate(args.image, 1)},
                "output_geometry": {
                    "source_width": source_size[0], "source_height": source_size[1],
                    "aspect_ratio": ratio, "resolution_requested": args.resolution,
                    "requested_size": list(size) if size else None,
                    "reference_size": list(builtin_guard.OUTPUT_DIMENSIONS[args.resolution][ratio])
                        if args.resolution in builtin_guard.OUTPUT_DIMENSIONS else None,
                    "native_output_size_guaranteed": False,
                },
            }
        elif args.send_copy:
            result = send_copies(args)
        elif args.check_job:
            if not args.job:
                raise ValueError("--check-job requires --job")
            job = builtin_guard.parse_job(args.job.read_text(encoding="utf-8"))
            if not isinstance(job, dict):
                raise TypeError("Job file must contain a JSON object")
            builtin_guard.check_job_place(job, args.job)
            send_copy.check_job_copies(job, args.job)  # the last check before the pictures are handed over
            result = {"ok": True}
        elif args.prepare:
            result = prepare(args)
        else:
            if not args.job or not args.output:
                raise ValueError("--finalize requires --job and --output")
            result = finalize(args)
    except (ValueError, OSError, TypeError, json.JSONDecodeError,
            Image.DecompressionBombError) as exc:
        parser.refuse(str(exc) + next_step(exc))  # the cause of a failed run of another mode: run output, not an argument error
    builtin_guard.emit_json(result)
    return 0 if (not result.get("errors") and result.get("aspect_ratio_pass", True) and
                 result.get("requested_size_pass") is not False and
                 result.get("ok", True)) else 2


if __name__ == "__main__":
    raise SystemExit(main())
