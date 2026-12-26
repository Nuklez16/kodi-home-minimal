"""Home window properties: hm.time, hm.date and hm.reload."""
import datetime
import threading
import time

import xbmc
import xbmcgui

from resources.lib import defaults, formatting, log

HOME = 10000
DEBOUNCE_SECONDS = 1.0
NOTIFICATIONS = ("VideoLibrary.OnUpdate", "VideoLibrary.OnRemove", "Player.OnStop")


def _localized(first_id, fallback):
    """Kodi's own day and month names, or English where missing."""
    return [xbmc.getLocalizedString(first_id + i) or name for i, name in enumerate(fallback)]


class HomeMonitor(xbmc.Monitor):
    def __init__(self):
        super().__init__()
        self._window = xbmcgui.Window(HOME)
        self._lock = threading.Lock()
        self._timer = None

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

    def schedule_bump(self):
        """Bump once, a moment after the last of a burst of events."""
        with self._lock:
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
        self.schedule_bump()

    def onCleanFinished(self, library):
        self.schedule_bump()

    def onNotification(self, sender, method, data):
        if method in NOTIFICATIONS:
            self.schedule_bump()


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
