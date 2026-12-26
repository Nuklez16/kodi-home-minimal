"""Video library access over JSON-RPC. xbmc is only imported when really used."""
import json

from resources.lib import log

LIMIT = 20

MOVIE_PROPERTIES = ["title", "plot", "year", "runtime", "genre", "rating", "playcount",
                    "resume", "lastplayed", "dateadded", "file", "art"]
EPISODE_PROPERTIES = ["title", "plot", "runtime", "rating", "playcount", "resume",
                      "lastplayed", "dateadded", "file", "art", "season", "episode",
                      "showtitle", "tvshowid", "firstaired"]
SHOW_PROPERTIES = ["title", "plot", "year", "genre", "rating", "playcount", "episode",
                   "watchedepisodes", "lastplayed", "dateadded", "art"]
PAGE_PROPERTIES = {
    "movie": ["title", "file", "art", "playcount", "resume", "runtime", "year", "premiered", "lastplayed"],
    "episode": ["title", "file", "art", "playcount", "resume", "runtime", "showtitle", "season", "episode",
                "firstaired", "lastplayed"],
    "tvshow": ["title", "art", "playcount", "premiered", "lastplayed"],
}
METHOD_NAMES = {"movie": "Movie", "episode": "Episode", "tvshow": "TVShow"}

IN_PROGRESS = {"field": "inprogress", "operator": "true", "value": ""}
BY_LASTPLAYED = {"method": "lastplayed", "order": "descending"}
BY_DATEADDED = {"method": "dateadded", "order": "descending"}
BY_TITLE = {"method": "title", "order": "ascending", "ignorearticle": True}


def _kodi_rpc(method, params):
    import xbmc

    request = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    response = json.loads(xbmc.executeJSONRPC(json.dumps(request)))
    if "error" in response:
        log.warning("%s failed: %s" % (method, response["error"]))
        return {}
    return response.get("result") or {}


def _title_filter(query):
    return {"field": "title", "operator": "contains", "value": query}


class Library(object):
    def __init__(self, rpc=None):
        self._rpc = rpc or _kodi_rpc

    def _list(self, method, key, properties, sort, limit=None, filter_=None, **extra):
        params = dict(extra, properties=properties, sort=sort)
        if limit:
            params["limits"] = {"start": 0, "end": limit}
        if filter_:
            params["filter"] = filter_
        # Kodi leaves the key out altogether when nothing matches.
        return self._rpc(method, params).get(key) or []

    def in_progress_movies(self, limit=LIMIT):
        return self._list("VideoLibrary.GetMovies", "movies", MOVIE_PROPERTIES,
                          BY_LASTPLAYED, limit, IN_PROGRESS)

    def in_progress_episodes(self, limit=LIMIT):
        return self._list("VideoLibrary.GetEpisodes", "episodes", EPISODE_PROPERTIES,
                          BY_LASTPLAYED, limit, IN_PROGRESS)

    def recent_movies(self, limit=LIMIT):
        return self._list("VideoLibrary.GetMovies", "movies", MOVIE_PROPERTIES,
                          BY_DATEADDED, limit)

    def recent_shows(self, limit=LIMIT):
        # A show's dateadded in Kodi's database is that of its newest episode,
        # so this is "newest episode first" with one entry per show.
        return self._list("VideoLibrary.GetTVShows", "tvshows", SHOW_PROPERTIES,
                          BY_DATEADDED, limit)

    def search_movies(self, query):
        return self._list("VideoLibrary.GetMovies", "movies", MOVIE_PROPERTIES,
                          BY_TITLE, filter_=_title_filter(query))

    def search_shows(self, query):
        return self._list("VideoLibrary.GetTVShows", "tvshows", SHOW_PROPERTIES,
                          BY_TITLE, filter_=_title_filter(query))

    def show(self, tvshowid):
        if tvshowid is None or tvshowid < 0:
            return {}
        result = self._rpc("VideoLibrary.GetTVShowDetails",
                           {"tvshowid": tvshowid, "properties": SHOW_PROPERTIES})
        return result.get("tvshowdetails") or {}

    def season_count(self, tvshowid):
        """Number of seasons, not counting specials unless there is nothing else."""
        seasons = self._rpc("VideoLibrary.GetSeasons",
                            {"tvshowid": tvshowid, "properties": ["season"]}).get("seasons") or []
        regular = [s for s in seasons if s.get("season", 0) > 0]
        return len(regular) or len(seasons)

    def episodes(self, tvshowid):
        return self._rpc("VideoLibrary.GetEpisodes",
                         {"tvshowid": tvshowid,
                          "properties": ["season", "episode", "playcount"]}).get("episodes") or []

    def show_episodes(self, tvshowid):
        """All episodes of a show with what its page needs to know of them."""
        return self._rpc("VideoLibrary.GetEpisodes",
                         {"tvshowid": tvshowid,
                          "properties": ["season", "episode", "playcount", "resume", "runtime",
                                         "lastplayed"]}).get("episodes") or []

    def play_episode(self, episodeid):
        """Play an episode, from where it was left if it was."""
        self._rpc("Player.Open", {"item": {"episodeid": episodeid}, "options": {"resume": True}})

    def titles_with_genres(self, kind):
        """[(id, [genre, ...])] of all films ("movie") or shows ("tvshow"), the newest first."""
        method, key = {"movie": ("VideoLibrary.GetMovies", "movies"),
                       "tvshow": ("VideoLibrary.GetTVShows", "tvshows")}[kind]
        return [(item[kind + "id"], item.get("genre") or [])
                for item in self._list(method, key, ["genre"], BY_DATEADDED)]

    def genres(self, kind):
        return self._rpc("VideoLibrary.GetGenres", {"type": kind}).get("genres") or []

    def _details(self, kind, title_id, properties):
        result = self._rpc("VideoLibrary.Get%sDetails" % METHOD_NAMES[kind],
                           {kind + "id": title_id, "properties": properties})
        return result.get(kind + "details") or {}

    def art(self, kind, title_id):
        return self._details(kind, title_id, ["art"]).get("art") or {}

    def page_details(self, kind, title_id):
        """What the buttons of the information page need to know."""
        return self._details(kind, title_id, PAGE_PROPERTIES[kind])

    def set_details(self, kind, title_id, values):
        self._rpc("VideoLibrary.Set%sDetails" % METHOD_NAMES[kind], dict(values, **{kind + "id": title_id}))

    def favourites(self):
        return self._rpc("Favourites.GetFavourites",
                         {"properties": ["path", "window", "windowparameter", "thumbnail"]}).get("favourites") or []

    def toggle_favourite(self, entry):
        """Kodi has one call for both: it takes away what is already there."""
        self._rpc("Favourites.AddFavourite", {key: value for key, value in entry.items() if value})
