"""Has the rows of the home screen loaded one after the other (no xbmc imports).

A row asks this add-on for its films when its property hm.reload.<row> on the Home window gets a new value,
see HM_ContinuePathVar in the skin. Every request runs in a Python interpreter of its own. Python 3.12.0 to
3.12.6 can crash Kodi when an interpreter starts while others are going away, so there is only one at a time.
"""

ROWS = (501, 502, 503)
SHOWN = "hm.row"  # property with the row on screen
SECONDS = 0.5  # that a row must have been quiet before the next one starts
READY = "Window.IsActive(home) + !System.HasActiveModalDialog + [Library.HasContent(movies) | Library.HasContent(tvshows)]"


def key(row):
    return "hm.reload.%d" % row


class Rows(object):
    def __init__(self, window, condition, clock):
        """window: get/set/clearProperty; condition: like xbmc.getCondVisibility; clock: seconds"""
        self._window = window
        self._condition = condition
        self._clock = clock
        self._waiting = []
        self._token = ""
        self._loading = None
        self._quiet_since = 0

    def reload(self, token):
        """Ask for all rows again, first the one on screen."""
        shown = self._window.getProperty(SHOWN)
        self._token = token
        self._waiting = sorted(ROWS, key=lambda row: str(row) != shown)

    def step(self):
        """Start the next row if the last one is done. Returns True while a row is loading: call again soon."""
        now = self._clock()
        if self._loading:
            if self._condition("Container(%d).IsUpdating" % self._loading):
                self._quiet_since = now
            if now - self._quiet_since < SECONDS:
                return True
            self._loading = None
        # Away from the home screen its rows do not load; all would start at once on the way back.
        # And behind a dialog Kodi does not tell whether a row is updating.
        if self._waiting and self._condition(READY):
            self._loading = self._waiting.pop(0)
            self._quiet_since = now
            self._window.setProperty(key(self._loading), self._token)
            return True
        return False

    def clear(self):
        """Without the service the rows wait for the next one."""
        self._waiting = []
        for row in ROWS:
            self._window.clearProperty(key(row))
