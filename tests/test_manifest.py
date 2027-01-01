"""Claude Code plugin/marketplace manifest tests (replace the two Codex-marketplace tests dropped in the port)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_JSON = ROOT / ".claude-plugin" / "plugin.json"
MARKET_JSON = ROOT / ".claude-plugin" / "marketplace.json"
SEMVER = re.compile(r"\d+\.\d+\.\d+")
TEXT_SUFFIXES = {".py", ".md", ".json", ".mjs", ".txt", ".html", ".toml", ".yml", ".yaml", ".gitattributes"}
PER_INSTALL_LIMIT = 768 * 1024  # 786,432 bytes: what one user downloads for one edition
REPOSITORY_LIMIT = 13 * 512 * 1024  # 6,815,744 bytes (6.5 MiB): every tracked file together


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


def install_folders() -> dict[str, Path]:
    """The folder each edition installs, read from the file that tells the host where to look."""
    claude = load(MARKET_JSON)["plugins"][0]["source"]
    codex = load(ROOT / ".agents" / "plugins" / "marketplace.json")["plugins"][0]["source"]["path"]
    return {"Claude Code": ROOT / claude, "Codex": ROOT / codex,
            "Antigravity": ROOT / "agy" / "plugins" / "sodam-renderboss"}


def over_budget(installs: dict[str, int], repository: int) -> list[str]:
    """Sizes that are not strictly below their limit."""
    problems = [f"{name} installs {size:,} bytes (limit {PER_INSTALL_LIMIT:,})"
                for name, size in installs.items() if size >= PER_INSTALL_LIMIT]
    if repository >= REPOSITORY_LIMIT:
        problems.append(f"the repository holds {repository:,} bytes (limit {REPOSITORY_LIMIT:,})")
    return problems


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
        self.assertEqual(entry["source"], "./claude/plugins/sodam-renderboss")
        self.assertEqual(entry["version"], plugin["version"])
        self.assertEqual(entry["license"], plugin["license"])

    def test_every_component_the_plugin_relies_on_exists(self) -> None:
        for relative in ("hooks/hooks.json", "hooks/renderboss-hint.mjs", "skills/renderboss/SKILL.md",
                         "agents/renderboss-reviewer.md", "scripts/render_guard.py", "scripts/builtin_guard.py",
                         "scripts/retouch_check.py", "scripts/render_gate.py", "scripts/av_check.py", "scripts/plan_compare.py",
                         "scripts/cut_compare.py", "scripts/video_steady.py",
                         "skills/renderboss-video/SKILL.md",
                         "scripts/send_copy.py", "scripts/comfy_connector.py", "workflows/qwen-image-edit-2511.api.json",
                         "workflows/qwen-image-2512.api.json", "LICENSE", "NOTICE", "requirements.txt"):
            with self.subTest(path=relative):
                self.assertTrue((ROOT / relative).is_file())

    def test_hooks_json_is_the_only_hook_registration(self) -> None:
        self.assertEqual(sorted(load(ROOT / "hooks" / "hooks.json")["hooks"]), ["UserPromptSubmit"])


class WorkflowTests(unittest.TestCase):
    """A version tag of an action can be moved to other code later; a full commit id cannot."""

    def fields(self, node: yaml.Node | None) -> dict[str, yaml.Node]:
        self.assertIsInstance(node, yaml.MappingNode, "not pinned: expected a mapping")
        result = {}
        for key, value in node.value:
            self.assertIsInstance(key, yaml.ScalarNode, "not pinned: complex key")
            self.assertNotIn(key.value, result, "not pinned: duplicate key")
            self.assertNotEqual(key.value, "<<", "not pinned: merge key")
            result[key.value] = value
        return result

    def check_pins(self, text: str) -> None:
        # Composition preserves mapping style, duplicate keys and the source lines of scalar values.
        try:
            root = yaml.compose(text, Loader=yaml.SafeLoader)
            tokens = yaml.scan(text, Loader=yaml.SafeLoader)
            for token in tokens:
                if isinstance(token, yaml.tokens.KeyToken):
                    self.assertEqual(token.start_mark.index, token.end_mark.index, "not pinned: explicit key")
                    key = next(tokens)
                    if isinstance(key, yaml.tokens.AnchorToken):
                        key = next(tokens)
                    self.assertIsInstance(key, yaml.tokens.ScalarToken, "not pinned: expected a plain key")
                    self.assertTrue(key.plain, "not pinned: quoted key")
                    self.assertNotIn("?", key.value, "not pinned: complex key")
        except yaml.YAMLError as exc:
            self.fail(f"not pinned: invalid YAML ({type(exc).__name__})")

        reference = r"[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+@[0-9a-f]{40}"
        actual = {}
        scripts = set()
        step_count = 0

        def record_reference(value: yaml.Node) -> None:
            self.assertIsInstance(value, yaml.ScalarNode, "not pinned: expected a reference")
            self.assertIsNotNone(re.fullmatch(reference, value.value), "not pinned to a full SHA")
            actual[value.start_mark.line] = value.value

        jobs = self.fields(root).get("jobs")
        for job in self.fields(jobs).values():
            job_fields = self.fields(job)
            if "uses" in job_fields:
                record_reference(job_fields["uses"])
            steps = job_fields.get("steps")
            if steps is None:
                continue
            self.assertIsInstance(steps, yaml.SequenceNode, "not pinned: expected a step list")
            for step in steps.value:
                fields = self.fields(step)
                self.assertFalse(step.flow_style, "not pinned: flow-style step")
                if "run" in fields:
                    run = fields["run"]
                    self.assertIsInstance(run, yaml.ScalarNode, "not pinned: expected a command")
                    scripts.update(range(run.start_mark.line, run.end_mark.line + bool(run.end_mark.column)))
                if "uses" in fields:
                    record_reference(fields["uses"])
                    step_count += 1
        self.assertGreater(step_count, 0, "no action found in workflow steps")

        # Only the source line carries the required version comment.
        pinned = re.compile(rf" *(?:- +)?uses: ({reference}) # v[0-9]+\.[0-9]+\.[0-9]+ *")
        found = {}
        for number, line in enumerate(text.split("\n")):
            if re.search(r"\buses\b|\\[xuU][0-9a-f]", line, re.IGNORECASE):
                match = pinned.fullmatch(line)
                self.assertIsNotNone(match, f"line {number + 1}: not pinned with a version comment")
                if number not in scripts:
                    found[number] = match[1]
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
        with self.assertRaisesRegex(AssertionError, "YAML jobs and steps differ"):
            self.check_pins(f"jobs:\n  build:\n    env:\n      {pin}\n    steps:\n      - {pin}\n")

    def test_rejects_flow_steps_even_after_a_valid_action(self) -> None:
        first = f"jobs:\n  build:\n    steps:\n      - uses: actions/checkout@{'a' * 40} # v5.1.0\n"
        for extra in (
            '      - {name: "Hello\n        run: world",\n          ? "us\\\n            es" : actions/setup-node@v5}',
            "      - {name: Setup, run: echo ok}",
            "      - &setup {run: echo ok}",
        ):
            with self.subTest(extra=extra), self.assertRaisesRegex(AssertionError, "not pinned"):
                self.check_pins(first + extra)

    def test_requires_a_real_action_step(self) -> None:
        pin = f"uses: actions/checkout@{'a' * 40} # v5.1.0"
        for body in (
            f'    steps:\n      - {{run: "echo\n          {pin}\n          done"}}',
            f"    env:\n      {pin}\n    steps:\n      - run: echo ok",
            f"    steps:\n      - name: |\n          {pin}\n        run: echo ok",
            f"    {pin}",
        ):
            with self.subTest(body=body), self.assertRaises(AssertionError):
                self.check_pins("jobs:\n  build:\n" + body)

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

    def test_no_html_readme_documents_come_back(self) -> None:
        """The README is Markdown only: no README*.html page and no folder of templates that built one."""
        found = [p.relative_to(ROOT).as_posix() for p in ROOT.rglob("README*.html") if ".git" not in p.relative_to(ROOT).parts]
        self.assertEqual(found, [])
        self.assertFalse((ROOT / "docs" / "readme-html").exists())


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
        # Size budget, not a safety check. 2026-12-18 R-056: raised from 2 MiB to 2.5 MiB because retouch_check.py
        # (33 KB) must exist once per edition (4 copies) plus its test (38 KB, 3 copies): +254 KB on 2,075,125 bytes.
        # 2026-12-19 R-057: raised from 2.5 MiB to 3 MiB because render_gate.py (about 47 KB) must exist once per
        # edition (4 copies) plus its test (about 49 KB, 3 copies): +375 KB on 2,462,000 bytes (measured 2,837,856).
        # 2026-12-19 R-060: raised from 3 MiB to 3.5 MiB because the render_gate contract test (about 55 KB) exists
        # in 3 editions and the contract documents (ko/en, about 44 KB) were added: measured 3,256,794 bytes.
        # 2026-12-20 UNSEEN-R PR1: raised from 3.5 MiB to 4 MiB because render_gate.py (4 copies) and its unseen test
        # (3 copies) grew: measured 3,700,868 bytes. A size budget, not a safety check.
        # 2026-12-21 RECOG-R1 PR1: raised from 4 MiB to 4.25 MiB (4,456,448 bytes) because plan_compare.py (about 35 KB)
        # must exist once per edition (4 copies) plus its test (about 46 KB, 3 copies): measured 4,375,948 bytes with
        # both. A size budget, not a safety check.
        # 2026-12-21 RECOG-R1 PR1 rework: raised from 4.25 MiB to 4.5 MiB (4,718,592 bytes) because the plan_compare
        # contract documents (ko/en), the three README editions, and the reworked plan_compare.py and its tests were
        # added on the same branch: measured about 4,470,000 bytes (sum of tracked file sizes in the working tree).
        # A size budget, not a safety check.
        # 2026-12-24 R-071: two budgets replace the single one. What a user downloads is one install folder per
        # edition, and each must stay below 768 KiB. The repository total is a second, looser cap (6 MiB): the Claude
        # Code install folder is a second copy of the root files it needs (about 451 KB), so the tracked total went
        # from 4,717,620 to about 5.19 million bytes. Size budgets, not safety checks.
        # 2027-01-01 THUMB-MAKE: the repository total was raised from 6 MiB to 6.5 MiB (6,815,744 bytes). main held
        # 6,256,785 bytes; thumb_make.py (about 40 KB, 5 copies), its test (31 KB) and its skills add about 261 KB:
        # measured 6,523,201 bytes before the documents. The limit of one install folder (768 KiB) is unchanged.
        sizes = {}
        for name, folder in install_folders().items():
            sizes[name] = sum(path.stat().st_size for path in self.files
                              if path.is_file() and path.is_relative_to(folder))
            with self.subTest(edition=name):
                self.assertGreater(sizes[name], 0, f"nothing tracked in {folder}")
        total = sum(path.stat().st_size for path in self.files if path.is_file())
        self.assertEqual(over_budget(sizes, total), [])

    def test_size_budgets_refuse_the_limit_itself(self) -> None:
        self.assertEqual((PER_INSTALL_LIMIT, REPOSITORY_LIMIT), (786432, 6815744))
        self.assertEqual(over_budget({"one": PER_INSTALL_LIMIT - 1}, REPOSITORY_LIMIT - 1), [])
        for name, installs, repository in (("install", {"one": PER_INSTALL_LIMIT}, 0),
                                           ("repository", {"one": 1}, REPOSITORY_LIMIT)):
            with self.subTest(at_limit=name):
                self.assertEqual(len(over_budget(installs, repository)), 1)


if __name__ == "__main__":
    unittest.main()
