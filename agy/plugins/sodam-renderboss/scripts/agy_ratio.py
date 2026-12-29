#!/usr/bin/env python3
"""Antigravity 내장 이미지 생성용 비율 패딩·복원·정렬 확인 도우미 (Pillow 전용).

Antigravity 내장 이미지 생성 도구는 7개 고정 비율(1:1, 2:3, 3:2, 3:4, 4:3, 9:16, 16:9)만
지원하고 그림 전체를 다시 그립니다. 원본 사진의 비율이 이 7개와 다르면 결과가 잘리거나 늘어나고,
구도가 조금만 어긋나도 마스크 합성 시 건물 경계가 어긋납니다.

이 스크립트는 다음 세 단계를 맡습니다.
- pad: 원본을 가장 가까운 지원 비율의 회색 캔버스 가운데에 올려 입력 PNG와 .pad.json을 만듭니다.
- unpad: 생성 결과가 요청 비율을 지켰는지 확인한 뒤 원래 크기·비율 영역만 잘라 복원합니다.
- check: 원본과 복원 결과의 이동량(shift_px)과 보호 영역 차이를 측정해 정렬 통과 여부를 판정합니다.
"""

from __future__ import annotations

import argparse
import importlib.util
import io
import json
import math
import os
import sys
from pathlib import Path
from typing import Any

if importlib.util.find_spec("PIL") is None:
    print(
        'Pillow가 설치되어 있지 않습니다. `python -m pip install --user "Pillow>=10,<13"` 로 설치하세요.',
        file=sys.stderr,
    )
    raise SystemExit(2)

from PIL import Image, ImageChops, ImageFilter, ImageOps, ImageStat

SUPPORTED_RATIOS: dict[str, float] = {
    "1:1": 1.0,
    "2:3": 2 / 3,
    "3:2": 3 / 2,
    "3:4": 3 / 4,
    "4:3": 4 / 3,
    "9:16": 9 / 16,
    "16:9": 16 / 9,
}
GRAY_FILL: tuple[int, int, int] = (128, 128, 128)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
NO_PAD_TOLERANCE: float = 0.005
UNPAD_RATIO_TOLERANCE: float = 0.03
EDGE_THRESHOLD: int = 40
ALPHA_PROTECTED_THRESHOLD: int = 127
COARSE_MAX_EDGE: int = 400
MID_MAX_EDGE: int = 1600
COARSE_RADIUS: int = 12


class UsageError(Exception):
    """입력 인자·파일 경로·덮어쓰기 거부 등 종료코드 2에 해당하는 오류."""


class RatioMismatchError(Exception):
    """생성 결과가 요청 비율을 유지하지 못해 종료코드 3으로 거절하는 오류."""


def _emit_json(payload: dict[str, Any]) -> None:
    """콘솔 인코딩과 무관하게 JSON 객체 한 개를 표준 출력으로 출력합니다."""
    text = json.dumps(payload, ensure_ascii=False)
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        text.encode(encoding)
    except (UnicodeEncodeError, LookupError):
        text = json.dumps(payload, ensure_ascii=True)
    print(text)


def _is_same_path(first: Path, second: Path) -> bool:
    """두 경로가 같은 파일을 가리키는지 확인합니다."""
    try:
        if first.exists() and second.exists():
            return os.path.samefile(first, second)
    except OSError:
        pass
    return first.resolve() == second.resolve()


def _open_image(path: Path) -> Image.Image:
    """이미지를 열어 EXIF 회전을 반영한 사본을 반환합니다."""
    if not path.is_file():
        raise UsageError(f"이미지 파일을 찾을 수 없습니다: {path}")
    try:
        with Image.open(path) as opened:
            transposed = ImageOps.exif_transpose(opened)
            transposed.load()
            return transposed.copy()
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise UsageError(f"이미지를 읽을 수 없습니다({path}): {exc}") from exc


