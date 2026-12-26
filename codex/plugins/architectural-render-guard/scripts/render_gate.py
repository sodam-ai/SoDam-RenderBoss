#!/usr/bin/env python3
"""render_gate.py: a read-only gate for realistic-render work (nothing is generated, sent or changed).

  check   For every item of a request list: record the size of the original picture, give two hints about how
          "realistic-input friendly" it is (a repeated-block grid score and the share of empty, flat area),
          record the size of the result picture, say how much larger than the original it is (and flag it above a
          limit), and look at the real files of the derived pictures (thumbnail, before/after, vertical crop).

review   Print a frame for the "other eyes" review records (--template), or check a record list you typed
          (--record) and print it back with a tool-assigned number per record. A record may list what its
          reviewer could not see (unseen, closed reason codes); the answer counts them in unseen_report, never
          as a pass. Nothing is stored by this program.

video-check  Before pictures go into a video: for every cut of a cut list (--cuts) say whether the record list
          (--record) lets exactly THOSE file bytes through. Records are matched by the sha256 of the file, a
          representative cut of each kind (interior, exterior) needs an accepted pass record of a person for that
          file, a cut marked representative_people needs one too (it is not counted as the representative of its
          kind), and the exit code is 0 only when every cut is ready.

The empty-area hint counts 8x8 cells without any edge detail, and the edge filter also sees the picture border, so
even a completely blank picture shows about 886 per mille, never 1000; the level 700 is a hint level for that.

Pictures: PNG, JPEG or WEBP, one frame, 8 bits per colour.
Of 16-bit PNG files, only gray without alpha (PNG type 0) is rejected; RGB, gray with alpha and RGBA (types 2, 4 and 6) are reduced to 8-bit and accepted.
Integer and float pictures are refused too. A hint is raised AT its level or
above (a score of exactly 500 per mille for a grid, 700 for empty area); an enlargement only ABOVE its limit.
The items are named in the answer by their NUMBER (their place in the request list, from 1); a typed id is checked
but never printed back, and the review records use the same numbers.

What check and review say is a HINT for a person, never a verdict and never a block. There "run": "ok" and exit code
0 only say that the program ran and could read every file (a declared picture that is missing counts as one that could not be read); they are not a quality judgement. The quality hints are the "findings" of
each item. The person field is always "unknown": this program has no person detector.

Everything is judged below one work folder (--root: any folder, a network folder included, but not a link; a network
folder is only read, by the operating system, and that has not been tried on this PC). Every other path (pictures, request file, derived pictures) is a short relative path below it:
no drive letter, no server name, no `..`. The work folder and every folder walked below it are held open while the
program runs. On Windows this keeps a folder, and the folders above it, from being moved or replaced after it was
checked; on other systems only the identity of each folder is kept and a move is not prevented. The program writes no
file at all (not even compiled Python files): the answer is one JSON line on the screen, so save its text by hand if
you need it. It sends nothing to a generation service or to the internet (the code uses no network module); the
pictures are only read. Reading a shared (UNC) or remote folder is done by the operating system, not by this program,
and has not been tried on this PC.
The whole command shares one size budget (the request file and every picture together).
Exit code: 0 ran and every file could be read, 1 ran but some file could not be checked (see "problems"),
2 refused or failed (one fixed sentence, nothing typed is repeated). video-check: 0 every cut is ready, 1 some cut
is not, 2 it could not be judged.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # before any import below: loading builtin_guard must not leave a __pycache__ folder

import argparse
import hashlib
import io
import json
import os
import re
import stat
import warnings

try:
    from PIL import Image, ImageChops, ImageFilter, ImageOps
except ImportError:
    print("render_gate.py: error: Pillow is missing; install requirements.txt first", file=sys.stderr)
    raise SystemExit(2) from None

PROGRAM_NAME = "render_gate.py"
SCHEMA = 1

MAX_IMAGE_BYTES = 32 * 1024 * 1024  # one picture file: the same bytes are hashed and decoded
MAX_BATCH_BYTES = 512 * 1024 * 1024  # picture bytes read by the WHOLE command (request file and pictures together)
MAX_FOLDERS = 256  # folders held open at the same time
MAX_PIXELS = 12_000_000
MIN_EDGE, MAX_EDGE = 8, 8192
MAX_ITEMS = 50
MAX_DERIVED = 8  # derived pictures per item
MAX_FILES = 400  # files read by the whole command
MAX_REQUEST_BYTES = 256 * 1024
MAX_OUTPUT_BYTES = 256 * 1024
MAX_PATH_CHARS = 240
MAX_PART_CHARS = 100
ALLOWED_FORMATS = ("PNG", "JPEG", "WEBP")
NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")
BAD_PART = re.compile(r'[\x00-\x1f<>:"|?*]')
RESERVED = frozenset({"con", "prn", "aux", "nul", *(f"com{n}" for n in range(1, 10)), *(f"lpt{n}" for n in range(1, 10))})
KINDS = ("thumbnail", "before_after", "vertical_crop")
STATES = ("review_requested", "review_recorded", "human_confirmed")  # three different things, never merged
VERDICTS = ("pass", "fail", "needs_eyes")
MODELS = ("claude", "codex", "antigravity", "gemini", "gpt", "other")  # fixed list: nothing typed is kept
MAX_REVIEWS = 150
# What a record says it could not see (UNSEEN-F format, schema 1). The 9 codes this program accepts, the 4 it only
# reserves (a record that uses one is refused: they belong to video, sound and drawings, which this program never
# looks at) and the closed lists of the other words of the answer.
UNSEEN_CODES = ("not_opened", "region_not_viewed", "text_unreadable", "detail_too_small", "mask_inside_unchecked",
                "reference_not_opened", "measured_only", "tool_unavailable", "unknown_value")
UNSEEN_RESERVED = ("video_not_played", "audio_not_heard", "frames_not_sampled", "drawing_unread")
UNSEEN_WHAT = ("image", "region", "mask", "reference", "text")
UNSEEN_HOW = ("viewed", "measured_only", "not_checked")
CONTRADICTION_CODES = ("pass_with_unseen", "measured_only_with_pass")
COVERAGE_VALUES = ("incomplete", "none_recorded", "scope_unknown")  # there is no value that says "complete"
MAX_UNSEEN = 8  # reasons of one record, and reasons of one item in the answer
# computed by the program from the reason: the input has no place for them
WHAT_OF = {"reference_not_opened": "reference", "mask_inside_unchecked": "mask", "region_not_viewed": "region",
           "text_unreadable": "text"}
HOW_OF = {"not_opened": "not_checked", "reference_not_opened": "not_checked", "tool_unavailable": "not_checked",
          "unknown_value": "not_checked", "mask_inside_unchecked": "viewed", "region_not_viewed": "viewed",
          "detail_too_small": "viewed", "text_unreadable": "viewed", "measured_only": "measured_only"}

SPACES = ("interior", "exterior")  # the two kinds of a cut; the caller names them, nothing is guessed
HEX64 = re.compile(r"[0-9a-f]{64}")  # a sha256 as this program writes it (used with fullmatch)
# Why a cut, or a kind, is not ready. Fixed sentences: nothing typed is in them.
VIDEO_REASONS = {
    "space_conflict": "the same picture is listed as interior and as exterior",
    "fail_recorded": "a record says fail for this picture",
    "user_needs_eyes": "a record of a person says that this picture still needs another look",
    "needs_eyes": "an AI asked for other eyes and there is no accepted pass record of a person for this file",
    "pass_not_seen": "every pass for this picture says that the picture was not looked at (or only measured)",
    "only_requested": "a check was only asked for; there is no result yet",
    "other_file": "the records for this cut number are about another file (the picture changed, or the order did)",
    "record_without_sha": "the records for this cut number do not say which file they are about (no sha256)",
    "no_record": "there is no record for this picture",
    "no_user_check": "this cut is marked representative or representative_people and there is no accepted pass "
                     "record of a person for this file",
    "image_not_file": "the picture is not there, or is not a plain single file",
    "image_too_large": "the picture file is larger than the size limit",
    "image_changed": "the picture changed while it was being read",
    "image_format": "the picture is not PNG, JPEG or WEBP",
    "image_unreadable": "the picture cannot be read completely",
    "image_image_size": "the picture is smaller or larger than the allowed size",
    "image_frames": "the picture has more than one frame",
    "image_depth": "the picture has more than 8 bits per colour or is not a colour or grey picture",
    "image_color": "the picture uses a colour model that is not checked",
    "representative_missing": "no cut of this kind is named as its representative",
    "representative_many": "more than one cut of this kind is named as its representative",
}
VIDEO_NOTICE = ("for cuts listed in ai_only there is no accepted pass record of a person for this file (that does not "
                "say that nobody looked); user_confirmation_claimed only means that the record file says a person "
                "confirmed that picture: who wrote the record and whether anyone looked are not "
                "verified; a cut left out of the list or a wrongly named kind cannot be noticed; files can change "
                "after this run, so compare sha256 again right before they are used; nothing is stored")

ANALYSIS_EDGE = 512  # the longest side of the picture the two hints are computed on (a box-filtered reduction)
EMPTY_CELL = 8  # side of a cell, in analysed pixels
EMPTY_EDGE = 4  # a pixel has detail when its edge strength is above this (0..255)
GRID_MIN_SIDE = 140  # the analysed picture must be at least this wide and high for the grid score
GRID_PERIODS = (8, 64)  # the repeat lengths looked at, in analysed pixels
GRID_TEXTURE = 300  # mean difference x100 below which a shift tells nothing (the picture is too flat)
GRID_LIMIT = 500  # per mille: at or above this the grid hint is raised
EMPTY_LIMIT = 700  # per mille of empty cells: at or above this the empty-area hint is raised (a hint level only)
DEFAULT_ENLARGE_LIMIT = 1250  # x1000: a result more than 1.25 times the original is flagged as enlarged
ASPECT_TOLERANCE_PERCENT = 2

# The shape of a record list, the same for review and video-check.
RECORD_RULES = ("version 1 with a list of records is required; every record has exactly the four keys item, state, "
                "model and verdict, also review_requested, where model and verdict must be null, and may add the keys "
                "unseen, a list of at most 8 reason codes, and sha256, 64 lowercase hex characters; one state and model "
                "appear once for one sha256 (without sha256: once for one item)")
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
    "batch_too_large": "the files of this command together are larger than the size limit; reading stopped",
    "limits": "too many folders would have to be held open at the same time",
    "platform": "this system cannot hold folders open safely, so nothing is read or written",
    "format": "a picture is not PNG, JPEG or WEBP",
    "unreadable": "a picture cannot be read completely",
    "image_size": "a picture is smaller or larger than the allowed size",
    "frames": "a picture has more than one frame (animation); it is not checked",
    "depth": "a picture has more than 8 bits per colour or is not a colour or grey picture; it is not checked",
    "color": "a picture uses a colour model that is not checked (CMYK and similar)",
    "requests": "the request list is not valid (version 1 with named items is required)",
    "review_records": "the review record list is not valid (" + RECORD_RULES + "; one item has at most 8 different "
                      "reasons in all its records; the same reason for one item in two records is refused (only "
                      "unknown_value is counted once), and so is a code written twice in one record; --template and "
                      "--of take a number 1..50)",
    # video-check reads the same list but has none of the rules that only review adds up over several records
    "video_records": "the review record list is not valid (" + RECORD_RULES + "; a code is written once in one "
                     "record)",
    "cuts": "the cut list is not valid (version 1 with 1..50 cuts, each with image, space (interior or exterior) "
            "and, only when wanted, representative and representative_people (true or false), lens_mm (a number) "
            "and lens_reason (text); people_none_reason (text) may stand beside cuts)",
    "files_limit": "the request list names more files than the limit",
    "output_too_large": "the answer would be larger than the output limit",
    "interrupted": "the run was interrupted",
    "internal": "the run failed for a reason that is not shown here",
}
FATAL = frozenset({"limits", "platform", "batch_too_large", "files_limit", "output_too_large", "root", "requests",
                   "review_records", "video_records", "cuts"})


# ---- Copied from retouch_check.py (R-056); tests/test_render_gate.py keeps them identical ----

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


def refuse_labelled(code: str, label: str) -> int:
    """Not a copied function: the review command says "review:" first so that its errors cannot be taken for check's."""
    if not label:
        return refuse_exit(code)
    print(f"{PROGRAM_NAME}: error: {label}{SENTENCES[code]}", file=sys.stderr)
    return 2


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


