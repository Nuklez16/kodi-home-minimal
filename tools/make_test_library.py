#!/usr/bin/env python3
"""Generate a deterministic sample video library (NFO + artwork + tiny mp4s) for skin testing.

Usage: make_test_library.py [DEST] [--force] [--extra N] [--long]
--extra N adds N more films and N // 4 more shows (one episode each) with many first letters, some digits and
articles, for scrolling and jumping by letter. None start with Q or X. Give it a DEST of its own.
--long adds videos of 90 seconds, to try the player: a film and the show "Long Takes". They have two audio tracks, an
embedded and an external subtitle; chapters with names (S1 E1), without (S1 E2, the film) or none (S2 E1, the last one).
Also writes DEST/manifest.json, which kodi-test.sh uses to apply watched/resume state.
Needs: ffmpeg, Pillow.
"""
import argparse
import colorsys
import datetime as dt
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFilter, ImageFont

DEFAULT_DEST = "/tmp/claude-0/s/326009767698/scratchpad/kodi/library"
VERSION = 4

# title, year, minutes, rating, genre, watched, resume%, plot
MOVIES = [
    ("Cold Meridian", 2026, 118, 7.8, "Adventure", False, 0, "A survey team crossing the polar ice discovers that their maps have been wrong for a century."),
    ("High Drift", 2026, 106, 7.1, "Adventure", False, 0, "Two rival balloonists are forced to share one basket when a storm carries them over the desert."),
    ("Tin Roof Summer", 2025, 101, 6.9, "Comedy", True, 0, "A family reunion in a leaking beach shack goes wrong in every way except the one that matters."),
    ("Ninth Floor", 2026, 97, 7.5, "Mystery", False, 0, "A night porter keeps receiving room service calls from a floor the hotel never built."),
    ("Two Suns", 2025, 134, 8.3, "Science fiction", False, 0, "Colonists on a binary-star world must decide which calendar, and which past, to keep."),
    ("Cinder Peak", 2024, 109, 6.4, "Action", False, 0, "A retired smokejumper climbs a burning mountain to bring down the last weather crew."),
    ("Saltwater Line", 2026, 112, 8.1, "Drama", False, 57, "A ferry captain facing redundancy makes one more crossing with the people who raised her."),
    ("Far Side Station", 2025, 128, 7.9, "Science fiction", False, 37, "The sole engineer on a lunar relay starts receiving her own messages a day early."),
    ("Paper Aviary", 2024, 94, 8.6, "Animation", False, 87, "A girl folds a flock of paper birds that set out to find her missing grandfather."),
    ("Blackwater Run", 2023, 103, 7.2, "Thriller", False, 0, "A courier takes the river route through the flooded valley and learns what she is really carrying."),
    ("The Last Carousel", 2022, 116, 7.7, "Drama", True, 0, "A closing seaside fairground gets one final season from the mechanic who refuses to leave."),
    ("Winter Gambit", 2021, 122, 8.0, "Thriller", True, 0, "A chess arbiter at a snowbound tournament notices that the losing players are disappearing."),
]

# title, year, genre, rating, ep minutes, [[episodes, watched]...], resume% of next episode, plot
SHOWS = [
    ("The Kelp Forest", 2026, "Documentary", 8.8, 48, [[6, 0]], 0, "A year beneath the southern kelp canopy, told by the animals that never leave it."),
    ("Signal Hill", 2025, "Thriller", 8.0, 52, [[8, 8], [4, 3]], 0, "A radio technician uncovers a numbers station broadcasting from her own home town."),
    ("Low Orbit Diner", 2026, "Comedy", 7.4, 26, [[6, 3]], 0, "The staff of a cheap orbital cafe serve astronauts, tourists and one very patient inspector."),
    ("The Glasshouse", 2024, "Mystery", 7.9, 50, [[8, 0]], 0, "A botanist is found locked in her own conservatory, and every plant has been moved."),
    ("Ironbark Lane", 2023, "Drama", 8.5, 50, [[8, 8], [8, 8], [8, 1]], 35, "Neighbours on a quiet cul-de-sac find their lives tangled after the house at number nine sells."),
    ("Understudies", 2026, "Comedy", 7.6, 28, [[5, 4]], 0, "The backup cast of a struggling musical wait, scheme and occasionally get to go on."),
    ("Night Freight", 2025, "Thriller", 7.7, 50, [[8, 2]], 64, "A train driver on the overnight haul realises one wagon is not on any manifest."),
    ("Red Gum Country", 2024, "Drama", 8.2, 50, [[8, 8], [6, 0]], 20, "Three siblings return to run the family cattle station during the worst drought in decades."),
    ("Quiet Harbour", 2025, "Crime", 8.1, 54, [[8, 5]], 43, "A customs officer in a sleepy port follows a paper trail that leads back to her own family."),
    ("Clockmakers", 2024, "Fantasy", 7.3, 45, [[8, 3]], 0, "A guild of horologists guards the city's stolen hours until an apprentice sells one."),
    ("Route 44", 2021, "Drama", 7.0, 32, [[10, 10], [10, 4]], 0, "A long-haul bus and its regulars cross the country one roadside stop at a time."),
    ("The Beekeepers", 2022, "Documentary", 8.4, 40, [[6, 6], [6, 6]], 0, "Four keepers on four continents try to bring their colonies through a difficult year."),
]

