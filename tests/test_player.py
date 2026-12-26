"""Next episode, skipping the intro, and the tracks of a video."""
import pytest

from resources.lib import player

TEXTS = dict({"external": "External file", "forced": "Forced", "impaired": "For the hard of hearing",
              "unknown": "Unknown"}, episode_code="S{season} E{episode}")
LANGUAGES = {"eng": "English", "ger": "German", "fre": "French", "": ""}


def episode(season, number, file=None):
    return {"episodeid": season * 100 + number, "season": season, "episode": number, "title": "Title %d" % number,
            "file": file or "/s%de%d.mkv" % (season, number), "tvshowid": 5}


EPISODES = [episode(0, 1), episode(0, 2), episode(1, 1), episode(1, 2), episode(2, 1), episode(2, 3)]


@pytest.mark.parametrize("current, expected", [
    ((1, 1), (1, 2)), ((1, 2), (2, 1)), ((2, 1), (2, 3)), ((2, 3), None), ((0, 1), (0, 2)), ((0, 2), None)])
def test_following(current, expected):
    found = player.following(episode(*current), EPISODES[::-1])
    assert (found and (found["season"], found["episode"])) == expected


def test_following_leaves_out_the_other_half_of_the_file():
    double = [episode(1, 1, "/a.mkv"), episode(1, 2, "/a.mkv"), episode(1, 3)]
    assert player.following(double[0], double)["episode"] == 3


def test_chapters():
    ranges = "0.00000,10.00000,10.00000,40.00000,40.00000,90.00000"
    assert player.chapter_starts(ranges, 4, 1000) == [0, 100, 400, 900]
    assert player.chapter_starts("0.00000,5.00000,5.00000,50.00000", 2, 100) == [5, 50]  # the first is not at 0
    assert player.chapter_starts("", 1, 100) == [0]
    assert player.chapter_starts(ranges, 9, 1000) == player.chapter_starts("rubbish", 2, 1000) == []
    assert [player.chapter_at(at, [5, 50]) for at in (0, 5, 49, 50, 99)] == [0, 1, 1, 2, 2]


@pytest.mark.parametrize("name, chapter, is_episode, expected", [
    ("Intro", 2, True, "intro"), ("Opening Credits", 2, False, "intro"), ("OP", 2, True, "intro"), ("Theme song", 2, True, "intro"),
    ("Intro", 3, True, ""),  # too long
    ("Intro", 4, True, ""),  # the last one
    ("Introducing Ada", 2, True, ""), ("Opera night", 2, True, ""), ("Cold open", 1, True, ""),
    ("", 1, True, "2"), ("Chapter 1", 1, True, "2"), ("Chapter 01", 1, True, "2"), ("00:00:00.000", 1, True, "2"),
    ("", 1, False, ""),  # a film
    ("", 2, True, ""), (None, 1, True, ""), ("Intro", 0, True, "")])
def test_to_skip(name, chapter, is_episode, expected):
    assert player.to_skip(name, chapter, [0, 60, 100, 2000], is_episode) == expected


@pytest.mark.parametrize("position, total, name, expected", [
    (2900, 3000, "", False), (2971, 3000, "", True), (2999.5, 3000, "", False), (2800, 3000, "End Credits", True),
    (2000, 3000, "Credits", False), (2800, 3000, "Opening Credits", False), (2800, 3000, None, False),
    (5, 8, "", False), (100, 3000, "Credits", False)])
def test_near_end(position, total, name, expected):
    assert player.near_end(position, total, name) is expected


@pytest.mark.parametrize("stream, language, expected", [
    ({"codec": "ac3", "channels": 6, "name": "AC3 5.1(side)"}, "English", ("English", "Dolby Digital 5.1")),
    ({"codec": "aac", "channels": 2, "name": "Commentary"}, "English", ("English", "AAC 2.0 \u00b7 Commentary")),
    ({"codec": "dtshd_ma", "channels": 8, "name": "DTS-HD MA 7.1"}, "", ("DTS-HD MA 7.1", "")),
    ({"codec": "pcm_s16le", "channels": 1, "name": "English"}, "English", ("English", "PCM 1.0")),
    ({"codec": "odd", "channels": 3, "name": ""}, "French", ("French", "ODD 3"))])
def test_audio_lines(stream, language, expected):
    assert player.audio_lines(stream, language) == expected


@pytest.mark.parametrize("stream, language, expected", [
    ({"name": "(External)"}, "French", ("French", "External file")),
    ({"name": "", "isforced": True}, "English", ("English", "Forced")),
    ({"name": "SDH", "isimpaired": True}, "English", ("English", "SDH \u00b7 For the hard of hearing")),
    ({"name": "Signs"}, "", ("Signs", "")), ({"name": ""}, "", ("Unknown", ""))])
def test_subtitle_lines(stream, language, expected):
    assert player.subtitle_lines(stream, language, TEXTS) == expected


TRACKS = {"audiostreams": [{"index": 0, "language": "eng", "codec": "aac", "channels": 2, "name": ""},
                           {"index": 1, "language": "ger", "codec": "ac3", "channels": 6, "name": ""}],
          "currentaudiostream": {"index": 1}, "subtitleenabled": True, "currentsubtitle": {"index": 0},
          "subtitles": [{"index": 0, "language": "fre", "name": "(External)"}]}


