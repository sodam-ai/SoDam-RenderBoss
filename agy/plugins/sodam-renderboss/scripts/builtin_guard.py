#!/usr/bin/env python3
"""Prepare and verify image-generation jobs for the local image backend without API calls."""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from pathlib import Path

from PIL import Image, ImageOps

RATIOS = ("1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9")
AGY_SUPPORTED_RATIOS = ("1:1", "2:3", "3:2", "3:4", "4:3", "9:16", "16:9")
AGY_UNSUPPORTED_NEAREST = {
    "21:9": "16:9",
    "4:5": "3:4",
    "5:4": "4:3",
}
OUTPUT_DIMENSIONS = {
    "1K": {"1:1": (1024, 1024), "2:3": (848, 1264), "3:2": (1264, 848),
           "3:4": (896, 1200), "4:3": (1200, 896), "4:5": (928, 1152),
           "5:4": (1152, 928), "9:16": (768, 1376), "16:9": (1376, 768),
           "21:9": (1584, 672)},
    "2K": {"1:1": (2048, 2048), "2:3": (1696, 2528), "3:2": (2528, 1696),
           "3:4": (1792, 2400), "4:3": (2400, 1792), "4:5": (1856, 2304),
           "5:4": (2304, 1856), "9:16": (1536, 2752), "16:9": (2752, 1536),
           "21:9": (3168, 1344)},
}
# Job files and ComfyUI answers are normally only a few levels deep. The limit leaves them plenty of room and
# stays well below what Python can write back (3.12 stops at about 990 levels of indented JSON).
MAX_JSON_DEPTH = 500


def emit_json(result: dict) -> None:
    """Print a result as JSON without crashing on consoles that cannot show some characters.

    A Korean Windows console is cp949; a folder name with an emoji would otherwise raise
    UnicodeEncodeError *after* the work is already done. Fall back to ASCII-escaped (still valid) JSON.
    """
    text = json.dumps(result, ensure_ascii=False, indent=2)
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        text.encode(encoding)
    except (UnicodeEncodeError, LookupError):
        text = json.dumps(result, ensure_ascii=True, indent=2)
    print(text)


class RefusedJSON(ValueError):
    """JSON that is not malformed but that this tool refuses to process; the message says why."""


def parse_json(text: str | bytes, what: str) -> object:
    """json.loads, but excessive nesting is an ordinary bad-input ValueError.

    RecursionError is not a ValueError and would escape as a traceback. Every Python version can also read
    deeper than it can write back, so a fixed limit rejects such data here, before any work depends on it.
    """
    too_deep = f"{what} is nested too deeply to read"
    try:
        value = json.loads(text)
    except RecursionError as exc:
        raise RefusedJSON(too_deep) from exc
    level = [value] if isinstance(value, (dict, list)) else []
    depth = 0
    while level:  # one level at a time, not recursion: checking the depth must not hit the same limit
        depth += 1
        if depth > MAX_JSON_DEPTH:
            raise RefusedJSON(too_deep)
        level = [child for item in level for child in (item.values() if isinstance(item, dict) else item)
                 if isinstance(child, (dict, list))]
    return value


def parse_job(text: str) -> object:
    """Read a job file that will be copied or saved again, so it must also be writable as UTF-8.

    A lone surrogate escape parses fine but cannot be saved. Found only at save time, that would be after
    the generation was submitted or after the final image was written.
    """
    job = parse_json(text, "Job file")
    try:
        json.dumps(job, ensure_ascii=False).encode("utf-8")
    except UnicodeEncodeError as exc:
        raise RefusedJSON("Job file contains text that cannot be saved as UTF-8 "
                          "(a lone surrogate such as \\ud800)") from exc
    return job


def parse_pixel_size(value: str | None) -> tuple[int, int] | None:
    if value is None or value.lower() == "auto":
        return None
    parts = value.lower().split("x")
    if len(parts) != 2:
        raise ValueError("--size must use WIDTHxHEIGHT, for example 2528x1696")
    try:
        width, height = (int(part) for part in parts)
    except ValueError as exc:
        raise ValueError("--size width and height must be integers") from exc
    if width <= 0 or height <= 0:
        raise ValueError("--size width and height must be positive")
    return width, height


