"""Claude Code plugin/marketplace manifest tests (replace the two Codex-marketplace tests dropped in the port)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from collections import Counter
from pathlib import Path

try:
    import yaml
except ModuleNotFoundError as exc:
    if exc.name != "yaml":
        raise
    yaml = None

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

    def check_pins(self, text: str) -> None:
        # Reserve "uses" for complete pins. Script text cannot establish that an action exists.
        candidate = re.compile(r"\buses\b|\\[xuU][0-9a-f]", re.IGNORECASE)
        pinned = re.compile(r" *(?:- +)?uses: ([A-Za-z0-9_-]+/[A-Za-z0-9_.-]+@[0-9a-f]{40}) # v[0-9]+\.[0-9]+\.[0-9]+ *")
        non_plain = re.compile(r"""(?:^|[\s{,\[])\?|\?[^:]*:|['"]\s*:|\\\s*$""")
        found = Counter()
        run_indent = None
        for number, line in enumerate(text.split("\n"), 1):
            if not line.strip():
                continue
            if run_indent is not None and len(line) - len(line.lstrip(" ")) <= run_indent:
                run_indent = None
            if run_indent is None:
                self.assertNotRegex(line, non_plain, f"line {number}: not pinned using plain keys")
                run = re.match(r" *(?:- +)?((?:[&!]\S+ +)*run) *:", line)
                if run:
                    run_indent = run.start(1)
            if candidate.search(line):
                match = pinned.fullmatch(line)
                self.assertIsNotNone(match, f"line {number}: not pinned with a version comment")
                if run_indent is None:
                    found[match[1]] += 1
        self.assertTrue(found, "no action found: this check is looking in the wrong place")
        if yaml is not None:
            jobs = yaml.safe_load(text)["jobs"]
            actual = Counter(
                entry["uses"] for job in jobs.values()
                for entry in (job, *job.get("steps", [])) if "uses" in entry
            )
            self.assertEqual(actual, found, "not pinned: YAML jobs and steps differ from the line check")

    def test_every_action_is_pinned_to_a_commit_with_its_version_noted(self) -> None:
        workflows = sorted((ROOT / ".github" / "workflows").glob("*.y*ml"))
        self.assertTrue(workflows, "no workflows found")
        for path in workflows:
            with self.subTest(workflow=path.name):
                self.check_pins(path.read_text(encoding="utf-8"))

    def test_rejects_split_and_non_plain_keys(self) -> None:
        first = f"jobs:\n  build:\n    steps:\n      - uses: actions/checkout@{'a' * 40} # v5.1.0\n"
        for split in range(1, len("uses")):
            key = "uses"[:split] + "\\\n          " + "uses"[split:]
            extra = f'      - ? "{key}"\n        : actions/setup-node@v5'
            with self.subTest(split=split), self.assertRaisesRegex(AssertionError, "not pinned"):
                self.check_pins(first + extra)
        for extra in (
            "      - ? name\n        : Setup",
            "      - flag?: value",
            '      - "name": Setup',
            "      - 'name': Setup",
            '      - {"name": Setup, run: echo ok}',
            '      - "na\\\n          me": Setup',
        ):
            with self.subTest(extra=extra), self.assertRaisesRegex(AssertionError, "not pinned"):
                self.check_pins(first + extra)

    def test_script_lines_do_not_count_as_actions(self) -> None:
        pin = f"uses: actions/checkout@{'a' * 40} # v5.1.0"
        for header in ("- run: |", "- run: |2-", "- &step run: |", "- name: Script\n        run: >-2 # folded"):
            script = f"jobs:\n  build:\n    steps:\n      {header}\n\n          {pin}\n"
            with self.subTest(header=header):
                with self.assertRaisesRegex(AssertionError, "no action found"):
                    self.check_pins(script)
                self.check_pins(script + f"      - {pin}\n")
        if yaml is not None:
            with self.assertRaisesRegex(AssertionError, "YAML jobs and steps differ"):
                self.check_pins(f"jobs:\n  build:\n    env:\n      {pin}\n    steps:\n      - {pin}\n")

    def test_rejects_ambiguous_or_unpinned_uses_after_a_valid_step(self) -> None:
        sha = "a" * 40
        first = f"jobs:\n  build:\n    steps:\n      - uses: actions/checkout@{sha} # v5.1.0\n"
        self.check_pins(first + f"      - name: Node\n        uses: actions/setup-node@{sha} # v5.0.0")
        for extra in (
            # RB-R-020-1 through -5: keep the valid step so missing a second reference cannot pass.
            "      - {name: Check project's files, uses: actions/checkout@v5}",
            "      - run: echo '[{'\n      - uses: actions/setup-node@v5",
            "      - {name: Setup # old step ended here }\n         , uses: actions/setup-node@v5}",
            "      - uses: # comment\n          actions/setup-node@v5",
            "  other:\n    uses: # comment\n      actions/setup-node@v5",
            f"      - uses: actions/setup-node@{sha}#candidate # v5.0.0",
            f"      - uses: actions/setup-node@{sha}, # v5.0.0",
            f"      - uses: actions/setup-node@{sha},candidate # v5.0.0",
            "      - run: |2-\n          uses: example/example@v1",
            '      - {name: "Build\n           #1", uses: actions/setup-node@v5}',
            "      - &setup {uses: actions/setup-node@v5}\n      - *setup",
            r'      - "us\u0065s": actions/setup-node@v5',
            "      - uses : actions/setup-node@v5",
            "      - USES: actions/setup-node@v5",
            f"      - uses: actions/setup-node@{sha}",
            f"      - uses: actions/setup-node@{sha}0 # v5.0.0",
            f"      - uses: 'actions/setup-node@{sha}' # v5.0.0",
            f"      - {{uses: actions/setup-node@{sha}}} # v5.0.0",
            "      - uses: ./local",
            "      - uses: docker://example/image@sha256:" + "b" * 64,
        ):
            with self.subTest(extra=extra), self.assertRaisesRegex(AssertionError, "not pinned"):
                self.check_pins(first + extra)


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
