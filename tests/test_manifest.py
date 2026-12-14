"""Claude Code plugin/marketplace manifest tests (replace the two Codex-marketplace tests dropped in the port)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from collections import Counter
from pathlib import Path
from textwrap import indent

try:
    import yaml  # type: ignore[import-untyped]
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


# Policy: one complete uses entry per line, even in comments and scripts. No multiline uses.
# Escaped keys and YAML anchors are outside the raw scan's scope.
USES_WORD = re.compile(r"\buses\b", re.IGNORECASE)
WORKFLOW_USE = re.compile(r"""uses\s*:\s*(['"]?)([^\s'"#,}]+)\1(?=$|[\s,}'"])""", re.IGNORECASE)
PINNED_ACTION = re.compile(r"""[^\s'"@#]+@[0-9a-f]{40}""")
LOCAL_ACTION = re.compile(r"""\./[^\s'"#]+""")
PINNED_IMAGE = re.compile(r"""docker://[^\s'"#]+@sha256:[0-9a-f]{64}""")
VERSION_COMMENT = re.compile(r"#[ \t]*v\d+\.\d+\.\d+")


def find_workflow_uses(text: str) -> list[tuple[str, str]]:
    entries = []
    for line in text.splitlines():
        words = list(USES_WORD.finditer(line))
        if len(words) != 1:
            continue
        match = WORKFLOW_USE.match(line, words[0].start())
        if match:
            comment = re.search(r"[ \t]+(#.*)", line[match.end():])
            entries.append((match[2], comment[1].strip() if comment else ""))
    return entries


def is_pinned_action(ref: str, comment: str) -> bool:
    if ref.startswith("./"):
        return LOCAL_ACTION.fullmatch(ref) is not None
    if ref.startswith("docker://"):
        return PINNED_IMAGE.fullmatch(ref) is not None
    return PINNED_ACTION.fullmatch(ref) is not None and VERSION_COMMENT.fullmatch(comment) is not None


class WorkflowTests(unittest.TestCase):
    def check_yaml_uses(self, text: str, found: list[tuple[str, str]]) -> None:
        if yaml is None:
            return
        workflow = yaml.safe_load(text)
        expected = Counter(
            entry["uses"]
            for job in workflow["jobs"].values()
            for entry in (job, *job.get("steps", []))
            if "uses" in entry
        )
        self.assertFalse(expected - Counter(ref for ref, _ in found), "raw scan missed a YAML job or step")

    def check_raw_pins(self, text: str) -> list[tuple[str, str]]:
        lines = sum(bool(USES_WORD.search(line)) for line in text.splitlines())
        found = find_workflow_uses(text)
        self.assertTrue(lines, "no action found")
        for ref, comment in found:
            self.assertTrue(is_pinned_action(ref, comment), f"check pin and version: {ref}")
        self.assertEqual(lines, len(found), "each uses line must contain one complete pin")
        return found

    def check_workflow_pins(self, text: str) -> None:
        self.check_yaml_uses(text, self.check_raw_pins(text))

    def test_every_action_is_pinned_to_a_commit_with_its_version_noted(self) -> None:
        workflows = sorted((ROOT / ".github" / "workflows").glob("*.y*ml"))
        self.assertTrue(workflows, "no workflows found")
        for path in workflows:
            with self.subTest(workflow=path.name):
                self.check_workflow_pins(path.read_text(encoding="utf-8"))

    def test_requires_one_complete_pin_per_uses_line(self) -> None:
        sha = "a" * 40
        first = f"jobs:\n  build:\n    steps:\n      - uses: actions/checkout@{sha} # v5.1.0\n"
        self.check_workflow_pins(first + "  other:\n    uses: './.github/workflows/local.yml'")
        self.check_raw_pins(f"  - {{USES: 'actions/setup-node@{sha}', name: Node}} # v5.0.0")
        for extra in (
            "      - uses: # comment\n          actions/setup-node@v5",
            "  other:\n    uses: # comment\n      actions/setup-node@v5",
            f"      - uses: actions/setup-node@{sha}#candidate # v5.0.0",
            f"      - uses: actions/setup-node@{sha}#candidate",
            f"      - uses:\n          actions/setup-node@{sha} # v5.0.0",
            "      - uses:",
            "      - Uses: actions/setup-node@v5",
            "      - run: echo USES",
            "      - uses: ./local#candidate",
            f"      - uses: docker://example/image@sha256:{'b' * 64}#candidate",
            "      - uses: './local'#candidate",
            "      - uses: './local",
            "      - uses: # uses: ./local",
            "      - uses: # comment\n      - {uses: ./local, uses: ./other}",
            "      - {uses: ./local, uses: ./other}",
            "      - 'uses': 'actions/setup-node@v5'",
            '      - "uses": "actions/setup-node@v5"',
        ):
            with self.subTest(extra=extra), self.assertRaises(AssertionError):
                self.check_workflow_pins(first + extra)

    def test_workflow_action_pin_check_handles_spacing_and_inline_uses(self) -> None:
        sha = "a" * 40
        digest = "b" * 64
        valid_yaml = f"""
jobs:
  test:
    steps:
      -   uses :   actions/checkout@{sha}   #   v5.1.0
      - uses: "actions/setup-python@{sha}"  # v6.3.0
      - {{ name: Node, uses: actions/setup-node@{sha} }} # v5.0.0
      - uses: ./local/action
      - uses: docker://example/image@sha256:{digest}
"""
        found_valid = self.check_raw_pins(valid_yaml)
        self.assertEqual(len(found_valid), 5)
        self.check_yaml_uses(valid_yaml, found_valid)
        for ref, comment in found_valid:
            with self.subTest(valid_ref=ref, valid_comment=comment):
                self.assertTrue(is_pinned_action(ref, comment))

        invalid_samples = [
            "      - { name: Checkout, uses: actions/checkout@v5 }",
            "      - { name: Check 'til done, uses: actions/checkout@v5 }",
            '      - { name: "don\'t, stop", uses: actions/checkout@v5 }',
            "      - { name: 'don''t, stop', uses: actions/checkout@v5 }",
            "      - {name: Checkout, uses : 'actions/checkout@v5', with: {fetch-depth: 0}}",
            "    steps: [{uses: actions/checkout@v5}, {uses: actions/setup-python@v6}]",
            "      - {\n          name: Checkout,\n          uses: actions/checkout@v5,\n        }",
            f"      - uses: actions/checkout@{sha}",
            f"      - uses: actions/checkout@{sha}#v5.1.0",
            f"      - {{ uses: actions/checkout@{sha} }}",
            "      - run: |\n          echo hi\n        uses: actions/checkout@v5",
            "      - run: |2-\n          uses: example/in-body@v1\n        uses: actions/checkout@v5",
            "- uses: docker://example/image:latest",
            f"- uses: docker://example/image@sha256:{digest[:-1]}",
            f"- uses: actions/checkout@{sha[:-1]} # v5.1.0",
            f"- uses: actions/checkout@{sha}a # v5.1.0",
            "- run: echo '{ uses: actions/quoted-shell@v1 }'",
            "- run: echo { uses: actions/plain-shell@v1 }",
            "- run: |\n    echo \"uses: actions/not-a-step@v1\"",
            "- run: echo '{uses:actions/plain-no-space@v1}'",
            "- run: \"echo '{ uses: actions/quoted-shell@v1 }'\"",
            "- run: 'echo { uses: actions/plain-shell@v1 }'",
        ]
        for sample in invalid_samples:
            with self.subTest(invalid_sample=sample), self.assertRaises(AssertionError):
                self.check_raw_pins(f"- uses: actions/checkout@{sha} # v5.1.0\n" + sample)

    def test_workflow_pin_check_regressions(self) -> None:
        pinned = "actions/checkout@" + "a" * 40
        first = f"- uses: {pinned} # v5.1.0\n"
        node = "actions/setup-node@v5"
        fake = "example/fake@v1"
        # Each case follows a pinned step, so simply finding one action cannot pass the test.
        cases = [
            ("- {name: Check project's files, uses: actions/checkout@v5}", ["actions/checkout@v5"]),
            ("- {name: Check files, uses: actions/checkout@v5}", ["actions/checkout@v5"]),
            ("- run: echo '[{'\n- uses: actions/setup-node@v5", [node]),
            ("- run: echo 'normal'\n- uses: actions/setup-node@v5", [node]),
            ("- run: echo '[{uses:actions/checkout@v5}]'\n- uses: actions/setup-node@v5", ["actions/checkout@v5", node]),
            ("- name: Print '[{'\n  run: echo ok\n- uses: actions/setup-node@v5", [node]),
            ("- {run: \"echo '[{uses:actions/fake@v1}]'\"}\n- uses: actions/setup-node@v5", ["actions/fake@v1", node]),
            ("- run: |2-\n    <#\n    uses: example/example@v1\n    #>\n    echo ok", ["example/example@v1"]),
            ("- run: |-\n    <#\n    uses: example/example@v1\n    #>\n    echo ok", ["example/example@v1"]),
            (
                "- run: |2-\n    <#\n    uses: example/example@v1\n    #>\n    echo ok\n- uses: actions/setup-python@v6",
                ["example/example@v1", "actions/setup-python@v6"],
            ),
            ("- run: >-2\n    uses: example/folded@v1\n- uses: actions/setup-node@v5", ["example/folded@v1", node]),
            ("- {name: Setup # old step ended here }\n   , uses: actions/setup-node@v5}", [node]),
            ("- {name: Setup # old step ended here\n   , uses: actions/setup-node@v5}", [node]),
            ('- {name: "Build\n     #1", uses: actions/setup-node@v5}', [node]),
            ("- {name: 'Build\n     #1', uses: actions/setup-node@v5}", [node]),
            ("- {name: Setup # example, uses: example/fake@v1\n   , run: echo ok}", [fake]),
            ('- run: "echo\n    uses: example/fake@v1"', [fake]),
            ("# uses: example/fake@v1", [fake]),
        ]
        for steps, expected in cases:
            with self.subTest(steps=steps):
                sample = first + steps
                found = find_workflow_uses(sample)
                self.assertEqual([ref for ref, _ in found], [pinned, *expected])
                self.assertTrue(is_pinned_action(*found[0]))
                self.assertTrue(all(not is_pinned_action(*entry) for entry in found[1:]))
                with self.assertRaises(AssertionError):
                    self.check_raw_pins(sample)
                self.check_yaml_uses("jobs:\n  build:\n    steps:\n" + indent(sample, "      "), found)

    def test_yaml_crosscheck_detects_hidden_or_repeated_steps(self) -> None:
        pinned = "actions/checkout@" + "a" * 40
        first = f"jobs:\n  build:\n    steps:\n      - uses: {pinned} # v5.1.0\n"
        for step in (
            r'- "us\u0065s": actions/setup-node@v5',
            r'- "u\x73es": actions/setup-node@v5',
            "- &setup {uses: actions/setup-node@v5}\n- *setup",
        ):
            with self.subTest(step=step):
                text = first + indent(step, "      ")
                found = find_workflow_uses(text)
                self.assertIn((pinned, "# v5.1.0"), found)
                if "&setup" in step:
                    self.assertIn(("actions/setup-node@v5", ""), found)
                    self.assertFalse(is_pinned_action(*found[-1]))
                if yaml is not None:
                    with self.assertRaisesRegex(AssertionError, "raw scan missed"):
                        self.check_yaml_uses(text, found)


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
