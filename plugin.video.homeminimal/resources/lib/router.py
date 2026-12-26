"""Plugin routes."""
import traceback
from urllib.parse import parse_qsl, quote

import xbmc
import xbmcgui
import xbmcplugin

from resources.lib import entries, homerows, letters, listing, log, strings
from resources.lib.library import Library

ROOT = (("continue", strings.CONTINUE_WATCHING),
        ("recent_shows", strings.RECENT_SHOWS),
        ("recent_movies", strings.RECENT_MOVIES),
        ("search", strings.SEARCH))
ROUTES = {
    # rows of the home screen, see homerows.py. action: category string
    "continue": strings.CONTINUE_WATCHING,
    "recent_shows": strings.RECENT_SHOWS,
    "recent_movies": strings.RECENT_MOVIES,
    "favourites": strings.ROW_TITLES["favourites"],
    "unwatched": strings.ROW_TITLES["unwatched"],
    "again": strings.ROW_TITLES["again"],
    "genre": strings.RECENT_MOVIES,
}


def run(argv):
    handle = int(argv[1])
    params = dict(parse_qsl(argv[2].lstrip("?")))
    action = params.get("action")
    try:
        if not action:
            _root(handle, argv[0])
        elif action in ROUTES:
            found = homerows.build(params, Library(), strings.format_strings())
            _finish(handle, homerows.CONTENT.get(action, "videos"), found, ROUTES[action])
        elif action == "letters":  # RunPlugin, not a listing
            letters.publish()
        elif action == "search":
            _search(handle, argv[0] + argv[2], params.get("q"))
        else:
            log.warning("unknown action: %s" % action)
            xbmcplugin.endOfDirectory(handle, succeeded=False)
    except Exception:
        log.warning("%s failed:\n%s" % (action or "root", traceback.format_exc()))
        xbmcplugin.endOfDirectory(handle, succeeded=False)


def _root(handle, base):
    items = []
    for action, label in ROOT:
        url = "%s?action=%s" % (base, action)
        items.append((url, xbmcgui.ListItem(label=strings.get(label), offscreen=True), True))
    xbmcplugin.addDirectoryItems(handle, items, len(items))
    xbmcplugin.endOfDirectory(handle, cacheToDisc=False)


def _finish(handle, content, found, category):
    xbmcplugin.setPluginCategory(handle, strings.get(category))
    xbmcplugin.setContent(handle, content)
    items = listing.directory_items(found)
    xbmcplugin.addDirectoryItems(handle, items, len(items))
    # No sort methods on purpose: the order and labels are exactly as built.
    xbmcplugin.endOfDirectory(handle, cacheToDisc=False)


def _search(handle, url, query):
    """Search, asking for the text first when the URL has no q."""
    asked = query is None
    # True when a media window is loading this URL (not a JSON-RPC listing).
    in_window = asked and xbmc.getInfoLabel("Container.FolderPath") == url
    if asked:
        query = _ask()
    query = (query or "").strip()
    if not query:
        xbmcplugin.endOfDirectory(handle, succeeded=False, cacheToDisc=False)
        if in_window:
            _leave_empty_window()
        return
    found = entries.search_entries(Library(), query, strings.format_strings())
    _finish(handle, "videos", found, strings.SEARCH)
    if in_window:
        _remember_in_path(url, query)


def _ask():
    keyboard = xbmc.Keyboard("", strings.get(strings.SEARCH_PROMPT))
    keyboard.doModal()
    return keyboard.getText() if keyboard.isConfirmed() else ""


def _wait_for(condition, seconds=5.0):
    monitor = xbmc.Monitor()
    for _ in range(int(seconds * 10)):
        if condition():
            return True
        if monitor.waitForAbort(0.1):
            break
    return False


def _remember_in_path(url, query):
    """Reopen the results under the ?q= URL.

    Otherwise Back from a show, and the reload after playback, would run
    ?action=search again and reopen the keyboard. Disk caching is no way out:
    Kodi would then serve the old results to the next new search.
    ReplaceWindow keeps Back from the results leading where it did before.
    """
    if _wait_for(lambda: xbmc.getInfoLabel("Container.FolderPath") == url
                 and not xbmc.getCondVisibility("Window.IsActive(busydialog)")):
        xbmc.executebuiltin('ReplaceWindow(Videos,"%s&q=%s",return)' % (url, quote(query, safe="")))


def _leave_empty_window():
    """After a cancel from Home, Kodi strands the user in the Videos root."""
    if _wait_for(lambda: xbmc.getCondVisibility("Window.IsActive(videos)")
                 and not xbmc.getInfoLabel("Container.FolderPath"), 2.0):
        xbmc.executebuiltin("Action(PreviousMenu)")
