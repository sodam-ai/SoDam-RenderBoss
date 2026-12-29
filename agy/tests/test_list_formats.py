"""AGY 판 `render_guard.py --list-formats` 가 Antigravity 가 실제로 만들 수 있는 7개 비율만 보여 주는지 확인합니다."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

_ISOLATE = Path(__file__).resolve().parents[2] / "tests" / "edition_isolation.py"
exec(compile(_ISOLATE.read_bytes(), str(_ISOLATE), "exec"))  # noqa: S102 (our own file)

SCRIPT = Path(__file__).resolve().parents[1] / "plugins" / "sodam-renderboss" / "scripts" / "render_guard.py"
SUPPORTED = ["1:1", "2:3", "3:2", "3:4", "4:3", "9:16", "16:9"]
UNSUPPORTED_NEAREST = {"21:9": "16:9", "4:5": "3:4", "5:4": "4:3"}


class ListFormatsTests(unittest.TestCase):
    def _run_list_formats(self) -> dict:
        completed = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(SCRIPT), "--list-formats"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_list_formats_shows_only_the_seven_supported_ratios(self) -> None:
        result = self._run_list_formats()
        self.assertEqual(result["aspect_ratios"], SUPPORTED)

    def test_list_formats_names_nearest_supported_ratio_for_unsupported_ones(self) -> None:
        result = self._run_list_formats()
        self.assertEqual(result["unsupported_aspect_ratios_nearest_supported"], UNSUPPORTED_NEAREST)

    def test_reference_dimensions_do_not_list_unsupported_ratios(self) -> None:
        result = self._run_list_formats()
        for level, sizes in result["original_gpt_reference_dimensions"].items():
            with self.subTest(level=level):
                self.assertEqual(sorted(sizes), sorted(SUPPORTED))


if __name__ == "__main__":
    unittest.main()
