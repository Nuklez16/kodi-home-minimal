"""Has the rows of the home screen loaded one after the other (no xbmc imports).

A row asks this add-on for its films when its property hm.path.<list> on the Home window gets a new value, see
HM_HomePath501Var in the skin. Every request runs in a Python interpreter of its own. Python 3.12.0 to 3.12.6 can
crash Kodi when an interpreter starts while others are going away, so there is only one at a time.

Before a row is asked for, the service itself looks what would be in it (homerows.fingerprint). An empty row and one that
did not change need no request at all.

Kodi also has every list with films ask again by itself, all at once, when something in the library changes and at
the start and the end of playback. A list without an address cannot, so rest() takes the address from the rows
that are not on the screen. They get it back one by one.

    hm.path.<list>   address of the row, empty while it has nothing to show or waits
    hm.title.<list>  its name
    hm.row           the list on screen, set by the skin
    hm.wait          1 while the row to begin with is not there yet
    hm.rows          1 while this looks after the rows
    hm.rows.empty    1 when no row has anything in it
"""

SLOTS = tuple(range(501, 509))
SHOWN = "hm.row"
WAIT = "hm.wait"
ALIVE = "hm.rows"
EMPTY = "hm.rows.empty"
SECONDS = 0.5  # that a row must have been quiet before the next one starts
READY = "Window.IsActive(home) + !System.HasActiveModalDialog + [Library.HasContent(movies) | Library.HasContent(tvshows)]"


def key(slot):
    return "hm.path.%d" % slot


def title_key(slot):
    return "hm.title.%d" % slot


class Row(object):
    def __init__(self, name, title, path, look):
        """path: address without the token; look: returns the fingerprint of the content, "" for an empty row"""
        self.name, self.title, self.path, self.look = name, title, path, look


class Rows(object):
    def __init__(self, window, condition, clock):
        """window: get/set/clearProperty; condition: like xbmc.getCondVisibility; clock: seconds"""
        self._window = window
        self._condition = condition
        self._clock = clock
        self._rows = {}  # list: Row
        self._loaded = {}  # list: (address without the token, fingerprint)
        self._waiting = []
        self._token = ""
        self._loading = None
        self._quiet_since = 0
        self._away = True

    # ---- what to show ----

    def reload(self, token, rows):
        """Look at all rows again, first the one on screen. rows: the ones that are on, from the top."""
        self._token = token
        self._window.setProperty(ALIVE, "1")
        before = {slot: row.name for slot, row in self._rows.items()}
        after = dict(zip(SLOTS, rows))
        self._rows = after
        if before and before != {slot: row.name for slot, row in after.items()}:
            self._follow(before)
        for slot in SLOTS:
            row = after.get(slot)
            self._set(title_key(slot), row.title if row else "")
            if not row or (slot in before and before[slot] != row.name):  # not the films of one row under the name of another
                self._take(slot)
                self._loaded.pop(slot, None)
        self._waiting = self._order(after)
        self._announce_wait()
        if not after:
            self._window.setProperty(EMPTY, "1")

    def _follow(self, before):
        """The rows have changed places: go on with the one that was on screen, or the first."""
        shown = self._shown()
        place = next((slot for slot, row in self._rows.items() if row.name == before.get(shown)), None)
        self._set(SHOWN, str(place) if place else "")

    def _shown(self):
        text = self._window.getProperty(SHOWN)
        return int(text) if text.isdigit() else None

    def _order(self, slots):
        """The row on screen, the ones next to it, then on downwards."""
        slots = sorted(slots)
        shown = self._shown()
        if not shown:
            return slots
        slots = [slot for slot in slots if slot >= shown] + [slot for slot in slots if slot < shown]
        below = 2 if shown in slots else 1
        return slots[:below] + slots[-1:] + slots[below:-1] if len(slots) > below + 1 else slots

    def rest(self):
        """Keep Kodi from asking for all rows at once: something is about to change, or the home screen is not there."""
        for slot in SLOTS:
            if slot != self._shown() and self._window.getProperty(key(slot)):
                self._take(slot)

    def look_again(self, name):
        """Look at one row again."""
        self._waiting += [slot for slot, row in self._rows.items() if row.name == name and slot not in self._waiting]

    # ---- one after the other ----

    def step(self):
        """Go on with the next row if the last one is done. Returns True while there is something to do: call again soon."""
        now = self._clock()
        if self._loading:
            if self._condition("Container(%d).IsUpdating" % self._loading):
                self._quiet_since = now
            if now - self._quiet_since < SECONDS:
                return True
            self._loading = None
            self._announce_wait()
        # Away from the home screen its rows do not load; all would start at once on the way back.
        # And behind a dialog Kodi does not tell whether a row is updating.
        if not self._condition(READY):
            self._away = True
            return False
        if self._away:
            self._away = False
            if self._shown() in self._loaded:  # Kodi may ask for the row on screen by itself now
                self._loading = self._shown()
                self._quiet_since = now
                return True
        for slot in sorted(self._loaded):  # taken by rest(), or by the skin when it was loaded anew
            if slot not in self._waiting and not self._window.getProperty(key(slot)):
                self._waiting = self._order(set(self._waiting) | {slot})
        if not self._waiting:
            return False
        slot = self._waiting.pop(0)
        row = self._rows[slot]
        fingerprint = row.look()
        state = (row.path, fingerprint)
        if fingerprint == "" or not row.path:
            self._take(slot)
            self._loaded.pop(slot, None)
        elif self._loaded.get(slot) != state or not self._window.getProperty(key(slot)):
            self._loaded[slot] = state
            self._loading = slot
            self._quiet_since = now
            self._window.setProperty(key(slot), "%s&reload=%s" % (row.path, self._token))
        self._set(EMPTY, "" if self._loaded or self._waiting else "1")
        if not self._loading:
            self._announce_wait()
        return True

    def _announce_wait(self):
        """The skin puts the focus on the first row with something in it, but not before this one had its turn."""
        first = self._waiting[0] if self._waiting else None
        shown = self._shown() if self._shown() in self._rows else None
        waiting = first is not None and (first == shown or (shown is None and (not self._loaded or first < min(self._loaded))))
        self._set(WAIT, "1" if waiting and not self._window.getProperty(key(first)) else "")

    def _take(self, slot):
        self._set(key(slot), "")

    def _set(self, name, value):
        if self._window.getProperty(name) == value:
            return
        if value:
            self._window.setProperty(name, value)
        else:
            self._window.clearProperty(name)

    def clear(self):
        """Without the service the rows wait for the next one."""
        self._waiting, self._loaded, self._rows = [], {}, {}
        for name in [key(slot) for slot in SLOTS] + [title_key(slot) for slot in SLOTS] + [ALIVE, WAIT, EMPTY]:
            self._window.clearProperty(name)
