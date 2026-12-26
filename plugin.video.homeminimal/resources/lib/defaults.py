"""Kodi settings the Home Minimal design relies on, applied once.

Each is set once, the first time a version of the service that knows it runs, and
then left alone, so anything the user changes afterwards in Kodi's settings is
kept. Kodi writes its settings to disk when it exits; if it was killed or crashed
in that session they are lost, and are set one more time at the next start.

The marker file says how far this has come:
    done                     the settings of VERSION 1 (written by helper 0.1.0)
    pending                  the same, but Kodi has not exited normally since
    done 2                   those up to VERSION 2
    pending 2 1              those after 1 up to 2, Kodi has not exited normally since
"""
import json
import os

import xbmc
import xbmcaddon
import xbmcvfs

from resources.lib import log

VERSION = 2
SETTINGS = (
    # (since version, setting, value)
    # No ".." card at the start of every grid and row.
    (1, "filelists.showparentdiritems", False),
    # A season opens on the next unwatched episode (1 = on first entry).
    (1, "videolibrary.tvshowsselectfirstunwatcheditem", 1),
    # No "All seasons" card in front of a show's seasons.
    (1, "videolibrary.showallitems", False),
    # Select opens the page of a film or episode, which plays it (3 = show information).
    (2, "myvideos.selectaction", 3),
)

PENDING, DONE = "pending", "done"


def _marker():
    profile = xbmcvfs.translatePath(xbmcaddon.Addon().getAddonInfo("profile"))
    return profile, os.path.join(profile, "defaults-applied")


def _read(marker):
    """(state, version reached, version before that)."""
    if not os.path.exists(marker):
        return DONE, 0, 0
    with open(marker) as handle:
        words = handle.read().split()
    state = PENDING if words[:1] == [PENDING] else DONE
    numbers = [int(word) for word in words[1:] if word.isdigit()] or [1]
    return state, numbers[0], numbers[1] if len(numbers) > 1 else 0


def _write(profile, marker, *words):
    os.makedirs(profile, exist_ok=True)
    with open(marker, "w") as handle:
        handle.write(" ".join(str(word) for word in words))


def _apply(after):
    for since, setting, value in SETTINGS:
        if since <= after:
            continue
        request = {"jsonrpc": "2.0", "id": 1, "method": "Settings.SetSettingValue",
                   "params": {"setting": setting, "value": value}}
        response = json.loads(xbmc.executeJSONRPC(json.dumps(request)))
        if "error" in response:
            log.warning("could not set %s: %s" % (setting, response["error"]))
        else:
            log.info("set %s to %r (once)" % (setting, value))


def apply_once():
    try:
        profile, marker = _marker()
        state, reached, before = _read(marker)
        if reached < VERSION:
            # After an unconfirmed session the settings of that session get their second try along the way.
            before = before if state == PENDING else reached
            _apply(before)
            _write(profile, marker, PENDING, VERSION, before)
        elif state == PENDING:
            _apply(before)
            _write(profile, marker, DONE, VERSION)
    except Exception as error:
        log.warning("first-run defaults failed: %r" % error)


def confirm():
    """Kodi is exiting normally, so it saves the settings."""
    try:
        profile, marker = _marker()
        state, reached, _ = _read(marker)
        if state == PENDING:
            _write(profile, marker, DONE, reached)
    except Exception as error:
        log.warning("first-run defaults: %r" % error)