def _flatten_to_rgb(image: Image.Image) -> Image.Image:
    """투명 픽셀을 중립 회색 배경 위에 합성해 RGB 이미지를 반환합니다."""
    if image.mode in {"RGBA", "LA"} or "transparency" in image.info:
        rgba = image.convert("RGBA")
        background = Image.new("RGBA", rgba.size, (*GRAY_FILL, 255))
        return Image.alpha_composite(background, rgba).convert("RGB")
    return image.convert("RGB")


def pick_nearest_ratio(width: int, height: int) -> tuple[str, float]:
    """상대 오차 abs(r - target) / target 기준으로 가장 가까운 지원 비율을 고릅니다."""
    if width <= 0 or height <= 0:
        raise UsageError("이미지 가로·세로 크기는 양수여야 합니다.")
    current = width / height
    name = min(
        SUPPORTED_RATIOS,
        key=lambda key: abs(current - SUPPORTED_RATIOS[key]) / SUPPORTED_RATIOS[key],
    )
    return name, SUPPORTED_RATIOS[name]


def compute_pad_layout(width: int, height: int) -> tuple[str, tuple[int, int], tuple[int, int, int, int]]:
    """지원 비율 이름, 패딩된 캔버스 크기, 원본이 놓일 영역(box)을 계산합니다."""
    ratio_name, target = pick_nearest_ratio(width, height)
    current = width / height
    if abs(current - target) / target <= NO_PAD_TOLERANCE:
        return ratio_name, (width, height), (0, 0, width, height)
    if current > target:
        padded_w = width
        padded_h = max(height, round(width / target))
    else:
        padded_w = max(width, round(height * target))
        padded_h = height
    left = (padded_w - width) // 2
    top = (padded_h - height) // 2
    return ratio_name, (padded_w, padded_h), (left, top, left + width, top + height)


def _unlink_if_same_file(path: Path, created: os.stat_result) -> None:
    """경로에 아직 이 실행이 만든 동일한 파일이 있을 때만 삭제합니다."""
    try:
        # 삭제 직후 파일 번호가 재사용될 수 있어 쓰기를 마친 시점의 정보도 대조합니다.
        current = path.lstat()
        # 파일 번호가 0이거나 없으면 다른 속성이 같아도 파일을 식별할 수 없습니다.
        if not getattr(created, "st_ino", None) or not getattr(current, "st_ino", None):
            return
        if (os.path.samestat(current, created)
                and current.st_size == created.st_size
                and current.st_mtime_ns == created.st_mtime_ns
                and (os.name == "nt" or current.st_ctime_ns == created.st_ctime_ns)):
            path.unlink()
    except FileNotFoundError:
        pass


def _png_colour_chunks(data: bytes, profile_kept: bool) -> bytes:
    """ICC 프로파일 없이도 PNG 색이 보이는 방식을 정하는 조각(감마·색도·sRGB·cICP·HDR 정보)을 그대로 모읍니다."""
    with io.BytesIO(data) as handle:
        if handle.read(8) != PNG_SIGNATURE:
            return b""
        kinds = {b"cHRM", b"cICP", b"gAMA", b"mDCv", b"cLLi"} | (set() if profile_kept else {b"sRGB"})  # sRGB 는 ICC 와 함께 못 씁니다
        found = []
        while True:
            head = handle.read(8)
            if len(head) < 8 or head[4:] in (b"IDAT", b"IEND"):
                return b"".join(found)
            length = int.from_bytes(head[:4], "big")
            if head[4:] in kinds:
                found.append(head + handle.read(length + 4))
            else:
                handle.seek(length + 4, os.SEEK_CUR)


