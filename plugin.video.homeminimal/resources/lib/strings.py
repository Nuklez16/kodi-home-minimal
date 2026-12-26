"""Localised strings from resources/language, falling back to English."""
import xbmcaddon

from resources.lib import formatting

FORMAT_IDS = {
    "hours": 32000,
    "minutes": 32001,
    "min_left": 32002,
    "new_episode": 32003,
    "new_episodes": 32004,
    "all_watched": 32005,
    "season": 32006,
    "seasons": 32007,
    "episode_code": 32008,
    "resume_episode": 32030,
    "play_episode": 32031,
    "resume": 32032,
    "watch_show": 32033,
    "up_next": 32080,
    "unwatch_show": 32034,
}

SEARCH_PROMPT = 32020
CONTINUE_WATCHING = 32021
RECENT_SHOWS = 32022
RECENT_MOVIES = 32023
SEARCH = 32024
# The rows of the home screen (homerows.py) and its settings: ids 32080-32099
ROW_TITLES = {"continue": CONTINUE_WATCHING, "recent_shows": RECENT_SHOWS, "recent_movies": RECENT_MOVIES,
              "favourites": 32081, "unwatched": 32082, "again": 32083}
GENRE_ROW = 32084
GENRE_ROW_NONE = {"genre1": 32085, "genre2": 32086}
RESTORED = 32087
# The search page (search.py): ids 32060-32079
SEARCH_TITLE = 32060
SEARCH_TITLES = 32061
SEARCH_KEYBOARD = 32062


def get(string_id):
    return xbmcaddon.Addon("plugin.video.homeminimal").getLocalizedString(string_id)


def format_strings():
    addon = xbmcaddon.Addon("plugin.video.homeminimal")
    return {key: addon.getLocalizedString(string_id) or formatting.STRINGS[key]
            for key, string_id in FORMAT_IDS.items()}


# player.py: 32040-32059
PLAYER_IDS = {"external": 32040, "forced": 32041, "impaired": 32042, "unknown": 32043}
PLAYER_STRINGS = {"external": "External file", "forced": "Forced", "impaired": "For the hard of hearing", "unknown": "Unknown"}


def player_strings():
    return dict({key: get(string_id) or PLAYER_STRINGS[key] for key, string_id in PLAYER_IDS.items()},
                episode_code=get(FORMAT_IDS["episode_code"]) or formatting.STRINGS["episode_code"])
