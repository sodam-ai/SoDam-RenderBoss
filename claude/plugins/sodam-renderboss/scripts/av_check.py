#!/usr/bin/env python3
"""av_check.py: numbers about a narration or a video (nothing is judged, written or sent).

  pace   How fast is the narration? From a script text (Korean syllables = Hangul letters) and a WAV sound file:
         syllables per second with the pauses inside the speech, without them, and over the whole file, plus the
         list of pauses. There is no speech recognition: the speed is the script text divided by the sound length.
  duration  How long is a video or sound file? Asked from an ffmpeg program that YOU name (--ffmpeg or the
         RENDERBOSS_FFMPEG variable). Only the length in the file header and which kinds of stream it has.
  sheet  Numbers about the pictures of a video (same ffmpeg rule as `duration`): sample times, where the picture changes a
         lot (measured on small grey copies of the frames), and for every sample the brightness numbers. With
         --picture the answer also carries a contact sheet (a PNG, as base64 text inside the one JSON answer); this
         program never saves it: you decode and save it yourself. Nothing is looked at by this program.
  compare  How different are the first and last moments of a video from two reference pictures (--first, --last)?
         Up to 5 samples in the first 2 seconds against --first, up to 5 in the last 2 seconds (of the file) against
         --last: difference numbers only, no picture comes out. PNG or JPEG references (8 bit, opaque, no rotation
         note); when the shape of picture and video differ by more than 2 percent no difference is given. Needs
         Pillow (it is in requirements.txt) and the same ffmpeg rule as `duration`.

This program gives NUMBERS and a list of what it could not see. It never says that something is good, bad, passed or
failed. Every answer carries "human_review_required": true, and a person has to listen. It cannot hear: the
unseen_report (the format of the "unseen" sheet UNSEEN-F, schema 1) always lists the sound as "measured only, not heard".

Exit code: 0 at least one number was produced (this does NOT mean that every input was measured: see "measured" and
"unmeasured"), 2 the input was refused (nothing measured, nothing written; one short JSON line with a fixed cause),
3 the input was accepted but nothing could be measured.

Reads only the files you name (absolute paths, no link, no network share, no special name). Writes no file at all,
not even compiled Python files (nothing is saved, nothing is cleaned up: the only way out is the standard output).
Uses no network. `pace` uses no other program (a WAV file is read with the standard
library). `duration` and `sheet` run the ffmpeg you name as a separate program (it is not shipped here and is trusted by you: the
path checks below only catch mistakes and planted files, they are not a defence against a harmful ffmpeg). The check
of a path and the opening of the file are two steps, so a file swapped in between is not excluded. `sheet` and `compare` ask
ffmpeg many times: before and after every call the file is checked again (same drive, size, change time), and a run in which a change
was seen is refused as a whole; a change that falls between two checks and leaves no trace is not seen.
All limits below are START VALUES (estimates), shown again in every answer under "thresholds"; the pass line is not ours.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # before any import below: this program must not leave a __pycache__ folder

import argparse
import array
import base64
import json
import math
import operator
import os
import re
import stat
import struct
import subprocess
import threading
import time
import unicodedata
import warnings
import wave
import zlib
from io import BytesIO

PROGRAM_NAME = "av_check.py"
SCHEMA = 1
COMMANDS = ("pace", "duration", "sheet", "compare")

MAX_PATH_CHARS = 240
MAX_PART_CHARS = 100
MAX_WAV_BYTES = 1024 * 1024 * 1024  # a sound file is read piece by piece, so memory stays small
MAX_SCRIPT_BYTES = 1024 * 1024
MAX_AUDIO_SECONDS = 7200  # two hours (estimate)
MAX_CHANNELS = 8
MIN_RATE, MAX_RATE = 8000, 192000
MAX_PAUSES_LISTED = 200
MAX_OUTPUT_BYTES = 256 * 1024
MAX_MEDIA_BYTES = 100 * 1024 ** 3  # only the head of the file is read by this program (ffmpeg reads the header)
MAX_VIDEO_SECONDS = 100 * 3600
FFMPEG_TIMEOUT_SECONDS = 60  # the whole run of one ffmpeg call (estimate)
FFMPEG_VERSION_TIMEOUT_SECONDS = 10
FFMPEG_STOP_WAIT_SECONDS = 3  # after terminate, then after kill, and for joining a reader
FFMPEG_STDOUT_LIMIT = 64 * 1024 * 1024  # what a call may send to the standard output
FFMPEG_STDERR_KEEP = 64 * 1024  # of the text ffmpeg writes about itself only this much is kept, the rest is thrown away
FFMPEG_READ_CHUNK = 64 * 1024
BLOCK_WINDOWS = 500  # windows read at once (10 seconds)

# ---- start values (estimates, not pass lines); printed again under "thresholds" ----
WINDOW_PER_SECOND = 50  # a window is 1/50 s (20 ms): rate // 50 frames
SILENT_P95_DBFS = -60.0  # the loud part is below this: the file is treated as silent
QUIET_PERCENTILE = 0.01  # the quiet part is the 1st percentile: a narration with few pauses still shows its quiet part
MIN_LEVEL_RANGE_DB = 15.0  # loud part minus quiet part below this: music or noise under the voice, no clear pauses
SILENCE_BELOW_LOUD_DB = 30.0  # silence level = loud part (95th percentile) minus this ...
SILENCE_FLOOR_DBFS = -55.0  # ... but never below this
BLIP_WINDOWS = 3  # a sound shorter than this (60 ms) is treated as a click and counted as silence
MIN_PAUSE_WINDOWS = 13  # a pause is at least 13 windows = 0.26 s (nominal)
MIN_WINDOWS = 25  # a sound shorter than this (0.5 s) is too short to find pauses
PLAUSIBLE_MIN, PLAUSIBLE_MAX = 1.0, 12.0  # syllables per second outside this cannot be a person speaking
UNCOUNTED_WARN_RATIO = 0.05
LEVEL_FLOOR_DBFS = -120.0

CAUSES = ("audio_format_unsupported", "audio_silent", "audio_too_short", "no_clear_pauses", "script_encoding_unknown",
          "script_no_countable", "script_audio_mismatch", "ffmpeg_not_given", "ffmpeg_not_runnable", "ffmpeg_timeout",
          "ffmpeg_output_too_large", "video_no_stream", "duration_unknown", "no_frame_decoded", "picture_too_big",
          "sample_unreadable", "video_rotation_unsupported", "reference_aspect_mismatch", "reference_color_unsupported",
          "reference_orientation_unsupported", "reference_pixel_aspect_unsupported", "sample_time_out_of_range")
REFUSALS = ("usage", "path_not_absolute", "path_too_long", "path_chars", "unc_rejected", "dotdot", "device_name",
            "extension_not_allowed", "link_rejected", "missing_file", "not_regular_file", "over_size_limit",
            "format_not_recognized", "changed_while_reading", "inputs_same_file", "read_failed", "interrupted",
            "internal",
            "path_colon_rejected", "remote_drive_rejected", "ffmpeg_name_rejected", "ffmpeg_path_in_work_area",
            "image_unreadable", "image_too_many_pixels", "image_multi_frame", "image_library_missing")
# the reasons this program may print (a subset of the 13 reasons of UNSEEN-F; video and sound reasons are used here,
# render_gate.py only reserves them)
REASONS = ("measured_only", "tool_unavailable", "video_not_played", "audio_not_heard", "frames_not_sampled",
           "reference_not_opened", "unknown_value")
LIMIT_CODES = ("no_speech_recognition", "pace_estimated_from_script_text", "pause_levels_estimated",
               "pause_minimum_is_0_26_seconds", "thresholds_are_start_values", "script_has_uncounted_text",
               "script_brackets_unbalanced")
MEASURED_ITEMS = ("pace.audio_seconds", "pace.syllables", "pace.pauses", "pace.rate")
DURATION_ITEMS = ("duration.seconds", "duration.streams")
SHEET_ITEMS = ("sheet.duration", "sheet.scene_changes", "sheet.tiles")

# ---- `sheet`: the closed set of numbers and ffmpeg arguments (start values, estimates; shown again under "thresholds") ----
SHEET_FPS = 4  # the picture-change analysis looks at 4 frames per second ...
SCENE_WIDTH, SCENE_HEIGHT = 64, 36  # ... each shrunk to 64x36 grey (2,304 bytes)
SCENE_FRAME_BYTES = SCENE_WIDTH * SCENE_HEIGHT
SCENE_ANALYSIS_SECONDS = 1800  # only the first 30 minutes are analysed (estimate)
SCENE_STDOUT_LIMIT = 24 * 1024 * 1024  # 30 minutes = 16.6 MB
SCENE_DEFAULT_THRESHOLD = 28  # mean difference (0..255) to the reference frame: a start value, not a pass line
SCENE_MIN_GAP_FRAMES = SHEET_FPS  # candidates are at least 1 second apart
TILE_WIDTH, TILE_HEIGHT = 192, 108  # one sample picture (rgb24)
TILE_FRAME_BYTES = TILE_WIDTH * TILE_HEIGHT * 3
TILE_LABEL_HEIGHT, TILE_GAP, SHEET_COLUMNS = 14, 2, 6
SHEET_EVERY_DEFAULT, SHEET_EVERY_MAX = 10, 3600  # seconds between interval samples
SHEET_TILES_DEFAULT, SHEET_TILES_MAX = 24, 48
SHEET_DEADLINE_SECONDS = 240  # one deadline for all calls of one run (estimate); each call gets min(left, 60 s)
DARK_BELOW_LUMA = 16  # a sample whose mean brightness (0..255) is below this is counted as dark
UNIFORM_BELOW_STDDEV = 4  # a sample whose brightness spread is below this is counted as one flat colour
MAX_PNG_BYTES = 3 * 1024 * 1024
MAX_PICTURE_OUTPUT_BYTES = 4 * 1024 * 1024 + 256 * 1024  # the whole answer, only when a picture is asked for
FRAME_MISMATCH_RATIO = 0.1
# no sound, subtitles or data; the first real video stream only: the capital V leaves out an attached picture (cover art),
# the same stream the header check counts as video
SHEET_VIDEO_ARGS = ["-an", "-sn", "-dn", "-map", "0:V:0"]
# One clock for the whole run: the time of the file (its own start is 0). fps start_time=0 pins the first raw frame to 0
# also when the video stream starts later than the sound, and -ss of the sample calls is on the same clock.
SCENE_OUTPUT = SHEET_VIDEO_ARGS + [
    "-t", str(SCENE_ANALYSIS_SECONDS), "-vf", f"fps={SHEET_FPS}:start_time=0,scale={SCENE_WIDTH}:{SCENE_HEIGHT}:flags=area,setsar=1,format=gray",
    "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1"]
TILE_OUTPUT = SHEET_VIDEO_ARGS + [
    "-frames:v", "1", "-vf",
    (f"scale={TILE_WIDTH}:{TILE_HEIGHT}:force_original_aspect_ratio=decrease:flags=area,"
     f"pad={TILE_WIDTH}:{TILE_HEIGHT}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=rgb24"),
    "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
SHEET_LIMITS = ("ffmpeg_is_trusted_by_the_user", "nothing_was_played", "picture_not_looked_at", "samples_not_all_frames",
                "thresholds_are_start_values", "tile_time_is_requested_time", "scene_diff_measured_on_small_grey_frames",
                "colors_depend_on_ffmpeg_build", "pixel_aspect_set_to_square", "compression_noise_floor",
                "dark_scenes_may_be_missed", "dissolve_may_split_or_merge", "small_region_change_may_be_missed",
                "fast_camera_may_false_trigger", "letterbox_raises_diff", "frame_bytes_trimmed", "frame_count_mismatch",
                "tiles_capped", "scene_analysis_first_30_minutes")
SHEET_ALWAYS = SHEET_LIMITS[:15]
# ---- `compare`: two reference pictures against the first and last moments of a video (numbers only) ----
COMPARE_ITEMS = ("compare.duration", "compare.first", "compare.last")
COMPARE_WIDTH, COMPARE_HEIGHT = 256, 144  # every sample and every reference is first brought to this size ...
MEASURE_WIDTH, MEASURE_HEIGHT = 128, 72  # ... and then halved by one function (both sides) before the numbers
COMPARE_FRAME_BYTES = COMPARE_WIDTH * COMPARE_HEIGHT * 3
COMPARE_OFFSETS = (0.0, 0.5, 1.0, 1.5, 2.0)  # seconds from the start, and back from the end (estimate)
COMPARE_END_MARGIN = 0.2  # the last sample is asked this long before the end: the very last picture is often not readable
CHANGED_ABOVE = 40  # a pixel counts as changed when its mean channel difference (0..255) is above this (estimate)
BLOCK_COLUMNS, BLOCK_ROWS, WORST_BLOCKS = 16, 9, 3
ASPECT_TOLERANCE_PERCENT = 2  # of the reference shape; exactly this much is still compared
MAX_REFERENCE_BYTES = 50 * 1024 * 1024
MAX_REFERENCE_PIXELS = 40_000_000  # (estimate) larger pictures are refused before they are decoded
REFERENCE_KINDS = {".png": ("PNG", b"\x89PNG\r\n\x1a\n"), ".jpg": ("JPEG", b"\xff\xd8\xff"),
                   ".jpeg": ("JPEG", b"\xff\xd8\xff")}
PNG_MODES = {0: "L", 2: "RGB", 4: "LA", 6: "RGBA"}  # colour type of the file -> mode, only with 8 bits per value
# showinfo writes the real size, pixel shape and time of the one picture ffmpeg hands over, after it applied rotation
COMPARE_OUTPUT = SHEET_VIDEO_ARGS + [
    "-frames:v", "1", "-vf",
    f"showinfo,scale={COMPARE_WIDTH}:{COMPARE_HEIGHT}:flags=area,setsar=1,format=rgb24",
    "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
SHOWINFO = r"\[Parsed_showinfo_0 @ (?:0x)?[0-9A-Fa-f]+\] "
TIME_BASE_START = re.compile(SHOWINFO + r"config in ")
TIME_BASE_LINE = re.compile(SHOWINFO + r"config in time_base: ([0-9]{1,10})/([0-9]{1,10})(?:,.*)?")
FRAME_START = re.compile(SHOWINFO + r"n: *0 ")
FRAME_LINE = re.compile(SHOWINFO + r"n: *0 pts: *(-?[0-9]{1,18}) pts_time:.*? sar:([0-9]{1,9})/([0-9]{1,9}) "
                        r"s:([0-9]{1,5})x([0-9]{1,5}) .*")
# ffmpeg 7 writes "displaymatrix:" and ffmpeg 8 writes "Display Matrix:" for the same note of a turn
MATRIX_LINE = re.compile(r" +(?:displaymatrix|Display Matrix): (.*)")
RIGHT_ANGLE = re.compile(r"rotation of -?(?:0|90|180)(?:\.0+)? degrees")
MAPPING_LINE = re.compile(r"  Stream #0:([0-9]{1,6}) -> #0:0(?: .*)?")  # which input stream became the sample
INPUT_STREAM_LINE = re.compile(r" +Stream #0:([0-9]{1,6})(?![0-9]).*")
COMPARE_ALWAYS = ("ffmpeg_is_trusted_by_the_user", "nothing_was_played", "picture_not_looked_at", "samples_not_all_frames",
                  "thresholds_are_start_values", "colors_depend_on_ffmpeg_build", "compression_noise_floor",
                  "shrink_methods_differ", "letterbox_raises_diff", "color_profile_not_applied", "mirroring_not_checked",
                  "container_crop_not_checked", "end_times_follow_the_file_length")
COMPARE_LIMITS = COMPARE_ALWAYS + ("sample_aspect_unspecified_assumed_square", "actual_time_differs_from_requested")

# a digit is drawn with up to 7 strokes (numbers into SEGMENT_BOXES: top, upper right, lower right, bottom, lower left,
# upper left, middle); a box is (left, top, width, height) inside a 6x10 digit
SEGMENT_BOXES = ((0, 0, 6, 2), (4, 0, 2, 5), (4, 5, 2, 5), (0, 8, 6, 2), (0, 5, 2, 5), (0, 0, 2, 5), (0, 4, 6, 2))
DIGIT_SEGMENTS = {"0": "012345", "1": "12", "2": "01346", "3": "01236", "4": "1256", "5": "02356", "6": "023456", "7": "012",
                  "8": "0123456", "9": "012356"}

# the kinds of file `duration` takes: the extension decides which kind the first bytes must show (the name alone is
# not trusted: a playlist or a list file may be called .mp4)
MEDIA_KINDS = {".mp4": "mov", ".m4v": "mov", ".mov": "mov", ".m4a": "mov", ".mkv": "matroska", ".webm": "matroska",
               ".avi": "avi", ".wav": "wav", ".mp3": "mp3", ".aac": "aac", ".flac": "flac"}
MOV_BOXES = (b"ftyp", b"moov", b"mdat", b"free", b"wide")
FFMPEG_FILE_NAME = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
DURATION_LINE = re.compile(r"  Duration: (\d{2,}):(\d{2}):(\d{2})\.(\d{2})(?:, start: -?[0-9.]+)?, bitrate: (?:N/A|\d+ kb/s)")
INPUT_LINE = re.compile(r"Input #0, [A-Za-z0-9_,]+, from '")
STREAM_LINE = re.compile(r"  +Stream #0:\d+(?:\[0x[0-9a-fA-F]+\])?(?:\([A-Za-z0-9_-]*\))?: (Video|Audio): ")

BRACKET_PAIRS = {")": "(", "]": "[", "\uff09": "\uff08", "\uff3d": "\uff3b", "\u3011": "\u3010", "\u300d": "\u300c",
                 "\u300f": "\u300e"}  # () [] full-width （） ［］ and 【】 「」 『』: the closed list
BRACKET_OPENERS = frozenset(BRACKET_PAIRS.values())
JAMO_RANGES = ((0x1100, 0x11FF), (0x3130, 0x318F), (0xA960, 0xA97F), (0xD7B0, 0xD7FF))
RESERVED = frozenset({"con", "prn", "aux", "nul", *(f"com{n}" for n in range(1, 10)), *(f"lpt{n}" for n in range(1, 10))})
BAD_CHARS = re.compile(r'[\x00-\x1f<>"|?*]')
BOM = b"\xef\xbb\xbf"
XOR80 = bytes(value ^ 0x80 for value in range(256))  # 8-bit WAV is unsigned: this makes it signed


class Refusal(Exception):
    """A refusal with a fixed cause code. No path or content is ever attached."""

    def __init__(self, cause: str) -> None:
        super().__init__(cause)
        self.cause = cause


class QuietParser(argparse.ArgumentParser):
    """A bad command line is one fixed cause; nothing typed is repeated."""

    def error(self, message: str):
        raise Refusal("usage")


# ---------------------------------------------------------------- reading the two files

def link_like(status: os.stat_result) -> bool:
    """True for symbolic links and for Windows reparse points (directory junctions, mount points)."""
    return stat.S_ISLNK(status.st_mode) or bool(getattr(status, "st_file_attributes", 0) & 0x400)


def colon_allowed(text: str) -> bool:
    """A colon is allowed only right after the drive letter of a Windows absolute path (C:\\ or C:/): anywhere else it
    names a hidden data stream (a.mp4:x) or a drive-relative path (C:a.mp4). Not at all on other systems."""
    if os.name != "nt":
        return False
    return re.match(r"[A-Za-z]:[\\/]", text) is not None and ":" not in text[2:]


def is_remote_drive(drive: str) -> bool:
    """True when Windows says that the drive is a network drive (also a mapped one)."""
    if os.name != "nt" or not drive:
        return False
    try:
        import ctypes

        return ctypes.windll.kernel32.GetDriveTypeW(drive + "\\") == 4  # DRIVE_REMOTE
    except (AttributeError, OSError):
        return False


def split_absolute(text: object) -> tuple[str, list[str]]:
    """The drive (or "") and the parts of an absolute path. No UNC, no .., no special Windows name."""
    if not isinstance(text, str) or not text:
        raise Refusal("path_not_absolute")
    if len(text) > MAX_PATH_CHARS:
        raise Refusal("path_too_long")
    if BAD_CHARS.search(text):
        raise Refusal("path_chars")
    if text.startswith(("\\\\", "//")):
        raise Refusal("unc_rejected")
    if ":" in text and not colon_allowed(text):
        raise Refusal("path_colon_rejected")
    drive, rest = os.path.splitdrive(text)
    if os.name == "nt":
        if not re.fullmatch(r"[A-Za-z]:", drive) or rest[:1] not in ("\\", "/"):
            raise Refusal("path_not_absolute")
    elif not text.startswith("/"):
        raise Refusal("path_not_absolute")
    parts = [part for part in re.split(r"[\\/]+", rest) if part]
    if not parts:
        raise Refusal("path_not_absolute")
    for part in parts:
        if part in (".", ".."):
            raise Refusal("dotdot")
        if len(part) > MAX_PART_CHARS or part != part.rstrip(" ."):
            raise Refusal("path_chars")
        if part.split(".")[0].rstrip().casefold() in RESERVED:
            raise Refusal("device_name")
    return drive, parts


def same_identity(first: os.stat_result, second: os.stat_result) -> bool:
    if first.st_ino and second.st_ino and (first.st_ino != second.st_ino or first.st_dev != second.st_dev):
        return False
    return first.st_size == second.st_size and first.st_mtime_ns == second.st_mtime_ns


def walk_file(text: object, extensions: tuple[str, ...], limit: int) -> tuple[str, str, os.stat_result]:
    """Check every part of the path (no link or junction, no network drive) and the file itself (a plain file, small
    enough). Returns the drive, the checked path and its status. Nothing is opened here."""
    drive, parts = split_absolute(text)
    if os.path.splitext(parts[-1])[1].lower() not in extensions:
        raise Refusal("extension_not_allowed")
    if is_remote_drive(drive):
        raise Refusal("remote_drive_rejected")
    current = drive + os.sep
    status = None
    for part in parts:
        current = os.path.join(current, part)
        try:
            status = os.lstat(current)
        except FileNotFoundError:
            raise Refusal("missing_file") from None
        except OSError:
            raise Refusal("read_failed") from None
        if link_like(status):
            raise Refusal("link_rejected")
    if status is None or not stat.S_ISREG(status.st_mode):
        raise Refusal("not_regular_file")
    if status.st_size > limit:
        raise Refusal("over_size_limit")
    return drive, current, status


def open_input(text: object, extensions: tuple[str, ...], limit: int):
    """Open one input file for reading: absolute, no link on the way, a plain file, small enough."""
    _, current, status = walk_file(text, extensions, limit)
    try:
        handle = open(current, "rb")  # noqa: SIM115 - closed by the caller
    except OSError:
        raise Refusal("read_failed") from None
    opened = os.fstat(handle.fileno())
    if not stat.S_ISREG(opened.st_mode) or not same_identity(status, opened):
        handle.close()
        raise Refusal("changed_while_reading")
    return handle, status, current


def shown_name(text: str) -> str:
    """Only the file name, never the folders; control characters become ?."""
    name = re.split(r"[\\/]", text)[-1][:MAX_PART_CHARS]
    return "".join("?" if ord(ch) < 32 or ord(ch) == 127 else ch for ch in name)


# ---------------------------------------------------------------- the ffmpeg program (a separate, user-trusted program)

def folder_parts(folder: str) -> list[str]:
    """The drive and the folder names of a folder, resolved and in the case rule of the system."""
    real = os.path.normcase(os.path.realpath(folder))
    drive, rest = os.path.splitdrive(real)
    return [drive] + [part for part in re.split(r"[\\/]+", rest) if part]


def ffmpeg_in_area(program: str, area: str, root_exception: bool = False) -> bool:
    """True when the program stands in the folder `area` or below it. Compared folder by folder (b is not inside bc).
    A drive root as the area has an exception ONLY when asked for (root_exception, used for the current folder): then
    only a program right in the root counts. Without it, everything on that drive is inside a root."""
    home = folder_parts(os.path.dirname(program))
    wanted = folder_parts(area)
    if len(wanted) == 1 and root_exception:
        return home == wanted
    return home[:len(wanted)] == wanted


def check_ffmpeg(text: object, work_folder: str, input_folder: str) -> str:
    """The checked absolute path of the ffmpeg program, or a refusal. It must be called ffmpeg(.exe), be a plain file
    without a link on the way, and stand outside the folder we work in, the folder of the input and the output folder."""
    _, parts = split_absolute(text)
    if parts[-1].casefold() != FFMPEG_FILE_NAME:
        raise Refusal("ffmpeg_name_rejected")
    _, current, _ = walk_file(text, (os.path.splitext(FFMPEG_FILE_NAME)[1],), MAX_MEDIA_BYTES)
    # the root exception is for the current folder only: a program under the drive root of the input is inside it
    if ffmpeg_in_area(current, work_folder, True) or ffmpeg_in_area(current, input_folder):
        raise Refusal("ffmpeg_path_in_work_area")
    return current


def sniff_kind(head: bytes, extension: str) -> str | None:
    """The kind of media that the first bytes show, when it agrees with what the extension says; else None."""
    kind = MEDIA_KINDS.get(extension)
    if kind == "mov":
        return kind if head[4:8] in MOV_BOXES else None
    if kind == "matroska":
        return kind if head[:4] == b"\x1a\x45\xdf\xa3" else None
    if kind == "avi":
        return kind if head[:4] == b"RIFF" and head[8:12] == b"AVI " else None
    if kind == "wav":
        return kind if head[:4] == b"RIFF" and head[8:12] == b"WAVE" else None
    if kind == "flac":
        return kind if head[:4] == b"fLaC" else None
    if kind == "mp3":
        frame = len(head) >= 2 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0 and head[1] & 0x06 != 0
        return kind if head[:3] == b"ID3" or frame else None
    if kind == "aac":
        return kind if len(head) >= 2 and head[0] == 0xFF and head[1] & 0xF6 == 0xF0 else None
    return None


def ffmpeg_command(program: str, path: str, kind: str, loglevel: str, output: list[str],
                   before: list[str] | None = None) -> list[str]:
    """The fixed argument list: nothing from the user is put into it except the checked paths (and, in `before`, a
    start time that this program computed itself). Only the file protocol may be used to read; a movie file may not
    point to other files. `before` stands in front of -i (a seek); without it the list is what it always was."""
    command = [program, "-nostdin", "-hide_banner", "-loglevel", loglevel, "-protocol_whitelist", "file", "-f", kind]
    if kind == "mov":
        command += ["-enable_drefs", "0", "-use_absolute_path", "0"]
    return command + (before or []) + ["-i", "file:" + path] + output


def child_environment() -> dict[str, str]:
    """A small environment for the child: no keys or tokens of ours reach another program."""
    names = ("SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "TEMP", "TMP", "HOME", "USERPROFILE", "LANG", "LC_ALL")
    return {name: os.environ[name] for name in names if name in os.environ}


def stop_child(child: subprocess.Popen) -> None:
    """End the child for sure: ask, wait a little, force, wait a little."""
    for step in (child.terminate, child.kill):
        try:
            step()
        except OSError:
            pass
        try:
            child.wait(FFMPEG_STOP_WAIT_SECONDS)
            return
        except subprocess.TimeoutExpired:
            continue


def run_limited(command: list[str], timeout: float, out_limit: int, err_keep: int,
                env: dict[str, str] | None = None) -> dict:
    """Run a program without a shell. One reader thread per stream; the byte limit is applied while reading (at the
    limit the child is ended, memory never holds more than the limit); the whole run has a time limit; the child is
    always collected. `env` replaces the small environment (video_steady's Topaz run). Returns {"state": done|timeout|too_large, "code", "out", "err"}; err_keep 0 = text thrown at once."""
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        child = subprocess.Popen(
            command, shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE if err_keep else subprocess.DEVNULL, bufsize=0, close_fds=True,
            cwd=os.path.dirname(command[0]), env=child_environment() if env is None else env, creationflags=flags)
    except (OSError, ValueError):
        return {"state": "not_started", "code": None, "out": b"", "err": b""}
    over = threading.Event()
    out_parts: list[bytes] = []
    err_parts: list[bytes] = []

    def drain(stream, parts: list[bytes], keep: int, stop_at_limit: bool) -> None:
        total = 0
        while True:
            try:
                chunk = stream.read(FFMPEG_READ_CHUNK)
            except (OSError, ValueError):
                return
            if not chunk:
                return
            room = keep - total
            if room > 0:
                parts.append(chunk[:room])
            total += len(chunk)
            if stop_at_limit and total > keep:
                over.set()
                return

    readers = [threading.Thread(target=drain, args=(child.stdout, out_parts, out_limit, True), daemon=True)]
    if err_keep:
        readers.append(threading.Thread(target=drain, args=(child.stderr, err_parts, err_keep, False), daemon=True))
    state = "done"
    try:  # whatever happens below (also an interrupt from the keyboard), the finally part ends and collects the child
        for reader in readers:
            reader.start()
        deadline = time.monotonic() + timeout
        while child.poll() is None:
            if over.is_set():
                state = "too_large"
                break
            if time.monotonic() >= deadline:
                state = "timeout"
                break
            over.wait(0.02)
        if state == "done":
            for reader in readers:
                reader.join(max(0.0, deadline - time.monotonic()) + FFMPEG_STOP_WAIT_SECONDS)
            if over.is_set():
                state = "too_large"
            elif any(reader.is_alive() for reader in readers):
                state = "timeout"
    finally:
        if child.poll() is None:
            stop_child(child)
        for reader in readers:
            if reader.ident is not None:
                reader.join(FFMPEG_STOP_WAIT_SECONDS)
        for stream in (child.stdout, child.stderr):
            try:
                if stream is not None:
                    stream.close()
            except (OSError, ValueError):
                pass
    return {"state": state, "code": child.returncode, "out": b"".join(out_parts), "err": b"".join(err_parts)}


def ffmpeg_is_ffmpeg(program: str) -> bool:
    """`-version` starts with ffmpeg version: this only catches a wrong file name typed by mistake (typo protection;
    a program that lies passes: ffmpeg is trusted by the person who names it)."""
    done = run_limited([program, "-version"], FFMPEG_VERSION_TIMEOUT_SECONDS, 64 * 1024, 0)
    first = done["out"].split(b"\n", 1)[0]
    return done["state"] == "done" and done["code"] == 0 and first.startswith(b"ffmpeg version ")


def parse_duration(text: str) -> tuple[float | None, bool, bool]:
    """(seconds or None, has video, has sound) from the header of ffmpeg. Only the summary of input 0 is read: the
    indented lines right after the "Input #0" line, up to the first line that is not indented. In it there must be
    exactly one line that starts with two spaces and "Duration:", and that line alone gives the length: when it says
    N/A or is not shaped like the real one, the length is unknown (no other line is looked at: a Duration written in
    a title, a comment or the log after the summary is never taken as the length)."""
    lines = text.replace("\r", "").split("\n")
    start = next((number for number, line in enumerate(lines) if INPUT_LINE.match(line)), None)
    if start is None:
        return None, False, False
    block = []
    for line in lines[start + 1:]:
        if not line.startswith(" "):
            break
        block.append(line)
    own = [line for line in block if line.startswith("  Duration:") and not line.startswith("   ")]
    seconds = None
    match = DURATION_LINE.fullmatch(own[0]) if len(own) == 1 else None
    if match:
        hours, minutes, whole, hundredths = (int(group) for group in match.groups())
        total = hours * 3600 + minutes * 60 + whole + hundredths / 100
        if minutes < 60 and whole < 60 and 0 < total <= MAX_VIDEO_SECONDS:
            seconds = total
    kinds = set()
    for line in block:
        found = STREAM_LINE.match(line)
        if found and "(attached pic)" not in line:
            kinds.add(found.group(1))
    return seconds, "Video" in kinds, "Audio" in kinds


def probe_duration(program: str, path: str, kind: str) -> tuple[dict | None, str | None]:
    """Ask ffmpeg for the header of the file. Returns ({"seconds","video","audio"}, None) or (None, cause)."""
    if not ffmpeg_is_ffmpeg(program):
        return None, "ffmpeg_not_runnable"
    command = ffmpeg_command(program, path, kind, "info", [])
    return read_probe(run_limited(command, FFMPEG_TIMEOUT_SECONDS, FFMPEG_STDOUT_LIMIT, FFMPEG_STDERR_KEEP))


def read_probe(done: dict) -> tuple[dict | None, str | None]:
    """What the header call of ffmpeg said: ({"seconds","video","audio"}, None) or (None, cause)."""
    if done["state"] == "timeout":
        return None, "ffmpeg_timeout"
    if done["state"] == "too_large":
        return None, "ffmpeg_output_too_large"
    if done["state"] != "done" or done["code"] not in (0, 1):
        return None, "ffmpeg_not_runnable"  # with no output file, ffmpeg ends with 1 after printing the header: normal
    seconds, video, audio = parse_duration(done["err"].decode("utf-8", errors="replace"))
    if seconds is None:
        return None, "duration_unknown"
    return {"seconds": seconds, "video": video, "audio": audio}, None


# ---------------------------------------------------------------- the script text

def count_script(text: str) -> dict:
    """Hangul syllables (one letter = one syllable) in the script, also those inside brackets (counted separately).

    Digits, Latin letters, lone jamo, other letters and symbols are NOT counted (nobody can tell how "2026" or
    "CAD" is read): only their numbers are given. Spaces, punctuation and control characters are ignored.
    """
    text = unicodedata.normalize("NFC", text)  # a script typed as separate jamo (NFD) is counted as syllables
    stack: list[str] = []
    balanced = True
    syllables = inside = 0
    uncounted = {"digits": 0, "latin": 0, "jamo": 0, "other": 0}
    for char in text:
        if char in BRACKET_OPENERS:
            stack.append(char)
            continue
        if char in BRACKET_PAIRS:
            if stack and stack[-1] == BRACKET_PAIRS[char]:
                stack.pop()
            else:
                balanced = False
            continue
        code = ord(char)
        if 0xAC00 <= code <= 0xD7A3:
            syllables += 1
            inside += 1 if stack else 0
            continue
        category = unicodedata.category(char)
        if category == "Nd":
            uncounted["digits"] += 1
        elif any(low <= code <= high for low, high in JAMO_RANGES):
            uncounted["jamo"] += 1
        elif category[0] == "L" and (code < 128 or unicodedata.name(char, "").startswith("LATIN")):
            uncounted["latin"] += 1
        elif category[0] in "LMNS":
            uncounted["other"] += 1
    if stack:
        balanced = False
    total = sum(uncounted.values())
    return {
        "syllables": syllables,
        "bracket_syllables": inside if balanced else None,
        "balanced": balanced,
        "uncounted": uncounted,
        "uncounted_ratio": round(total / (syllables + total), 3) if syllables + total else None,
    }


def decode_script(data: bytes) -> str | None:
    """The script as text, or None when it is not UTF-8 text (a BOM is allowed; a binary file is not text)."""
    data = data.removeprefix(BOM)
    if b"\x00" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


# ---------------------------------------------------------------- the sound

def to_samples(data: bytes, width: int) -> array.array:
    """Signed integer samples of one block of PCM bytes (little endian in the file)."""
    if width == 1:
        samples = array.array("b")
        samples.frombytes(data.translate(XOR80))
        return samples
    if width == 2:
        samples = array.array("h")
    elif width == 3:
        padded = bytearray(len(data) // 3 * 4)
        padded[1::4] = data[0::3]
        padded[2::4] = data[1::3]
        padded[3::4] = data[2::3]
        data = bytes(padded)
        samples = array.array("i")
    else:
        samples = array.array("i")
    samples.frombytes(data)
    if sys.byteorder == "big":
        samples.byteswap()
    return samples


class WavUnsupported(Exception):
    """The file is a WAV file that this program cannot read (float samples, odd sizes, a broken header...)."""


def is_pcm(handle) -> bool:
    """True when the "fmt " chunk says integer PCM (float, A-law and the like are not read)."""
    handle.seek(12)
    for _ in range(64):
        header = handle.read(8)
        if len(header) < 8:
            return False
        size = int.from_bytes(header[4:], "little")
        if header[:4] == b"fmt ":
            body = handle.read(min(size, 40))
            tag = int.from_bytes(body[:2], "little") if len(body) >= 2 else 0
            if tag == 0xFFFE:  # extensible: only when the sub-format is PCM
                return len(body) >= 26 and body[24:26] == b"\x01\x00"
            return tag == 1
        handle.seek(size + (size & 1), 1)
    return False


def read_levels(handle) -> dict:
    """Levels in dBFS of every 20 ms window, plus the length of the sound. Reads a block at a time."""
    try:
        if not is_pcm(handle):
            raise WavUnsupported
        handle.seek(0)
        reader = wave.open(handle, "rb")  # noqa: SIM115
        channels, width, rate = reader.getnchannels(), reader.getsampwidth(), reader.getframerate()
    except Exception:  # noqa: BLE001 - any header problem is "not readable", never an error text
        raise WavUnsupported from None
    if (not 1 <= channels <= MAX_CHANNELS or width not in (1, 2, 3, 4) or not MIN_RATE <= rate <= MAX_RATE
            or array.array("i").itemsize != 4):
        raise WavUnsupported
    window = rate // WINDOW_PER_SECOND
    full_scale = float(1 << (8 * (4 if width == 3 else width) - 1))  # 24-bit samples are read shifted up to 32 bits
    levels: list[float] = []
    frames = 0
    frame_bytes = channels * width
    try:
        while True:
            chunk = reader.readframes(window * BLOCK_WINDOWS)
            whole = len(chunk) // frame_bytes
            if not whole:
                break
            frames += whole
            if frames > MAX_AUDIO_SECONDS * rate:
                raise Refusal("over_size_limit")
            samples = to_samples(chunk[:whole * frame_bytes], width)
            step = window * channels
            for start in range(0, whole // window * step, step):
                piece = samples[start:start + step]
                rms = math.sqrt(sum(map(operator.mul, piece, piece)) / step)
                levels.append(max(LEVEL_FLOOR_DBFS, 20 * math.log10(rms / full_scale)) if rms > 0 else LEVEL_FLOOR_DBFS)
            if whole * frame_bytes < len(chunk) or whole < window * BLOCK_WINDOWS:
                break
    except Refusal:
        raise
    except Exception:  # noqa: BLE001
        raise WavUnsupported from None
    return {"levels": levels, "window_frames": window, "rate": rate, "channels": channels, "frames": frames}


def percentile(sorted_values: list[float], fraction: float) -> float:
    return sorted_values[int(fraction * (len(sorted_values) - 1))]


def find_pauses(levels: list[float]) -> dict:
    """Where the speech is and where the pauses inside it are. A pure function of the window levels."""
    count = len(levels)
    if count < MIN_WINDOWS:
        return {"state": "too_short"}
    ordered = sorted(levels)
    loud, quiet = percentile(ordered, 0.95), percentile(ordered, QUIET_PERCENTILE)
    if loud < SILENT_P95_DBFS:
        return {"state": "silent"}
    if loud - quiet < MIN_LEVEL_RANGE_DB:
        return {"state": "no_clear_pauses", "range_db": loud - quiet}
    silence_level = max(loud - SILENCE_BELOW_LOUD_DB, SILENCE_FLOOR_DBFS)
    sound = [level >= silence_level for level in levels]
    index = 0
    while index < count:  # a short sound (a click) is silence
        if sound[index]:
            end = index
            while end < count and sound[end]:
                end += 1
            if end - index < BLIP_WINDOWS:
                for blip in range(index, end):
                    sound[blip] = False
            index = end
        else:
            index += 1
    if True not in sound:
        return {"state": "silent"}
    first = sound.index(True)
    last = count - 1 - sound[::-1].index(True)
    pauses: list[tuple[int, int]] = []
    index = first
    while index <= last:
        if not sound[index]:
            end = index
            while not sound[end]:
                end += 1
            if end - index >= MIN_PAUSE_WINDOWS:
                pauses.append((index, end - index))
            index = end
        else:
            index += 1
    return {"state": "ok", "first": first, "last": last, "pauses": pauses, "silence_level": silence_level,
            "range_db": loud - quiet}


# ---------------------------------------------------------------- the answer

def rate(syllables: int | None, seconds: float | None) -> float | None:
    if not syllables or not seconds or seconds <= 0:
        return None
    return round(syllables / seconds, 3)


def pace_numbers(script: dict | None, sound: dict | None, found: dict | None) -> tuple[dict, list[str]]:
    """The "pace" block and the cause codes."""
    causes: list[str] = []
    block: dict = {
        "script_syllables": None, "script_bracket_syllables": None, "script_uncounted_chars": None,
        "script_uncounted_ratio": None, "audio_seconds": None, "audio_sample_rate": None, "audio_channels": None,
        "window_frames": None, "sound_window_seconds": None, "pauses": [], "pause_count": None,
        "pause_seconds_total": None, "pauses_truncated": False, "silence_level_dbfs": None, "level_range_db": None,
        "syllables_per_second_with_pauses": None, "syllables_per_second_without_pauses": None,
        "syllables_per_second_whole_file": None, "syllables_per_second_with_pauses_excl_brackets": None,
        "syllables_per_second_without_pauses_excl_brackets": None,
        "syllables_per_second_whole_file_excl_brackets": None,
    }
    syllables = None
    if script is None:
        causes.append("script_encoding_unknown")
    else:
        block["script_syllables"] = script["syllables"]
        block["script_bracket_syllables"] = script["bracket_syllables"]
        block["script_uncounted_chars"] = script["uncounted"]
        block["script_uncounted_ratio"] = script["uncounted_ratio"]
        if script["syllables"] == 0:
            causes.append("script_no_countable")
        else:
            syllables = script["syllables"]
    seconds = None
    if sound is None:
        causes.append("audio_format_unsupported")
    else:
        seconds = sound["frames"] / sound["rate"]
        block["audio_seconds"] = round(seconds, 3)
        block["audio_sample_rate"], block["audio_channels"] = sound["rate"], sound["channels"]
        block["window_frames"] = sound["window_frames"]
    excluded = None
    if script is not None and script["bracket_syllables"] is not None and syllables:
        excluded = syllables - script["bracket_syllables"]
    whole = rate(syllables, seconds)
    mismatch = whole is not None and not PLAUSIBLE_MIN <= whole <= PLAUSIBLE_MAX
    if mismatch:
        causes.append("script_audio_mismatch")  # the three speeds stay empty; the raw numbers above stay
    if whole is not None and not mismatch:
        block["syllables_per_second_whole_file"] = whole
        block["syllables_per_second_whole_file_excl_brackets"] = rate(excluded, seconds)
    if found is not None:
        if found["state"] != "ok":
            causes.append({"too_short": "audio_too_short", "silent": "audio_silent",
                           "no_clear_pauses": "no_clear_pauses"}[found["state"]])
            if "range_db" in found:
                block["level_range_db"] = round(found["range_db"], 1)
        else:
            window_seconds = sound["window_frames"] / sound["rate"]
            pauses = found["pauses"]
            block["silence_level_dbfs"] = round(found["silence_level"], 1)
            block["level_range_db"] = round(found["range_db"], 1)
            block["sound_window_seconds"] = round((found["last"] - found["first"] + 1) * window_seconds, 3)
            block["pause_count"] = len(pauses)
            block["pause_seconds_total"] = round(sum(length for _, length in pauses) * window_seconds, 3)
            block["pauses"] = [{"start_seconds": round(start * window_seconds, 3),
                                "seconds": round(length * window_seconds, 3)} for start, length in pauses[:MAX_PAUSES_LISTED]]
            block["pauses_truncated"] = len(pauses) > MAX_PAUSES_LISTED
            if syllables and not mismatch:
                window = (found["last"] - found["first"] + 1) * window_seconds
                without = window - sum(length for _, length in pauses) * window_seconds
                block["syllables_per_second_with_pauses"] = rate(syllables, window)
                block["syllables_per_second_without_pauses"] = rate(syllables, without)
                block["syllables_per_second_with_pauses_excl_brackets"] = rate(excluded, window)
                block["syllables_per_second_without_pauses_excl_brackets"] = rate(excluded, without)
    return block, causes


def unseen_items(script: dict | None, sound: dict | None, found: dict | None, causes: list[str]) -> list[dict]:
    items: list[dict] = []

    def add(item: int, what: str, reason: str, how: str) -> None:
        items.append({"id": item, "what": what, "reason": reason, "how": how})

    if sound is None:
        add(1, "audio", "audio_not_heard", "not_checked")
    else:
        add(1, "audio", "measured_only", "measured_only")
        add(1, "audio", "audio_not_heard",
            "not_checked" if found is not None and found["state"] in ("silent", "too_short") else "measured_only")
        if "script_audio_mismatch" in causes:
            add(1, "audio", "unknown_value", "measured_only")
    if script is None or script["syllables"] == 0:
        add(2, "text", "unknown_value", "not_checked")
    order = {reason: number for number, reason in enumerate(REASONS)}
    return sorted(items, key=lambda entry: (entry["id"], order[entry["reason"]]))


def build_pace_report(names: tuple[str, str], sizes: tuple[int, int], script: dict | None,
                      sound: dict | None) -> tuple[dict, bool]:
    found = find_pauses(sound["levels"]) if sound is not None else None
    block, causes = pace_numbers(script, sound, found)
    items = unseen_items(script, sound, found, causes)
    measured = []
    if block["audio_seconds"] is not None:
        measured.append("pace.audio_seconds")
    if script is not None and script["syllables"]:
        measured.append("pace.syllables")
    if found is not None and found["state"] == "ok":
        measured.append("pace.pauses")
    if block["syllables_per_second_whole_file"] is not None:
        measured.append("pace.rate")
    limits = ["no_speech_recognition", "pace_estimated_from_script_text", "pause_levels_estimated",
              "pause_minimum_is_0_26_seconds", "thresholds_are_start_values"]
    if script is not None and script["uncounted_ratio"] is not None and script["uncounted_ratio"] > UNCOUNTED_WARN_RATIO:
        limits.append("script_has_uncounted_text")
    if script is not None and not script["balanced"]:
        limits.append("script_brackets_unbalanced")
    return {
        "schema": SCHEMA,
        "tool": "av_check",
        "command": "pace",
        "human_review_required": True,
        "inputs": [{"id": 1, "role": "audio", "name": names[0], "bytes": sizes[0]},
                   {"id": 2, "role": "script", "name": names[1], "bytes": sizes[1]}],
        "measured": measured,
        "unmeasured": [item for item in MEASURED_ITEMS if item not in measured],
        "numbers": {
            "pace": block,
            "causes": [cause for cause in CAUSES if cause in causes],
            "thresholds": {
                "window_nominal_ms": 1000 // WINDOW_PER_SECOND, "silent_p95_dbfs": SILENT_P95_DBFS, "quiet_percentile": QUIET_PERCENTILE,
                "min_level_range_db": MIN_LEVEL_RANGE_DB, "silence_below_loud_db": SILENCE_BELOW_LOUD_DB,
                "silence_floor_dbfs": SILENCE_FLOOR_DBFS, "blip_windows": BLIP_WINDOWS,
                "min_pause_windows": MIN_PAUSE_WINDOWS, "min_pause_seconds": 0.26, "min_windows": MIN_WINDOWS,
                "plausible_rate_min": PLAUSIBLE_MIN, "plausible_rate_max": PLAUSIBLE_MAX,
                "uncounted_warn_ratio": UNCOUNTED_WARN_RATIO,
            },
        },
        "unseen_report": {
            "schema": 1,
            "unseen_total": len(items),
            "unreviewed_total": None,  # this program does not know how many items were meant to be looked at
            "contradictions_total": 0,  # this program never writes a pass, so it cannot contradict one
            "coverage": "incomplete" if items else "scope_unknown",
            "unseen_items": items,
        },
        "limits": limits,
    }, bool(measured)


# ---------------------------------------------------------------- `sheet`: sample pictures of a video (nothing is written)

def still_same(path: str, status: os.stat_result, handle, extensions: tuple[str, ...] = tuple(MEDIA_KINDS),
               limit: int = MAX_MEDIA_BYTES) -> None:
    """The input must still be what it was when it was opened: the path walk again (no link, plain file, same drive,
    size and change time) and the open handle. Any difference, also a missing file, is one closed refusal."""
    try:
        _, _, now = walk_file(path, extensions, limit)
        opened = os.fstat(handle.fileno())
    except (Refusal, OSError, ValueError):
        raise Refusal("changed_while_reading") from None
    if not same_identity(status, now) or not same_identity(status, opened):
        raise Refusal("changed_while_reading")


class Guard:
    """Every ffmpeg call of one `sheet` run goes through here: the same input is checked right before and right after
    the call (a difference refuses the whole run: nothing from a mixed run is printed), and all calls share one deadline."""

    def __init__(self, path: str, status: os.stat_result, handle) -> None:
        self.path, self.status, self.handle = path, status, handle
        self.deadline = time.monotonic() + SHEET_DEADLINE_SECONDS

    def run(self, command: list[str], out_limit: int, err_keep: int) -> dict:
        still_same(self.path, self.status, self.handle)
        left = self.deadline - time.monotonic()
        if left <= 0:
            done = {"state": "timeout", "code": None, "out": b"", "err": b""}
        else:
            done = run_limited(command, min(left, FFMPEG_TIMEOUT_SECONDS), out_limit, err_keep)
        still_same(self.path, self.status, self.handle)
        return done


def scene_changes(data: bytes, threshold: int) -> tuple[int, list[dict], float]:
    """(frames, candidates, largest difference). A frame is a candidate when its mean difference (0..255) to the
    reference frame reaches the threshold and the last candidate is at least 1 second earlier; the candidate then
    becomes the reference. A cut and a slow dissolve are the same rule; slow light changes can trigger it too."""
    frames = len(data) // SCENE_FRAME_BYTES
    found: list[dict] = []
    peak = 0.0
    if frames < 2:
        return frames, found, peak
    reference = data[:SCENE_FRAME_BYTES]
    last = -SCENE_MIN_GAP_FRAMES
    for index in range(1, frames):
        frame = data[index * SCENE_FRAME_BYTES:(index + 1) * SCENE_FRAME_BYTES]
        diff = sum(map(abs, map(operator.sub, frame, reference))) / SCENE_FRAME_BYTES
        peak = max(peak, diff)
        if diff >= threshold and index - last >= SCENE_MIN_GAP_FRAMES:
            found.append({"seconds": index / SHEET_FPS, "diff": round(diff, 2)})
            reference, last = frame, index
    return frames, found, round(peak, 2)


def pick_times(duration: float, every: int, max_tiles: int, scenes: list[dict]) -> tuple[list[dict], int]:
    """The sample times: every `every` seconds from 0, plus the picture-change candidates, at most `max_tiles` (the
    candidates with the largest difference first, but half of the room stays for the even samples). An even sample
    within half a second of a candidate is dropped. Returns (samples sorted by time, how many were wanted)."""
    last = round(max(duration - 0.1, 0.0), 3)
    count = int(last // every) + 1
    scenes = [item for item in scenes if item["seconds"] <= last]  # a candidate beyond the length is not a time of the video
    chosen = sorted(scenes, key=lambda item: (-item["diff"], item["seconds"]))[:max_tiles - min(count, max_tiles // 2)]
    slots = max_tiles - len(chosen)
    if slots >= count:
        indexes = list(range(count))
    elif slots >= 2:
        indexes = [number * (count - 1) // (slots - 1) for number in range(slots)]
    else:
        indexes = [0] if slots == 1 else []
    entries = [{"seconds": round(item["seconds"], 3), "kind": "scene", "diff": item["diff"]} for item in chosen]
    for index in indexes:
        seconds = round(float(min(index * every, last)), 3)
        if all(abs(seconds - entry["seconds"]) >= 0.5 for entry in entries):
            entries.append({"seconds": seconds, "kind": "interval", "diff": None})
    return sorted(entries, key=lambda entry: entry["seconds"]), count + len(scenes)


def tile_numbers(data: bytes) -> tuple[float, float]:
    """Mean brightness and spread (0..255) of one sample picture."""
    luma = [(77 * red + 150 * green + 29 * blue) >> 8 for red, green, blue in zip(data[0::3], data[1::3], data[2::3])]
    mean = sum(luma) / len(luma)
    spread = math.sqrt(max(sum(value * value for value in luma) / len(luma) - mean * mean, 0.0))
    return round(mean, 2), round(spread, 2)


def new_facts() -> dict:
    return {"found": None, "causes": [], "partial": False, "frames": None, "expected": None, "scenes": [], "peak": None,
            "limits": [], "tiles": [], "planned": 0}


def sheet_facts(guard: Guard, program: str, path: str, kind: str, args: argparse.Namespace) -> dict:
    """Everything the ffmpeg calls gave: the length, the picture changes and the sample pictures. A call that ran out
    of time, or a frame stream that is cut, gives a partial answer (what was read stays, the rest is not claimed)."""
    facts = new_facts()
    causes = facts["causes"]
    if not ffmpeg_is_ffmpeg(program):
        causes.append("ffmpeg_not_runnable")
        return facts
    found, cause = read_probe(guard.run(ffmpeg_command(program, path, kind, "info", []), FFMPEG_STDOUT_LIMIT, FFMPEG_STDERR_KEEP))
    if found is None:
        causes.append(cause)
        facts["partial"] = cause == "ffmpeg_timeout"  # the time ran out before anything was read
        return facts
    facts["found"] = found
    if not found["video"]:
        causes.append("video_no_stream")
        return facts
    duration = found["seconds"]
    done = guard.run(ffmpeg_command(program, path, kind, "error", SCENE_OUTPUT), SCENE_STDOUT_LIMIT, 0)
    data = done["out"]
    if done["state"] in ("timeout", "too_large"):
        facts["partial"] = True
        causes.append("ffmpeg_timeout" if done["state"] == "timeout" else "ffmpeg_output_too_large")
    elif done["state"] != "done" or done["code"] != 0:
        data = b""
        causes.append("ffmpeg_not_runnable")
    elif len(data) % SCENE_FRAME_BYTES:
        facts["limits"].append("frame_bytes_trimmed")
    frames, scenes, peak = scene_changes(data, args.scene_threshold)
    if frames >= 2:
        facts["frames"], facts["scenes"], facts["peak"] = frames, scenes, peak
    if duration > SCENE_ANALYSIS_SECONDS:
        facts["limits"].append("scene_analysis_first_30_minutes")
    expected = min(int(duration * SHEET_FPS), SCENE_ANALYSIS_SECONDS * SHEET_FPS)
    facts["expected"] = expected
    if done["state"] == "done" and done["code"] == 0:
        if frames == 0:
            causes.append("no_frame_decoded")
        elif abs(frames - expected) > max(8, int(expected * FRAME_MISMATCH_RATIO)):
            facts["limits"].append("frame_count_mismatch")
    entries, facts["planned"] = pick_times(duration, args.every, args.max_tiles, facts["scenes"])
    if facts["planned"] > len(entries):
        facts["limits"].append("tiles_capped")
    for entry in entries:
        done = guard.run(ffmpeg_command(program, path, kind, "error", TILE_OUTPUT, ["-ss", f"{entry['seconds']:.3f}"]),
                         TILE_FRAME_BYTES, 0)
        if done["state"] in ("timeout", "not_started"):
            facts["partial"] = True
            causes.append("ffmpeg_timeout" if done["state"] == "timeout" else "ffmpeg_not_runnable")
            break
        entry["picture"] = done["out"] if done["state"] == "done" and done["code"] == 0 \
            and len(done["out"]) == TILE_FRAME_BYTES else None
        facts["tiles"].append(entry)
    if len(facts["tiles"]) < len(entries):
        facts["partial"] = True
    if not any(entry["picture"] for entry in facts["tiles"]) and not causes:
        causes.append("no_frame_decoded")
    return facts


def draw_box(canvas: list[bytearray], left: int, top: int, width: int, height: int, colour: bytes) -> None:
    for row in range(top, top + height):
        canvas[row][left * 3:(left + width) * 3] = colour * width


def draw_text(canvas: list[bytearray], left: int, top: int, text: str, colour: bytes) -> None:
    """Digits and a colon drawn as filled boxes (7 strokes per digit): no font file, no other library."""
    for char in text:
        if char == ":":
            draw_box(canvas, left + 1, top + 2, 2, 2, colour)
            draw_box(canvas, left + 1, top + 6, 2, 2, colour)
            left += 4
            continue
        for stroke in DIGIT_SEGMENTS[char]:
            box = SEGMENT_BOXES[int(stroke)]
            draw_box(canvas, left + box[0], top + box[1], box[2], box[3], colour)
        left += 8


def png_chunk(tag: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF)


def compose_sheet(tiles: list[dict]) -> tuple[int, int, bytes]:
    """The contact sheet as PNG bytes: SHEET_COLUMNS pictures per row, the requested time (mm:ss) under each one."""
    columns = min(len(tiles), SHEET_COLUMNS)
    rows = -(-len(tiles) // columns)
    cell_height = TILE_HEIGHT + TILE_LABEL_HEIGHT
    width = columns * (TILE_WIDTH + TILE_GAP) + TILE_GAP
    height = rows * (cell_height + TILE_GAP) + TILE_GAP
    canvas = [bytearray(bytes((64, 64, 64)) * width) for _ in range(height)]
    for number, tile in enumerate(tiles):
        left = TILE_GAP + (number % columns) * (TILE_WIDTH + TILE_GAP)
        top = TILE_GAP + (number // columns) * (cell_height + TILE_GAP)
        if tile["picture"]:
            for line in range(TILE_HEIGHT):
                canvas[top + line][left * 3:(left + TILE_WIDTH) * 3] = tile["picture"][line * TILE_WIDTH * 3:(line + 1) * TILE_WIDTH * 3]
        band = bytes((20, 20, 110)) if tile["kind"] == "scene" else bytes((20, 20, 20))
        draw_box(canvas, left, top + TILE_HEIGHT, TILE_WIDTH, TILE_LABEL_HEIGHT, band)
        whole = int(tile["seconds"])
        draw_text(canvas, left + 4, top + TILE_HEIGHT + 2, f"{whole // 60:02d}:{whole % 60:02d}", bytes((255, 255, 255)))
    raw = b"".join(b"\x00" + bytes(line) for line in canvas)
    png = (b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
           + png_chunk(b"IDAT", zlib.compress(raw, 9)) + png_chunk(b"IEND", b""))
    return width, height, png


def build_sheet_report(name: str, size: int, facts: dict, args: argparse.Namespace, cause: str | None) -> tuple[dict, int]:
    found = facts["found"]
    causes = list(facts["causes"]) + ([cause] if cause else [])
    tiles = [{"index": number + 1, "requested_seconds": tile["seconds"], "kind": tile["kind"], "scene_diff": tile["diff"],
              "has_picture": tile["picture"] is not None,
              "mean_luma": tile_numbers(tile["picture"])[0] if tile["picture"] else None,
              "luma_stddev": tile_numbers(tile["picture"])[1] if tile["picture"] else None}
             for number, tile in enumerate(facts["tiles"])]
    shown = [tile for tile in tiles if tile["has_picture"]]
    measured = []
    if found is not None:
        measured.append("sheet.duration")
    if facts["frames"] is not None:
        measured.append("sheet.scene_changes")
    if shown:
        measured.append("sheet.tiles")
    items: list[dict] = []
    if found is None or not found["video"]:
        if found is None:
            reason = "tool_unavailable" if cause in ("ffmpeg_not_given", "ffmpeg_not_runnable") or "ffmpeg_not_runnable" in causes \
                else "video_not_played"
            items.append({"id": 1, "what": "video", "reason": reason, "how": "not_checked"})
        else:
            what = "audio" if found["audio"] else "other"
            items.append({"id": 1, "what": what, "reason": "measured_only", "how": "measured_only"})
            items.append({"id": 1, "what": what, "reason": "audio_not_heard" if what == "audio" else "unknown_value",
                          "how": "measured_only"})
    else:
        for reason in ("measured_only", "video_not_played"):
            items.append({"id": 1, "what": "video", "reason": reason, "how": "measured_only"})
        items.append({"id": 1, "what": "video", "reason": "frames_not_sampled", "how": "measured_only" if shown else "not_checked"})
    order = {reason: number for number, reason in enumerate(REASONS)}
    items.sort(key=lambda entry: order[entry["reason"]])
    return {
        "schema": SCHEMA,
        "tool": "av_check",
        "command": "sheet",
        "human_review_required": True,
        "inputs": [{"id": 1, "role": "media", "name": name, "bytes": size}],
        "measured": measured,
        "unmeasured": [item for item in SHEET_ITEMS if item not in measured],
        "numbers": {
            "sheet": {
                "duration_seconds": round(found["seconds"], 2) if found else None,
                "partial": facts["partial"],
                "frames_analyzed": facts["frames"],
                "frames_expected": facts["expected"],
                "analyzed_seconds": facts["frames"] / SHEET_FPS if facts["frames"] is not None else None,
                "scene_threshold": args.scene_threshold,
                "scene_candidates": len(facts["scenes"]),
                "scene_largest_diff": facts["peak"],
                "tiles_wanted": facts["planned"],
                "tiles_total": len(tiles),
                "dark_tile_count": sum(1 for tile in shown if tile["mean_luma"] < DARK_BELOW_LUMA),
                "uniform_tile_count": sum(1 for tile in shown if tile["luma_stddev"] < UNIFORM_BELOW_STDDEV),
                "tiles": tiles,
                "picture": None,
            },
            "causes": [item for item in CAUSES if item in causes],
            "thresholds": {
                "sample_every_seconds": args.every, "max_tiles": args.max_tiles, "scene_threshold": args.scene_threshold,
                "scene_min_gap_seconds": SCENE_MIN_GAP_FRAMES // SHEET_FPS, "scene_frames_per_second": SHEET_FPS,
                "scene_frame_pixels": [SCENE_WIDTH, SCENE_HEIGHT], "scene_analysis_seconds": SCENE_ANALYSIS_SECONDS,
                "tile_pixels": [TILE_WIDTH, TILE_HEIGHT], "dark_below_luma": DARK_BELOW_LUMA,
                "uniform_below_stddev": UNIFORM_BELOW_STDDEV, "deadline_seconds": SHEET_DEADLINE_SECONDS,
            },
        },
        "unseen_report": {
            "schema": 1,
            "unseen_total": len(items),
            "unreviewed_total": None,
            "contradictions_total": 0,
            "coverage": "incomplete",
            "unseen_items": items,
        },
        "limits": [code for code in SHEET_LIMITS if code in SHEET_ALWAYS or code in facts["limits"]],
    }, 0 if shown else 3


def add_picture(report: dict, tiles: list[dict]) -> None:
    """Put the contact sheet into the report as base64 text; when it (or the whole answer) is too big, the picture is
    left out and the numbers stay."""
    sheet = report["numbers"]["sheet"]
    width, height, png = compose_sheet(tiles)
    sheet["picture"] = None
    if len(png) <= MAX_PNG_BYTES:
        sheet["picture"] = {"format": "png", "width": width, "height": height, "png_bytes": len(png),
                            "base64": base64.b64encode(png).decode("ascii")}
        before = report["measured"]
        report["measured"] = [*before, "sheet.picture"]  # first, so that the length measured is the length printed
        if len(json.dumps(report, sort_keys=True)) > MAX_PICTURE_OUTPUT_BYTES:
            sheet["picture"], report["measured"] = None, before
    if sheet["picture"] is None:
        report["numbers"]["causes"] = [item for item in CAUSES if item in (*report["numbers"]["causes"], "picture_too_big")]
        report["unmeasured"] = [*report["unmeasured"], "sheet.picture"]


def run_sheet(args: argparse.Namespace) -> int:
    handle, status, path = open_input(args.input, tuple(MEDIA_KINDS), MAX_MEDIA_BYTES)
    with handle:
        kind = sniff_kind(handle.read(16), os.path.splitext(path)[1].lower())
        if kind is None:
            raise Refusal("format_not_recognized")
        given = args.ffmpeg or os.environ.get("RENDERBOSS_FFMPEG")
        cause = None
        facts = new_facts()
        if not given:
            cause = "ffmpeg_not_given"
        else:
            program = check_ffmpeg(given, os.getcwd(), os.path.dirname(path))
            facts = sheet_facts(Guard(path, status, handle), program, path, kind, args)
    report, code = build_sheet_report(shown_name(path), status.st_size, facts, args, cause)
    if args.picture and code == 0:
        add_picture(report, facts["tiles"])
    elif args.picture:
        report["unmeasured"] = [*report["unmeasured"], "sheet.picture"]
    emit(report, MAX_PICTURE_OUTPUT_BYTES if report["numbers"]["sheet"]["picture"] else MAX_OUTPUT_BYTES)
    return code


# ---------------------------------------------------------------- `compare`

def png_header(data: bytes) -> tuple[int, int, int, int, dict[bytes, bytes]]:
    """(width, height, bits, colour type, the chunks that matter) read from the chunk list of the file itself: what the decoder
    library shows later may already be converted (16 bit to 8 bit). Only the small chunks that matter keep their body.
    Every chunk up to the end mark must carry the right check value: the decoder library does not look at all of them
    (a damaged picture part or end mark would be read as if nothing had happened)."""
    position, chunks = 8, {}
    header = None
    view = memoryview(data)
    while b"IEND" not in chunks:
        length = int.from_bytes(data[position:position + 4], "big")
        tag = data[position + 4:position + 8]
        end = position + 12 + length
        if end > len(data) or (header is None) != (tag == b"IHDR") or (tag == b"IEND" and length) \
                or zlib.crc32(view[position + 4:end - 4]) != int.from_bytes(view[end - 4:end], "big"):
            raise Refusal("image_unreadable")
        if tag == b"IHDR":
            if length != 13:
                raise Refusal("image_unreadable")
            header = data[position + 8:position + 21]
        if tag == b"acTL":
            raise Refusal("image_multi_frame")
        if tag in (b"tRNS", b"pHYs", b"IEND"):  # nothing else is kept: a file of millions of made-up chunks stays small
            chunks[tag] = data[position + 8:position + 8 + length] if tag == b"pHYs" else b""
        position = end
    width, height = int.from_bytes(header[0:4], "big"), int.from_bytes(header[4:8], "big")
    return width, height, header[8], header[9], chunks


def reference_pixels(data: bytes, kind: str, image_module) -> tuple[str | None, tuple[int, int] | None, bytes | None]:
    """(cause, (width, height), the picture as 256x144 rgb24). A cause means: this picture is not compared (its colour
    form, a rotation note or a pixel shape we would have to guess). A file that cannot be read at all is a refusal."""
    if kind == "PNG":
        width, height, bits, colour, chunks = png_header(data)
        if not width or not height:
            raise Refusal("image_unreadable")
        if width * height > MAX_REFERENCE_PIXELS:
            raise Refusal("image_too_many_pixels")
        if bits != 8 or colour not in PNG_MODES or b"tRNS" in chunks:
            return "reference_color_unsupported", None, None
        shape = chunks.get(b"pHYs")
        if shape is not None and shape[0:4] != shape[4:8]:
            return "reference_pixel_aspect_unsupported", None, None
    with image_module.open(BytesIO(data), formats=(kind,)) as image:
        width, height = image.size
        if width * height > MAX_REFERENCE_PIXELS:
            raise Refusal("image_too_many_pixels")
        if getattr(image, "n_frames", 1) != 1:
            raise Refusal("image_multi_frame")
        image.load()
        if image.mode not in ((PNG_MODES[colour],) if kind == "PNG" else ("L", "RGB")):
            return "reference_color_unsupported", None, None
        if image.getexif().get(0x0112, 1) != 1:
            return "reference_orientation_unsupported", None, None
        for name in ("jfif_density", "dpi"):
            density = image.info.get(name)
            if density is not None and density[0] != density[1]:
                return "reference_pixel_aspect_unsupported", None, None
        if image.mode in ("LA", "RGBA") and image.getchannel("A").getextrema() != (255, 255):
            return "reference_color_unsupported", None, None  # a see-through pixel: what is behind it is not ours to invent
        small = image.convert("RGB").resize((COMPARE_WIDTH, COMPARE_HEIGHT), image_module.Resampling.BOX)
        return None, (width, height), small.tobytes()


def read_reference(text: object) -> dict:
    """One reference picture: the same path rules as every input, read ONCE from the checked handle (never more than
    the limit), checked again, and only those bytes are given to the decoder."""
    extensions = tuple(REFERENCE_KINDS)
    handle, status, path = open_input(text, extensions, MAX_REFERENCE_BYTES)
    with handle:
        data = handle.read(MAX_REFERENCE_BYTES + 1)
        if len(data) > MAX_REFERENCE_BYTES:
            raise Refusal("over_size_limit")
        if len(data) != status.st_size:
            raise Refusal("changed_while_reading")
        still_same(path, status, handle, extensions, MAX_REFERENCE_BYTES)
    kind, magic = REFERENCE_KINDS[os.path.splitext(path)[1].lower()]
    if not data.startswith(magic):
        raise Refusal("format_not_recognized")
    try:
        from PIL import Image  # only this command needs it
    except ImportError:
        raise Refusal("image_library_missing") from None
    previous = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = MAX_REFERENCE_PIXELS
    try:
        cause, size, pixels = reference_pixels(data, kind, Image)
    except Refusal:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise Refusal("image_too_many_pixels") from None
    except Exception:  # noqa: BLE001 - also a decoder warning: one closed answer, no text of the library
        raise Refusal("image_unreadable") from None
    finally:
        Image.MAX_IMAGE_PIXELS = previous
    return {"name": shown_name(path), "bytes": status.st_size, "folder": os.path.dirname(path), "cause": cause,
            "size": size, "pixels": None if pixels is None else halve(pixels)}


def halve(data: bytes) -> bytes:
    """256x144 rgb24 -> 128x72: the mean of every 2x2 block, the same for the sample and for the reference."""
    row, small = COMPARE_WIDTH * 3, MEASURE_WIDTH * 3
    out = bytearray(small * MEASURE_HEIGHT)
    for line in range(MEASURE_HEIGHT):
        top, bottom = data[2 * line * row:(2 * line + 1) * row], data[(2 * line + 1) * row:(2 * line + 2) * row]
        for channel in range(3):
            upper, lower = top[channel::3], bottom[channel::3]
            out[line * small + channel:(line + 1) * small:3] = bytes(
                (a + b + c + d + 2) // 4 for a, b, c, d in zip(upper[0::2], upper[1::2], lower[0::2], lower[1::2]))
    return bytes(out)


def difference_numbers(sample: bytes, reference: bytes) -> dict:
    """Two 128x72 rgb24 pictures: the mean difference, the share of changed pixels and the 3 blocks that differ most."""
    diff = bytes(map(abs, map(operator.sub, sample, reference)))
    sums = list(map(operator.add, map(operator.add, diff[0::3], diff[1::3]), diff[2::3]))
    wide, high = MEASURE_WIDTH // BLOCK_COLUMNS, MEASURE_HEIGHT // BLOCK_ROWS
    blocks = []
    for row in range(BLOCK_ROWS):
        for column in range(BLOCK_COLUMNS):
            starts = (((row * high + line) * MEASURE_WIDTH + column * wide) * 3 for line in range(high))
            total = sum(sum(diff[start:start + wide * 3]) for start in starts)
            blocks.append((-total, row, column))
    return {"mean_abs_diff_rgb": round(sum(diff) / len(diff), 2),
            "changed_area_ratio": round(sum(1 for value in sums if value > CHANGED_ABOVE * 3) / len(sums), 4),
            "worst_blocks": [{"column": column, "row": row, "value": round(-total / (wide * high * 3), 2)}
                             for total, row, column in sorted(blocks)[:WORST_BLOCKS]]}


def selected_stream_lines(lines: list[str]) -> list[str] | None:
    """The lines ffmpeg wrote under the input stream that it says it gave to the output (side data and the like), or
    None when that cannot be told for sure. A file may hold other video streams: what they say is not about the sample."""
    mapped = [found.group(1) for found in map(MAPPING_LINE.fullmatch, lines) if found]
    start = next((number for number, line in enumerate(lines) if INPUT_LINE.match(line)), None)
    if len(mapped) != 1 or start is None:
        return None
    current, listed, own = None, 0, []
    for line in lines[start + 1:]:
        if line and not line.startswith(" "):
            break
        stream = INPUT_STREAM_LINE.fullmatch(line)
        if stream:
            current = stream.group(1)
            listed += current == mapped[0]
        elif current == mapped[0]:
            own.append(line)
    return own if listed == 1 else None


def odd_turn(line: str) -> bool:
    matrix = MATRIX_LINE.fullmatch(line)
    return matrix is not None and not RIGHT_ANGLE.fullmatch(matrix.group(1))


def frame_info(done: dict) -> tuple[dict | None, str | None]:
    """What one sample call gave: the picture plus, from the two showinfo lines, its real time after the seek, its size
    and pixel shape (after rotation). Anything missing, doubled, cut or shaped differently: this sample is unknown."""
    if done["state"] == "too_large":
        return None, "ffmpeg_output_too_large"
    if done["state"] != "done" or done["code"] != 0:
        return None, "sample_unreadable"
    if not done["out"]:
        return None, "no_frame_decoded"
    if len(done["out"]) != COMPARE_FRAME_BYTES or len(done["err"]) >= FFMPEG_STDERR_KEEP:
        return None, "sample_unreadable"  # a full text store may have lost lines
    lines = done["err"].decode("utf-8", errors="replace").replace("\r", "\n").split("\n")
    if any(map(odd_turn, lines)):
        own = selected_stream_lines(lines)
        if own is None or any(map(odd_turn, own)):  # not known whose it is: not ignored
            return None, "video_rotation_unsupported"
    bases = [line for line in lines if TIME_BASE_START.match(line)]
    firsts = [line for line in lines if FRAME_START.match(line)]
    base = TIME_BASE_LINE.fullmatch(bases[0]) if len(bases) == 1 else None
    frame = FRAME_LINE.fullmatch(firsts[0]) if len(firsts) == 1 else None
    if base is None or frame is None:
        return None, "sample_unreadable"
    num, den = int(base.group(1)), int(base.group(2))
    pts, sar_num, sar_den, width, height = (int(group) for group in frame.groups())
    unspecified = (sar_num, sar_den) == (0, 1)  # ffmpeg's way of saying that the file does not tell
    if unspecified:
        sar_num = 1
    if not (num and den and sar_num and sar_den and width and height):
        return None, "sample_unreadable"
    return {"after": pts * num / den, "shape": (width * sar_num, height * sar_den), "unspecified": unspecified,
            "picture": done["out"]}, None


def same_shape(video: tuple[int, int], reference: tuple[int, int]) -> bool:
    """Whole numbers only: |video - reference| / reference <= 2 percent."""
    ours, theirs = video[0] * reference[1], reference[0] * video[1]
    return 100 * abs(ours - theirs) <= ASPECT_TOLERANCE_PERCENT * theirs


def reduced(shape: tuple[int, int]) -> list[int]:
    common = math.gcd(*shape)
    return [shape[0] // common, shape[1] // common]


def milliseconds(seconds: float) -> int:
    """Times are added and compared as whole numbers: with fractions 1.002 - 1.000 comes out above 0.002."""
    return round(seconds * 1000)


def compare_times(duration: float) -> dict[str, list[float]]:
    """The asked times of each side. A time outside the file is left out, never moved (a short video has fewer, and the
    two sides may overlap)."""
    end = milliseconds(duration) - milliseconds(COMPARE_END_MARGIN)
    wanted = {"first": [milliseconds(offset) for offset in COMPARE_OFFSETS],
              "last": [end - milliseconds(offset) for offset in reversed(COMPARE_OFFSETS)]}
    return {side: [value / 1000 for value in values if 0 <= value <= milliseconds(duration) - 100]
            for side, values in wanted.items()}


def compare_facts(guard: Guard, program: str, path: str, kind: str) -> dict:
    """The length and, for each side, one ffmpeg call per asked time. When the time runs out the rest is not asked."""
    facts = {"found": None, "causes": [], "partial": False, "samples": {"first": [], "last": []}}
    if not ffmpeg_is_ffmpeg(program):
        facts["causes"].append("ffmpeg_not_runnable")
        return facts
    found, cause = read_probe(guard.run(ffmpeg_command(program, path, kind, "info", []), FFMPEG_STDOUT_LIMIT, FFMPEG_STDERR_KEEP))
    if found is None:
        facts["causes"].append(cause)
        facts["partial"] = cause == "ffmpeg_timeout"
        return facts
    facts["found"] = found
    if not found["video"]:
        facts["causes"].append("video_no_stream")
        return facts
    for side, times in compare_times(found["seconds"]).items():
        if len(times) < len(COMPARE_OFFSETS):
            facts["causes"].append("sample_time_out_of_range")
        for seconds in times:
            done = guard.run(ffmpeg_command(program, path, kind, "info", COMPARE_OUTPUT, ["-ss", f"{seconds:.3f}"]),
                             COMPARE_FRAME_BYTES, FFMPEG_STDERR_KEEP)
            if done["state"] in ("timeout", "not_started"):
                facts["partial"] = True
                facts["causes"].append("ffmpeg_timeout" if done["state"] == "timeout" else "ffmpeg_not_runnable")
                return facts
            info, cause = frame_info(done)
            facts["samples"][side].append((seconds, info, cause))
    return facts


def side_numbers(samples: list[tuple], reference: dict) -> tuple[dict, list[str], set[str]]:
    """The numbers of one side: every sample on its own line, then min, mean and max next to each other."""
    entries, causes, notes, actual = [], [], set(), []
    for seconds, info, cause in samples:
        entry = {"requested_seconds": seconds, "actual_seconds": None, "display_aspect": None, "mean_luma": None,
                 "luma_stddev": None, "mean_abs_diff_rgb": None, "changed_area_ratio": None, "worst_blocks": None}
        if info is not None:
            entry["actual_seconds"] = round(seconds + info["after"], 3)
            actual.append(entry["actual_seconds"])
            if abs(info["after"]) > 0.05:
                notes.add("actual_time_differs_from_requested")
            if info["unspecified"]:
                notes.add("sample_aspect_unspecified_assumed_square")
            entry["display_aspect"] = reduced(info["shape"])
            small = halve(info["picture"])
            entry["mean_luma"], entry["luma_stddev"] = tile_numbers(small)
            if reference["pixels"] is None:
                cause = reference["cause"]
            elif not same_shape(info["shape"], reference["size"]):
                cause = "reference_aspect_mismatch"
            else:
                entry.update(difference_numbers(small, reference["pixels"]))
        entry["cause"] = cause
        if cause:
            causes.append(cause)
        entries.append(entry)
    shown = [entry for entry in entries if entry["mean_luma"] is not None]
    compared = [entry for entry in entries if entry["mean_abs_diff_rgb"] is not None]
    actual.sort()
    luma = tile_numbers(reference["pixels"]) if reference["pixels"] is not None else (None, None)

    def spread(name: str, digits: int) -> dict | None:
        values = [entry[name] for entry in compared]
        if not values:
            return None
        return {"min": min(values), "mean": round(sum(values) / len(values), digits), "max": max(values)}

    return {
        "reference": {"cause": reference["cause"], "mean_luma": luma[0], "luma_stddev": luma[1],
                      "display_aspect": None if reference["size"] is None else reduced(reference["size"])},
        "samples_wanted": len(COMPARE_OFFSETS),
        "samples": entries,
        "compared_count": len(compared),
        "distinct_frame_count": sum(1 for number, value in enumerate(actual) if not number or milliseconds(value) - milliseconds(actual[number - 1]) > 2),
        "dark_frame_count": sum(1 for entry in shown if entry["mean_luma"] < DARK_BELOW_LUMA),
        "uniform_frame_count": sum(1 for entry in shown if entry["luma_stddev"] < UNIFORM_BELOW_STDDEV),
        "mean_abs_diff_rgb": spread("mean_abs_diff_rgb", 2),
        "changed_area_ratio": spread("changed_area_ratio", 4),
    }, causes, notes


def build_compare_report(name: str, size: int, references: dict, facts: dict, cause: str | None) -> tuple[dict, int]:
    found = facts["found"]
    causes = list(facts["causes"]) + ([cause] if cause else [])
    sides, notes = {}, set()
    for side, reference in references.items():
        sides[side], more, noted = side_numbers(facts["samples"][side], reference)
        causes += more + ([reference["cause"]] if reference["cause"] else [])
        notes |= noted
    compared = [side for side in references if sides[side]["compared_count"]]
    measured = (["compare.duration"] if found is not None else []) + [f"compare.{side}" for side in compared]
    seen = any(entry["mean_luma"] is not None for side in references for entry in sides[side]["samples"])
    items: list[dict] = []
    if found is None or not found["video"]:
        if found is None:
            reason = "tool_unavailable" if cause == "ffmpeg_not_given" or "ffmpeg_not_runnable" in causes else "video_not_played"
            items.append({"id": 1, "what": "video", "reason": reason, "how": "not_checked"})
        else:
            what = "audio" if found["audio"] else "other"
            items.append({"id": 1, "what": what, "reason": "measured_only", "how": "measured_only"})
            items.append({"id": 1, "what": what, "reason": "audio_not_heard" if what == "audio" else "unknown_value",
                          "how": "measured_only"})
    else:
        for reason in ("measured_only", "video_not_played"):
            items.append({"id": 1, "what": "video", "reason": reason, "how": "measured_only"})
        items.append({"id": 1, "what": "video", "reason": "frames_not_sampled", "how": "measured_only" if seen else "not_checked"})
    for number, side in enumerate(references, start=2):
        items.append({"id": number, "what": "image", "reason": "measured_only" if side in compared else "unknown_value",
                      "how": "measured_only" if side in compared else "not_checked"})
    order = {reason: number for number, reason in enumerate(REASONS)}
    items.sort(key=lambda entry: (order[entry["reason"]], entry["id"]))
    return {
        "schema": SCHEMA,
        "tool": "av_check",
        "command": "compare",
        "human_review_required": True,
        "inputs": [{"id": 1, "role": "media", "name": name, "bytes": size}] + [
            {"id": number, "role": f"reference_{side}", "name": reference["name"], "bytes": reference["bytes"]}
            for number, (side, reference) in enumerate(references.items(), start=2)],
        "measured": measured,
        "unmeasured": [item for item in COMPARE_ITEMS if item not in measured],
        "numbers": {
            "compare": {"duration_seconds": round(found["seconds"], 2) if found else None, "partial": facts["partial"], **sides},
            "causes": [item for item in CAUSES if item in causes],
            "thresholds": {
                "sample_offsets_seconds": list(COMPARE_OFFSETS), "end_margin_seconds": COMPARE_END_MARGIN,
                "changed_above": CHANGED_ABOVE, "blocks": [BLOCK_COLUMNS, BLOCK_ROWS],
                "decoded_pixels": [COMPARE_WIDTH, COMPARE_HEIGHT], "measured_pixels": [MEASURE_WIDTH, MEASURE_HEIGHT],
                "aspect_tolerance_percent": ASPECT_TOLERANCE_PERCENT, "dark_below_luma": DARK_BELOW_LUMA,
                "uniform_below_stddev": UNIFORM_BELOW_STDDEV, "reference_max_bytes": MAX_REFERENCE_BYTES,
                "reference_max_pixels": MAX_REFERENCE_PIXELS, "deadline_seconds": SHEET_DEADLINE_SECONDS,
            },
        },
        "unseen_report": {
            "schema": 1,
            "unseen_total": len(items),
            "unreviewed_total": None,
            "contradictions_total": 0,
            "coverage": "incomplete",
            "unseen_items": items,
        },
        "limits": [code for code in COMPARE_LIMITS if code in COMPARE_ALWAYS or code in notes],
    }, 0 if compared else 3


def run_compare(args: argparse.Namespace) -> int:
    handle, status, path = open_input(args.input, tuple(MEDIA_KINDS), MAX_MEDIA_BYTES)
    with handle:
        kind = sniff_kind(handle.read(16), os.path.splitext(path)[1].lower())
        if kind is None:
            raise Refusal("format_not_recognized")
        references = {"first": read_reference(args.first), "last": read_reference(args.last)}
        given = args.ffmpeg or os.environ.get("RENDERBOSS_FFMPEG")
        cause = None
        facts = {"found": None, "causes": [], "partial": False, "samples": {"first": [], "last": []}}
        if not given:
            cause = "ffmpeg_not_given"
        else:
            for folder in (references["first"]["folder"], references["last"]["folder"]):
                check_ffmpeg(given, os.getcwd(), folder)  # not a program that lies next to one of the pictures either
            program = check_ffmpeg(given, os.getcwd(), os.path.dirname(path))
            facts = compare_facts(Guard(path, status, handle), program, path, kind)
    report, code = build_compare_report(shown_name(path), status.st_size, references, facts, cause)
    emit(report)
    return code


_started = False  # an answer has begun to go out: nothing more may follow it
_broken = False  # ... and it was cut off: nothing more may be flushed either


def emit(report: dict, limit: int = MAX_OUTPUT_BYTES) -> None:
    global _started, _broken
    text = json.dumps(report, sort_keys=True)  # ASCII only: a file name in Korean is escaped
    if len(text) > limit:
        raise Refusal("internal")
    _started = True
    try:
        sys.stdout.write(text + "\n")
        sys.stdout.flush()
    except BaseException:  # Ctrl+C too
        _broken = True
        raise


def refuse(command: str, cause: str) -> int:
    try:
        emit({"schema": SCHEMA, "tool": "av_check", "command": command, "error": "input_rejected", "cause": cause})
    except (OSError, KeyboardInterrupt):
        pass  # the refusal could not be sent whole: the exit code still says it
    return 2


def build_duration_report(name: str, size: int, found: dict | None, cause: str | None) -> tuple[dict, bool]:
    items: list[dict] = []
    if found is None:
        reason = "tool_unavailable" if cause in ("ffmpeg_not_given", "ffmpeg_not_runnable") else "video_not_played"
        items.append({"id": 1, "what": "video", "reason": reason, "how": "not_checked"})
    else:
        what = "video" if found["video"] else "audio" if found["audio"] else "other"
        second = "video_not_played" if found["video"] else "audio_not_heard" if found["audio"] else "unknown_value"
        items.append({"id": 1, "what": what, "reason": "measured_only", "how": "measured_only"})
        items.append({"id": 1, "what": what, "reason": second, "how": "measured_only"})
        if what == "other":
            cause = "video_no_stream"  # a length, but no stream of video or sound was found in the header
    order = {reason: number for number, reason in enumerate(REASONS)}
    items.sort(key=lambda entry: order[entry["reason"]])
    block = {"seconds": round(found["seconds"], 2) if found else None,
             "has_video_stream": found["video"] if found else None,
             "has_audio_stream": found["audio"] if found else None}
    measured = list(DURATION_ITEMS) if found else []
    return {
        "schema": SCHEMA,
        "tool": "av_check",
        "command": "duration",
        "human_review_required": True,
        "inputs": [{"id": 1, "role": "media", "name": name, "bytes": size}],
        "measured": measured,
        "unmeasured": [item for item in DURATION_ITEMS if item not in measured],
        "numbers": {"duration": block, "causes": [cause] if cause else []},
        "unseen_report": {
            "schema": 1,
            "unseen_total": len(items),
            "unreviewed_total": None,
            "contradictions_total": 0,
            "coverage": "incomplete",
            "unseen_items": items,
        },
        "limits": ["duration_from_file_header", "ffmpeg_is_trusted_by_the_user", "nothing_was_played"],
    }, found is not None


def run_duration(args: argparse.Namespace) -> int:
    handle, status, path = open_input(args.input, tuple(MEDIA_KINDS), MAX_MEDIA_BYTES)
    with handle:
        kind = sniff_kind(handle.read(16), os.path.splitext(path)[1].lower())
        if kind is None:
            raise Refusal("format_not_recognized")
        given = args.ffmpeg or os.environ.get("RENDERBOSS_FFMPEG")
        found = cause = None
        if not given:
            cause = "ffmpeg_not_given"
        else:
            program = check_ffmpeg(given, os.getcwd(), os.path.dirname(path))
            found, cause = probe_duration(program, path, kind)
        if not same_identity(status, os.fstat(handle.fileno())):
            raise Refusal("changed_while_reading")
    report, measured = build_duration_report(shown_name(path), status.st_size, found, cause)
    emit(report)
    return 0 if measured else 3


def run_pace(args: argparse.Namespace) -> int:
    audio, audio_status, audio_path = open_input(args.audio, (".wav",), MAX_WAV_BYTES)
    try:
        script_file, script_status, script_path = open_input(args.script, (".txt",), MAX_SCRIPT_BYTES)
    except Refusal:
        audio.close()
        raise
    with audio, script_file:
        if os.path.samestat(os.fstat(audio.fileno()), os.fstat(script_file.fileno())):
            raise Refusal("inputs_same_file")
        head = audio.read(12)
        audio.seek(0)
        if head[:4] != b"RIFF" or head[8:12] != b"WAVE":
            raise Refusal("format_not_recognized")
        data = script_file.read(MAX_SCRIPT_BYTES + 1)
        if len(data) > MAX_SCRIPT_BYTES:
            raise Refusal("over_size_limit")
        text = decode_script(data)
        script = count_script(text) if text is not None else None
        try:
            sound = read_levels(audio)
        except WavUnsupported:
            sound = None
        for handle, status in ((audio, audio_status), (script_file, script_status)):
            if not same_identity(status, os.fstat(handle.fileno())):
                raise Refusal("changed_while_reading")
    report, measured = build_pace_report((shown_name(audio_path), shown_name(script_path)),
                                         (audio_status.st_size, script_status.st_size), script, sound)
    emit(report)
    return 0 if measured else 3


def whole_number(low: int, high: int):
    """An argparse type: only digits, inside the range (the text is never kept: the number is what goes on)."""
    def parse(text: str) -> int:
        if not re.fullmatch(r"[0-9]{1,6}", text) or not low <= int(text) <= high:
            raise argparse.ArgumentTypeError("range")
        return int(text)
    return parse


def build_parser() -> argparse.ArgumentParser:
    parser = QuietParser(prog=PROGRAM_NAME, description=__doc__, allow_abbrev=False,
                         formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True, parser_class=QuietParser)
    pace = commands.add_parser("pace", help="syllables per second of a narration (script text + WAV sound)",
                               allow_abbrev=False)
    pace.add_argument("--audio", required=True, help="absolute path of a .wav sound file")
    pace.add_argument("--script", required=True, help="absolute path of the script, a UTF-8 .txt file")
    duration = commands.add_parser("duration", help="length of a video or sound file, asked from your ffmpeg program",
                                   allow_abbrev=False)
    duration.add_argument("--input", required=True, help="absolute path of a video or sound file")
    duration.add_argument("--ffmpeg", help="absolute path of ffmpeg (else the RENDERBOSS_FFMPEG variable)")
    sheet = commands.add_parser("sheet", help="sample pictures of a video: times, picture changes, brightness numbers",
                                allow_abbrev=False)
    sheet.add_argument("--input", required=True, help="absolute path of a video file")
    sheet.add_argument("--ffmpeg", help="absolute path of ffmpeg (else the RENDERBOSS_FFMPEG variable)")
    sheet.add_argument("--every", type=whole_number(1, SHEET_EVERY_MAX), default=SHEET_EVERY_DEFAULT,
                       help="seconds between the even samples (1..3600, default 10)")
    sheet.add_argument("--max-tiles", dest="max_tiles", type=whole_number(1, SHEET_TILES_MAX), default=SHEET_TILES_DEFAULT,
                       help="most sample pictures (1..48, default 24)")
    sheet.add_argument("--scene-threshold", dest="scene_threshold", type=whole_number(1, 255), default=SCENE_DEFAULT_THRESHOLD,
                       help="mean difference (1..255) that counts as a picture change (default 28, a start value)")
    sheet.add_argument("--picture", action="store_true",
                       help="also put the contact sheet (PNG, base64 text) into the answer; nothing is saved by this program")
    compare = commands.add_parser("compare", help="difference numbers: first and last moments of a video against two pictures",
                                  allow_abbrev=False)
    compare.add_argument("--input", required=True, help="absolute path of a video file")
    compare.add_argument("--first", required=True, help="absolute path of the reference picture of the start (PNG or JPEG)")
    compare.add_argument("--last", required=True, help="absolute path of the reference picture of the end (PNG or JPEG)")
    compare.add_argument("--ffmpeg", help="absolute path of ffmpeg (else the RENDERBOSS_FFMPEG variable)")
    compare.set_defaults(run=run_compare)
    pace.set_defaults(run=run_pace)
    duration.set_defaults(run=run_duration)
    sheet.set_defaults(run=run_sheet)
    return parser


def main(argv: list[str] | None = None) -> int:
    global _started, _broken
    _started = _broken = False
    words = list(sys.argv[1:] if argv is None else argv)
    command = words[0] if words and words[0] in COMMANDS else "unknown"
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        try:
            args = build_parser().parse_args(words)
            return args.run(args)
        except Refusal as refusal:
            return refuse(command, refusal.cause)
        except KeyboardInterrupt:
            return 2 if _started else refuse(command, "interrupted")
        except Exception:  # noqa: BLE001 - one fixed answer: no text of the failure can reach the screen
            return 2 if _started else refuse(command, "internal")


if __name__ == "__main__":
    result = main()
    if _broken:
        os._exit(result)  # never flush after a cut answer (the last flush of Python would print the failure)
    raise SystemExit(result)
