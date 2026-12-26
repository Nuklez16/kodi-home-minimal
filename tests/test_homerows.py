"""Rows of the home screen: order, what is in them, and the settings page."""
from urllib.parse import parse_qsl

import pytest

from resources.lib import choices, entries, formatting, homerows, page
from resources.lib.library import Library


def test_order_is_read_and_repaired():
    assert homerows.parse("") == list(homerows.ROWS)
    layout = homerows.parse("again|-continue|nonsense|again")
    assert layout[:2] == [("again", True), ("continue", False)]
    assert sorted(name for name, _ in layout) == sorted(homerows.NAMES)
    assert homerows.parse(homerows.text(layout)) == layout


def test_toggle_and_move():
    layout = homerows.parse("")
    assert choices.change(layout, "toggle", 0)[0] == ("continue", False)
    assert [n for n, _ in choices.change(layout, "down", 0)][:2] == ["recent_shows", "continue"]
    assert [n for n, _ in choices.change(layout, "up", 1)][:2] == ["recent_shows", "continue"]
    assert choices.change(layout, "up", 0) == layout
    assert choices.change(layout, "down", len(layout) - 1) == layout


@pytest.mark.parametrize("method, expected", [
    ("Other.home.toggle.1", ("toggle", 0)), ("Other.home.down.8", ("down", 7)), ("Other.home.up.9", None),
    ("Other.home.toggle.0", None), ("Other.home.accent.blue", ("accent", "blue")), ("Other.home.accent.pink", None),
    ("Other.home.changed.rows", ("changed", "rows")), ("Other.home.defaults.restore", ("defaults", "restore")),
    ("Other.page.open.movie.1", None)])
def test_notifications(method, expected):
    assert choices.parse(method) == expected


def test_query():
    genres = ["Science fiction & more"]
    assert homerows.query("continue", genres) == "action=continue&next=1&loop=6"
    assert homerows.query("continue", genres, up_next=False, wrap=False) == "action=continue&next=0"
    assert dict(parse_qsl(homerows.query("genre1", genres)))["genre"] == genres[0]
    assert homerows.query("genre2", genres) == ""
    assert "day=2026-12-26" in homerows.query("again", genres, day="2026-12-26")


def test_largest_genres():
    titles = [(1, ["Drama", "Crime"]), (2, ["Drama"]), (3, ["Action"]), (4, ["Crime"])]
    assert homerows.largest_genres(titles) == ["Crime", "Drama"]
    assert homerows.largest_genres([]) == []


# ==================== Up next ====================

def show(i, lastplayed="", title=None):
    return {"tvshowid": i, "title": title or "Show %d" % i, "episode": 9, "watchedepisodes": 1, "lastplayed": lastplayed}


def episode(i, code, position=0, **more):
    season, number = code
    return dict({"episodeid": 100 * i + 10 * season + number, "tvshowid": i, "showtitle": "Show %d" % i, "season": season,
                 "episode": number, "playcount": 0, "resume": {"position": position, "total": 100}}, **more)


def codes(found):
    return {i: (e["season"], e["episode"]) for i, e in found.items()}


def test_up_next_is_the_first_unwatched_and_never_a_special():
    unwatched = [episode(1, (2, 1)), episode(1, (1, 5)), episode(1, (0, 1)), episode(2, (0, 1))]
    assert codes(formatting.up_next([show(1), show(2), show(3)], unwatched, [])) == {1: (1, 5)}


def test_up_next_leaves_out_what_is_in_progress():
    unwatched = [episode(1, (1, 5), position=30), episode(1, (1, 6))]
    assert formatting.up_next([show(1)], unwatched, []) == {}


def test_up_next_or_the_episode_left_half_way():
    unwatched = [episode(1, (1, 5))]
    started = [episode(1, (1, 2), position=30, playcount=1, lastplayed="2026-01-02")]
    assert formatting.up_next([show(1, "2026-01-02")], unwatched, started) == {}  # a tie: go on with it
    assert codes(formatting.up_next([show(1, "2026-01-03")], unwatched, started)) == {1: (1, 5)}


