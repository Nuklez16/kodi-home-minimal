"""The rows of the home screen: which there are, in which order, and what is in them (no xbmc imports).

The skin has a list for every row, 501 to 508 (rows.py). The first row in use is always in 501, whatever is in it.
The order and which rows are on are kept in the skin's text HomeRows: names from the top down, with a "-" before
those that are off: "continue|recent_shows|-favourites|...".
"""
import datetime
import hashlib
import json
from urllib.parse import parse_qsl, quote, unquote

from resources.lib import entries, formatting

ROWS = (
    # (name, on as long as nothing was chosen)
    ("continue", True),
    ("recent_shows", True),
    ("recent_movies", True),
    ("favourites", True),
    ("unwatched", True),
    ("again", True),
    ("genre1", False),  # the genre with the most films, and the one after it
    ("genre2", False),
)
NAMES = tuple(name for name, _ in ROWS)
GENRES = ("genre1", "genre2")
LIMIT = 20
FITS = 6  # cards on the screen, see entries.with_copies
CONTENT = {"recent_shows": "tvshows", "recent_movies": "movies", "unwatched": "movies", "genre": "movies"}


# ==================== Which rows, and their order ====================

def parse(text):
    """[(name, on)] of all rows from the skin's text. Names it does not know are left out, missing ones go last."""
    found = []
    for word in (text or "").split("|"):
        word = word.strip()
        name = word.lstrip("-")
        if name in NAMES and name not in [known for known, _ in found]:
            found.append((name, not word.startswith("-")))
    return found + [row for row in ROWS if row[0] not in [known for known, _ in found]]


def text(layout):
    return "|".join(name if on else "-" + name for name, on in layout)


def toggled(layout, place):
    return [(name, on != (i == place)) for i, (name, on) in enumerate(layout)]


def moved(layout, place, step):
    """The row at this place one up (-1) or down (1). At an end it stays."""
    other = place + step
    if not (0 <= place < len(layout) and 0 <= other < len(layout)):
        return layout
    layout = list(layout)
    layout[place], layout[other] = layout[other], layout[place]
    return layout


def largest_genres(titles):
    """Names of the genres with the most films. titles: [(id, [genre, ...])]"""
    count = {}
    for _, names in titles:
        for name in names:
            count[name] = count.get(name, 0) + 1
    return sorted(count, key=lambda name: (-count[name], name))[:len(GENRES)]


def query(name, genres, up_next=True, wrap=True, day=""):
    """What the skin asks the add-on for, "action=continue&loop=6", or "" when the row has nothing to show."""
    parts = [("action", name)]
    if name == "continue":
        parts.append(("next", "1" if up_next else "0"))
    elif name in GENRES:
        place = GENRES.index(name)
        if place >= len(genres):
            return ""
        parts = [("action", "genre"), ("genre", genres[place])]
    elif name in ("unwatched", "again"):
        parts.append(("day", day))
    if wrap:
        parts.append(("loop", FITS))
    return "&".join("%s=%s" % (key, quote(str(value), safe="")) for key, value in parts)


# ==================== What is in a row ====================

def build(params, library, strings=None):
    """Entries of the row that query() describes."""
    action = params.get("action")
    if action == "continue":
        found = entries.continue_entries(library, strings, params.get("next") != "0")
    elif action == "recent_shows":
        found = entries.recent_show_entries(library, strings)
    elif action == "recent_movies":
        found = entries.recent_movie_entries(library, strings)
    elif action == "favourites":
        found = favourite_entries(library, strings)
    elif action == "unwatched":
        found = unwatched_entries(library, strings, params.get("day"))
    elif action == "again":
        found = again_entries(library, strings, params.get("day"))
    elif action == "genre":
        found = [entries.movie_entry(movie, formatting.movie_lines(movie, strings))
                 for movie in library.movies_of_genre(params.get("genre") or "")]
    else:
        return None
    return entries.with_copies(found, params.get("loop"))


def fingerprint(found):
    """Changes when a row would look different or lead somewhere else. "" for an empty row."""
    found = [entry for entry in found if entry["url"]]
    if not found:
        return ""
    return hashlib.md5(json.dumps(found, sort_keys=True, default=str).encode()).hexdigest()


def fingerprint_of(asked, library, strings=None):
    return fingerprint(build(dict(parse_qsl(asked)), library, strings) or [])


def shuffled(items, day, key):
    """In an order that is random but the same all day. Taking an item away does not move the others."""
    day = day or datetime.date.today().isoformat()
    return sorted(items, key=lambda item: hashlib.md5(("%s-%s" % (day, key(item))).encode()).hexdigest())


def unwatched_entries(library, strings=None, day=None):
    """Films nobody has started, a different choice every day."""
    films = [film for film in library.film_names(False) if not formatting.resume_times(film)[0]]
    chosen = shuffled(films, day, lambda film: film["movieid"])[:LIMIT]
    return _movies(library, chosen, strings)


def again_entries(library, strings=None, day=None):
    """Watched films, and shows with all of their episodes watched, a different choice every day."""
    films = [("movie", film["movieid"], film) for film in library.film_names(True)]
    shows = [("tvshow", show["tvshowid"], show) for show in library.show_names()
             if 0 < (show.get("episode") or 0) <= (show.get("watchedepisodes") or 0)]
    chosen = shuffled(films + shows, day, lambda item: item[:2])[:LIMIT]
    by_id = {("movie", entry["dbid"]): entry
             for entry in _movies(library, [record for kind, _, record in chosen if kind == "movie"], strings)}
    by_id.update((("tvshow", entry["dbid"]), entry)
                 for entry in _shows(library, [record for kind, _, record in chosen if kind == "tvshow"], strings))
    return [by_id[item[:2]] for item in chosen if item[:2] in by_id]


