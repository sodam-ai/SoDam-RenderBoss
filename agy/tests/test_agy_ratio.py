"""agy_ratio.py (pad / unpad / check) 단위 시험."""

from __future__ import annotations

import contextlib
import errno
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from PIL import Image, ImageChops, ImageCms, ImageDraw, PngImagePlugin

_ISOLATE = Path(__file__).resolve().parents[2] / "tests" / "edition_isolation.py"
exec(compile(_ISOLATE.read_bytes(), str(_ISOLATE), "exec"))  # noqa: S102 (our own file)

AGY_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = AGY_ROOT / "plugins" / "sodam-renderboss" / "scripts"
SCRIPT = SCRIPTS_DIR / "agy_ratio.py"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
import agy_ratio


def run_ratio(*args: str) -> tuple[int, str, str]:
    """agy_ratio.py를 하위 프로세스로 실행합니다."""
    proc = subprocess.run(
        [sys.executable, "-X", "utf8", "-B", str(SCRIPT), *args],
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def make_building_image(width: int = 360, height: int = 254) -> Image.Image:
    """테스트 실행 시 메모리에 건물 형태 시험 이미지를 생성합니다."""
    img = Image.new("RGB", (width, height), (120, 175, 235))
    draw = ImageDraw.Draw(img)
    # 지면
    draw.rectangle([0, int(height * 0.80), width, height], fill=(95, 100, 92))
    # 건물 본체와 지붕
    bx0, by0, bx1, by1 = int(width * 0.22), int(height * 0.28), int(width * 0.78), int(height * 0.80)
    draw.rectangle([bx0, by0, bx1, by1], fill=(198, 190, 174), outline=(45, 45, 45), width=3)
    draw.polygon([(bx0 - 10, by0), (width // 2, int(height * 0.14)), (bx1 + 10, by0)], fill=(125, 72, 58))
    # 창 격자
    for row in range(3):
        for col in range(4):
            wx = bx0 + 18 + col * 44
            wy = by0 + 16 + row * 36
            draw.rectangle([wx, wy, wx + 24, wy + 22], fill=(65, 92, 118), outline=(30, 30, 30), width=2)
    # 출입구
    door_x = width // 2 - 14
    draw.rectangle([door_x, by1 - 36, door_x + 28, by1], fill=(88, 56, 38), outline=(25, 25, 25), width=2)
    return img


# 링크 시험을 건너뛰어도 되는 이유는 하나뿐입니다: 이 PC나 계정이 링크를 만들 수 없는 경우. Windows 번호 1·50은
# 링크를 담지 못하는 드라이브, 5·1314는 링크를 만들 권한이 없는 계정입니다. winerror가 있으면 winerror만으로
# 판단해 EACCES로 묶이는 공유 위반(32) 같은 오류는 건너뛰지 않고 실패시킵니다.
NO_LINK_ERRNOS = (errno.EPERM, errno.EACCES, errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP)
NO_LINK_WINERRORS = (1, 5, 50, 1314)


def is_no_link_error(error: OSError) -> bool:
    winerror = getattr(error, "winerror", None)
    if winerror is not None:
        return winerror in NO_LINK_WINERRORS
    return error.errno in NO_LINK_ERRNOS


def make_link(test: unittest.TestCase, link: Path, target: Path) -> None:
    """링크를 만듭니다. 만들 수 없는 환경이면 건너뛰고, 그 밖의 실패는 시험 실패입니다."""
    try:
        link.symlink_to(target)
        return
    except NotImplementedError:
        pass
    except OSError as error:
        if not is_no_link_error(error):
            raise
    test.skipTest("이 환경에서는 심볼릭 링크를 만들 권한이 없습니다.")


def when_released(action) -> None:
    """Run a test's setup step `action()`, waiting out a short hold by another program on a just-written file.

    On Windows a virus scanner or indexer can hold a new file open, without delete sharing, for a few
    milliseconds after it is closed; moving or deleting it then fails with WinError 5 or 32. Only that error is
    waited out, for at most 10 seconds. Any other error, or a hold that does not end, still fails the test.
    """
    import time

    deadline = time.monotonic() + 10
    while True:
        try:
            action()
            return
        except PermissionError as error:
            if getattr(error, "winerror", None) not in (5, 32) or time.monotonic() >= deadline:
                raise
            time.sleep(0.02)


class AgyRatioTests(unittest.TestCase):
    def test_pad_unpad_round_trip_preserves_exact_original_pixels(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orig_path = root / "orig.png"
            padded_path = root / "padded.png"
            restored_path = root / "restored.png"

            orig = make_building_image(360, 254)  # ratio ~1.417 -> nearest 3:2
            orig.save(orig_path, "PNG")

            code, stdout, stderr = run_ratio("pad", "--image", str(orig_path), "--out", str(padded_path))
            self.assertEqual(code, 0, stderr)
            pad_out = json.loads(stdout)
            self.assertEqual(pad_out["tool"], "agy_ratio")
            self.assertEqual(pad_out["version"], 1)
            self.assertEqual(pad_out["ratio_name"], "3:2")
            self.assertEqual(pad_out["original"], [360, 254])
            self.assertEqual(Path(pad_out["out"]), padded_path.resolve())

            pad_info_path = padded_path.with_suffix(".pad.json")
            self.assertTrue(pad_info_path.is_file())
            pad_info = json.loads(pad_info_path.read_text(encoding="utf-8"))
            self.assertEqual(pad_info["ratio_name"], "3:2")
            self.assertNotIn("out", pad_info)

            code2, stdout2, stderr2 = run_ratio(
                "unpad",
                "--result",
                str(padded_path),
                "--pad-info",
                str(pad_info_path),
                "--out",
                str(restored_path),
            )
            self.assertEqual(code2, 0, stderr2)
            unpad_out = json.loads(stdout2)
            self.assertEqual(unpad_out["final"], [360, 254])
            self.assertEqual(Path(unpad_out["out"]), restored_path.resolve())

            with Image.open(restored_path) as restored:
                self.assertEqual(restored.size, orig.size)
                diff = ImageChops.difference(orig, restored.convert("RGB"))
                self.assertIsNone(diff.getbbox(), "pad/unpad 왕복 후 픽셀이 완전히 일치해야 합니다.")

    def test_the_picture_to_attach_keeps_the_colour_profile_and_nothing_hidden(self) -> None:
        profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        tags = Image.Exif()
        tags[0x010E] = "Z:\\RB-FAKE\\draft.skp"
        note = PngImagePlugin.PngInfo()
        note.add_text("Source", "Z:\\RB-FAKE\\draft.skp")
        with tempfile.TemporaryDirectory() as folder:
            for name, mode, size in (("padded", "RGB", (400, 283)), ("see_through", "RGBA", (400, 283)),
                                     ("as_it_is", "RGB", (1600, 900))):
                with self.subTest(picture=name):
                    source, out = Path(folder) / f"{name}.png", Path(folder) / f"{name}_input.png"
                    Image.new(mode, size, "white").save(source, pnginfo=note, exif=tags.tobytes(), icc_profile=profile)
                    code, _, error = run_ratio("pad", "--image", str(source), "--out", str(out))
                    self.assertEqual(code, 0, error)
                    data = out.read_bytes()
                    for hidden in (b"RB-FAKE", b"tEXt", b"eXIf"):
                        self.assertNotIn(hidden, data)
                    with Image.open(out) as attached:
                        self.assertEqual(attached.info.get("icc_profile"), profile)

    def test_the_picture_to_attach_keeps_how_a_png_without_a_profile_is_shown(self) -> None:
        chunks = {b"gAMA": (45455).to_bytes(4, "big"),
                  b"cHRM": b"".join(value.to_bytes(4, "big") for value in
                                    (31270, 32900, 64000, 33000, 30000, 60000, 15000, 6000)),
                  b"sRGB": b"\0"}
        with tempfile.TemporaryDirectory() as folder:
            for name, kinds, size in (("gamma", (b"gAMA", b"cHRM"), (400, 283)), ("srgb", (b"sRGB", b"gAMA"), (400, 283)),
                                      ("as_it_is", (b"gAMA",), (1600, 900)), ("plain", (), (400, 283))):
                with self.subTest(picture=name):
                    source, out = Path(folder) / f"{name}.png", Path(folder) / f"{name}_input.png"
                    info = PngImagePlugin.PngInfo()
                    for kind in kinds:
                        info.add(kind, chunks[kind])
                    Image.new("RGB", size, "gray").save(source, pnginfo=info)
                    code, _, error = run_ratio("pad", "--image", str(source), "--out", str(out))
                    self.assertEqual(code, 0, error)
                    data = out.read_bytes()
                    for kind, body in chunks.items():
                        self.assertEqual(len(body).to_bytes(4, "big") + kind + body in data, kind in kinds, kind)
                    with Image.open(out) as attached:
                        attached.load()

    def test_no_picture_to_attach_when_its_colours_cannot_be_kept(self) -> None:
        gray_profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        gray_profile = gray_profile[:16] + b"GRAY" + gray_profile[20:]  # only the colour space name is read
        with tempfile.TemporaryDirectory() as folder:
            for name, image, options in (("gray_profile", Image.new("L", (400, 283), 90), {"icc_profile": gray_profile}),
                                         ("deep_gray", Image.new("I;16", (400, 283), 3000), {})):
                with self.subTest(picture=name):
                    source, out = Path(folder) / f"{name}.png", Path(folder) / f"{name}_input.png"
                    image.save(source, **options)
                    code, _, error = run_ratio("pad", "--image", str(source), "--out", str(out))
                    self.assertEqual(code, 2, error)
                    self.assertFalse(out.exists())
                    self.assertFalse(out.with_suffix(".pad.json").exists())

    def test_no_picture_to_attach_from_16_bits_per_colour(self) -> None:
        def chunk(name: bytes, body: bytes) -> bytes:
            return len(body).to_bytes(4, "big") + name + body + zlib.crc32(name + body).to_bytes(4, "big")

        header = (40).to_bytes(4, "big") + (30).to_bytes(4, "big") + bytes((16, 2, 0, 0, 0))
        rows = (b"\0" + b"\x12\x34" * 120) * 30
        with tempfile.TemporaryDirectory() as folder:
            source, out = Path(folder) / "rgb16.png", Path(folder) / "input.png"
            source.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows))
                               + chunk(b"IEND", b""))
            code, _, error = run_ratio("pad", "--image", str(source), "--out", str(out))
            self.assertEqual(code, 2, error)
            self.assertFalse(out.exists())
            self.assertFalse(out.with_suffix(".pad.json").exists())

    def test_nearest_ratio_choice_and_no_padding_within_tolerance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1.414 -> 3:2 (패딩 발생)
            a4_path = root / "a4.png"
            a4_out = root / "a4_pad.png"
            Image.new("RGB", (707, 500), (200, 180, 160)).save(a4_path, "PNG")
            code, stdout, stderr = run_ratio("pad", "--image", str(a4_path), "--out", str(a4_out))
            self.assertEqual(code, 0, stderr)
            data = json.loads(stdout)
            self.assertEqual(data["ratio_name"], "3:2")
            self.assertEqual(data["padded"], [750, 500])
            self.assertEqual(data["box"], [21, 0, 728, 500])

            # 1.0 -> 1:1 (패딩 없음)
            sq_path = root / "square.png"
            sq_out = root / "square_pad.png"
            Image.new("RGBA", (200, 200), (255, 0, 0, 0)).save(sq_path, "PNG")
            code2, stdout2, stderr2 = run_ratio("pad", "--image", str(sq_path), "--out", str(sq_out))
            self.assertEqual(code2, 0, stderr2)
            data2 = json.loads(stdout2)
            self.assertEqual(data2["ratio_name"], "1:1")
            self.assertEqual(data2["padded"], [200, 200])
            self.assertEqual(data2["box"], [0, 0, 200, 200])
            with Image.open(sq_out) as img:
                self.assertEqual(img.mode, "RGB")
                self.assertEqual(img.getpixel((0, 0)), (128, 128, 128))

    def test_unpad_refuses_wrong_ratio_with_exit_3_and_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orig_path = root / "orig.png"
            padded_path = root / "padded.png"
            wrong_result = root / "wrong.png"
            out_path = root / "out.png"

            make_building_image(360, 254).save(orig_path, "PNG")
            code, _, stderr = run_ratio("pad", "--image", str(orig_path), "--out", str(padded_path))
            self.assertEqual(code, 0, stderr)

            # 3:2 패딩인데 1:1 결과가 돌아온 경우 (비율 차이 ~33% > 3%)
            Image.new("RGB", (400, 400), (150, 150, 150)).save(wrong_result, "PNG")
            code2, stdout2, stderr2 = run_ratio(
                "unpad",
                "--result",
                str(wrong_result),
                "--pad-info",
                str(padded_path.with_suffix(".pad.json")),
                "--out",
                str(out_path),
            )
            self.assertEqual(code2, 3)
            self.assertEqual(stdout2.strip(), "")
            self.assertTrue(stderr2.strip())
            self.assertFalse(out_path.exists())

    def test_check_identical_shifted_resized_and_masked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orig_path = root / "orig.png"
            shifted_path = root / "shifted.png"
            resized_path = root / "resized.png"
            sky_edited_path = root / "sky_edited.png"
            mask_path = root / "mask.png"

            orig = make_building_image(360, 254)
            orig.save(orig_path, "PNG")

            # 1) 동일 이미지 -> aligned True, shift [0, 0]
            code, stdout, stderr = run_ratio("check", "--original", str(orig_path), "--candidate", str(orig_path))
            self.assertEqual(code, 0, stderr)
            same = json.loads(stdout)
            self.assertTrue(same["aligned"])
            self.assertEqual(same["shift_px"], [0, 0])
            self.assertEqual(same["protected_mean_abs_diff"], 0.0)
            self.assertEqual(same["protected_edge_iou"], 1.0)
            self.assertFalse(same["resized"])

            # 2) (5, 3) 이동 -> exit 4, shift [-5, -3]
            shifted = Image.new("RGB", orig.size, (120, 175, 235))
            shifted.paste(orig, (5, 3))
            shifted.save(shifted_path, "PNG")
            code2, stdout2, _ = run_ratio("check", "--original", str(orig_path), "--candidate", str(shifted_path))
            self.assertEqual(code2, 4)
            sh = json.loads(stdout2)
            self.assertFalse(sh["aligned"])
            self.assertEqual(sh["shift_px"], [-5, -3])

            # 3) 다른 해상도 후보 -> resized True
            orig.resize((540, 381), Image.Resampling.LANCZOS).save(resized_path, "PNG")
            code3, stdout3, stderr3 = run_ratio("check", "--original", str(orig_path), "--candidate", str(resized_path))
            self.assertEqual(code3, 0, stderr3)
            rs = json.loads(stdout3)
            self.assertTrue(rs["aligned"])
            self.assertTrue(rs["resized"])

            # 4) 마스크: 상단 하늘(y < 32)만 편집 가능(투명), 나머지는 보호(불투명)
            mask = Image.new("RGBA", orig.size, (0, 0, 0, 255))
            ImageDraw.Draw(mask).rectangle([0, 0, orig.width, 32], fill=(0, 0, 0, 0))
            mask.save(mask_path, "PNG")

            # 편집 영역 안쪽(y <= 28)에 강한 변화(줄무늬)를 주어 마스크 밖(보호 영역)은 영향 없음을 검증
            sky_edited = orig.copy()
            draw_edit = ImageDraw.Draw(sky_edited)
            draw_edit.rectangle([0, 0, orig.width, 28], fill=(245, 110, 40))
            for x in range(10, orig.width - 10, 20):
                draw_edit.rectangle([x, 4, x + 8, 24], fill=(20, 20, 20))
            sky_edited.save(sky_edited_path, "PNG")

            code_masked, out_masked, stderr_m = run_ratio(
                "check",
                "--original",
                str(orig_path),
                "--candidate",
                str(sky_edited_path),
                "--mask",
                str(mask_path),
            )
            self.assertEqual(code_masked, 0, stderr_m)
            dm = json.loads(out_masked)
            self.assertEqual(dm["protected_mean_abs_diff"], 0.0)
            self.assertEqual(dm["protected_edge_iou"], 1.0)

            code_nomask, out_nomask, _ = run_ratio(
                "check",
                "--original",
                str(orig_path),
                "--candidate",
                str(sky_edited_path),
            )
            self.assertEqual(code_nomask, 0)
            dn = json.loads(out_nomask)
            self.assertGreater(dn["protected_mean_abs_diff"], 0.0)
            self.assertLess(dn["protected_edge_iou"], dm["protected_edge_iou"])

    def test_refuses_to_overwrite_existing_outputs_or_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orig_path = root / "orig.png"
            out_path = root / "existing.png"
            make_building_image(300, 200).save(orig_path, "PNG")
            Image.new("RGB", (10, 10), (0, 0, 0)).save(out_path, "PNG")

            # pad -> 기존 파일 덮어쓰기 거부 및 바이트 불변 확인
            existing_bytes = out_path.read_bytes()
            code, _, _ = run_ratio("pad", "--image", str(orig_path), "--out", str(out_path))
            self.assertEqual(code, 2)
            self.assertEqual(out_path.read_bytes(), existing_bytes)

            # pad -> 원본과 같은 경로 거부
            code2, _, _ = run_ratio("pad", "--image", str(orig_path), "--out", str(orig_path))
            self.assertEqual(code2, 2)

            # unpad -> 기존 파일 덮어쓰기 거부 및 바이트 불변 확인
            padded = root / "padded.png"
            self.assertEqual(run_ratio("pad", "--image", str(orig_path), "--out", str(padded))[0], 0)
            code3, _, _ = run_ratio(
                "unpad",
                "--result",
                str(padded),
                "--pad-info",
                str(padded.with_suffix(".pad.json")),
                "--out",
                str(out_path),
            )
            self.assertEqual(code3, 2)
            self.assertEqual(out_path.read_bytes(), existing_bytes)

    def test_unpad_invalid_utf8_pad_info_exits_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result_path = root / "result.png"
            bad_info = root / "bad.pad.json"
            out_path = root / "out.png"
            make_building_image(300, 200).save(result_path, "PNG")
            bad_info.write_bytes(b"\xff\xfe\x80\x81")

            code, stdout, stderr = run_ratio(
                "unpad",
                "--result",
                str(result_path),
                "--pad-info",
                str(bad_info),
                "--out",
                str(out_path),
            )
            self.assertEqual(code, 2)
            self.assertEqual(stdout.strip(), "")
            self.assertTrue(stderr.strip())
            self.assertFalse(out_path.exists())

    def test_large_2400x1600_pyramid_shift_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            w, h = 2400, 1600
            img = Image.new("RGB", (w, h), (120, 175, 235))
            draw = ImageDraw.Draw(img)
            draw.rectangle([0, 1280, w, h], fill=(95, 100, 92))
            draw.rectangle([520, 440, 1880, 1280], fill=(198, 190, 174), outline=(45, 45, 45), width=6)
            draw.polygon([(480, 440), (1200, 220), (1920, 440)], fill=(125, 72, 58))
            for row in range(4):
                for col in range(6):
                    wx = 600 + col * 200
                    wy = 520 + row * 170
                    draw.rectangle([wx, wy, wx + 110, wy + 100], fill=(65, 92, 118), outline=(30, 30, 30), width=4)

            orig_path = root / "large_orig.png"
            shift1_path = root / "large_shift1.png"
            shift5_path = root / "large_shift5.png"
            img.save(orig_path, "PNG")

            shifted1 = Image.new("RGB", (w, h), (120, 175, 235))
            shifted1.paste(img, (1, 0))
            shifted1.save(shift1_path, "PNG")

            shifted5 = Image.new("RGB", (w, h), (120, 175, 235))
            shifted5.paste(img, (5, 0))
            shifted5.save(shift5_path, "PNG")

            res1 = agy_ratio.check_alignment(orig_path, shift1_path, None, 2)
            self.assertTrue(res1["aligned"])
            dx1, dy1 = res1["shift_px"]
            self.assertEqual(max(abs(dx1), abs(dy1)), 1)

            out_buf = io.StringIO()
            with contextlib.redirect_stdout(out_buf):
                exit_code = agy_ratio.main(
                    ["check", "--original", str(orig_path), "--candidate", str(shift5_path)]
                )
            self.assertEqual(exit_code, 4)
            res5 = json.loads(out_buf.getvalue())
            self.assertFalse(res5["aligned"])
            dx5, dy5 = res5["shift_px"]
            self.assertEqual(max(abs(dx5), abs(dy5)), 5)

    def test_failed_save_removes_half_written_file_and_exits_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orig_path = root / "orig.png"
            out_path = root / "half.png"
            make_building_image(300, 200).save(orig_path, "PNG")

            def fail_mid_write(self_img: Image.Image, fp: object, *args: object, **kwargs: object) -> None:
                if hasattr(fp, "write"):
                    fp.write(b"partial-png-bytes")
                raise OSError("disk full during save")

            err_buf = io.StringIO()
            with (
                mock.patch.object(Image.Image, "save", new=fail_mid_write),
                contextlib.redirect_stderr(err_buf),
            ):
                code = agy_ratio.main(["pad", "--image", str(orig_path), "--out", str(out_path)])
            self.assertEqual(code, 2)
            self.assertIn("disk full during save", err_buf.getvalue())
            self.assertFalse(out_path.exists(), "저장 실패로 반쯤 써진 파일은 삭제되어야 합니다.")
            self.assertFalse(out_path.with_suffix(".pad.json").exists())

    def test_unlink_if_same_file_keeps_replaced_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "output.png"
            with target.open("xb") as handle:
                handle.write(b"first-run")
                first_stat = os.fstat(handle.fileno())

            when_released(target.unlink)
            target.write_bytes(b"second-different-file")

            agy_ratio._unlink_if_same_file(target, first_stat)
            self.assertTrue(target.is_file(), "같은 경로의 새 파일은 지우지 않아야 합니다.")
            self.assertEqual(target.read_bytes(), b"second-different-file")

    def test_cleanup_requires_a_known_file_number(self) -> None:
        attrs = {"st_dev": 77, "st_size": 8, "st_mtime_ns": 333, "st_ctime_ns": 444}
        known = SimpleNamespace(st_ino=5, **attrs)
        for unknown in (SimpleNamespace(st_ino=0, **attrs), SimpleNamespace(**attrs)):
            for created, current in ((unknown, unknown), (known, unknown), (unknown, known)):
                with self.subTest(created=created, current=current):
                    target = mock.Mock(spec=Path)
                    target.lstat.return_value = current
                    agy_ratio._unlink_if_same_file(target, created)
                    target.unlink.assert_not_called()

    def test_cleanup_keeps_changed_file_even_with_same_file_number(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "output.png"
            for contents in (b"longer", b"other"):
                with self.subTest(contents=contents):
                    target.write_bytes(b"first")
                    created = target.stat()
                    target.write_bytes(contents)
                    stamp = created.st_mtime_ns + (0 if len(contents) != 5 else 2_000_000_000)
                    os.utime(target, ns=(stamp, stamp))
                    agy_ratio._unlink_if_same_file(target, created)
                    self.assertEqual(target.read_bytes() if target.exists() else None, contents)

    def test_pad_metadata_failure_removes_only_unchanged_png(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            original, out = Path(tmp) / "input.png", Path(tmp) / "out.png"
            make_building_image(300, 200).save(original, "PNG")
            with (
                mock.patch.object(agy_ratio, "_write_text_exclusive", side_effect=agy_ratio.UsageError("full")),
                self.assertRaisesRegex(agy_ratio.UsageError, "full"),
            ):
                agy_ratio.pad_image(original, out)
            self.assertFalse(out.exists())

    def test_dangling_link_in_place_of_an_output_is_refused(self) -> None:
        # Windows는 대상이 없는 링크도 "xb"/"x"로 따라가 링크 끝에 파일을 만듭니다.
        for case in ("pad-png", "pad-json", "unpad-png"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                orig_path = root / "orig.png"
                padded_path = root / "padded.png"
                make_building_image(360, 254).save(orig_path, "PNG")
                if case == "unpad-png":
                    code, _, err = run_ratio("pad", "--image", str(orig_path), "--out", str(padded_path))
                    self.assertEqual(code, 0, err)
                    link = root / "restored.png"
                    args = ("unpad", "--result", str(padded_path),
                            "--pad-info", str(padded_path.with_suffix(".pad.json")), "--out", str(link))
                else:
                    link = padded_path if case == "pad-png" else padded_path.with_suffix(".pad.json")
                    args = ("pad", "--image", str(orig_path), "--out", str(padded_path))
                target = root / "elsewhere.bin"
                make_link(self, link, target)

                code, _, err = run_ratio(*args)

                self.assertFalse(target.exists(), "링크를 따라 다른 곳에 파일을 만들면 안 됩니다.")
                self.assertEqual(code, 2, err)
                self.assertTrue(link.is_symlink(), "남이 둔 링크는 지우지 않아야 합니다.")
                if case == "pad-json":
                    self.assertFalse(padded_path.exists(), "정보 파일을 거절했으면 PNG도 남기지 않아야 합니다.")

    def test_a_link_test_is_skipped_only_when_links_cannot_be_made_here(self) -> None:
        # 그 밖의 이유로 링크를 못 만들면 드러나야 합니다. 건너뛰면 검사가 조용히 사라집니다.
        name = "test_dangling_link_in_place_of_an_output_is_refused"
        cannot = [PermissionError(errno.EPERM, "injected"), PermissionError(errno.EACCES, "injected"),
                  OSError(errno.ENOTSUP, "injected"), NotImplementedError("injected")]
        must_fail = [OSError(errno.ENOSPC, "injected")]
        if os.name == "nt":
            cannot.append(OSError(errno.EINVAL, "injected", None, 1314))  # 링크를 만들 권한 없음
            cannot.append(PermissionError(errno.EACCES, "injected", None, 5))  # 접근 거부
            must_fail.append(PermissionError(errno.EACCES, "injected", None, 32))  # 공유 위반
        for error in (*cannot, *must_fail):
            with self.subTest(error=error), mock.patch.object(Path, "symlink_to", side_effect=error):
                result = unittest.TestResult()
                type(self)(name).run(result)
                skips = error in cannot
                self.assertEqual((bool(result.skipped), bool(result.errors)), (skips, not skips))
                self.assertEqual(result.failures, [])


    def test_unpad_missing_corrupt_and_mismatched_pad_info_guides_re_pairing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result_path = root / "result.png"
            out_path = root / "out.png"
            make_building_image(300, 200).save(result_path, "PNG")

            # (1) .pad.json 없음
            code_miss, _, err_miss = run_ratio(
                "unpad", "--result", str(result_path),
                "--pad-info", str(root / "missing.pad.json"),
                "--out", str(out_path),
            )
            self.assertEqual(code_miss, 2)
            self.assertIn(".pad.json", err_miss)
            self.assertIn("짝지어", err_miss)

            # (2) 손상된 JSON / 잘못된 형식
            for name, content in (
                ("corrupt.pad.json", "{not json"),
                ("array.pad.json", "[1, 2, 3]"),
                ("badfields.pad.json", json.dumps({"padded": [300], "box": [0, 0, 1, 1], "original": [1, 1]})),
            ):
                with self.subTest(case=name):
                    info_path = root / name
                    info_path.write_text(content, encoding="utf-8")
                    code_bad, _, err_bad = run_ratio(
                        "unpad", "--result", str(result_path),
                        "--pad-info", str(info_path),
                        "--out", str(out_path),
                    )
                    self.assertEqual(code_bad, 2)
                    self.assertIn(".pad.json", err_bad)
                    self.assertIn("짝지어", err_bad)

            # (3) 다른 작업의 .pad.json과 잘못된 짝
            orig_other = root / "other.png"
            padded_other = root / "other_pad.png"
            make_building_image(200, 200).save(orig_other, "PNG")
            self.assertEqual(run_ratio("pad", "--image", str(orig_other), "--out", str(padded_other))[0], 0)
            code_pair, _, err_pair = run_ratio(
                "unpad", "--result", str(result_path),
                "--pad-info", str(padded_other.with_suffix(".pad.json")),
                "--out", str(out_path),
            )
            self.assertEqual(code_pair, 3)
            self.assertIn(".pad.json", err_pair)
            self.assertIn("짝지어", err_pair)
            self.assertFalse(out_path.exists())

    def test_agy_prepare_rejects_unsupported_ratios_with_closest_supported_hint(self) -> None:
        plugin_scripts = Path(__file__).resolve().parents[1] / "plugins" / "sodam-renderboss" / "scripts"
        render_guard_script = plugin_scripts / "render_guard.py"
        builtin_guard_script = plugin_scripts / "builtin_guard.py"
        expected = (
            ("21:9", "16:9"),
            ("4:5", "3:4"),
            ("5:4", "4:3"),
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for script in (render_guard_script, builtin_guard_script):
                for ratio, closest in expected:
                    with self.subTest(script=script.name, ratio=ratio):
                        proc = subprocess.run(
                            [
                                sys.executable, "-B", "-X", "utf8", str(script),
                                "--prepare", "--prompt", "modern pavilion",
                                "--aspect-ratio", ratio,
                                "--out-dir", str(root / "out"),
                                "--prefix", f"t_{script.stem}_{ratio.replace(':', 'x')}",
                            ],
                            capture_output=True, text=True, encoding="utf-8", check=False,
                        )
                        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                        self.assertIn("7", proc.stderr)
                        self.assertIn(closest, proc.stderr)

            # Supported 7 ratios still succeed
            ok_proc = subprocess.run(
                [
                    sys.executable, "-B", "-X", "utf8", str(render_guard_script),
                    "--prepare", "--prompt", "modern pavilion",
                    "--aspect-ratio", "9:16",
                    "--out-dir", str(root / "out"),
                    "--prefix", "t_ok_9x16",
                ],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(ok_proc.returncode, 0, ok_proc.stdout + ok_proc.stderr)

    def test_agy_auto_size_and_image_inference_stay_within_7_supported_ratios(self) -> None:
        plugin_scripts = Path(__file__).resolve().parents[1] / "plugins" / "sodam-renderboss" / "scripts"
        render_guard_script = plugin_scripts / "render_guard.py"
        cases = (
            ("1344x576", (1344, 576), "16:9"),
            ("1024x1280", (1024, 1280), "3:4"),
            ("1280x1024", (1280, 1024), "4:3"),
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for label, (w, h), expected_ratio in cases:
                with self.subTest(mode="size", size=label):
                    proc = subprocess.run(
                        [
                            sys.executable, "-B", "-X", "utf8", str(render_guard_script),
                            "--prepare", "--prompt", "modern pavilion",
                            "--aspect-ratio", "auto", "--size", label,
                            "--out-dir", str(root / "out_size"),
                            "--prefix", f"sz_{label}",
                        ],
                        capture_output=True, text=True, encoding="utf-8", check=False,
                    )
                    self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                    payload = json.loads(proc.stdout)
                    self.assertEqual(payload["target_aspect_ratio"], expected_ratio)

                with self.subTest(mode="image", size=label):
                    img_path = root / f"img_{label}.png"
                    Image.new("RGB", (w, h), (120, 130, 140)).save(img_path, "PNG")
                    proc_img = subprocess.run(
                        [
                            sys.executable, "-B", "-X", "utf8", str(render_guard_script),
                            "--prepare", "--image", str(img_path),
                            "--locked-subject", "building", "--style", "daylight",
                            "--aspect-ratio", "auto", "--no-preview",
                            "--out-dir", str(root / "out_img"),
                            "--prefix", f"im_{label}",
                        ],
                        capture_output=True, text=True, encoding="utf-8", check=False,
                    )
                    self.assertEqual(proc_img.returncode, 0, proc_img.stdout + proc_img.stderr)
                    payload_img = json.loads(proc_img.stdout)
                    self.assertEqual(payload_img["target_aspect_ratio"], expected_ratio)

if __name__ == "__main__":
    unittest.main()
