"""What the buttons on the page of a film, an episode or a show do.

The skin sends NotifyAll(plugin.video.homeminimal,page.<action>.<type>.<id>), which
reaches the service that is running anyway: no script has to start for a button.
The answers are properties of the Home window.

The information window, for one title. It clears them when it opens.

    hm.page.watched     1 or 0 after the button was used, empty before (then Kodi knows)
    hm.page.favourite   1 when the title is among the favourites
    hm.page.resume      where a started video goes on, "16:46"
    hm.page.date        first day, "3 Jan 2025"
    hm.page.lastplayed  the same for the last time it was played

The page of a show (seasons, or the episodes of a show with one season):

    hm.show.id          the show the others are about
    hm.show.key         the same with the value of hm.reload: how fresh they are, compare HM_ShowAskVar in the skin
    hm.show.play        "Resume S3 E2" or "Play S1 E1", empty when there is nothing left to watch
    hm.show.left        "33 min left"
    hm.show.watched     1 when all episodes are watched
    hm.show.favourite   1 when the show is among the favourites
    hm.show.date        first day, "1 Feb 2023"
"""
import datetime
import json
from urllib.parse import quote

from resources.lib import formatting, log

PREFIX = "Other.page."
ACTIONS = ("open", "watched", "favourite", "show", "next")
KINDS = ("movie", "episode", "tvshow")


def parse(method):
    """(action, kind, id) of a notification from the page, else None."""
    if not method.startswith(PREFIX):
        return None
    parts = method[len(PREFIX):].split(".")
    if len(parts) != 3 or parts[0] not in ACTIONS or parts[1] not in KINDS or not parts[2].isdigit():
        return None
    return parts[0], parts[1], int(parts[2])


# ==================== Favourites ====================

def page_address(kind, details):
    """A list with only this title in it. The mark hm=page tells the skin to open the page of the title at once."""
    def rule(field, value):
        return {"field": field, "operator": "is", "value": [str(value)]}

    if kind == "movie":
        folder, what = "videodb://movies/titles/", "movies"
        rules = [rule("title", details.get("title") or "")]
        if details.get("year"):
            rules.append(rule("year", details["year"]))
    else:
        folder, what = "videodb://tvshows/titles/-1/-1/", "episodes"
        rules = [rule("tvshow", details.get("showtitle") or ""), rule("season", details.get("season") or 0),
                 rule("episode", details.get("episode") or 0)]
    query = json.dumps({"rules": {"and": rules}, "type": what}, separators=(",", ":"), sort_keys=True)
    return "%s?hm=page&xsp=%s" % (folder, quote(query, safe=""))


def favourite(kind, details):
    """The favourite this title is or would be, as in Favourites.AddFavourite. It opens the page of the title."""
    art = details.get("art") or {}
    title = details.get("title") or ""
    if kind == "tvshow":
        address = "videodb://tvshows/titles/%d/" % details["tvshowid"]
    else:
        address = page_address(kind, details)
    if kind == "episode" and details.get("showtitle"):
        code = "S%dE%d" % (details.get("season") or 0, details.get("episode") or 0)
        title = " ".join(part for part in (details["showtitle"], code, title) if part)
    return {"type": "window", "title": title, "window": "videos", "windowparameter": address,
            "thumbnail": art.get("poster") or art.get("tvshow.poster") or art.get("thumb") or ""}


def find(favourites, kind, details):
    """The entry of the favourites that leads to this title, else None.

    Kodi's own menu, and this add-on before 0.2.1, save the file of a film, or its library address.
    """
    def plain(address):
        return (address or "").split("?")[0].rstrip("/")

    if kind == "tvshow":
        wanted = "videodb://tvshows/titles/%d" % details["tvshowid"]
        return next((entry for entry in favourites if plain(entry.get("windowparameter")) == wanted), None)
    page = page_address(kind, details)
    folder = "videodb://movies/titles/%d" if kind == "movie" else "videodb://episodes/%d"
    wanted = {plain(details.get("file")), folder % details[kind + "id"]} - {""}
    for entry in favourites:
        if entry.get("windowparameter") == page or plain(entry.get("path")) in wanted:
            return entry
    return None


# ==================== Watched ====================

def watched_values(details, now):
    """New values that turn "watched" around, the way Kodi's own menu does it."""
    if details.get("playcount"):
        return {"playcount": 0}
    return {"playcount": 1, "lastplayed": now.strftime("%Y-%m-%d %H:%M:%S"),
            "resume": {"position": 0, "total": 0}}