def _movies(library, wanted, strings):
    """Entries of these films in this order. wanted: records with movieid, title and year."""
    found = {movie["movieid"]: movie for movie in library.films_named(wanted)}
    return [entries.movie_entry(found[movie["movieid"]], formatting.movie_lines(found[movie["movieid"]], strings))
            for movie in wanted if movie["movieid"] in found]


def _show(library, show, strings):
    tvshowid = show["tvshowid"]
    upcoming = None
    if 0 < (show.get("watchedepisodes") or 0) < (show.get("episode") or 0):
        upcoming = formatting.next_episode(library.episodes(tvshowid))
    return entries.show_entry(show, formatting.show_lines(show, library.season_count(tvshowid), upcoming, strings))


def _shows(library, wanted, strings):
    found = {show["tvshowid"]: show for show in library.shows_named([show["title"] for show in wanted])}
    return [_show(library, found[show["tvshowid"]], strings) for show in wanted if show["tvshowid"] in found]


# ==================== Favourites ====================

def favourite_target(favourite):
    """What a favourite of Kodi leads to, None when it is not one film, show or episode.

    ("movie", {"title", "year"}), ("episode", {"showtitle", "season", "episode"}): made by the Favourite button of the
    skin, see page_address in page.py. ("movie", {"id"}), ("tvshow", {"id"}), ("episode", {"id"}): an address in the
    library. ("file", {"file"}): a video file, which can be a film or an episode.
    """
    address = favourite.get("windowparameter") or favourite.get("path") or ""
    place, _, options = address.partition("?")
    if "hm=page" in options:
        return _page_target(dict(parse_qsl(options)).get("xsp") or "")
    parts = [part for part in place.partition("://")[2].split("/") if part]
    if place.startswith("videodb://"):
        numbers = [int(part) for part in parts if part.isdigit()]
        if parts[:2] == ["tvshows", "titles"] and len(parts) == 3 and numbers:
            return "tvshow", {"id": numbers[0]}
        if parts[:2] == ["tvshows", "titles"] and len(parts) == 5 and len(numbers) == 3:
            return "episode", {"id": numbers[2]}
        if parts[:1] == ["episodes"] and len(parts) == 2 and numbers:
            return "episode", {"id": numbers[0]}
        if parts[:1] == ["movies"] and len(parts) in (2, 3, 4) and parts[-1].isdigit() and parts[1:2] != ["sets"]:
            # movies/genres/5 is a list of films, movies/genres/5/12 a film
            if parts[1] == "titles" or len(parts) == 4 or len(parts) == 2:
                return "movie", {"id": numbers[-1]}
        return None
    if favourite.get("type") == "media" and place and not place.endswith("/"):
        return "file", {"file": address}
    return None


def _page_target(rules):
    try:
        found = {rule["field"]: rule["value"][0] for rule in json.loads(rules)["rules"]["and"]}
        if "tvshow" in found:
            return "episode", {"showtitle": found["tvshow"], "season": int(found["season"]),
                               "episode": int(found["episode"])}
        return "movie", {"title": found["title"], "year": int(found.get("year") or 0)}
    except (KeyError, IndexError, TypeError, ValueError):
        return None


def _file_name(address):
    return unquote(address) if "://" in address and "%" in address else address


def favourite_entries(library, strings=None):
    """Kodi's favourites that are films, shows or episodes, in Kodi's order and each once."""
    targets = [target for target in (favourite_target(item) for item in library.favourites()) if target]
    if not targets:
        return []
    named = [what for kind, what in targets if kind == "movie" and "title" in what]
    files = [what["file"] for kind, what in targets if kind == "file"]
    movies = library.films_named(named, files) if named or files else []
    places = [what for kind, what in targets if kind == "episode" and "showtitle" in what]
    episodes = library.episodes_named(places, files) if places or files else []

    def movie(what):
        if "id" in what:
            return library.record_of("movie", what["id"])
        return next((film for film in movies if film.get("title") == what["title"]
                     and (not what["year"] or film.get("year") == what["year"])), None)

    def episode(what):
        if "id" in what:
            return library.record_of("episode", what["id"])
        return next((item for item in episodes if item.get("showtitle") == what["showtitle"]
                     and (item.get("season"), item.get("episode")) == (what["season"], what["episode"])), None)

    def by_file(found, what):
        names = (what["file"], _file_name(what["file"]))
        return next((item for item in found if item.get("file") in names), None)

    result, seen = [], set()
    for kind, what in targets:
        entry = None
        if kind in ("movie", "file"):
            record = movie(what) if kind == "movie" else by_file(movies, what)
            if record:
                entry = entries.movie_entry(record, formatting.movie_lines(record, strings))
        if kind in ("episode", "file") and not entry:
            record = episode(what) if kind == "episode" else by_file(episodes, what)
            if record:
                show = library.show(record.get("tvshowid", -1))
                entry = entries.episode_entry(
                    record, formatting.episode_lines(record, formatting.first_genre(show), strings), show)
        if kind == "tvshow":
            record = library.show(what["id"])
            entry = _show(library, record, strings) if record else None
        if entry and (entry["mediatype"], entry["dbid"]) not in seen:
            seen.add((entry["mediatype"], entry["dbid"]))
            result.append(entry)
    return result