def validate_gpt_size(width: int, height: int) -> None:
    if width > 3840 or height > 3840:
        raise ValueError("GPT image edges must not exceed 3840px")
    if width % 16 or height % 16:
        raise ValueError("GPT image width and height must both be multiples of 16px")
    if max(width, height) / min(width, height) > 3:
        raise ValueError("GPT image long-edge to short-edge ratio must not exceed 3:1")
    if not 655360 <= width * height <= 8294400:
        raise ValueError("GPT image total pixels must be between 655,360 and 8,294,400")


def dimensions(path: Path) -> tuple[int, int]:
    with Image.open(path) as source:
        return ImageOps.exif_transpose(source).size


def nearest_ratio(width: int, height: int) -> str:
    if width <= 0 or height <= 0:
        raise ValueError("Image dimensions must be positive")
    return min(AGY_SUPPORTED_RATIOS, key=lambda ratio: abs(math.log((width / height) / ratio_value(ratio))))


def ratio_value(ratio: str) -> float:
    width, height = (int(part) for part in ratio.split(":"))
    return width / height


def expected_ratio(job: dict) -> float:
    """Width/height the output is expected to have.

    An automatic edit keeps the photo's own proportions (it is never cropped to a preset), so it is checked against
    the photo. Everything else, and job files written before `ratio_basis` existed, is checked against the preset.
    """
    source = job.get("source_size")
    if (job.get("ratio_basis") == "source_image" and isinstance(source, list) and len(source) == 2
            and all(isinstance(value, int) and not isinstance(value, bool) and 0 < value <= 1_000_000
                    for value in source)):
        return source[0] / source[1]
    return ratio_value(job["target_aspect_ratio"])


def make_prompt(args: argparse.Namespace, ratio: str, source_size: list | None = None) -> str:
    if args.image:
        if not args.locked_subject or not (args.style or args.prompt):
            raise ValueError("Editing requires --locked-subject and --style or --prompt")
        parts = [
            "Use case: sketch-to-render or precise-object-edit.",
            "Edit image 1. Images 2+ are references for style, material, environment, facade details, or requested composition only.",
            f"Locked building subject: {args.locked_subject}",
            f"Requested style and allowed changes: {args.style or args.prompt}",
            "Preserve the building massing, footprint, floor count, roofline, camera view, facade proportions, door and window count, size, and position.",
            "Preserve stairs, ramps, platforms, railings, columns, canopy, balconies, terraces, entrances, and signage unless explicitly requested otherwise.",
            "Change only requested materials, lighting, landscape, pavement, sky, or the named edit area.",
        ]
        if args.mask:
            parts.append("An RGBA mask reference is supplied. Its transparent pixels are editable and its opaque pixels are protected. The local finalizer restores protected source pixels; inspect the edit boundary for seams.")
    else:
        if not (args.prompt or args.style):
            raise ValueError("Generation requires --prompt or --style")
        parts = [
            "Use case: photorealistic architectural visualization.",
            f"Requested image: {args.prompt or args.style}",
            "Keep doors, windows, stairs, ramps, platforms, signs, and entrance logic plausible and buildable. Avoid unreadable signage, distorted perspective, impossible joints, and unintended facade openings.",
        ]
        if args.locked_subject:
            parts.append(f"Subject constraints: {args.locked_subject}")
    for label, value in (
        ("Edit area", args.edit_area),
        ("Visible text or signage, verbatim", args.keep_text),
        ("Additional requirements", args.extra),
        ("Avoid", args.avoid),
    ):
        if value:
            parts.append(f"{label}: {value}")
    if not args.avoid:
        parts.append("Avoid: " + (
            "different building, extra floors, extra or missing windows, changed entrance, changed sign text, new signboards, cartoon style, distorted perspective"
            if args.image else
            "cartoon style, distorted perspective, impossible building geometry, illegible sign text, warped doors or windows"))
    if source_size:
        composition = (f"Target composition: keep the exact width-to-height proportions of image 1 "
                       f"({source_size[0]}x{source_size[1]}); do not crop, pad or reframe to a preset ratio. "
                       "Preserve the primary image framing when editing.")
    else:
        composition = f"Target composition: {ratio}. Preserve the primary image framing when editing."
    parts.extend([
        composition,
        f"Requested output resolution: {args.resolution} when supported by the image backend.",
        "Produce one photorealistic image.",
    ])
    if getattr(args, "size", None) and args.size.lower() != "auto":
        parts.append(f"Requested exact pixel size: {args.size}; this must be verified after generation.")
    return "\n".join(parts) + "\n"


