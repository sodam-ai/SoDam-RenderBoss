#!/usr/bin/env python3
"""av_check.py: numbers about a narration (PR-A: the `pace` command only; nothing is judged, written or sent).

  pace   How fast is the narration? From a script text (Korean syllables = Hangul letters) and a WAV sound file:
         syllables per second with the pauses inside the speech, without them, and over the whole file, plus the
         list of pauses. There is no speech recognition: the speed is the script text divided by the sound length.

This program gives NUMBERS and a list of what it could not see. It never says that something is good, bad, passed or
failed. Every answer carries "human_review_required": true, and a person has to listen. It cannot hear: the
unseen_report (the format of the "unseen" sheet UNSEEN-F, schema 1) always lists the sound as "measured only, not heard".

Exit code: 0 at least one number was produced (this does NOT mean that every input was measured: see "measured" and
"unmeasured"), 2 the input was refused (nothing measured, nothing written; one short JSON line with a fixed cause),
3 the input was accepted but nothing could be measured.

Reads only the two files you name (absolute paths, no link, no network share, no special name). Writes no file at all,
not even compiled Python files. Uses no network and no other program (a WAV file is read with the standard library).
All limits below are START VALUES (estimates), shown again in every answer under "thresholds"; the pass line is not ours.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # before any import below: this program must not leave a __pycache__ folder

import argparse
import array
import json
import math
import operator
import os
import re
import stat
import unicodedata
import warnings
import wave

PROGRAM_NAME = "av_check.py"
SCHEMA = 1
COMMANDS = ("pace",)

MAX_PATH_CHARS = 240
MAX_PART_CHARS = 100
MAX_WAV_BYTES = 1024 * 1024 * 1024  # a sound file is read piece by piece, so memory stays small
MAX_SCRIPT_BYTES = 1024 * 1024
MAX_AUDIO_SECONDS = 7200  # two hours (estimate)
MAX_CHANNELS = 8
MIN_RATE, MAX_RATE = 8000, 192000
MAX_PAUSES_LISTED = 200
MAX_OUTPUT_BYTES = 256 * 1024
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
          "script_no_countable", "script_audio_mismatch")
REFUSALS = ("usage", "path_not_absolute", "path_too_long", "path_chars", "unc_rejected", "dotdot", "device_name",
            "extension_not_allowed", "link_rejected", "missing_file", "not_regular_file", "over_size_limit",
            "format_not_recognized", "changed_while_reading", "inputs_same_file", "read_failed", "interrupted",
            "internal")
# the reasons this program may print (a subset of the 13 reasons of UNSEEN-F; video and sound reasons are used here,
# render_gate.py only reserves them)
REASONS = ("measured_only", "tool_unavailable", "video_not_played", "audio_not_heard", "frames_not_sampled",
           "reference_not_opened", "unknown_value")
LIMIT_CODES = ("no_speech_recognition", "pace_estimated_from_script_text", "pause_levels_estimated",
               "pause_minimum_is_0_26_seconds", "thresholds_are_start_values", "script_has_uncounted_text",
               "script_brackets_unbalanced")
MEASURED_ITEMS = ("pace.audio_seconds", "pace.syllables", "pace.pauses", "pace.rate")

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


def open_input(text: object, extensions: tuple[str, ...], limit: int):
    """Open one input file for reading: absolute, no link on the way, a plain file, small enough."""
    drive, parts = split_absolute(text)
    if os.path.splitext(parts[-1])[1].lower() not in extensions:
        raise Refusal("extension_not_allowed")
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


def emit(report: dict) -> None:
    text = json.dumps(report, sort_keys=True)  # ASCII only: a file name in Korean is escaped
    if len(text) > MAX_OUTPUT_BYTES:
        raise Refusal("internal")
    sys.stdout.write(text + "\n")
    sys.stdout.flush()


def refuse(command: str, cause: str) -> int:
    emit({"schema": SCHEMA, "tool": "av_check", "command": command, "error": "input_rejected", "cause": cause})
    return 2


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


def build_parser() -> argparse.ArgumentParser:
    parser = QuietParser(prog=PROGRAM_NAME, description=__doc__, allow_abbrev=False,
                         formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True, parser_class=QuietParser)
    pace = commands.add_parser("pace", help="syllables per second of a narration (script text + WAV sound)",
                               allow_abbrev=False)
    pace.add_argument("--audio", required=True, help="absolute path of a .wav sound file")
    pace.add_argument("--script", required=True, help="absolute path of the script, a UTF-8 .txt file")
    return parser


def main(argv: list[str] | None = None) -> int:
    words = list(sys.argv[1:] if argv is None else argv)
    command = words[0] if words and words[0] in COMMANDS else "unknown"
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        try:
            return run_pace(build_parser().parse_args(words))
        except Refusal as refusal:
            return refuse(command, refusal.cause)
        except KeyboardInterrupt:
            return refuse(command, "interrupted")
        except Exception:  # noqa: BLE001 - one fixed answer: no text of the failure can reach the screen
            return refuse(command, "internal")


if __name__ == "__main__":
    raise SystemExit(main())
