"""Claude Code plugin/marketplace manifest tests (replace the two Codex-marketplace tests dropped in the port)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_JSON = ROOT / ".claude-plugin" / "plugin.json"
MARKET_JSON = ROOT / ".claude-plugin" / "marketplace.json"
SEMVER = re.compile(r"\d+\.\d+\.\d+")
TEXT_SUFFIXES = {".py", ".md", ".json", ".mjs", ".txt", ".html", ".toml", ".yml", ".yaml", ".gitattributes"}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def tracked_files() -> list[Path]:
    git = shutil.which("git")
    if not git:
        return []
    done = subprocess.run([git, "-C", str(ROOT), "ls-files"], capture_output=True, text=True,
                          encoding="utf-8", check=False)
    if done.returncode != 0:
        return []
    return [ROOT / line for line in done.stdout.splitlines() if line]


class PluginManifestTests(unittest.TestCase):
    def test_plugin_json_basics(self) -> None:
        plugin = load(PLUGIN_JSON)
        self.assertEqual(plugin["name"], "sodam-renderboss")
        self.assertRegex(plugin["version"], SEMVER)
        self.assertEqual(plugin["license"], "Apache-2.0")
        self.assertTrue(plugin["description"].strip())
        self.assertEqual(plugin["author"]["name"], "SoDam AI Studio")

    def test_components_are_auto_discovered_not_declared(self) -> None:
        """Declaring hooks makes Claude Code load them twice ("Duplicate hooks") and the plugin fails to load."""
        plugin = load(PLUGIN_JSON)
        for key in ("hooks", "agents", "skills", "commands", "mcpServers"):
            self.assertNotIn(key, plugin)

    def test_marketplace_matches_plugin(self) -> None:
        plugin, market = load(PLUGIN_JSON), load(MARKET_JSON)
        self.assertEqual(market["name"], "sodam-renderboss-marketplace")
        self.assertTrue(market["owner"]["name"])
        self.assertEqual(len(market["plugins"]), 1)
        entry = market["plugins"][0]
        self.assertEqual(entry["name"], plugin["name"])
        self.assertEqual(entry["source"], "./")
        self.assertEqual(entry["version"], plugin["version"])
        self.assertEqual(entry["license"], plugin["license"])

    def test_every_component_the_plugin_relies_on_exists(self) -> None:
        for relative in ("hooks/hooks.json", "hooks/renderboss-hint.mjs", "skills/renderboss/SKILL.md",
                         "agents/renderboss-reviewer.md", "scripts/render_guard.py", "scripts/builtin_guard.py",
                         "scripts/comfy_connector.py", "workflows/qwen-image-edit-2511.api.json",
                         "workflows/qwen-image-2512.api.json", "LICENSE", "NOTICE", "requirements.txt"):
            with self.subTest(path=relative):
                self.assertTrue((ROOT / relative).is_file())

    def test_hooks_json_is_the_only_hook_registration(self) -> None:
        self.assertEqual(sorted(load(ROOT / "hooks" / "hooks.json")["hooks"]), ["UserPromptSubmit"])


class WorkflowTests(unittest.TestCase):
    """A version tag of an action can be moved to other code later; a full commit id cannot."""

    def test_every_action_is_pinned_to_a_commit_with_its_version_noted(self) -> None:
        pinned = re.compile(r"[\w.-]+/[\w./-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+")
        used = [value.strip() for path in sorted((ROOT / ".github" / "workflows").glob("*.y*ml"))
                for value in re.findall(r"^\s*(?:-\s+)?uses:(.*)$", path.read_text(encoding="utf-8"), re.MULTILINE)]
        self.assertTrue(used, "no action found: this check is looking in the wrong place")
        for value in used:
            with self.subTest(uses=value):
                self.assertIsNotNone(pinned.fullmatch(value), f"not pinned to a commit with its version: {value}")


class ReadmeTests(unittest.TestCase):
    """The READMEs must stay true to the code (install line, error messages, defaults)."""

    def test_both_readmes_have_the_install_line_and_link_each_other(self) -> None:
        line = "claude plugin install sodam-renderboss --marketplace sodam-ai/SoDam-RenderBoss"
        ko = (ROOT / "README.md").read_text(encoding="utf-8")
        en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        self.assertIn(line, ko)
        self.assertIn(line, en)
        self.assertIn("README.en.md", ko)
        self.assertIn("README.md", en)

    def test_in_app_install_ids_match_the_manifests(self) -> None:
        """The in-app two-step install must use the real plugin and marketplace names."""
        plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["name"]
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))["name"]
        for readme in ("README.md", "README.en.md"):
            body = (ROOT / readme).read_text(encoding="utf-8")
            with self.subTest(readme=readme):
                self.assertIn("/plugin marketplace add sodam-ai/SoDam-RenderBoss", body)
                self.assertIn(f"/plugin install {plugin}@{market}", body)

    def test_documented_error_messages_exist_in_the_code(self) -> None:
        code = (ROOT / "scripts" / "comfy_connector.py").read_text(encoding="utf-8")
        code += (ROOT / "scripts" / "builtin_guard.py").read_text(encoding="utf-8")
        for message in ("ComfyUI is not reachable", "Timed out after", "already exists",
                        "does not match the requested proportions", "found in ComfyUI"):
            with self.subTest(message=message):
                self.assertIn(message, code)

    def test_documented_defaults_match_the_code(self) -> None:
        code = (ROOT / "scripts" / "comfy_connector.py").read_text(encoding="utf-8")
        for text in ("http://127.0.0.1:8188", "RENDERBOSS_COMFY_URL", "q6_k"):
            self.assertIn(text, code)
        for readme in ("README.md", "README.en.md"):
            body = (ROOT / readme).read_text(encoding="utf-8")
            for text in ("http://127.0.0.1:8188", "RENDERBOSS_COMFY_URL", "--no-install", "input/renderboss"):
                with self.subTest(readme=readme, text=text):
                    self.assertIn(text, body)

    def test_readmes_mention_the_confirmation_before_submitting(self) -> None:
        for readme, text in (("README.md", "한 번 확인"), ("README.en.md", "asks you to confirm once")):
            body = (ROOT / readme).read_text(encoding="utf-8")
            with self.subTest(readme=readme):
                self.assertIn(text, body)

    def test_readmes_describe_the_remote_opt_in_and_its_risk(self) -> None:
        for readme, warning in (("README.md", "암호화"), ("README.en.md", "unencrypted")):
            body = (ROOT / readme).read_text(encoding="utf-8")
            with self.subTest(readme=readme):
                self.assertIn("--allow-remote", body)
                self.assertIn(warning, body)

    def test_readmes_state_the_two_known_input_limits(self) -> None:
        """The independent review left two inputs unrestricted on purpose (job file size, network-share paths)."""
        for readme, share, size in (("README.md", "네트워크 공유", "크기를 미리 제한하지 않아"),
                                    ("README.en.md", "network share", "is not limited before it is read")):
            body = (ROOT / readme).read_text(encoding="utf-8")
            with self.subTest(readme=readme):
                self.assertIn(share, body)
                self.assertIn(size, body)

    def test_html_readmes_are_in_sync_with_markdown(self) -> None:
        for markdown, page in (("README.md", "README.html"), ("README.en.md", "README.en.html")):
            title = (ROOT / markdown).read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()
            html = (ROOT / page).read_text(encoding="utf-8")
            with self.subTest(page=page):
                self.assertIn(title, html)
                self.assertIn("claude plugin install sodam-renderboss", html)
                self.assertNotIn("<script", html.lower())


class PackageContentTests(unittest.TestCase):
    """What gets published must not contain generated images, local handover files, or machine paths."""

    def setUp(self) -> None:
        self.files = tracked_files()
        if not self.files:
            self.skipTest("not a git checkout")

    def test_no_generated_or_local_only_files_are_tracked(self) -> None:
        forbidden = ("outputs/", "_previews/", "gate0/", "tasks/", ".venv/", ".omc/", ".ruff_cache/")
        names = {"CHECKPOINT.md", "AUDIT.log", ".env"}
        for path in self.files:
            relative = path.relative_to(ROOT).as_posix()
            with self.subTest(path=relative):
                self.assertFalse(relative.startswith(forbidden))
                self.assertNotIn(path.name, names)
                self.assertNotIn(path.suffix.lower(), {".png", ".jpg", ".jpeg", ".webp", ".gguf", ".safetensors",
                                                         ".log", ".pyc"})

    def test_no_machine_paths_or_secrets_in_tracked_text(self) -> None:
        machine = re.compile(r"[A-Za-z]:\\Users\\|[A-Za-z]:/Users/|[A-Za-z]:\\AI_Dev|[A-Za-z]:/AI_Dev|/Users/[a-z]")
        secret = re.compile(r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*[\"']?[A-Za-z0-9_\-]{12,}|"
                            r"sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}")
        for path in self.files:
            if path.suffix.lower() not in TEXT_SUFFIXES or not path.is_file():
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            relative = path.relative_to(ROOT).as_posix()
            with self.subTest(path=relative):
                self.assertIsNone(machine.search(text), f"machine path in {relative}")
                self.assertIsNone(secret.search(text), f"secret-like text in {relative}")

    def test_plugin_package_is_small(self) -> None:
        total = sum(path.stat().st_size for path in self.files if path.is_file())
        self.assertLess(total, 2 * 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
