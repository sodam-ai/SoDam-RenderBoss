"""The Claude Code install folder (R-071).

Claude Code copies the marketplace "source" folder to the user's PC. It used to be the whole repository; it is now
claude/plugins/sodam-renderboss/, a folder of exact copies of the files the plugin needs. The originals stay at the
repository root. These tests keep the folder equal to its originals, small, and able to work on its own.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from tests.test_manifest import tracked_files

ROOT = Path(__file__).resolve().parents[1]
INSTALL_REL = "claude/plugins/sodam-renderboss"
INSTALL = ROOT / INSTALL_REL
REPOSITORY_URL = "https://github.com/sodam-ai/SoDam-RenderBoss/blob/main/"
NODE = shutil.which("node")
REPARSE_POINT = 0x400  # Windows: a symlink or a junction

# The whole install folder, one line per file. Each is a byte-for-byte copy of the same path at the root.
PAYLOAD = (
    ".claude-plugin/plugin.json",
    "LICENSE",
    "LICENSES/MIT-upstream.txt",
    "NOTICE",
    "THIRD_PARTY_NOTICES.en.md",
    "THIRD_PARTY_NOTICES.md",
    "agents/renderboss-reviewer.md",
    "hooks/hooks.json",
    "hooks/renderboss-hint.mjs",
    "requirements.txt",
    "scripts/av_check.py",
    "scripts/builtin_guard.py",
    "scripts/comfy_connector.py",
    "scripts/cut_compare.py",
    "scripts/plan_compare.py",
    "scripts/render_gate.py",
    "scripts/render_guard.py",
    "scripts/retouch_check.py",
    "scripts/send_copy.py",
    "scripts/thumb_make.py",
    "scripts/intent_page.py",
    "scripts/video_motion.py",
    "scripts/video_steady.py",
    "skills/renderboss/SKILL.md",
    "skills/renderboss-intent/SKILL.md",
    "skills/renderboss-motion/SKILL.md",
    "skills/renderboss-thumbnail/SKILL.md",
    "skills/renderboss-video/SKILL.md",
    "skills/renderboss/generators.md",
    "workflows/qwen-image-2512.api.json",
    "workflows/qwen-image-edit-2511.api.json",
)


def is_link(path: Path) -> bool:
    """A symlink, or on Windows also a junction (os.walk walks into a junction as if it were a plain folder)."""
    info = os.lstat(path)
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & REPARSE_POINT)


def install_problems(root: Path, tracked: set[str]) -> list[str]:
    """Everything that makes the install folder differ from the listed copies. `tracked` holds git's paths."""
    for step in ("claude", "claude/plugins", INSTALL_REL):
        if not os.path.lexists(root / step):
            return [f"missing folder: {step}"]
        if is_link(root / step):
            return [f"link or junction: {step}"]
    folder = root / INSTALL_REL
    problems, found = [], set()
    for base, folders, files in os.walk(folder):
        for name in list(folders):
            path = Path(base) / name
            if is_link(path):
                problems.append(f"link or junction: {path.relative_to(folder).as_posix()}")
                folders.remove(name)
            elif name == "__pycache__":  # Python writes it when a script is run from a checkout; git ignores it
                folders.remove(name)
                if any(is_link(item) or item.is_dir() or item.suffix != ".pyc" for item in path.iterdir()):
                    problems.append(f"extra: {path.relative_to(folder).as_posix()}")
        for name in files:
            path = Path(base) / name
            relative = path.relative_to(folder).as_posix()
            if is_link(path):
                problems.append(f"link or junction: {relative}")
            found.add(relative)
    problems += [f"missing: {name}" for name in sorted(set(PAYLOAD) - found)]
    problems += [f"extra: {name}" for name in sorted(found - set(PAYLOAD))]
    for name in sorted(found & set(PAYLOAD)):
        original = root / name
        if not original.is_file() or original.read_bytes() != (folder / name).read_bytes():
            problems.append(f"differs from the original: {name}")
        if f"{INSTALL_REL}/{name}" not in tracked:
            problems.append(f"not tracked by git: {name}")
    return problems


