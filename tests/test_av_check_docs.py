"""The unseen-reason codes of scripts/av_check.py agree with its contract document (docs/av_check-contract*.md).

Root edition only: the document is not shipped with the Codex or Antigravity editions.
"""

from __future__ import annotations

import re
import struct
import tempfile
import unittest
from pathlib import Path

from tests.test_av_check import CANON_REASONS, make_wav, mod, run

ROOT = Path(__file__).resolve().parents[1]
DOCS = {
    "ko": (ROOT / "docs" / "av_check-contract.md", "예약"),
    "en": (ROOT / "docs" / "av_check-contract.en.md", "Reserved"),
}
CODE = re.compile(r"`([a-z]+(?:_[a-z]+)+)`")


def unseen_section(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    match = re.search(r"^## `unseen_report`.*?(?=^## )", text, re.DOTALL | re.MULTILINE)
    assert match, f"{path.name}: no unseen_report section"
    return match.group(0)


class UnseenCodesMatchTheDocument(unittest.TestCase):

    def printed_reasons(self) -> set[str]:
        """Every reason the program prints in the cases it can reach: sound measured, sound unreadable, script not countable."""
        found: set[str] = set()
        with tempfile.TemporaryDirectory(prefix="avcheck-docs-") as tmp:
            folder = Path(tmp)
            good = folder / "good.wav"
            make_wav(good, [(10, 0), (100, 0.5), (20, 0), (100, 0.5), (10, 0)])
            junk = folder / "float.wav"  # a format the program does not read: the script is counted, the sound is not
            body = struct.pack("<f", 0.5) * 8000
            fmt = struct.pack("<HHIIHH", 3, 1, 8000, 32000, 4, 32)
            junk.write_bytes(b"RIFF" + struct.pack("<I", 4 + 8 + len(fmt) + 8 + len(body)) + b"WAVE" + b"fmt " +
                             struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", len(body)) + body)
            words = folder / "words.txt"
            words.write_text("가" * 100, encoding="utf-8")
            digits = folder / "digits.txt"
            digits.write_text("12345 67890", encoding="utf-8")
            for audio, script in ((good, words), (junk, words), (good, digits)):
                code, answer, _ = run(audio, script)
                self.assertEqual(code, 0)
                found |= {item["reason"] for item in answer["unseen_report"]["unseen_items"]}
        return found

    def test_the_program_list_is_a_closed_subset_of_the_13(self) -> None:
        self.assertEqual(len(mod.REASONS), len(set(mod.REASONS)))
        self.assertTrue(set(mod.REASONS) <= CANON_REASONS)

    def test_what_is_printed_is_in_the_list(self) -> None:
        printed = self.printed_reasons()
        self.assertEqual(printed, {"measured_only", "audio_not_heard", "unknown_value"})
        self.assertTrue(printed <= set(mod.REASONS))

    def test_the_document_explains_printed_codes_and_marks_the_rest_reserved(self) -> None:
        printed = self.printed_reasons()
        reserved = set(mod.REASONS) - printed
        self.assertTrue(reserved)
        for name, (path, marker) in DOCS.items():
            with self.subTest(doc=name):
                section = unseen_section(path)
                reserved_lines = [line for line in section.splitlines() if marker in line and "PR-A" in line]
                self.assertEqual(len(reserved_lines), 1)
                in_reserved = set(CODE.findall(reserved_lines[0]))
                rest = section.replace(reserved_lines[0], "")
                in_rest = set(CODE.findall(rest))
                self.assertEqual(in_reserved, reserved)  # the reserved line lists exactly the codes not printed
                self.assertTrue(printed <= in_rest)  # printed codes are explained elsewhere in the section
                self.assertFalse(in_rest & reserved)  # and a reserved code is never described as printed
                known = {word for word in in_reserved | in_rest if word in CANON_REASONS}
                self.assertTrue(known <= set(mod.REASONS))  # no reason outside the program list is named


if __name__ == "__main__":
    unittest.main()
