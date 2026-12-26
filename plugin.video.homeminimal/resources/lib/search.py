"""The search page: matching and ranking, recent searches, and the window that shows the results.

The window is Custom_1150_Search.xml of the skin. It sends NotifyAll(plugin.video.homeminimal,search.<command>) and the
service, which is running anyway, does the work and fills the lists of the window. So no Python interpreter is started
while the user types (see rows.py for why that matters), and the titles are read from the library once, not at every
letter.

Matching: every word of the query has to be found. Case, accents and punctuation do not count. A word that begins a
word of the title is ranked above one found in the middle of it. A query of one letter only matches beginnings.
Films and shows are matched by title and original title, episodes by their own title, people by name.

A query is remembered when a result of it is opened, not while it is typed.

The first half of the module is plain Python, for the tests; xbmc is imported only where it is used.

Window properties (Home window):
    hm.search.q         the query
    hm.search.state     "idle" (nothing typed), "results", "none" or "busy"
    hm.search.count.<group>, hm.search.more.<group>   how many matched; "1" when the row does not hold all of them
    hm.search.person    name of the person whose titles are shown, else empty
    hm.search.personcount   "12 titles"
    hm.search.count.pmovies, .ptvshows                how many of each the person has
    hm.search.recent.1 ... 8, hm.search.recents       the recent searches; "1" when there are any
    hm.search.page      a list with only the film or episode to open, for the skin
    hm.search.fresh     set by the menu: forget the last search
    hm.search.focus, hm.search.pos.<button>   the card a result was opened from, set by the skin
"""
import json
import os
import re
import unicodedata

from resources.lib import formatting, log, page
from resources.lib.library import EPISODE_PROPERTIES, MOVIE_PROPERTIES, SHOW_PROPERTIES

PREFIX = "Other.search."
WINDOW_ID = 1150
ROW_LIMIT = 30  # cards in a row of results
PERSON_LIMIT = 100  # and in a row of the titles of one person
RECENT_LIMIT = 8
GROUPS = ("movies", "tvshows", "episodes", "people")
LISTS = {"movies": 6001, "tvshows": 6002, "episodes": 6003, "people": 6004}
PERSON_LISTS = {"movie": 6005, "tvshow": 6006}
CURSOR = 10  # the button that has the focus for a list has the id of the list plus this
RECENT_CHIPS = 6200
FIELD = 6100

EXACT, START, WORDS, INSIDE = 0, 1, 2, 3
_LETTERS = str.maketrans({"\u00f8": "o", "\u0142": "l", "\u0111": "d", "\u00e6": "ae", "\u0153": "oe",
                          "\u0131": "i", "\u00fe": "th"})
_APOSTROPHES = re.compile("['\u2019\u02bc`\u00b4]")
_ARTICLE = re.compile("^(the|a|an) ")


# ==================== Matching ====================

def normalise(text):
    """'The Élan: Schindler's' -> 'the elan schindlers'."""
    text = unicodedata.normalize("NFKD", (text or "").casefold())
    text = "".join(c for c in text if not unicodedata.combining(c)).translate(_LETTERS)
    text = _APOSTROPHES.sub("", text)
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())


def score(query, name):
    """How well a normalised name matches a normalised query: EXACT ... INSIDE, or None."""
    if not query or not name:
        return None
    if name == query:
        return EXACT
    if name.startswith(query):
        return START
    words = name.split()
    wanted = query.split()
    if all(any(word.startswith(part) for word in words) for part in wanted):
        return WORDS
    if len(query) > 1 and all(part in name for part in wanted):
        return INSIDE
    return None


def best(query, names):
    found = [s for s in (score(query, name) for name in names) if s is not None]
    return min(found) if found else None


def rank(query, records):
    """ids of the matching records, best first. records: [(id, names, order)], names and query normalised."""
    hits = []
    for record_id, names, order in records:
        points = best(query, names)
        if points is not None:
            hits.append((points, order, record_id))
    hits.sort()
    return [record_id for _, _, record_id in hits]


def _names(*titles):
    """The normalised titles, without repeats."""
    result = []
    for title in titles:
        name = normalise(title)
        if name and name not in result:
            result.append(name)
    return tuple(result)


def _sort_name(name):
    return _ARTICLE.sub("", name)


