"""Which first letters a list of films or shows has, for the letters at its left edge."""
from resources.lib import log

VIEW = 50  # id of the poster grid in the Videos window
# Accented letters that count as a plain one. The skin has the same table in HM_AzLetterVar.
ACCENTED = {
    "A": "ÀÁÂÃÄÅÆ", "C": "ÇĆČ", "D": "Đ", "E": "ÈÉÊËĘĚ", "I": "ÌÍÎÏİ", "L": "Ł", "N": "ÑŃ",
    "O": "ÒÓÔÕÖØŒ", "R": "Ř", "S": "ŚŠŞ", "U": "ÙÚÛÜŮ", "Y": "Ý", "Z": "ŹŻŽ",
}
_PLAIN = {accented: plain for plain, group in ACCENTED.items() for accented in group}


def plain(letter):
    """'A' to 'Z', or '#' for digits, signs and other alphabets."""
    letter = _PLAIN.get(letter.upper(), letter.upper())
    return letter if len(letter) == 1 and "A" <= letter <= "Z" else "#"


def present(count, letter_at):
    """The letters among `count` sorted titles, looking at few of them.

    letter_at(index) returns the sort letter of a title. Equal letters are next to each
    other, so each group's end is found in growing steps and then by halving.
    """
    found = []
    start = 0
    while start < count:
        letter = plain(letter_at(start))
        if letter not in found:
            found.append(letter)
        same, step = start, 1
        while same + step < count and plain(letter_at(same + step)) == letter:
            same += step
            step *= 2
        other = min(same + step, count)
        while other - same > 1:
            middle = (same + other) // 2
            if plain(letter_at(middle)) == letter:
                same = middle
            else:
                other = middle
        start = other
    return "".join(sorted(found))


def publish():
    """Read the open list and set hm.az.* on the Home window; the skin compares path and count with its list."""
    import xbmc
    import xbmcgui

    def state():
        return tuple(xbmc.getInfoLabel(label) for label in
                     ("Container.FolderPath", "Container.NumItems", "Container.SortMethod"))

    before = state()
    path, count, _ = before
    if not count.isdigit():
        return
    found = present(int(count), lambda index: xbmc.getInfoLabel(
        "Container(%d).ListItemAbsolute(%d).SortLetter" % (VIEW, index)))
    if state() != before:
        log.debug("list changed while reading its letters")  # the skin asks again
        return
    home = xbmcgui.Window(10000)
    home.setProperty("hm.az.letters", found)
    home.setProperty("hm.az.count", count)
    home.setProperty("hm.az.path", path)
