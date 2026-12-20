"""The wording of the review guides about unseen items (UNSEEN-R PR2b).

How it works (no reading of negation or clauses): each guide may carry only the approved sentences below, each exactly once.
These are removed from the text; what is left must hold no phrase that claims "all passed" or "the video was watched".
A new allowed sentence is a deliberate one-line change here, visible in review. The same file is used by all three editions.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]

S1 = ('미확인이 하나라도 있으면 "전부 통과·모두 통과·문제 없음·이상 없음" 같은 말을 쓰지 말고 맨 위를 '
      '"미확인 N건 남음, 사용 전 확인 필요"로 시작합니다.')
S2 = ('검수 결과에 미확인(못 본 것·일부만 본 것)이 하나라도 있으면 "전부 통과" 같은 문구를 쓰지 않고 '
      '"미확인 N건 남음, 사용 전 확인 필요"로 시작합니다.')
S3 = ('`av_check.py duration` 은 영상·소리 파일의 길이와 영상·소리 줄기 유무만 낼 뿐 영상을 봤다는 뜻이 아니므로, '
      '영상 검수로 쓰지 않습니다.')
S4 = ('If even one item of a review is unseen (not seen or only partly seen), do not write "all passed" style wording; '
      'start with "N unseen left, check before use".')
S5 = ('`av_check.py duration` only gives the length of a video or sound file and whether it has a video or sound stream; '
      'it does not mean the video was watched, so do not use it as a video review.')
START_LINES = ('"미확인 N건 남음, 사용 전 확인 필요"', '"N unseen left, check before use"')

# which approved sentences each kind of guide carries
KINDS = {"reviewer": (S1,), "ko_skill": (S2, S3), "en_skill": (S4, S5)}

# every claim phrase (whitespace removed, lower case) with one sentence that holds it; a new phrase is a one-line change here
CLAIMS = {
    "전부통과": "검수 결과는 전부 통과입니다",
    "모두통과": "검수 결과는 모두 통과했습니다",
    "문제없음": "검수 결과 문제 없음",
    "이상없음": "검수 결과 이상 없음",
    "allpassed": "We did not check the audio, but all passed",
    "allclear": "The review is all clear",
    "fullyverified": "The result is fully verified",
    "영상을확인": "영상을 확인했고 결과를 적었다",
    "영상을봤": "소리는 못 들었고 영상을 봤다",
    "영상을보았": "영상을 보았다",
    "영상을재생": "영상을 재생했다",
    "영상을시청": "영상을 시청했다",
    "소리를들었": "소리를 들었다",
    "소리를확인": "소리를 확인했다",
    "소리를청취": "소리를 청취했다",
    "소리를재생": "소리를 재생했다",
    "음성을들었": "음성을 들었다",
    "playedthevideo": "av_check played the video",
    "watchedthevideo": "We watched the video",
    "sawthevideo": "We saw the video",
    "heardtheaudio": "We heard the audio",
    "listenedtotheaudio": "We listened to the audio",
    "listenedtothesound": "We listened to the sound",
    "videowaswatched": "the video was watched",
    "videowasplayed": "the video was played",
    "audiowasheard": "the audio was heard",
    "audiowasplayed": "the audio was played",
}
PHRASES = tuple(CLAIMS)

# (path from the edition folder, kind): the root edition holds all five, the other two hold their own
FILES = {
    "root": (("agents/renderboss-reviewer.md", "reviewer"), ("skills/renderboss/SKILL.md", "ko_skill"),
             ("agy/plugins/sodam-renderboss/skills/renderboss/SKILL.md", "ko_skill"),
             ("codex/skills/architectural-render-guard/SKILL.md", "en_skill"),
             ("codex/plugins/architectural-render-guard/skills/architectural-render-guard/SKILL.md", "en_skill")),
    "codex": (("skills/architectural-render-guard/SKILL.md", "en_skill"),
              ("plugins/architectural-render-guard/skills/architectural-render-guard/SKILL.md", "en_skill")),
    "agy": (("plugins/sodam-renderboss/skills/renderboss/SKILL.md", "ko_skill"),),
}


def edition() -> str:
    if (HERE / "skills" / "renderboss" / "SKILL.md").is_file():
        return "root"
    if (HERE / "skills" / "architectural-render-guard" / "SKILL.md").is_file():
        return "codex"
    return "agy"


def squash(text: str) -> str:
    return re.sub(r"\s+", "", text).lower()


def problems(kind: str, text: str) -> list[str]:
    """What is wrong with one guide: an approved sentence missing or twice, or a claim left outside them."""
    text = text.replace("\r\n", "\n")
    found = []
    for number, sentence in enumerate(KINDS[kind], 1):
        count = text.count(sentence)
        if count == 0:
            found.append(f"missing:{number}")
        elif count > 1:
            found.append(f"repeated:{number}")
    rest = text
    for sentence in KINDS[kind]:
        rest = rest.replace(sentence, "")
    flat = squash(rest)
    found.extend(f"claim:{phrase}" for phrase in PHRASES if phrase in flat)
    return found


def good(kind: str) -> str:
    return "# guide\n\n" + "\n".join("- " + s for s in KINDS[kind]) + "\n"


class TheRealGuides(unittest.TestCase):

    def test_every_guide_of_this_edition_holds_its_approved_sentences_once_and_no_claim(self):
        entries = FILES[edition()]
        for path, kind in entries:
            file = HERE / path
            self.assertTrue(file.is_file(), path)
            self.assertEqual(problems(kind, file.read_text(encoding="utf-8")), [], path)

    def test_the_start_line_and_the_av_check_sentence_are_present_in_every_guide(self):
        for path, kind in FILES[edition()]:
            text = (HERE / path).read_text(encoding="utf-8")
            self.assertTrue(any(line in text for line in START_LINES), path)
            if kind != "reviewer":
                self.assertEqual(text.count("`av_check.py duration`"), 1, path)

    def test_the_real_guides_survive_every_mutation_only_by_failing(self):
        """Delete, edit, repeat or add: each one must make the check fail, in every real guide."""
        for path, kind in FILES[edition()]:
            text = (HERE / path).read_text(encoding="utf-8")
            mutations = {f"claim added: {phrase}": text + "\n" + sentence + "\n" for phrase, sentence in CLAIMS.items()}
            for number, sentence in enumerate(KINDS[kind], 1):
                mutations[f"sentence {number} deleted"] = text.replace(sentence, "")
                mutations[f"sentence {number} edited"] = text.replace(sentence, sentence[:-6] + sentence[-1:])
                mutations[f"sentence {number} repeated"] = text + "\n" + sentence + "\n"
            for line in START_LINES:
                if line in text:
                    mutations["start line deleted"] = text.replace(line, "")
            for name, changed in mutations.items():
                self.assertNotEqual(changed, text, f"{path}: {name} changed nothing")
                self.assertNotEqual(problems(kind, changed), [], f"{path}: {name}")


class TheCheckItself(unittest.TestCase):

    def test_the_approved_texts_pass(self):
        for kind in KINDS:
            self.assertEqual(problems(kind, good(kind)), [], kind)

    def test_every_claim_phrase_is_caught_alone_with_the_normal_approved_text(self):
        """One claim at a time, appended to the untouched approved sentences: exactly that phrase must be reported."""
        for phrase, sentence in CLAIMS.items():
            self.assertIn(phrase, squash(sentence), sentence)
            for kind in KINDS:
                found = problems(kind, good(kind) + "- " + sentence + "\n")
                self.assertIn("claim:" + phrase, found, f"{kind}: {sentence}")

    def test_the_claim_list_covers_every_watch_play_and_listen_claim_of_the_plan(self):
        for must in ("playedthevideo", "watchedthevideo", "heardtheaudio", "videowaswatched", "audiowasheard", "영상을재생",
                     "영상을봤", "영상을확인", "소리를들었", "allpassed", "fullyverified", "전부통과"):
            self.assertIn(must, CLAIMS)

    def test_a_ban_that_is_not_an_approved_sentence_is_an_error_on_purpose(self):
        """Policy: only the approved sentences are allowed; a new ban is a deliberate change of the list above."""
        found = problems("en_skill", good("en_skill") + "- Do not write all passed and fully verified\n")
        self.assertIn("claim:allpassed", found)
        self.assertIn("claim:fullyverified", found)

    def test_a_claim_right_after_an_approved_sentence_is_caught(self):
        found = problems("ko_skill", good("ko_skill").replace(S3, S3 + " 영상을 봤습니다."))
        self.assertIn("claim:영상을봤", found)
        self.assertEqual(problems("ko_skill", good("ko_skill").replace(S3, "")).count("missing:2"), 1)

    def test_a_sentence_edited_inside_is_not_hidden_by_the_removal(self):
        edited = good("en_skill").replace("do not use it as a video review", "use it as a video review")
        self.assertIn("missing:2", problems("en_skill", edited))

    def test_crlf_files_are_read_the_same(self):
        self.assertEqual(problems("ko_skill", good("ko_skill").replace("\n", "\r\n")), [])

    def test_this_edition_has_the_expected_number_of_guides(self):
        self.assertEqual(len(FILES[edition()]), {"root": 5, "codex": 2, "agy": 1}[edition()])


if __name__ == "__main__":
    unittest.main()