def _save_png_exclusive(image: Image.Image, out_path: Path, label: str, colour: bytes = b"") -> os.stat_result:
    """PNG 파일을 배타적 생성("xb")으로 저장하고, 쓰기 실패 시 이 실행이 만든 파일만 삭제합니다."""
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise UsageError(f"{label} 폴더를 만들지 못했습니다({out_path.parent}): {exc}") from exc

    refused = f"출력 파일이 이미 있어 덮어쓰지 않았습니다: {out_path}"
    # 대상이 없는 링크도 거절합니다. Windows는 "xb"로도 링크를 따라가 링크 끝에 파일을 만듭니다.
    if os.path.lexists(out_path):
        raise UsageError(refused)
    try:
        handle = out_path.open("xb")
    except FileExistsError as exc:
        raise UsageError(refused) from exc
    except OSError as exc:
        raise UsageError(f"{label}을(를) 저장하지 못했습니다({out_path}): {exc}") from exc

    created: os.stat_result | None = None
    try:
        with handle:
            try:
                if colour:  # 색 정보 조각은 첫 조각(IHDR, 33바이트) 바로 뒤에 넣습니다
                    buffer = io.BytesIO()
                    image.save(buffer, "PNG")
                    data = buffer.getvalue()
                    handle.write(data[:33] + colour + data[33:])
                else:
                    image.save(handle, "PNG")
            finally:
                handle.flush()
                created = os.fstat(handle.fileno())
    except (OSError, ValueError) as exc:
        if created is not None:
            _unlink_if_same_file(out_path, created)
        raise UsageError(f"{label}을(를) 저장하지 못했습니다({out_path}): {exc}") from exc
    return created


def _write_text_exclusive(path: Path, text: str, label: str) -> os.stat_result:
    """텍스트 파일을 배타적 생성("x")으로 저장하고, 쓰기 실패 시 이 실행이 만든 파일만 삭제합니다."""
    refused = f"{label} 파일이 이미 있어 덮어쓰지 않았습니다: {path}"
    if os.path.lexists(path):  # 대상이 없는 링크도 거절 (_save_png_exclusive 와 같은 이유)
        raise UsageError(refused)
    try:
        handle = path.open("x", encoding="utf-8", newline="\n")
    except FileExistsError as exc:
        raise UsageError(refused) from exc
    except OSError as exc:
        raise UsageError(f"{label} 파일을 저장하지 못했습니다({path}): {exc}") from exc

    created: os.stat_result | None = None
    try:
        with handle:
            try:
                handle.write(text)
            finally:
                handle.flush()
                created = os.fstat(handle.fileno())
    except OSError as exc:
        if created is not None:
            _unlink_if_same_file(path, created)
        raise UsageError(f"{label} 파일을 저장하지 못했습니다({path}): {exc}") from exc
    return created


def _depth_confirmed(data: bytes, opened: Image.Image) -> bool:
    """색과 화질이 그대로라고 확인한 형식만 True: PNG(값마다 8비트 이하, 한 장), JPEG, WebP(한 장).

    Pillow 는 16비트 컬러 PNG 를 말없이 8비트로 읽으므로, 비트 깊이는 파일의 첫 조각(IHDR)에서 직접 읽습니다.
    """
    if opened.mode not in {"1", "L", "LA", "P", "RGB", "RGBA"}:
        return False
    if data.startswith(PNG_SIGNATURE):
        return data[12:16] == b"IHDR" and data[24] <= 8 and getattr(opened, "n_frames", 1) == 1
    if data.startswith(b"\xff\xd8\xff"):
        return True  # 휴대폰 사진(MPO)의 둘째 그림은 사본에 들어가지 않습니다
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return getattr(opened, "n_frames", 1) == 1
    return False


