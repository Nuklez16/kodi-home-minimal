"""Home window properties: hm.time, hm.date, hm.reload, and those of page.py and genres.py."""
import datetime
import json
import threading
import time

import xbmc
import xbmcgui

from resources.lib import defaults, formatting, genres, log, page
from resources.lib.library import Library

HOME = 10000
ADDON_ID = "plugin.video.homeminimal"
DEBOUNCE_SECONDS = 1.0
NOTIFICATIONS = ("VideoLibrary.OnUpdate", "VideoLibrary.OnRemove", "Player.OnStop")


def changes_titles(method, data):
    """Whether titles came, went or got other artwork; False for playback and "watched"."""
    if method == "VideoLibrary.OnRemove":
        return True
    if method != "VideoLibrary.OnUpdate":
        return False
    try:
        return "playcount" not in (json.loads(data) or {})
    except ValueError:
        return True


def _localized(first_id, fallback):
    """Kodi's own day and month names, or English where missing."""
    return [xbmc.getLocalizedString(first_id + i) or name for i, name in enumerate(fallback)]


class HomeMonitor(xbmc.Monitor):
    def __init__(self):
        super().__init__()
        self._window = xbmcgui.Window(HOME)
        self._lock = threading.Lock()
        self._timer = None
        self._genres_changed = True
        self._library = Library()

    def update_clock(self):
        now = datetime.datetime.now()
        use_24h = formatting.uses_24h(xbmc.getRegion("time"))
        self._window.setProperty("hm.time", formatting.clock_text(now.hour, now.minute, use_24h))
        # Kodi strings: 41-47 short weekdays from Monday, 21-32 months.
        self._window.setProperty("hm.date", formatting.date_text(
            now, _localized(41, formatting.WEEKDAYS), _localized(21, formatting.MONTHS)))

    def bump(self):
        self._window.setProperty("hm.reload", str(time.time_ns()))
        log.debug("widgets asked to reload")
        if self._genres_changed:
            self._genres_changed = False
            try:
                log.debug("pictures for %d genres" % genres.publish(self._window, self._library))
            except Exception as error:
                log.warning("genre pictures failed: %r" % error)

    def schedule_bump(self, titles=False):
        """Bump once, a moment after the last of a burst of events."""
        with self._lock:
            self._genres_changed = self._genres_changed or titles
            if self._timer:
                self._timer.cancel()
            self._timer = threading.Timer(DEBOUNCE_SECONDS, self.bump)
            self._timer.daemon = True
            self._timer.start()

    def stop(self):
        with self._lock:
            if self._timer:
                self._timer.cancel()
                self._timer.join()
                self._timer = None

    def onScanFinished(self, library):
        self.schedule_bump(titles=True)

    def onCleanFinished(self, library):
        self.schedule_bump(titles=True)

    def onNotification(self, sender, method, data):
        if method in NOTIFICATIONS:
            self.schedule_bump(titles=changes_titles(method, data))
        elif sender == ADDON_ID:
            try:
                page.handle(method, self._window, self._library)
            except Exception as error:
                log.warning("%s failed: %r" % (method, error))


def run():
    defaults.apply_once()
    monitor = HomeMonitor()
    monitor.bump()
    while not monitor.abortRequested():
        try:
            monitor.update_clock()
        except Exception as error:
            log.warning("clock update failed: %r" % error)
        # Sleep to just past the next minute boundary.
        if monitor.waitForAbort(60.05 - time.time() % 60):
            break
    monitor.stop()
    defaults.confirm()
