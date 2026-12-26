"""Buttons of the information page."""
import datetime
import json
from urllib.parse import parse_qsl

import pytest

from resources.lib import formatting, page


class Window(dict):
    def setProperty(self, key, value):
        self[key] = value

    def getProperty(self, key):
        return self.get(key, "")


class Kodi(object):
    def __init__(self, answer=True):
        self.answer = answer
        self.questions = []
        self.refreshed = 0

    def texts(self):
        return formatting.STRINGS

    def months(self):
        return formatting.SHORT_MONTHS

    def confirm(self, heading, text):
        self.questions.append((heading, text))
        return self.answer

    def refresh(self):
        self.refreshed += 1


class Library(object):
    def __init__(self, **details):
        self.details = details
        self.saved = []
        self.episodes = []
        self.played = []

    def show_episodes(self, tvshowid):
        return [dict(episode) for episode in self.episodes]

    def play_episode(self, episodeid):
        self.played.append(episodeid)

    def page_details(self, kind, title_id):
        return dict(self.details) if self.details else {}

    def set_details(self, kind, title_id, values):
        if kind == "episode" and self.episodes:
            next(e for e in self.episodes if e["episodeid"] == title_id).update(values)
        else:
            self.details.update(values)

    def favourites(self):
        return self.saved

    def toggle_favourite(self, entry):
        if entry in self.saved:
            self.saved.remove(entry)
        else:
            self.saved.append(entry)


FILM = {"movieid": 12, "title": "Film", "file": "/film.mkv", "playcount": 0, "runtime": 6000, "year": 2025,
        "premiered": "2025-01-03", "lastplayed": "", "resume": {"position": 1006, "total": 6000}}


def test_parse():
    assert page.parse("Other.page.watched.movie.12") == ("watched", "movie", 12)
    for other in ("VideoLibrary.OnUpdate", "Other.page.watched.movie.", "Other.page.erase.movie.1",
                  "Other.page.watched.season.1", "Other.page.watched.movie.1.2"):
        assert page.parse(other) is None


def test_open_tells_resume_time_and_favourite():
    window, library = Window(), Library(**FILM)
    assert page.handle("Other.page.open.movie.12", window, library, Kodi())
    assert window == {"hm.page.favourite": "", "hm.page.resume": "16:46", "hm.page.date": "3 Jan 2025",
                      "hm.page.lastplayed": ""}
    library.saved = [{"type": "media", "path": "videodb://movies/titles/12"}]  # saved by Kodi's menu
    page.handle("Other.page.open.movie.12", window, library, Kodi())
    assert window["hm.page.favourite"] == "1"


def test_watched_there_and_back():
    window, library = Window(), Library(**FILM)
    page.handle("Other.page.watched.movie.12", window, library, Kodi())
    assert window["hm.page.watched"] == "1"
    assert library.details["resume"]["position"] == 0
    page.handle("Other.page.watched.movie.12", window, library, Kodi())
    assert window["hm.page.watched"] == "0"


def test_favourite_there_and_back():
    window, library = Window(), Library(**FILM)
    page.handle("Other.page.favourite.movie.12", window, library, Kodi())
    assert window["hm.page.favourite"] == "1"
    assert [(entry["type"], entry["title"], entry["window"]) for entry in library.saved] == [("window", "Film", "videos")]
    page.handle("Other.page.favourite.movie.12", window, library, Kodi())
    assert window["hm.page.favourite"] == ""
    assert library.saved == []


def test_favourite_of_show_and_episode():
    show = page.favourite("tvshow", {"tvshowid": 5, "title": "Show", "art": {"poster": "p"}})
    assert show["window"] == "videos" and show["windowparameter"] == "videodb://tvshows/titles/5/"
    assert page.find([dict(show, windowparameter="videodb://tvshows/titles/5/?x=1")], "tvshow", {"tvshowid": 5})
    assert not page.find([show], "tvshow", {"tvshowid": 55})
    episode = page.favourite("episode", {"episodeid": 1, "showtitle": "Show", "season": 2, "episode": 3, "title": "T", "file": "f"})
    assert episode["title"] == "Show S2E3 T"


def test_unknown_title_and_foreign_message():
    window = Window()
    assert page.handle("Other.page.watched.movie.9", window, Library(), Kodi()) and window == {}
    assert not page.handle("Other.something", window, Library(), Kodi())


@pytest.mark.parametrize("seconds, text", [(1006, "16:46"), (59, "0:59"), (3729, "1:02:09")])
def test_clock_position(seconds, text):
    assert formatting.clock_position(seconds) == text


def test_watched_sets_last_played():
    values = page.watched_values({"playcount": 0}, datetime.datetime(2026, 12, 26, 20, 5, 1))
    assert values["lastplayed"] == "2026-12-26 20:05:01"


