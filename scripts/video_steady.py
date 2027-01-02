#!/usr/bin/env python3
"""video_steady.py: steadier video for editing (less shimmer). Three commands; nothing is judged or sent.

  still    One photo becomes a video of a scene where nothing moves. --move none (default) keeps the picture
         completely still; zoom-in, zoom-out, pan-left, pan-right, pan-up, pan-down move a camera slowly over it, in
         steps smaller than one pixel. Default 1920x1080, 24 frames per second, 4 seconds. The photo is centre-cropped
         to the shape of the video. Costs: clouds, water and people stand still, a moving camera makes the picture a
         little less sharp, colours can differ a little from the cuts next to it. Needs Pillow.
  topaz    A moving cut goes through the Topaz Video AI that is ALREADY installed on this PC (Proteus, model prob-4,
         a fixed strong noise setting, downloads off). Windows only. It checks first, and once more right before Topaz
         runs, and does not start when: Topaz or the model files are missing, Blender or ComfyUI is running (or a Python
         main.py server that cannot be told from ComfyUI), less than 10 GB of memory is free, another Topaz job is
         running, or the check itself cannot be made. What changes after Topaz has started is not watched. A source
         whose pixels are not square is refused. The first sound stream is encoded again as AAC. --check only runs the
         check. Topaz Video AI is a separate commercial program: it is not shipped here, not downloaded, not bought and
         not logged in by this file.
  measure  Shimmer numbers of a video (--after adds a second one to compare): mean change between neighbouring frames
         in the textured parts, the worst moments (95th percentile) and the swing (standard deviation). Camera motion
         is NOT removed, so a zoom or a pan raises the mean by itself. The textured part is chosen on the first video
         and kept for the second. The numbers are a help, never a pass or a fail: watch the video. Needs Pillow.

Every command needs an ffmpeg program that YOU name (--ffmpeg or the RENDERBOSS_FFMPEG variable). Paths are absolute
(no link, no network share, no special name). --out is a NEW .mp4 file in an existing folder: an existing file is never
replaced and the input is only read. The work is done in a temporary folder next to --out; --out appears only after the
result was read back with the expected size and number of frames. Every answer is one JSON line.

Exit code: 0 done, 2 refused or not started (nothing was written), 3 started but no usable result (nothing was put at
--out). The check of a path and the opening of the file are two steps, so a file swapped in between is not excluded.
ffmpeg and Topaz are trusted by the person who names or installed them.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # before any import below: loading av_check must not leave a __pycache__ folder

import argparse
import contextlib
import ctypes
import importlib.util
import itertools
import json
import math
import os
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import warnings
from io import BytesIO
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("renderboss_av_check", Path(__file__).resolve().with_name("av_check.py"))
av = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(av)  # the path checks, the program checks and the limited runner are av_check's
Refusal = av.Refusal

PROGRAM_NAME = "video_steady.py"
SCHEMA = 1
COMMANDS = ("still", "topaz", "measure")

PHOTO_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")
VIDEO_EXTENSIONS = (".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi")
MAX_PHOTO_BYTES = 128 * 1024 * 1024
MAX_PHOTO_PIXELS = 50_000_000
MAX_VIDEO_BYTES = 8 * 1024 * 1024 * 1024
MIN_SIDE, MAX_SIDE, MAX_OUTPUT_PIXELS = 64, 3840, 3840 * 2160
MOVES = ("none", "zoom-in", "zoom-out", "pan-left", "pan-right", "pan-up", "pan-down")
SUPERSAMPLE = 2  # a moving camera is drawn on a picture twice as large and made small again (less softening)
MAX_TOPAZ_FRAMES = 1800
MAX_MEASURE_FRAMES = 1800
MAX_ANALYSIS_SIDE = 1920
PROBE_TIMEOUT_SECONDS = 600
ENCODE_TIMEOUT_SECONDS = 1800
MEASURE_TIMEOUT_SECONDS = 900
MAX_PROBE_BYTES = 4 * 1024 * 1024
MAX_MODEL_JSON_BYTES = 4 * 1024 * 1024
MAX_MODEL_BYTES = 1024 ** 3
MIN_FREE_BYTES = 10 * 1024 ** 3
ASPECT_TOLERANCE = 0.03
COMFY_PORT = 8188
PROCESS_LOOKS = 3
PROCESS_LIST_BYTES = 16 * 1024 * 1024
# the edges are cut off first so that the result has the shape asked for with square pixels (nothing is stretched)
TOPAZ_FILTER = ("crop=w='min(iw,trunc(ih*{w}/{h}/2)*2)':h='min(ih,trunc(iw*{h}/{w}/2)*2)',"
                "tvai_up=model=prob-4:scale=0:estimate=0:preblur=-0.3:noise=0.8:details=-0.3:compression=0.6"
                ":w={w}:h={h}:device=0:vram=0.8:instances=0:download=0,scale={w}:{h}:flags=lanczos,setsar=1,format=yuv420p")
TOPAZ_ENVIRONMENT = ("APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "ALLUSERSPROFILE", "PROGRAMFILES", "PROGRAMFILES(X86)",
                     "SYSTEMDRIVE", "COMPUTERNAME", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE")
ENCODER = ["-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
BT709 = ["-color_range", "tv", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]

# why the Topaz stage did not start: one fixed sentence for each cause
NOT_STARTED = {
    "topaz_windows_only": "the Topaz stage runs on Windows only",
    "topaz_not_found": "Topaz Video AI was not found on this PC",
    "topaz_model_missing": "the Proteus (prob-4) model files were not found as whole local files; nothing is "
                           "downloaded by this program",
    "blender_running": "Blender is running; close it first",
    "comfyui_running": "ComfyUI, a Python program of its folder or something on port 8188 is running; close it first",
    "memory_low": "less than 10 GB of memory is free",
    "topaz_busy": "another Topaz job is running",
    "check_unavailable": "the check before the start could not be made (or a Python main.py server that may be "
                         "ComfyUI is running), so nothing was started",
}
STILL_COSTS = ("nothing in the picture moves: clouds, water, leaves and people stand still",
               "with a moving camera the picture is a little less sharp than the photo",
               "colours can differ a little from the cuts next to it",
               "for a scene that has to move, keep the video cut and use the topaz command instead")
TOPAZ_COSTS = ("shimmer is reduced, not removed", "fine texture can become a little smoother than the source",
               "compare the two videos by eye before using the result")
MEASURE_NOTES = ("numbers are a help, never a pass or a fail: watch the video",
                 "camera motion is not removed: a zoom or a pan raises the mean by itself",
                 "a lower swing means a steadier rhythm; people, water and leaves that move count as change too")


class Failed(Exception):
    """The work started and gave no usable result: one fixed cause, nothing is put at --out."""

    def __init__(self, cause: str, code: int | None = None) -> None:
        super().__init__(cause)
        self.cause, self.code = cause, code


class NotStarted(Exception):
    def __init__(self, causes: list[str]) -> None:
        super().__init__(causes[0])
        self.causes = causes


# ---------------------------------------------------------------- files and programs

def input_file(text: object, extensions: tuple[str, ...], limit: int) -> str:
    return av.walk_file(text, extensions, limit)[1]


def output_file(text: object, extensions: tuple[str, ...] = (".mp4",)) -> str:
    """The checked path of a file that does not exist yet, in an existing folder, no link on the way."""
    drive, parts = av.split_absolute(text)
    if os.path.splitext(parts[-1])[1].lower() not in extensions:
        raise Refusal("extension_not_allowed")
    if av.is_remote_drive(drive):
        raise Refusal("remote_drive_rejected")
    current = drive + os.sep
    for part in parts[:-1]:
        current = os.path.join(current, part)
        try:
            status = os.lstat(current)
        except FileNotFoundError:
            raise Refusal("output_folder_missing") from None
        except OSError:
            raise Refusal("read_failed") from None
        if av.link_like(status):
            raise Refusal("link_rejected")
    target = os.path.join(current, parts[-1])
    if os.path.lexists(target):
        raise Refusal("output_exists")
    if not os.path.isdir(current):
        raise Refusal("output_folder_missing")
    return target


def program(text: object, *folders: str) -> str:
    """A checked program path that stands outside the working folder and the folders of the files."""
    checked = av.check_ffmpeg(text, os.getcwd(), folders[0])
    if any(av.ffmpeg_in_area(checked, folder) for folder in folders[1:]):
        raise Refusal("ffmpeg_path_in_work_area")
    return checked


def find_ffmpeg(given: str | None, *folders: str) -> str:
    text = given or os.environ.get("RENDERBOSS_FFMPEG")
    if not text:
        raise Refusal("ffmpeg_not_given")
    checked = program(text, *folders)
    if not av.ffmpeg_is_ffmpeg(checked):
        raise Refusal("ffmpeg_not_runnable")
    return checked


def input_words(path: str, kind: str) -> list[str]:
    words = ["-protocol_whitelist", "file", "-f", kind]
    if kind == "mov":
        words += ["-enable_drefs", "0", "-use_absolute_path", "0"]
    return words + ["-i", "file:" + path]


def base(program_path: str) -> list[str]:
    return [program_path, "-nostdin", "-hide_banner", "-loglevel", "error"]


def video_kind(path: str) -> str:
    extension = os.path.splitext(path)[1].lower()
    try:
        with open(path, "rb") as handle:
            head = handle.read(64)
    except OSError:
        raise Refusal("read_failed") from None
    kind = av.sniff_kind(head, extension)
    if kind is None:
        raise Refusal("format_not_recognized")
    return kind


def probe(ffmpeg: str, path: str, kind: str, frames: int) -> dict:
    """Decode at most `frames` pictures of the first video stream: their size, how many there are and whether their
    pixels are square (a shape that the file does not say is taken as square)."""
    command = base(ffmpeg) + input_words(path, kind) + [
        "-map", "0:v:0", "-frames:v", str(frames), "-fps_mode", "passthrough", "-c:v", "rawvideo", "-f", "framecrc", "-"]
    done = av.run_limited(command, PROBE_TIMEOUT_SECONDS, MAX_PROBE_BYTES, 4096)
    if done["state"] != "done" or done["code"] != 0:
        raise Failed("video_unreadable", done["code"])
    lines = done["out"].decode("ascii", "replace").splitlines()
    size = re.search(r"^#dimensions 0: (\d+)x(\d+)$", "\n".join(lines), re.MULTILINE)
    count = sum(1 for line in lines if line and not line.startswith("#"))
    if not size or not count:
        raise Failed("video_unreadable")
    shape = re.search(r"^#sar 0: (\d+)/(\d+)$", "\n".join(lines), re.MULTILINE)
    across, down = (int(shape.group(1)), int(shape.group(2))) if shape else (0, 0)
    return {"width": int(size.group(1)), "height": int(size.group(2)), "frames": count,
            "square": not across or not down or across == down}


def parse_size(text: str) -> tuple[int, int]:
    found = re.fullmatch(r"([0-9]{2,4})x([0-9]{2,4})", text)
    if not found:
        raise argparse.ArgumentTypeError("size")
    width, height = int(found.group(1)), int(found.group(2))
    if (width % 2 or height % 2 or not MIN_SIDE <= width <= MAX_SIDE or not MIN_SIDE <= height <= MAX_SIDE
            or width * height > MAX_OUTPUT_PIXELS):
        raise argparse.ArgumentTypeError("size")
    return width, height


@contextlib.contextmanager
def work_folder(out: str, report: dict):
    """A private folder next to --out, removed afterwards; a folder that could not be removed is said."""
    try:
        folder = tempfile.mkdtemp(prefix=".rb-work-", dir=os.path.dirname(out))
    except OSError:
        raise Refusal("output_folder_not_writable") from None
    try:
        yield folder
    finally:
        try:
            shutil.rmtree(folder, ignore_errors=True)
        finally:  # also when the removal itself is interrupted
            if os.path.lexists(folder):
                report["leftover_work_folder"] = os.path.basename(folder)
                stopped = sys.exc_info()[1]
                if stopped is not None:  # a failed run answers without the report, so the name goes with the failure
                    stopped.leftover_work_folder = report["leftover_work_folder"]


def publish(made: str, out: str) -> None:
    """Give the finished file its name; never in place of a file that is there."""
    try:
        if os.name == "nt":
            os.rename(made, out)  # fails when the target exists
        else:
            os.link(made, out)
    except FileExistsError:
        raise Failed("output_exists") from None
    except OSError:
        raise Failed("publish_failed") from None


def run_step(command: list[str], timeout: float, cause: str, env: dict | None = None) -> None:
    done = av.run_limited(command, timeout, 64 * 1024, 64 * 1024, env=env)
    if done["state"] == "timeout":
        raise Failed(cause + "_timeout")
    if done["state"] != "done" or done["code"] != 0:
        raise Failed(cause + "_failed", done["code"])


def check_result(ffmpeg: str, path: str, kind: str, width: int, height: int, frames: int) -> None:
    found = probe(ffmpeg, path, kind, frames + 1)
    if (found["width"], found["height"], found["frames"]) != (width, height, frames):
        raise Failed("result_incomplete")


# ---------------------------------------------------------------- still

def pillow():
    try:
        from PIL import Image, ImageChops, ImageCms, ImageFilter, ImageOps, ImageStat
    except ImportError:
        raise Refusal("image_library_missing") from None
    return Image, ImageChops, ImageCms, ImageFilter, ImageOps, ImageStat


def load_photo(path: str, data: bytes | None = None):
    """The whole photo as it is looked at (turned upright, sRGB, transparency on white) and notes. Nothing is cut.
    With `data`, those bytes are decoded and the path is not opened: for a caller that has hashed them."""
    Image, _, ImageCms, _, ImageOps, _ = pillow()
    handle = BytesIO(data) if data is not None else av.open_input(path, PHOTO_EXTENSIONS, MAX_PHOTO_BYTES)[0]
    notes: list[str] = []
    with handle:
        try:
            with Image.open(handle) as picture:
                if picture.width * picture.height > MAX_PHOTO_PIXELS:
                    raise Refusal("image_too_many_pixels")
                if getattr(picture, "n_frames", 1) != 1:
                    raise Refusal("image_multi_frame")
                picture.load()
                profile = picture.info.get("icc_profile")
                upright = ImageOps.exif_transpose(picture)
        except Refusal:
            raise
        except Exception:  # noqa: BLE001 - whatever the decoder says stays inside
            raise Refusal("image_unreadable") from None
    if upright.mode in ("RGBA", "LA", "PA") or "transparency" in upright.info:
        upright = upright.convert("RGBA")
        if upright.getchannel("A").getextrema()[0] < 255:
            notes.append("transparency_filled_white")
        upright = Image.alpha_composite(Image.new("RGBA", upright.size, (255, 255, 255, 255)), upright)
    if profile:
        try:
            source = ImageCms.ImageCmsProfile(BytesIO(profile))
            upright = ImageCms.profileToProfile(upright if upright.mode == "CMYK" else upright.convert("RGB"), source,
                                                ImageCms.createProfile("sRGB"), outputMode="RGB")
        except Exception:  # noqa: BLE001 - a broken profile: the numbers of the file are used as they are
            notes.append("color_profile_not_converted")
    return upright.convert("RGB"), notes


def prepare_photo(path: str, size: tuple[int, int], target: str) -> list[str]:
    """Write the photo as the picture the camera looks at (turned upright, sRGB, centre-cropped). Returns notes."""
    Image, _, _, _, ImageOps, _ = pillow()
    picture, notes = load_photo(path)
    if abs(picture.width * size[1] - picture.height * size[0]) > max(size):
        notes.append("cropped_to_shape_of_video")
    if picture.width < size[0] or picture.height < size[1]:
        notes.append("photo_smaller_than_video")
    canvas = (size[0], size[1])
    ImageOps.fit(picture, canvas, Image.Resampling.LANCZOS).save(target, compress_level=1)
    return notes


def camera(move: str, amount: float, frames: int) -> str:
    """The four source corners for each frame; `on` counts frames from 1."""
    step = f"((on-1)/{frames - 1})"
    if move in ("zoom-in", "zoom-out"):
        part = step if move == "zoom-in" else f"(1-{step})"
        left = f"(W*(1-1/(1+{amount}*{part}))/2)"
        top = f"(H*(1-1/(1+{amount}*{part}))/2)"
        wide, high = f"(W-2*{left})", f"(H-2*{top})"
    else:
        keep = 1 / (1 + amount)
        wide, high = f"(W*{keep:.8f})", f"(H*{keep:.8f})"
        left, top = f"((W-{wide})/2)", f"((H-{high})/2)"
        if move in ("pan-left", "pan-right"):
            left = f"((W-{wide})*{step if move == 'pan-right' else f'(1-{step})'})"
        else:
            top = f"((H-{high})*{step if move == 'pan-down' else f'(1-{step})'})"
    right, bottom = f"({left}+{wide})", f"({top}+{high})"
    return (f"perspective=x0='{left}':y0='{top}':x1='{right}':y1='{top}':x2='{left}':y2='{bottom}'"
            f":x3='{right}':y3='{bottom}':sense=source:interpolation=cubic:eval=frame")


def run_still(args: argparse.Namespace) -> int:
    photo = input_file(args.photo, PHOTO_EXTENSIONS, MAX_PHOTO_BYTES)
    out = output_file(args.out)
    ffmpeg = find_ffmpeg(args.ffmpeg, os.path.dirname(photo), os.path.dirname(out))
    width, height = args.size
    frames = args.seconds * args.fps
    if args.move != "none" and frames < 2:
        raise Refusal("usage")
    moving = args.move != "none"
    scale = SUPERSAMPLE if moving else 1
    report: dict = {"schema": SCHEMA, "tool": "video_steady", "command": "still"}
    with work_folder(out, report) as folder:
        prepared = os.path.join(folder, "photo.png")
        notes = prepare_photo(photo, (width * scale, height * scale), prepared)
        if "photo_smaller_than_video" in notes:  # judged against the video, not against the larger drawing picture
            Image = pillow()[0]
            with Image.open(photo) as picture:
                sides = sorted(picture.size)
            if sides >= sorted((width, height)):
                notes.remove("photo_smaller_than_video")
        steps = ["scale=out_color_matrix=bt709:out_range=tv"]
        if moving:
            steps += ["format=yuv444p", camera(args.move, args.amount / 100, frames),
                      f"scale={width}:{height}:flags=lanczos"]
        steps.append("format=yuv420p")
        made = os.path.join(folder, "still.mp4")
        command = base(ffmpeg) + [
            "-protocol_whitelist", "file", "-f", "image2", "-pattern_type", "none", "-loop", "1",
            "-framerate", str(args.fps), "-i", "file:" + prepared, "-vf", ",".join(steps), "-frames:v", str(frames),
            *ENCODER, *BT709, "-an", "-n", "file:" + made]
        run_step(command, ENCODE_TIMEOUT_SECONDS, "encode")
        check_result(ffmpeg, made, "mov", width, height, frames)
        publish(made, out)
    report.update({"out": av.shown_name(out), "size": f"{width}x{height}", "fps": args.fps, "seconds": args.seconds,
                   "frames": frames, "move": args.move, "amount_percent": args.amount if moving else 0,
                   "notes": notes, "costs": list(STILL_COSTS), "human_review_required": True})
    av.emit(report)
    return 0


# ---------------------------------------------------------------- the check before a Topaz job

def default_topaz() -> str:
    return os.path.join(os.environ.get("PROGRAMFILES", r"C:\Program Files"), "Topaz Labs LLC", "Topaz Video AI")


def default_models() -> str:
    return os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), "Topaz Labs LLC", "Topaz Video AI", "models")


def free_memory() -> int:
    """Physical memory that is free right now, in bytes (Windows)."""
    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), *((name, ctypes.c_ulonglong) for name in (
            "total", "available", "page_total", "page_available", "virtual_total", "virtual_available", "extended"))]

    status = Status()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError("memory")
    return status.available


def process_list() -> list[dict]:
    """Name, command line and program path of every running process (Windows). The command lines are looked at in
    memory only and are never printed."""
    shell = os.path.join(os.environ["SYSTEMROOT"], "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    script = ("$ErrorActionPreference = 'Stop'; [Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "  # an error
              "Get-CimInstance Win32_Process -ErrorAction Stop | "  # half way through must not look like a whole list
              "Select-Object Name, CommandLine, ExecutablePath | ConvertTo-Json -Compress")
    done = av.run_limited([shell, "-NoProfile", "-NonInteractive", "-Command", script], 90, PROCESS_LIST_BYTES, 4096)
    if done["state"] != "done" or done["code"] != 0:
        raise OSError("processes")
    found = json.loads(done["out"].decode("utf-8-sig", "replace"))
    if not isinstance(found, list) or len(found) < 2:  # a real list always holds many processes
        raise OSError("processes")
    return found


def port_answers(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=5):
            return True
    except ConnectionRefusedError:
        return False


def command_words(line: str) -> list[str]:
    return [word.replace('"', "") for word in re.findall(r'(?:"[^"]*"|[^\s"])+', line)]


def could_be_comfyui(words: list[str]) -> bool:
    """A main.py that does not say from which folder, or one that serves: ComfyUI is started like that."""
    served = any(word.split("=")[0] in ("--port", "--listen") for word in words)
    return any((before == "-m" and word == "main")
               or (os.path.basename(word).casefold() == "main.py" and (served or not os.path.isabs(word)))
               for before, word in itertools.pairwise(words))


def process_causes(processes: list[dict], topaz: str) -> list[str]:
    causes: set[str] = set()
    inside = os.path.normcase(os.path.abspath(topaz)) + os.sep
    for entry in processes:
        name = str(entry.get("Name") or "").casefold()
        line = entry.get("CommandLine")
        where = entry.get("ExecutablePath")
        if name in ("blender.exe", "blender-launcher.exe"):  # not a helper such as blender-mcp.exe
            causes.add("blender_running")
        if name == "comfyui.exe":
            causes.add("comfyui_running")
        elif name.startswith("python") and line is None:  # it could be ComfyUI: we cannot tell
            causes.add("check_unavailable")
        elif name.startswith("python"):
            words = command_words(str(line))
            script = next((word for word in words[1:] if word.casefold().endswith(".py")), "")
            if os.path.basename(script).casefold() == PROGRAM_NAME:
                continue  # this program: the folder of its video may well be one of ComfyUI
            # any Python of ComfyUI (the server or a script of its folder)
            if "comfyui" in re.sub(r"comfyui[-_]mcp", "", f"{line} {where or ''}".casefold()):
                causes.add("comfyui_running")
            elif could_be_comfyui(words):
                causes.add("check_unavailable")
        if name == "ffmpeg.exe":
            if where is None and line is None:
                causes.add("check_unavailable")
            elif os.path.normcase(str(where or "")).startswith(inside) or "tvai_" in str(line or ""):
                causes.add("topaz_busy")
    return sorted(causes)


def running_causes(topaz: str) -> list[str]:
    """A process that is just starting or ending shows no command line for a moment, so the list is taken again when
    something in it cannot be read. One look with nothing unreadable is needed; what any look found stays found."""
    found: set[str] = set()
    for look in range(PROCESS_LOOKS):
        if look:
            time.sleep(1)
        causes = set(process_causes(process_list(), topaz))
        found |= causes - {"check_unavailable"}
        if "check_unavailable" not in causes:
            return sorted(found)
    return sorted(found | {"check_unavailable"})


def model_ready(models: str) -> bool:
    """prob-4.json names the weights files. At least one of them is here, and each one that is here is a whole local
    file (no folder, no link, not empty). Which one this card and size need is not known here: Topaz fails without it
    and nothing is put at --out."""
    try:
        description = input_file(os.path.join(models, "prob-4.json"), (".json",), MAX_MODEL_JSON_BYTES)
        with open(description, "rb") as handle:
            backends = json.loads(handle.read(MAX_MODEL_JSON_BYTES))["backends"]
        wanted = [re.compile("[0-9]+".join(map(re.escape, re.split(r"\[[A-Z]\]", "prob-v4-" + net))))
                  for backend in backends.values() for scale in backend["scales"].values() for net in scale.get("nets", ())]
        here = [name for name in os.listdir(models) if any(pattern.fullmatch(name) for pattern in wanted)]
        sizes = [os.path.getsize(input_file(os.path.join(models, name), (".tz",), MAX_MODEL_BYTES)) for name in here]
        return bool(sizes) and all(sizes)
    except (Refusal, OSError, ValueError, LookupError, TypeError, AttributeError, RecursionError):
        return False


def windows() -> bool:
    return os.name == "nt"


def precheck(topaz: str, models: str) -> list[str]:
    """Every reason not to start, or an empty list. What cannot be looked at counts as a reason."""
    if not windows():
        return ["topaz_windows_only"]
    causes: list[str] = []
    try:
        av.walk_file(os.path.join(topaz, av.FFMPEG_FILE_NAME), (".exe",), av.MAX_MEDIA_BYTES)
    except Refusal:
        causes.append("topaz_not_found")
    if not model_ready(models):
        causes.append("topaz_model_missing")
    try:
        causes += running_causes(topaz)
        if "comfyui_running" not in causes and port_answers(COMFY_PORT):
            causes.append("comfyui_running")
        if free_memory() < MIN_FREE_BYTES:
            causes.append("memory_low")
    except Exception:  # noqa: BLE001 - a check that cannot be made stops the start
        causes.append("check_unavailable")
    return list(dict.fromkeys(causes))


@contextlib.contextmanager
def only_one_topaz_job():
    """A named lock of Windows: the system releases it when this program ends, however it ends."""
    if not windows():
        yield
        return
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel.CreateMutexW(None, False, "Local\\SoDamRenderBossTopaz")
    error = ctypes.get_last_error()
    try:
        if not handle:
            raise NotStarted(["check_unavailable"])
        if error == 183:  # it was there already
            raise NotStarted(["topaz_busy"])
        yield
    finally:
        if handle:
            kernel.CloseHandle(handle)


def topaz_environment(models: str) -> dict[str, str]:
    env = av.child_environment()
    env.update({name: os.environ[name] for name in TOPAZ_ENVIRONMENT if name in os.environ})
    env.update({"TVAI_MODEL_DIR": models, "TVAI_MODEL_DATA_DIR": models})
    return env


def run_topaz(args: argparse.Namespace) -> int:
    topaz = args.topaz or default_topaz()
    models = args.models or default_models()
    av.split_absolute(topaz)
    av.split_absolute(models)
    report: dict = {"schema": SCHEMA, "tool": "video_steady", "command": "topaz"}
    if args.check:
        causes = precheck(topaz, models)
        report.update({"ready": not causes, "causes": causes, "why": [NOT_STARTED[cause] for cause in causes]})
        av.emit(report)
        return 2 if causes else 0
    if not args.video or not args.out:
        raise Refusal("usage")
    video = input_file(args.video, VIDEO_EXTENSIONS, MAX_VIDEO_BYTES)
    out = output_file(args.out)
    kind = video_kind(video)
    width, height = args.size
    with only_one_topaz_job():
        causes = precheck(topaz, models)
        if causes:
            raise NotStarted(causes)
        folders = (os.path.dirname(video), os.path.dirname(out))
        ffmpeg = find_ffmpeg(args.ffmpeg, *folders)
        engine = program(os.path.join(topaz, av.FFMPEG_FILE_NAME), *folders)
        source = probe(ffmpeg, video, kind, MAX_TOPAZ_FRAMES + 1)
        if source["frames"] > MAX_TOPAZ_FRAMES:
            raise Refusal("video_too_long")
        if not source["square"]:
            raise Refusal("non_square_pixels")
        if abs((source["width"] * height) / (source["height"] * width) - 1) > ASPECT_TOLERANCE:
            raise Refusal("size_shape_differs")
        frames = source["frames"]
        causes = precheck(topaz, models)  # once more: reading the source can take minutes
        if causes:
            raise NotStarted(causes)
        with work_folder(out, report) as folder:
            upscaled = os.path.join(folder, "topaz.nut")
            run_step(base(engine) + input_words(video, kind) + [
                "-map", "0:v:0", "-an", "-vf", TOPAZ_FILTER.format(w=width, h=height), "-c:v", "ffv1",
                "-fps_mode", "passthrough", "-f", "nut", "-n", "file:" + upscaled],
                min(3600, 300 + 3 * frames), "topaz", env=topaz_environment(models))
            check_result(ffmpeg, upscaled, "nut", width, height, frames)
            made = os.path.join(folder, "steady.mp4")
            run_step(base(ffmpeg) + input_words(upscaled, "nut") + input_words(video, kind) + [
                "-map", "0:v:0", "-map", "1:a:0?", *ENCODER, "-fps_mode", "passthrough", "-c:a", "aac", "-b:a", "192k",
                "-n", "file:" + made], ENCODE_TIMEOUT_SECONDS, "encode")
            check_result(ffmpeg, made, "mov", width, height, frames)
            publish(made, out)
    report.update({"out": av.shown_name(out), "size": f"{width}x{height}", "frames": frames,
                   "source_size": f"{source['width']}x{source['height']}", "model": "prob-4",
                   "notes": ["cropped_to_shape_of_video"] if abs(source["width"] * height - source["height"] * width)
                   > 2 * max(width, height) else [],
                   "costs": list(TOPAZ_COSTS), "human_review_required": True})
    av.emit(report)
    return 0


# ---------------------------------------------------------------- measure

def frames_of(command: list[str], frame_bytes: int):
    """The raw grey pictures a program writes, one at a time; the whole run has a time limit."""
    try:
        child = subprocess.Popen(command, shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, close_fds=True, cwd=os.path.dirname(command[0]),
                                 env=av.child_environment(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, ValueError):
        raise Failed("video_unreadable") from None
    late = threading.Event()

    def stop() -> None:
        late.set()
        av.stop_child(child)

    timer = threading.Timer(MEASURE_TIMEOUT_SECONDS, stop)
    timer.daemon = True
    try:
        timer.start()
        while True:
            data = child.stdout.read(frame_bytes)
            if len(data) < frame_bytes:
                break
            yield data
        child.wait(30)
        if late.is_set():
            raise Failed("measure_timeout")
        if child.returncode != 0 or data:
            raise Failed("video_unreadable", child.returncode)
    except subprocess.TimeoutExpired:
        raise Failed("measure_timeout") from None
    finally:
        timer.cancel()
        if child.poll() is None:
            av.stop_child(child)
        child.stdout.close()


def textured_mask(picture):
    """The 30 percent of the first picture with the most detail; None when the picture is flat."""
    _, ImageChops, _, ImageFilter, _, _ = pillow()
    across = ImageChops.difference(picture, ImageChops.offset(picture, 1, 0))
    down = ImageChops.difference(picture, ImageChops.offset(picture, 0, 1))
    detail = ImageChops.add(across, down).filter(ImageFilter.BoxBlur(4))
    counts = detail.histogram()
    wanted, seen, level = 0.7 * sum(counts), 0, 0
    for level, count in enumerate(counts):
        seen += count
        if seen >= wanted:
            break
    mask = detail.point([255 if value > level else 0 for value in range(256)])
    return mask if mask.getbbox() else None


def numbers(series: list[float]) -> dict:
    ordered = sorted(series)
    place = 0.95 * (len(ordered) - 1)
    low = math.floor(place)
    high = min(low + 1, len(ordered) - 1)
    mean = sum(series) / len(series)
    return {"mean": round(mean, 3), "worst": round(ordered[low] + (ordered[high] - ordered[low]) * (place - low), 3),
            "swing": round(math.sqrt(sum((value - mean) ** 2 for value in series) / len(series)), 3)}


def analysis_size(width: int, height: int) -> tuple[int, int]:
    ratio = min(1.0, MAX_ANALYSIS_SIDE / max(width, height))
    return max(2, int(width * ratio) // 2 * 2), max(2, int(height * ratio) // 2 * 2)


def measure_one(ffmpeg: str, path: str, kind: str, size: tuple[int, int], choose: bool, mask=None):
    """(numbers, mask). The first video chooses the area (mask None is the whole picture); the second one keeps it."""
    Image, ImageChops, _, _, _, ImageStat = pillow()
    command = base(ffmpeg) + input_words(path, kind) + [
        "-map", "0:v:0", "-vf", f"scale={size[0]}:{size[1]}:flags=lanczos,format=gray", "-fps_mode", "passthrough",
        "-frames:v", str(MAX_MEASURE_FRAMES + 1), "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    previous, series, count, textured = None, [], 0, mask
    with contextlib.closing(frames_of(command, size[0] * size[1])) as stream:
        for data in stream:
            count += 1
            if count > MAX_MEASURE_FRAMES:
                continue  # read to the end so that the program can finish
            picture = Image.frombytes("L", size, data)
            if previous is None:
                textured = textured_mask(picture) if choose else mask
            else:
                difference = ImageChops.difference(previous, picture)
                series.append(ImageStat.Stat(difference, textured).mean[0])
            previous = picture
    if not series:
        raise Failed("too_few_frames")
    result = numbers(series)
    result.update({"frames": min(count, MAX_MEASURE_FRAMES), "only_the_first_frames": count > MAX_MEASURE_FRAMES,
                   "area": "textured" if textured is not None else "whole_picture"})
    return result, textured


def run_measure(args: argparse.Namespace) -> int:
    pillow()
    paths = [input_file(args.video, VIDEO_EXTENSIONS, MAX_VIDEO_BYTES)]
    if args.after:
        paths.append(input_file(args.after, VIDEO_EXTENSIONS, MAX_VIDEO_BYTES))
    ffmpeg = find_ffmpeg(args.ffmpeg, *[os.path.dirname(path) for path in paths])
    kinds = [video_kind(path) for path in paths]
    first = probe(ffmpeg, paths[-1], kinds[-1], 1)  # both are measured at the size of the newer one
    size = analysis_size(first["width"], first["height"])
    report: dict = {"schema": SCHEMA, "tool": "video_steady", "command": "measure",
                    "analysis_size": f"{size[0]}x{size[1]}", "camera_motion_removed": False}
    before, mask = measure_one(ffmpeg, paths[0], kinds[0], size, True)
    report["before" if args.after else "video"] = {"name": av.shown_name(paths[0]), **before}
    if args.after:
        after, _ = measure_one(ffmpeg, paths[1], kinds[1], size, False, mask)
        report["after"] = {"name": av.shown_name(paths[1]), **after}
        report["change_percent"] = {key: round(100 * (after[key] - before[key]) / before[key], 1) if before[key] else None
                                    for key in ("mean", "worst", "swing")}
        cut = before["only_the_first_frames"] or after["only_the_first_frames"]  # the whole length was not counted
        report["same_number_of_frames"] = None if cut else before["frames"] == after["frames"]
    report.update({"notes": list(MEASURE_NOTES), "human_review_required": True})
    av.emit(report)
    return 0


# ---------------------------------------------------------------- command line

def build_parser() -> argparse.ArgumentParser:
    parser = av.QuietParser(prog=PROGRAM_NAME, description=__doc__, allow_abbrev=False,
                            formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True, parser_class=av.QuietParser)
    still = commands.add_parser("still", help="one photo becomes a video of a scene where nothing moves",
                                allow_abbrev=False)
    still.add_argument("--photo", required=True, help="absolute path of a .png, .jpg or .webp photo")
    still.add_argument("--out", required=True, help="absolute path of the new .mp4 file")
    still.add_argument("--move", choices=MOVES, default="none", help="camera motion (default none: completely still)")
    still.add_argument("--amount", type=av.whole_number(1, 10), default=4,
                       help="how far the camera moves over the whole clip, percent (1..10, default 4)")
    still.add_argument("--size", type=parse_size, default=(1920, 1080), help="WIDTHxHEIGHT, even (default 1920x1080)")
    still.add_argument("--fps", type=av.whole_number(1, 60), default=24, help="frames per second (default 24)")
    still.add_argument("--seconds", type=av.whole_number(1, 60), default=4, help="length (1..60, default 4)")
    topaz = commands.add_parser("topaz", help="a moving cut through the installed Topaz Video AI (Proteus)",
                                allow_abbrev=False)
    topaz.add_argument("--video", help="absolute path of the source video (only read)")
    topaz.add_argument("--out", help="absolute path of the new .mp4 file")
    topaz.add_argument("--size", type=parse_size, default=(1920, 1080), help="WIDTHxHEIGHT of the result (default 1920x1080)")
    topaz.add_argument("--topaz", help="folder of Topaz Video AI (default: under Program Files)")
    topaz.add_argument("--models", help="folder of its model files (default: under ProgramData)")
    topaz.add_argument("--check", action="store_true", help="only check whether a job could start now")
    measure = commands.add_parser("measure", help="shimmer numbers of one video, or of a video before and after",
                                  allow_abbrev=False)
    measure.add_argument("--video", required=True, help="absolute path of a video")
    measure.add_argument("--after", help="absolute path of the changed video, to compare")
    for command, run in ((still, run_still), (topaz, run_topaz), (measure, run_measure)):
        command.add_argument("--ffmpeg", help="absolute path of ffmpeg (else the RENDERBOSS_FFMPEG variable)")
        command.set_defaults(run=run)
    return parser


def answer(command: str, fields: dict) -> None:
    try:
        av.emit({"schema": SCHEMA, "tool": "video_steady", "command": command, **fields})
    except (OSError, KeyboardInterrupt):
        pass  # the answer could not be sent whole: the exit code still says it


def left_behind(stopped: Exception) -> dict:
    name = getattr(stopped, "leftover_work_folder", None)
    return {"leftover_work_folder": name} if name else {}


def main(argv: list[str] | None = None) -> int:
    av._started = av._broken = False
    words = list(sys.argv[1:] if argv is None else argv)
    command = words[0] if words and words[0] in COMMANDS else "unknown"
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        try:
            args = build_parser().parse_args(words)
            return args.run(args)
        except Refusal as refusal:
            answer(command, {"error": "input_rejected", "cause": refusal.cause, **left_behind(refusal)})
            return 2
        except NotStarted as stopped:
            answer(command, {"error": "not_started", "cause": stopped.causes[0], "causes": stopped.causes,
                             "why": [NOT_STARTED[cause] for cause in stopped.causes]})
            return 2
        except Failed as failure:
            answer(command, {"error": "no_result", "cause": failure.cause, "program_exit_code": failure.code,
                             "output_written": False, **left_behind(failure)})
            return 3
        except KeyboardInterrupt as stopped:
            if not av._started:
                answer(command, {"error": "no_result", "cause": "interrupted", **left_behind(stopped)})
            return 3
        except Exception as stopped:  # noqa: BLE001 - one fixed answer: no text of the failure can reach the screen
            if not av._started:
                answer(command, {"error": "no_result", "cause": "internal", **left_behind(stopped)})
            return 3


if __name__ == "__main__":
    result = main()
    if av._broken:
        os._exit(result)  # never flush after a cut answer
    raise SystemExit(result)