class Index(object):
    """What the library holds, ready to be matched. Filled from the answers of VideoLibrary.Get..."""

    def __init__(self, movies=(), shows=(), episodes=()):
        self.movies = [(m["movieid"], _names(m.get("title"), m.get("originaltitle")),
                        (_sort_name(normalise(m.get("title"))), m.get("year") or 0)) for m in movies]
        self.tvshows = [(s["tvshowid"], _names(s.get("title"), s.get("originaltitle")),
                         (_sort_name(normalise(s.get("title"))), s.get("year") or 0)) for s in shows]
        self.episodes = [(e["episodeid"], _names(e.get("title"), e.get("originaltitle")),
                          (normalise(e.get("showtitle")), e.get("season") or 0, e.get("episode") or 0))
                         for e in episodes]
        people = {}

        def add(name, title, thumb=""):
            key = normalise(name)
            if not key:
                return
            person = people.setdefault(key, {"name": name.strip(), "thumb": "", "titles": set()})
            person["titles"].add(title)
            person["thumb"] = person["thumb"] or thumb

        for records, kind, id_key in ((movies, "movie", "movieid"), (shows, "tvshow", "tvshowid"),
                                      (episodes, "tvshow", "tvshowid")):
            for record in records:
                if record.get(id_key) is None:
                    continue
                title = (kind, record[id_key])
                for actor in record.get("cast") or []:
                    add(actor.get("name") or "", title, actor.get("thumbnail") or "")
                for director in record.get("director") or []:
                    add(director, title)
        self.people = people

    def search(self, query):
        """{group: ids or person keys, best first}; all empty for an empty query."""
        query = normalise(query)
        people = []
        for key, person in self.people.items():
            points = score(query, key)
            if points is not None:
                people.append((points, -len(person["titles"]), key))
        return {"movies": rank(query, self.movies), "tvshows": rank(query, self.tvshows),
                "episodes": rank(query, self.episodes), "people": [key for _, _, key in sorted(people)]}

    def titles_of(self, key):
        """[("movie", id) ... ("tvshow", id)] of a person, each kind by title."""
        titles = (self.people.get(key) or {}).get("titles") or set()
        result = []
        for kind, records in (("movie", self.movies), ("tvshow", self.tvshows)):
            found = sorted((order, record_id) for record_id, _, order in records if (kind, record_id) in titles)
            result += [(kind, record_id) for _, record_id in found]
        return result


# ==================== Recent searches ====================

class Recent(object):
    """The last queries, newest first, in a JSON file."""

    def __init__(self, path, limit=RECENT_LIMIT):
        self.path = path
        self.limit = limit

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                stored = json.load(handle)["recent"]
            return [q for q in stored if isinstance(q, str) and normalise(q)][:self.limit]
        except (OSError, ValueError, KeyError, TypeError):
            return []

    def add(self, query):
        query = " ".join((query or "").split())
        key = normalise(query)
        if not key:
            return
        others = [q for q in self.load() if normalise(q) != key]
        self._write([query] + others[:self.limit - 1])

    def clear(self):
        self._write([])

    def _write(self, queries):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path + ".tmp", "w", encoding="utf-8") as handle:
                json.dump({"recent": queries}, handle)
            os.replace(self.path + ".tmp", self.path)
        except OSError as error:
            log.warning("recent searches not saved: %r" % error)


def typed(query, command):
    """The query after a key of the page: 'key.a', 'space', 'delete' or 'clearquery'."""
    if command.startswith("key.") and len(command) == 5:
        return (query + command[4])[:60]
    if command == "space":
        return query + " " if query and not query.endswith(" ") else query
    if command == "delete":
        return query[:-1]
    if command == "clearquery":
        return ""
    return query


# ==================== Entries ====================

def episode_line(record, strings=None):
    return formatting.join(record.get("showtitle"), formatting.episode_code(record, strings))


def entry(library, kind, record_id, cache, strings=None):
    """The listing entry of one title, or None when it is gone. cache: a dict kept between searches."""
    from resources.lib import entries

    key = (kind, record_id)
    if key not in cache:
        properties = {"movie": MOVIE_PROPERTIES, "episode": EPISODE_PROPERTIES, "tvshow": SHOW_PROPERTIES}[kind]
        record = library.record(kind, record_id, properties)
        result = None
        if record and kind == "movie":
            result = entries.movie_entry(record, formatting.movie_lines(record, strings))
        elif record and kind == "tvshow":
            result = entries.show_entry(
                record, formatting.show_search_lines(record, library.season_count(record_id), strings))
        elif record:
            code = episode_line(record, strings)
            show = library.show(record.get("tvshowid", -1))
            result = entries.episode_entry(record, (code, code), show)
            result["label"] = result["title"]
        cache[key] = result
    return cache[key]


def read_index(library):
    return Index(library.everything("movie", ["title", "originaltitle", "year", "director", "cast"]),
                 library.everything("tvshow", ["title", "originaltitle", "year", "cast"]),
                 library.everything("episode", ["title", "originaltitle", "showtitle", "season", "episode",
                                                "tvshowid", "director"]))