def test_track_properties():
    found = player.track_properties(TRACKS, LANGUAGES.get, TEXTS)
    assert found["hm.audio.1"] == "German" and (found["hm.audio.on"], found["hm.audio.row"]) == ("t1", "1")
    assert found["hm.subtitle.0"] == "French" and found["hm.subtitle.on"] == "t0" and found["hm.subtitle.row"] == "1"
    off = player.track_properties(dict(TRACKS, subtitleenabled=False), LANGUAGES.get, TEXTS)
    assert off["hm.subtitle.on"] == "" and off["hm.subtitle.row"] == "0"
    # without subtitles Kodi still says that they are on
    assert player.track_properties({"subtitleenabled": True, "currentsubtitle": {}}, LANGUAGES.get, TEXTS)["hm.subtitle.on"] == ""


def test_parse():
    assert player.parse("Other.player.audio.3") == ("audio", 3)
    assert player.parse("Other.player.next") == ("next", None)
    for other in ("Player.OnStop", "Other.player.audio", "Other.player.audio.x", "Other.player.next.1", "Other.page.next.tvshow.1"):
        assert player.parse(other) is None


# ==================== The whole ====================

class Window(dict):
    def setProperty(self, key, value):
        self[key] = value

    def getProperty(self, key):
        return self.get(key, "")

    def clearProperty(self, key):
        self.pop(key, None)


class Kodi(object):
    skin = True

    def __init__(self):
        self.position, self.total, self.labels = 0, 3000, {}
        self.dialogs, self.free, self.sought = set(), True, []

    def ours(self):
        return self.skin

    def times(self):
        return self.position, self.total

    def label(self, name):
        return self.labels.get(name, "")

    def condition(self, text):
        if text.startswith("Window.IsVisible("):
            return int(text[17:-1]) in self.dialogs
        return self.free and not self.dialogs

    def seek(self, seconds):
        self.sought.append(seconds)

    def run(self, builtin):
        name, _, dialog = builtin.rstrip(")").partition("(")
        (self.dialogs.add if name == "ActivateWindow" else self.dialogs.discard)(int(dialog))

    def language(self, code):
        return LANGUAGES[code]

    def texts(self):
        return TEXTS


class Library(object):
    def __init__(self, item, items=None, position=0, plain=True, autoplay=()):
        self.item, self.items = item, [item] if items is None else items
        self.position, self.plain, self.kinds = position, plain, list(autoplay)
        self.calls = []
        self.details = {"playcount": 0, "resume": {"position": 0, "total": 0}}

    def playing(self):
        return self.item

    def queue(self):
        return self.items, self.position, self.plain

    def show_files(self, tvshowid):
        return EPISODES if tvshowid == 5 else []

    def autoplay(self):
        return self.kinds

    def append(self, episodeid):
        self.calls.append(("append", episodeid))

    def play(self, kind, title_id):
        self.calls.append(("play", kind, title_id))

    def player(self, method, **params):
        self.calls.append((method, params))
        return TRACKS

    def page_details(self, kind, title_id):
        return self.details

    def set_details(self, kind, title_id, values):
        self.calls.append(("set", title_id))
        self.details.update(values)


def as_item(details, kind="episode"):
    return dict(details, id=details["episodeid"], type=kind, playcount=0)


class Playing(object):
    def __init__(self, item, **queue):
        self.now, self.kodi, self.window = 100.0, Kodi(), Window()
        self.library = Library(item, **queue)
        self.player = player.Player(self.window, self.library, self.kodi, lambda: self.now)
        self.notify("Player.OnAVStart")

    def notify(self, method):
        return self.player.notify(player.ADDON_ID if method.startswith("Other") else "xbmc", method)

    def at(self, position):
        self.kodi.position = position
        self.now += 1
        self.player.step()
        return self.kodi.dialogs


def test_play_now_and_watched():
    playing = Playing(as_item(episode(1, 2)))
    assert playing.window["hm.next.code"] == "S2 E1" and playing.window["hm.next.title"] == "Title 1"
    assert playing.at(2000) == set() and playing.at(2975) == {player.NEXT}
    playing.notify("Other.player.next")
    assert playing.library.calls == [("play", "episode", 201)]
    playing.notify("Player.OnStop")
    assert playing.kodi.dialogs == set() and "hm.next.code" not in playing.window
    # Kodi saved where it was stopped
    playing.library.details = {"playcount": 0, "resume": {"position": 2975, "total": 3000}}
    playing.notify("Player.OnAVStart")
    playing.at(1), playing.at(2), playing.at(3)
    assert playing.library.calls[1:] == [("set", 102)]
    assert playing.library.details["playcount"] == 1 and playing.library.details["resume"]["position"] == 0
    for second in range(4, 14):
        playing.at(second)
    assert len(playing.library.calls) == 2


