"""Antigravity 플러그인 배치(plugin.json, hooks.json, SKILL.md, 공용 파일) 검증 시험."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

AGY_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = AGY_ROOT.parent
PLUGIN_ROOT = AGY_ROOT / "plugins" / "sodam-renderboss"


class PluginLayoutTests(unittest.TestCase):
    def test_plugin_json_name_and_version(self) -> None:
        data = json.loads((PLUGIN_ROOT / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(data["name"], "sodam-renderboss")
        self.assertRegex(data["version"], r"^\d+\.\d+\.\d+$")
        self.assertEqual(data["license"], "Apache-2.0")
        self.assertEqual(data["logo"], "assets/logo.svg")

    def test_plugin_logo_file_exists_and_is_svg(self) -> None:
        data = json.loads((PLUGIN_ROOT / "plugin.json").read_text(encoding="utf-8"))
        logo_path = PLUGIN_ROOT / data["logo"]
        self.assertTrue(logo_path.is_file(), f"로고 파일이 없습니다: {logo_path}")
        svg = logo_path.read_text(encoding="utf-8")
        self.assertIn("<svg ", svg)
        self.assertIn("</svg>", svg)

    def test_hooks_json_exact_schema(self) -> None:
        data = json.loads((PLUGIN_ROOT / "hooks.json").read_text(encoding="utf-8"))
        expected = {
            "sodam-renderboss": {
                "PreInvocation": [
                    {
                        "type": "command",
                        "command": "node ./hooks/renderboss-hint-agy.mjs",
                        "timeout": 10,
                    }
                ]
            }
        }
        self.assertEqual(data, expected)

    def test_skill_points_to_the_real_step_numbers(self) -> None:
        text = (PLUGIN_ROOT / "skills" / "renderboss" / "SKILL.md").read_text(encoding="utf-8")
        steps = {m.group(2).strip(): m.group(1) for m in re.finditer(r"^(\d+)\. \*\*(.+?)\*\*", text, flags=re.MULTILINE)}
        pad, restore = steps["비율 맞추기"], steps["원래 크기로 복원 (편집일 때)"]
        self.assertEqual((pad, restore), ("2", "5"))
        self.assertIn(f"{pad}단계에서 패딩이 붙는 원본", text)
        self.assertIn(f"{restore}단계 복원을 거쳤다면", text)
        for number in re.findall(r"(\d+)단계", text):
            self.assertIn(number, steps.values(), f"SKILL.md mentions a step {number} that does not exist")

    def test_skill_frontmatter_name_is_renderboss(self) -> None:
        text = (PLUGIN_ROOT / "skills" / "renderboss" / "SKILL.md").read_text(encoding="utf-8")
        match = re.match(r"\A---\n(.*?)\n---\n", text, flags=re.DOTALL)
        self.assertIsNotNone(match, "SKILL.md에 YAML frontmatter가 필요합니다.")
        frontmatter = match.group(1)
        self.assertRegex(frontmatter, r"(?m)^name:\s*renderboss\s*$")
        self.assertRegex(frontmatter, r"(?m)^description:\s*\".+\"\s*$")

    def test_no_readme_files_inside_plugin_folder(self) -> None:
        readmes = [
            p.relative_to(PLUGIN_ROOT).as_posix()
            for p in PLUGIN_ROOT.rglob("*")
            if p.is_file() and p.name.lower().startswith("readme")
        ]
        self.assertEqual(readmes, [], f"플러그인 폴더 안에 README가 있으면 안 됩니다: {readmes}")

    def test_shared_files_match_repository_originals(self) -> None:
        # scripts/builtin_guard.py(G13)와 scripts/render_guard.py(R-043 --list-formats 7개 표시)는 AGY 전용 7개 비율 제한으로
        # 의도적 차이가 있어 루트 test_edition_drift.py PINNED 로 관리합니다.
        pairs = (
            ("hooks/renderboss-hint-core.mjs", "codex/hooks/renderboss-hint-core.mjs"),
            ("requirements.txt", "requirements.txt"),
            ("LICENSE", "LICENSE"),
            ("LICENSES/MIT-upstream.txt", "LICENSES/MIT-upstream.txt"),
        )
        for plugin_rel, repo_rel in pairs:
            with self.subTest(file=plugin_rel):
                got = (PLUGIN_ROOT / plugin_rel).read_bytes().replace(b"\r\n", b"\n")
                want = (REPO_ROOT / repo_rel).read_bytes().replace(b"\r\n", b"\n")
                self.assertEqual(got, want, f"{plugin_rel} 이(가) {repo_rel} 과 일치하지 않습니다.")

    def test_all_agy_text_files_use_lf_and_no_bom(self) -> None:
        for path in sorted(AGY_ROOT.rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts or path.suffix == ".pyc":
                continue
            raw = path.read_bytes()
            with self.subTest(file=path.relative_to(AGY_ROOT).as_posix()):
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "UTF-8 BOM은 허용되지 않습니다.")
                self.assertNotIn(b"\r\n", raw, "CRLF 대신 LF 줄바꿈을 사용해야 합니다.")


    def test_agy_readme_html_files_exist_and_show_current_release(self) -> None:
        manifest = json.loads((PLUGIN_ROOT / "plugin.json").read_text(encoding="utf-8"))
        # 현재 버전은 plugin.json 에서 읽습니다. 버전을 올려도 이 시험을 고칠 필요가 없습니다.
        title_pattern = re.compile(
            r"v\d+\.\d+\.\d+ — [^\n()]+ \(Claude \d+\.\d+\.\d+ · Codex \d+\.\d+\.\d+ · Antigravity "
            + re.escape(manifest["version"]) + r"\)"
        )
        for name in ("README.md", "README.en.md", "README.html", "README.en.html"):
            path = AGY_ROOT / name
            with self.subTest(file=name):
                self.assertTrue(path.is_file(), f"AGY 문서가 없습니다: {name}")
                text = path.read_text(encoding="utf-8")
                self.assertIn(manifest["version"], text)
                self.assertRegex(text, title_pattern)
                # 규칙 16: 병합 뒤 발행하는 Release 는 "현재 Release" 로 적고, 예정·후보 표기는 남기지 않습니다.
                for stale in ("예정판", "발행 예정", "후보 Release", "Planned release", "to be published", "Planned Release"):
                    self.assertNotIn(stale, text)

if __name__ == "__main__":
    unittest.main()