SPECIAL_EPISODE_TITLES = {
    ("Ironbark Lane", 3): ["Bin Night", "The Cat at Number Nine", "A Wet Weekend", "For Sale",
                           "Blackout", "Street Party", "The Long Way Round", "Eleven Houses"],
}


# --extra: first and second words of titles. Not a title starts with Q or X.
EXTRA_FIRST = ["Amber", "The Brass", "10", "Copper", "Distant", "Élan", "Fallen", "A Gentle", "Hidden", "Iron", "Jade",
               "The Keen", "Lost", "Moonlit", "2001", "Northern", "Open", "Painted", "Restless", "Silver", "The Tall",
               "Upper", "Velvet", "Wandering", "Young", "Zero", "300", "Silent", "Marble", "Crimson"]
EXTRA_SECOND = ["Harbour", "Orchard", "Signals", "Valley", "Passage", "Winters", "Machine", "Letters", "Garden", "Tides"]
EXTRA_GENRES = ["Action", "Adventure", "Biography", "Comedy", "Crime", "Disaster", "Documentary", "Drama", "Family", "Fantasy",
                "Film noir", "Heist", "History", "Horror", "Martial arts", "Music", "Musical", "Mystery", "Romance",
                "Science fiction", "Silent film", "Sport", "Superhero", "Talk show and news magazine", "War", "Western"]


