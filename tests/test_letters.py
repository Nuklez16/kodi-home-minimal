"""The letters at the left edge of Movies and TV Shows."""
import re
from pathlib import Path

from resources.lib import letters

SKIN_XML = Path(__file__).resolve().parents[1] / "skin.home.minimal" / "xml" / "Includes_HM_Library.xml"


def test_plain_letters():
    assert [letters.plain(c) for c in ("a", "Z", "é", "Ø", "Ž")] == ["A", "Z", "E", "O", "Z"]


def test_everything_else_is_a_number_sign():
    assert {letters.plain(c) for c in ("1", "(", "", "Ж", "あ", "ß")} == {"#"}


def test_present_finds_every_letter_of_a_list():
    titles = "1" * 3 + "2" + "A" * 40 + "ÀB" + "D" * 7 + "Z"
    assert letters.present(len(titles), titles.__getitem__) == "#ABDZ"
    assert letters.present(len(titles), titles[::-1].__getitem__) == "#ABDZ"


def test_present_with_none_and_one():
    assert letters.present(0, None) == ""
    assert letters.present(1, "Q".__getitem__) == "Q"


def test_present_reads_few_titles_of_a_large_list():
    titles = "".join(letter * 200 for letter in "ABCDEFGHIJKLMNOPRSTUVWYZ")
    read = []
    found = letters.present(len(titles), lambda index: read.append(index) or titles[index])
    assert found == "ABCDEFGHIJKLMNOPRSTUVWYZ"
    assert len(read) < len(titles) / 8


def test_the_skin_has_the_same_accented_letters():
    variable = re.search(r'<variable name="HM_AzLetterVar">.*?</variable>', SKIN_XML.read_text(encoding="utf-8"), re.S).group()
    in_skin = {}
    for condition, letter in re.findall(r'<value condition="([^"]*)">([A-Z])</value>', variable):
        accented = {c for c in re.findall(r"SortLetter,(.)\)", condition) if c != letter}
        if accented:
            in_skin[letter] = accented
    assert in_skin == {letter: set(group) for letter, group in letters.ACCENTED.items()}