# Colour policy (by Pillow's mode, the PNG header is not read): modes I, I;16*, F are refused as "depth" (this includes
# a 16-bit grey PNG without alpha, which Pillow opens as I;16); CMYK, YCbCr, LAB, HSV as "color". A 16-bit RGB, RGBA or
# grey+alpha PNG is reduced to 8 bits by Pillow and accepted. Policy by mode, behaviour unchanged since stage 2.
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


# ------------------------------------------------------------------------------------------------- the two hints

def analysis_picture(rgb: Image.Image) -> Image.Image:
    """The grey picture the hints are computed on: at most ANALYSIS_EDGE on the long side (a box-filtered
    reduction, so the same bytes always give the same numbers)."""
    grey = rgb.convert("L")
    width, height = grey.size
    longest = max(width, height)
    if longest > ANALYSIS_EDGE:
        size = (max(1, width * ANALYSIS_EDGE // longest), max(1, height * ANALYSIS_EDGE // longest))
        grey = grey.resize(size, Image.BOX)
    return grey


def empty_share(grey: Image.Image) -> tuple[int | None, str | None]:
    """Per mille of the EMPTY_CELL x EMPTY_CELL cells that have no detail at all (no pixel with an edge strength
    above EMPTY_EDGE). None and a reason when the picture is too small to say."""
    width, height = grey.size
    columns, rows = width // EMPTY_CELL, height // EMPTY_CELL
    if columns < 2 or rows < 2:
        return None, "too_small"
    detail = grey.filter(ImageFilter.FIND_EDGES).point([255 if value > EMPTY_EDGE else 0 for value in range(256)])
    cells = detail.crop((0, 0, columns * EMPTY_CELL, rows * EMPTY_CELL)).reduce(EMPTY_CELL)
    return cells.histogram()[0] * 1000 // (columns * rows), None


def shift_difference(grey: Image.Image, shift: int, across: bool) -> int:
    """Mean absolute difference (x100, whole numbers) between the picture and itself moved by `shift` pixels."""
    width, height = grey.size
    if across:
        moved, base = grey.crop((shift, 0, width, height)), grey.crop((0, 0, width - shift, height))
    else:
        moved, base = grey.crop((0, shift, width, height)), grey.crop((0, 0, width, height - shift))
    histogram = ImageChops.difference(moved, base).histogram()
    return sum(value * count for value, count in enumerate(histogram)) * 100 // sum(histogram)


def repeat_score(grey: Image.Image, across: bool) -> int | None:
    """How sharply the picture matches ITSELF moved by one exact repeat length, against the lengths just beside it,
    per mille (1000 = a perfect repeat). A smooth fade or a plain texture has no sharp dip and scores near 0. None
    when the picture is too flat for any shift to tell anything."""
    low, high = GRID_PERIODS
    values = {shift: shift_difference(grey, shift, across) for shift in range(low - 1, high + 2)}
    best = None
    for shift in range(low, high + 1):
        beside = min(values[shift - 1], values[shift + 1])
        if beside < GRID_TEXTURE:
            continue
        score = max(0, (beside - values[shift]) * 1000 // beside)
        best = score if best is None else max(best, score)
    return best


def hints(rgb: Image.Image) -> dict:
    """The two hints of one picture. grid: a repeated-block pattern in BOTH directions (the smaller of the two
    scores). empty: the share of cells without detail. A value that cannot be computed is None with a reason."""
    grey = analysis_picture(rgb)
    width, height = grey.size
    empty, empty_reason = empty_share(grey)
    grid, grid_reason = None, None
    if width < GRID_MIN_SIDE or height < GRID_MIN_SIDE:
        grid_reason = "too_small"
    else:
        across, down = repeat_score(grey, True), repeat_score(grey, False)
        if across is None or down is None:
            grid_reason = "flat"
        else:
            grid = min(across, down)
    return {"grid_score_permille": grid, "grid_reason": grid_reason,
            "empty_permille": empty, "empty_reason": empty_reason}


# --------------------------------------------------------------------------------------------------- the request

def parse_requests(data: bytes) -> list[dict]:
    """The request list: one fixed schema. Unknown or repeated keys, NaN, floats, big numbers, deep nesting, an empty
    list, too many items or files, an unsafe id and a wrong kind are all the same refusal."""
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
    if not isinstance(document, dict) or set(document) != {"version", "items"}:
        raise Refusal("requests")
    if type(document["version"]) is not int or document["version"] != SCHEMA:
        raise Refusal("requests")
    items = document["items"]
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_ITEMS:
        raise Refusal("requests")
    ids, files = set(), 1  # the request file itself is one file
    for item in items:
        if not isinstance(item, dict) or not {"id", "original"} <= set(item) <= {"id", "original", "result", "derived"}:
            raise Refusal("requests")
        if not isinstance(item["id"], str) or not NAME.fullmatch(item["id"]) or item["id"] in ids:
            raise Refusal("requests")
        ids.add(item["id"])
        for key in ("original", "result"):
            if key in item and (not isinstance(item[key], str) or len(item[key]) > MAX_PATH_CHARS):
                raise Refusal("requests")
        derived = item.get("derived", [])
        if not isinstance(derived, list) or len(derived) > MAX_DERIVED:
            raise Refusal("requests")
        for entry in derived:
            if not isinstance(entry, dict) or set(entry) != {"kind", "path", "size"}:
                raise Refusal("requests")
            size = entry["size"]
            if (entry["kind"] not in KINDS or not isinstance(entry["path"], str) or len(entry["path"]) > MAX_PATH_CHARS
                    or not isinstance(size, list) or len(size) != 2
                    or any(type(side) is not int or not 1 <= side <= 65535 for side in size)):
                raise Refusal("requests")
        files += 1 + ("result" in item) + len(derived)
    if files > MAX_FILES:
        raise Refusal("files_limit")
    return items


# ------------------------------------------------------------------------------------------------------ checking

class Counter:
    """How many files the command has read; the limit is checked before every read."""

    def __init__(self, already: int) -> None:
        self.count = already

    def take(self) -> None:
        if self.count >= MAX_FILES:
            raise Refusal("files_limit")
        self.count += 1


def examine(guard: Guard, counter: Counter, path: str) -> tuple[dict, tuple[int, int]]:
    """Read and decode ONE picture, take its numbers, and let the decoded picture go before the next one."""
    counter.take()
    picture, _ = load_picture(guard, path)
    width, height = picture.size
    summary = {"width": width, "height": height, "bytes": picture.size_bytes, "sha256": picture.digest,
               **hints(picture.rgb)}
    return summary, (width, height)


def scale_facts(original: tuple[int, int], result: tuple[int, int], limit: int) -> dict:
    """How much larger the result is than the original (both after the EXIF turn), by whole numbers only. When the
    shape (aspect) differs by more than ASPECT_TOLERANCE_PERCENT there is no single scale: it is not given."""
    (ow, oh), (rw, rh) = original, result
    if abs(rw * oh - rh * ow) * 100 > ASPECT_TOLERANCE_PERCENT * rh * ow:
        return {"aspect_changed": True, "scale_x1000": None, "enlarged": None}
    return {"aspect_changed": False, "scale_x1000": max(rw * 1000 // ow, rh * 1000 // oh),
            "enlarged": rw * 1000 > limit * ow or rh * 1000 > limit * oh}


def derived_status(guard: Guard, counter: Counter, entry: dict) -> dict:
    """The real file of one derived picture: ok (there, and as large as declared), mismatch (there, a different
    size), missing (not there), unchecked (it could not be checked; the code says why)."""
    declared = list(entry["size"])
    record = {"kind": entry["kind"], "declared": declared, "actual": None, "sha256": None, "status": "unchecked",
              "code": None}
    try:
        spot = guard.locate(split_relative(entry["path"]))
        if spot.final is None:
            record["status"] = "missing"
            return record
        counter.take()
        data, _ = guard.read(spot, MAX_IMAGE_BYTES)
        picture = decode(data)
        record["actual"] = list(picture.size)
        record["sha256"] = picture.digest
        record["status"] = "ok" if record["actual"] == declared else "mismatch"
    except Refusal as refusal:
        if refusal.code in FATAL:
            raise
        record["code"] = refusal.code
    return record


def hint_findings(role: str, summary: dict) -> list[str]:
    found = []
    if summary["grid_score_permille"] is not None and summary["grid_score_permille"] >= GRID_LIMIT:
        found.append(f"{role}_grid_repeat")
    if summary["empty_permille"] is not None and summary["empty_permille"] >= EMPTY_LIMIT:
        found.append(f"{role}_mostly_empty")
    return found


def check_item(guard: Guard, counter: Counter, item: dict, limit: int, number: int) -> dict:
    """One item. A picture that cannot be read is a PROBLEM of that item (the others are still checked); a hint is
    a FINDING. The item is named by its NUMBER (its place in the request list, from 1): the typed id is only
    checked, never printed back. Running out of the budget or of the file limit ends the whole command instead."""
    problems: list[str] = []
    findings: list[str] = []
    record: dict = {"id": number, "original": None, "result": None, "person": "unknown", "derived": []}
    sizes: dict[str, tuple[int, int]] = {}
    for role in ("original", "result"):
        if role not in item:
            continue
        try:
            summary, size = examine(guard, counter, item[role])
        except Refusal as refusal:
            if refusal.code in FATAL:
                raise
            problems.append(f"{role}_{refusal.code}")
            continue
        record[role] = summary
        sizes[role] = size
        findings.extend(hint_findings(role, summary))
    if record["result"] is not None:
        if "original" in sizes:
            record["result"].update(scale_facts(sizes["original"], sizes["result"], limit))
            if record["result"]["aspect_changed"]:
                findings.append("aspect_changed")
            elif record["result"]["enlarged"]:
                findings.append("enlarged")
            if record["original"]["sha256"] == record["result"]["sha256"]:
                findings.append("result_is_original")
        else:
            record["result"].update({"aspect_changed": None, "scale_x1000": None, "enlarged": None})
    for entry in item.get("derived", []):
        derived = derived_status(guard, counter, entry)
        record["derived"].append(derived)
        if derived["status"] != "ok":
            findings.append(f"derived_{derived['status']}")
        if derived["status"] == "missing":
            problems.append("derived_missing")  # a declared file that is not there was not read: exit 1
        elif derived["status"] == "unchecked":
            problems.append(f"derived_{derived['code']}")
    record["findings"] = sorted(set(findings))
    record["problems"] = problems
    record["needs_other_eyes"] = bool(findings or problems)
    record["review"] = {"state": "review_requested" if record["needs_other_eyes"] else None, "model": None,
                        "verdict": None}
    return record


def check(guard: Guard, items: list[dict], limit: int) -> tuple[dict, int]:
    counter = Counter(1)
    records = [check_item(guard, counter, item, limit, number) for number, item in enumerate(items, 1)]
    problems = sum(len(record["problems"]) for record in records)
    report = {"tool": "render_gate", "schema": SCHEMA, "command": "check", "run": "ok", "items": records,
              "findings_total": sum(len(record["findings"]) for record in records),
              "needs_other_eyes": any(record["needs_other_eyes"] for record in records), "problems_total": problems,
              "limits": {"grid_limit_permille": GRID_LIMIT, "empty_limit_permille": EMPTY_LIMIT,
                         "enlarge_limit_x1000": limit, "analysis_edge": ANALYSIS_EDGE, "files": MAX_FILES},
              "notice": "hints only, never a verdict or a block; a person is never detected (always unknown); an "
                        "enlarged result is only flagged"}
    return report, 1 if problems else 0


# ------------------------------------------------------------------------------------------- the review records

REQUIRED_KEYS = frozenset({"item", "state", "model", "verdict"})


def parse_unseen(value: object) -> list[str]:
    """The optional unseen list of a record: a list of at most 8 strings (anything else is refused). A reserved code
    is refused. A listed code twice is refused. A string that is not on the list is not refused (that would let the
    caller delete it and send the record again): all of them count as ONE unknown_value, and the text typed is never
    kept or printed back."""
    if type(value) is not list or len(value) > MAX_UNSEEN:
        raise Refusal("review_records")
    found, literal = [], set()
    for code in value:
        if type(code) is not str or code in UNSEEN_RESERVED:
            raise Refusal("review_records")
        if code in UNSEEN_CODES:
            if code in literal:
                raise Refusal("review_records")
            literal.add(code)
        else:
            code = "unknown_value"
        if code not in found:
            found.append(code)
    return found


def parse_reviews(data: bytes) -> list[dict]:
    """The review record list you typed: one fixed schema, the same strict JSON as the request list. State rules:
    review_requested has no model and no verdict yet; review_recorded has a model of the fixed list AND a verdict;
    human_confirmed has a verdict and no model (a person is not a model). Anything else is the same refusal."""
    def pairs(items):
        keys = [key for key, _ in items]
        if len(set(keys)) != len(keys):
            raise Refusal("review_records")
        return dict(items)

    def refuse_value(_text):
        raise Refusal("review_records")

    def small_int(text):
        if len(text) > 6:
            raise Refusal("review_records")
        return int(text)

    try:
        document = json.loads(data.decode("utf-8"), object_pairs_hook=pairs, parse_constant=refuse_value,
                              parse_float=refuse_value, parse_int=small_int)
    except Refusal:
        raise
    except (ValueError, RecursionError):
        raise Refusal("review_records") from None
    if not isinstance(document, dict) or set(document) != {"version", "reviews"}:
        raise Refusal("review_records")
    if type(document["version"]) is not int or document["version"] != SCHEMA:
        raise Refusal("review_records")
    reviews = document["reviews"]
    if not isinstance(reviews, list) or not 1 <= len(reviews) <= MAX_REVIEWS:
        raise Refusal("review_records")
    seen = set()
    for record in reviews:
        if not isinstance(record, dict) or not REQUIRED_KEYS <= set(record) <= REQUIRED_KEYS | {"unseen", "sha256"}:
            raise Refusal("review_records")
        item, state, model, verdict = record["item"], record["state"], record["model"], record["verdict"]
        if type(item) is not int or not 1 <= item <= MAX_ITEMS or state not in STATES:
            raise Refusal("review_records")
        if model is not None and (not isinstance(model, str) or model not in MODELS):
            raise Refusal("review_records")
        if verdict is not None and (not isinstance(verdict, str) or verdict not in VERDICTS):
            raise Refusal("review_records")
        if state == "review_requested" and (model is not None or verdict is not None):
            raise Refusal("review_records")
        if state == "review_recorded" and (model is None or verdict is None):
            raise Refusal("review_records")
        if state == "human_confirmed" and (model is not None or verdict is None):
            raise Refusal("review_records")
        sha = record.get("sha256")
        if "sha256" in record and (type(sha) is not str or not HEX64.fullmatch(sha)):
            raise Refusal("review_records")
        # with a sha256 the record is about a file, so a second number for the same bytes is the same record
        key = (item, state, model) if sha is None else (state, model, sha)
        if key in seen:
            raise Refusal("review_records")
        seen.add(key)
        record["unseen"] = parse_unseen(record["unseen"]) if "unseen" in record else []
    return reviews


def numbered(records: list[dict]) -> list[dict]:
    """The numbers (review_id) are given HERE, in order, from 1: a number typed in the input is not accepted."""
    return [{"review_id": number, "item": record["item"], "state": record["state"], "model": record["model"],
             "verdict": record["verdict"], "unseen": list(record["unseen"]),
             **({"sha256": record["sha256"]} if "sha256" in record else {})}
            for number, record in enumerate(records, 1)]


REVIEW_NOTICE = ("a record is only what was typed: the tool cannot know who looked or whether they did; "
                 "nothing is stored; a verdict never blocks anything; an answer with no unseen item is not proof "
                 "that everything was seen")


def unseen_items(records: list[dict]) -> list[dict]:
    """One entry per (item, reason), counted by this program from the records (a count typed in is never read).
    what and how are worked out from the reason. An item has at most MAX_UNSEEN reasons in the answer. The same
    (item, reason) in two records is refused; only unknown_value (many unreadable texts) is counted once."""
    found, seen, per_item = [], set(), {}
    for record in records:
        for code in record["unseen"]:
            if (record["item"], code) in seen:
                if code == "unknown_value":  # a count of texts that could not be read, not a reason chosen twice
                    continue
                raise Refusal("review_records")  # UNSEEN-F: the same (id, reason) twice is refused, also across records
            seen.add((record["item"], code))
            per_item[record["item"]] = per_item.get(record["item"], 0) + 1
            if per_item[record["item"]] > MAX_UNSEEN:
                raise Refusal("review_records")
            found.append({"id": record["item"], "what": WHAT_OF.get(code, "image"), "reason": code,
                          "how": HOW_OF[code]})
    return found


def contradictions(records: list[dict]) -> list[dict]:
    """A pass that comes with unseen items, or with a measured-only item, is shown, not refused (a refusal would only
    teach the caller to leave the unseen list out)."""
    found = []
    for number, record in enumerate(records, 1):
        if record["verdict"] != "pass":
            continue
        if record["unseen"]:
            found.append({"review_id": number, "item": record["item"], "code": "pass_with_unseen"})
        if "measured_only" in record["unseen"]:
            found.append({"review_id": number, "item": record["item"], "code": "measured_only_with_pass"})
    return found


def unreviewed_count(records: list[dict], of: int | None) -> int | None:
    """Items 1..of that no review_recorded or human_confirmed record covers. Without --of the number of items is not
    known, so the answer is null (not 0)."""
    if of is None:
        return None
    reviewed = {record["item"] for record in records if record["state"] in ("review_recorded", "human_confirmed")}
    return sum(1 for number in range(1, of + 1) if number not in reviewed)


def review_report(records: list[dict], digest: str | None, of: int | None = None) -> dict:
    items, conflicts, unreviewed = unseen_items(records), contradictions(records), unreviewed_count(records, of)
    if len(items) + (unreviewed or 0) + len(conflicts) > 0:
        coverage = "incomplete"
    else:
        coverage = "scope_unknown" if unreviewed is None else "none_recorded"  # a record not written is not proof
    return {"tool": "render_gate", "schema": SCHEMA, "command": "review", "run": "ok", "reviews": numbered(records),
            "input_sha256": digest, "models": list(MODELS), "verdicts": list(VERDICTS), "notice": REVIEW_NOTICE,
            "unseen_codes": list(UNSEEN_CODES), "contradictions": conflicts,
            "unseen_report": {"schema": SCHEMA, "unseen_total": len(items), "unreviewed_total": unreviewed,
                              "contradictions_total": len(conflicts), "coverage": coverage, "unseen_items": items}}


def count_argument(text: str) -> int:
    """A number 1..MAX_ITEMS written with one or two ASCII digits (the same rule for --template and --of)."""
    if not re.fullmatch(r"[0-9]{1,2}", text) or not 1 <= int(text) <= MAX_ITEMS:
        raise Refusal("review_records")
    return int(text)


def template_records(text: str) -> list[dict]:
    """An empty frame for items 1..N (N digits only, 1..MAX_ITEMS): nothing typed is printed back."""
    return [{"item": number, "state": "review_requested", "model": None, "verdict": None, "unseen": []}
            for number in range(1, count_argument(text) + 1)]


# --------------------------------------------------------------------------------------------- the video check

CUT_KEYS = {"image", "space", "representative", "representative_people", "lens_mm", "lens_reason"}


def parse_cuts(data: bytes) -> list[dict]:
    """The cut list: one fixed schema, the same strict JSON as the other lists. The place of a cut is its number."""
    def pairs(items):
        keys = [key for key, _ in items]
        if len(set(keys)) != len(keys):
            raise Refusal("cuts")
        return dict(items)

    def refuse_value(_text):
        raise Refusal("cuts")

    def small_int(text):
        if len(text) > 6:
            raise Refusal("cuts")
        return int(text)

    def finite_float(text):  # only lens_mm may be a fraction: every other field is checked for its own type below
        value = float(text)
        if value in (float("inf"), float("-inf")):
            raise Refusal("cuts")
        return value

    try:
        document = json.loads(data.decode("utf-8"), object_pairs_hook=pairs, parse_constant=refuse_value,
                              parse_float=finite_float, parse_int=small_int)
    except Refusal:
        raise
    except (ValueError, RecursionError):
        raise Refusal("cuts") from None
    if (not isinstance(document, dict) or not {"version", "cuts"} <= set(document) <= {"version", "cuts",
                                                                                      "people_none_reason"}
            or type(document.get("people_none_reason", "")) is not str):
        raise Refusal("cuts")
    if type(document["version"]) is not int or document["version"] != SCHEMA:
        raise Refusal("cuts")
    cuts = document["cuts"]
    if not isinstance(cuts, list) or not 1 <= len(cuts) <= MAX_ITEMS:
        raise Refusal("cuts")
    for cut in cuts:
        if not isinstance(cut, dict) or not {"image", "space"} <= set(cut) <= CUT_KEYS:
            raise Refusal("cuts")
        if (not isinstance(cut["image"], str) or len(cut["image"]) > MAX_PATH_CHARS
                or not isinstance(cut["space"], str) or cut["space"] not in SPACES
                or type(cut.get("representative", False)) is not bool
                or type(cut.get("representative_people", False)) is not bool
                or type(cut.get("lens_mm", 0)) not in (int, float)
                or type(cut.get("lens_reason", "")) is not str):
            raise Refusal("cuts")
    return cuts


def looked_and_passed(record: dict) -> bool:
    """A pass that counts: it says which file it is about, and nothing in it says that the picture was not looked at."""
    return (record["verdict"] == "pass" and "sha256" in record
            and all(HOW_OF[code] == "viewed" for code in record["unseen"]))


def judge_cut(number: int, digest: str, records: list[dict], by_person_only: bool) -> tuple[str | None, str | None,
                                                                                           list[str]]:
    """(why the cut is not ready or None, who passed it, the partial reasons of the passes that count). Records of
    the same bytes decide. A record without sha256 is only ever used against the cut of its number, never for it."""
    bound = [record for record in records if record.get("sha256") == digest]
    loose = [record for record in records if "sha256" not in record and record["item"] == number]
    against = bound + loose
    passes = [record for record in bound if looked_and_passed(record)]
    by_person = any(record["state"] == "human_confirmed" for record in passes)
    checked_by = "user_confirmation_claimed" if by_person else "ai_only" if passes else None
    unseen = [code for code in UNSEEN_CODES if any(code in record["unseen"] for record in passes)]
    if any(record["verdict"] == "fail" for record in against):
        reason = "fail_recorded"
    elif any(record["state"] == "human_confirmed" and record["verdict"] == "needs_eyes" for record in against):
        reason = "user_needs_eyes"
    elif not by_person and any(record["verdict"] == "needs_eyes" for record in against):
        reason = "needs_eyes"
    elif not passes:
        if bound:
            reason = "pass_not_seen" if any(record["verdict"] == "pass" for record in bound) else "only_requested"
        elif any(record["item"] == number and "sha256" in record for record in records):
            reason = "other_file"
        else:
            reason = "record_without_sha" if loose else "no_record"
    elif by_person_only and not by_person:
        reason = "no_user_check"
    else:
        reason = None
    return reason, checked_by, unseen


def video_check(guard: Guard, cuts: list[dict], records: list[dict]) -> dict:
    """Every picture is read once, through the same held folders and the same budget as the two lists; the bytes that
    are decoded are the bytes that are hashed. A path that may not be followed ends the whole command."""
    digests, problems = [], {}
    for number, cut in enumerate(cuts, 1):
        try:
            picture, _ = load_picture(guard, cut["image"])
        except Refusal as refusal:
            if refusal.code in FATAL or refusal.code in ("path", "link", "outside"):
                raise
            problems[number] = f"image_{refusal.code}"
            digests.append(None)
            continue
        digests.append(picture.digest)
        del picture
    kinds = {}
    for cut, digest in zip(cuts, digests):
        if digest is not None:
            kinds.setdefault(digest, set()).add(cut["space"])
    entries = []
    for number, (cut, digest) in enumerate(zip(cuts, digests), 1):
        representative = cut.get("representative", False)
        if digest is None:
            reason, checked_by, unseen = problems[number], None, []
        else:
            reason, checked_by, unseen = judge_cut(number, digest, records,
                                                   representative or cut.get("representative_people", False))
            if len(kinds[digest]) > 1:
                reason = "space_conflict"
        entries.append({"cut": number, "space": cut["space"], "representative": representative, "sha256": digest,
                        "ready": reason is None, "reason": reason,
                        "message": None if reason is None else VIDEO_REASONS[reason],
                        "checked_by": checked_by, "unseen": unseen})
    spaces = []
    for space in SPACES:
        of_kind = [entry for entry in entries if entry["space"] == space]
        if not of_kind:
            continue
        named = [entry["cut"] for entry in of_kind if entry["representative"]]
        problem = None if len(named) == 1 else "representative_many" if named else "representative_missing"
        spaces.append({"space": space, "representative_cut": named[0] if problem is None else None,
                       "problem": problem, "message": None if problem is None else VIDEO_REASONS[problem]})
    ready = all(entry["ready"] for entry in entries) and all(space["problem"] is None for space in spaces)
    return {"tool": "render_gate", "schema": SCHEMA, "command": "video-check", "run": "ok", "ready": ready,
            "cuts": entries, "spaces": spaces,
            "ai_only": [entry["cut"] for entry in entries if entry["ready"] and entry["checked_by"] == "ai_only"],
            "notice": VIDEO_NOTICE}


# ----------------------------------------------------------------------------------------------- command line

def limit_argument(value: str) -> int:
    """A whole number 1000..10000 written with digits only (x1000: 1250 means 1.25 times)."""
    if not re.fullmatch(r"[0-9]{4,5}", value) or not 1000 <= int(value) <= 10000:
        raise argparse.ArgumentTypeError("not a valid limit")
    return int(value)


EXAMPLES = """examples:
  render_gate.py check --requests requests.json
  render_gate.py check --root work --requests requests.json --enlarge-limit 1500

requests.json (version 1; every key but "result" and "derived" is required; at most 50 items, 8 derived each):
  {"version": 1, "items": [{"id": "view-a", "original": "in/a.png", "result": "out/a.png",
     "derived": [{"kind": "thumbnail", "path": "out/a-thumb.png", "size": [320, 180]}]}]}
kinds: thumbnail, before_after, vertical_crop.

review records (version 1): {"version": 1, "reviews": [{"item": 1, "state": "review_recorded",
  "model": "codex", "verdict": "needs_eyes"}]}
states: review_requested (no model, no verdict), review_recorded (a model of the fixed list and a verdict),
human_confirmed (a verdict, no model). verdicts: pass, fail, needs_eyes. The record numbers are given by the tool.
Every record needs all four keys item, state, model and verdict, also review_requested: there model and verdict
must be written as null (a missing key is refused). Errors of this command start with "review:".
A record may add "unseen": [reason codes] (at most 8) for what its reviewer could not see: not_opened,
region_not_viewed, text_unreadable, detail_too_small, mask_inside_unchecked, reference_not_opened, measured_only,
tool_unavailable, unknown_value. A code of video, sound or drawings is refused; a text not on the list counts as
one unknown_value. --of N (the number of items asked for, 1..50) lets the answer count the items no record covers
(unreviewed_total); without it that number is null, which means not known. No value of the answer says that
everything was seen: an empty unseen list only means that nothing was written down.
video-check --root work --cuts cuts.json --record reviews.json (reads only)
cuts.json (version 1; 1..50 cuts in the order of the video; the number of a cut is its place, from 1):
  {"version": 1, "cuts": [{"image": "out/01.png", "space": "interior", "representative": true}]}
space: interior or exterior. Each kind in the list needs exactly one representative cut.
Optional in a cut: representative_people (true or false; a picture with people shown large, which also needs a
person's pass and is not counted as the representative of its kind), lens_mm (a number, 35 mm equivalent) and
lens_reason (text). Optional beside cuts: people_none_reason (text). The lens and the reason texts are only received.
reviews.json is the record list above; a record passes a picture only with "sha256" of that file (the check
command and video-check print it); a fail or needs_eyes without sha256 still counts against the cut of its number.
A fail of the same bytes refuses whatever else is recorded. A representative or representative_people cut needs a
human_confirmed pass (ask the person once, for all of them together); for the others a pass of an AI that looked is
enough. ai_only lists the ready cuts for which there is no accepted pass record of a person for this file. A pass with not_opened, reference_not_opened, tool_unavailable, unknown_value or measured_only counts for
nothing. Exit code 0: every cut is ready; 1: some cut is not (reason in the answer); 2: it could not be judged.
The empty-area hint: cells without edge detail; the picture border counts as detail, so a blank picture shows about
886 per mille (not 1000) and 700 is only a hint level.
"""


class ChosenCommand(argparse._SubParsersAction):
    """Not a copied class. argparse calls this the moment it has chosen the command, before the chosen sub-parser
    reads the rest, so this is the one place that learns the command (nothing re-reads the command line)."""

    def __call__(self, parser, namespace, values, option_string=None):
        if values and values[0] in self._name_parser_map:
            parser.chosen["command"] = values[0]
        super().__call__(parser, namespace, values, option_string)


class LabelledParser(SafeParser):
    """Not a copied class: the same fixed argument error for every parser of the program, with "review: " or
    "video-check: " in front when that command is chosen (whichever parser, the top one or its own, reports it)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.chosen = {"command": None}  # replaced by the top parser's dict in build_parser (one shared dict)
        self.register("action", "parsers", ChosenCommand)

    def error(self, message: str):
        chosen = self.chosen["command"]
        label = f"{chosen}: " if chosen in ("review", "video-check") else ""
        names = " ".join(sorted(self._option_string_actions))
        print(f"{PROGRAM_NAME}: error: {label}{USAGE_SENTENCE}\n{PROGRAM_NAME}: options: {names}", file=sys.stderr)
        raise SystemExit(2)


def build_parser() -> argparse.ArgumentParser:
    parser = LabelledParser(prog=PROGRAM_NAME, description=__doc__, epilog=EXAMPLES, allow_abbrev=False,
                            formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True, parser_class=LabelledParser)
    sub = commands.add_parser("check", help="check the pictures of a request list (read only)", allow_abbrev=False)
    sub.chosen = parser.chosen
    sub.add_argument("--root", default=".", help="the work folder: any folder, a network folder included (default: "
                     "the current folder). Only the paths below it must be short relative paths. "
                     "Reading a shared (UNC) or remote folder is done by the operating system and has not been "
                     "tried on this PC.")
    sub.add_argument("--requests", required=True, help="the request list (relative path to a .json file)")
    sub.add_argument("--enlarge-limit", type=limit_argument, default=DEFAULT_ENLARGE_LIMIT,
                     help="x1000, 1000..10000: a result larger than this times the original is flagged "
                          "(default 1250 = 1.25 times)")
    review = commands.add_parser("review", help="a frame for, or a check of, the other-eyes review records",
                                 allow_abbrev=False)
    review.chosen = parser.chosen
    review.add_argument("--root", default=".", help="the work folder (used only with --record)")
    review.add_argument("--of", help="how many items were asked for (1..50): the answer then counts the items that no "
                        "record covers (with --record only)")
    which = review.add_mutually_exclusive_group(required=True)
    which.add_argument("--record", help="the record list you typed (relative path to a .json file): checked and "
                       "printed back with a number per record; nothing is stored")
    which.add_argument("--template", help="how many items (1..50): prints an empty frame for items 1..N, state "
                       "review_requested, to fill in")
    video = commands.add_parser("video-check", help="may these cuts go into a video? (read only)", allow_abbrev=False)
    video.chosen = parser.chosen
    video.add_argument("--root", default=".", help="the work folder (default: the current folder)")
    video.add_argument("--cuts", required=True, help="the cut list (relative path to a .json file)")
    video.add_argument("--record", required=True, help="the record list (relative path to a .json file)")
    return parser


def emit(report: dict) -> int:
    text = json.dumps(report, sort_keys=True)
    if len(text) > MAX_OUTPUT_BYTES:
        raise Refusal("output_too_large")
    sys.stdout.write(text + "\n")
    sys.stdout.flush()
    return 0


def execute(args: argparse.Namespace) -> int:
    if args.command == "video-check":
        with Guard() as guard:
            guard.open_root(args.root)
            cut_data, _ = read_inside(guard, args.cuts, MAX_REQUEST_BYTES)
            record_data, _ = read_inside(guard, args.record, MAX_REQUEST_BYTES)
            cuts = parse_cuts(cut_data)
            try:
                records = parse_reviews(record_data)
            except Refusal:  # the shared reader refuses with the sentence of review; video-check has its own
                raise Refusal("video_records") from None
            report = video_check(guard, cuts, records)
        report["input_sha256"] = {"cuts": hashlib.sha256(cut_data).hexdigest(),
                                  "record": hashlib.sha256(record_data).hexdigest()}
        emit(report)
        return 0 if report["ready"] else 1
    if args.command == "review":
        if args.template is not None:
            if args.of is not None:
                raise Refusal("review_records")
            return emit(review_report(template_records(args.template), None, count_argument(args.template)))
        of = None if args.of is None else count_argument(args.of)
        with Guard() as guard:
            guard.open_root(args.root)
            data, _ = read_inside(guard, args.record, MAX_REQUEST_BYTES)
        records = parse_reviews(data)
        if of is not None and any(record["item"] > of for record in records):
            raise Refusal("review_records")
        return emit(review_report(records, hashlib.sha256(data).hexdigest(), of))
    with Guard() as guard:
        guard.open_root(args.root)
        data, _ = read_inside(guard, args.requests, MAX_REQUEST_BYTES)
        report, code = check(guard, parse_requests(data), args.enlarge_limit)
    emit(report)
    return code


def main(argv: list[str] | None = None) -> int:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        label = ""
        try:
            args = build_parser().parse_args(argv)
            label = f"{args.command}: " if args.command in ("review", "video-check") else ""
            return execute(args)
        except Refusal as refusal:
            return refuse_labelled(refusal.code, label)
        except KeyboardInterrupt:
            return refuse_labelled("interrupted", label)
        except Exception:  # noqa: BLE001 - one fixed exit: no text of the failure can reach the screen
            return refuse_labelled("internal", label)


if __name__ == "__main__":
    raise SystemExit(main())
