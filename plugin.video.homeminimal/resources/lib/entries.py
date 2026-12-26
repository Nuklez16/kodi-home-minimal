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


def continue_entries(library, strings=None):
    merged = formatting.merge_continue(library.in_progress_movies(),
                                       library.in_progress_episodes())
    shows = {}
    result = []
    for kind, item in merged:
        if kind == "movie":
            result.append(movie_entry(item, formatting.movie_continue_lines(item, strings)))
            continue
        tvshowid = item.get("tvshowid", -1)
        if tvshowid not in shows:
            shows[tvshowid] = library.show(tvshowid)
        show = shows[tvshowid]
        lines = formatting.episode_continue_lines(item, formatting.first_genre(show), strings)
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


def search_entries(library, query, strings=None):
    result = [movie_entry(m, formatting.movie_lines(m, strings))
              for m in library.search_movies(query)]
    for show in library.search_shows(query):
        lines = formatting.show_search_lines(show, library.season_count(show["tvshowid"]), strings)
        result.append(show_entry(show, lines))
    return result
