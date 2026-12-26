"""What the skin adds to playback: the next episode, skipping the intro, and the panel with sound and subtitles.

The skin sends NotifyAll(plugin.video.homeminimal,player.<action>[.<number>]). It reaches the service that is
running anyway, so no script has to start during playback. The answers are properties of the Home window:

    hm.next.code, hm.next.title         the episode after this one, "S3 E3" and its name (dialog 1190)
    hm.next.offer                       1 while it is time for it but the playback controls are open: they show it then
    hm.skip                             "intro", or the number of the next chapter where chapters have no names (dialog 1191)
    hm.audio.<n>, hm.audio.<n>.sub      sound tracks in the order of Kodi, from 0: language, details (dialog 1192)
    hm.subtitle.<n>, hm.subtitle.<n>.sub
    hm.audio.on, hm.subtitle.on         the current one, "t0"; subtitles: empty when they are off
    hm.audio.row, hm.subtitle.row       its row in the panel
    hm.tracks                           1 while the others are filled in

The next episode. Kodi's setting "Play next video automatically" (videoplayer.autoplaynextitem) decides whether
it starts by itself at the end. Kodi can only do that when it was started from a list; from the home screen or a page
there is no list, so then the service puts the next episode behind the current one, if the setting is on for episodes.
"""
import datetime
import re
import time

from resources.lib import formatting

PREFIX = "Other.player."
SKIN = "skin.home.minimal"
ADDON_ID = "plugin.video.homeminimal"
NEXT, SKIP, TRACKS = 1190, 1191, 1192  # dialogs of the skin
OSD = 12901  # videoosd

NEXT_SECONDS = 30  # before the end
SHORTEST = 60  # seconds; nothing is offered in a video shorter than this
CREDITS_SECONDS = 600  # a chapter with credits further than this from the end is not the end
INTRO_SECONDS = 180  # a longer chapter is not an intro
INTRO_SHOWN = 10  # seconds the button stays
STEP_SECONDS = 1.0
SETTLE = (2.0, 10.0)  # seconds after "Play now" to look at what Kodi saved about the episode before
MOST_AUDIO, MOST_SUBTITLES = 16, 60  # rows in the panel
AUTOPLAY_EPISODES = 2  # in videoplayer.autoplaynextitem

INTRO = re.compile(r"(intro|op(ening)?( (credits|titles?|theme|song|sequence))?|title sequence|(main )?titles?|"
                   r"theme( song)?|vorspann|g[ée]n[ée]rique( de d[ée]but)?|sigla)( ?\d+)?$", re.I)
CREDITS = re.compile(r"((end(ing)?|closing) (credits|titles?|theme|song)|credits|ed|ending|outro|abspann|"
                     r"g[ée]n[ée]rique de fin|titoli di coda)( ?\d+)?$", re.I)
NO_NAME = re.compile(r"(\w+ ?)?[\d:.,\s]*$")  # "", "Chapter 1", "00:01:30.000"

CODECS = {"aac": "AAC", "ac3": "Dolby Digital", "eac3": "Dolby Digital Plus", "eac3_ddp_atmos": "Dolby Atmos",
          "truehd": "Dolby TrueHD", "truehd_atmos": "Dolby Atmos", "dts": "DTS", "dca": "DTS", "dtshd_ma": "DTS-HD MA",
          "dtshd_hra": "DTS-HD HRA", "dtshd_ma_x": "DTS:X", "dtshd_ma_x_imax": "DTS:X", "flac": "FLAC", "opus": "Opus",
          "vorbis": "Vorbis", "mp3": "MP3", "mp2": "MP2", "alac": "ALAC"}
CHANNELS = {1: "1.0", 2: "2.0", 6: "5.1", 7: "6.1", 8: "7.1"}
# Kodi puts a name together from codec and channels when the file has none: "AC3 5.1(side)"
MADE_UP = re.compile(r"[\w\s./+:-]*?\b(mono|stereo|downmix|quad|[2-9]\.[0-2]|\d+ channels)(\(\w+\))?$", re.I)


# ==================== Episodes ====================

def following(current, episodes):
    """The episode after this one, else None. Specials only follow specials."""
    def place(episode):
        return episode.get("season") or 0, episode.get("episode") or 0

    special = place(current)[0] == 0
    later = [episode for episode in episodes
             if place(episode) > place(current) and (place(episode)[0] == 0) == special
             # two episodes in one file: both have been playing
             and not (current.get("file") and episode.get("file") == current["file"])]
    return min(later, key=place) if later else None


