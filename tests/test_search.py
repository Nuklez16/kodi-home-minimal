"""Matching, ranking and recent searches of the search page."""
from resources.lib import search


def test_normalise_drops_case_accents_and_punctuation():
    assert search.normalise("The Élan: Schindler's") == "the elan schindlers"
    assert search.normalise("Søren Łódź & Æon") == "soren lodz aeon"
    assert search.normalise("  WALL·E ") == "wall e"
    assert search.normalise(None) == ""


def test_score_ranks_word_beginnings_above_the_middle():
    scores = [search.score("star", name) for name in ("star", "star wars", "lone star", "mustard")]
    assert scores == [search.EXACT, search.START, search.WORDS, search.INSIDE]


def test_score_needs_every_word():
    assert search.score("wars st", "star wars") == search.WORDS
    assert search.score("star trek", "star wars") is None
    assert search.score("", "star wars") is None


def test_one_letter_only_matches_beginnings():
    assert search.score("a", "star") is None
    assert search.score("s", "star") == search.START


def test_rank_orders_by_match_then_name():
    records = [(1, ("mustard",), ("mustard",)), (2, ("lone star",), ("lone star",)),
               (3, ("zed", "star of zed"), ("zed",)), (4, ("star",), ("star",))]
    assert search.rank("star", records) == [4, 3, 2, 1]


def _index():
    movies = [{"movieid": 1, "title": "The Zebra", "originaltitle": "Le Zèbre", "year": 2000,
               "cast": [{"name": "Zoë Ray", "thumbnail": "z.jpg"}], "director": ["Ann Lee"]},
              {"movieid": 2, "title": "Apple", "cast": [{"name": "Zoe Ray"}]}]
    shows = [{"tvshowid": 7, "title": "Harbour", "cast": []}]
    episodes = [{"episodeid": 70, "title": "Zebra crossing", "showtitle": "Harbour", "season": 1, "episode": 2,
                 "tvshowid": 7, "director": ["Ann Lee"]}]
    return search.Index(movies, shows, episodes)


def test_index_groups_titles_episodes_and_people():
    index = _index()
    found = index.search("zebre")
    assert found["movies"] == [1] and found["episodes"] == []
    found = index.search("Ze")
    assert found["movies"] == [1] and found["episodes"] == [70] and found["tvshows"] == []
    assert index.search("zoe")["people"] == ["zoe ray"]
    assert index.search(" ") == {"movies": [], "tvshows": [], "episodes": [], "people": []}


def test_person_titles_are_films_then_shows_each_once():
    index = _index()
    assert index.titles_of("zoe ray") == [("movie", 2), ("movie", 1)]
    assert index.titles_of("ann lee") == [("movie", 1), ("tvshow", 7)]
    assert index.titles_of("nobody") == []


def test_recent_keeps_the_newest_eight_without_repeats(tmp_path):
    recent = search.Recent(str(tmp_path / "data" / "search.json"))
    assert recent.load() == []
    for number in range(10):
        recent.add("query %d" % number)
    recent.add("QUERY  5")
    stored = recent.load()
    assert len(stored) == 8
    assert stored[:2] == ["QUERY 5", "query 9"]
    assert "query 5" not in stored
    recent.add("  ! ")
    assert recent.load() == stored
    recent.clear()
    assert recent.load() == []


def test_recent_survives_a_broken_file(tmp_path):
    path = tmp_path / "search.json"
    for text in ("{", "[]", '{"recent": [1, "", "ok"]}'):
        path.write_text(text)
        assert search.Recent(str(path)).load() in ([], ["ok"])


def test_typed():
    assert search.typed("a", "key.b") == "ab"
    assert search.typed("a", "space") == "a "
    assert search.typed("a ", "space") == "a "
    assert search.typed("", "space") == ""
    assert search.typed("ab", "delete") == "a"
    assert search.typed("ab", "clearquery") == ""
    assert len(search.typed("x" * 60, "key.y")) == 60
