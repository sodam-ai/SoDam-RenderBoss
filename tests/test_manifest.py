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


PINNED_ACTION = re.compile(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}")
VERSION_COMMENT = re.compile(r"#\s*v\d+\.\d+\.\d+")
BLOCK_SCALAR = re.compile(r"[|>](?:[+-][1-9]?|[1-9][+-]?)?(?:[ \t]+#.*)?")
STEP_PREFIX = re.compile(r"^[ \t]*(?:-[ \t]+)*")
FIELD = re.compile(r"""(?P<key>[\w.-]+|"[^"]*"|'[^']*')[ \t]*:[ \t]*""")
# In a flow collection, commas inside a quoted value do not start a new field.
FLOW_VALUE = re.compile(r'''"(?:\\.|[^"\\])*"|'(?:''|[^'])*'|[^,{}\[\]]+''')


def find_workflow_uses(text: str) -> list[tuple[str, str]]:
    """Read block keys directly. Only a collection at the start of a value opens flow syntax."""
    entries: list[tuple[str, str]] = []
    block_indent: int | None = None
    flow_depth = 0
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if block_indent is not None:
            if len(line) - len(line.lstrip()) > block_indent:
                continue
            block_indent = None

        pos = STEP_PREFIX.match(line).end()
        value = line[pos:]
        if not flow_depth:
            field = FIELD.match(value)
            if field:
                value = value[field.end():]
                key = _unquote_yaml_scalar(field["key"])
                if key == "uses":
                    ref, *comment = re.split(r"\s+(?=#)", value.rstrip(), maxsplit=1)
                    entries.append((ref, comment[0] if comment else ""))
                    continue
                if BLOCK_SCALAR.fullmatch(value.rstrip()):
                    block_indent = pos
                    continue
                if key == "run":
                    continue
            if not value.startswith(("{", "[")):
                continue

        refs = []
        while value and not value.startswith("#"):
            if value[0] in "{[":
                flow_depth += 1
                value = value[1:].lstrip()
            elif value[0] in "}]":
                flow_depth -= 1
                value = value[1:].lstrip()
            elif value[0] == ",":
                value = value[1:].lstrip()
            else:
                field = FIELD.match(value)
                if field:
                    value = value[field.end():]
                scalar = None if value.startswith("#") else FLOW_VALUE.match(value)
                if field and _unquote_yaml_scalar(field["key"]) == "uses":
                    refs.append(scalar[0].strip() if scalar else "")
                if scalar:
                    value = value[scalar.end():].lstrip()
        entries.extend((ref, value.strip()) for ref in refs)
    return entries


def _unquote_yaml_scalar(ref: str) -> str:
    cleaned = ref.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ("'", '"'):
        return cleaned[1:-1]
    return cleaned


def is_pinned_action(ref: str, comment: str) -> bool:
    cleaned = _unquote_yaml_scalar(ref)
    return PINNED_ACTION.fullmatch(cleaned) is not None and VERSION_COMMENT.fullmatch(comment.strip()) is not None


def _yaml_uses_values(node: object) -> list[str]:
    """Collect every direct `uses` string from a parsed YAML tree for cross-checking."""
    values: list[str] = []
    if isinstance(node, dict):
        if isinstance(node.get("uses"), str):
            values.append(node["uses"])
        for value in node.values():
            values.extend(_yaml_uses_values(value))
    elif isinstance(node, list):
        for item in node:
            values.extend(_yaml_uses_values(item))
    return values


