"""Home window properties: hm.time, hm.date, hm.reload, and those of rows.py, page.py and genres.py."""
import datetime
import json
import time

import xbmc
import xbmcgui

from resources.lib import defaults, formatting, genres, log, page, rows
from resources.lib.library import Library

HOME = 10000
ADDON_ID = "plugin.video.homeminimal"
DEBOUNCE_SECONDS = 1.0
POLL_SECONDS = 0.5
BUSY_SECONDS = 0.1  # while the rows of the home screen load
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
    """Everything happens in the service's own thread: Kodi calls the on... methods during waitForAbort."""

    def __init__(self):
        super().__init__()
        self._window = xbmcgui.Window(HOME)
        self._rows = rows.Rows(self._window, xbmc.getCondVisibility, time.monotonic)
        self._library = Library()
        self._genres_changed = True
        self._bump_at = None
        self._clock_at = 0

    def update_clock(self):
        now = datetime.datetime.now()
        use_24h = formatting.uses_24h(xbmc.getRegion("time"))
        self._window.setProperty("hm.time", formatting.clock_text(now.hour, now.minute, use_24h))
        # Kodi strings: 41-47 short weekdays from Monday, 21-32 months.
        self._window.setProperty("hm.date", formatting.date_text(
            now, _localized(41, formatting.WEEKDAYS), _localized(21, formatting.MONTHS)))

    def bump(self):
        self._bump_at = None
        token = str(time.time_ns())
        self._window.setProperty("hm.reload", token)  # for the lists outside the home screen
        self._rows.reload(token)
        log.debug("widgets asked to reload")

    def schedule_bump(self, titles=False):
        """Bump once, a moment after the last of a burst of events."""
        self._genres_changed = self._genres_changed or titles
        self._bump_at = time.monotonic() + DEBOUNCE_SECONDS

    def publish_genres(self):
        self._genres_changed = False
        try:
            log.debug("pictures for %d genres" % genres.publish(self._window, self._library))
        except Exception as error:
            log.warning("genre pictures failed: %r" % error)

    def tick(self):
        """Do what is due. Returns how long to wait until the next call."""
        if time.time() >= self._clock_at:
            self._clock_at = time.time() // 60 * 60 + 60
            try:
                self.update_clock()
            except Exception as error:
                log.warning("clock update failed: %r" % error)
        if self._bump_at is not None and time.monotonic() >= self._bump_at:
            self.bump()
        if self._rows.step():
            return BUSY_SECONDS
        if self._genres_changed and self._bump_at is None:
            self.publish_genres()
        return POLL_SECONDS

    def stop(self):
        self._rows.clear()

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
    while not monitor.waitForAbort(monitor.tick()):
        pass
    monitor.stop()
    defaults.confirm()
