#!/usr/bin/env python3
"""Read-only check: does Codex still trust this plugin's hook?

Every time a plugin hook runs, Codex hashes the whole installed plugin folder and compares the
result with the ``trusted_content_hash`` saved in ``<CODEX_HOME>/config.toml``. When they differ,
the hook is skipped silently and the ``[RenderBoss]`` guidance line disappears. This script repeats
that comparison for every hook entry of the plugin and also reports hooks that were switched off
(``enabled = false``, ``[features] plugin_hooks = false``, a disabled plugin). It never writes a file,
never starts Codex and does not run the hook itself.

The hash follows ``codex-rs/hooks/src/engine/plugin_fingerprint.rs`` (checked against Codex 0.174.0).
Relative paths use the platform separator, so a Windows run hashes backslashes. A future Codex
release may change the rule; then the script reports WITHDRAWN while the hook still works, so
confirm in a new Codex session before re-approving.

The Codex screen (``/hooks``) judges a hook by its definition hash (``trusted_hash``), not by this folder
fingerprint. This script does not know how Codex computes that hash and does not guess it, so it never compares it:
when the folder fingerprint differs but the hook definition did not change, the screen can still show "Trusted"
while this script reports WITHDRAWN. The WITHDRAWN output says so and does not claim that the hook is skipped; confirm in a new session with ``/hooks``.

If several version folders exist, only the most recently modified one is checked.
Needs Python 3.11+ (``tomllib``).

Exit code: 0 trusted, 1 approval withdrawn or hook switched off, 2 could not check.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import struct
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    tomllib = None  # type: ignore[assignment]

DEFAULT_NAME = "architectural-render-guard"
SKIPPED_NAMES = frozenset({"__pycache__", ".venv"})
SKIPPED_SUFFIXES = (".pyc", ".egg-info")


WITHDRAWN_LINE = "WITHDRAWN: 설치본의 폴더 지문이 승인 기록의 지문과 다릅니다(이 스크립트는 폴더 지문만 비교합니다)."
NOTE_SCREEN = ("Codex 의 실제 승인 상태는 훅 정의 해시(trusted_hash)로 판단되고 이 스크립트는 그 계산법을 몰라 비교하지 않습니다. "
               "먼저 새 Codex 세션에서 /hooks 를 열어 이 플러그인 훅이 Trusted 인지 확인하고, 'modified/검토 필요'로 보일 때만 "
               "이 플러그인 훅 하나만 다시 승인하세요.")
TRUSTED_LINE = "TRUSTED: 설치본의 폴더 지문이 승인 기록과 같고 훅이 꺼져 있지 않습니다(실제 /hooks 상태는 새 세션에서 확인)."


def plugin_content_hash(root: Path) -> str:
    digest = hashlib.sha256(b"codex-plugin-bundle-v1")
    pending = [root]
    while pending:
        path = pending.pop()
        relative = "" if path == root else os.path.relpath(path, root)
        name = Path(relative).name
        if relative and (name in SKIPPED_NAMES or name.endswith(SKIPPED_SUFFIXES)):
            continue
        encoded = relative.encode("utf-8")
        digest.update(struct.pack("<Q", len(encoded)))
        digest.update(encoded)
        if path.is_dir():
            digest.update(b"directory")
            names = sorted(os.listdir(path), key=lambda item: item.encode("utf-8"))
            pending.extend(path / item for item in reversed(names))
        else:
            data = path.read_bytes()
            digest.update(b"file")
            digest.update(struct.pack("<Q", len(data)))
            digest.update(data)
    return "sha256:" + digest.hexdigest()


def hook_entries(config: dict, plugin_id: str) -> dict[str, dict]:
    """Saved hook entries of ``plugin@marketplace``, keyed by the part after ``plugin@marketplace:``."""
    hooks = config.get("hooks")
    if not isinstance(hooks, dict):
        return {}
    state = hooks.get("state")
    if not isinstance(state, dict):
        return {}
    prefix = plugin_id + ":"
    return {key[len(prefix):]: value for key, value in state.items()
            if key.startswith(prefix) and isinstance(value, dict)}


def switched_off(config: dict, plugin_id: str, entries: dict[str, dict]) -> list[str]:
    reasons = []
    features = config.get("features")
    if isinstance(features, dict):
        for name in ("plugin_hooks", "hooks"):
            if features.get(name) is False:
                reasons.append(f"[features] {name} 가 꺼져 있습니다")
    plugins = config.get("plugins")
    plugin_cfg = plugins.get(plugin_id) if isinstance(plugins, dict) else None
    if isinstance(plugin_cfg, dict) and plugin_cfg.get("enabled") is False:
        reasons.append("플러그인이 꺼져 있습니다")
    reasons.extend(f"훅 {key} 가 꺼져 있습니다" for key, value in entries.items() if value.get("enabled") is False)
    return reasons


def installed_copies(codex_home: Path, marketplace: str, plugin: str) -> list[Path]:
    base = codex_home / "plugins" / "cache" / marketplace / plugin
    if not base.is_dir():
        return []
    folders = [item for item in base.iterdir() if item.is_dir()]
    return sorted(folders, key=lambda item: item.stat().st_mtime, reverse=True)


def short(value: str) -> str:
    return value.removeprefix("sha256:")[:12]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only check of the Codex hook trust for this plugin.")
    parser.add_argument("--codex-home", type=Path, help="default: $CODEX_HOME, else ~/.codex")
    parser.add_argument("--marketplace", default=DEFAULT_NAME)
    parser.add_argument("--plugin", default=DEFAULT_NAME)
    args = parser.parse_args(argv)

    if tomllib is None:
        print("UNKNOWN: Python 3.11 이상이 필요합니다.")
        return 2
    home = args.codex_home or Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    config_path = home / "config.toml"
    print(f"읽은 설정 파일: {config_path}")
    try:
        with config_path.open("rb") as handle:
            config = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError) as error:
        print(f"UNKNOWN: 설정 파일을 읽지 못했습니다 ({error}). Codex 홈 폴더가 맞는지 확인하고 --codex-home <폴더> 로 지정하세요.")
        return 2

    hooks = config.get("hooks")
    if (hooks is not None and not isinstance(hooks, dict)) or (
        isinstance(hooks, dict) and "state" in hooks and not isinstance(hooks["state"], dict)
    ):
        print("UNKNOWN: 설정 파일의 hooks.state 구조가 표 형식이 아닙니다. "
              "활성 Codex 홈이 맞는지 확인하고 --codex-home <폴더> 로 지정하세요.")
        return 2

    plugin_id = f"{args.plugin}@{args.marketplace}"
    entries = hook_entries(config, plugin_id)
    approved = {key: value["trusted_content_hash"] for key, value in entries.items()
                if isinstance(value.get("trusted_content_hash"), str)}
    unverifiable = [key for key in entries if key not in approved]
    if not approved:
        print("UNKNOWN: 이 플러그인 훅의 승인 지문이 없습니다. 아직 승인하지 않았거나 다른 Codex 홈을 읽었을 수 있습니다 "
              "(활성 홈을 --codex-home <폴더> 로 지정하세요).")
        return 2

    try:
        copies = installed_copies(home, args.marketplace, args.plugin)
        if not copies:
            print(f"UNKNOWN: 설치본을 찾지 못했습니다 ({home / 'plugins' / 'cache' / args.marketplace / args.plugin}).")
            return 2
        newest = copies[0]
        actual = plugin_content_hash(newest)
    except OSError as error:
        print(f"UNKNOWN: 설치본을 읽지 못했습니다 ({error}).")
        return 2

    print(f"설치본: {newest.name} (지문 {short(actual)})")
    if len(copies) > 1:
        print(f"WARNING: 버전 폴더가 {len(copies)}개입니다. 가장 최근에 수정된 폴더만 검사했습니다.")
    withdrawn = False
    for key, value in approved.items():
        same = value == actual
        withdrawn = withdrawn or not same
        print(f"  - {key}: {'일치' if same else '불일치'} (승인 지문 {short(value)})")
    for key in unverifiable:
        print(f"  - {key}: 비교 불가 (승인 지문 없음)")

    reasons = switched_off(config, plugin_id, entries)
    for reason in reasons:
        print(f"  - {reason}")
    if withdrawn:
        print(WITHDRAWN_LINE)
        print(NOTE_SCREEN)
    if reasons:
        print("DISABLED: 훅이 꺼져 있어 안내 문구가 붙지 않습니다. 설정에서 다시 켜세요(/hooks).")
    if withdrawn or reasons:
        return 1
    if unverifiable:
        print("UNKNOWN: 승인 지문이 없는 훅 항목이 있어 전부 확인하지 못했습니다. 새 Codex 세션에서 /hooks 로 확인하세요.")
        return 2
    print(TRUSTED_LINE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