class WorkflowTests(unittest.TestCase):
    """A version tag of an action can be moved to other code later; a full commit id cannot."""

    def test_every_action_is_pinned_to_a_commit_with_its_version_noted(self) -> None:
        used = [entry for path in sorted((ROOT / ".github" / "workflows").glob("*.y*ml"))
                for entry in find_workflow_uses(path.read_text(encoding="utf-8"))]
        self.assertTrue(used, "no action found: this check is looking in the wrong place")
        for ref, comment in used:
            with self.subTest(uses=ref, comment=comment):
                self.assertTrue(
                    is_pinned_action(ref, comment),
                    f"not pinned to a commit with its version: {ref} {comment}".strip(),
                )

    def test_workflow_action_pin_check_handles_spacing_and_inline_uses(self) -> None:
        sha = "a" * 40
        valid_yaml = f"""
jobs:
  test:
    steps:
      -   uses :   actions/checkout@{sha}   #   v5.1.0
      - uses: "actions/setup-python@{sha}"  # v6.3.0
      - {{ name: Node, uses: actions/setup-node@{sha} }} # v5.0.0
      # - uses: actions/ignored-comment@v1
      - name: Script containing uses text
        run: |
          echo "uses: actions/not-a-step@v1"
      - run: |2-
          <#
          uses: example/example@v1
          #>
          echo ok
      - run: >-2
          uses: example/folded@v1
      - run: "echo '{{ uses: actions/quoted-shell@v1 }}'"
      - run: 'echo {{ uses: actions/plain-shell@v1 }}'
      - run: echo '{{uses:actions/plain-no-space@v1}}'
"""
        found_valid = find_workflow_uses(valid_yaml)
        self.assertEqual(len(found_valid), 3)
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
        ]
        for sample in invalid_samples:
            with self.subTest(invalid_sample=sample):
                found = find_workflow_uses(sample)
                self.assertTrue(found, f"inline or block uses was missed: {sample}")
                self.assertTrue(any(not is_pinned_action(ref, comment) for ref, comment in found))

        # Keep the original shell fragments separate: the unquoted ": " is invalid YAML.
        for fragment in ("- run: echo '{ uses: actions/quoted-shell@v1 }'",
                         "- run: echo { uses: actions/plain-shell@v1 }"):
            self.assertEqual(find_workflow_uses(fragment), [])

        for sample in [valid_yaml, *invalid_samples]:
            with self.subTest(yaml_sample=sample):
                self.check_yaml_uses(sample)
        for path in sorted((ROOT / ".github" / "workflows").glob("*.y*ml")):
            with self.subTest(workflow=path.name):
                self.check_yaml_uses(path.read_text(encoding="utf-8"))

    def test_workflow_pin_check_after_an_apostrophe_or_script(self) -> None:
        pinned = "actions/checkout@" + "a" * 40
        first = f"- uses: {pinned} # v5.1.0\n"
        cases = [
            ("- {name: Check project's files, uses: actions/checkout@v5}\n", "actions/checkout@v5"),
            ("- run: echo '[{'\n- uses: actions/setup-node@v5\n", "actions/setup-node@v5"),
            ("- run: echo '[{uses:actions/checkout@v5}]'\n- uses: actions/setup-node@v5\n", "actions/setup-node@v5"),
            ("- name: Print '[{'\n  run: echo ok\n- uses: actions/setup-node@v5\n", "actions/setup-node@v5"),
            ("- {run: \"echo '[{uses:actions/fake@v1}]'\"}\n- uses: actions/setup-node@v5\n", "actions/setup-node@v5"),
            (
                (
                    "- run: |2-\n    <#\n    uses: example/example@v1\n    #>\n    echo ok\n"
                    "- uses: actions/setup-python@v6\n"
                ),
                "actions/setup-python@v6",
            ),
        ]
        for steps, unpinned in cases:
            with self.subTest(steps=steps):
                sample = first + steps
                found = find_workflow_uses(sample)
                self.assertEqual([ref for ref, _ in found], [pinned, unpinned])
                self.assertTrue(is_pinned_action(*found[0]))
                self.assertFalse(is_pinned_action(*found[1]))
                self.check_yaml_uses(sample)

    def check_yaml_uses(self, sample: str) -> None:
        """Cross-check with PyYAML when available. CI only requires Pillow."""
        try:
            import yaml  # type: ignore[import-untyped]
        except ModuleNotFoundError as exc:
            if exc.name != "yaml":
                raise
            return
        expected = _yaml_uses_values(yaml.safe_load(sample))
        actual = [_unquote_yaml_scalar(ref) for ref, _ in find_workflow_uses(sample)]
        self.assertEqual(actual, expected)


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
