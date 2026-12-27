#!/usr/bin/env python3
"""SoDam RenderBoss (Antigravity판) 작업공간 플러그인 설치·업데이트·제거 도구.

이 스크립트는 Python 표준 라이브러리만 사용하며, 지정한 프로젝트 폴더의
`<project>/.agents/plugins/sodam-renderboss/` 에만 플러그인을 설치·업데이트·제거합니다.
전역 설정이나 `.gitignore` 파일은 수정하지 않습니다.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import sys
from pathlib import Path
from typing import Any

INSTALLER_ID = "sodam-renderboss-agy"
MARKER_NAME = ".renderboss-install.json"
PLUGIN_DIR_NAME = "sodam-renderboss"


class InstallError(Exception):
    """설치·업데이트·제거를 거절할 때 발생시키는 예외(종료코드 2)."""


def _sha256_file(path: Path) -> str:
    """파일의 SHA-256 해시(16진수 문자열)를 계산합니다."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _is_bytecode_path(relative: Path) -> bool:
    """__pycache__ 폴더 내부의 Python 캐시 파일인지 판별합니다."""
    return "__pycache__" in relative.parts[:-1]


def _is_link_like(path: Path) -> bool:
    """심볼릭 링크나 Windows 정션(reparse point)인지 판별합니다."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return False
    if stat.S_ISLNK(st.st_mode):
        return True
    attrs = getattr(st, "st_file_attributes", 0)
    return bool(attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def _source_root() -> Path:
    """이 스크립트 옆에 있는 플러그인 원본 폴더 경로를 반환합니다."""
    return Path(__file__).resolve().parent / "plugins" / PLUGIN_DIR_NAME


def _read_plugin_version(source_dir: Path) -> str:
    """plugin.json에서 플러그인 버전을 읽습니다."""
    manifest_path = source_dir / "plugin.json"
    if not manifest_path.is_file():
        raise InstallError(f"플러그인 원본에 plugin.json이 없습니다: {manifest_path}")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InstallError(f"plugin.json을 읽을 수 없습니다: {exc}") from exc
    version = manifest.get("version")
    if not isinstance(version, str) or not version.strip():
        raise InstallError("plugin.json에 올바른 version 값이 없습니다.")
    return version.strip()


def _collect_source_files(source_dir: Path) -> dict[str, Path]:
    """복사할 원본 파일 목록({상대경로(/구분): 절대경로})을 수집합니다."""
    files: dict[str, Path] = {}

    def _on_walk_error(exc: OSError) -> None:
        bad_path = getattr(exc, "filename", None) or str(source_dir)
        raise InstallError(
            f"플러그인 원본 폴더 안의 일부 폴더를 읽을 수 없어 아무것도 설치하거나 바꾸지 않았습니다: {bad_path}"
        ) from exc

    for dirpath, dirnames, filenames in os.walk(
        source_dir, followlinks=False, onerror=_on_walk_error
    ):
        dirnames.sort()
        current = Path(dirpath)
        for name in sorted(filenames):
            entry = current / name
            if not entry.is_file():
                continue
            rel = entry.relative_to(source_dir)
            if _is_bytecode_path(rel):
                continue
            rel_posix = rel.as_posix()
            if rel_posix == MARKER_NAME:
                continue
            files[rel_posix] = entry
    return dict(sorted(files.items()))


def _validate_target_inside_project(project_dir: Path, target_dir: Path) -> None:
    """대상 플러그인 폴더의 실제 경로가 프로젝트 폴더 안에 있는지 확인합니다."""
    resolved_project = project_dir.resolve()
    resolved_target = target_dir.resolve()
    if resolved_project not in resolved_target.parents:
        raise InstallError(
            "플러그인 폴더의 실제 경로가 프로젝트 폴더 밖을 가리키므로 아무것도 변경하지 않았습니다: "
            f"{resolved_target}"
        )


def _validate_target_relation(source_dir: Path, target_dir: Path) -> None:
    """원본 폴더와 대상 폴더가 같거나 서로 포함 관계인지 검사합니다."""
    src = source_dir.resolve()
    dst = target_dir.resolve()
    if dst == src or src in dst.parents or dst in src.parents:
        raise InstallError(
            "대상 플러그인 폴더가 원본 폴더와 같거나 서로 포함 관계여서 설치할 수 없습니다: "
            f"{dst}"
        )


def _load_marker(target_dir: Path) -> dict[str, Any]:
    """대상의 마커 파일(.renderboss-install.json)을 읽고 형식을 검증합니다."""
    if not target_dir.is_dir():
        raise InstallError(f"이 설치 프로그램이 만든 폴더가 아닙니다: {target_dir}")
    marker_path = target_dir / MARKER_NAME
    if _is_link_like(marker_path):
        raise InstallError(
            f"플러그인 폴더 안에 링크(바로가기/정션)가 있어 아무것도 변경하지 않았습니다: {MARKER_NAME}"
        )
    if not marker_path.is_file():
        raise InstallError(
            f"이 설치 프로그램이 만든 폴더가 아닙니다(마커 파일 없음): {target_dir}\n"
            "할 일: 그 안에 직접 넣은 파일이 있는지 확인한 뒤, 이 폴더를 .agents 폴더 밖으로 옮기고 같은 명령을 다시 실행하세요."
        )
    try:
        data = json.loads(marker_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InstallError(
            f"이 설치 프로그램이 만든 폴더가 아닙니다(마커 파일 손상): {marker_path}"
        ) from exc
    if not isinstance(data, dict) or data.get("installer") != INSTALLER_ID:
        raise InstallError(
            f"이 설치 프로그램이 만든 폴더가 아닙니다(설치기 식별자 불일치): {target_dir}"
        )
    files = data.get("files")
    if not isinstance(files, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in files.items()
    ):
        raise InstallError(
            f"이 설치 프로그램이 만든 폴더가 아닙니다(마커 파일 목록 형식 오류): {marker_path}"
        )
    return data


def _resolve_managed_path(target_dir: Path, rel_posix: str) -> Path:
    """마커에 기록된 상대 경로가 대상 폴더 내부를 가리키는지 확인합니다."""
    rel = Path(rel_posix)
    if rel.is_absolute() or ".." in rel.parts or rel_posix == "" or rel_posix == MARKER_NAME:
        raise InstallError(f"마커에 안전하지 않은 경로가 들어 있습니다: {rel_posix}")
    resolved_target = target_dir.resolve()
    candidate = (resolved_target / rel).resolve()
    if resolved_target not in candidate.parents:
        raise InstallError(f"마커 경로가 대상 폴더 밖을 가리킵니다: {rel_posix}")
    return target_dir / rel


def _verify_managed_target(target_dir: Path, marker: dict[str, Any]) -> dict[str, Path]:
    """기록된 파일의 해시 일치 여부와 링크·미기록 추가 파일 존재 여부를 검사합니다.

    플러그인 폴더 안에 링크(심볼릭 링크·정션)가 하나라도 있으면 절대 따라가지 않고 거절합니다.
    이미 사라진(누락된) 기록 파일은 중단된 제거를 마저 끝내거나 업데이트로 복구할 수 있도록
    허용하며, 실제로 남아 있는 관리 파일 경로만 반환합니다.
    """
    recorded: dict[str, str] = marker["files"]
    links: list[str] = []
    extra: list[str] = []

    def _on_walk_error(exc: OSError) -> None:
        bad_path = getattr(exc, "filename", None) or str(target_dir)
        raise InstallError(
            f"플러그인 폴더 안의 일부 폴더를 읽을 수 없어 아무것도 변경하지 않았습니다: {bad_path}"
        ) from exc

    for dirpath, dirnames, filenames in os.walk(
        target_dir, followlinks=False, onerror=_on_walk_error
    ):
        current = Path(dirpath)
        safe_dirs: list[str] = []
        for name in sorted(dirnames):
            child = current / name
            rel_posix = child.relative_to(target_dir).as_posix()
            if _is_link_like(child):
                links.append(rel_posix)
                continue
            safe_dirs.append(name)
        dirnames[:] = safe_dirs

        for name in sorted(filenames):
            child = current / name
            rel = child.relative_to(target_dir)
            rel_posix = rel.as_posix()
            if _is_link_like(child):
                links.append(rel_posix)
                continue
            if rel_posix == MARKER_NAME or _is_bytecode_path(rel):
                continue
            if rel_posix not in recorded:
                extra.append(rel_posix)

    if links:
        raise InstallError(
            "플러그인 폴더 안에 링크(바로가기/정션)가 있어 아무것도 변경하지 않았습니다: "
            + ", ".join(sorted(set(links)))
        )

    managed_paths: dict[str, Path] = {}
    modified: list[str] = []

    for rel_posix, expected_hash in sorted(recorded.items()):
        path = _resolve_managed_path(target_dir, rel_posix)
        if _is_link_like(path):
            modified.append(rel_posix)
            continue
        if not path.exists():
            continue
        if not path.is_file():
            modified.append(rel_posix)
            continue
        managed_paths[rel_posix] = path
        if _sha256_file(path) != expected_hash:
            modified.append(rel_posix)

    if modified or extra:
        lines = [
            "대상 폴더의 파일이 설치 기록과 달라 작업을 중단했습니다(사용자 수정 내용을 덮어쓰거나 삭제하지 않습니다):"
        ]
        if modified:
            lines.append("  - 수정된 파일: " + ", ".join(modified))
        if extra:
            lines.append("  - 추가된 파일: " + ", ".join(extra))
        raise InstallError("\n".join(lines))

    return managed_paths


def _cleanup_empty_dirs(target_dir: Path, remove_root: bool) -> None:
    """대상 폴더 내부의 __pycache__ 와 빈 하위 폴더를 정리합니다."""
    for entry in sorted(target_dir.rglob("*"), reverse=True):
        rel = entry.relative_to(target_dir)
        if entry.is_file() and _is_bytecode_path(rel):
            entry.unlink(missing_ok=True)
    for entry in sorted(target_dir.rglob("*"), reverse=True):
        if entry.is_dir():
            try:
                entry.rmdir()
            except OSError:
                pass
    if remove_root and target_dir.is_dir():
        try:
            target_dir.rmdir()
        except OSError:
            pass


def _print_post_install_notice(target_dir: Path) -> None:
    """설치·업데이트 후 사용자 안내 문구를 한국어로 출력합니다."""
    print()
    print("[안내]")
    print(f"- 설치 위치: {target_dir}")
    print("- 이 폴더에서 새로 시작하는 Antigravity 대화부터 플러그인이 적용됩니다.")
    print(
        "- 플러그인 파일을 git에 올리지 않으려면 프로젝트의 `.gitignore`에 "
        "`.agents/plugins/sodam-renderboss/` 를 직접 추가하세요(이 설치 프로그램은 `.gitignore`를 수정하지 않습니다)."
    )
    print("- 실행에는 Node.js, Python 3.10 이상 및 Pillow가 필요합니다.")


def install_or_update(project_dir: Path, dry_run: bool) -> None:
    """프로젝트 폴더에 플러그인을 설치하거나 안전하게 업데이트합니다."""
    source_dir = _source_root()
    if not source_dir.is_dir():
        raise InstallError(f"플러그인 원본 폴더를 찾을 수 없습니다: {source_dir}")
    version = _read_plugin_version(source_dir)
    target_dir = project_dir / ".agents" / "plugins" / PLUGIN_DIR_NAME
    _validate_target_inside_project(project_dir, target_dir)
    _validate_target_relation(source_dir, target_dir)

    source_files = _collect_source_files(source_dir)
    if not source_files:
        raise InstallError(f"복사할 플러그인 파일이 없습니다: {source_dir}")

    is_update = target_dir.exists()
    old_managed: dict[str, Path] = {}
    if is_update:
        marker = _load_marker(target_dir)
        old_managed = _verify_managed_target(target_dir, marker)

    if dry_run:
        action = "업데이트" if is_update else "신규 설치"
        print(f"[미리보기 / 변경 없음] {action} 대상: {target_dir} (버전 {version})")
        if is_update:
            print(f"- 기존 관리 파일 {len(old_managed)}개를 제거한 뒤 새 파일로 교체합니다.")
        print(f"- 복사 예정 파일({len(source_files)}개):")
        for rel_posix in source_files:
            print(f"  * {rel_posix}")
        print(f"- 마커 파일 생성 예정: {MARKER_NAME}")
        _print_post_install_notice(target_dir)
        return

    old_backup: dict[str, bytes] = {}
    old_marker_bytes = b""
    marker_path = target_dir / MARKER_NAME
    if is_update:
        try:
            for rel_posix, path in old_managed.items():
                old_backup[rel_posix] = path.read_bytes()
            old_marker_bytes = marker_path.read_bytes()
        except OSError as exc:
            raise InstallError(f"기존 설치 파일을 백업하지 못해 업데이트를 중단했습니다: {exc}") from exc

    created_files: list[Path] = []
    try:
        if is_update:
            for path in old_managed.values():
                path.unlink(missing_ok=True)
            marker_path.unlink(missing_ok=True)
            _cleanup_empty_dirs(target_dir, remove_root=False)

        target_dir.mkdir(parents=True, exist_ok=True)
        recorded_hashes: dict[str, str] = {}
        for rel_posix, src_file in source_files.items():
            dst_file = target_dir / Path(rel_posix)
            dst_file.parent.mkdir(parents=True, exist_ok=True)
            created_files.append(dst_file)
            shutil.copy2(src_file, dst_file)
            recorded_hashes[rel_posix] = _sha256_file(dst_file)

        marker_payload = {
            "installer": INSTALLER_ID,
            "version": version,
            "files": recorded_hashes,
        }
        created_files.append(marker_path)
        marker_path.write_text(
            json.dumps(marker_payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    except OSError as exc:
        try:
            for path in created_files:
                path.unlink(missing_ok=True)
            if is_update:
                _cleanup_empty_dirs(target_dir, remove_root=False)
                target_dir.mkdir(parents=True, exist_ok=True)
                for rel_posix, raw_bytes in old_backup.items():
                    restore_path = target_dir / Path(rel_posix)
                    restore_path.parent.mkdir(parents=True, exist_ok=True)
                    restore_path.write_bytes(raw_bytes)
                marker_path.write_bytes(old_marker_bytes)
            else:
                _cleanup_empty_dirs(target_dir, remove_root=True)
        except OSError as restore_exc:
            raise InstallError(
                f"파일 설치 중 오류가 발생했고({exc}), 이전 상태 복원에도 실패했습니다({restore_exc}). "
                f"폴더 전체를 바로 지우지 말고 먼저 백업한 뒤, {MARKER_NAME}에 기록된 관리 파일과 남은 파일 상태를 확인하고 "
                f"설치 프로그램을 다시 실행하세요: {target_dir}"
            ) from restore_exc
        raise InstallError(
            f"파일 복사 또는 마커 기록 중 오류가 발생해 이전 상태로 복원했습니다: {exc}"
        ) from exc

    action = "업데이트" if is_update else "설치"
    print(f"SoDam RenderBoss Antigravity 플러그인 {action}를 완료했습니다(버전 {version}, 파일 {len(recorded_hashes)}개).")
    _print_post_install_notice(target_dir)


def uninstall(project_dir: Path, dry_run: bool) -> None:
    """프로젝트 폴더에서 이 설치 프로그램이 설치한 플러그인을 안전하게 제거합니다."""
    source_dir = _source_root()
    target_dir = project_dir / ".agents" / "plugins" / PLUGIN_DIR_NAME
    _validate_target_inside_project(project_dir, target_dir)
    _validate_target_relation(source_dir, target_dir)

    if not target_dir.exists():
        raise InstallError(f"제거할 플러그인 폴더가 없습니다: {target_dir}")

    marker = _load_marker(target_dir)
    managed_paths = _verify_managed_target(target_dir, marker)

    if dry_run:
        print(f"[미리보기 / 변경 없음] 제거 대상: {target_dir}")
        print(f"- 제거 예정 파일({len(managed_paths)}개) + {MARKER_NAME}:")
        for rel_posix in managed_paths:
            print(f"  * {rel_posix}")
        print("- `.agents/` 및 `.agents/plugins/` 폴더는 유지됩니다.")
        return

    total_files = len(managed_paths)
    removed_count = 0
    current_label = ""
    try:
        for rel_posix, path in managed_paths.items():
            current_label = rel_posix
            if path.exists() or path.is_symlink():
                path.unlink()
                removed_count += 1
        current_label = str(target_dir)
        _cleanup_empty_dirs(target_dir, remove_root=False)
        current_label = MARKER_NAME
        marker_path = target_dir / MARKER_NAME
        if marker_path.exists() or marker_path.is_symlink():
            marker_path.unlink()
    except OSError as exc:
        remaining_count = total_files - removed_count
        raise InstallError(
            f"제거 중 파일 처리에 실패했습니다({current_label}: {exc}). "
            f"이미 지운 관리 파일: {removed_count}/{total_files}개(남은 관리 파일: {remaining_count}개). "
            f"파일 잠금·권한을 확인하고 필요하면 폴더를 백업한 뒤, {MARKER_NAME}의 관리 파일 목록을 확인하거나 "
            f"같은 경로에 다시 설치한 뒤 `--uninstall`을 재시도하세요: {target_dir}"
        ) from exc
    root_cleanup_warning = ""
    try:
        if target_dir.is_dir():
            target_dir.rmdir()
    except FileNotFoundError:
        pass
    except OSError as exc:
        root_cleanup_warning = (
            f"- 주의: 빈 플러그인 폴더 정리는 건너뛰었습니다({exc}). "
            f"관리 파일과 {MARKER_NAME}은 모두 제거되어 다시 실행할 필요는 없으며, "
            f"원하면 빈 폴더만 직접 지워도 됩니다: {target_dir}"
        )
    print(f"SoDam RenderBoss Antigravity 플러그인을 제거했습니다: {target_dir}")
    print("- `.agents/` 및 `.agents/plugins/` 폴더는 그대로 유지되었습니다.")
    if root_cleanup_warning:
        print(root_cleanup_warning)


def build_parser() -> argparse.ArgumentParser:
    """명령줄 인자 파서를 생성합니다."""
    parser = argparse.ArgumentParser(
        prog="install.py",
        description="SoDam RenderBoss Antigravity 작업공간 플러그인 설치·업데이트·제거 도구",
    )
    parser.add_argument(
        "--project",
        type=Path,
        required=True,
        help="플러그인을 설치할 대상 프로젝트 폴더 경로",
    )
    parser.add_argument(
        "--uninstall",
        action="store_true",
        help="설치된 플러그인을 제거합니다.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="실제로 파일을 바꾸지 않고 수행될 작업만 미리 보여 줍니다.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI 진입점. 종료코드: 0 성공, 2 거절/사용 오류."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        project_dir: Path = args.project
        if not project_dir.is_dir():
            raise InstallError(f"대상 프로젝트 폴더가 존재하지 않거나 폴더가 아닙니다: {project_dir}")
        if args.uninstall:
            uninstall(project_dir, dry_run=args.dry_run)
        else:
            install_or_update(project_dir, dry_run=args.dry_run)
        return 0
    except InstallError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"파일 처리 오류: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
