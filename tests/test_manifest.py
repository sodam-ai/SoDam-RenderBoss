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
BLOCK_SCALAR_START = re.compile(r":[ \t]*[|>](?:[+-][1-9]?|[1-9][+-]?)?[ \t]*$")
BLOCK_USES = re.compile(r"^[ \t]*(?:-[ \t]+)*(?:uses|\"uses\"|'uses')[ \t]*:(.*)$")
FLOW_USES_KEY = re.compile(r"(?:uses|\"uses\"|'uses')[ \t]*:")


def _starts_yaml_quote(text: str, index: int) -> bool:
    """Only a scalar's opening quote is structural. A plain name can contain apostrophes."""
    if text[index] not in ("'", '"'):
        return False
    prefix = text[:index].rstrip()
    return not prefix or prefix[-1] in "{[,:" or (prefix == "-" and text[index - 1].isspace())


def _split_yaml_comment(line: str) -> tuple[str, str]:
    """Split a YAML line into (code, comment) without cutting inside single or double quotes."""
    quote: str | None = None
    index = 0
    while index < len(line):
        ch = line[index]
        if quote is not None:
            if quote == '"' and ch == "\\" and index + 1 < len(line):
                index += 2
                continue
            if quote == "'" and ch == "'" and index + 1 < len(line) and line[index + 1] == "'":
                index += 2
                continue
            if ch == quote:
                quote = None
        else:
            if _starts_yaml_quote(line, index):
                quote = ch
            elif ch == "#" and (index == 0 or line[index - 1] in (" ", "\t")):
                return line[:index], line[index:]
        index += 1
    return line, ""


def _read_flow_value(code: str, start: int) -> tuple[str, int]:
    """Read a YAML flow-mapping value up to a comma or closing brace at the same nesting level."""
    quote: str | None = None
    depth = 0
    index = start
    while index < len(code):
        ch = code[index]
        if quote is not None:
            if quote == '"' and ch == "\\" and index + 1 < len(code):
                index += 2
                continue
            if quote == "'" and ch == "'" and index + 1 < len(code) and code[index + 1] == "'":
                index += 2
                continue
            if ch == quote:
                quote = None
        else:
            if _starts_yaml_quote(code, index):
                quote = ch
            elif ch in ("{", "["):
                depth += 1
            elif ch in ("}", "]"):
                if depth == 0:
                    break
                depth -= 1
            elif ch == "," and depth == 0:
                break
        index += 1
    return code[start:index].strip(), index


def _extract_flow_uses(code: str, brace_depth: int) -> tuple[list[str], int]:
    """Extract inline/flow-mapping `uses:` values on one YAML line, updating brace depth."""
    found: list[str] = []
    quote: str | None = None
    expect_key = brace_depth > 0
    prev_non_space = ""
    index = 0
    while index < len(code):
        ch = code[index]
        if quote is not None:
            if quote == '"' and ch == "\\" and index + 1 < len(code):
                index += 2
                continue
            if quote == "'" and ch == "'" and index + 1 < len(code) and code[index + 1] == "'":
                index += 2
                continue
            if ch == quote:
                quote = None
            index += 1
            continue
        if code.startswith("${{", index):
            end = code.find("}}", index + 3)
            index = len(code) if end == -1 else end + 2
            prev_non_space = "}"
            continue
        if expect_key and brace_depth > 0:
            while index < len(code) and code[index] in (" ", "\t"):
                index += 1
            if index >= len(code):
                break
            match = FLOW_USES_KEY.match(code, index)
            if match:
                val, index = _read_flow_value(code, match.end())
                found.append(val)
                expect_key = False
                prev_non_space = ":"
                continue
            expect_key = False
            ch = code[index]
        if _starts_yaml_quote(code, index):
            quote = ch
            prev_non_space = ch
        elif ch == "{" and (brace_depth > 0 or prev_non_space in ("", "-", ":", "[", ",", "{")):
            brace_depth += 1
            expect_key = True
            prev_non_space = ch
        elif ch == "}" and brace_depth > 0:
            brace_depth -= 1
            expect_key = False
            prev_non_space = ch
        elif ch == "," and brace_depth > 0:
            expect_key = True
            prev_non_space = ch
        elif ch not in (" ", "\t"):
            prev_non_space = ch
        index += 1
    return found, brace_depth


def find_workflow_uses(text: str) -> list[tuple[str, str]]:
    """Return every (action_ref, trailing_comment) referenced by `uses:` in a workflow YAML."""
    entries: list[tuple[str, str]] = []
    block_indent: int | None = None
    brace_depth = 0
    for raw_line in text.splitlines():
        if block_indent is not None:
            if not raw_line.strip():
                continue
            indent = len(raw_line) - len(raw_line.lstrip(" "))
            if indent > block_indent:
                continue
            block_indent = None
        code, comment = _split_yaml_comment(raw_line)
        if not code.strip():
            continue
        if brace_depth == 0:
            match = BLOCK_USES.match(code)
            if match:
                entries.append((match.group(1).strip(), comment.strip()))
                continue
        flow_refs, brace_depth = _extract_flow_uses(code, brace_depth)
        for ref in flow_refs:
            entries.append((ref, comment.strip()))
        if brace_depth == 0 and BLOCK_SCALAR_START.search(code):
            prefix = re.match(r"^[ \t]*(?:-[ \t]+)*", raw_line)
            block_indent = len(prefix.group(0)) if prefix else 0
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

    def test_workflow_pin_check_after_an_apostrophe_or_block_scalar(self) -> None:
        pinned = "actions/checkout@" + "a" * 40
        first = f"- uses: {pinned} # v5.1.0\n"
        cases = [
            ("- {name: Check project's files, uses: actions/checkout@v5}\n", "actions/checkout@v5"),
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
