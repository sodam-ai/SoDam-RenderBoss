"""video_motion.py: a title on an architectural video or photo, a before and after video, and frames to compare.

  title    the lines of a text file, written by the user, on a video or on one photo, as a new .mp4
  compare  two pictures of one view, before and after, joined by a wipe, a push or a cross fade, as a new .mp4
  frames   the first, middle and last picture of a video as three new .png, each with the video's name and time under it

Only the words of the text file are drawn: nothing is made up, shortened or broken into new lines. The building is not
covered unless the user chooses a place on the picture (--place top or bottom). The files given are only read; only new
files are written. One JSON line is the answer (exit 0 done, 2 refused, 3 no result). Nothing is sent anywhere.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # before any import below: loading video_steady must not leave a __pycache__ folder

import argparse
import importlib.util
import os
import re
import unicodedata
import warnings
from fractions import Fraction
from io import BytesIO
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("renderboss_video_steady",
                                               Path(__file__).resolve().with_name("video_steady.py"))
vs = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(vs)  # the safe file, program and work folder helpers are video_steady's
av = vs.av
Refusal, Failed = vs.Refusal, vs.Failed

PROGRAM_NAME = "video_motion.py"
SCHEMA = 1
COMMANDS = ("title", "compare", "frames")
PLACES = ("strip", "top", "bottom")
MOTIONS = ("fade", "slide")
TRANSITIONS = {"wipe": "wipeleft", "push": "slideleft", "cross": "fade"}

FONT_EXTENSIONS = (".ttf", ".otf", ".ttc")
MAX_FONT_BYTES = 128 * 1024 * 1024
# looked for in the font folder of Windows, in this order; no font comes with this program
SYSTEM_FONTS = (
    ("NotoSansKR-Regular.ttf", "SIL Open Font License 1.1"),
    ("malgun.ttf", "Malgun Gothic, a Microsoft font of Windows: its terms for use in a published video were not checked"),
)
GIVEN_FONT_NOTE = "the licence of this font was not checked"

MAX_TEXT_BYTES = 4096
MAX_LINES = 3
MAX_TEXT_CHARS = 200
TEXT_SIZE_RATIO = 0.055  # of the shorter side of the frame
MIN_TEXT_SIZE = 12
LINE_RATIO = 1.45
PADDING_RATIO = 0.45
SIDE_MARGIN_RATIO = 0.04
EDGE_MARGIN_RATIO = 0.05
MOST_TITLE_PERCENT = 40  # of the frame height, for the band and the plate: more, and the words push the picture aside
BAND_COLOR = (16, 16, 16)
PLATE_COLOR = (0, 0, 0, 160)
TEXT_COLOR = (255, 255, 255, 255)

MAX_TITLE_FRAMES = 18000  # ten minutes at 30 frames per second
MAX_PHOTO_CLIP_SECONDS = 60
PHOTO_FPS = 24
PHOTO_LIMIT = (1920, 1080)  # longer and shorter side of the video made from a photo
MOVE_SECONDS = 0.5  # how long the title takes to come in (and to fade out)

TITLE_COSTS_VIDEO = ("the picture is encoded once more (H.264, 8 bit): very fine detail and HDR are not kept",
                     "only the first picture stream and the sound are kept (no subtitles)")
TITLE_COSTS_PHOTO = ("nothing in the picture moves but the title",)
PLACE_COSTS = {"strip": "the picture is smaller for the whole video, to make room for the title band",
               "top": "the title plate covers part of the picture while it is shown",
               "bottom": "the title plate covers part of the picture while it is shown"}
COMPARE_COSTS = ("this program cannot tell whether both pictures show the same view: look at the video",
                 "the video is encoded with H.264: very fine detail can differ a little from the pictures")


class Rejected(Refusal):
    """A refusal that also says what to change (numbers and code points only)."""

    def __init__(self, cause: str, **detail: object) -> None:
        super().__init__(cause)
        self.detail = detail


# ---------------------------------------------------------------- words and font

def read_lines(path: str) -> list[str]:
    """The lines of the text file, as the user wrote them (blank lines at the two ends are dropped)."""
    handle, _, _ = av.open_input(path, (".txt",), MAX_TEXT_BYTES)
    with handle:
        data = handle.read(MAX_TEXT_BYTES + 1)
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Refusal("text_encoding_unknown") from None
    # composed letters: without it, Korean typed as separate jamo is drawn spread out
    text = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
    lines = [line.rstrip(" ") for line in text.split("\n")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        raise Refusal("text_empty")
    for line in lines:
        for letter in line:
            category = unicodedata.category(letter)
            if category.startswith("C") or category in ("Zl", "Zp"):
                raise Rejected("text_control_characters", code_points=[f"U+{ord(letter):04X}"])
    if len(lines) > MAX_LINES or sum(len(line) for line in lines) > MAX_TEXT_CHARS:
        raise Rejected("text_too_long", most_lines=MAX_LINES, most_characters=MAX_TEXT_CHARS)
    return lines


def load_font_file(path: str) -> bytes:
    handle, _, _ = av.open_input(path, FONT_EXTENSIONS, MAX_FONT_BYTES)
    with handle:
        return handle.read()


def find_font(given: str | None) -> tuple[bytes, dict]:
    if given:
        return load_font_file(given), {"file": av.shown_name(given), "license_note": GIVEN_FONT_NOTE}
    windows = os.environ.get("WINDIR") or os.environ.get("SYSTEMROOT")
    if windows:
        for name, note in SYSTEM_FONTS:
            try:
                return load_font_file(os.path.join(windows, "Fonts", name)), {"file": name, "license_note": note}
            except Refusal:
                continue
    raise Refusal("font_not_found")


def drawing_tools():
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        raise Refusal("image_library_missing") from None
    return Image, ImageDraw, ImageFont


def missing_letters(font, size: int, lines: list[str]) -> list[str]:
    """Letters the font draws as its empty box; FFmpeg and Pillow would put the box in the video without a word."""
    Image, ImageDraw, _ = drawing_tools()

    def shape(letter: str) -> bytes:
        picture = Image.new("L", (size * 4, size * 3))
        ImageDraw.Draw(picture).text((size, size // 2), letter, font=font, fill=255)
        return picture.tobytes()

    box = shape(chr(0x10FFFD))  # a code point no font has a letter for
    wanted = sorted({letter for line in lines for letter in line if unicodedata.category(letter) != "Zs"})
    return [f"U+{ord(letter):04X}" for letter in wanted if shape(letter) == box]


def even(value: float) -> int:
    return max(2, int(value) // 2 * 2)


def lay_out(lines: list[str], data: bytes, width: int, height: int, place: str) -> dict:
    """Where the words go and how large they are; refused before anything is encoded when they do not fit."""
    _, _, ImageFont = drawing_tools()
    size = max(MIN_TEXT_SIZE, round(min(width, height) * TEXT_SIZE_RATIO))
    try:
        font = ImageFont.truetype(BytesIO(data), size)
        missing = missing_letters(font, size, lines)
        widths = [font.getlength(line) for line in lines]
    except Exception:  # noqa: BLE001 - whatever the font reader says stays inside
        raise Refusal("font_unreadable") from None
    if missing:
        raise Rejected("letters_missing_in_font", code_points=missing[:20])
    spacing, padding = round(size * LINE_RATIO), round(size * PADDING_RATIO)
    room = width - 2 * round(width * SIDE_MARGIN_RATIO) - 2 * padding
    for number, wide in enumerate(widths, 1):
        if wide > room:
            raise Rejected("text_too_wide", line=number, percent_of_room=round(100 * wide / room))
    def tall_for(count: int) -> int:
        return even(spacing * count + 2 * padding + 1)

    tall, most = tall_for(len(lines)), height * MOST_TITLE_PERCENT // 100
    if tall > most:
        raise Rejected("title_too_tall", percent_of_height=-(-100 * tall // height), most_percent=MOST_TITLE_PERCENT,
                       lines_that_fit=sum(tall_for(count) <= most for count in range(1, len(lines))))
    layout = {"font": font, "spacing": spacing, "padding": padding, "frame": (width, height)}
    if place == "strip":
        picture_high = even(height - tall)
        picture_wide = min(width, even(2 * round(width * picture_high / height / 2)))  # nearest: one pixel off at most
        if min(picture_wide, picture_high) < vs.MIN_SIDE:
            raise Rejected("picture_too_small_for_band", picture_size=f"{picture_wide}x{picture_high}",
                           least_side=vs.MIN_SIDE, places_that_fit=["top", "bottom"])
        layout.update({"picture": (picture_wide, picture_high), "offset": even_or_zero((width - picture_wide) // 2),
                       "plate": (width, height - picture_high), "at": (0, picture_high), "color": (0, 0, 0, 0),
                       "report": {"picture_scale_percent": round(100 * picture_high / height, 1), "covers": None}})
    else:
        plate = (min(width, even(max(widths) + 2 * padding + 1)), tall)
        margin = even_or_zero(round(height * EDGE_MARGIN_RATIO))
        at = (even_or_zero((width - plate[0]) // 2), margin if place == "top" else even_or_zero(height - margin - tall))
        layout.update({"picture": (width, height), "offset": 0, "plate": plate, "at": at, "color": PLATE_COLOR,
                       "report": {"covers": {"x": at[0], "y": at[1], "width": plate[0], "height": plate[1],
                                             "percent_of_picture": round(100 * plate[0] * plate[1] / (width * height), 1)}}})
    return layout


def even_or_zero(value: int) -> int:
    return value // 2 * 2


def draw_caption(lines: list[str], layout: dict, target: str) -> None:
    Image, ImageDraw, _ = drawing_tools()
    picture = Image.new("RGBA", layout["plate"], layout["color"])
    drawing = ImageDraw.Draw(picture)
    top = (layout["plate"][1] - layout["spacing"] * len(lines)) / 2
    for number, line in enumerate(lines):
        middle = top + layout["spacing"] * (number + 0.5)
        drawing.text((layout["plate"][0] / 2, middle), line, font=layout["font"], fill=TEXT_COLOR, anchor="mm")
    picture.save(target, compress_level=1)


# ---------------------------------------------------------------- pictures and videos

def upright_size(path: str) -> tuple[int, int]:
    """The size of a photo as it is looked at (a camera's turn mark taken into account)."""
    Image, _, _ = drawing_tools()
    handle, _, _ = av.open_input(path, vs.PHOTO_EXTENSIONS, vs.MAX_PHOTO_BYTES)
    with handle:
        try:
            with Image.open(handle) as picture:
                width, height = picture.size
                if width * height > vs.MAX_PHOTO_PIXELS:
                    raise Refusal("image_too_many_pixels")
                turned = picture.getexif().get(0x0112) in (5, 6, 7, 8)
        except Refusal:
            raise
        except Exception:  # noqa: BLE001 - whatever the decoder says stays inside
            raise Refusal("image_unreadable") from None
    return (height, width) if turned else (width, height)


def fitted_size(width: int, height: int) -> tuple[int, int]:
    """The size of a video made from a picture: its own shape, never larger than the picture or than full HD."""
    ratio = min(1.0, PHOTO_LIMIT[0] / max(width, height), PHOTO_LIMIT[1] / min(width, height))
    wide, high = int(width * ratio + 1e-6) // 2 * 2, int(height * ratio + 1e-6) // 2 * 2
    if min(wide, high) < vs.MIN_SIDE:
        raise Refusal("picture_too_small")
    return wide, high


def whole_photo(path: str, size: tuple[int, int], target: str) -> list[str]:
    """Write all of the photo at `size`: resized, never cut (`size` keeps its shape to within a pixel or two)."""
    notes = vs.prepare_photo(path, upright_size(path), target)  # turned upright, sRGB and checked, at its own size
    Image = drawing_tools()[0]
    with Image.open(target) as picture:
        resized = picture.resize(size, Image.Resampling.LANCZOS)
    resized.save(target, compress_level=1)
    return notes


def timeline(ffmpeg: str, path: str, kind: str, frames: int, *, keep_pts: bool = False) -> dict:
    """Decode at most `frames` pictures of the first video stream: their size, number and times."""
    time_base = ["-enc_time_base", "demux"] if keep_pts else []
    command = vs.base(ffmpeg) + vs.input_words(path, kind) + [
        "-map", "0:v:0", "-frames:v", str(frames), "-fps_mode", "passthrough", *time_base,
        "-c:v", "rawvideo", "-f", "framecrc", "-"]
    done = av.run_limited(command, vs.PROBE_TIMEOUT_SECONDS, vs.MAX_PROBE_BYTES, 4096)
    if done["state"] == "timeout":
        raise Failed("video_read_timed_out")
    if done["state"] != "done" or done["code"] != 0:
        raise Failed("video_unreadable", done["code"])
    text = done["out"].decode("ascii", "replace")
    size = re.search(r"^#dimensions 0: (\d+)x(\d+)\s*$", text, re.MULTILINE)
    base_time = re.search(r"^#tb 0: (\d+)/(\d+)\s*$", text, re.MULTILINE)
    stamps = [(int(pts), int(length)) for pts, length in
              re.findall(r"^0,\s*-?\d+,\s*(-?\d+),\s*(\d+),", text, re.MULTILINE)]
    if not size or not base_time or not stamps or not int(base_time.group(2)):
        raise Failed("video_unreadable")
    shape = re.search(r"^#sar 0: (\d+)/(\d+)\s*$", text, re.MULTILINE)
    across, down = (int(shape.group(1)), int(shape.group(2))) if shape else (0, 0)
    unit = Fraction(int(base_time.group(1)), int(base_time.group(2)))
    last, length = max(stamps)
    start = min(stamps)[0]
    duration = (last + length - start) * unit
    result = {"width": int(size.group(1)), "height": int(size.group(2)), "frames": len(stamps),
              "seconds": float(duration), "square": not across or not down or across == down}
    if keep_pts:
        result.update({"presentation_times": [(pts - start) * unit for pts, _ in stamps], "duration": duration})
    return result


def check_frame(width: int, height: int) -> None:
    if width % 2 or height % 2:
        raise Refusal("odd_frame_size")
    if (min(width, height) < vs.MIN_SIDE or max(width, height) > vs.MAX_SIDE
            or width * height > vs.MAX_OUTPUT_PIXELS):
        raise Refusal("frame_size_not_supported")


def still_input(path: str, fps: str) -> list[str]:
    return ["-protocol_whitelist", "file", "-f", "image2", "-pattern_type", "none", "-loop", "1", "-framerate", fps,
            "-i", "file:" + path]


def title_graph(layout: dict, motion: str, start: float, end: float | None, first: str) -> str:
    """The filter graph: the picture (made smaller for a band), then the words coming in over it."""
    words = ["format=rgba"]
    left, top = layout["at"]
    across = str(left)
    if motion == "fade":
        words.append(f"fade=t=in:st={start:.3f}:d={MOVE_SECONDS}:alpha=1")
    else:
        across = f"'if(lt(t,{start + MOVE_SECONDS:.3f}),-w+({left}+w)*(t-{start:.3f})/{MOVE_SECONDS},{left})'"
    if end is not None:
        words.append(f"fade=t=out:st={max(start, end - MOVE_SECONDS):.3f}:d={MOVE_SECONDS}:alpha=1")
    shown = f"between(t,{start:.3f},{end:.3f})" if end is not None else f"gte(t,{start:.3f})"
    return (f"[0:v]{first}[pic];[1:v]{','.join(words)}[words];"
            f"[pic][words]overlay=x={across}:y={top}:enable='{shown}':shortest=1:format=auto,format=yuv420p[v]")


# ---------------------------------------------------------------- title

def title_report(args: argparse.Namespace, lines: list[str], layout: dict, font: dict) -> dict:
    notes = []
    if "\\" in "".join(lines) and font["file"].lower() == "malgun.ttf":
        notes.append("this_font_shows_a_backslash_as_a_won_sign")
    return {"schema": SCHEMA, "tool": "video_motion", "command": "title", "place": args.place, "motion": args.motion,
            "lines": len(lines), "font": font, "size": f"{layout['frame'][0]}x{layout['frame'][1]}",
            **layout["report"], "notes": notes, "human_review_required": True}


def title_on_video(args: argparse.Namespace, lines: list[str], data: bytes, font: dict) -> int:
    video = vs.input_file(args.video, vs.VIDEO_EXTENSIONS, vs.MAX_VIDEO_BYTES)
    out = None if args.check else vs.output_file(args.out)
    ffmpeg = vs.find_ffmpeg(args.ffmpeg, os.path.dirname(video), os.path.dirname(out or video))
    kind = vs.video_kind(video)
    # one picture first: what cannot be done is refused before the whole video is read to count its pictures
    source = timeline(ffmpeg, video, kind, 1)
    if not source["square"]:
        raise Refusal("non_square_pixels")
    width, height = source["width"], source["height"]
    check_frame(width, height)
    layout = lay_out(lines, data, width, height, args.place)
    report = title_report(args, lines, layout, font)
    if args.check:
        report.update({"check": True, "ready": True, "length_looked_at": False})
        av.emit(report)
        return 0
    source = timeline(ffmpeg, video, kind, MAX_TITLE_FRAMES + 1)
    frames = source["frames"]
    if frames > MAX_TITLE_FRAMES:
        raise Rejected("video_too_long", most_frames=MAX_TITLE_FRAMES)
    if args.start >= source["seconds"]:
        raise Rejected("start_after_end", video_seconds=round(source["seconds"], 2))
    # without --seconds: a band is there for the whole video anyway, a plate over the picture leaves after 4 seconds
    wanted = args.seconds if args.seconds is not None else (None if args.place == "strip" else 4)
    end = None if wanted is None or args.start + wanted >= source["seconds"] else float(args.start + wanted)
    rate = Fraction(frames / source["seconds"] if source["seconds"] > 0 else PHOTO_FPS).limit_denominator(1001)
    rate = min(Fraction(120), max(Fraction(1), rate))
    first = "null"
    if args.place == "strip":
        wide, high = layout["picture"]
        color = "0x" + "".join(f"{part:02x}" for part in BAND_COLOR)
        first = f"scale={wide}:{high}:flags=lanczos,pad={width}:{height}:{layout['offset']}:0:color={color},setsar=1"
    with vs.work_folder(out, report) as folder:
        caption = os.path.join(folder, "words.png")
        draw_caption(lines, layout, caption)
        command = (vs.base(ffmpeg) + vs.input_words(video, kind)
                   + still_input(caption, f"{rate.numerator}/{rate.denominator}")
                   + ["-filter_complex", title_graph(layout, args.motion, float(args.start), end, first),
                      "-map", "[v]", "-map", "0:a?", "-fps_mode", "passthrough", *vs.ENCODER])
        made, sound = os.path.join(folder, "title.mp4"), "copied_as_it_is"
        try:
            vs.run_step(command + ["-c:a", "copy", "-n", "file:" + made], vs.ENCODE_TIMEOUT_SECONDS, "encode")
        except Failed as failure:
            if failure.cause != "encode_failed":
                raise
            # a sound that an .mp4 file cannot hold is the usual reason: once more with the sound as AAC
            made, sound = os.path.join(folder, "title-aac.mp4"), "encoded_again_as_aac"
            vs.run_step(command + ["-c:a", "aac", "-b:a", "192k", "-n", "file:" + made],
                        vs.ENCODE_TIMEOUT_SECONDS, "encode")
        vs.check_result(ffmpeg, made, "mov", width, height, frames)
        vs.publish(made, out)
    shown_until = source["seconds"] if end is None else end
    report.update({"out": av.shown_name(out), "frames": frames, "title_from_second": args.start,
                   "title_to_second": round(shown_until, 2), "sound": sound,
                   "costs": [PLACE_COSTS[args.place], *TITLE_COSTS_VIDEO]})
    av.emit(report)
    return 0


def title_on_photo(args: argparse.Namespace, lines: list[str], data: bytes, font: dict) -> int:
    photo = vs.input_file(args.photo, vs.PHOTO_EXTENSIONS, vs.MAX_PHOTO_BYTES)
    out = None if args.check else vs.output_file(args.out)
    seconds = 4 if args.seconds is None else args.seconds
    if args.start + seconds > MAX_PHOTO_CLIP_SECONDS:
        raise Rejected("video_too_long", most_seconds=MAX_PHOTO_CLIP_SECONDS)
    width, height = fitted_size(*upright_size(photo))
    check_frame(width, height)
    layout = lay_out(lines, data, width, height, args.place)
    report = title_report(args, lines, layout, font)
    if args.check:
        report.update({"check": True, "ready": True})
        av.emit(report)
        return 0
    ffmpeg = vs.find_ffmpeg(args.ffmpeg, os.path.dirname(photo), os.path.dirname(out))
    frames = (args.start + seconds) * PHOTO_FPS
    Image = drawing_tools()[0]
    with vs.work_folder(out, report) as folder:
        picture, caption = os.path.join(folder, "picture.png"), os.path.join(folder, "words.png")
        notes = whole_photo(photo, layout["picture"], picture)
        if args.place == "strip":
            canvas = Image.new("RGB", (width, height), BAND_COLOR)
            with Image.open(picture) as shrunk:
                canvas.paste(shrunk, (layout["offset"], 0))
            canvas.save(picture, compress_level=1)
        draw_caption(lines, layout, caption)
        made = os.path.join(folder, "title.mp4")
        graph = title_graph(layout, args.motion, float(args.start), None,
                            "scale=out_color_matrix=bt709:out_range=tv,format=yuv444p")
        command = (vs.base(ffmpeg) + still_input(picture, str(PHOTO_FPS)) + still_input(caption, str(PHOTO_FPS))
                   + ["-filter_complex", graph, "-map", "[v]", "-frames:v", str(frames), *vs.ENCODER, *vs.BT709,
                      "-an", "-n", "file:" + made])
        vs.run_step(command, vs.ENCODE_TIMEOUT_SECONDS, "encode")
        vs.check_result(ffmpeg, made, "mov", width, height, frames)
        vs.publish(made, out)
    report["notes"] += notes
    report.update({"out": av.shown_name(out), "frames": frames, "fps": PHOTO_FPS, "title_from_second": args.start,
                   "title_to_second": args.start + seconds, "sound": "none",
                   "costs": [PLACE_COSTS[args.place], *TITLE_COSTS_PHOTO]})
    av.emit(report)
    return 0


def run_title(args: argparse.Namespace) -> int:
    if not args.check and not args.out:
        raise Refusal("usage")
    drawing_tools()
    lines = read_lines(args.text_file)
    data, font = find_font(args.font)
    return (title_on_video if args.video else title_on_photo)(args, lines, data, font)


# ---------------------------------------------------------------- compare

def run_compare(args: argparse.Namespace) -> int:
    before = vs.input_file(args.before, vs.PHOTO_EXTENSIONS, vs.MAX_PHOTO_BYTES)
    after = vs.input_file(args.after, vs.PHOTO_EXTENSIONS, vs.MAX_PHOTO_BYTES)
    out = vs.output_file(args.out)
    ffmpeg = vs.find_ffmpeg(args.ffmpeg, os.path.dirname(before), os.path.dirname(after), os.path.dirname(out))
    first, second = upright_size(before), upright_size(after)
    if first != second:
        raise Rejected("picture_sizes_differ", before_size=f"{first[0]}x{first[1]}",
                       after_size=f"{second[0]}x{second[1]}")
    width, height = args.size or fitted_size(*first)
    check_frame(width, height)
    frames = (2 * args.hold + args.seconds) * args.fps
    report: dict = {"schema": SCHEMA, "tool": "video_motion", "command": "compare"}
    with vs.work_folder(out, report) as folder:
        pictures = [os.path.join(folder, "before.png"), os.path.join(folder, "after.png")]
        notes: list[str] = []
        for source, target in zip((before, after), pictures):
            # a size that was asked for cuts both alike (and that is said); without one, nothing is cut
            place = vs.prepare_photo if args.size else whole_photo
            notes += place(source, (width, height), target)
        made = os.path.join(folder, "compare.mp4")
        inputs: list[str] = []
        for picture in pictures:
            words = still_input(picture, str(args.fps))
            inputs += words[:-2] + ["-t", str(args.hold + args.seconds)] + words[-2:]
        graph = ("[0:v]format=gbrp[a];[1:v]format=gbrp[b];"
                 f"[a][b]xfade=transition={TRANSITIONS[args.transition]}:duration={args.seconds}:offset={args.hold},"
                 "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[v]")
        command = vs.base(ffmpeg) + inputs + ["-filter_complex", graph, "-map", "[v]", "-frames:v", str(frames),
                                              *vs.ENCODER, *vs.BT709, "-an", "-n", "file:" + made]
        vs.run_step(command, vs.ENCODE_TIMEOUT_SECONDS, "encode")
        vs.check_result(ffmpeg, made, "mov", width, height, frames)
        vs.publish(made, out)
    report.update({"out": av.shown_name(out), "before": av.shown_name(before), "after": av.shown_name(after),
                   "size": f"{width}x{height}", "fps": args.fps, "frames": frames, "transition": args.transition,
                   "hold_seconds": args.hold, "transition_seconds": args.seconds, "sound": "none",
                   "notes": list(dict.fromkeys(notes)), "costs": list(COMPARE_COSTS), "human_review_required": True})
    av.emit(report)
    return 0


# ---------------------------------------------------------------- frames

MOMENTS = (("start", "처음"), ("middle", "가운데"), ("end", "끝"))
STILL_LEVEL = 0.5  # two pictures whose mean difference is under this (of 255) show the same moment
TOO_FEW = "비교 표본 부족: 서로 다른 처음·가운데·끝 장면 세 개가 없습니다 (너무 짧거나 멈춘 화면)"
FRAMES_LIMITS = ("only these three moments: what happens between them was not looked at",
                 "nothing was compared here; objects that are not in a comparison record were not checked")


def labelled(picture, line: str, data: bytes):
    """The whole picture with one line in a band under it (nothing of the picture is covered)."""
    Image, ImageDraw, ImageFont = drawing_tools()
    wide, high = picture.size
    size = max(MIN_TEXT_SIZE, round(min(wide, high) * 0.035))
    try:
        font = ImageFont.truetype(BytesIO(data), size)
        while font.getlength(line) > wide * 0.96 and size > MIN_TEXT_SIZE:
            size -= 1
            font = ImageFont.truetype(BytesIO(data), size)
        missing, length = missing_letters(font, size, [line]), font.getlength(line)
    except Exception:  # noqa: BLE001 - whatever the font reader says stays inside
        raise Refusal("font_unreadable") from None
    if missing:
        raise Rejected("letters_missing_in_font", code_points=missing[:20])
    if length > wide * 0.96:
        raise Refusal("source_name_too_long")
    band = round(size * 1.8)
    page = Image.new("RGB", (wide, high + band), BAND_COLOR)
    page.paste(picture, (0, 0))
    ImageDraw.Draw(page).text((wide / 2, high + band / 2), line, font=font, fill=TEXT_COLOR[:3], anchor="mm")
    return page


def run_frames(args: argparse.Namespace) -> int:
    Image = drawing_tools()[0]
    from PIL import ImageChops, ImageStat

    video = vs.input_file(args.video, vs.VIDEO_EXTENSIONS, vs.MAX_VIDEO_BYTES)
    if not re.fullmatch(r'[^\\/:*?"<>|\x00-\x1f]{1,60}', args.name) or args.name.startswith("."):
        raise Refusal("name_not_usable")
    names = [f"{args.name}-{number}-{moment}.png" for number, (moment, _) in enumerate(MOMENTS, 1)]
    outs = [vs.output_file(os.path.join(args.out_dir, name), (".png",)) for name in names]
    data, font = find_font(args.font)
    ffmpeg = vs.find_ffmpeg(args.ffmpeg, os.path.dirname(video), os.path.dirname(outs[0]))
    kind = vs.video_kind(video)
    source = timeline(ffmpeg, video, kind, MAX_TITLE_FRAMES + 1, keep_pts=True)
    total = source["frames"]
    if total > MAX_TITLE_FRAMES:
        raise Rejected("video_too_long", most_frames=MAX_TITLE_FRAMES)
    if not source["square"]:
        raise Refusal("non_square_pixels")
    if total < len(MOMENTS):
        raise Rejected("not_enough_different_frames", say=TOO_FEW)
    times = source["presentation_times"]
    if times != sorted(times) or source["duration"] <= 0:
        raise Failed("video_unreadable")
    midpoint = source["duration"] / 2
    interior = (index for index in range(1, total - 1) if 0 < times[index] < times[-1])
    middle = min(interior, key=lambda index: abs(times[index] - midpoint), default=None)
    if middle is None:
        raise Rejected("not_enough_different_frames", say=TOO_FEW)
    report: dict = {"schema": SCHEMA, "tool": "video_motion", "command": "frames"}
    written: list[str] = []
    try:
        with vs.work_folder(outs[0], report) as folder:
            pictures, moments = [], []
            for number, ((moment, word), at) in enumerate(zip(MOMENTS, (0, middle, total - 1))):
                made = os.path.join(folder, f"taken{number}.png")
                command = vs.base(ffmpeg) + vs.input_words(video, kind) + [
                    "-map", "0:v:0", "-vf", f"select=eq(n\\,{at})", "-fps_mode", "passthrough", "-frames:v", "1",
                    "-f", "image2", "-update", "1", "-n", "file:" + made]
                vs.run_step(command, vs.ENCODE_TIMEOUT_SECONDS, "frame")
                try:
                    with Image.open(made) as taken:
                        pictures.append(taken.convert("RGB"))
                except Exception:  # noqa: BLE001 - whatever the decoder says stays inside
                    raise Failed("frame_unreadable") from None
                second = round(float(times[at]), 2)
                moments.append({"moment": moment, "frame": at, "second": second,
                                "line": f"원본: {av.shown_name(video)} · {second:.2f}초 ({word})"})
            for first, other in ((0, 1), (1, 2), (0, 2)):
                difference = ImageChops.difference(pictures[first], pictures[other])
                if max(ImageStat.Stat(difference).mean) < STILL_LEVEL:
                    raise Rejected("not_enough_different_frames", say=TOO_FEW)
            ready = []
            for number, (picture, moment) in enumerate(zip(pictures, moments)):
                ready.append(os.path.join(folder, f"{number}.png"))
                labelled(picture, moment.pop("line"), data).save(ready[-1])
            for made, out, name, moment in zip(ready, outs, names, moments):
                vs.publish(made, out)
                written.append(name)
                moment["file"] = name
    except BaseException as stopped:  # what is there is said
        if written:
            stopped.files_written = written
        raise
    report.update({"video": av.shown_name(video), "video_frames": total, "frames": moments, "font": font,
                   "size_of_video": f"{source['width']}x{source['height']}", "limits": list(FRAMES_LIMITS),
                   "human_review_required": True})
    av.emit(report)
    return 0


def left_behind(stopped: BaseException) -> dict:
    written = getattr(stopped, "files_written", None)
    return {**vs.left_behind(stopped), **({"files_written": written} if written else {})}


# ---------------------------------------------------------------- command line

def build_parser() -> argparse.ArgumentParser:
    parser = av.QuietParser(prog=PROGRAM_NAME, description=__doc__, allow_abbrev=False,
                            formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True, parser_class=av.QuietParser)
    title = commands.add_parser("title", help="the lines of a text file on a video or a photo", allow_abbrev=False)
    source = title.add_mutually_exclusive_group(required=True)
    source.add_argument("--video", help="absolute path of the video (only read)")
    source.add_argument("--photo", help="absolute path of a .png, .jpg or .webp photo (only read)")
    title.add_argument("--text-file", required=True, help="absolute path of a UTF-8 .txt file with the title lines")
    title.add_argument("--out", help="absolute path of the new .mp4 file (not needed with --check)")
    title.add_argument("--place", choices=PLACES, default="strip",
                       help="strip (default): a band under the smaller picture; top, bottom: over the picture")
    title.add_argument("--motion", choices=MOTIONS, default="fade", help="how the words come in (default fade)")
    title.add_argument("--start", type=av.whole_number(0, 3600), default=0, help="second the title comes (default 0)")
    title.add_argument("--seconds", type=av.whole_number(1, 600),
                       help="how long it stays (default: to the end with strip, else 4; a photo: 4)")
    title.add_argument("--font", help="absolute path of a .ttf, .otf or .ttc font (default: a Korean font of Windows)")
    title.add_argument("--check", action="store_true", help="only check that the words fit; no video is made")
    compare = commands.add_parser("compare", help="two pictures of one view, before and after", allow_abbrev=False)
    compare.add_argument("--before", required=True, help="absolute path of the picture before")
    compare.add_argument("--after", required=True, help="absolute path of the picture after (same size)")
    compare.add_argument("--out", required=True, help="absolute path of the new .mp4 file")
    compare.add_argument("--transition", choices=tuple(TRANSITIONS), default="wipe",
                         help="wipe (default): a line moves and nothing shifts; push; cross")
    compare.add_argument("--hold", type=av.whole_number(1, 20), default=2,
                         help="seconds each picture stands still (1..20, default 2)")
    compare.add_argument("--seconds", type=av.whole_number(1, 10), default=2,
                         help="length of the change from one to the other (1..10, default 2)")
    compare.add_argument("--size", type=vs.parse_size, help="WIDTHxHEIGHT (default: the shape of the pictures)")
    compare.add_argument("--fps", type=av.whole_number(1, 60), default=24, help="frames per second (default 24)")
    frames = commands.add_parser("frames", help="three moments of a video to compare", allow_abbrev=False)
    frames.add_argument("--video", required=True, help="absolute path of the video (only read)")
    frames.add_argument("--out-dir", required=True, help="absolute path of an existing folder for the three .png")
    frames.add_argument("--name", required=True, help="the start of the file names: <name>-<1|2|3>-<moment>.png")
    frames.add_argument("--font", help="absolute path of a font for the line under each picture (default: of Windows)")
    for command, run in ((title, run_title), (compare, run_compare), (frames, run_frames)):
        command.add_argument("--ffmpeg", help="absolute path of ffmpeg (else the RENDERBOSS_FFMPEG variable)")
        command.set_defaults(run=run)
    return parser


def answer(command: str, fields: dict) -> None:
    try:
        av.emit({"schema": SCHEMA, "tool": "video_motion", "command": command, **fields})
    except (OSError, KeyboardInterrupt):
        pass  # the answer could not be sent whole: the exit code still says it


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
            answer(command, {"error": "input_rejected", "cause": refusal.cause, **getattr(refusal, "detail", {}),
                             **left_behind(refusal)})
            return 2
        except Failed as failure:
            answer(command, {"error": "no_result", "cause": failure.cause, "program_exit_code": failure.code,
                             "output_written": bool(getattr(failure, "files_written", None)), **left_behind(failure)})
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
