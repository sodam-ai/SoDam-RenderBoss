#!/usr/bin/env python3
"""Keyless architectural render workflow for SoDam RenderBoss (Claude Code edition).

A picture is drawn by the tool the user chose (Codex, Antigravity or the ComfyUI connector) between --prepare
and --finalize. This script never contacts an image API, reads API keys, or
invokes Gemini.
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
import subprocess
import sys
from pathlib import Path

PREVIEW_EDGE = 960
PREVIEW_QUALITY = 72


def build_parser(guard: object = None) -> argparse.ArgumentParser:
    """The one command-line definition. `guard` (builtin_guard) is only needed for the choice lists, so the same
    parser can also run before Pillow is installed. Abbreviated option names are not accepted."""
    roles = guard.REFERENCE_ROLES if guard else ()
    ratios = guard.RATIOS if guard else None
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    actions = parser.add_mutually_exclusive_group(required=True)
    for name in ("init", "list-formats", "preview-only", "prepare", "finalize", "print-agy-handoff", "check-job", "send-copy"):
        actions.add_argument(f"--{name}", action="store_true")
    parser.add_argument("--image", type=Path, nargs="+", default=[])
    parser.add_argument("--mask", type=Path)
    parser.add_argument("--prompt", default="")
    parser.add_argument("--locked-subject", default="")
    parser.add_argument("--space", choices=("interior", "exterior"), default=None, help="With --prepare only. interior: keep the walls, windows, doors, columns, ceiling, camera view and large furniture; materials, small things and people may change (with --photo-style, its rules about furniture and things apply instead). exterior, or leaving it out: the wording for the outside of a building")
    parser.add_argument("--photo-style", choices=guard.PHOTO_STYLES if guard else None, default=None, help="With --prepare and --image only. How image 1 becomes a photograph, chosen by the user (no default). All are requests the generator may not follow, so check the result. keep_objects: no object is moved, added or removed. photo_first: furniture and fixtures in the same design and no new objects; fine details of small things, the window view, sky and reflections may differ. real_products: place, size, count and kind of things are kept; plain shapes are redrawn as real products")
    parser.add_argument("--style", default="")
    parser.add_argument("--edit-area", default="")
    parser.add_argument("--keep-text", default="")
    parser.add_argument("--extra", default="")
    parser.add_argument("--avoid", default="")
    for name, text in (("role", "purpose of one reference image (lighting, mood, material; color means material): " + ", ".join(roles)),
                       ("take", "what to take from that reference (optional)"),
                       ("avoid", "what not to copy from that reference (optional)"),
                       ("source", "where that reference came from (optional, default: the unconfirmed marker)"),
                       ("license", "usage terms of that reference (optional, default: the unconfirmed marker)")):
        parser.add_argument(f"--ref-{name}", action="append", default=[], help=f"Repeat once per reference image, in order: {text}")
    parser.add_argument("--aspect-ratio", choices=("auto", *ratios) if ratios else None, default="auto")
    parser.add_argument("--resolution", choices=("native", "1K", "2K"), default="2K")
    parser.add_argument("--size", default=None, help="Pixel-size override (original GPT syntax); checked after generation, not guaranteed")
    parser.add_argument("--out-dir", type=Path, default=Path("outputs/renderboss"))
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
    return parser


INIT_ALLOWED_TOKENS = ("--init", "--no-install", "-h", "--help")


def init_tokens_refused(argv: list[str]) -> str | None:
    """The closed allow-list for --init, read from the raw argument tokens (the same check before and after Pillow
    is installed). When the exact token `--init` is present, only `--init`, `--no-install` and `-h/--help` may
    appear; any other token (option, `--x=y`, value or positional, also one equal to a default) is refused."""
    if "--init" not in argv:
        return None
    return next((token for token in argv if token not in INIT_ALLOWED_TOKENS), None)


def parse_arguments(argv: list[str], guard: object = None) -> tuple[argparse.ArgumentParser, argparse.Namespace]:
    """Parse once, the same way before and after Pillow is installed (see init_tokens_refused)."""
    parser = build_parser(guard)
    refused = init_tokens_refused(argv)
    if refused is not None:
        parser.error(f"argument {refused}: not allowed with argument --init (only --no-install may follow it)")
    return parser, parser.parse_args(argv)


def ensure_pillow(argv: list[str] | None = None, module: str = "PIL") -> None:
    """Make Pillow importable, or stop with one short message (never a traceback).

    `--init` may install it for the user. That same run must then be able to import it: on a brand-new Python
    the user's package folder does not exist when Python starts, so it is not on sys.path until it is added here.
    """
    argv = sys.argv if argv is None else argv
    if importlib.util.find_spec(module) is not None:
        return
    # One parse, before anything is installed: argparse decides the combination of options. Only a valid --init
    # without --no-install may install; every other path (including a refused combination) never starts pip.
    _, args = parse_arguments(argv[1:])
    if not args.init or args.no_install:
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
    from . import agy_ratio, builtin_guard, send_copy
except ImportError:
    import agy_ratio
    import builtin_guard
    import send_copy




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
    extra, pad = [], None  # an edit attaches a padded picture: made here, from the checked copy of image 1
    if args.image and copies:
        try:
            padded, pad = agy_ratio.pad_bytes(copies[0][1], args.image[0])
        except agy_ratio.UsageError as exc:
            raise ValueError(str(exc)) from exc
        extra = [("input_padded.png", padded),
                 ("input_padded.pad.json", (json.dumps(pad, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))]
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
        sent = send_copy.write_copies(send_dir, [*copies, *extra], made)
        job["send_images"] = sent[:len(args.image)]
        job["send_mask"] = sent[len(args.image)] if args.mask else None
        handed = sent[:len(copies)]  # every file that may be attached; the .pad.json is only read by unpad
        attach = handed
        if extra:
            job["send_padded"], job["pad"] = sent[len(copies)], pad
            handed = sent[:len(copies) + 1]
            attach = [job["send_padded"], *job["send_images"][1:]]
        job["send_files"] = send_copy.fingerprints(handed, [*copies, *extra][:len(handed)])
        job["attempt"] = args.attempt
        job["input_previews"] = {}
        if preview_paths:
            preview_paths[0].parent.mkdir(parents=True, exist_ok=True)
        with claimed_outputs(preview_paths) as claims:  # "only if absent": another run's preview is never taken
            for index, (path, name) in enumerate(zip(args.image, preview_names), 1):
                item = preview(path, args.out_dir, name, args.preview_max_edge, args.preview_quality, claimed=claims)
                job["input_previews"][f"image_{index}"] = str(item)
            job["tool_call"] = {
                "tool": "SoDam RenderBoss image job (drawn by the tool the user chose)",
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
OUTPUT_FILE_IS_RAW = False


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
            f"Generated image output does not exist: {args.output}; "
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
        manifest = {
            "mode": job["mode"],
            "input_images": job["images"],
            "primary_image": job["images"][0] if job["images"] else None,
            "mask": job["mask_reference"],
            **({"references": job["references"]} if job.get("references") else {}),
            **({"photo_style": job["photo_style"]} if "photo_style" in job else {}),
            **({"user_avoid": job["user_avoid"]} if "user_avoid" in job else {}),
            "attempt": job.get("attempt", 1),
            "engine": builtin_guard.resolve_engine(job, getattr(args, "engine", None)),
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


def quoted(value: object) -> str:
    """Text for the agy chat: double quotes, so Korean and spaced paths stay in one piece."""
    text = str(value)
    if any(ch in text for ch in '"\r\n\0'):
        raise ValueError(f"Cannot print a safe command for this path (quote or line break in it): {text!r}")
    return f'"{text}"'


def ps(value: object) -> str:
    """One word for Windows PowerShell: single quotes are literal there, so $ and backticks are not interpreted.

    A single quote inside is written twice. PowerShell also treats the curly single quotes as quotes, so they are doubled too.
    """
    text = str(value)
    if any(ch in text for ch in '"\r\n\0'):
        raise ValueError(f"Cannot print a safe command for this path (quote or line break in it): {text!r}")
    for ch in "'\u2018\u2019\u201a\u201b":
        text = text.replace(ch, ch * 2)
    return f"'{text}'"


def check_before_handover(job: dict, job_path: Path) -> list[str]:
    """The last local check before anything is handed over or generated; returns what to attach.

    The listed pictures, and for an edit also the note unpad needs to restore the result. The note is not attached.
    """
    editing = job.get("mode") == "edit" and bool(job.get("images"))
    attach = send_copy.check_job_copies(job, job_path, needs_padded=editing)
    if editing:
        try:
            agy_ratio.check_pad_info(Path(attach[0]).with_suffix(".pad.json"), job.get("pad"))
        except agy_ratio.UsageError as exc:
            raise ValueError("The pictures of this job cannot be handed over: input_padded.pad.json, which unpad needs "
                             "to restore the result, is missing, unreadable or not this job's. Do not generate for "
                             "this job. Run --prepare again with a new --attempt (or --prefix) and use the new "
                             "--job.") from exc
    return attach


def agy_handoff(args: argparse.Namespace) -> dict:
    """Only describes what the user does next. It never starts agy or any other program and never sends anything."""
    if not args.job:
        raise ValueError("--print-agy-handoff requires --job")
    job = builtin_guard.parse_job(args.job.read_text(encoding="utf-8"))
    if not isinstance(job, dict) or not isinstance(job.get("prompt_file"), str) or not isinstance(job.get("images"), list) \
            or job.get("mode") not in ("generation", "edit") or not all(isinstance(item, str) for item in job["images"]) \
            or job.get("target_aspect_ratio") not in builtin_guard.AGY_SUPPORTED_RATIOS:
        raise ValueError("Job file is not a RenderBoss job (needs mode, images, a supported target_aspect_ratio and prompt_file)")
    builtin_guard.check_job_place(job, args.job)
    job_path = args.job.resolve()
    folder = job_path.parent
    base = job_path.name[:-len("_job.json")] if job_path.name.endswith("_job.json") else job_path.stem
    images = job["images"]
    editing = job["mode"] == "edit" and bool(images)
    ratio = job["target_aspect_ratio"]
    raw = folder / f"{base}_agy_raw.png"
    result = folder / f"{base}_agy_result.png"
    final = result if editing else raw
    me = Path(__file__).resolve()
    ratio_tool = me.with_name("agy_ratio.py")
    mask = job.get("mask_reference")
    # attached in the agy chat: only the files --prepare made and listed with their hashes, never the originals
    attach = check_before_handover(job, args.job)
    padded = Path(attach[0]) if editing else None  # its name says nothing about the work
    references = attach[1:]
    if editing:
        pad_info = padded.with_suffix(".pad.json")
        pad = job.get("pad")
        if isinstance(pad, dict) and pad.get("ratio_name") in builtin_guard.AGY_SUPPORTED_RATIOS:
            ratio = pad["ratio_name"]  # the canvas of the padded picture
    # Every command is given twice: as one Windows PowerShell line (single quotes, literal) and as an argument list.
    commands: list[dict] = []

    def add(name: str, argv: list[str]) -> None:
        commands.append({"name": name, "powershell": "python " + " ".join(
            item if item.startswith("--") or item in ("unpad", "check") else ps(item) for item in argv[1:]), "argv": argv})

    if editing:
        add("unpad", ["python", str(ratio_tool), "unpad", "--result", str(raw), "--pad-info", str(pad_info), "--out", str(result)])
        add("check", ["python", str(ratio_tool), "check", "--original", images[0], "--candidate", str(result),
                      *(["--mask", mask] if isinstance(mask, str) else [])])
        add("finalize", ["python", str(me), "--finalize", "--job", str(job_path), "--output", str(result), "--generated-image", str(raw)])
        sources = (f"1번 이미지는 패딩한 원본 {quoted(padded)}" +
                   "".join(f", {number}번 이미지는 참고 {quoted(path)}" for number, path in enumerate(references, 2)))
        conditions = (f"비율은 {ratio}, same framing, no zoom, no crop, no shift, keep the gray borders "
                      "(같은 구도, 확대·자르기·이동 금지, 회색 여백 유지).")
    else:
        add("finalize", ["python", str(me), "--finalize", "--job", str(job_path), "--output", str(raw)])
        sources = "원본 이미지 없이 새로 그리기"
        conditions = f"비율은 {ratio}."
    paste = (f"{quoted(job['prompt_file'])} 파일의 지시문을 그대로 따라 이미지를 정확히 1장만 만들어 주세요. "
             f"{sources}. {conditions} 결과는 {quoted(raw)} 로 저장해 주세요.")
    steps: list[str] = []
    steps.append(f"터미널(Windows PowerShell)에서 `Set-Location -LiteralPath {ps(folder)}` 로 작업 폴더에 간 뒤 직접 `agy` 를 실행해 대화형 화면을 엽니다(이 도구는 agy 를 실행하지 않습니다).")
    steps.append("'붙여넣을 문장'을 붙여 넣습니다. 그림은 그 문장에 적힌 파일만 첨부합니다(준비 때 만들어 작업 JSON 에 올린 것). agy 가 도구 사용 승인을 물으면 화면에서 직접 한 번 승인합니다. 이 도구는 승인을 대신 누르지 않고, 승인 우회 옵션도 쓰지 않습니다.")
    if editing:
        steps.append("결과가 저장되면 명령 'unpad' 로 원래 크기로 복원합니다. 종료코드 3이면 이미지 도구가 비율을 지키지 않은 것이니 finalize 하지 말고 사용자에게 알린 뒤 다시 생성합니다.")
        steps.append("명령 'check' 로 정렬을 확인합니다." + (" 마스크를 썼고 종료코드가 4(정렬 실패)이면 finalize 하지 말고 사용자에게 결과를 보여 주고 다시 생성할지 정합니다." if mask else ""))
    steps.append("명령 'finalize' 를 실행합니다(비율·기록 검수). 결과는 눈으로 확인하기 전까지 semantic_review: pending_visual_inspection 입니다.")
    return {"agy_handoff": {
        "runs_agy": False,
        "shell": "Windows PowerShell (single quotes keep $ and backticks literal; the argv lists work in any shell)",
        "work_folder": str(folder),
        "open_command": "agy",
        "paste_text": paste,
        "input_file": str(padded) if editing else None,
        "generated_file": str(raw),
        "final_file": str(final),
        "commands": commands,
        "finalize_command": commands[-1]["powershell"],
        "finalize_argv": commands[-1]["argv"],
        "approval": "사용자가 agy 화면에서 생성 1건을 한 번 승인합니다",
        "steps": [f"{number}. {text}" for number, text in enumerate(steps, 1)],
    }, "ok": True}


def next_step(exc: BaseException) -> str:
    """One thing to do after a system error whose own text does not say it."""
    if isinstance(exc, PermissionError):
        return ("\nNext: check that you may open and write that path and that no other program is holding it, "
                "or choose another folder, then run the same command again.")
    if isinstance(exc, FileNotFoundError):
        return "\nNext: check that the drive, folder and file in that path exist, then run the same command again."
    return ""


def main() -> int:
    parser, args = parse_arguments(sys.argv[1:], builtin_guard)
    if args.space is not None and not args.prepare:
        parser.error("--space is only for --prepare")
    if args.photo_style is not None and not args.prepare:
        parser.error("--photo-style is only for --prepare")
    try:
        if args.init:
            skill_present = (Path(__file__).resolve().parents[1] /
                             "skills/renderboss/SKILL.md").is_file()
            result = {"skill_file_exists": skill_present,
                      "pillow_available": True, "api_key_required": False,
                      "backend_check": "Agent must settle with the user which tool draws the picture before starting it",
                      "ok": skill_present}
        elif args.list_formats:
            result = {"default": {"resolution_requested": "2K", "aspect_ratio": "16:9"},
                      "aspect_ratios": list(builtin_guard.AGY_SUPPORTED_RATIOS),
                      "unsupported_aspect_ratios_nearest_supported": dict(builtin_guard.AGY_UNSUPPORTED_NEAREST),
                      "resolutions_requested": ["1K", "2K"],
                      "original_gpt_reference_dimensions": {
                          level: {ratio: f"{width}x{height}"
                                  for ratio, (width, height) in sizes.items()
                                  if ratio in builtin_guard.AGY_SUPPORTED_RATIOS}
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
            # the last check before the pictures are handed over
            check_before_handover(job, args.job)
            result = {"ok": True}
        elif args.prepare:
            result = prepare(args)
        elif args.print_agy_handoff:
            result = agy_handoff(args)
        else:
            if not args.job or not args.output:
                raise ValueError("--finalize requires --job and --output")
            result = finalize(args)
    except (ValueError, OSError, TypeError, json.JSONDecodeError,
            Image.DecompressionBombError) as exc:
        parser.error(str(exc) + next_step(exc))
    builtin_guard.emit_json(result)
    return 0 if (not result.get("errors") and result.get("aspect_ratio_pass", True) and
                 result.get("requested_size_pass") is not False and
                 result.get("ok", True)) else 2


if __name__ == "__main__":
    raise SystemExit(main())