def _pad_canvas(data: bytes, shown: object) -> tuple[Image.Image, bytes, dict[str, Any]]:
    """그림 파일 내용을 지원 비율 캔버스에 올립니다: 캔버스, PNG 에 넣을 색 조각, 패딩 정보. 아무것도 쓰지 않습니다.

    `shown` 은 안내에 적을 파일 이름입니다.
    """
    try:
        with Image.open(io.BytesIO(data)) as opened_file:
            confirmed = _depth_confirmed(data, opened_file)
            opened = ImageOps.exif_transpose(opened_file)
            opened.load()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise UsageError(f"이미지를 읽을 수 없습니다({shown}): {exc}") from exc
    profile = opened.info.get("icc_profile")
    rgb_profile = bool(profile) and profile[16:20] == b"RGB "
    if not confirmed or (profile and not rgb_profile):
        raise UsageError(
            f"이 그림의 색을 그대로 지킨 첨부 파일을 만들 수 없어 아무것도 만들지 않았습니다({shown}). "
            "원본 대신 첨부하지 말고, 그림을 RGB 8비트 PNG 나 JPEG 로 다시 저장한 뒤 새로 --prepare 하세요."
        )
    source = _flatten_to_rgb(opened)
    width, height = source.size
    ratio_name, (padded_w, padded_h), box = compute_pad_layout(width, height)

    if (padded_w, padded_h) == (width, height):
        canvas = source
    else:
        canvas = Image.new("RGB", (padded_w, padded_h), GRAY_FILL)
        canvas.paste(source, (box[0], box[1]))

    # 이 파일은 생성 도구에 첨부합니다: 원본에 딸린 다른 정보(글자·EXIF)는 빼고, 색이 보이는 방식만 남깁니다.
    canvas.info = {"icc_profile": profile} if rgb_profile else {}
    info: dict[str, Any] = {
        "tool": "agy_ratio",
        "version": 1,
        "ratio_name": ratio_name,
        "padded": [padded_w, padded_h],
        "box": list(box),
        "original": [width, height],
    }
    return canvas, _png_colour_chunks(data, rgb_profile), info


def pad_bytes(data: bytes, shown: object) -> tuple[bytes, dict[str, Any]]:
    """--prepare 용: 확인한 사본의 내용으로 첨부할 PNG 내용과 패딩 정보를 만듭니다. 아무것도 쓰지 않습니다."""
    canvas, colour, info = _pad_canvas(data, shown)
    buffer = io.BytesIO()
    canvas.save(buffer, "PNG")
    png = buffer.getvalue()
    return png[:33] + colour + png[33:], info  # 색 조각은 첫 조각(IHDR, 33바이트) 바로 뒤


def pad_image(image_path: Path, out_path: Path) -> dict[str, Any]:
    """원본 이미지를 지원 비율에 맞게 회색 여백으로 패딩하고 .pad.json을 함께 저장합니다."""
    if _is_same_path(image_path, out_path):
        raise UsageError(f"출력 경로가 원본 파일과 같습니다. 새 파일 경로를 지정하세요: {out_path}")
    if out_path.exists():
        raise UsageError(f"출력 파일이 이미 있어 덮어쓰지 않았습니다: {out_path}")
    pad_info_path = out_path.with_suffix(".pad.json")
    if pad_info_path.exists():
        raise UsageError(f"패딩 정보 파일이 이미 있어 덮어쓰지 않았습니다: {pad_info_path}")

    if not image_path.is_file():
        raise UsageError(f"이미지 파일을 찾을 수 없습니다: {image_path}")
    try:
        data = image_path.read_bytes()
    except OSError as exc:
        raise UsageError(f"이미지를 읽을 수 없습니다({image_path}): {exc}") from exc
    canvas, colour, info = _pad_canvas(data, image_path)

    created_png = _save_png_exclusive(canvas, out_path, "패딩 이미지", colour)

    try:
        _write_text_exclusive(
            pad_info_path,
            json.dumps(info, ensure_ascii=False, indent=2) + "\n",
            "패딩 정보",
        )
    except UsageError:
        _unlink_if_same_file(out_path, created_png)
        raise

    return {**info, "out": str(out_path.resolve())}


PAD_PAIR_HINT = "같은 편집 작업에서 pad가 생성한 .pad.json과 편집 결과를 다시 짝지어 실행하세요."


def _validate_int_list(value: Any, length: int, name: str) -> list[int]:
    """JSON 필드가 지정된 길이의 정수 목록인지 검사합니다."""
    if not isinstance(value, list) or len(value) != length:
        raise UsageError(f"패딩 정보의 {name} 항목 형식이 올바르지 않습니다. {PAD_PAIR_HINT}")
    if any(isinstance(item, bool) or not isinstance(item, int) for item in value):
        raise UsageError(f"패딩 정보의 {name} 항목은 정수여야 합니다. {PAD_PAIR_HINT}")
    return value