class InstallFolderTests(unittest.TestCase):
    def test_install_folder_is_exactly_the_listed_copies(self) -> None:
        files = tracked_files()
        if not files:
            self.skipTest("not a git checkout")
        tracked = {path.relative_to(ROOT).as_posix() for path in files}
        self.assertEqual(install_problems(ROOT, tracked), [], "copy the root file over the one in " + INSTALL_REL)

    def test_git_records_only_plain_files_in_the_install_folder(self) -> None:
        git = shutil.which("git")
        if not git or not tracked_files():
            self.skipTest("not a git checkout")
        done = subprocess.run([git, "-C", str(ROOT), "ls-files", "--stage", "--", INSTALL_REL], capture_output=True,
                              text=True, encoding="utf-8", check=True)
        lines = done.stdout.splitlines()
        self.assertEqual(len(lines), len(PAYLOAD))
        self.assertEqual({line.split()[0] for line in lines} - {"100644", "100755"}, set(), "a symlink was committed")


class CheckerTests(unittest.TestCase):
    """The check above has to see each kind of damage, so damage a throwaway copy on purpose."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "repo"
        self.folder = self.root / INSTALL_REL
        for name in PAYLOAD:
            for target in (self.root / name, self.folder / name):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(f"{name}\n".encode())
        self.tracked = {f"{INSTALL_REL}/{name}" for name in PAYLOAD}

    def problems(self) -> list[str]:
        return install_problems(self.root, self.tracked)

    def junction(self, link: Path, target: Path) -> None:
        if os.name == "nt":
            made = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True,
                                  check=False)
            self.assertEqual(made.returncode, 0, made.stderr)
            self.addCleanup(lambda: os.path.lexists(link) and os.rmdir(link))  # remove the junction, not its target
        else:
            os.symlink(target, link)

    def test_a_clean_copy_has_no_problem(self) -> None:
        self.assertEqual(self.problems(), [])

    def test_a_python_cache_is_allowed_but_nothing_else_in_it(self) -> None:
        cache = self.folder / "scripts" / "__pycache__"
        cache.mkdir()
        (cache / "render_guard.cpython-312.pyc").write_bytes(b"x")
        self.assertEqual(self.problems(), [])
        (cache / "notes.txt").write_bytes(b"x")
        self.assertEqual(self.problems(), ["extra: scripts/__pycache__"])

    def test_missing_extra_and_changed_files(self) -> None:
        (self.folder / "NOTICE").unlink()
        (self.folder / "scripts" / "extra.py").write_bytes(b"x")
        (self.folder / "requirements.txt").write_bytes(b"requirements.txt\r\n")  # line ending only
        self.assertEqual(self.problems(), ["missing: NOTICE", "extra: scripts/extra.py",
                                           "differs from the original: requirements.txt"])

    def test_a_copy_without_an_original(self) -> None:
        (self.root / "NOTICE").unlink()
        self.assertEqual(self.problems(), ["differs from the original: NOTICE"])

    def test_a_file_git_does_not_track(self) -> None:
        self.tracked.remove(f"{INSTALL_REL}/LICENSE")
        self.assertEqual(self.problems(), ["not tracked by git: LICENSE"])

    def test_a_junction_inside_the_folder(self) -> None:
        shutil.rmtree(self.folder / "hooks")
        self.junction(self.folder / "hooks", self.root / "hooks")
        self.assertIn("link or junction: hooks", self.problems())

    def test_the_folder_itself_as_a_junction(self) -> None:
        shutil.rmtree(self.folder)
        self.junction(self.folder, self.root / "hooks")
        self.assertEqual(self.problems(), [f"link or junction: {INSTALL_REL}"])

    def test_a_symlinked_file(self) -> None:
        (self.folder / "NOTICE").unlink()
        try:
            os.symlink(self.root / "NOTICE", self.folder / "NOTICE")
        except OSError:
            self.skipTest("this Windows account cannot create file symlinks")
        self.assertIn("link or junction: NOTICE", self.problems())


class ManifestTests(unittest.TestCase):
    def test_both_manifests_are_the_same_bytes(self) -> None:
        self.assertEqual((INSTALL / ".claude-plugin" / "plugin.json").read_bytes(),
                         (ROOT / ".claude-plugin" / "plugin.json").read_bytes())
        # A second marketplace file inside the install folder would be a second place to point at.
        self.assertFalse((INSTALL / ".claude-plugin" / "marketplace.json").exists())

    def test_marketplace_points_at_the_install_folder(self) -> None:
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        plugin = json.loads((INSTALL / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        # Names installed users already have: changing them would orphan their install.
        self.assertEqual(market["name"], "sodam-renderboss-marketplace")
        self.assertEqual([entry["name"] for entry in market["plugins"]], ["sodam-renderboss"])
        entry = market["plugins"][0]
        self.assertEqual(entry["source"], f"./{INSTALL_REL}")
        self.assertEqual(entry["version"], plugin["version"])
        # An installed 0.13.0 moves to the new folder only when the version number goes up.
        self.assertGreater(tuple(int(part) for part in plugin["version"].split(".")), (0, 13, 0))


class DocumentTests(unittest.TestCase):
    """The license and notice files travel with the plugin, and their links open there too."""

    LINK = re.compile(r"\]\(([^)\s]+)\)")

    def test_license_and_notice_files_keep_the_attribution(self) -> None:
        for name, phrase in (("LICENSE", "Apache License"), ("LICENSES/MIT-upstream.txt", "Copyright (c) 2026"),
                             ("NOTICE", "Copyright (c) 2026 m174460635"),
                             ("THIRD_PARTY_NOTICES.md", "LICENSES/MIT-upstream.txt"),
                             ("THIRD_PARTY_NOTICES.en.md", "LICENSES/MIT-upstream.txt")):
            with self.subTest(file=name):
                self.assertIn(phrase, (INSTALL / name).read_text(encoding="utf-8"))

    def test_every_relative_link_opens_inside_the_install_folder(self) -> None:
        documents = sorted(INSTALL.rglob("*.md"))
        self.assertTrue(documents)
        for document in documents:
            for link in self.LINK.findall(document.read_text(encoding="utf-8")):
                if re.match(r"[a-z]+:|#", link):
                    continue
                target = (document.parent / link.split("#")[0]).resolve()
                with self.subTest(file=document.relative_to(INSTALL).as_posix(), link=link):
                    self.assertTrue(target.is_relative_to(INSTALL.resolve()) and target.is_file())

    def test_links_to_this_repository_name_files_that_exist(self) -> None:
        for name in ("THIRD_PARTY_NOTICES.md", "THIRD_PARTY_NOTICES.en.md"):
            links = [link for link in self.LINK.findall((INSTALL / name).read_text(encoding="utf-8"))
                     if link.startswith(REPOSITORY_URL)]
            with self.subTest(file=name):
                self.assertEqual(len(links), 3, "the README, the test workflow and the logo")
            for link in links:
                with self.subTest(file=name, link=link):
                    self.assertTrue((ROOT / link.removeprefix(REPOSITORY_URL).split("#")[0]).is_file())


class StandAloneTests(unittest.TestCase):
    """Use a copy of the install folder outside the repository, the way an installed plugin is used."""

    @classmethod
    def setUpClass(cls) -> None:
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.base = Path(os.path.realpath(temporary.name))
        cls.plugin = cls.base / "installed plugin"
        if INSTALL.is_dir():
            shutil.copytree(INSTALL, cls.plugin, ignore=shutil.ignore_patterns("__pycache__"))

    def setUp(self) -> None:
        self.assertTrue(self.plugin.is_dir(), f"no install folder: {INSTALL_REL}")

    def python(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        environment = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
        environment["PYTHONUTF8"] = "1"
        return subprocess.run([sys.executable, "-B", *arguments], cwd=self.base, env=environment, capture_output=True,
                              text=True, encoding="utf-8", check=False)

    def test_every_script_starts(self) -> None:
        scripts = [name for name in PAYLOAD if name.startswith("scripts/")]
        self.assertEqual(len(scripts), 13)  # RB-INTENT added intent_page.py (before: thumb_make.py)
        for name in scripts:
            with self.subTest(script=name):
                done = self.python(str(self.plugin / name), "--help")
                self.assertEqual(done.returncode, 0, done.stderr)

    def test_the_guard_finds_the_skill(self) -> None:
        done = self.python(str(self.plugin / "scripts" / "render_guard.py"), "--init", "--no-install")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(json.loads(done.stdout)["skill_file_exists"])

    def test_the_skill_finds_its_scripts_and_recipes(self) -> None:
        skill = self.plugin / "skills" / "renderboss"
        self.assertIn("`../../scripts`", (skill / "SKILL.md").read_text(encoding="utf-8"))
        self.assertTrue((skill / ".." / ".." / "scripts" / "render_guard.py").is_file())
        self.assertTrue((skill / "generators.md").is_file())

    def test_the_comfyui_templates_load_from_the_folder(self) -> None:
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import comfy_connector as c; "
                "print(c.WORKFLOWS); print(len(c.load_template('qwen-image-2512')), "
                "len(c.load_template('qwen-image-edit-2511')))")
        done = self.python("-c", code, str(self.plugin / "scripts"))
        self.assertEqual(done.returncode, 0, done.stderr)
        folder, counts = done.stdout.splitlines()
        self.assertEqual(Path(folder), self.plugin / "workflows")
        self.assertNotIn("0", counts.split())

    def test_without_docs_the_skill_has_another_way_to_save_a_picture(self) -> None:
        self.assertFalse((self.plugin / "docs").exists())
        body = (self.plugin / "skills" / "renderboss" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn('이 설치본에 없으면 `plan_compare.py --help` 의 "To keep a picture"', body)
        done = self.python(str(self.plugin / "scripts" / "plan_compare.py"), "--help")
        self.assertIn("To keep a picture", done.stdout)

    @unittest.skipUnless(NODE, "node is required for hook tests")
    def test_the_hook_points_at_the_scripts_beside_it(self) -> None:
        hooks = json.loads((self.plugin / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        command = hooks["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"]
        script = re.fullmatch(r'node "\$\{CLAUDE_PLUGIN_ROOT\}/([^"]+)"', command).group(1)
        event = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "건물 외관 이미지를 만들어줘",
                            "cwd": str(self.base)})
        done = subprocess.run([NODE, str(self.plugin / script)], input=event.encode("utf-8"), cwd=self.base,
                              capture_output=True, timeout=30, check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        hint = json.loads(done.stdout.decode("utf-8"))["hookSpecificOutput"]["additionalContext"]
        self.assertIn(str(self.plugin / "scripts") + os.sep + "render_guard.py", hint)


class WorkflowCoverageTests(unittest.TestCase):
    def test_ci_checks_the_root_and_the_install_folder(self) -> None:
        workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8"))
        runs = {step.get("name", ""): step.get("run", "") for step in workflow["jobs"]["test"]["steps"]}
        missing_pillow = runs["Fresh-user check without Pillow (all three editions)"]
        for script in ("scripts/render_guard.py", f"{INSTALL_REL}/scripts/render_guard.py"):
            with self.subTest(script=script):
                self.assertRegex(missing_pillow, rf"(?m)^\s*{re.escape(script)}\b")
        self.assertIn(INSTALL_REL, runs["Claude Code install folder, used on its own"])
        self.assertRegex(runs["Lint (repository root, claude/ and agy/)"], r"ruff check .*\bclaude\b")


if __name__ == "__main__":
    unittest.main()
