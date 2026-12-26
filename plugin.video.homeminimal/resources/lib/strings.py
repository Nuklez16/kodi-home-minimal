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
    "unwatch_show": 32034,
}

SEARCH_PROMPT = 32020
CONTINUE_WATCHING = 32021
RECENT_SHOWS = 32022
RECENT_MOVIES = 32023
SEARCH = 32024


def get(string_id):
    return xbmcaddon.Addon("plugin.video.homeminimal").getLocalizedString(string_id)


def format_strings():
    addon = xbmcaddon.Addon("plugin.video.homeminimal")
    return {key: addon.getLocalizedString(string_id) or formatting.STRINGS[key]
            for key, string_id in FORMAT_IDS.items()}
