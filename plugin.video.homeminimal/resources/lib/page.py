"""What the buttons of the information page do.

The skin sends NotifyAll(plugin.video.homeminimal,page.<action>.<type>.<id>), which
reaches the service that is running anyway: no script has to start for a button.
The answers are properties of the Home window. The page clears them when it opens.

    hm.page.watched    1 or 0 after the button was used, empty before (then Kodi knows)
    hm.page.favourite  1 when the title is among the favourites
    hm.page.resume     where a started video goes on, "16:46"
"""
import datetime

from resources.lib import formatting, log

PREFIX = "Other.page."
ACTIONS = ("open", "watched", "favourite")
KINDS = ("movie", "episode", "tvshow")


def parse(method):
    """(action, kind, id) of a notification from the page, else None."""
    if not method.startswith(PREFIX):
        return None
    parts = method[len(PREFIX):].split(".")
    if len(parts) != 3 or parts[0] not in ACTIONS or parts[1] not in KINDS or not parts[2].isdigit():
        return None
    return parts[0], parts[1], int(parts[2])


def favourite(kind, details):
    """The favourite this title is or would be, as in Favourites.AddFavourite."""
    art = details.get("art") or {}
    if kind == "tvshow":
        return {"type": "window", "title": details.get("title") or "", "window": "videos",
                "windowparameter": "videodb://tvshows/titles/%d/" % details["tvshowid"],
                "thumbnail": art.get("poster") or art.get("thumb") or ""}
    title = details.get("title") or ""
    if kind == "episode" and details.get("showtitle"):
        code = "S%dE%d" % (details.get("season") or 0, details.get("episode") or 0)
        title = " ".join(part for part in (details["showtitle"], code, title) if part)
    return {"type": "media", "title": title, "path": details.get("file") or "",
            "thumbnail": art.get("poster") or art.get("thumb") or ""}


def find(favourites, kind, details):
    """The entry of the favourites that leads to this title, else None.

    Kodi's own menu can save the library address of a film instead of its file.
    """
    if kind == "tvshow":
        wanted = {"videodb://tvshows/titles/%d" % details["tvshowid"]}
        key = "windowparameter"
    else:
        folder = "videodb://movies/titles/%d" if kind == "movie" else "videodb://episodes/%d"
        wanted = {details.get("file"), folder % details[kind + "id"]}
        key = "path"
    for entry in favourites:
        address = (entry.get(key) or "").split("?")[0].rstrip("/")
        if address and address in {(item or "").rstrip("/") for item in wanted}:
            return entry
    return None


def watched_values(details, now):
    """New values that turn "watched" around, the way Kodi's own menu does it."""
    if details.get("playcount"):
        return {"playcount": 0}
    return {"playcount": 1, "lastplayed": now.strftime("%Y-%m-%d %H:%M:%S"),
            "resume": {"position": 0, "total": 0}}


def handle(method, window, library):
    """Do what the page asked for. Returns True when the notification was from the page."""
    request = parse(method)
    if request is None:
        return False
    action, kind, title_id = request
    details = library.page_details(kind, title_id)
    if not details:
        log.warning("%s: no such title" % method)
        return True
    if action == "watched":
        if kind != "tvshow":
            values = watched_values(details, datetime.datetime.now())
            library.set_details(kind, title_id, values)
            # What the library says now, not what was asked for.
            details = library.page_details(kind, title_id) or details
            window.setProperty("hm.page.watched", "1" if details.get("playcount") else "0")
    elif action == "favourite":
        present = find(library.favourites(), kind, details)
        library.toggle_favourite(present or favourite(kind, details))
    if action in ("open", "favourite"):
        present = find(library.favourites(), kind, details)
        window.setProperty("hm.page.favourite", "1" if present else "")
    if action == "open":
        position, total = formatting.resume_times(details)
        window.setProperty("hm.page.resume", formatting.clock_position(position) if position and total else "")
    return True
