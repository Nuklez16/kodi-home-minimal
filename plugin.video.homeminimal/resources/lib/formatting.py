"""Pure formatting and merging logic. Must not import any xbmc module."""

SEPARATOR = " \u00b7 "

# English defaults. The plugin replaces these with the strings.po translations.
STRINGS = {
    "hours": "{n} h",
    "minutes": "{n} min",
    "min_left": "{time} left",
    "new_episode": "{n} new episode",
    "new_episodes": "{n} new episodes",
    "all_watched": "All watched",
    "up_next": "Up next",
    "season": "{n} season",
    "seasons": "{n} seasons",
    "episode_code": "S{season} E{episode}",
    "resume_episode": "Resume {code}",
    "play_episode": "Play {code}",
    "resume": "Resume",
    "watch_show": "{watched} of {n} episodes are watched. Mark all as watched?",
    "unwatch_show": "All {n} episodes are watched. Mark all as not watched?",
}

WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")
SHORT_MONTHS = tuple(month[:3] for month in MONTHS)
TILE_CHARACTERS = 13  # that fit on a line of a button on the page of a show


def join(*parts):
    """Join the non-empty parts with a middle dot."""
    return SEPARATOR.join(str(p) for p in parts if p)


def _text(strings, key, **values):
    return (strings or STRINGS)[key].format(**values)


def duration(seconds, strings=None):
    """'1 h 52 min', '48 min', '2 h'; '' when unknown."""
    if not seconds or seconds <= 0:
        return ""
    total = max(1, int(seconds / 60.0 + 0.5))
    hours, minutes = divmod(total, 60)
    parts = []
    if hours:
        parts.append(_text(strings, "hours", n=hours))
    if minutes:
        parts.append(_text(strings, "minutes", n=minutes))
    return " ".join(parts)


def resume_times(item):
    """(position, total) in seconds; total falls back to the runtime."""
    resume = item.get("resume") or {}
    position = resume.get("position") or 0
    total = resume.get("total") or item.get("runtime") or 0
    return position, total


def time_left(item, strings=None):
    """'48 min left', or '' when not started or the length is unknown."""
    position, total = resume_times(item)
    if position <= 0 or total <= position:
        return ""
    return _text(strings, "min_left", time=duration(total - position, strings))


def clock_position(seconds):
    """'16:46' or '1:02:09'."""
    minutes, seconds = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return "%d:%02d:%02d" % (hours, minutes, seconds) if hours else "%d:%02d" % (minutes, seconds)


def year_text(item):
    year = item.get("year") or 0
    return str(year) if year > 0 else ""


def first_genre(item):
    genres = item.get("genre") or []
    return genres[0] if genres else ""


def episode_code(item, strings=None):
    season, episode = item.get("season"), item.get("episode")
    if season is None or episode is None or season < 0 or episode < 0:
        return ""
    return _text(strings, "episode_code", season=season, episode=episode)


def season_count(count, strings=None):
    if not count or count < 0:
        return ""
    return _text(strings, "season" if count == 1 else "seasons", n=count)


def new_episodes(count, strings=None):
    if not count or count < 0:
        return ""
    return _text(strings, "new_episode" if count == 1 else "new_episodes", n=count)


# Each *_lines function returns (facts, sub).

def movie_continue_lines(movie, strings=None):
    left = time_left(movie, strings)
    facts = join(year_text(movie), duration(movie.get("runtime"), strings),
                 first_genre(movie), left)
    return facts, left


def episode_continue_lines(episode, genre="", strings=None):
    code = episode_code(episode, strings)
    left = time_left(episode, strings)
    return join(code, episode.get("title"), genre, left), join(code, left)


def episode_lines(episode, genre="", strings=None):
    """An episode that was not begun."""
    code = episode_code(episode, strings)
    length = duration(episode.get("runtime"), strings)
    return join(code, episode.get("title"), genre, length), join(code, length)


def up_next_lines(episode, genre="", strings=None):
    facts, _ = episode_lines(episode, genre, strings)
    return facts, join(episode_code(episode, strings), _text(strings, "up_next"))


def movie_lines(movie, strings=None):
    """Recently added movies and movie search results."""
    year = year_text(movie)
    length = duration(movie.get("runtime"), strings)
    return join(year, length, first_genre(movie)), join(year, length)


def next_episode(episodes):
    """First unwatched episode in viewing order; specials only as a last resort."""
    unwatched = [e for e in episodes if not e.get("playcount")]
    if not unwatched:
        return None
    return min(unwatched, key=lambda e: (e.get("season", 0) == 0,
                                         e.get("season", 0), e.get("episode", 0)))


