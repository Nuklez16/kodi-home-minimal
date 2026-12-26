"""The choices on the settings page of the skin (SkinSettings.xml) that take more than a switch in the skin.

The page sends NotifyAll(plugin.video.homeminimal,home.<action>.<what>):

    home.toggle.<n>, home.up.<n>, home.down.<n>   the row at place n (1 is the first): on or off, or move it
    home.changed.rows        another switch of the home screen was used
    home.accent.<name>       colour: a file in colors/ of the skin, "red" for its own colours
    home.defaults.toggle     whether the helper may set Kodi settings, see defaults.py
    home.defaults.restore    put these settings back

And reads properties of the Home window:

    hm.set.<n>.title, hm.set.<n>.on   the rows from the top down
    hm.defaults                       1 when the helper may set Kodi settings
    hm.defaults.done                  "Done" after they were put back
"""
from resources.lib import homerows, log

PREFIX = "Other.home."
ACCENTS = ("red", "blue", "green", "purple", "amber")
ORDER = "HomeRows"  # text of the skin
NO_UP_NEXT = "HomeNoUpNext"  # switches of the skin
NO_WRAP = "HomeNoWrap"


def parse(method):
    """(action, what) of a notification from the settings page, else None."""
    if not method.startswith(PREFIX):
        return None
    action, _, what = method[len(PREFIX):].partition(".")
    if action in ("toggle", "up", "down"):
        if what.isdigit() and 1 <= int(what) <= len(homerows.ROWS):
            return action, int(what) - 1
    elif (action, what) in (("changed", "rows"), ("defaults", "toggle"), ("defaults", "restore")):
        return action, what
    elif action == "accent" and what in ACCENTS:
        return action, what
    return None


def change(layout, action, place):
    if action == "toggle":
        return homerows.toggled(layout, place)
    return homerows.moved(layout, place, -1 if action == "up" else 1)


class Kodi(object):
    """The parts that need Kodi."""

    def order(self):
        import xbmc
        return xbmc.getInfoLabel("Skin.String(%s)" % ORDER)

    def save_order(self, text):
        import xbmc
        xbmc.executebuiltin("Skin.SetString(%s,%s)" % (ORDER, text), True)

    def switched_on(self, name):
        import xbmc
        return xbmc.getCondVisibility("Skin.HasSetting(%s)" % name)

    def accent(self, name):
        """Kodi loads the skin again after this."""
        from resources.lib import defaults
        defaults.set_value("lookandfeel.skincolors", "SKINDEFAULT" if name == "red" else name)


def publish_rows(window, layout, titles):
    for place, (name, on) in enumerate(layout, 1):
        window.setProperty("hm.set.%d.title" % place, titles[name])
        window.setProperty("hm.set.%d.on" % place, "1" if on else "")


def publish_defaults(window, allowed, done=""):
    window.setProperty("hm.defaults", "1" if allowed else "")
    window.setProperty("hm.defaults.done", done)


def handle_defaults(what, window, done):
    from resources.lib import defaults
    if what == "restore":
        defaults.restore()
        publish_defaults(window, False, done)
    else:
        allowed = not defaults.allowed()
        defaults.allow(allowed)
        publish_defaults(window, allowed)
    log.debug("Kodi settings: %s" % what)