def same_output(created: os.stat_result | None, current: os.stat_result) -> bool:
    """A missing or zero file number cannot identify an output. Numbers can also be reused."""
    if not getattr(created, "st_ino", None) or not getattr(current, "st_ino", None):
        return False
    return (os.path.samestat(created, current)
            and created.st_size == current.st_size
            and created.st_mtime_ns == current.st_mtime_ns
            and (os.name == "nt" or created.st_ctime_ns == current.st_ctime_ns))


def remove_if_unchanged(path: Path, created: os.stat_result | None) -> None:
    try:
        if created is not None and same_output(created, path.lstat()):
            path.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        print(f"warning: could not check or remove {path}", file=sys.stderr)


def create_new(path: Path, text: str, label: str, advice: str) -> os.stat_result:
    """Write `text` to `path` only if nothing is there yet.

    Looking and creating are one step, so two runs started at the same moment cannot both win. A link is refused
    too, even one whose target is missing: Windows would otherwise create the file at the far end of the link.
    """
    refused = ValueError(f"{label} already exists: {path}; {advice}")
    if os.path.lexists(path):
        raise refused
    try:
        file = path.open("x", encoding="utf-8")
    except FileExistsError as exc:
        raise refused from exc
    created = None
    try:
        with file:
            try:
                file.write(text)
            finally:
                file.flush()
                created = os.fstat(file.fileno())
    except BaseException:
        remove_if_unchanged(path, created)
        raise
    return created


def prepare(args: argparse.Namespace) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", args.prefix):
        raise ValueError("--prefix must contain only letters, digits, underscores, or hyphens")
    for path in [*args.image, *([args.mask] if args.mask else [])]:
        if not path.is_file():
            raise ValueError(f"Input image does not exist: {path}")
        dimensions(path)
    if args.mask and not args.image:
        raise ValueError("--mask requires --image")
    if args.mask:
        with Image.open(args.mask) as mask:
            if mask.mode != "RGBA":
                raise ValueError("--mask must be RGBA with transparent editable pixels")
            if mask.size != dimensions(args.image[0]):
                raise ValueError("--mask dimensions must match the primary image")
    size = parse_pixel_size(getattr(args, "size", None))
    if size:
        validate_gpt_size(*size)
    ratio_basis, source_size_in_job = "preset", None
    ratio = args.aspect_ratio
    if ratio != "auto":
        if ratio in AGY_UNSUPPORTED_NEAREST:
            closest = AGY_UNSUPPORTED_NEAREST[ratio]
            supported = ", ".join(AGY_SUPPORTED_RATIOS)
            raise ValueError(
                f"Antigravity edition only supports 7 aspect ratios ({supported}); "
                f"'{ratio}' is not supported. Closest supported ratio: {closest} "
                f"(이 판은 7개 비율만 만들 수 있습니다. 가장 가까운 지원 비율은 {closest} 입니다)"
            )
        if size and nearest_ratio(*size) != ratio:
            raise ValueError("--size and --aspect-ratio describe different output proportions")
        selection_reason = "explicit --aspect-ratio"
    elif size:
        ratio = nearest_ratio(*size)
        selection_reason = f"nearest supported ratio to explicit --size {size[0]}x{size[1]}"
    elif args.image:
        source_size = dimensions(args.image[0])
        ratio = nearest_ratio(*source_size)
        selection_reason = f"nearest supported ratio to primary image {source_size[0]}x{source_size[1]}"
        ratio_basis, source_size_in_job = "source_image", list(source_size)
    else:
        ratio = "16:9"
        selection_reason = "default text-to-image landscape 2K 16:9"
    prompt = make_prompt(args, ratio, source_size_in_job)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    job_path = args.out_dir / f"{args.prefix}_job.json"
    prompt_path = args.out_dir / f"{args.prefix}_prompt.txt"
    job = {
        "mode": "edit" if args.image else "generation",
        "engine": "SoDam RenderBoss image job (generator not yet recorded)",
        "api_key_required": False,
        "images": [str(path.resolve()) for path in args.image],
        "mask_reference": str(args.mask.resolve()) if args.mask else None,
        "target_aspect_ratio": ratio,
        "requested_resolution": args.resolution,
        "requested_size": list(size) if size else None,
        "reference_size": list(OUTPUT_DIMENSIONS[args.resolution][ratio])
            if args.resolution in OUTPUT_DIMENSIONS else None,
        "geometry_selection_reason": selection_reason,
        "ratio_basis": ratio_basis,
        "source_size": source_size_in_job,
        "resolution_guaranteed": False,
        "prompt_file": str(prompt_path.resolve()),
        "review_status": "pending_generation",
    }
    # The job file is the lock for this prefix, so it is taken first; if the prompt file is refused it goes too.
    created = create_new(job_path, json.dumps(job, ensure_ascii=False, indent=2), "Job", "choose another --prefix")
    try:
        create_new(prompt_path, prompt, "Prompt", "choose another --prefix")
    except BaseException:
        remove_if_unchanged(job_path, created)
        raise
    return {"job_file": str(job_path.resolve()), **job}