def _load_pad_info(info_path: Path) -> tuple[tuple[int, int], tuple[int, int, int, int], tuple[int, int]]:
    """pad가 만든 .pad.json 파일을 읽고 형식을 검증합니다."""
    if not info_path.is_file():
        raise UsageError(f"패딩 정보 파일을 찾을 수 없습니다: {info_path}. {PAD_PAIR_HINT}")
    try:
        data = json.loads(info_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UsageError(f"패딩 정보 JSON을 읽을 수 없습니다({info_path}): {exc}. {PAD_PAIR_HINT}") from exc
    if not isinstance(data, dict):
        raise UsageError(f"패딩 정보 파일은 JSON 객체여야 합니다. {PAD_PAIR_HINT}")

    padded = _validate_int_list(data.get("padded"), 2, "padded")
    box = _validate_int_list(data.get("box"), 4, "box")
    original = _validate_int_list(data.get("original"), 2, "original")
    pw, ph = padded
    left, top, right, bottom = box
    ow, oh = original
    if pw <= 0 or ph <= 0 or ow <= 0 or oh <= 0:
        raise UsageError(f"패딩 정보의 크기 값은 양수여야 합니다. {PAD_PAIR_HINT}")
    if not (0 <= left < right <= pw and 0 <= top < bottom <= ph):
        raise UsageError(f"패딩 정보의 box 범위가 padded 크기를 벗어납니다. {PAD_PAIR_HINT}")
    if (right - left, bottom - top) != (ow, oh):
        raise UsageError(f"패딩 정보의 box 크기와 original 크기가 일치하지 않습니다. {PAD_PAIR_HINT}")
    return (pw, ph), (left, top, right, bottom), (ow, oh)


def check_pad_info(info_path: Path, pad: object) -> None:
    """생성 전 확인: 복원 정보를 unpad 와 같은 방식으로 읽을 수 있고 작업의 pad 값과 같은지 봅니다. 아무것도 쓰지 않습니다."""
    found = [list(part) for part in _load_pad_info(info_path)]
    if not isinstance(pad, dict) or found != [pad.get("padded"), pad.get("box"), pad.get("original")]:
        raise UsageError(f"패딩 정보가 이 작업의 것과 다릅니다: {info_path}")


def unpad_image(result_path: Path, pad_info_path: Path, out_path: Path) -> dict[str, Any]:
    """생성 결과를 패딩 크기로 맞춘 뒤 원래 영역(box)만 잘라내 복원합니다."""
    if _is_same_path(result_path, out_path):
        raise UsageError(f"출력 경로가 입력 결과 파일과 같습니다. 새 파일 경로를 지정하세요: {out_path}")
    if out_path.exists():
        raise UsageError(f"출력 파일이 이미 있어 덮어쓰지 않았습니다: {out_path}")

    padded_size, box, original_size = _load_pad_info(pad_info_path)
    generated = _flatten_to_rgb(_open_image(result_path))
    got_w, got_h = generated.size
    res_ratio = got_w / got_h
    padded_ratio = padded_size[0] / padded_size[1]

    if abs(res_ratio - padded_ratio) / padded_ratio > UNPAD_RATIO_TOLERANCE:
        raise RatioMismatchError(
            "이미지 도구가 요청한 비율을 유지하지 않았습니다"
            f"(결과 비율 {res_ratio:.4f}, 패딩 비율 {padded_ratio:.4f}). "
            f"원래 영역으로 잘라내면 건물이 왜곡되므로 저장하지 않았습니다. {PAD_PAIR_HINT}"
        )

    if generated.size != padded_size:
        generated = generated.resize(padded_size, Image.Resampling.LANCZOS)
    restored = generated.crop(box)

    _save_png_exclusive(restored, out_path, "복원 이미지")

    return {
        "generated": [got_w, got_h],
        "generated_ratio": round(res_ratio, 4),
        "padded_ratio": round(padded_ratio, 4),
        "final": [original_size[0], original_size[1]],
        "out": str(out_path.resolve()),
    }


def _diff_at(edge_a: Image.Image, edge_b: Image.Image, dx: int, dy: int) -> float:
    """edge_b를 (dx, dy)만큼 옮겼을 때 겹치는 영역의 평균 에지 차이를 계산합니다."""
    width, height = edge_a.size
    box_a = (max(0, dx), max(0, dy), width + min(0, dx), height + min(0, dy))
    box_b = (max(0, -dx), max(0, -dy), width + min(0, -dx), height + min(0, -dy))
    if box_a[2] <= box_a[0] or box_a[3] <= box_a[1]:
        return 255.0
    diff = ImageChops.difference(edge_a.crop(box_a), edge_b.crop(box_b))
    return float(ImageStat.Stat(diff).mean[0])


def best_shift(edge_a: Image.Image, edge_b: Image.Image, cx: int, cy: int, radius: int) -> tuple[int, int]:
    """중심 (cx, cy) 주변 radius 범위에서 에지 차이가 가장 작은 이동량 (dx, dy)를 찾습니다."""
    candidates = [
        (dx, dy)
        for dy in range(cy - radius, cy + radius + 1)
        for dx in range(cx - radius, cx + radius + 1)
    ]
    return min(candidates, key=lambda shift: (_diff_at(edge_a, edge_b, shift[0], shift[1]), abs(shift[0]) + abs(shift[1])))


def _estimate_shift(orig_edges: Image.Image, cand_edges: Image.Image) -> tuple[int, int]:
    """최대 3단계(400px -> 1600px -> 원본) 피라미드로 이동량을 탐색합니다(400px 이하는 원본 반경 12 단일 탐색)."""
    longest = max(orig_edges.size)
    scales: list[float] = []
    for limit in (COARSE_MAX_EDGE, MID_MAX_EDGE):
        scale = limit / longest
        if scale < 1 and (not scales or scale > scales[-1]):
            scales.append(scale)
    scales.append(1.0)
    shift: tuple[int, int] = (0, 0)
    previous: float | None = None
    for scale in scales:
        if scale < 1:
            size = (max(1, round(orig_edges.width * scale)), max(1, round(orig_edges.height * scale)))
            edge_a = orig_edges.resize(size, Image.Resampling.BILINEAR)
            edge_b = cand_edges.resize(size, Image.Resampling.BILINEAR)
        else:
            edge_a, edge_b = orig_edges, cand_edges
        if previous is None:
            shift = best_shift(edge_a, edge_b, 0, 0, COARSE_RADIUS)
        else:
            factor = scale / previous
            shift = best_shift(
                edge_a,
                edge_b,
                round(shift[0] * factor),
                round(shift[1] * factor),
                math.ceil(factor) + 1,
            )
        previous = scale
    return shift


def _load_protected_mask(mask_path: Path | None, expected_size: tuple[int, int]) -> Image.Image:
    """보호 영역 마스크(L 모드: 255=보호, 0=편집)를 반환합니다."""
    if mask_path is None:
        return Image.new("L", expected_size, 255)
    mask_img = _open_image(mask_path)
    if mask_img.mode != "RGBA":
        raise UsageError("마스크는 RGBA PNG 형식이어야 합니다(불투명=보호, 투명=편집).")
    if mask_img.size != expected_size:
        raise UsageError(
            f"마스크 크기({mask_img.size[0]}x{mask_img.size[1]})가 "
            f"원본 크기({expected_size[0]}x{expected_size[1]})와 다릅니다."
        )
    alpha = mask_img.getchannel("A")
    return alpha.point(lambda value: 255 if value > ALPHA_PROTECTED_THRESHOLD else 0)


def check_alignment(
    original_path: Path,
    candidate_path: Path,
    mask_path: Path | None,
    max_shift: int,
) -> dict[str, Any]:
    """원본과 후보 이미지의 정렬 이동량 및 보호 영역 지표(MAD, Edge IoU)를 계산합니다."""
    if max_shift < 0:
        raise UsageError("--max-shift 값은 0 이상이어야 합니다.")

    orig_gray = _open_image(original_path).convert("L")
    cand_raw = _open_image(candidate_path).convert("L")
    resized = cand_raw.size != orig_gray.size
    cand_gray = cand_raw.resize(orig_gray.size, Image.Resampling.LANCZOS) if resized else cand_raw

    protected_mask = _load_protected_mask(mask_path, orig_gray.size)
    orig_edges = orig_gray.filter(ImageFilter.FIND_EDGES)
    cand_edges = cand_gray.filter(ImageFilter.FIND_EDGES)

    dx, dy = _estimate_shift(orig_edges, cand_edges)
    diff_stat = ImageStat.Stat(ImageChops.difference(orig_gray, cand_gray), mask=protected_mask)
    mad = float(diff_stat.mean[0]) if diff_stat.count[0] > 0 else 0.0

    orig_bin = orig_edges.point(lambda value: 255 if value > EDGE_THRESHOLD else 0).convert("1")
    cand_bin = cand_edges.point(lambda value: 255 if value > EDGE_THRESHOLD else 0).convert("1")
    prot_bin = protected_mask.point(lambda value: 255 if value > ALPHA_PROTECTED_THRESHOLD else 0).convert("1")

    inter = ImageChops.logical_and(ImageChops.logical_and(orig_bin, cand_bin), prot_bin).histogram()[255]
    union = ImageChops.logical_and(ImageChops.logical_or(orig_bin, cand_bin), prot_bin).histogram()[255]
    edge_iou = round(inter / max(1, union), 3)

    aligned = max(abs(dx), abs(dy)) <= max_shift
    return {
        "aligned": aligned,
        "shift_px": [dx, dy],
        "protected_mean_abs_diff": round(mad, 2),
        "protected_edge_iou": edge_iou,
        "resized": resized,
    }


def build_parser() -> argparse.ArgumentParser:
    """CLI 하위 명령(pad, unpad, check) 파서를 생성합니다."""
    parser = argparse.ArgumentParser(
        prog="agy_ratio.py",
        description="Antigravity 고정 비율 패딩·원래 크기 복원·정렬 확인 도우미",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    pad_parser = subparsers.add_parser("pad", help="원본을 지원 비율 캔버스에 패딩합니다.")
    pad_parser.add_argument("--image", type=Path, required=True, help="원본 이미지 경로")
    pad_parser.add_argument("--out", type=Path, required=True, help="저장할 패딩 PNG 경로")

    unpad_parser = subparsers.add_parser("unpad", help="생성 결과를 원래 비율·크기로 복원합니다.")
    unpad_parser.add_argument("--result", type=Path, required=True, help="생성된 결과 이미지 경로")
    unpad_parser.add_argument("--pad-info", type=Path, required=True, help="pad가 만든 .pad.json 경로")
    unpad_parser.add_argument("--out", type=Path, required=True, help="저장할 복원 PNG 경로")

    check_parser = subparsers.add_parser("check", help="원본과 후보 이미지의 정렬 상태를 점검합니다.")
    check_parser.add_argument("--original", type=Path, required=True, help="원본 이미지 경로")
    check_parser.add_argument("--candidate", type=Path, required=True, help="복원된 후보 이미지 경로")
    check_parser.add_argument("--mask", type=Path, default=None, help="RenderBoss RGBA 마스크 경로(선택)")
    check_parser.add_argument("--max-shift", type=int, default=2, help="정렬 허용 최대 이동 픽셀(기본 2)")

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI 진입점. 종료코드: 0 정상, 2 사용/파일 오류, 3 비율 불일치, 4 정렬 실패."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "pad":
            result = pad_image(args.image, args.out)
            _emit_json(result)
            return 0
        if args.command == "unpad":
            result = unpad_image(args.result, args.pad_info, args.out)
            _emit_json(result)
            return 0
        result = check_alignment(args.original, args.candidate, args.mask, args.max_shift)
        _emit_json(result)
        return 0 if result["aligned"] else 4
    except RatioMismatchError as exc:
        print(str(exc), file=sys.stderr)
        return 3
    except UsageError as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
