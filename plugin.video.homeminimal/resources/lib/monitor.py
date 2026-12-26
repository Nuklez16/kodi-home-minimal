"""Home window properties: hm.time, hm.date, hm.reload, and those of rows.py, choices.py, page.py and genres.py."""
import datetime
import json
import os
import time

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import choices, defaults, formatting, genres, homerows, log, page, player, rows, strings
from resources.lib.library import Library

HOME = 10000
ADDON_ID = "plugin.video.homeminimal"
DEBOUNCE_SECONDS = 1.0
POLL_SECONDS = 0.5
BUSY_SECONDS = 0.1  # while the rows of the home screen load
NOTIFICATIONS = ("VideoLibrary.OnUpdate", "VideoLibrary.OnRemove", "Player.OnStop")
# Kodi asks for all rows of the home screen again after these, see Rows.rest
STIRRING = NOTIFICATIONS + ("Player.OnPlay", "Player.OnResume", "VideoLibrary.OnScanFinished", "VideoLibrary.OnCleanFinished",
                            "VideoLibrary.OnRefresh")
SETTLE_MILLISECONDS = 150  # for the lists of the home screen to notice that their address is gone
ADDRESS = "plugin://%s/?" % ADDON_ID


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
        self._player = player.Player(self._window, self._library)
        self._genres_changed = True
        self._bump_at = None
        self._clock_at = 0
        self._day = ""
        self._kodi = choices.Kodi()
        self._largest_genres = None  # until somebody asks
        self._favourites_file = xbmcvfs.translatePath("special://profile/favourites.xml")
        self._favourites_state = self._favourites_date()

    # ---- rows of the home screen ----

    def _favourites_date(self):
        try:
            return os.stat(self._favourites_file).st_mtime_ns
        except OSError:
            return 0

    def _genre_names(self):
        if self._largest_genres is None:
            self._largest_genres = homerows.largest_genres(self._library.titles_with_genres("movie"))
        return self._largest_genres

    def _title(self, name, genre_names):
        if name in homerows.GENRES:
            place = homerows.GENRES.index(name)
            if place < len(genre_names):
                return strings.get(strings.GENRE_ROW).format(genre=genre_names[place])
            return strings.get(strings.GENRE_ROW_NONE[name])
        return strings.get(strings.ROW_TITLES[name])

    def _look(self, asked):
        """What the service sees in a row, see Rows. If that fails the row gets its chance anyway."""
        try:
            return homerows.fingerprint_of(asked, self._library, strings.format_strings())
        except Exception as error:
            log.warning("%s: %r" % (asked, error))
            return "failed-%d" % time.time_ns()

    def _reload_rows(self, token, layout=None):
        layout = layout or homerows.parse(self._kodi.order())
        names = self._genre_names()
        choices.publish_rows(self._window, layout, {name: self._title(name, names) for name in homerows.NAMES})
        up_next = not self._kodi.switched_on(choices.NO_UP_NEXT)
        wrap = not self._kodi.switched_on(choices.NO_WRAP)
        found = []
        for name, on in layout:
            asked = homerows.query(name, names, up_next, wrap, self._day)
            if on and asked:
                found.append(rows.Row(name, self._title(name, names), ADDRESS + asked,
                                      lambda asked=asked: self._look(asked)))
        self._rows.reload(token, found)

    def _choose(self, action, what):
        """Something was chosen on the settings page of the skin."""
        if action == "accent":
            self._rows.rest()  # Kodi loads the skin anew: all rows would load at once
            self._kodi.accent(what)
        elif action == "defaults":
            choices.handle_defaults(what, self._window, strings.get(strings.RESTORED))
        else:
            layout = homerows.parse(self._kodi.order())
            if action != "changed":
                layout = choices.change(layout, action, what)
                self._kodi.save_order(homerows.text(layout))
            self._reload_rows(str(time.time_ns()), layout)

    # ---- the rest ----

    def update_clock(self):
        now = datetime.datetime.now()
        if self._day != now.date().isoformat():
            if self._day:
                self.schedule_bump()  # some rows have other films every day
            self._day = now.date().isoformat()
        use_24h = formatting.uses_24h(xbmc.getRegion("time"))
        self._window.setProperty("hm.time", formatting.clock_text(now.hour, now.minute, use_24h))
        # Kodi strings: 41-47 short weekdays from Monday, 21-32 months.
        self._window.setProperty("hm.date", formatting.date_text(
            now, _localized(41, formatting.WEEKDAYS), _localized(21, formatting.MONTHS)))

    def bump(self):
        self._bump_at = None
        token = str(time.time_ns())
        self._window.setProperty("hm.reload", token)  # for the lists outside the home screen
        try:
            self._reload_rows(token)
        except Exception as error:
            log.warning("rows of the home screen failed: %r" % error)
        log.debug("widgets asked to reload")

    def schedule_bump(self, titles=False):
        """Bump once, a moment after the last of a burst of events."""
        self._genres_changed = self._genres_changed or titles
        if titles:
            self._largest_genres = None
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
        try:
            self._player.step()
        except Exception as error:
            log.warning("player failed: %r" % error)
        if self._favourites_state != self._favourites_date():
            self._favourites_state = self._favourites_date()
            self._rows.look_again("favourites")
        if self._rows.step():
            return BUSY_SECONDS
        if self._genres_changed and self._bump_at is None:
            self.publish_genres()
        return POLL_SECONDS

    def stop(self):
        self._player.stop()
        self._rows.clear()

    def onScanFinished(self, library):
        self.schedule_bump(titles=True)

    def onCleanFinished(self, library):
        self.schedule_bump(titles=True)

    def onNotification(self, sender, method, data):
        try:
            self._player.notify(sender, method)
        except Exception as error:
            log.warning("%s failed: %r" % (method, error))
        if method in STIRRING and not xbmc.getCondVisibility("Window.IsActive(home)"):
            self._rows.rest()
        if method in NOTIFICATIONS:
            self.schedule_bump(titles=changes_titles(method, data))
        elif sender == ADDON_ID:
            try:
                choice = choices.parse(method)
                if choice:
                    self._choose(*choice)
                    return
                if method.startswith("Other.page.watched."):
                    self._rows.rest()
                    xbmc.sleep(SETTLE_MILLISECONDS)
                page.handle(method, self._window, self._library)
            except Exception as error:
                log.warning("%s failed: %r" % (method, error))


def run():
    defaults.apply_once()
    monitor = HomeMonitor()
    monitor.update_clock()  # sets the day the rows are for
    choices.publish_defaults(xbmcgui.Window(HOME), defaults.allowed())
    monitor.bump()
    while not monitor.waitForAbort(monitor.tick()):
        pass
    monitor.stop()
    defaults.confirm()
