"""Kodi settings the Home Minimal design relies on, applied once.

They are set the first time the service runs and never again, so anything
the user changes afterwards in Kodi's settings is kept.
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


def _marker():
    profile = xbmcvfs.translatePath(xbmcaddon.Addon().getAddonInfo("profile"))
    return profile, os.path.join(profile, "defaults-applied")


def apply_once():
    try:
        profile, marker = _marker()
        if os.path.exists(marker):
            return
        for setting, value in SETTINGS:
            request = {"jsonrpc": "2.0", "id": 1, "method": "Settings.SetSettingValue",
                       "params": {"setting": setting, "value": value}}
            response = json.loads(xbmc.executeJSONRPC(json.dumps(request)))
            if "error" in response:
                log.warning("could not set %s: %s" % (setting, response["error"]))
            else:
                log.info("set %s to %r (first run only)" % (setting, value))
        os.makedirs(profile, exist_ok=True)
        with open(marker, "w") as handle:
            handle.write("1")
    except Exception as error:
        log.warning("first-run defaults failed: %r" % error)
