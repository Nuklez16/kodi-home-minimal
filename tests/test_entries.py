"""Route logic against a fake JSON-RPC layer."""
from resources.lib import entries
from resources.lib.library import Library


class FakeRpc(object):
    def __init__(self, **results):
        self.results = results
        self.calls = []

    def __call__(self, method, params):
        self.calls.append((method, params))
        result = self.results.get(method.split(".")[1], {})
        return result(params) if callable(result) else result


def test_empty_library():
    library = Library(FakeRpc())
    assert entries.continue_entries(library) == []
    assert entries.recent_show_entries(library) == []
    assert entries.recent_movie_entries(library) == []
    assert entries.search_entries(library, "x") == []


def test_continue_merges_and_uses_show_art_and_genre():
    rpc = FakeRpc(
        GetMovies={"movies": [{"movieid": 1, "title": "Film", "file": "/f.mp4",
                               "lastplayed": "2026-12-19 00:00:00", "art": {"poster": "mp"}}]},
        GetEpisodes={"episodes": [
            {"episodeid": i, "tvshowid": 7, "showtitle": "Show", "title": "Ep %d" % i, "season": 1,
             "episode": i, "file": "/e%d.mp4" % i, "lastplayed": "2026-12-2%d 00:00:00" % i,
             "art": {"thumb": "et", "tvshow.poster": "sp", "tvshow.fanart": "sf"}} for i in (1, 2)]},
        GetTVShowDetails={"tvshowdetails": {"title": "Show", "genre": ["Crime"]}})
    result = entries.continue_entries(Library(rpc))
    assert [e["label"] for e in result] == ["Show", "Film"]  # one episode of a show
    assert [e["title"] for e in result] == ["Ep 2", "Film"]
    assert result[0]["art"] == {"poster": "sp", "fanart": "sf", "thumb": "et"}
    assert result[0]["facts"] == "S1 E2 \u00b7 Ep 2 \u00b7 Crime"
    assert result[1]["art"] == {"poster": "mp", "thumb": "mp"}
    assert [m for m, _ in rpc.calls].count("VideoLibrary.GetTVShowDetails") == 1
    movies_call = rpc.calls[0][1]
    assert movies_call["filter"] == {"field": "inprogress", "operator": "true", "value": ""}
    assert movies_call["limits"] == {"start": 0, "end": 20}


def test_episode_with_missing_show_and_art():
    rpc = FakeRpc(GetEpisodes={"episodes": [{"episodeid": 1, "tvshowid": -1, "title": "Orphan", "file": "/o.mp4"}]})
    (entry,) = entries.continue_entries(Library(rpc))
    assert entry["label"] == "Orphan"
    assert entry["art"] == {}


def test_recent_shows():
    rpc = FakeRpc(
        GetTVShows={"tvshows": [
            {"tvshowid": 2, "title": "New", "year": 2026, "episode": 6, "watchedepisodes": 0},
            {"tvshowid": 3, "title": "Partly", "year": 2025, "episode": 2, "watchedepisodes": 1}]},
        GetSeasons={"seasons": [{"season": 0}, {"season": 1}]},
        GetEpisodes={"episodes": [{"season": 1, "episode": 1, "playcount": 1},
                                  {"season": 1, "episode": 2, "playcount": 0}]})
    result = entries.recent_show_entries(Library(rpc))
    assert [(e["label"], e["sub"]) for e in result] == [("New", "6 new episodes"), ("Partly", "S1 E2")]
    assert result[0]["url"] == "videodb://tvshows/titles/2/"
    assert result[0]["facts"] == "2026 \u00b7 1 season \u00b7 6 new episodes"
    assert result[0]["is_folder"]
    assert rpc.calls[0][1]["sort"] == {"method": "dateadded", "order": "descending"}


def test_search_movies_then_shows():
    rpc = FakeRpc(GetMovies={"movies": [{"movieid": 1, "title": "A", "year": 2026, "runtime": 7080, "file": "/a"}]},
                  GetTVShows={"tvshows": [{"tvshowid": 4, "title": "B"}]},
                  GetSeasons={"seasons": [{"season": 1}, {"season": 2}]})
    result = entries.search_entries(Library(rpc), "a")
    assert [(e["mediatype"], e["sub"]) for e in result] == [
        ("movie", "2026 \u00b7 1 h 58 min"), ("tvshow", "2 seasons")]
    assert rpc.calls[0][1]["filter"] == {"field": "title", "operator": "contains", "value": "a"}


def _movies(count):
    return [entries.movie_entry({"movieid": i, "title": "M%d" % i, "file": "/%d.mkv" % i}, ("", ""))
            for i in range(count)]


def test_copies_only_for_a_row_that_does_not_fit():
    six = _movies(6)
    assert entries.with_copies(six, "6") == six
    assert entries.with_copies(_movies(20), None) == _movies(20)
    assert entries.with_copies(_movies(20), "x") == _movies(20)
    assert entries.with_copies([], "6") == []


def test_copies_go_on_with_the_first_entries():
    row = entries.with_copies(_movies(7), "6")
    assert row[:7] == _movies(7)
    copies = row[7:]
    assert [c["loop"] for c in copies] == [i % 7 for i in range(18)]
    assert [c["label"] for c in copies] == ["M%d" % (i % 7) for i in range(18)]
    assert copies[8]["file"] == "/1.mkv"
    assert len({entry["url"] for entry in row}) == len(row)  # Kodi finds the focused card by its path


def test_copies_leave_out_what_the_listing_leaves_out():
    broken = dict(_movies(1)[0], url="")
    row = entries.with_copies([broken] + _movies(8), "6")
    assert [entry["label"] for entry in row[:8]] == ["M%d" % i for i in range(8)]
    assert row[8]["loop"] == 0 and row[8]["label"] == "M0"
