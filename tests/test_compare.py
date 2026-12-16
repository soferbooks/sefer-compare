"""SYNTHETIC TEST TEXT - random words, not a real sefer."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
import compare as C  # noqa: E402

rnd = random.Random(3)
WORDS = ["".join(rnd.choice("אבגדהזחטכלמנסעפצקרשת") for _ in range(5)) for _ in range(300)]
TEXT = [rnd.choice(WORDS) for _ in range(1200)]


def text(words):
    return "\n".join(" ".join(words[i:i + 50]) for i in range(0, len(words), 50))


def test_the_same_text_has_no_places():
    assert C.compare(text(TEXT), text(TEXT)) == [] and C.same_work(text(TEXT), text(TEXT)) > .9


def test_a_slip_is_found_with_its_place():
    bad = list(TEXT)
    k = next(i for i in range(600, 700) if TEXT.count(TEXT[i]) > 2)
    bad[k] = TEXT[k][:2] + "ץ".replace("ץ", "ת" if TEXT[k][2] != "ת" else "ר") + TEXT[k][3:]
    (p,) = C.compare(text(bad), text(TEXT))
    assert (p.kind, p.has, p.other, p.where) == ("word", bad[k], TEXT[k], f"line {k // 50 + 1}")
    assert C.compare(text(TEXT), text(bad)) == []       # (the other copy's slip is not offered as the fix)


def test_a_lost_passage_is_found():
    (p,) = C.compare(text(TEXT[:500] + TEXT[560:]), text(TEXT))
    assert p.kind == "missing" and 55 <= len(p.other.split()) <= 60


def test_spelling_abbreviations_and_prefixes_are_not_slips():
    assert not C.word_difference("שמר", "שומר", "שמר", "שומר")
    assert not C.word_difference("הרמבמ", "הרמב", 'הרמב"ם', "הרמב")
    assert not C.word_difference("והבית", "הבית", "והבית", "הבית")
    assert C.word_difference("בהחירוצ", "בהתירוצ", "בהחירוץ", "בהתירוץ")