def verify(args: argparse.Namespace) -> dict:
    job = parse_job(args.job.read_text(encoding="utf-8"))
    if not isinstance(job, dict):
        raise TypeError("Job file must contain a JSON object")
    for field in ("target_aspect_ratio", "requested_resolution"):
        if field not in job:
            raise ValueError(f"Job file is missing required field: {field}")
    if job["target_aspect_ratio"] not in RATIOS:
        raise ValueError("Job file has an invalid target aspect ratio")
    if job["requested_resolution"] not in ("native", "1K", "2K"):
        raise ValueError("Job file has an invalid requested resolution")
    if not args.output.is_file():
        raise ValueError(
            f"Output image does not exist: {args.output}; "
            "pass the actual saved image file with --output"
        )
    width, height = dimensions(args.output)
    target = job["target_aspect_ratio"]
    ratio_ok = abs(math.log((width / height) / expected_ratio(job))) <= 0.03
    result = {
        "job_file": str(args.job.resolve()),
        "output": str(args.output.resolve()),
        "width": width,
        "height": height,
        "target_aspect_ratio": target,
        "aspect_ratio_pass": ratio_ok,
        "requested_resolution": job["requested_resolution"],
        "resolution_guaranteed": False,
        "semantic_review": "pending_visual_inspection",
    }
    result_path = args.job.with_name(
        args.job.stem.removesuffix("_job") + f"_{args.output.stem}_verification.json"
    )
    create_new(result_path, json.dumps(result, ensure_ascii=False, indent=2), "Verification",
               "choose another output filename")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--verify", action="store_true")
    parser.add_argument("--image", type=Path, nargs="*", default=[])
    parser.add_argument("--mask", type=Path)
    parser.add_argument("--prompt", default="")
    parser.add_argument("--locked-subject", default="")
    parser.add_argument("--style", default="")
    parser.add_argument("--edit-area", default="")
    parser.add_argument("--keep-text", default="")
    parser.add_argument("--extra", default="")
    parser.add_argument("--avoid", default="")
    parser.add_argument("--aspect-ratio", choices=("auto", *RATIOS), default="auto")
    parser.add_argument("--resolution", choices=("native", "1K", "2K"), default="2K")
    parser.add_argument("--out-dir", type=Path, default=Path("outputs/renderboss"))
    parser.add_argument("--prefix", default="render_guard")
    parser.add_argument("--job", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        if args.prepare:
            result = prepare(args)
        else:
            if not args.job or not args.output:
                raise ValueError("--verify requires --job and --output")
            result = verify(args)
    except (ValueError, OSError, TypeError, json.JSONDecodeError,
            Image.DecompressionBombError) as exc:
        parser.error(str(exc))
    emit_json(result)
    return 0 if result.get("aspect_ratio_pass", True) else 2


if __name__ == "__main__":
    raise SystemExit(main())