def test_favourite_leads_to_the_page():
    address = page.favourite("movie", dict(FILM, title='A "B" & C'))["windowparameter"]
    folder, _, query = address.partition("?")
    options = dict(parse_qsl(query))
    assert folder == "videodb://movies/titles/" and options["hm"] == "page"
    assert json.loads(options["xsp"]) == {"type": "movies", "rules": {"and": [
        {"field": "title", "operator": "is", "value": ['A "B" & C']},
        {"field": "year", "operator": "is", "value": ["2025"]}]}}
    episode = {"episodeid": 1, "showtitle": "Show", "season": 0, "episode": 3, "file": "f"}
    rules = json.loads(dict(parse_qsl(page.page_address("episode", episode).partition("?")[2]))["xsp"])["rules"]["and"]
    assert [rule["value"] for rule in rules] == [["Show"], ["0"], ["3"]]


def test_favourites_that_play_are_still_found():
    old = {"type": "media", "path": "/film.mkv"}
    assert page.find([old], "movie", FILM) is old
    # two lists with one film differ only behind the question mark
    other = page.favourite("movie", dict(FILM, title="Other"))
    assert page.find([other], "movie", FILM) is None
    assert page.find([{"type": "media", "path": ""}], "movie", dict(FILM, file="")) is None


def episode(number, season=1, playcount=0, position=0, lastplayed=""):
    return {"episodeid": season * 100 + number, "season": season, "episode": number, "playcount": playcount,
            "runtime": 3000, "resume": {"position": position, "total": 3000 if position else 0}, "lastplayed": lastplayed}


SHOW = {"tvshowid": 5, "title": "Show", "premiered": "2023-02-01"}


def show_page(action, episodes, kodi=None):
    window, library = Window({"hm.reload": "7"}), Library(**SHOW)
    library.episodes = episodes
    kodi = kodi or Kodi()
    assert page.handle("Other.page.%s.tvshow.5" % action, window, library, kodi)
    return window, library, kodi


@pytest.mark.parametrize("episodes, play, left, watched", [
    ([episode(1), episode(2)], "Play S1 E1", "", ""),
    ([episode(1, playcount=1, lastplayed="2026-01-01"), episode(2, position=1000, lastplayed="2026-01-02")],
     "Resume S1 E2", "33 min left", ""),
    # an old episode was left half way, but others were watched since
    ([episode(1, playcount=1, lastplayed="2026-01-05"), episode(2), episode(3, position=9, lastplayed="2026-01-02")],
     "Play S1 E2", "", ""),
    ([episode(1, season=0), episode(1, playcount=1), episode(10, season=12, position=600, lastplayed="2026")],
     "Resume", "S12 E10", ""),
    ([episode(1, playcount=1), episode(2, playcount=2)], "", "", "1"),
    ([], "", "", ""),
])
def test_show_properties(episodes, play, left, watched):
    window, _, _ = show_page("show", episodes)
    assert (window["hm.show.play"], window["hm.show.left"], window["hm.show.watched"]) == (play, left, watched)
    assert (window["hm.show.id"], window["hm.show.key"], window["hm.show.date"]) == ("5", "5-7", "1 Feb 2023")


def test_play_next():
    assert show_page("next", [episode(1, playcount=1), episode(2)])[1].played == [102]
    assert show_page("next", [episode(1, playcount=1)])[1].played == []


def test_mark_a_show():
    # not begun: no question
    window, library, kodi = show_page("watched", [episode(1), episode(2)])
    assert [e["playcount"] for e in library.episodes] == [1, 1] and window["hm.show.watched"] == "1"
    assert kodi.questions == [] and kodi.refreshed == 1

    begun = [episode(1, playcount=3, lastplayed="2026-01-01"), episode(2)]
    _, library, kodi = show_page("watched", [dict(e) for e in begun], Kodi(answer=False))
    assert library.episodes == begun and kodi.refreshed == 0
    assert kodi.questions == [("Show", "1 of 2 episodes are watched. Mark all as watched?")]
    _, library, kodi = show_page("watched", begun)
    assert [e["playcount"] for e in library.episodes] == [3, 1]
    assert library.episodes[0]["lastplayed"] == "2026-01-01"  # was watched already: left alone

    window, library, kodi = show_page("watched", library.episodes)
    assert [e["playcount"] for e in library.episodes] == [0, 0] and window["hm.show.watched"] == ""
    assert "not watched" in kodi.questions[0][1]


@pytest.mark.parametrize("text, expected", [
    ("2025-01-03", "3 Jan 2025"), ("2026-12-24 22:00:00", "24 Dec 2026"), ("", ""), (None, ""), ("2025", ""),
    ("0000-00-00", ""), ("2025-13-01", "")])
def test_short_date(text, expected):
    assert formatting.short_date(text) == expected
