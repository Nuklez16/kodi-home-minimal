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
QUEUE_PROPERTIES = ["title", "season", "episode", "tvshowid", "file"]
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


def _rule(field, *values, **options):
    return {"field": field, "operator": options.get("operator", "is"), "value": [str(value) for value in values]}


def _file_rules(files):
    return [_rule("filename", address.replace("\\", "/").rsplit("/", 1)[-1]) for address in files]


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

    def everything(self, kind, properties):
        """All films ("movie"), shows ("tvshow") or episodes with these properties, for the search page."""
        method, key = {"movie": ("VideoLibrary.GetMovies", "movies"),
                       "tvshow": ("VideoLibrary.GetTVShows", "tvshows"),
                       "episode": ("VideoLibrary.GetEpisodes", "episodes")}[kind]
        return self._rpc(method, {"properties": properties}).get(key) or []

    def record(self, kind, title_id, properties):
        return self._details(kind, title_id, properties)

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

    # ---- rows of the home screen, see homerows.py. "Named" ones are asked for in one request, not one by one ----

    def followed_shows(self, limit=LIMIT):
        """Shows that were begun but not finished, the last played first."""
        shows = self._list("VideoLibrary.GetTVShows", "tvshows", SHOW_PROPERTIES, BY_LASTPLAYED, limit, IN_PROGRESS)
        return [show for show in shows if 0 < (show.get("watchedepisodes") or 0) < (show.get("episode") or 0)]

    def unwatched_episodes(self, titles):
        """The unwatched episodes of the shows with these titles, without details."""
        return self._list("VideoLibrary.GetEpisodes", "episodes",
                          ["season", "episode", "playcount", "tvshowid", "showtitle", "resume"], BY_TITLE,
                          filter_={"and": [_rule("playcount", 0), _rule("tvshow", *titles)]})

    def episodes_named(self, places, files=()):
        """Episodes by "showtitle", "season" and "episode", or by file. Can contain others too."""
        rules = [{"and": [_rule("tvshow", place["showtitle"]), _rule("season", place["season"]),
                          _rule("episode", place["episode"])]} for place in places]
        return self._list("VideoLibrary.GetEpisodes", "episodes", EPISODE_PROPERTIES, BY_TITLE,
                          filter_={"or": rules + _file_rules(files)})

    def films_named(self, films, files=()):
        """Films by "title" and "year", or by file. Can contain others too."""
        rules = [{"and": [_rule("title", film["title"])] + ([_rule("year", film["year"])] if film.get("year") else [])}
                 for film in films]
        if not rules and not files:
            return []
        return self._list("VideoLibrary.GetMovies", "movies", MOVIE_PROPERTIES, BY_TITLE,
                          filter_={"or": rules + _file_rules(files)})

    def shows_named(self, titles):
        if not titles:
            return []
        return self._list("VideoLibrary.GetTVShows", "tvshows", SHOW_PROPERTIES, BY_TITLE,
                          filter_=_rule("title", *titles))

    def film_names(self, watched):
        """All watched films, or all others."""
        return self._list("VideoLibrary.GetMovies", "movies", ["title", "year", "resume"], BY_TITLE,
                          filter_=_rule("playcount", 0, operator="greaterthan" if watched else "is"))

    def show_names(self):
        return self._list("VideoLibrary.GetTVShows", "tvshows", ["title", "episode", "watchedepisodes"], BY_TITLE)

    def movies_of_genre(self, genre, limit=LIMIT):
        return self._list("VideoLibrary.GetMovies", "movies", MOVIE_PROPERTIES, BY_DATEADDED, limit,
                          _rule("genre", genre))

    def record_of(self, kind, title_id):
        """A film or an episode with everything a card needs."""
        return self._details(kind, title_id, {"movie": MOVIE_PROPERTIES, "episode": EPISODE_PROPERTIES}[kind])

    def favourites(self):
        return self._rpc("Favourites.GetFavourites",
                         {"properties": ["path", "window", "windowparameter", "thumbnail"]}).get("favourites") or []

    def toggle_favourite(self, entry):
        """Kodi has one call for both: it takes away what is already there."""
        self._rpc("Favourites.AddFavourite", {key: value for key, value in entry.items() if value})

    # ---- playback, for player.py. The video player always has number 1, and so has the list it plays from. ----

    def player(self, method, **params):
        return self._rpc(method, dict(params, playerid=1))

    def play(self, kind, title_id):
        """From the start, without a question."""
        self._rpc("Player.Open", {"item": {kind + "id": title_id}, "options": {"resume": False}})

    def playing(self):
        """The video that plays; its id is 0 or missing when it is not in the library."""
        if not any(player.get("playerid") == 1 for player in self._rpc("Player.GetActivePlayers", {}) or []):
            return {}
        return self.player("Player.GetItem", properties=QUEUE_PROPERTIES + ["playcount"]).get("item") or {}

    def queue(self):
        """(items, position, whether they play one after the other) of the list the video is from; position -1 without."""
        now = self.player("Player.GetProperties", properties=["playlistid", "position", "repeat", "shuffled"])
        if now.get("playlistid") != 1:
            return [], -1, True
        items = self._rpc("Playlist.GetItems", {"playlistid": 1, "properties": QUEUE_PROPERTIES}).get("items") or []
        return items, now.get("position", -1), now.get("repeat") in (None, "off") and not now.get("shuffled")

    def append(self, episodeid):
        self._rpc("Playlist.Add", {"playlistid": 1, "item": {"episodeid": episodeid}})

    def show_files(self, tvshowid):
        if not tvshowid or tvshowid < 0:
            return []
        return self._rpc("VideoLibrary.GetEpisodes",
                         {"tvshowid": tvshowid,
                          "properties": ["title", "season", "episode", "file"]}).get("episodes") or []

    def autoplay(self):
        """Kodi's setting "Play next video automatically": numbers of the kinds of video it is on for."""
        return self._rpc("Settings.GetSettingValue", {"setting": "videoplayer.autoplaynextitem"}).get("value") or []