def extra_title(i):
    return "%s %s" % (EXTRA_FIRST[i % len(EXTRA_FIRST)],
                      EXTRA_SECOND[(i + i // len(EXTRA_FIRST)) % len(EXTRA_SECOND)])


def extra_movies(count):
    return [(extra_title(i), 1960 + i * 7 % 66, 80 + i * 13 % 70, round(5 + i * 17 % 45 / 10, 1),
             EXTRA_GENRES[i * 5 % len(EXTRA_GENRES)], i % 6 == 0, 0, "Extra film %d for testing long lists." % (i + 1))
            for i in range(count)]


def extra_shows(count):
    return [(extra_title(i) + " Stories", 1990 + i * 7 % 36, EXTRA_GENRES[i * 5 % len(EXTRA_GENRES)],
             round(5 + i * 17 % 45 / 10, 1), 30, [[1, i % 2]], 0, "Extra show %d for testing long lists." % (i + 1))
            for i in range(count)]


CAST = [("Imogen Vale", "The captain"), ("Tobias Renn", "Wes"), ("Ada Okonjo-Hartley", "The night porter"),
        ("June Marsh", "Harriet"), ("Pavel Lindqvist", "Himself")]


def stamp(d):
    return d.strftime("%Y-%m-%d %H:%M:%S")


def rng_for(key):
    return random.Random(int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big"))


def rgb(h, s, v):
    return tuple(int(c * 255) for c in colorsys.hsv_to_rgb(h % 1, s, v))


def artwork(path, size, hue, key, label=None):
    rng = rng_for(key)
    w, h = size
    top, bottom = rgb(hue, 0.55, 0.75), rgb(hue + 0.12, 0.75, 0.20)
    ramp = Image.linear_gradient("L").resize(size)
    img = Image.composite(Image.new("RGB", size, bottom), Image.new("RGB", size, top), ramp)
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(7):
        r = rng.randint(min(size) // 10, min(size) // 2)
        x, y = rng.randint(0, w), rng.randint(0, h)
        colour = rgb(hue + rng.uniform(-0.08, 0.2), rng.uniform(0.3, 0.8), rng.uniform(0.5, 1.0)) + (rng.randint(40, 110),)
        shape = rng.choice(("circle", "circle", "triangle", "ring"))
        if shape == "circle":
            d.ellipse((x - r, y - r, x + r, y + r), fill=colour)
        elif shape == "ring":
            d.ellipse((x - r, y - r, x + r, y + r), outline=colour, width=max(4, r // 8))
        else:
            d.polygon([(x, y - r), (x - r, y + r), (x + r, y + r // 2)], fill=colour)
    # a "horizon" of hills to give each image some structure
    base = int(h * rng.uniform(0.65, 0.8))
    points = [(0, h)] + [(w * i // 6, base + rng.randint(-h // 10, h // 10)) for i in range(7)] + [(w, h)]
    d.polygon(points, fill=rgb(hue + 0.05, 0.6, 0.15) + (170,))
    img = Image.alpha_composite(img.convert("RGBA"), layer.filter(ImageFilter.GaussianBlur(1))).convert("RGB")
    if label:
        d = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", w // 11)
        except OSError:
            font = ImageFont.load_default(w // 11)
        lines, line = [], ""
        for word in label.split():
            trial = (line + " " + word).strip()
            if d.textlength(trial, font=font) > w * 0.86 and line:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
        y = int(h * 0.07)
        for line in lines:
            d.text((w / 2, y), line, font=font, fill=(255, 255, 255), anchor="ma",
                   stroke_width=2, stroke_fill=(0, 0, 0))
            y += int(w / 11 * 1.25)
    img.save(path, quality=85)


def nfo(path, root, fields):
    with open(path, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<%s>\n%s</%s>\n' % (root, fields, root))


def tag(name, value):
    return "  <%s>%s</%s>\n" % (name, escape(str(value)), name)


def common(title, rating, plot, genre=None):
    out = tag("title", title) + tag("plot", plot)
    out += '  <ratings><rating name="default" max="10" default="true"><value>%s</value><votes>100</votes></rating></ratings>\n' % rating
    if genre:
        out += tag("genre", genre)
    return out


def actors(names):
    return "".join("  <actor><name>%s</name><role>%s</role></actor>\n" % who for who in names)


def playback(minutes, dateadded, watched, resume_pct, lastplayed, rich=False):
    """rich: a 4K HDR file with 7.1 sound and subtitles instead of a plain HD one."""
    seconds = minutes * 60
    out = tag("runtime", minutes) + tag("dateadded", stamp(dateadded))
    out += tag("playcount", 1 if watched else 0)
    if lastplayed:
        out += tag("lastplayed", stamp(lastplayed))
    if resume_pct:
        out += "  <resume><position>%d</position><total>%d</total></resume>\n" % (seconds * resume_pct // 100, seconds)
    if rich:
        out += ("  <fileinfo><streamdetails>"
                "<video><codec>hevc</codec><aspect>1.78</aspect><width>3840</width><height>2160</height>"
                "<hdrtype>hdr10</hdrtype><durationinseconds>%d</durationinseconds></video>"
                "<audio><codec>truehd</codec><language>eng</language><channels>8</channels></audio>"
                "<subtitle><language>eng</language></subtitle>"
                "</streamdetails></fileinfo>\n" % seconds)
        return out
    out += ("  <fileinfo><streamdetails>"
            "<video><codec>h264</codec><aspect>1.78</aspect><width>1920</width><height>1080</height>"
            "<durationinseconds>%d</durationinseconds></video>"
            "<audio><codec>aac</codec><language>eng</language><channels>6</channels></audio>"
            "</streamdetails></fileinfo>\n" % seconds)
    return out


def make_video(path):
    subprocess.run(["ffmpeg", "-v", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=10:duration=8",
                    "-f", "lavfi", "-i", "anullsrc=r=22050:cl=mono",
                    "-shortest", "-c:v", "libx264", "-preset", "veryfast", "-crf", "35", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "24k", "-fflags", "+bitexact", path], check=True)


# --long: chapters of the videos as [(first second, name), ...]
LONG_SECONDS = 90
LONG_MOVIES = [("One Long Take", 2024, 2, 7.0, "Drama", False, 0, "Ninety seconds of a street corner, with chapters.")]
LONG_SHOWS = [("Long Takes", 2024, "Drama", 7.0, 2, [[2, 0], [1, 0]], 0, "Three videos long enough to try the player with.")]
LONG_CHAPTERS = {
    ("One Long Take", 0, 0): [(0, ""), (30, ""), (60, "")],
    ("Long Takes", 1, 1): [(0, "Cold open"), (8, "Intro"), (28, "Part one"), (45, "End credits")],
    ("Long Takes", 1, 2): [(0, ""), (25, ""), (60, "")],
    ("Long Takes", 2, 1): [],
}


def make_long_video(base, chapters):
    """BASE.mkv with two audio tracks and an English subtitle, and BASE.fr.srt."""
    def subtitles(path, text):
        with open(path, "w", encoding="utf-8") as f:
            for i in range(LONG_SECONDS // 5):
                f.write("%d\n00:%02d:%02d,000 --> 00:%02d:%02d,500\n%s %d\n\n" % (
                    (i + 1,) + divmod(i * 5, 60) + divmod(i * 5 + 4, 60) + (text, i + 1)))

    meta, english = base + ".meta", base + ".tmp.srt"
    with open(meta, "w", encoding="utf-8") as f:
        f.write(";FFMETADATA1\n")
        for (start, name), end in zip(chapters, [at for at, _ in chapters[1:]] + [LONG_SECONDS]):
            f.write("[CHAPTER]\nTIMEBASE=1/1\nSTART=%d\nEND=%d\n%s" % (start, end, "title=%s\n" % name if name else ""))
    subtitles(english, "English line")
    subtitles(base + ".fr.srt", "Ligne en français")
    subprocess.run(["ffmpeg", "-v", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=10:duration=%d" % LONG_SECONDS,
                    "-f", "lavfi", "-i", "sine=frequency=330:sample_rate=48000:duration=%d" % LONG_SECONDS,
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=5.1:duration=%d" % LONG_SECONDS,
                    "-i", english, "-f", "ffmetadata", "-i", meta,
                    "-map", "0", "-map", "1", "-map", "2", "-map", "3", "-map_metadata", "4", "-map_chapters", "4",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "35", "-pix_fmt", "yuv420p", "-g", "10",
                    "-c:a:0", "aac", "-b:a:0", "32k", "-c:a:1", "ac3", "-b:a:1", "96k", "-c:s", "srt",
                    "-metadata:s:a:0", "language=eng", "-metadata:s:a:1", "language=ger",
                    "-metadata:s:s:0", "language=eng", "-disposition:a:0", "default", "-disposition:s:0", "0",
                    "-fflags", "+bitexact", base + ".mkv"], check=True)
    os.remove(meta)
    os.remove(english)


def generate(dest, extra=0, long=False):
    movies, shows = MOVIES + extra_movies(extra), SHOWS + extra_shows(extra // 4)
    if long:
        movies, shows = movies + LONG_MOVIES, shows + LONG_SHOWS
    os.makedirs(dest, exist_ok=True)
    video = os.path.join(dest, ".sample.mp4")
    make_video(video)
    manifest = {"version": VERSION, "extra": extra, "long": long, "movies": [], "shows": []}
    newest = dt.datetime(2026, 12, 20, 20, 0, 0)

    for i, (title, year, mins, rating, genre, watched, resume, plot) in enumerate(movies):
        base = "%s (%d)" % (title, year)
        folder = os.path.join(dest, "Movies", base)
        os.makedirs(folder, exist_ok=True)
        if (title, 0, 0) in LONG_CHAPTERS:
            make_long_video(os.path.join(folder, base), LONG_CHAPTERS[title, 0, 0])
        else:
            shutil.copyfile(video, os.path.join(folder, base + ".mp4"))
        added = newest - dt.timedelta(days=4 * i)
        lastplayed = None
        if watched or resume:
            lastplayed = dt.datetime(2026, 12, 25, 21) - dt.timedelta(days=i if resume else 10 + i)
        nfo(os.path.join(folder, base + ".nfo"), "movie",
            common(title, rating, plot, genre) + tag("year", year) + tag("premiered", "%d-03-01" % year)
            + tag("director", "Mara Quill") + tag("studio", "Lantern Pictures")
            + (tag("trailer", os.path.join(folder, base + ".mp4")) if i % 3 == 0 else "")
            + actors(CAST[i % 2:])
            + playback(mins, added, watched, resume, lastplayed, rich=i % 4 == 2))
        hue = i / len(movies)
        artwork(os.path.join(folder, "poster.jpg"), (500, 750), hue, base + "poster", title)
        artwork(os.path.join(folder, "fanart.jpg"), (1920, 1080), hue, base + "fanart")
        manifest["movies"].append({"title": title, "year": year, "runtime": mins * 60, "watched": watched,
                                   "resume": mins * 60 * resume // 100,
                                   "lastplayed": stamp(lastplayed) if lastplayed else ""})

    # most recently watched shows first
    recency = ["Ironbark Lane", "Night Freight", "Quiet Harbour", "Red Gum Country", "Signal Hill",
               "Low Orbit Diner", "Understudies", "Clockmakers", "Route 44", "The Beekeepers"]
    for j, (title, year, genre, rating, mins, seasons, resume, plot) in enumerate(shows):
        folder = os.path.join(dest, "TV", title)
        os.makedirs(folder, exist_ok=True)
        nfo(os.path.join(folder, "tvshow.nfo"), "tvshow",
            common(title, rating, plot, genre) + tag("year", year) + tag("premiered", "%d-02-01" % year)
            + tag("studio", "Lantern Television") + actors(CAST[1:]))
        hue = (j + 0.5) / len(shows)
        artwork(os.path.join(folder, "poster.jpg"), (500, 750), hue, title + "poster", title)
        artwork(os.path.join(folder, "fanart.jpg"), (1920, 1080), hue, title + "fanart")
        show = {"title": title, "episodes": []}
        total = sum(n for n, _ in seasons)
        seen = 0
        resume_left = resume
        show_last = (dt.datetime(2026, 12, 24, 22) - dt.timedelta(days=recency.index(title))) if title in recency else None
        for s, (count, watched_count) in enumerate(seasons, 1):
            artwork(os.path.join(folder, "season%02d-poster.jpg" % s), (500, 750), hue + 0.03 * s,
                    "%s season %d" % (title, s), "%s Season %d" % (title, s))
            season_dir = os.path.join(folder, "Season %02d" % s)
            os.makedirs(season_dir, exist_ok=True)
            names = SPECIAL_EPISODE_TITLES.get((title, s))
            for e in range(1, count + 1):
                base = os.path.join(season_dir, "%s S%02dE%02d" % (title, s, e))
                if (title, s, e) in LONG_CHAPTERS:
                    make_long_video(base, LONG_CHAPTERS[title, s, e])
                else:
                    shutil.copyfile(video, base + ".mp4")
                ep_title = names[e - 1] if names else "Episode %d" % e
                watched = e <= watched_count
                pct = 0
                if not watched and resume_left:
                    pct, resume_left = resume_left, 0
                lastplayed = None
                if show_last and (watched or pct):
                    lastplayed = show_last - dt.timedelta(minutes=(total - seen) * 60)
                    if pct:
                        lastplayed = show_last
                added = newest - dt.timedelta(days=1 + 3 * j, hours=total - 1 - seen)
                seen += 1
                nfo(base + ".nfo", "episodedetails",
                    common(ep_title, rating, "In %s, %s brings a new turn for %s." % (
                        "season %d" % s, "episode %d" % e, title))
                    + tag("showtitle", title) + tag("season", s) + tag("episode", e)
                    + tag("aired", "%d-%02d-%02d" % (year + s - 1, 2 + (e - 1) // 4, 1 + 7 * ((e - 1) % 4)))
                    + tag("director", "Mara Quill") + actors(CAST[:3])
                    + playback(mins, added, watched, pct, lastplayed))
                artwork(base + "-thumb.jpg", (640, 360), hue + 0.01 * e, "%s %d %d" % (title, s, e))
                show["episodes"].append({"season": s, "episode": e, "runtime": mins * 60, "watched": watched,
                                         "resume": mins * 60 * pct // 100,
                                         "lastplayed": stamp(lastplayed) if lastplayed else ""})
        manifest["shows"].append(show)

    os.remove(video)
    with open(os.path.join(dest, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("dest", nargs="?", default=DEFAULT_DEST)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--extra", type=int, metavar="N", help="default: as in DEST, 0 for a new library")
    parser.add_argument("--long", action="store_true", default=None, help="default: as in DEST, off for a new library")
    args = parser.parse_args()
    dest = os.path.abspath(args.dest)
    extra, long = args.extra or 0, bool(args.long)
    marker = os.path.join(dest, "manifest.json")
    if os.path.exists(marker):
        with open(marker) as f:
            present = json.load(f)
        if args.extra is None:
            extra = present.get("extra", 0)
        if args.long is None:
            long = present.get("long", False)
        if (not args.force and present.get("version") == VERSION and present.get("extra", 0) == extra
                and present.get("long", False) == long):
            print("library already present: %s" % dest)
            return
    generate(dest, extra, long)
    print("library generated: %s" % dest)


if __name__ == "__main__":
    main()