def show_question(episodes):
    """(name of the question, its numbers) to ask before a whole show is turned around, None for a show not begun."""
    watched = sum(1 for episode in episodes if episode.get("playcount"))
    if watched == len(episodes):
        return "unwatch_show", {"n": len(episodes)}
    if watched or any(formatting.resume_times(episode)[0] for episode in episodes):
        return "watch_show", {"watched": watched, "n": len(episodes)}
    return None


def turn_show(library, episodes, now):
    """Mark every episode as watched, or as not watched when all of them are."""
    all_watched = all(episode.get("playcount") for episode in episodes)
    for episode in episodes:
        if all_watched or not episode.get("playcount"):
            library.set_details("episode", episode["episodeid"], watched_values(episode, now))


# ==================== Page of a show ====================

def show_properties(details, episodes, favourites, texts, months):
    upcoming = formatting.episode_to_play(episodes)
    label, left = formatting.play_lines(upcoming, texts) if upcoming else ("", "")
    return {"hm.show.play": label,
            "hm.show.left": left,
            "hm.show.watched": "1" if episodes and not upcoming else "",
            "hm.show.favourite": "1" if find(favourites, "tvshow", details) else "",
            "hm.show.date": formatting.short_date(details.get("premiered"), months)}


class Page(object):
    """The parts that need Kodi, apart from the library: texts, the question and playback."""

    def texts(self):
        from resources.lib import strings
        return strings.format_strings()

    def months(self):
        import xbmc
        return [xbmc.getLocalizedString(51 + i) or name for i, name in enumerate(formatting.SHORT_MONTHS)]

    def confirm(self, heading, text):
        import xbmcgui
        return xbmcgui.Dialog().yesno(heading, text)

    def refresh(self):
        import xbmc
        xbmc.executebuiltin("Container.Refresh")


def handle(method, window, library, kodi=None):
    """Do what the page asked for. Returns True when the notification was from the page."""
    if method.startswith("Other.search."):  # the search page talks to the same service
        from resources.lib import search

        search.handle(method, window, library)
        return True
    request = parse(method)
    if request is None:
        return False
    action, kind, title_id = request
    kodi = kodi or Page()
    details = library.page_details(kind, title_id)
    if not details:
        log.warning("%s: no such title" % method)
        return True
    if kind == "tvshow":
        _handle_show(action, title_id, details, window, library, kodi)
    if action == "watched" and kind != "tvshow":
        library.set_details(kind, title_id, watched_values(details, datetime.datetime.now()))
        # What the library says now, not what was asked for.
        details = library.page_details(kind, title_id) or details
        window.setProperty("hm.page.watched", "1" if details.get("playcount") else "0")
    elif action == "favourite":
        present = find(library.favourites(), kind, details)
        library.toggle_favourite(present or favourite(kind, details))
    if action in ("open", "favourite"):
        present = "1" if find(library.favourites(), kind, details) else ""
        window.setProperty("hm.page.favourite", present)
        if kind == "tvshow":
            window.setProperty("hm.show.favourite", present)
    if action == "open":
        position, total = formatting.resume_times(details)
        window.setProperty("hm.page.resume", formatting.clock_position(position) if position and total else "")
        months = kodi.months()
        window.setProperty("hm.page.date", formatting.short_date(
            details.get("premiered") or details.get("firstaired"), months))
        window.setProperty("hm.page.lastplayed", formatting.short_date(details.get("lastplayed"), months))
    return True


def _handle_show(action, show_id, details, window, library, kodi):
    if action not in ("show", "next", "watched"):
        return
    state = window.getProperty("hm.reload")
    episodes = library.show_episodes(show_id)
    if action == "next":
        upcoming = formatting.episode_to_play(episodes)
        if upcoming:
            library.play_episode(upcoming["episodeid"])
        return
    if action == "watched" and episodes:
        texts = kodi.texts()
        question = show_question(episodes)
        if question and not kodi.confirm(details.get("title") or "", texts[question[0]].format(**question[1])):
            return
        turn_show(library, episodes, datetime.datetime.now())
        episodes = library.show_episodes(show_id)
        window.setProperty("hm.page.watched", "1" if all(e.get("playcount") for e in episodes) else "0")
        kodi.refresh()
    found = show_properties(details, episodes, library.favourites(), kodi.texts(), kodi.months())
    for key, value in found.items():
        window.setProperty(key, value)
    window.setProperty("hm.show.key", "%d-%s" % (show_id, state))
    window.setProperty("hm.show.id", str(show_id))  # last: now the skin may read the others