def test_one_per_show():
    found = formatting.one_per_show([episode(1, (1, 1), lastplayed="1"), episode(1, (1, 2), lastplayed="2"),
                                     episode(2, (1, 1), lastplayed="3"), {"episodeid": 1, "tvshowid": -1},
                                     {"episodeid": 2, "tvshowid": -1}])
    assert [e["episodeid"] for e in found] == [211, 112, 1, 2]


class Kodi(object):
    """A library that understands the filters of library.py."""

    def __init__(self, movies=(), shows=(), episodes=(), favourites=()):
        self.lists = {"GetMovies": ("movies", movies), "GetTVShows": ("tvshows", shows), "GetEpisodes": ("episodes", episodes)}
        self.saved = list(favourites)
        self.calls = []

    def __call__(self, method, params):
        method = method.split(".")[1]
        self.calls.append(method)
        if method == "GetFavourites":
            return {"favourites": self.saved}
        if method == "GetSeasons":
            return {"seasons": [{"season": 1}]}
        for kind in ("Movie", "Episode", "TVShow"):
            if method == "Get%sDetails" % kind:
                key = kind.lower() + "id"
                return {kind.lower() + "details": next((r for r in self.lists["Get%ss" % kind][1] if r[key] == params[key]), None)}
        key, records = self.lists[method]
        found = [r for r in records if self.matches(params.get("filter"), r)
                 and params.get("tvshowid") in (None, r.get("tvshowid"))]
        if (params.get("sort") or {}).get("method") == "lastplayed":
            found.sort(key=lambda r: r.get("lastplayed") or "", reverse=True)
        return {key: found}

    def matches(self, rule, record):
        if not rule:
            return True
        if "and" in rule:
            return all(self.matches(r, record) for r in rule["and"])
        if "or" in rule:
            return any(self.matches(r, record) for r in rule["or"])
        field, values = rule["field"], rule["value"]
        if field == "inprogress":
            if "watchedepisodes" in record:
                return 0 < record["watchedepisodes"] < record["episode"]
            return formatting.resume_times(record)[0] > 0
        if field == "filename":
            return record["file"].rsplit("/", 1)[-1] in values
        value = record.get({"tvshow": "showtitle"}.get(field, field)) or 0
        if rule["operator"] == "greaterthan":
            return int(value) > int(values[0])
        return bool(set(values) & {str(v) for v in (value if isinstance(value, list) else [value])})


def film(i, **more):
    return dict({"movieid": i, "title": "Film %d" % i, "year": 2000 + i, "runtime": 6000, "genre": ["Drama"], "file": "/f/%d.mkv" % i}, **more)


def test_continue_row_mixes_in_the_next_episodes():
    kodi = Kodi(
        movies=[film(1, resume={"position": 60, "total": 6000}, lastplayed="2026-01-03")],
        shows=[show(1, "2026-01-04"), show(2, "2026-01-02"), dict(show(3, "2026-01-05"), watchedepisodes=9),
               dict(show(4, "2026-01-06"), watchedepisodes=0)],
        episodes=[episode(1, (1, 1), playcount=1, file="/a"), episode(1, (1, 2), file="/b", title="B", runtime=3000),
                  episode(2, (1, 2), position=50, file="/c", lastplayed="2026-01-02"), episode(2, (1, 3), file="/d"),
                  episode(4, (1, 1), file="/e")])
    found = entries.continue_entries(Library(kodi))
    assert [(e["label"], e["sub"]) for e in found] == [
        ("Show 1", "S1 E2 · Up next"), ("Film 1", "1 h 39 min left"), ("Show 2", "S1 E2 · 1 min left")]
    assert found[0]["facts"] == "S1 E2 · B · 50 min"
    assert kodi.calls.count("GetEpisodes") == 3 and kodi.calls.count("GetTVShows") == 1
    assert [e["label"] for e in entries.continue_entries(Library(kodi), up_next=False)] == ["Film 1", "Show 2"]


