"""Build xbmcgui.ListItems from listing entries."""
import xbmcgui

from resources.lib import formatting, log, strings


def build(entry):
    record = entry["record"]
    item = xbmcgui.ListItem(label=entry["label"], label2=entry["sub"],
                            path=entry["url"], offscreen=True)
    item.setIsFolder(entry["is_folder"])
    tag = item.getVideoInfoTag()
    tag.setMediaType(entry["mediatype"])
    if entry["dbid"] is not None:
        tag.setDbId(entry["dbid"])
    tag.setTitle(entry["title"])
    tag.setPlot(record.get("plot") or "")
    if entry.get("tvshowtitle"):
        tag.setTvShowTitle(entry["tvshowtitle"])
    if (record.get("year") or 0) > 0:
        tag.setYear(record["year"])
    if record.get("genre"):
        tag.setGenres(record["genre"])
    if record.get("rating"):
        tag.setRating(float(record["rating"]))
    tag.setPlaycount(record.get("playcount") or 0)
    if record.get("lastplayed"):
        tag.setLastPlayed(record["lastplayed"])

    if entry["mediatype"] == "tvshow":
        total = record.get("episode") or 0
        watched = record.get("watchedepisodes") or 0
        item.setProperties({"TotalEpisodes": str(total),
                            "WatchedEpisodes": str(watched),
                            "UnWatchedEpisodes": str(max(0, total - watched))})
    else:
        tag.setFilenameAndPath(entry.get("file") or entry["url"])
        if (record.get("runtime") or 0) > 0:
            tag.setDuration(int(record["runtime"]))
        position, total = formatting.resume_times(record)
        if position > 0 and total > 0:
            tag.setResumePoint(float(position), float(total))
        if entry["mediatype"] == "episode":
            if record.get("season") is not None:
                tag.setSeason(record["season"])
            if record.get("episode") is not None:
                tag.setEpisode(record["episode"])
            if record.get("firstaired"):
                tag.setFirstAired(record["firstaired"])
        item.setProperty("IsPlayable", "true")
        # "33 min left" on its own, for views that show the episode code elsewhere.
        item.setProperty("hm.left", formatting.time_left(record, _format_strings()))

    if "loop" in entry:
        item.setProperty("hm.loop", str(entry["loop"]))
    item.setProperty("hm.facts", entry["facts"])
    item.setProperty("hm.sub", entry["sub"])
    item.setArt(entry["art"])
    return item


_strings = None


def _format_strings():
    global _strings
    if _strings is None:
        _strings = strings.format_strings()
    return _strings


def directory_items(entries):
    """(url, ListItem, isFolder) tuples; a bad record is skipped, not fatal."""
    result = []
    for entry in entries:
        if not entry["url"]:
            log.warning("skipping %s without a file: %s" % (entry["mediatype"], entry["label"]))
            continue
        try:
            result.append((entry["url"], build(entry), entry["is_folder"]))
        except Exception as error:  # one odd record must not empty the widget
            log.warning("skipping %r: %r" % (entry["label"], error))
    return result