def watched_once(playcount, now):
    """Values that leave an episode watched, whatever Kodi has saved about it by now."""
    return {"playcount": playcount + 1, "lastplayed": now.strftime("%Y-%m-%d %H:%M:%S"),
            "resume": {"position": 0, "total": 0}}


# ==================== Chapters ====================

def chapter_starts(ranges, count, total):
    """First second of every chapter from the infolabel Player.Chapters, [] when it does not fit the number of chapters.

    The label has pairs of percentages, from the chapter before to this one, without a pair for a chapter at 0.
    """
    try:
        numbers = [float(part) for part in ranges.split(",")] if ranges else []
    except ValueError:
        return []
    starts = [0.0] + numbers[1::2]
    if len(starts) == count + 1:
        starts = starts[1:]
    return [start * total / 100 for start in starts] if len(starts) == count else []


def chapter_at(position, starts):
    """Number of the chapter from 1, 0 before the first or without any."""
    return sum(1 for start in starts if start <= position)


def to_skip(name, chapter, starts, episode):
    """What the button in this chapter says: "intro", the number of the next chapter, or "" for no button.

    Kodi cannot find an intro. A chapter that is called one is offered as that. Without names the first
    chapter of an episode is offered as what it is, a short chapter, since it can also be the story.
    name is None while it is not known.
    """
    if name is None or not 1 <= chapter < len(starts) or starts[chapter] - starts[chapter - 1] > INTRO_SECONDS:
        return ""
    if INTRO.match(name):
        return "intro"
    if chapter == 1 and episode and NO_NAME.match(name):
        return "2"
    return ""


def near_end(position, total, name):
    """Whether it is time for the next episode: the last seconds, or a chapter with the credits."""
    left = total - position
    if total < SHORTEST or left < 1:
        return False
    return left <= NEXT_SECONDS or bool(position > total / 2 and left <= CREDITS_SECONDS and CREDITS.match(name or ""))


# ==================== Tracks ====================

def audio_lines(stream, language):
    """('English', 'Dolby Digital 5.1 · Commentary')."""
    codec = (stream.get("codec") or "").lower()
    codec = CODECS.get(codec) or ("PCM" if codec.startswith("pcm") else codec.upper())
    channels = stream.get("channels") or 0
    details = " ".join(part for part in (codec, CHANNELS.get(channels) or (str(channels) if channels else "")) if part)
    name = (stream.get("name") or "").strip()
    if MADE_UP.match(name) or name.lower() == language.lower():
        name = ""
    return (language, formatting.join(details, name)) if language else (name or details, details if name else "")


def subtitle_lines(stream, language, texts):
    name = (stream.get("name") or "").strip()
    name = "" if name.lower() == language.lower() else name
    if name.lower() == "(external)":
        name = texts["external"]
    flags = [texts[key] for flag, key in (("isforced", "forced"), ("isimpaired", "impaired"))
             if stream.get(flag) and texts[key].lower() not in name.lower()]
    if not language:
        language, name = name or texts["unknown"], ""
    return language, formatting.join(name, *flags)


def track_properties(found, language, texts):
    """Properties of the panel from Player.GetProperties. language: code to name."""
    values = {}
    audio = (found.get("audiostreams") or [])[:MOST_AUDIO]
    subtitles = (found.get("subtitles") or [])[:MOST_SUBTITLES]
    for stream in audio:
        values["hm.audio.%d" % stream["index"]], values["hm.audio.%d.sub" % stream["index"]] = (
            audio_lines(stream, language(stream.get("language") or "")))
    for stream in subtitles:
        values["hm.subtitle.%d" % stream["index"]], values["hm.subtitle.%d.sub" % stream["index"]] = (
            subtitle_lines(stream, language(stream.get("language") or ""), texts))
    on = (found.get("currentaudiostream") or {}).get("index")
    values["hm.audio.on"] = "" if on is None else "t%d" % on
    values["hm.audio.row"] = str(on or 0)
    on = (found.get("currentsubtitle") or {}).get("index") if found.get("subtitleenabled") and subtitles else None
    values["hm.subtitle.on"] = "" if on is None else "t%d" % on
    values["hm.subtitle.row"] = "0" if on is None else str(on + 1)  # after "Off"
    values["hm.tracks"] = "1"
    return values


def parse(method):
    """(action, number or None) of a notification from the skin, else None."""
    if not method.startswith(PREFIX):
        return None
    parts = method[len(PREFIX):].split(".")
    if parts[0] in ("next", "hide", "skip", "tracks", "off") and len(parts) == 1:
        return parts[0], None
    if parts[0] in ("audio", "subtitle", "movie", "episode") and len(parts) == 2 and parts[1].isdigit():
        return parts[0], int(parts[1])
    return None


