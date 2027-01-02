"""install.py 작업공간 설치·업데이트·제거·드라이런 단위 시험."""

from __future__ import annotations

import contextlib
import errno
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_ISOLATE = Path(__file__).resolve().parents[2] / "tests" / "edition_isolation.py"
exec(compile(_ISOLATE.read_bytes(), str(_ISOLATE), "exec"))  # noqa: S102 (our own file)

AGY_ROOT = Path(__file__).resolve().parents[1]
INSTALLER = AGY_ROOT / "install.py"
if str(AGY_ROOT) not in sys.path:
    sys.path.insert(0, str(AGY_ROOT))
import install as install_mod


def run_installer(*args: str) -> tuple[int, str, str]:
    """install.py를 하위 프로세스로 실행합니다."""
    proc = subprocess.run(
        [sys.executable, "-X", "utf8", "-B", str(INSTALLER), *args],
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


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


def make_file_link(test: unittest.TestCase, link_path: Path, target: Path) -> None:
    """파일 심볼릭 링크를 만듭니다. 권한·미지원일 때만 건너뛰고 그 밖의 오류는 실패시킵니다."""
    try:
        link_path.symlink_to(target)
        return
    except NotImplementedError:
        pass
    except OSError as error:
        if not is_no_link_error(error):
            raise
    test.skipTest("이 환경에서는 심볼릭 링크를 만들 권한이 없습니다.")


def make_dir_link(test: unittest.TestCase, link_path: Path, target: Path) -> None:
    """디렉터리 정션 또는 심볼릭 링크를 만듭니다. 권한·미지원일 때만 건너뛰고 그 밖의 오류는 실패시킵니다."""
    if sys.platform == "win32":
        try:
            import _winapi

            _winapi.CreateJunction(str(target), str(link_path))
            return
        except (ImportError, AttributeError, NotImplementedError):
            pass
        except OSError as error:
            if not is_no_link_error(error):
                raise
    try:
        link_path.symlink_to(target, target_is_directory=True)
        return
    except NotImplementedError:
        pass
    except OSError as error:
        if not is_no_link_error(error):
            raise
    test.skipTest("이 환경에서는 디렉터리 정션 또는 심볼릭 링크를 만들 수 없습니다.")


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


class InstallerTests(unittest.TestCase):
    def test_install_update_and_uninstall_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            target = project / ".agents" / "plugins" / "sodam-renderboss"
            marker_path = target / ".renderboss-install.json"

            # 신규 설치
            code, stdout, stderr = run_installer("--project", str(project))
            self.assertEqual(code, 0, stderr)
            self.assertTrue(target.is_dir())
            self.assertTrue(marker_path.is_file())
            self.assertFalse((project / ".gitignore").exists(), ".gitignore를 건드리지 않아야 합니다.")
            self.assertIn(".gitignore", stdout)
            self.assertIn("새로 시작", stdout)

            marker = json.loads(marker_path.read_text(encoding="utf-8"))
            self.assertEqual(marker["installer"], "sodam-renderboss-agy")
            plugin_version = json.loads((AGY_ROOT / "plugins" / "sodam-renderboss" / "plugin.json").read_text(encoding="utf-8"))["version"]
            self.assertEqual(marker["version"], plugin_version)
            self.assertIn("plugin.json", marker["files"])
            self.assertIn("assets/logo.svg", marker["files"])
            self.assertIn("scripts/agy_ratio.py", marker["files"])
            self.assertIn("scripts/retouch_check.py", marker["files"])  # R-056: the retouch tool is installed too
            helped = subprocess.run([sys.executable, "-X", "utf8", "scripts/retouch_check.py", "-h"], text=True,
                                    encoding="utf-8", capture_output=True, check=False, cwd=str(marker_path.parent))
            self.assertEqual(helped.returncode, 0, helped.stderr)
            self.assertIn("scripts/render_gate.py", marker["files"])  # R-057: the render gate is installed too
            gate = subprocess.run([sys.executable, "-X", "utf8", "scripts/render_gate.py", "-h"], text=True,
                                  encoding="utf-8", capture_output=True, check=False, cwd=str(marker_path.parent))
            self.assertEqual(gate.returncode, 0, gate.stderr)
            self.assertIn("scripts/av_check.py", marker["files"])  # AV-CHECK-A: the sound pace tool is installed too
            pace = subprocess.run([sys.executable, "-X", "utf8", "scripts/av_check.py", "-h"], text=True,
                                  encoding="utf-8", capture_output=True, check=False, cwd=str(marker_path.parent))
            self.assertEqual(pace.returncode, 0, pace.stderr)
            self.assertIn("skills/renderboss-video/SKILL.md", marker["files"])  # RB-FLICKER: the video tool too
            self.assertIn("scripts/video_steady.py", marker["files"])
            video = subprocess.run([sys.executable, "-X", "utf8", "scripts/video_steady.py", "-h"], text=True,
                                   encoding="utf-8", capture_output=True, check=False, cwd=str(marker_path.parent))
            self.assertEqual(video.returncode, 0, video.stderr)
            self.assertIn("skills/renderboss-motion/SKILL.md", marker["files"])  # MOTION-1231: titles, before/after
            self.assertIn("scripts/video_motion.py", marker["files"])
            motion = subprocess.run([sys.executable, "-X", "utf8", "scripts/video_motion.py", "-h"], text=True,
                                    encoding="utf-8", capture_output=True, check=False, cwd=str(marker_path.parent))
            self.assertEqual(motion.returncode, 0, motion.stderr)
            self.assertIn("skills/renderboss-thumbnail/SKILL.md", marker["files"])  # THUMB-MAKE
            self.assertIn("scripts/thumb_make.py", marker["files"])
            thumb = subprocess.run([sys.executable, "-X", "utf8", "scripts/thumb_make.py", "-h"], text=True,
                                   encoding="utf-8", capture_output=True, check=False, cwd=str(marker_path.parent))
            self.assertEqual(thumb.returncode, 0, thumb.stderr)
            self.assertIn("skills/renderboss-intent/SKILL.md", marker["files"])  # RB-INTENT
            self.assertIn("scripts/intent_page.py", marker["files"])
            page = subprocess.run([sys.executable, "-X", "utf8", "scripts/intent_page.py", "-h"], text=True,
                                  encoding="utf-8", capture_output=True, check=False, cwd=str(marker_path.parent))
            self.assertEqual(page.returncode, 0, page.stderr)
            self.assertIn("scripts/plan_compare.py", marker["files"])  # RECOG-R1 PR1: the plan comparison is installed too
            plans = subprocess.run([sys.executable, "-X", "utf8", "scripts/plan_compare.py", "-h"], text=True,
                                   encoding="utf-8", capture_output=True, check=False, cwd=str(marker_path.parent))
            self.assertEqual(plans.returncode, 0, plans.stderr)
            self.assertFalse(any("__pycache__" in k or k.endswith(".pyc") for k in marker["files"]))

            # 두 번째 실행 -> 안전 업데이트
            code2, _, stderr2 = run_installer("--project", str(project))
            self.assertEqual(code2, 0, stderr2)
            self.assertTrue(marker_path.is_file())

            # 제거 -> 관리 파일 및 플러그인 폴더 삭제, .agents/plugins/ 는 유지
            code3, _, stderr3 = run_installer("--project", str(project), "--uninstall")
            self.assertEqual(code3, 0, stderr3)
            self.assertFalse(target.exists())
            self.assertTrue((project / ".agents" / "plugins").is_dir())

    def test_refuses_foreign_folder_without_marker(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            target = project / ".agents" / "plugins" / "sodam-renderboss"
            target.mkdir(parents=True)
            foreign = target / "custom.txt"
            foreign.write_text("keep me", encoding="utf-8")

            code, _, stderr = run_installer("--project", str(project))
            self.assertEqual(code, 2)
            self.assertIn("이 설치 프로그램이 만든 폴더가 아닙니다", stderr)
            self.assertEqual(foreign.read_text(encoding="utf-8"), "keep me")

            code2, _, stderr2 = run_installer("--project", str(project), "--uninstall")
            self.assertEqual(code2, 2)
            self.assertIn("이 설치 프로그램이 만든 폴더가 아닙니다", stderr2)
            self.assertTrue(foreign.is_file())

    def test_refuses_when_managed_file_edited_or_extra_file_added(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            target = project / ".agents" / "plugins" / "sodam-renderboss"
            self.assertEqual(run_installer("--project", str(project))[0], 0)

            # 관리 파일 수정 시 업데이트·제거 모두 거부
            notice = target / "NOTICE"
            original_notice = notice.read_text(encoding="utf-8")
            notice.write_text(original_notice + "\nuser edit\n", encoding="utf-8")

            code, _, stderr = run_installer("--project", str(project))
            self.assertEqual(code, 2)
            self.assertIn("NOTICE", stderr)
            self.assertIn("user edit", notice.read_text(encoding="utf-8"))

            code_u, _, stderr_u = run_installer("--project", str(project), "--uninstall")
            self.assertEqual(code_u, 2)
            self.assertIn("NOTICE", stderr_u)

            # 원복 후 추가 파일 생성 시 거부
            notice.write_text(original_notice, encoding="utf-8")
            extra = target / "my_notes.txt"
            extra.write_text("do not delete", encoding="utf-8")

            code2, _, stderr2 = run_installer("--project", str(project))
            self.assertEqual(code2, 2)
            self.assertIn("my_notes.txt", stderr2)
            self.assertTrue(extra.is_file())

            code2_u, _, stderr2_u = run_installer("--project", str(project), "--uninstall")
            self.assertEqual(code2_u, 2)
            self.assertIn("my_notes.txt", stderr2_u)
            self.assertTrue(extra.is_file())

    def test_dry_run_changes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            target = project / ".agents" / "plugins" / "sodam-renderboss"

            # 설치 드라이런 -> 아무 폴더도 생기지 않음
            code, stdout, stderr = run_installer("--project", str(project), "--dry-run")
            self.assertEqual(code, 0, stderr)
            self.assertIn("미리보기", stdout)
            self.assertFalse((project / ".agents").exists())

            # 실제 설치 후 업데이트·제거 드라이런 -> 파일 그대로 유지
            self.assertEqual(run_installer("--project", str(project))[0], 0)
            before = sorted(p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file())

            code2, _, stderr2 = run_installer("--project", str(project), "--dry-run")
            self.assertEqual(code2, 0, stderr2)
            code3, _, stderr3 = run_installer("--project", str(project), "--uninstall", "--dry-run")
            self.assertEqual(code3, 0, stderr3)

            after = sorted(p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file())
            self.assertEqual(before, after)

    def test_refuses_nonexistent_project_or_overlapping_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does-not-exist"
            code, _, _ = run_installer("--project", str(missing))
            self.assertEqual(code, 2)

        # 원본 플러그인 폴더 내부를 --project로 지정 시 거부
        code2, _, _ = run_installer("--project", str(AGY_ROOT / "plugins" / "sodam-renderboss"))
        self.assertEqual(code2, 2)

    def test_fresh_install_rolls_back_on_copy_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            target = project / ".agents" / "plugins" / "sodam-renderboss"
            real_copy2 = shutil.copy2
            calls = 0

            def fail_on_third(src: Path, dst: Path, *args: object, **kwargs: object) -> object:
                nonlocal calls
                calls += 1
                if calls == 3:
                    raise OSError("disk full")
                return real_copy2(src, dst, *args, **kwargs)

            err_buf = io.StringIO()
            with (
                mock.patch.object(install_mod.shutil, "copy2", side_effect=fail_on_third),
                contextlib.redirect_stderr(err_buf),
            ):
                code = install_mod.main(["--project", str(project)])
            self.assertEqual(code, 2)
            self.assertIn("disk full", err_buf.getvalue())
            self.assertFalse(target.exists(), "신규 설치 실패 후 플러그인 폴더가 남으면 안 됩니다.")

    def test_update_rolls_back_and_restores_previous_version_on_copy_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            target = project / ".agents" / "plugins" / "sodam-renderboss"
            marker_path = target / ".renderboss-install.json"

            # 먼저 정상 설치
            self.assertEqual(run_installer("--project", str(project))[0], 0)
            original_marker_text = marker_path.read_text(encoding="utf-8")
            original_marker = json.loads(original_marker_text)

            real_copy2 = shutil.copy2
            calls = 0

            def fail_on_third(src: Path, dst: Path, *args: object, **kwargs: object) -> object:
                nonlocal calls
                calls += 1
                if calls == 3:
                    raise OSError("file locked")
                return real_copy2(src, dst, *args, **kwargs)

            err_buf = io.StringIO()
            with (
                mock.patch.object(install_mod.shutil, "copy2", side_effect=fail_on_third),
                contextlib.redirect_stderr(err_buf),
            ):
                code = install_mod.main(["--project", str(project)])
            self.assertEqual(code, 2)
            self.assertIn("file locked", err_buf.getvalue())
            self.assertEqual(marker_path.read_text(encoding="utf-8"), original_marker_text)

            recorded: dict[str, str] = original_marker["files"]
            for rel_posix, expected_hash in recorded.items():
                file_path = target / Path(rel_posix)
                self.assertTrue(file_path.is_file(), f"복원 누락 파일: {rel_posix}")
                actual_hash = hashlib.sha256(file_path.read_bytes()).hexdigest()
                self.assertEqual(actual_hash, expected_hash, f"해시 불일치: {rel_posix}")

            actual_files = {
                p.relative_to(target).as_posix()
                for p in target.rglob("*")
                if p.is_file() and p.name != ".renderboss-install.json"
            }
            self.assertEqual(actual_files, set(recorded.keys()))

    def test_stray_pyc_blocks_uninstall_while_pycache_is_cleaned(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            target = project / ".agents" / "plugins" / "sodam-renderboss"
            self.assertEqual(run_installer("--project", str(project))[0], 0)

            # 루트의 임의 *.pyc 파일은 미기록 파일로 간주되어 제거를 막아야 함
            stray_pyc = target / "notes.pyc"
            stray_pyc.write_bytes(b"not python cache")
            code, _, stderr = run_installer("--project", str(project), "--uninstall")
            self.assertEqual(code, 2)
            self.assertIn("notes.pyc", stderr)
            self.assertTrue(stray_pyc.is_file())

            # 임의 *.pyc를 치우고 scripts/__pycache__/ 캐시만 남기면 제거 통과·정리됨
            when_released(stray_pyc.unlink)
            cache_dir = target / "scripts" / "__pycache__"
            cache_dir.mkdir(parents=True, exist_ok=True)
            cache_file = cache_dir / "x.cpython-314.pyc"
            cache_file.write_bytes(b"fake pyc")

            code2, _, stderr2 = run_installer("--project", str(project), "--uninstall")
            self.assertEqual(code2, 0, stderr2)
            self.assertFalse(cache_file.exists())
            self.assertFalse(target.exists())

    def test_missing_recorded_file_allows_uninstall_and_update_recovery(self) -> None:
        # 1) 기록된 파일 하나를 수동 삭제한 뒤 제거 -> 성공(0), 플러그인 폴더 삭제
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            target = project / ".agents" / "plugins" / "sodam-renderboss"
            self.assertEqual(run_installer("--project", str(project))[0], 0)
            when_released((target / "NOTICE").unlink)

            code, _, stderr = run_installer("--project", str(project), "--uninstall")
            self.assertEqual(code, 0, stderr)
            self.assertFalse(target.exists())

        # 2) 기록된 파일 하나를 수동 삭제한 뒤 업데이트 -> 성공(0), 파일 복구·마커 유효
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            target = project / ".agents" / "plugins" / "sodam-renderboss"
            self.assertEqual(run_installer("--project", str(project))[0], 0)
            notice = target / "NOTICE"
            when_released(notice.unlink)

            code2, _, stderr2 = run_installer("--project", str(project))
            self.assertEqual(code2, 0, stderr2)
            self.assertTrue(notice.is_file())
            marker = json.loads((target / ".renderboss-install.json").read_text(encoding="utf-8"))
            self.assertEqual(
                hashlib.sha256(notice.read_bytes()).hexdigest(),
                marker["files"]["NOTICE"],
            )

    def test_refuses_link_pointing_outside_project(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            project = base / "project"
            outside = base / "outside"
            project.mkdir()
            outside.mkdir()
            link_path = project / ".agents"

            make_dir_link(self, link_path, outside)

            try:
                code, _, stderr = run_installer("--project", str(project))
                self.assertEqual(code, 2)
                self.assertIn("프로젝트 폴더 밖", stderr)
                self.assertEqual(list(outside.iterdir()), [])
            finally:
                if link_path.is_symlink():
                    link_path.unlink()
                elif link_path.exists():
                    link_path.rmdir()

    def test_junction_replacing_scripts_blocks_update_and_uninstall(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            project = base / "project"
            outside = base / "outside"
            project.mkdir()
            outside.mkdir()
            sentinel = outside / "keep.txt"
            sentinel.write_text("untouched", encoding="utf-8")

            self.assertEqual(run_installer("--project", str(project))[0], 0)
            scripts_dir = project / ".agents" / "plugins" / "sodam-renderboss" / "scripts"
            when_released(lambda: shutil.rmtree(scripts_dir))

            make_dir_link(self, scripts_dir, outside)

            try:
                code_up, _, stderr_up = run_installer("--project", str(project))
                self.assertEqual(code_up, 2)
                self.assertIn("scripts", stderr_up)
                self.assertEqual(sentinel.read_text(encoding="utf-8"), "untouched")
                self.assertEqual([p.name for p in outside.iterdir()], ["keep.txt"])

                code_un, _, stderr_un = run_installer("--project", str(project), "--uninstall")
                self.assertEqual(code_un, 2)
                self.assertIn("scripts", stderr_un)
                self.assertEqual(sentinel.read_text(encoding="utf-8"), "untouched")
                self.assertEqual([p.name for p in outside.iterdir()], ["keep.txt"])
            finally:
                if scripts_dir.is_symlink():
                    scripts_dir.unlink()
                elif scripts_dir.exists():
                    scripts_dir.rmdir()

    def test_dangling_symlink_replacing_recorded_file_blocks_update(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            project = base / "project"
            project.mkdir()
            ghost_target = base / "should_never_be_created.txt"

            self.assertEqual(run_installer("--project", str(project))[0], 0)
            notice = project / ".agents" / "plugins" / "sodam-renderboss" / "NOTICE"
            when_released(notice.unlink)
            make_file_link(self, notice, ghost_target)

            try:
                code, _, stderr = run_installer("--project", str(project))
                self.assertEqual(code, 2)
                self.assertIn("NOTICE", stderr)
                self.assertFalse(ghost_target.exists())
            finally:
                if notice.is_symlink():
                    notice.unlink()

    def test_unreadable_subfolder_blocks_update_and_uninstall(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            target = project / ".agents" / "plugins" / "sodam-renderboss"
            self.assertEqual(run_installer("--project", str(project))[0], 0)
            before = sorted(p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file())
            scripts_dir = (target / "scripts").resolve()
            real_scandir = os.scandir

            def deny_scripts(path: os.PathLike[str] | str = ".") -> object:
                if Path(path).resolve() == scripts_dir:
                    raise PermissionError(13, "Permission denied", str(path))
                return real_scandir(path)

            err_up = io.StringIO()
            with (
                mock.patch.object(os, "scandir", side_effect=deny_scripts),
                contextlib.redirect_stderr(err_up),
            ):
                code_up = install_mod.main(["--project", str(project)])
            self.assertEqual(code_up, 2)
            self.assertIn("읽을 수 없어", err_up.getvalue())
            self.assertIn("scripts", err_up.getvalue())

            err_un = io.StringIO()
            with (
                mock.patch.object(os, "scandir", side_effect=deny_scripts),
                contextlib.redirect_stderr(err_un),
            ):
                code_un = install_mod.main(["--project", str(project), "--uninstall"])
            self.assertEqual(code_un, 2)
            self.assertIn("읽을 수 없어", err_un.getvalue())
            self.assertIn("scripts", err_un.getvalue())

            after = sorted(p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file())
            self.assertEqual(before, after)

    def test_unreadable_source_subfolder_blocks_install_and_update(self) -> None:
        source_scripts = (AGY_ROOT / "plugins" / "sodam-renderboss" / "scripts").resolve()
        real_scandir = os.scandir

        def deny_source_scripts(path: os.PathLike[str] | str = ".") -> object:
            if Path(path).resolve() == source_scripts:
                raise PermissionError(13, "Permission denied", str(path))
            return real_scandir(path)

        # (a) 신규 설치: 종료코드 2, 플러그인 폴더 미생성
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            target = project / ".agents" / "plugins" / "sodam-renderboss"
            err_fresh = io.StringIO()
            with (
                mock.patch.object(os, "scandir", side_effect=deny_source_scripts),
                contextlib.redirect_stderr(err_fresh),
            ):
                code_fresh = install_mod.main(["--project", str(project)])
            self.assertEqual(code_fresh, 2)
            self.assertIn("읽을 수 없어", err_fresh.getvalue())
            self.assertIn("scripts", err_fresh.getvalue())
            self.assertFalse(target.exists())

        # (b) 정상 설치 후 업데이트: 종료코드 2, 기존 파일과 마커 바이트 모두 유지
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            target = project / ".agents" / "plugins" / "sodam-renderboss"
            self.assertEqual(run_installer("--project", str(project))[0], 0)
            before_bytes = {
                p.relative_to(target).as_posix(): p.read_bytes()
                for p in sorted(target.rglob("*"))
                if p.is_file()
            }
            self.assertIn(".renderboss-install.json", before_bytes)

            err_up = io.StringIO()
            with (
                mock.patch.object(os, "scandir", side_effect=deny_source_scripts),
                contextlib.redirect_stderr(err_up),
            ):
                code_up = install_mod.main(["--project", str(project)])
            self.assertEqual(code_up, 2)
            self.assertIn("읽을 수 없어", err_up.getvalue())
            self.assertIn("scripts", err_up.getvalue())

            after_bytes = {
                p.relative_to(target).as_posix(): p.read_bytes()
                for p in sorted(target.rglob("*"))
                if p.is_file()
            }
            self.assertEqual(before_bytes, after_bytes)

    def test_link_tests_skip_only_when_links_cannot_be_made(self) -> None:
        cannot = [PermissionError(errno.EPERM, "injected"), PermissionError(errno.EACCES, "injected"),
                  OSError(errno.ENOTSUP, "injected"), NotImplementedError("injected")]
        must_fail = [OSError(errno.ENOSPC, "injected")]
        if os.name == "nt":
            cannot.append(OSError(errno.EINVAL, "injected", None, 1314))  # 링크를 만들 권한 없음
            cannot.append(PermissionError(errno.EACCES, "injected", None, 5))  # 접근 거부
            must_fail.append(PermissionError(errno.EACCES, "injected", None, 32))  # 공유 위반

        # 파일 심볼릭 링크 시험
        file_test = "test_dangling_symlink_replacing_recorded_file_blocks_update"
        for error in (*cannot, *must_fail):
            with self.subTest(test=file_test, error=error), mock.patch.object(Path, "symlink_to", side_effect=error):
                result = unittest.TestResult()
                type(self)(file_test).run(result)
                skips = error in cannot
                self.assertEqual((bool(result.skipped), bool(result.errors)), (skips, not skips))
                self.assertEqual(result.failures, [])

        # 디렉터리 정션·심볼릭 링크 시험
        dir_tests = (
            "test_refuses_link_pointing_outside_project",
            "test_junction_replacing_scripts_blocks_update_and_uninstall",
        )
        for name in dir_tests:
            for error in (*cannot, *must_fail):
                with self.subTest(test=name, error=error), contextlib.ExitStack() as stack:
                    if sys.platform == "win32":
                        import _winapi

                        stack.enter_context(mock.patch.object(_winapi, "CreateJunction", side_effect=error))
                    stack.enter_context(mock.patch.object(Path, "symlink_to", side_effect=error))
                    result = unittest.TestResult()
                    type(self)(name).run(result)
                    skips = error in cannot
                    self.assertEqual((bool(result.skipped), bool(result.errors)), (skips, not skips))
                    self.assertEqual(result.failures, [])

        # Windows에서 정션이 미지원(1)으로 실패해 심볼릭 링크로 넘어갔을 때도 공유 위반(32)은 실패해야 함
        if sys.platform == "win32":
            import _winapi

            unsupported = OSError(errno.EINVAL, "injected", None, 1)
            sharing = PermissionError(errno.EACCES, "injected", None, 32)
            with (
                mock.patch.object(_winapi, "CreateJunction", side_effect=unsupported),
                mock.patch.object(Path, "symlink_to", side_effect=sharing),
            ):
                result = unittest.TestResult()
                type(self)("test_refuses_link_pointing_outside_project").run(result)
                self.assertEqual((bool(result.skipped), bool(result.errors)), (False, True))
                self.assertEqual(result.failures, [])


    def test_update_restore_failure_advises_backup_and_marker_not_blind_delete(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            self.assertEqual(run_installer("--project", str(project))[0], 0)

            real_copy2 = shutil.copy2
            calls = 0

            def fail_on_third(src: Path, dst: Path, *args: object, **kwargs: object) -> object:
                nonlocal calls
                calls += 1
                if calls == 3:
                    raise OSError("copy blocked")
                return real_copy2(src, dst, *args, **kwargs)

            err_buf = io.StringIO()
            with (
                mock.patch.object(install_mod.shutil, "copy2", side_effect=fail_on_third),
                mock.patch.object(Path, "write_bytes", side_effect=PermissionError("restore blocked")),
                contextlib.redirect_stderr(err_buf),
            ):
                code = install_mod.main(["--project", str(project)])
            stderr = err_buf.getvalue()
            self.assertEqual(code, 2)
            self.assertIn("백업", stderr)
            self.assertIn(".renderboss-install.json", stderr)
            self.assertNotIn("직접 삭제", stderr)

    def test_uninstall_midway_failure_reports_removed_count_and_recovery_steps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            target = project / ".agents" / "plugins" / "sodam-renderboss"
            marker_path = target / ".renderboss-install.json"
            self.assertEqual(run_installer("--project", str(project))[0], 0)
            total_managed = len(json.loads(marker_path.read_text(encoding="utf-8"))["files"])
            self.assertGreaterEqual(total_managed, 3)

            real_unlink = Path.unlink
            unlinked = 0

            def fail_on_third_unlink(path_self: Path, *args: object, **kwargs: object) -> None:
                nonlocal unlinked
                if target in path_self.parents and path_self.name != ".renderboss-install.json":
                    unlinked += 1
                    if unlinked == 3:
                        raise PermissionError("file locked during uninstall")
                real_unlink(path_self, *args, **kwargs)

            err_buf = io.StringIO()
            with (
                mock.patch.object(Path, "unlink", autospec=True, side_effect=fail_on_third_unlink),
                contextlib.redirect_stderr(err_buf),
            ):
                code = install_mod.main(["--project", str(project), "--uninstall"])
            stderr = err_buf.getvalue()
            self.assertEqual(code, 2)
            self.assertIn(f"2/{total_managed}", stderr)
            self.assertIn("--uninstall", stderr)
            self.assertIn(".renderboss-install.json", stderr)
            self.assertTrue(marker_path.is_file())
            remaining_files = [
                p for p in target.rglob("*") if p.is_file() and p.name != ".renderboss-install.json"
            ]
            self.assertEqual(len(remaining_files), total_managed - 2)

    def test_uninstall_cache_cleanup_failure_keeps_marker_and_retry_succeeds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            target = project / ".agents" / "plugins" / "sodam-renderboss"
            marker_path = target / ".renderboss-install.json"
            self.assertEqual(run_installer("--project", str(project))[0], 0)

            cache_dir = target / "scripts" / "__pycache__"
            cache_dir.mkdir(parents=True, exist_ok=True)
            cache_file = cache_dir / "dummy.cpython-314.pyc"
            cache_file.write_bytes(b"pyc")

            real_unlink = Path.unlink
            blocked_once = False

            def deny_cache_once(path_self: Path, *args: object, **kwargs: object) -> None:
                nonlocal blocked_once
                if path_self == cache_file and not blocked_once:
                    blocked_once = True
                    raise PermissionError("cache locked")
                real_unlink(path_self, *args, **kwargs)

            err_buf = io.StringIO()
            with (
                mock.patch.object(Path, "unlink", autospec=True, side_effect=deny_cache_once),
                contextlib.redirect_stderr(err_buf),
            ):
                code1 = install_mod.main(["--project", str(project), "--uninstall"])
            self.assertEqual(code1, 2)
            self.assertIn("cache locked", err_buf.getvalue())
            # Marker must still exist so retry (uninstall or reinstall) is not blocked.
            self.assertTrue(marker_path.is_file())

            # Retry --uninstall after lock clears -> succeeds cleanly.
            code2, _, err2 = run_installer("--project", str(project), "--uninstall")
            self.assertEqual(code2, 0, err2)
            self.assertFalse(target.exists())

    def _assert_post_marker_cleanup_error_nonfatal(self, method_name: str, err_msg: str) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            target = project / ".agents" / "plugins" / "sodam-renderboss"
            marker_path = target / ".renderboss-install.json"
            self.assertEqual(run_installer("--project", str(project))[0], 0)

            real_cleanup = install_mod._cleanup_empty_dirs
            cleanup_calls: list[bool] = []

            def spy_cleanup(td: Path, remove_root: bool) -> None:
                cleanup_calls.append(remove_root)
                if len(cleanup_calls) >= 2:
                    raise PermissionError("second cleanup must not run after marker unlink")
                real_cleanup(td, remove_root=remove_root)

            real_method = getattr(Path, method_name)

            def deny_after_marker(path_self: Path, *args: object, **kwargs: object) -> object:
                if path_self == target and not marker_path.exists():
                    raise PermissionError(err_msg)
                return real_method(path_self, *args, **kwargs)

            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with (
                mock.patch.object(install_mod, "_cleanup_empty_dirs", side_effect=spy_cleanup),
                mock.patch.object(Path, method_name, autospec=True, side_effect=deny_after_marker),
                contextlib.redirect_stdout(out_buf),
                contextlib.redirect_stderr(err_buf),
            ):
                code = install_mod.main(["--project", str(project), "--uninstall"])

            self.assertEqual(code, 0, err_buf.getvalue())
            self.assertEqual(cleanup_calls, [False])
            self.assertFalse(marker_path.exists())
            self.assertEqual([f for f in target.rglob("*") if f.is_file()], [])
            stdout = out_buf.getvalue()
            self.assertIn("제거했습니다", stdout)
            self.assertIn(err_msg, stdout)
            self.assertIn("다시 실행할 필요", stdout)

    def test_uninstall_post_marker_cleanup_error_does_not_fail_uninstall(self) -> None:
        for method_name, err_msg in [
            ("rmdir", "root dir busy"),
            ("is_dir", "root dir stat denied"),
        ]:
            with self.subTest(post_marker_error=method_name):
                self._assert_post_marker_cleanup_error_nonfatal(method_name, err_msg)

if __name__ == "__main__":
    unittest.main()