def listing_entries(library, query, strings=None):
    """Films and shows for the plugin listing ?action=search."""
    index = read_index(library)
    found = index.search(query)
    cache = {}
    result = [entry(library, "movie", i, cache, strings) for i in found["movies"][:ROW_LIMIT]]
    result += [entry(library, "tvshow", i, cache, strings) for i in found["tvshows"][:ROW_LIMIT]]
    return [e for e in result if e]


# ==================== The window ====================

class Page(object):
    """What the service keeps of the search page."""

    def __init__(self):
        self.query = ""
        self.person = ""  # normalised name
        self.token = None
        self.index = None
        self.cache = {}
        self.people_shown = []
        self.recent_shown = []
        self.shown = {}  # list id: [(kind, id)]
        self.window = None  # xbmcgui.Window of the page, for one command

    # ---- Kodi ----

    def _recent(self):
        import xbmcvfs

        return Recent(os.path.join(xbmcvfs.translatePath("special://profile/"), "addon_data",
                                   "plugin.video.homeminimal", "search.json"))

    def _refresh_index(self, window, library):
        token = window.getProperty("hm.reload")
        if self.index is None or token != self.token:
            self.index = read_index(library)
            self.cache = {}
            self.token = token

    def _control(self, list_id):
        import xbmcgui

        # The wrapper of the window has to live as long as its controls are used: Kodi crashes otherwise
        if self.window is None:
            self.window = xbmcgui.Window(10000 + WINDOW_ID)
        return self.window.getControl(list_id)

    def _fill(self, list_id, items):
        control = self._control(list_id)
        control.reset()
        if items:
            control.addItems(items)

    def _items(self, library, pairs, texts):
        """ListItems of [(kind, id)]. Takes what has no item out of pairs, so that positions in both agree."""
        from resources.lib import listing

        items, kept = [], []
        for kind, i in pairs:
            found = entry(library, kind, i, self.cache, texts)
            built = listing.directory_items([found]) if found else []
            if built:
                items.append(built[0][1])
                kept.append((kind, i))
        pairs[:] = kept
        return items

    def _person_item(self, key):
        import xbmcgui

        from resources.lib import strings

        person = self.index.people[key]
        count = len(person["titles"])
        sub = strings.get(strings.SEARCH_TITLE if count == 1 else strings.SEARCH_TITLES).format(n=count)
        item = xbmcgui.ListItem(label=person["name"], label2=sub, offscreen=True)
        item.setProperty("hm.sub", sub)
        if person["thumb"]:
            item.setArt({"thumb": person["thumb"], "poster": person["thumb"]})
        return item

    def show_recent(self, window):
        self.recent_shown = self._recent().load()
        for i in range(RECENT_LIMIT):
            value = self.recent_shown[i] if i < len(self.recent_shown) else ""
            window.setProperty("hm.search.recent.%d" % (i + 1), value)
        window.setProperty("hm.search.recents", "1" if self.recent_shown else "")

    def show_results(self, window, library):
        from resources.lib import strings

        window.setProperty("hm.search.q", self.query)
        if not normalise(self.query):
            for group in GROUPS:
                self._fill(LISTS[group], [])
            self.people_shown = []
            window.setProperty("hm.search.state", "idle")
            return
        if self.index is None or window.getProperty("hm.reload") != self.token:
            window.setProperty("hm.search.state", "busy")
        self._refresh_index(window, library)
        texts = strings.format_strings()
        found = self.index.search(self.query)
        for group in GROUPS:
            ids = found[group]
            if group == "people":
                self.people_shown = ids[:ROW_LIMIT]
                items = [self._person_item(key) for key in self.people_shown]
            else:
                kind = {"movies": "movie", "tvshows": "tvshow", "episodes": "episode"}[group]
                self.shown[LISTS[group]] = [(kind, i) for i in ids[:ROW_LIMIT]]
                items = self._items(library, self.shown[LISTS[group]], texts)
            self._fill(LISTS[group], items)
            window.setProperty("hm.search.count." + group, str(len(ids)))
            window.setProperty("hm.search.more." + group, "1" if len(ids) > ROW_LIMIT else "")
        window.setProperty("hm.search.state", "results" if any(found.values()) else "none")

    def show_person(self, window, library, key):
        from resources.lib import strings

        self._refresh_index(window, library)
        person = self.index.people.get(key)
        if not person:
            self.person = ""
            window.clearProperty("hm.search.person")
            return False
        self.person = key
        titles = self.index.titles_of(key)
        texts = strings.format_strings()
        for kind, list_id in PERSON_LISTS.items():
            pairs = [pair for pair in titles if pair[0] == kind]
            self.shown[list_id] = pairs[:PERSON_LIMIT]
            self._fill(list_id, self._items(library, self.shown[list_id], texts))
            window.setProperty("hm.search.count.p%ss" % kind, str(len(pairs)))
        count = len(titles)
        window.setProperty("hm.search.personcount",
                           strings.get(strings.SEARCH_TITLE if count == 1 else strings.SEARCH_TITLES).format(n=count))
        window.setProperty("hm.search.person", person["name"])
        return True

    def _first_person_row(self, window):
        return PERSON_LISTS["movie" if window.getProperty("hm.search.count.pmovies") != "0" else "tvshow"] + CURSOR

    def _focus(self, control, position=None):
        """position: the card to select in the list of this cursor button."""
        import xbmc

        xbmc.Monitor().waitForAbort(0.15)  # until the list shows what it was just given
        if position is not None:
            self._control(control - CURSOR).selectItem(position)
        xbmc.executebuiltin("SetFocus(%d)" % control)

    def open(self, window, library):
        """The window was loaded: empty from the menu, else as it was left."""
        fresh = window.getProperty("hm.search.fresh") or self.token is None
        window.clearProperty("hm.search.fresh")
        if fresh:
            self.query, self.person = "", ""
            for name in ("person", "focus", "digits"):
                window.clearProperty("hm.search." + name)
        focus = window.getProperty("hm.search.focus")
        window.clearProperty("hm.search.focus")
        self.show_recent(window)
        self.show_results(window, library)
        if self.token is None:  # nothing typed yet: read the library now, not at the first letter
            self._refresh_index(window, library)
        if self.person and not self.show_person(window, library, self.person):
            focus = ""
        if focus.isdigit():
            place = window.getProperty("hm.search.pos." + focus)
            self._focus(int(focus), int(place) - 1 if place.isdigit() else 0)

    def command(self, command, window, library):
        import xbmc

        name, _, argument = command.partition(".")
        if command == "open":
            self.open(window, library)
        elif name in ("key", "space", "delete", "clearquery"):
            # The property is what is on screen, also after the service was restarted
            self.query = typed(window.getProperty("hm.search.q"), command)
            self.show_results(window, library)
            if not normalise(self.query):
                self.show_recent(window)
        elif command == "keyboard":
            from resources.lib import strings

            keyboard = xbmc.Keyboard(window.getProperty("hm.search.q"), strings.get(strings.SEARCH_KEYBOARD))
            keyboard.doModal()
            if keyboard.isConfirmed():
                self.query = keyboard.getText().strip()
                self.show_results(window, library)
        elif name == "recent" and argument.isdigit() and 0 < int(argument) <= len(self.recent_shown):
            self.query = self.recent_shown[int(argument) - 1]
            self.show_results(window, library)
            if window.getProperty("hm.search.state") == "results":
                first = next(g for g in GROUPS if window.getProperty("hm.search.count." + g) not in ("", "0"))
                self._focus(LISTS[first] + CURSOR, 0)
            else:
                self._focus(FIELD)
        elif command == "clear":
            self._recent().clear()
            self.show_recent(window)
        elif name == "info":
            list_id, _, position = argument.partition(".")
            shown = self.shown.get(int(list_id), []) if list_id.isdigit() else []
            if position.isdigit() and 0 < int(position) <= len(shown):
                kind, title_id = shown[int(position) - 1]
                if int(list_id) < PERSON_LISTS["movie"]:
                    self._recent().add(window.getProperty("hm.search.q"))
                    self.show_recent(window)
                details = library.page_details(kind, title_id)
                if details:
                    window.setProperty("hm.search.page", page.page_address(kind, details))
        elif command == "opened":
            self._recent().add(window.getProperty("hm.search.q"))
            self.show_recent(window)
        elif name == "person" and argument.isdigit() and 0 < int(argument) <= len(self.people_shown):
            self._recent().add(window.getProperty("hm.search.q"))
            self.show_recent(window)
            if self.show_person(window, library, self.people_shown[int(argument) - 1]):
                self._focus(self._first_person_row(window), 0)
        elif command == "closeperson":
            self.person = ""


_page = None


def handle(method, window, library):
    """A notification from the search page, called by page.handle. Runs in the service."""
    import xbmc

    global _page
    global _dbg
    import faulthandler
    _dbg = open("/tmp/claude-0/s/326009767698/scratchpad/se-fault.txt", "a")
    faulthandler.enable(file=_dbg)
    log.info("DBG handle " + method)
    if not method.startswith(PREFIX):
        return
    # "opened" still counts when the result has already taken the page's place
    if method != PREFIX + "opened" and not xbmc.getCondVisibility("Window.IsActive(%d)" % WINDOW_ID):
        return
    if _page is None:
        _page = Page()
    try:
        _page.command(method[len(PREFIX):], window, library)
    finally:
        _page.window = None
