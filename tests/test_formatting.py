import datetime

import pytest

from resources.lib import formatting as f


def item(**values):
    return values


@pytest.mark.parametrize("seconds, expected", [
    (0, ""), (None, ""), (-5, ""), (20, "1 min"), (48 * 60, "48 min"), (59 * 60 + 29, "59 min"),
    (59 * 60 + 30, "1 h"), (3600, "1 h"), (3660, "1 h 1 min"), (112 * 60, "1 h 52 min"), (7200, "2 h"),
])
def test_duration(seconds, expected):
    assert f.duration(seconds) == expected


def movie(**values):
    base = dict(title="Saltwater Line", year=2026, runtime=112 * 60, genre=["Drama", "Family"],
                resume={"position": 112 * 60 * 57 // 100, "total": 112 * 60})
    base.update(values)
    return base


def test_movie_in_progress():
    assert f.movie_continue_lines(movie()) == ("2026 \u00b7 1 h 52 min \u00b7 Drama \u00b7 48 min left", "48 min left")


def test_movie_missing_everything():
    assert f.movie_continue_lines(item()) == ("", "")
    assert f.movie_lines(item(year=0, runtime=0, genre=[])) == ("", "")


def test_movie_zero_runtime_uses_resume_total():
    facts, sub = f.movie_continue_lines(movie(runtime=0, resume={"position": 600, "total": 1200}))
    assert facts == "2026 \u00b7 Drama \u00b7 10 min left"
    assert sub == "10 min left"


def test_time_left_over_an_hour_and_unstarted():
    assert f.time_left(movie(resume={"position": 2640, "total": 7500})) == "1 h 21 min left"
    assert f.time_left(movie(resume={"position": 0, "total": 0})) == ""


def test_episode_in_progress():
    episode = item(title="Points Failure", season=1, episode=3, runtime=3000,
                   resume={"position": 1920, "total": 3000})
    assert f.episode_continue_lines(episode, "Thriller") == (
        "S1 E3 \u00b7 Points Failure \u00b7 Thriller \u00b7 18 min left", "S1 E3 \u00b7 18 min left")


def test_episode_without_show_genre_and_specials():
    episode = item(title="Pilot", season=0, episode=1)
    assert f.episode_continue_lines(episode) == ("S0 E1 \u00b7 Pilot", "S0 E1")


def test_recent_movie():
    assert f.movie_lines(movie(title="Cold Meridian", runtime=118 * 60, genre=["Adventure"])) == (
        "2026 \u00b7 1 h 58 min \u00b7 Adventure", "2026 \u00b7 1 h 58 min")


@pytest.mark.parametrize("runtime, expected", [(3600, "2026 \u00b7 1 h"), (7200, "2026 \u00b7 2 h"), (0, "2026")])
def test_recent_movie_round_runtimes(runtime, expected):
    assert f.movie_lines(movie(runtime=runtime))[1] == expected


def show(total, watched, **values):
    return dict(dict(year=2026, genre=["Documentary"], episode=total, watchedepisodes=watched), **values)


def test_show_new_episodes():
    assert f.show_lines(show(6, 0), 1) == (
        "2026 \u00b7 1 season \u00b7 Documentary \u00b7 6 new episodes", "6 new episodes")
    assert f.show_lines(show(1, 0), 1)[1] == "1 new episode"


def test_show_next_episode():
    upcoming = item(season=2, episode=4)
    facts, sub = f.show_lines(show(12, 11, year=2025, genre=["Thriller"]), 2, upcoming)
    assert facts == "2025 \u00b7 2 seasons \u00b7 Thriller \u00b7 S2 E4"
    assert sub == "S2 E4"


def test_show_fully_watched_and_empty():
    assert f.show_lines(show(6, 6), 3) == (
        "2026 \u00b7 3 seasons \u00b7 Documentary \u00b7 All watched", "All watched")
    assert f.show_lines(show(0, 0, year=0, genre=[]), 0) == ("", "")


def test_show_search():
    assert f.show_search_lines(show(12, 3), 2) == ("2026 \u00b7 2 seasons \u00b7 Documentary", "2 seasons")
    assert f.show_search_lines(show(8, 0), 1)[1] == "1 season"


def test_next_episode_order_and_specials():
    episodes = [item(season=2, episode=1, playcount=0), item(season=0, episode=1, playcount=0),
                item(season=1, episode=2, playcount=0), item(season=1, episode=1, playcount=1)]
    assert f.next_episode(episodes) == episodes[2]
    assert f.next_episode([episodes[1]]) == episodes[1]
    assert f.next_episode([episodes[3]]) is None


def test_merge_continue_order_and_limit():
    movies = [item(n="a", lastplayed="2026-12-19 21:00:00"), item(n="never", lastplayed="")]
    episodes = [item(n="b", lastplayed="2026-12-24 22:00:00"), item(n="c", lastplayed="2026-12-18 09:00:00")]
    merged = f.merge_continue(movies, episodes)
    assert [(k, i["n"]) for k, i in merged] == [("episode", "b"), ("movie", "a"), ("episode", "c"), ("movie", "never")]
    assert [i["n"] for _, i in f.merge_continue(movies, episodes, limit=2)] == ["b", "a"]
    assert f.merge_continue([], []) == []


@pytest.mark.parametrize("hour, minute, twelve, full", [
    (0, 5, "12:05 am", "00:05"), (8, 42, "8:42 am", "08:42"),
    (12, 0, "12:00 pm", "12:00"), (20, 42, "8:42 pm", "20:42"),
])
def test_clock(hour, minute, twelve, full):
    assert f.clock_text(hour, minute) == twelve
    assert f.clock_text(hour, minute, True) == full


def test_region_formats_and_date():
    assert f.uses_24h("%H:%M:%S") and f.uses_24h("HH:mm:ss")
    assert not f.uses_24h("%I:%M:%S %p") and not f.uses_24h("h:mm:ss xx") and not f.uses_24h("")
    assert f.date_text(datetime.date(2026, 12, 26)) == "Sat 26 December"