# ==================== Playback ====================

class Kodi(object):
    """The parts that need Kodi, apart from JSON-RPC."""

    def ours(self):
        """Another skin has none of the dialogs."""
        import xbmc
        return xbmc.getSkinDir() == SKIN

    def times(self):
        """(position, length) in seconds, None when nothing plays."""
        import xbmc
        try:
            player = xbmc.Player()
            return player.getTime(), player.getTotalTime()
        except RuntimeError:
            return None

    def label(self, name):
        import xbmc
        return xbmc.getInfoLabel(name)

    def condition(self, text):
        import xbmc
        return bool(xbmc.getCondVisibility(text))

    def seek(self, seconds):
        import xbmc
        xbmc.Player().seekTime(seconds)

    def run(self, builtin):
        import xbmc
        xbmc.executebuiltin(builtin)

    def language(self, code):
        import xbmc
        if code in ("", "und", "unk"):
            return ""
        return xbmc.convertLanguage(code, xbmc.ENGLISH_NAME) or code

    def texts(self):
        from resources.lib import strings
        return strings.player_strings()


class Player(object):
    """step() is called all the time, notify() for every notification, both in the thread of the service."""

    def __init__(self, window, library, kodi=None, clock=time.monotonic):
        self._window = window
        self._library = library
        self._kodi = kodi or Kodi()
        self._clock = clock
        self._step_at = 0
        self._published = set()
        self._finished = None  # (episode id, playcount before, times to look at it)
        self._reset()

    def _reset(self):
        self._item = None  # what plays
        self._next = None  # the episode after it
        self._place = None  # where that is in the list of Kodi
        self._open = None  # the dialog this put on the screen
        self._since = 0
        self._done = set()  # what was offered already
        self._names = {}  # of the chapters so far

    # ---- notifications ----

    def notify(self, sender, method):
        """sender: "xbmc" for Kodi's own. Returns True for a notification of the skin's."""
        if method == "Player.OnAVStart":
            self._begin()
        elif method == "Player.OnStop":
            self._end()
        request = parse(method) if sender == ADDON_ID else None
        if request is None:
            return False
        action, number = request
        if action == "next":
            self._play_next()
        elif action == "hide":
            self._done.add(NEXT)
            self._offer(False)
        elif action == "skip":
            self._skip()
        elif action in ("movie", "episode"):  # from the start, without the question of Kodi 20
            self._library.play(action, number)
        else:
            if action == "audio":
                self._library.player("Player.SetAudioStream", stream=number)
            elif action == "subtitle":
                self._library.player("Player.SetSubtitle", subtitle=number, enable=True)
            elif action == "off":
                self._library.player("Player.SetSubtitle", subtitle="off")
            self._publish_tracks()
        return True

    def _begin(self):
        self._close()
        self._offer(False)
        self._reset()
        if not self._kodi.ours():
            return
        self._item = self._library.playing()
        if self._item and self._item.get("type") == "episode" and (self._item.get("id") or 0) > 0:
            self._find_next()
        if self._next:
            self._window.setProperty("hm.next.code", formatting.episode_code(self._next, self._kodi.texts()))
            self._window.setProperty("hm.next.title", self._next.get("title") or "")

    def _end(self):
        """OnStop also comes between two videos; then OnAVStart follows."""
        self._close()
        self._reset()
        self._kodi.run("Dialog.Close(%d)" % TRACKS)
        self._clear()

    def _find_next(self):
        """What Kodi would play next if it has a list, else the next episode of the show."""
        items, position, plain = self._library.queue()
        if not plain:  # shuffled or repeated
            return
        if 0 <= position < len(items) - 1:
            upcoming = items[position + 1]
            if upcoming.get("type") == "episode" and (upcoming.get("id") or 0) > 0:
                self._next, self._place = upcoming, position + 1
            return
        episodes = self._library.show_files(self._item.get("tvshowid"))
        self._next = following(self._item, episodes)
        if self._next and position >= 0 and AUTOPLAY_EPISODES in self._library.autoplay():
            if all(item.get("type") == "episode" and item.get("tvshowid") == self._item.get("tvshowid") for item in items):
                self._library.append(self._next["episodeid"])
                self._place = position + 1

    # ---- what the buttons do ----

    def _play_next(self):
        if not self._next:
            return
        self._finished = (self._item["id"], self._item.get("playcount") or 0,
                          [self._clock() + seconds for seconds in SETTLE])
        self._done.add(NEXT)
        if self._place is not None:
            self._library.player("Player.GoTo", to=self._place)
        else:
            self._library.play("episode", self._next.get("episodeid") or self._next.get("id"))

    def _skip(self):
        if self._item:
            _, chapter, starts = self._chapters(self._kodi.times())
            if 1 <= chapter < len(starts):
                self._kodi.seek(starts[chapter])
        self._close()

    def _settle(self):
        """The episode before was finished with "Play now". Kodi may have saved it as watched, or as stopped here."""
        title_id, playcount, moments = self._finished
        if self._clock() < moments[0]:
            return
        moments.pop(0)
        if not moments:
            self._finished = None
        details = self._library.page_details("episode", title_id)
        if details and (details.get("playcount") != playcount + 1 or formatting.resume_times(details)[0] > 0):
            self._library.set_details("episode", title_id, watched_once(playcount, datetime.datetime.now()))

    # ---- time goes by ----

    def step(self):
        if self._clock() < self._step_at:
            return
        self._step_at = self._clock() + STEP_SECONDS
        if self._finished:
            self._settle()
        if not self._item:
            return
        times = self._kodi.times()
        if not times:
            return
        if self._open and self._clock() - self._since >= STEP_SECONDS and not self._visible(self._open):
            self._open = None  # closed with the remote, so it stays away
        if self._window.getProperty("hm.tracks") and self._visible(TRACKS):
            self._publish_tracks()  # a subtitle that was found just now
        name, chapter, starts = self._chapters(times)
        offer = to_skip(name, chapter, starts, self._item.get("type") == "episode") if times[1] >= SHORTEST else ""
        if self._next and near_end(times[0], times[1], name):
            self._show(NEXT, NEXT)
            self._offer(NEXT not in self._done and self._visible(OSD))
            return
        self._offer(False)
        if offer:
            if self._open != SKIP:
                self._window.setProperty("hm.skip", offer)
            self._show(SKIP, "chapter %d" % chapter)
        else:
            self._close()
        if self._open == SKIP and self._clock() - self._since > INTRO_SHOWN:
            self._close()

    def _chapters(self, times):
        """(name of the chapter on screen, its number, first second of each).

        Player.Chapter and its name are about the part of the file Kodi is reading, some seconds ahead of the screen.
        """
        count = self._number("Player.ChapterCount")
        if not times or count < 1:
            return "", 0, []
        reading, name = self._number("Player.Chapter"), self._kodi.label("Player.ChapterName").strip()
        if reading == self._number("Player.Chapter"):  # not the name of the one after it
            self._names[reading] = name
        starts = chapter_starts(self._kodi.label("Player.Chapters"), count, times[1])
        chapter = chapter_at(times[0], starts)
        return self._names.get(chapter), chapter, starts

    def _number(self, label):
        text = self._kodi.label(label)
        return int(text) if text.isdigit() else 0

    def _visible(self, dialog):
        return self._kodi.condition("Window.IsVisible(%d)" % dialog)

    def _show(self, dialog, key):
        """Once for every key, as soon as there is nothing else over the video."""
        if self._open and self._open != dialog:
            self._close()
        if key in self._done or not self._kodi.condition("Window.IsActive(fullscreenvideo) + !System.HasActiveModalDialog"):
            return
        self._done.add(key)
        self._open = dialog
        self._since = self._clock()
        self._kodi.run("ActivateWindow(%d)" % dialog)

    def _offer(self, on):
        """In the playback controls, where a dialog would take the focus from the button that is about to be pressed."""
        if on:
            self._window.setProperty("hm.next.offer", "1")
        else:
            self._window.clearProperty("hm.next.offer")

    def _close(self):
        if self._open:
            self._kodi.run("Dialog.Close(%d)" % self._open)
            if self._open == NEXT:
                self._done.discard(NEXT)  # not closed with the remote but by going back in the video: it comes again
            self._open = None

    # ---- properties ----

    def _publish_tracks(self):
        found = self._library.player("Player.GetProperties", properties=[
            "audiostreams", "currentaudiostream", "subtitles", "currentsubtitle", "subtitleenabled"]) or {}
        values = track_properties(found, self._kodi.language, self._kodi.texts())
        for key in self._published - set(values):
            self._window.clearProperty(key)
        for key, value in values.items():
            self._window.setProperty(key, value)
        self._published = set(values)

    def _clear(self):
        for key in self._published | {"hm.next.code", "hm.next.title", "hm.next.offer", "hm.skip"}:
            self._window.clearProperty(key)
        self._published = set()

    def stop(self):
        self._close()
        self._clear()

