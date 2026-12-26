"""Run one builtin: argv = [script, base64(builtin), ack token]."""
import base64
import sys

import xbmc
import xbmcvfs

command = base64.urlsafe_b64decode(sys.argv[1]).decode("utf-8")
xbmc.log("testhelper: %s" % command, xbmc.LOGINFO)
xbmc.executebuiltin(command)
with open(xbmcvfs.translatePath("special://temp/testhelper.ack"), "w") as handle:
    handle.write(sys.argv[2])
