"""Kodi settings the Home Minimal design relies on, applied once.

They are set the first time the service runs and then left alone, so anything
the user changes afterwards in Kodi's settings is kept. Kodi writes its
settings to disk when it exits; if it was killed or crashed in that first
session they are lost, and are set one more time at the next start.
"""
import json
import os

import xbmc
import xbmcaddon
import xbmcvfs

from resources.lib import log

SETTINGS = (
    # No ".." card at the start of every grid and row.
    ("filelists.showparentdiritems", False),
    # A season opens on the next unwatched episode (1 = on first entry).
    ("videolibrary.tvshowsselectfirstunwatcheditem", 1),
    # No "All seasons" card in front of a show's seasons.
    ("videolibrary.showallitems", False),
)

PENDING, DONE = "pending", "done"


def _marker():
    profile = xbmcvfs.translatePath(xbmcaddon.Addon().getAddonInfo("profile"))
    return profile, os.path.join(profile, "defaults-applied")


def _read(marker):
    if not os.path.exists(marker):
        return None
    with open(marker) as handle:
        return handle.read().strip()


def _write(profile, marker, state):
    os.makedirs(profile, exist_ok=True)
    with open(marker, "w") as handle:
        handle.write(state)


def _apply():
    for setting, value in SETTINGS:
        request = {"jsonrpc": "2.0", "id": 1, "method": "Settings.SetSettingValue",
                   "params": {"setting": setting, "value": value}}
        response = json.loads(xbmc.executeJSONRPC(json.dumps(request)))
        if "error" in response:
            log.warning("could not set %s: %s" % (setting, response["error"]))
        else:
            log.info("set %s to %r (first run only)" % (setting, value))


def apply_once():
    try:
        profile, marker = _marker()
        state = _read(marker)
        if state in (None, PENDING):
            _apply()
            _write(profile, marker, PENDING if state is None else DONE)
    except Exception as error:
        log.warning("first-run defaults failed: %r" % error)


def confirm():
    """Kodi is exiting normally, so it saves the settings."""
    try:
        profile, marker = _marker()
        if _read(marker) == PENDING:
            _write(profile, marker, DONE)
    except Exception as error:
        log.warning("first-run defaults: %r" % error)
