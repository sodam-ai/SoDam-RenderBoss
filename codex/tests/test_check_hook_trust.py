from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"


def _own(name: str):
    """This edition's script <name>, by path, under the name the scripts use for each other."""
    path = SCRIPT_DIR / f"{name}.py"
    module = sys.modules.get(name)
    if module is None or Path(getattr(module, "__file__", None) or "").resolve() != path:
        spec = importlib.util.spec_from_file_location(name, path)
        module = sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


trust = _own("check_hook_trust")

NEEDS_TOMLLIB = unittest.skipIf(
    trust.tomllib is None,
    "check_hook_trust.py reads config.toml with tomllib (Python 3.11+); on older Python it only reports UNKNOWN",
)

PLUGIN_ID = "demo-plugin@demo-market"
HOOK_KEY = f"{PLUGIN_ID}:hooks/hooks.json:user_prompt_submit:0:0"
STOP_KEY = f"{PLUGIN_ID}:hooks/hooks.json:stop:0:0"


def build_plugin(root: Path) -> None:
    (root / "hooks").mkdir(parents=True, exist_ok=True)
    (root / "hooks" / "hooks.json").write_text('{"hooks": {}}\n', encoding="utf-8")
    (root / "NOTICE").write_text("notice\n", encoding="utf-8")


def hook_state(key: str, content_hash: str, extra: str = "") -> str:
    return f'[hooks.state."{key}"]\n{extra}trusted_hash = "sha256:aaaa"\ntrusted_content_hash = "{content_hash}"\n\n'


def build_codex_home(home: Path, config_tail: str = "", entries: int = 1) -> Path:
    plugin = home / "plugins" / "cache" / "demo-market" / "demo-plugin" / "1.0.0"
    build_plugin(plugin)
    value = trust.plugin_content_hash(plugin)
    config = hook_state(HOOK_KEY, value)
    if entries == 2:
        config += hook_state(STOP_KEY, value)
    (home / "config.toml").write_text(config + config_tail, encoding="utf-8")
    return plugin


def run_main(home: Path) -> tuple[int, str]:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        code = trust.main(["--codex-home", str(home), "--marketplace", "demo-market", "--plugin", "demo-plugin"])
    return code, output.getvalue()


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


