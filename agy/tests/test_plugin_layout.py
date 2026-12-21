"""Antigravity 플러그인 배치(plugin.json, hooks.json, SKILL.md, 공용 파일) 검증 시험."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

AGY_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = AGY_ROOT.parent
PLUGIN_ROOT = AGY_ROOT / "plugins" / "sodam-renderboss"


CLAUDE_MANIFEST = REPO_ROOT / ".claude-plugin" / "plugin.json"
CODEX_MANIFEST = REPO_ROOT / "codex" / "plugins" / "architectural-render-guard" / ".codex-plugin" / "plugin.json"
README_FILES = ("README.md", "README.en.md")
CURRENT_LABELS = ("현재 Release", "Current Release")
PREVIOUS_LABELS = ("이전 Release", "Previous Release")
# 제목의 모든 칸. 칸을 늘리면 FIELDS 와 TITLE, expected_fields 만 고치면 되고, 회귀 시험은 FIELDS 를 돌며 자동으로 따라갑니다.
FIELDS = ("tag", "claude", "codex", "agy")
TITLE = re.compile(
    r"^(?P<tag>v\d+\.\d+\.\d+) — [^\n()]+ "
    r"\(Claude (?P<claude>\d+\.\d+\.\d+) · Codex (?P<codex>\d+\.\d+\.\d+) · Antigravity (?P<agy>\d+\.\d+\.\d+)\)$"
)


def expected_fields() -> dict[str, str]:
    """'현재 Release' 제목이 가져야 할 칸별 기대값. 태그는 Claude 매니페스트 버전, Codex 의 '+codex.날짜' 빌드 표시는 뗍니다."""
    def read(path: Path) -> str:
        return json.loads(path.read_text(encoding="utf-8"))["version"]
    claude = read(CLAUDE_MANIFEST)
    return {
        "tag": f"v{claude}",
        "claude": claude,
        "codex": read(CODEX_MANIFEST).split("+", 1)[0],
        "agy": read(PLUGIN_ROOT / "plugin.json"),
    }


def row_title(text: str, labels: tuple[str, ...]) -> str | None:
    """표에서 labels 중 하나로 시작하는 행의 제목(코드 서식 안의 글)을 돌려줍니다. 없거나 둘 이상이면 None."""
    found: list[str] = []
    for label in labels:
        found += re.findall(r"^\|\s*" + re.escape(label) + r"\s*\|\s*`([^`\n]+)`", text, re.MULTILINE)
        found += re.findall(r"<td>" + re.escape(label) + r"</td>\s*<td><code>([^<]+)</code>", text)
    return found[0] if len(found) == 1 else None


def current_row_title(text: str) -> str | None:
    return row_title(text, CURRENT_LABELS)


def current_row_problem(text: str, expected: dict[str, str]) -> str | None:
    title = current_row_title(text)
    if title is None:
        return "'현재 Release' 행이 없거나 둘 이상입니다"
    match = TITLE.match(title)
    if match is None:
        return f"'현재 Release' 제목 형식이 다릅니다: {title}"
    wrong = [f"{field}: {match.group(field)} != {expected[field]}" for field in FIELDS if match.group(field) != expected[field]]
    return "; ".join(wrong) if wrong else None


def with_field_changed(text: str, field: str) -> str:
    """'현재 Release' 제목에서 field 칸 하나만 다른 값으로 바꾼 사본(다른 곳은 그대로)."""
    title = current_row_title(text)
    match = TITLE.match(title) if title else None
    if match is None:
        return text
    start, end = match.span(field)
    changed = title[:start] + ("v0.0.1" if field == "tag" else "0.0.1") + title[end:]
    return text.replace(title, changed, 1)


def swap_current_and_previous(text: str) -> str:
    """'현재 Release' 행과 '이전 Release' 행의 제목만 서로 바꾼 사본."""
    now, before = row_title(text, CURRENT_LABELS), row_title(text, PREVIOUS_LABELS)
    if now is None or before is None:
        return text
    return text.replace(now, "\0", 1).replace(before, now, 1).replace("\0", before, 1)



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


    def test_agy_readme_files_exist_and_show_current_release(self) -> None:
        expected = expected_fields()
        manifest = json.loads((PLUGIN_ROOT / "plugin.json").read_text(encoding="utf-8"))
        for name in README_FILES:
            path = AGY_ROOT / name
            with self.subTest(file=name):
                self.assertTrue(path.is_file(), f"AGY 문서가 없습니다: {name}")
                text = path.read_text(encoding="utf-8")
                self.assertIn(manifest["version"], text)
                self.assertIsNone(current_row_problem(text, expected))
                # 규칙 16: 병합 뒤 발행하는 Release 는 "현재 Release" 로 적고, 예정·후보 표기는 남기지 않습니다.
                for stale in ("예정판", "발행 예정", "후보 Release", "Planned release", "to be published", "Planned Release"):
                    self.assertNotIn(stale, text)

    def test_agy_has_no_html_readme_documents(self) -> None:
        self.assertEqual(sorted(p.name for p in AGY_ROOT.glob("README*.html")), [])

    def test_current_release_row_check_catches_every_field_and_the_old_cases(self) -> None:
        # 회귀 시험: 메모리상 복사본을 망가뜨려 위 검사가 잡는지 봅니다(실제 파일은 그대로).
        # 칸마다 그 칸 하나만 바꾸므로, 칸이 늘어도 FIELDS 에 넣기만 하면 시험이 따라갑니다.
        expected = expected_fields()
        self.assertEqual(set(expected), set(FIELDS))
        for name in README_FILES:
            text = (AGY_ROOT / name).read_text(encoding="utf-8")
            self.assertIsNone(current_row_problem(text, expected), name)
            row_title_text = current_row_title(text)
            self.assertIsNotNone(row_title_text, name)
            mutants = {f"칸 {field} 만 변경": with_field_changed(text, field) for field in FIELDS}
            mutants.update({
                "행 맞바꿈": swap_current_and_previous(text),
                "옛 제목으로 교체": text.replace(row_title_text, "v0.0.9 — 옛 제목 (Claude 0.0.9 · Codex 0.0.9 · Antigravity 0.0.9)", 1),
                "현재 Release 행 삭제": text.replace("현재 Release", "그 밖의").replace("Current Release", "Other"),
            })
            for label, mutant in mutants.items():
                with self.subTest(file=name, mutation=label):
                    self.assertNotEqual(mutant, text, "변이가 적용되지 않았습니다")
                    self.assertIsNotNone(current_row_problem(mutant, expected), f"{label} 을 잡지 못했습니다")


if __name__ == "__main__":
    unittest.main()
