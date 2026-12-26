"""Buttons of the information page."""
import datetime

import pytest

from resources.lib import formatting, page


class Window(dict):
    def setProperty(self, key, value):
        self[key] = value


class Library(object):
    def __init__(self, **details):
        self.details = details
        self.saved = []

    def page_details(self, kind, title_id):
        return dict(self.details) if self.details else {}

    def set_details(self, kind, title_id, values):
        self.details.update(values)

    def favourites(self):
        return self.saved

    def toggle_favourite(self, entry):
        if entry in self.saved:
            self.saved.remove(entry)
        else:
            self.saved.append(entry)


FILM = {"movieid": 12, "title": "Film", "file": "/film.mkv", "playcount": 0, "runtime": 6000,
        "resume": {"position": 1006, "total": 6000}}


def test_parse():
    assert page.parse("Other.page.watched.movie.12") == ("watched", "movie", 12)
    for other in ("VideoLibrary.OnUpdate", "Other.page.watched.movie.", "Other.page.erase.movie.1",
                  "Other.page.watched.season.1", "Other.page.watched.movie.1.2"):
        assert page.parse(other) is None


def test_open_tells_resume_time_and_favourite():
    window, library = Window(), Library(**FILM)
    assert page.handle("Other.page.open.movie.12", window, library)
    assert window == {"hm.page.favourite": "", "hm.page.resume": "16:46"}
    library.saved = [{"type": "media", "path": "videodb://movies/titles/12"}]  # saved by Kodi's menu
    page.handle("Other.page.open.movie.12", window, library)
    assert window["hm.page.favourite"] == "1"


def test_watched_there_and_back():
    window, library = Window(), Library(**FILM)
    page.handle("Other.page.watched.movie.12", window, library)
    assert window["hm.page.watched"] == "1"
    assert library.details["resume"]["position"] == 0
    page.handle("Other.page.watched.movie.12", window, library)
    assert window["hm.page.watched"] == "0"


def test_favourite_there_and_back():
    window, library = Window(), Library(**FILM)
    page.handle("Other.page.favourite.movie.12", window, library)
    assert window["hm.page.favourite"] == "1"
    assert library.saved == [{"type": "media", "title": "Film", "path": "/film.mkv", "thumbnail": ""}]
    page.handle("Other.page.favourite.movie.12", window, library)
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
    assert page.handle("Other.page.watched.movie.9", window, Library()) and window == {}
    assert not page.handle("Other.something", window, Library())


@pytest.mark.parametrize("seconds, text", [(1006, "16:46"), (59, "0:59"), (3729, "1:02:09")])
def test_clock_position(seconds, text):
    assert formatting.clock_position(seconds) == text


def test_watched_sets_last_played():
    values = page.watched_values({"playcount": 0}, datetime.datetime(2026, 12, 26, 20, 5, 1))
    assert values["lastplayed"] == "2026-12-26 20:05:01"