class PluginContentHashTests(unittest.TestCase):
    def test_hash_changes_when_a_file_changes_or_is_renamed(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            build_plugin(root)
            before = trust.plugin_content_hash(root)
            self.assertEqual(before, trust.plugin_content_hash(root))
            (root / "NOTICE").write_text("notice!\n", encoding="utf-8")
            changed = trust.plugin_content_hash(root)
            self.assertNotEqual(before, changed)
            when_released(lambda: (root / "NOTICE").rename(root / "NOTICE2"))
            self.assertNotEqual(changed, trust.plugin_content_hash(root))

    def test_hash_ignores_cache_and_virtualenv_entries(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            build_plugin(root)
            before = trust.plugin_content_hash(root)
            (root / "__pycache__").mkdir()
            (root / "__pycache__" / "x.cpython-314.pyc").write_bytes(b"x")
            (root / ".venv").mkdir()
            (root / ".venv" / "pyvenv.cfg").write_text("home", encoding="utf-8")
            (root / "demo.egg-info").mkdir()
            (root / "demo.egg-info" / "PKG-INFO").write_text("x", encoding="utf-8")
            (root / "stray.pyc").write_bytes(b"x")
            self.assertEqual(before, trust.plugin_content_hash(root))

    def test_hash_matches_the_value_verified_against_codex(self) -> None:
        # Top-level files only, so the expected value does not depend on the path separator.
        # The same algorithm reproduced the real trusted_content_hash of the installed plugin on 2026-12-08.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "a.txt").write_bytes(b"alpha")
            (root / "b.txt").write_bytes(b"beta")
            self.assertEqual(
                trust.plugin_content_hash(root),
                "sha256:e9d4b08b9ea6b0e245747a55c18ee37684bc9fb9cfb1c33c40caa994fb1c27eb",
            )


class ConfigReadingTests(unittest.TestCase):
    def test_hook_entries_only_for_the_requested_plugin(self) -> None:
        config = {"hooks": {"state": {
            HOOK_KEY: {"trusted_content_hash": "sha256:wanted"},
            "other@demo-market:hooks/hooks.json:stop:0:0": {"trusted_content_hash": "sha256:other"},
            "demo-plugin@other-market:hooks/hooks.json:stop:0:0": {"trusted_content_hash": "sha256:elsewhere"},
        }}}
        entries = trust.hook_entries(config, PLUGIN_ID)
        self.assertEqual(list(entries), ["hooks/hooks.json:user_prompt_submit:0:0"])
        self.assertEqual(trust.hook_entries(config, "missing@demo-market"), {})

    def test_switched_off_reports_every_kind_of_switch(self) -> None:
        config = {"features": {"plugin_hooks": False, "hooks": False},
                  "plugins": {PLUGIN_ID: {"enabled": False}}}
        entries = {"hooks/hooks.json:stop:0:0": {"enabled": False}, "hooks/hooks.json:x:0:0": {"enabled": True}}
        self.assertEqual(len(trust.switched_off(config, PLUGIN_ID, entries)), 4)
        self.assertEqual(trust.switched_off({}, PLUGIN_ID, {}), [])


@NEEDS_TOMLLIB
class MainTests(unittest.TestCase):
    def test_trusted_then_withdrawn_after_an_edit(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            plugin = build_codex_home(home)
            code, text = run_main(home)
            self.assertEqual(code, 0, text)
            self.assertIn("TRUSTED", text)

            (plugin / "NOTICE").write_text("edited after approval\n", encoding="utf-8")
            code, text = run_main(home)
            self.assertEqual(code, 1, text)
            self.assertIn("WITHDRAWN", text)

    def test_the_screen_note_comes_only_with_withdrawn_and_the_hook_definition_hash_is_never_compared(self) -> None:
        # synthetic homes only. The hook definition hash (trusted_hash) is not computed by this script (the Codex rule
        # is not known), so a different trusted_hash must change nothing: the verdict follows the folder fingerprint.
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            plugin = build_codex_home(home)
            config = home / "config.toml"
            # both agree on the fingerprint, trusted_hash is arbitrary: TRUSTED, no note
            code, text = run_main(home)
            self.assertEqual(code, 0, text)
            self.assertIn("TRUSTED", text)
            self.assertNotIn(trust.NOTE_SCREEN, text)
            config.write_text(config.read_text(encoding="utf-8").replace("sha256:aaaa", "sha256:bbbb"), encoding="utf-8")
            code, text = run_main(home)
            self.assertEqual(code, 0, text)
            self.assertNotIn("화면", text)
            # fingerprint differs (the folder changed), the saved definition hash is as before: WITHDRAWN + note
            (plugin / "NOTICE").write_text("edited after approval\n", encoding="utf-8")
            code, text = run_main(home)
            self.assertEqual(code, 1, text)
            self.assertIn("WITHDRAWN", text)
            self.assertIn(trust.NOTE_SCREEN, text)
            self.assertIn(trust.WITHDRAWN_LINE, text)
            self.assertIn("훅 정의 해시(trusted_hash)로 판단되고 이 스크립트는 그 계산법을 몰라 비교하지 않습니다", text)
            self.assertIn("먼저 새 Codex 세션에서 /hooks 를 열어", text)
            self.assertIn("'modified/검토 필요'로 보일 때만 이 플러그인 훅 하나만 다시 승인하세요", text)
            # both differ: same verdict and exit code, the note is printed once
            config.write_text(config.read_text(encoding="utf-8").replace("sha256:bbbb", "sha256:cccc"), encoding="utf-8")
            code, text = run_main(home)
            self.assertEqual(code, 1, text)
            self.assertEqual(text.count(trust.NOTE_SCREEN), 1)

    def test_the_wording_no_longer_claims_the_hook_is_skipped_or_orders_a_reapproval_first(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            plugin = build_codex_home(home)
            code, trusted = run_main(home)
            self.assertEqual(code, 0, trusted)
            self.assertIn(trust.TRUSTED_LINE, trusted)
            self.assertIn("폴더 지문", trusted)
            self.assertNotIn(trust.NOTE_SCREEN, trusted)  # no extra guidance line when trusted
            self.assertEqual(len(trusted.splitlines()), 4)
            (plugin / "NOTICE").write_text("edited after approval\n", encoding="utf-8")
            code, text = run_main(home)
            self.assertEqual(code, 1, text)
            for claim in ("건너뛰어", "안내 문구가 붙지 않습니다", "설치본이 승인된 내용과 다릅니다"):
                self.assertNotIn(claim, text)
            lines = text.splitlines()
            first = next(index for index, line in enumerate(lines) if line.startswith("WITHDRAWN"))
            self.assertEqual(lines[first], trust.WITHDRAWN_LINE)
            self.assertEqual(lines[first + 1], trust.NOTE_SCREEN)  # the check comes before any re-approval order
            self.assertLess(trust.NOTE_SCREEN.index("확인하고"), trust.NOTE_SCREEN.index("다시 승인"))

    def test_every_hook_entry_must_match(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            plugin = build_codex_home(home, entries=2)
            self.assertEqual(run_main(home)[0], 0)
            config = (home / "config.toml").read_text(encoding="utf-8")
            stale = trust.plugin_content_hash(plugin).removeprefix("sha256:")
            (home / "config.toml").write_text(
                config.replace(stale, "0" * 64, 1) if config.count(stale) == 2 else config, encoding="utf-8")
            code, text = run_main(home)
            self.assertEqual(code, 1, text)
            self.assertIn("불일치", text)
            self.assertIn("WITHDRAWN", text)

    def test_entry_without_a_fingerprint_is_never_reported_as_trusted(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            build_codex_home(home, config_tail=f'[hooks.state."{STOP_KEY}"]\ntrusted_hash = "sha256:bbbb"\n')
            code, text = run_main(home)
            self.assertEqual(code, 2, text)
            self.assertIn("비교 불가", text)
            self.assertNotIn("TRUSTED", text)

    def test_switched_off_hook_is_not_reported_as_trusted(self) -> None:
        for tail in ('[features]\nplugin_hooks = false\n',
                     f'[plugins."{PLUGIN_ID}"]\nenabled = false\n'):
            with self.subTest(tail=tail), tempfile.TemporaryDirectory() as folder:
                home = Path(folder)
                build_codex_home(home, config_tail=tail)
                code, text = run_main(home)
                self.assertEqual(code, 1, text)
                self.assertIn("DISABLED", text)
                self.assertNotIn("TRUSTED", text.replace("DISABLED", ""))

    def test_unknown_when_config_entry_or_cache_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            code, text = run_main(home)
            self.assertEqual(code, 2, text)
            self.assertIn("UNKNOWN", text)

            build_codex_home(home)
            (home / "config.toml").write_text("[marketplaces.demo-market]\n", encoding="utf-8")
            self.assertEqual(run_main(home)[0], 2)

            (home / "config.toml").write_text("this is = = not toml", encoding="utf-8")
            self.assertEqual(run_main(home)[0], 2)

            build_codex_home(home)
            for item in sorted((home / "plugins").rglob("*"), reverse=True):
                when_released(item.unlink if item.is_file() else item.rmdir)
            self.assertEqual(run_main(home)[0], 2)

    def test_unreadable_install_exits_with_unknown_instead_of_crashing(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            build_codex_home(home)
            with mock.patch.object(trust, "plugin_content_hash", side_effect=PermissionError("locked")):
                code, text = run_main(home)
            self.assertEqual(code, 2, text)
            self.assertIn("UNKNOWN", text)

    def test_script_never_writes_anything(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            build_codex_home(home)
            before = sorted(str(item) for item in home.rglob("*"))
            run_main(home)
            self.assertEqual(before, sorted(str(item) for item in home.rglob("*")))


    def test_non_table_hooks_or_state_reports_unknown_with_home_guidance(self) -> None:
        cases = (
            'hooks = "not-a-table"\n',
            '[hooks]\nstate = "not-a-table"\n',
            '[hooks]\nstate = ["a", "b"]\n',
            '[hooks]\nstate = 123\n',
        )
        for toml_text in cases:
            with self.subTest(toml_text=toml_text), tempfile.TemporaryDirectory() as folder:
                home = Path(folder)
                (home / "config.toml").write_text(toml_text, encoding="utf-8")
                code, text = run_main(home)
                self.assertEqual(code, 2, text)
                self.assertIn("UNKNOWN", text)
                self.assertIn("--codex-home", text)
                self.assertNotIn("TRUSTED", text)
                parsed = trust.tomllib.loads(toml_text)
                self.assertEqual(trust.hook_entries(parsed, PLUGIN_ID), {})

class OldPythonTests(unittest.TestCase):
    def test_without_tomllib_it_reports_unknown_and_never_trusted(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            build_codex_home(home)  # fingerprint matches, so Python 3.11+ would say TRUSTED
            with mock.patch.object(trust, "tomllib", None):
                code, text = run_main(home)
        self.assertEqual(code, 2, text)
        self.assertIn("UNKNOWN", text)
        self.assertIn("3.11", text)
        self.assertNotIn("TRUSTED", text)


if __name__ == "__main__":
    unittest.main()