def one_per_show(episodes):
    """The episode of every show that was played last. An episode without a show stands for itself."""
    result, seen = [], set()
    for episode in sorted(episodes, key=lambda e: e.get("lastplayed") or "", reverse=True):
        show = episode.get("tvshowid", -1)
        if show not in seen or show < 0:
            seen.add(show)
            result.append(episode)
    return result


def up_next(shows, unwatched, started):
    """The next episode of the shows somebody is following: {show id: episode}, details of the episodes still missing.

    shows      begun but not finished
    unwatched  episodes of these shows
    started    the episode of each show that was left half way, see one_per_show

    A special is never next. A show goes on with the episode that was left half way, unless another one was
    played after it and a new one is next, as on the page of the show.
    """
    by_show = {}
    for episode in unwatched:
        if (episode.get("season") or 0) > 0:
            by_show.setdefault(episode.get("tvshowid"), []).append(episode)
    half_way = {episode.get("tvshowid"): episode for episode in started}
    result = {}
    for show in shows:
        episode = next_episode(by_show.get(show["tvshowid"], []))
        if not episode or resume_times(episode)[0] > 0:
            continue
        other = half_way.get(show["tvshowid"])
        if other and (show.get("lastplayed") or "") <= (other.get("lastplayed") or ""):
            continue
        result[show["tvshowid"]] = episode
    return result


def episode_to_play(episodes):
    """What to go on with: the episode left half way if that was the last one played, else the next unwatched."""
    started = [e for e in episodes if resume_times(e)[0] > 0]
    if started:
        latest = max(started, key=lambda e: e.get("lastplayed") or "")
        if all((e.get("lastplayed") or "") <= (latest.get("lastplayed") or "") for e in episodes):
            return latest
    return next_episode(episodes)


def play_lines(episode, strings=None):
    """The two lines on the button that plays it: ('Resume S3 E2', '33 min left') or ('Play S1 E1', '')."""
    code = episode_code(episode, strings)
    if resume_times(episode)[0] <= 0:
        return _text(strings, "play_episode", code=code), ""
    label = _text(strings, "resume_episode", code=code)
    if len(label) > TILE_CHARACTERS:
        return _text(strings, "resume"), code
    return label, time_left(episode, strings)


def show_status(show, upcoming=None, strings=None):
    """'6 new episodes', 'S2 E4' or 'All watched'."""
    total = show.get("episode") or 0
    watched = show.get("watchedepisodes") or 0
    if total <= 0:
        return ""
    if watched >= total:
        return _text(strings, "all_watched")
    if watched <= 0:
        return new_episodes(total, strings)
    if upcoming:
        return episode_code(upcoming, strings)
    return ""


def show_lines(show, seasons, upcoming=None, strings=None):
    """Recently added TV shows."""
    status = show_status(show, upcoming, strings)
    facts = join(year_text(show), season_count(seasons, strings), first_genre(show), status)
    return facts, status


def show_search_lines(show, seasons, strings=None):
    count = season_count(seasons, strings)
    return join(year_text(show), count, first_genre(show)), count


def merge_continue(movies, episodes, limit=20):
    """Merge in-progress movies and episodes, most recently played first.

    Returns [(kind, item)]. 'lastplayed' is 'YYYY-MM-DD HH:MM:SS' so it sorts
    as text; items never played (empty value) go last.
    """
    merged = [("movie", m) for m in movies] + [("episode", e) for e in episodes]
    merged.sort(key=lambda pair: pair[1].get("lastplayed") or "", reverse=True)
    return merged[:limit]


def clock_text(hour, minute, use_24h=False):
    """'8:42 pm' or '20:42'."""
    if use_24h:
        return "%02d:%02d" % (hour, minute)
    return "%d:%02d %s" % (hour % 12 or 12, minute, "am" if hour < 12 else "pm")


def uses_24h(region_time_format):
    """True for Kodi region time formats such as 'HH:mm:ss' or '%H:%M:%S'."""
    return "H" in (region_time_format or "")


def date_text(date, weekdays=WEEKDAYS, months=MONTHS):
    """'Sat 26 December' (weekdays Monday first)."""
    return "%s %d %s" % (weekdays[date.weekday()], date.day, months[date.month - 1])


def short_date(text, months=SHORT_MONTHS):
    """'3 Jan 2025' from '2025-01-03' or '2025-01-03 20:15:00', '' for anything else."""
    try:
        year, month, day = (int(part) for part in (text or "")[:10].split("-"))
    except ValueError:
        return ""
    if year < 1 or not 1 <= month <= 12 or not 1 <= day <= 31:
        return ""
    return "%d %s %d" % (day, months[month - 1], year)