def test_shows_of_the_same_name_do_not_mix():
    kodi = Kodi(shows=[show(1, "2", "Same"), show(2, "1", "Same")],
                episodes=[episode(i, (1, n), showtitle="Same", playcount=n < next_, file="/%d%d" % (i, n))
                          for i, next_ in ((1, 2), (2, 3)) for n in (1, 2, 3)])
    assert [e["dbid"] for e in entries.continue_entries(Library(kodi))] == [112, 213]


# ==================== The other rows ====================

def test_unwatched_and_again_stay_the_same_all_day():
    kodi = Kodi(movies=[film(i, playcount=i % 2) for i in range(1, 61)] + [film(99, resume={"position": 5, "total": 9})],
                shows=[dict(show(1), watchedepisodes=9), show(2)])
    library = Library(kodi)
    first = [e["dbid"] for e in homerows.unwatched_entries(library, day="2026-01-01")]
    assert len(first) == homerows.LIMIT and all(i % 2 == 0 for i in first)
    kodi.lists["GetMovies"] = ("movies", [m for m in kodi.lists["GetMovies"][1] if m["movieid"] != first[3]])
    later = [e["dbid"] for e in homerows.unwatched_entries(library, day="2026-01-01")]
    assert later[:19] == first[:3] + first[4:]
    assert first != [e["dbid"] for e in homerows.unwatched_entries(library, day="2026-01-02")]
    again = [(e["mediatype"], e["dbid"]) for d in range(1, 9) for e in homerows.again_entries(library, day="2026-01-0%d" % d)]
    assert ("tvshow", 1) in again and ("tvshow", 2) not in again
    assert all(i % 2 for kind, i in again if kind == "movie")


def test_favourites():
    ep = episode(7, (2, 3), title="Ep", file="/s/7.mkv")
    films = [film(1), film(2), film(3, file="/f/a b.mkv")]
    kodi = Kodi(movies=films, shows=[show(7)], episodes=[ep], favourites=[
        page.favourite("episode", dict(ep, art={})),
        {"type": "window", "title": "Show 7", "window": "videos", "windowparameter": "videodb://tvshows/titles/7/"},
        page.favourite("movie", dict(films[0], art={})),
        {"type": "media", "title": "Film 1 again", "path": "/f/1.mkv"},
        {"type": "media", "title": "By file", "path": "/f/a b.mkv"},
        {"type": "media", "title": "By id", "path": "videodb://movies/titles/2"},
        {"type": "media", "title": "Gone", "path": "/f/404.mkv"},
        {"type": "window", "title": "Movies", "window": "videos", "windowparameter": "videodb://movies/titles/"},
        {"type": "script", "title": "Add-on", "path": "script.x"}])
    found = homerows.favourite_entries(Library(kodi))
    assert [(e["mediatype"], e["label"]) for e in found] == [
        ("episode", "Show 7"), ("tvshow", "Show 7"), ("movie", "Film 1"), ("movie", "Film 3"), ("movie", "Film 2")]
    assert homerows.favourite_entries(Library(Kodi())) == []


@pytest.mark.parametrize("address, expected", [
    ("videodb://tvshows/titles/5/", ("tvshow", {"id": 5})),
    ("videodb://tvshows/titles/5/2/", None),
    ("videodb://tvshows/titles/5/2/77", ("episode", {"id": 77})),
    ("videodb://movies/titles/12?x=1", ("movie", {"id": 12})),
    ("videodb://movies/genres/3/", None),
    ("videodb://movies/genres/3/12", ("movie", {"id": 12})),
    ("videodb://movies/sets/3/", None),
    ("videodb://movies/titles/?hm=page&xsp=broken", None),
    ("", None)])
def test_favourite_addresses(address, expected):
    assert homerows.favourite_target({"type": "window", "windowparameter": address}) == expected


def test_fingerprint_notices_what_a_card_shows():
    library = Library(Kodi(movies=[film(1)]))
    one = homerows.fingerprint_of("action=genre&genre=Drama&loop=6", library)
    assert one and one == homerows.fingerprint_of("action=genre&genre=Drama&loop=6", library)
    assert one != homerows.fingerprint_of("action=genre&genre=Drama", Library(Kodi(movies=[film(1, playcount=1)])))
    assert homerows.fingerprint_of("action=genre&genre=Crime", library) == ""