def test_play_now_counts_once():
    playing = Playing(as_item(episode(1, 2)))
    playing.notify("Other.player.next")
    playing.library.details = {"playcount": 1, "resume": {"position": 0, "total": 0}}
    for second in range(14):
        playing.at(second)
    assert ("set", 102) not in playing.library.calls


def test_hidden_stays_hidden_but_going_back_brings_it_again():
    playing = Playing(as_item(episode(1, 1)))
    assert playing.at(2975) == {player.NEXT}
    assert playing.at(1000) == set()
    assert playing.at(2975) == {player.NEXT}
    playing.kodi.dialogs.clear()  # Back, or Hide
    assert playing.at(2977) == playing.at(1000) == playing.at(2975) == set()


def test_waits_for_other_dialogs():
    playing = Playing(as_item(episode(1, 1)))
    playing.kodi.free = False
    assert playing.at(2975) == set()
    playing.kodi.free = True
    assert playing.at(2976) == {player.NEXT}


def test_offered_in_the_open_controls():
    playing = Playing(as_item(episode(1, 1)))
    playing.kodi.dialogs.add(player.OSD)
    assert playing.at(2000) == {player.OSD} and "hm.next.offer" not in playing.window
    assert playing.at(2975) == {player.OSD} and playing.window["hm.next.offer"] == "1"
    playing.at(1000)
    assert "hm.next.offer" not in playing.window
    playing.at(2975)
    playing.kodi.dialogs.clear()  # the controls close: now the dialog
    assert playing.at(2976) == {player.NEXT} and "hm.next.offer" not in playing.window


def test_hidden_in_the_open_controls():
    playing = Playing(as_item(episode(1, 1)))
    playing.kodi.dialogs.add(player.OSD)
    playing.at(2975)
    playing.notify("Other.player.hide")
    assert "hm.next.offer" not in playing.window
    playing.kodi.dialogs.clear()
    assert playing.at(2977) == set()


@pytest.mark.parametrize("item, queue", [
    (as_item(episode(2, 3)), {}),  # the last one
    (dict(as_item(episode(1, 1), "movie")), {}),
    (dict(as_item(episode(1, 1)), id=0), {}),  # not in the library
    (as_item(episode(1, 1)), {"plain": False}),  # shuffled
    (as_item(episode(1, 1)), {"items": [as_item(episode(1, 1)), {"type": "movie", "id": 3}]})])
def test_nothing_to_offer(item, queue):
    playing = Playing(item, **queue)
    assert playing.at(2975) == set()


def test_other_skin(monkeypatch):
    monkeypatch.setattr(Kodi, "skin", False)
    assert Playing(as_item(episode(1, 1))).at(2975) == set()


def test_list_of_kodi():
    items = [as_item(episode(1, 1)), as_item(episode(2, 3))]
    playing = Playing(items[0], items=items)
    assert playing.window["hm.next.code"] == "S2 E3"  # what Kodi will play, not what comes next in the show
    playing.notify("Other.player.next")
    assert playing.library.calls == [("Player.GoTo", {"to": 1})]


def test_automatic_only_when_kodi_does_it():
    assert Playing(as_item(episode(1, 1)), autoplay=[3]).library.calls == []
    playing = Playing(as_item(episode(1, 1)), autoplay=[2, 3])
    assert playing.library.calls == [("append", 102)]
    playing.notify("Other.player.next")
    assert playing.library.calls[1:] == [("Player.GoTo", {"to": 1})]
    # not behind a list of other things
    mixed = [{"type": "movie", "id": 3}, as_item(episode(1, 1))]
    assert Playing(mixed[1], items=mixed, position=1, autoplay=[2]).library.calls == []


def test_skip():
    playing = Playing(as_item(episode(1, 1)))
    # Kodi is reading chapter 2 already while the first one is on the screen
    playing.kodi.labels = {"Player.ChapterCount": "03", "Player.Chapter": "02", "Player.ChapterName": "Intro",
                           "Player.Chapters": "0.00000,1.00000,1.00000,3.00000"}
    assert playing.at(5) == set()
    playing.kodi.labels.update({"Player.Chapter": "03", "Player.ChapterName": "Part one"})
    assert playing.at(31) == {player.SKIP} and playing.window["hm.skip"] == "intro"
    playing.notify("Other.player.skip")
    assert playing.kodi.sought == [90] and playing.kodi.dialogs == set()
    assert playing.at(40) == set()  # once


def test_skip_goes_away():
    playing = Playing(as_item(episode(1, 1)))
    playing.kodi.labels = {"Player.ChapterCount": "02", "Player.Chapter": "01", "Player.Chapters": "0.00000,2.00000"}
    assert playing.at(1) == {player.SKIP} and playing.window["hm.skip"] == "2"
    for second in range(2, 12):
        playing.at(second)
    assert playing.at(12) == playing.at(13) == set()


def test_tracks():
    playing = Playing(as_item(episode(1, 1)))
    assert playing.notify("Other.player.audio.1")
    assert playing.library.calls[0] == ("Player.SetAudioStream", {"stream": 1})
    assert playing.window["hm.audio.0"] == "English"
    playing.notify("Player.OnStop")
    assert not [key for key in playing.window if key.startswith("hm.")]
