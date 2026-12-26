"""Turn library records into plain listing entries (no xbmc imports)."""
from resources.lib import formatting


def _art(**values):
    return {key: value for key, value in values.items() if value}


def movie_entry(movie, lines):
    art = movie.get("art") or {}
    poster = art.get("poster") or art.get("thumb")
    facts, sub = lines
    return {
        "mediatype": "movie",
        "dbid": movie.get("movieid"),
        "label": movie.get("title") or movie.get("label") or "",
        "title": movie.get("title") or movie.get("label") or "",
        "url": movie.get("file") or "",
        "is_folder": False,
        "facts": facts,
        "sub": sub,
        "art": _art(poster=poster, fanart=art.get("fanart"), thumb=art.get("thumb") or poster),
        "record": movie,
    }


def episode_entry(episode, lines, show=None):
    show = show or {}
    art = episode.get("art") or {}
    show_art = show.get("art") or {}
    poster = art.get("tvshow.poster") or show_art.get("poster") or art.get("season.poster")
    fanart = art.get("tvshow.fanart") or show_art.get("fanart") or art.get("fanart")
    show_title = episode.get("showtitle") or show.get("title") or ""
    title = episode.get("title") or episode.get("label") or ""
    facts, sub = lines
    record = dict(episode, genre=show.get("genre") or [])
    aired = episode.get("firstaired") or ""
    if aired[:4].isdigit():
        record["year"] = int(aired[:4])
    return {
        "mediatype": "episode",
        "dbid": episode.get("episodeid"),
        "label": show_title or title,
        "title": title,
        "tvshowtitle": show_title,
        "url": episode.get("file") or "",
        "is_folder": False,
        "facts": facts,
        "sub": sub,
        "art": _art(poster=poster, fanart=fanart, thumb=art.get("thumb") or fanart),
        "record": record,
    }


def show_entry(show, lines):
    art = show.get("art") or {}
    poster = art.get("poster") or art.get("thumb")
    facts, sub = lines
    title = show.get("title") or show.get("label") or ""
    return {
        "mediatype": "tvshow",
        "dbid": show.get("tvshowid"),
        "label": title,
        "title": title,
        "tvshowtitle": title,
        "url": "videodb://tvshows/titles/%d/" % show["tvshowid"],
        "is_folder": True,
        "facts": facts,
        "sub": sub,
        "art": _art(poster=poster, fanart=art.get("fanart"), thumb=art.get("thumb") or poster),
        "record": show,
    }


def next_episodes(library, started):
    """The next episode of the shows somebody is following, with details, and these shows by their id.

    lastplayed is that of the show: when its last episode was watched. Three requests, however many shows there are.
    """
    shows = {show["tvshowid"]: show for show in library.followed_shows()}
    if not shows:
        return [], {}
    unwatched = library.unwatched_episodes([show.get("title") or "" for show in shows.values()])
    chosen = formatting.up_next(list(shows.values()), unwatched, started)
    if not chosen:
        return [], shows
    ids = {episode["episodeid"] for episode in chosen.values()}
    found = [dict(episode, lastplayed=shows[episode["tvshowid"]].get("lastplayed") or "", up_next=True)
             for episode in library.episodes_named(list(chosen.values())) if episode["episodeid"] in ids]
    return found, shows


def continue_entries(library, strings=None, up_next=True):
    """What was left half way and, with up_next, the next episodes. One entry for each show."""
    started = formatting.one_per_show(library.in_progress_episodes())
    upcoming, shows = next_episodes(library, started) if up_next else ([], {})
    another = {episode["tvshowid"] for episode in upcoming}
    started = [episode for episode in started if episode.get("tvshowid") not in another]
    merged = formatting.merge_continue(library.in_progress_movies(), started + upcoming)
    result = []
    for kind, item in merged:
        if kind == "movie":
            result.append(movie_entry(item, formatting.movie_continue_lines(item, strings)))
            continue
        tvshowid = item.get("tvshowid", -1)
        if tvshowid not in shows:
            shows[tvshowid] = library.show(tvshowid)
        show = shows[tvshowid]
        write = formatting.up_next_lines if item.get("up_next") else formatting.episode_continue_lines
        lines = write(item, formatting.first_genre(show), strings)
        result.append(episode_entry(item, lines, show))
    return result


def recent_movie_entries(library, strings=None):
    return [movie_entry(m, formatting.movie_lines(m, strings)) for m in library.recent_movies()]


def recent_show_entries(library, strings=None):
    result = []
    for show in library.recent_shows():
        tvshowid = show["tvshowid"]
        upcoming = None
        if 0 < (show.get("watchedepisodes") or 0) < (show.get("episode") or 0):
            upcoming = formatting.next_episode(library.episodes(tvshowid))
        lines = formatting.show_lines(show, library.season_count(tvshowid), upcoming, strings)
        result.append(show_entry(show, lines))
    return result


def with_copies(found, fits):
    """Add copies of the first entries at the end, so that a row of the home screen can go round.

    fits: how many cards the row shows, None for no copies. A row with no more than that needs none.
    "loop" of a copy is the place of the entry it copies. The skin leaves a copy as soon as it can, which
    takes half a second; three screenfuls keep a row going that long while a key is held down. When a row loads again Kodi finds the focused
    card by its path, so a copy has another one.
    """
    fits = int(fits) if (fits or "").isdigit() else 0
    found = [entry for entry in found if entry["url"]]  # listing.py skips the others, "loop" must not count them
    if not fits or len(found) <= fits:
        return found
    copies = []
    for i in range(3 * fits):
        place = i % len(found)
        copies.append(dict(found[place], loop=place, url=_other_path(found[place], i), file=found[place]["url"]))
    return found + copies


def _other_path(entry, i):
    if entry["is_folder"]:
        return "%s?copy=%d" % (entry["url"], i)
    if entry["mediatype"] == "movie":
        return "videodb://movies/titles/%s?copy=%d" % (entry["dbid"], i)
    record = entry["record"]
    return "videodb://tvshows/titles/%s/%s/%s?copy=%d" % (
        record.get("tvshowid"), record.get("season"), entry["dbid"], i)


def search_entries(library, query, strings=None):
    result = [movie_entry(m, formatting.movie_lines(m, strings))
              for m in library.search_movies(query)]
    for show in library.search_shows(query):
        lines = formatting.show_search_lines(show, library.season_count(show["tvshowid"]), strings)
        result.append(show_entry(show, lines))
    return result
