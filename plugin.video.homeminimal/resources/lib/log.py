"""xbmc.log with an addon prefix."""

PREFIX = "[plugin.video.homeminimal] "


def _log(message, level_name):
    try:
        import xbmc
    except ImportError:  # unit tests
        return
    xbmc.log(PREFIX + message, getattr(xbmc, level_name))


def debug(message):
    _log(message, "LOGDEBUG")


def warning(message):
    _log(message, "LOGWARNING")


def info(message):
    _log(message, "LOGINFO")
