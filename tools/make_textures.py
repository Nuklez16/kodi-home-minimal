#!/usr/bin/env python3
"""Generate every drawn texture of skin.home.minimal.

    pip install pillow cairosvg
    python3 tools/make_textures.py

Writes media/hm/*.png (the skin's own parts), the restyled Estuary parts in
media/{buttons,lists,dialogs,frame,osd,progress}/ (same file names, canvas sizes
and transparent padding as the originals, so Estuary-derived windows keep their
layout) and resources/icon.png + fanart.jpg. The output is committed.

Colour rule: media/hm parts are plain white and are tinted in the XML with
colordiffuse, except the focus ring and the buttons, which need several colours
(white ring, bg gap, fill) and have them baked in. Those in the accent colour exist
once more for every colour preset, in media/hm/<name>/. The restyled Estuary parts have their colours baked in and
are drawn with a white colordiffuse.

Kodi pads loose textures to a multiple of 16px in width and the padding bleeds into
the right edge when a small texture is stretched, so stretched parts are 16n wide.
"""
import io
import os

import cairosvg
from PIL import Image, ImageChops, ImageDraw

SKIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skin.home.minimal")
MEDIA = os.path.join(SKIN, "media")
SS = 8  # supersampling

BG = (0x12, 0x14, 0x16)
SURFACE = (0x1C, 0x1F, 0x23)
RAISED = (0x2A, 0x2E, 0x34)
GREY = (0xB4, 0xBA, 0xC2)
ACCENT = (0x85, 0x28, 0x21)
ACCENT_BRIGHT = (0xE0, 0x47, 0x3A)
# The other accent presets, colors/<name>.xml: the buttons that have the accent baked in, in media/hm/<name>/
PRESETS = {
    "blue": ((0x1F, 0x4E, 0x8C), (0x4C, 0x8D, 0xE0)),
    "green": ((0x1E, 0x6B, 0x3C), (0x3F, 0xA8, 0x66)),
    "purple": ((0x5E, 0x3A, 0x94), (0x9A, 0x74, 0xE0)),
    "amber": ((0x7A, 0x4E, 0x0A), (0xE0, 0xA0, 0x30)),
}
MID = (0x5A, 0x60, 0x69)  # a step above RAISED, for tracks on it
WHITE = (0xFF, 0xFF, 0xFF)

GAP, RING = 3, 4        # focus = 3px bg gap, then a 4px white ring, outside the item
OUT = GAP + RING        # how far the ring reaches past the item

ICONS = {
    "search": "M19 11a8 8 0 1 1-16 0a8 8 0 1 1 16 0zM21 21l-4.3-4.3",
    "home": "M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999"
            "A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z",
    "movies": "M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM7 3v18M3 7.5h4M3 12h18"
              "M3 16.5h4M17 3v18M17 7.5h4M17 16.5h4",
    "tvshows": "M4 7h16a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2zM17 2l-5 5l-5-5",
    "livetv": "M4.9 16.1C1 12.2 1 5.8 4.9 1.9M7.8 4.7a6.14 6.14 0 0 0-.8 7.5M14 9a2 2 0 1 1-4 0a2 2 0 1 1 4 0z"
              "M16.2 4.8c2 2 2.26 5.11.8 7.47M19.1 1.9a9.96 9.96 0 0 1 0 14.1M9.5 18h5M8 22l4-11l4 11",
    "settings": "M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73"
                "l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73"
                "l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0"
                " 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73"
                "l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73"
                "l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2zM15 12a3 3 0 1 1-6 0a3 3 0 1 1 6 0z",
    "power": "M12 2v10M18.36 6.64a9 9 0 1 1-12.73 0",
    "sort": "M3 16l4 4l4-4M7 20V4M11 4h10M11 8h7M11 12h4",
    "tick": "M20 6 9 17l-5-5",
    "chevron_down": "M6 9l6 6l6-6",
    "chevron_up": "M18 15l-6-6l-6 6",
    "play": "M7 4v16l13-8z",
    "pause": "M8 5v14M16 5v14",
    "stop": "M7 6h10a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1z",
    "previous": "M19 20L9 12l10-8zM5 19V5",
    "next": "M5 4l10 8l-10 8zM19 5v14",
    "rewind": "M11 19l-9-7l9-7zM22 19l-9-7l9-7z",
    "forward": "M13 19l9-7l-9-7zM2 19l9-7l-9-7z",
    "subtitles": "M5 5h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2zM7 15h4M15 15h2M7 11h2M13 11h4",
    "audio": "M11 5L6 9H2v6h4l5 4zM15.54 8.46a5 5 0 0 1 0 7.07M19.07 4.93a10 10 0 0 1 0 14.14",
    "mute": "M11 5L6 9H2v6h4l5 4zM22 9l-6 6M16 9l6 6",
    "bookmarks": "M19 21l-7-4l-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z",
    "info": "M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0zM12 16v-5M12 8h.01",
    "channels": "M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01",
    "guide": "M5 4h14a2 2 0 0 1 2 2v13a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM8 2v4M16 2v4M3 10h18",
    "playlist": "M3 6h12M3 11h12M3 16h8M16 14l6 3.5l-6 3.5z",
    "record": "M19 12a7 7 0 1 1-14 0a7 7 0 1 1 14 0z",
    "teletext": "M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM7 8h10M12 8v9",
    "stereo": "M3 8h18v9h-6l-3-3l-3 3H3zM7 12h.01M17 12h.01",
    "menu": "M4 6h16M4 12h16M4 18h16",
    "star": "M12 3l2.8 5.7l6.2.9l-4.5 4.4l1.1 6.2L12 17.3l-5.6 2.9l1.1-6.2L3 9.6l6.2-.9z",
    "repeat": "M17 2l4 4l-4 4M3 11v-1a4 4 0 0 1 4-4h14M7 22l-4-4l4-4M21 13v1a4 4 0 0 1-4 4H3",
    "repeat_one": "M17 2l4 4l-4 4M3 11v-1a4 4 0 0 1 4-4h14M7 22l-4-4l4-4M21 13v1a4 4 0 0 1-4 4H3M11 10h1v5",
    "shuffle": "M16 3h5v5M4 20L21 3M21 16v5h-5M15 15l6 6M4 4l5 5",
    "lyrics": "M9 18V5l12-2v13M9 18a3 3 0 1 1-6 0a3 3 0 1 1 6 0zM21 16a3 3 0 1 1-6 0a3 3 0 1 1 6 0z",
    "radio": "M4 10h16a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1v-8a1 1 0 0 1 1-1zM5 10l12-6M16 15h.01M7 15h4",
    "person": "M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2M16 7a4 4 0 1 1-8 0a4 4 0 1 1 8 0z",
    "trash": "M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6",
    "close": "M18 6L6 18M6 6l12 12",
    "space": "M3 11v4h18v-4",
    "backspace": "M9 5h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-7-7zM17 9l-6 6M11 9l6 6",
}
STROKE = {"tick": 2.75, "pause": 3.5}

HEART = "M20.8 5.6a5.5 5.5 0 0 0-7.8 0L12 6.6l-1-1a5.5 5.5 0 0 0-7.8 7.8L12 22l8.8-8.6a5.5 5.5 0 0 0 0-7.8z"
CIRCLE = "M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0z"
# Tiles on the pages of films and shows, hm/action_*.png: name: (path, filled shape under it or None, accent)
ACTIONS = {
    "play": (ICONS["play"], None, True),
    "restart": ("M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5", None, False),
    "trailer": ("M4 9h16v11H4zM4 9l1-5l15-1v3L4 9M9 4.2l2 3.8M14 3.8l2 3.6", None, False),
    "watched": (CIRCLE + "M8 12.5l3 3l5.5-6", None, False),
    "watched-on": ("M8 12.5l3 3l5.5-6", CIRCLE, False),
    "favourite": (HEART, None, False),
    "favourite-on": ("", HEART, False),
    "plot": ("M4 6h16M4 10h16M4 14h16M4 18h9", None, False),
    "rating": (ICONS["star"], None, False),
    "set": ("M8 3h11a2 2 0 0 1 2 2v11M5 7h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2z", None, False),
    "browse": ("M8 3h11a2 2 0 0 1 2 2v11M5 7h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2z", None, True),
    "director": (ICONS["person"], None, False),
    "versions": ("M12 3l9 5l-9 5l-9-5zM3 12.5l9 5l9-5M3 17l9 5l9-5", None, False),
    "extras": ("M12 5v14M5 12h14", None, False),
    "more": ("M5 12h.01M12 12h.01M19 12h.01", None, False),
    "art": ("M5 4h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM4 18l5-6l4 5l3-3l4 5M16 8.5h.01", None, False),
    "expand": ("M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5", None, False),
    "refresh": ("M20 11a8 8 0 0 0-14.5-3.5L4 9M4 4v5h5M4 13a8 8 0 0 0 14.5 3.5L20 15M20 20v-5h-5", None, False),
    "info": (ICONS["info"], None, False),
}
ACTION_STROKE = {"more": 3.5, "watched-on": 2.75}
TWO_LINES = ("play", "info")  # also drawn for a label of two lines


def save(image, path):
    full = os.path.join(MEDIA, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    image.save(full, optimize=True)


def mask(size, box, radius):
    """Anti-aliased rounded rectangle as an L image; box is (x1, y1, x2, y2) in px."""
    image = Image.new("L", (size[0] * SS, size[1] * SS), 0)
    x1, y1, x2, y2 = (int(round(v * SS)) for v in box)
    ImageDraw.Draw(image).rounded_rectangle((x1, y1, x2 - 1, y2 - 1), int(radius * SS), fill=255)
    return image.resize(size, Image.LANCZOS)


def solid(size, colour, alpha):
    image = Image.new("RGBA", size, colour + (0,))
    image.putalpha(alpha)
    return image


def inset(size, by):
    return (by, by, size[0] - by, size[1] - by)


def focus(size, item, radius=4, fill=None):
    """Focus ring around the box `item`: white ring, bg gap, then `fill` (or a hole)."""
    x1, y1, x2, y2 = item

    def grown(by):
        return mask(size, (x1 - by, y1 - by, x2 + by, y2 + by), radius + by)

    outer, gap, hole = grown(OUT), grown(GAP), grown(0)
    image = Image.new("RGB", size, WHITE)
    image.paste(Image.new("RGB", size, BG), mask=gap)
    if fill:
        image.paste(Image.new("RGB", size, fill), mask=hole)
        alpha = outer
    else:
        alpha = Image.eval(hole, lambda v: 255 - v)
        alpha = Image.composite(alpha, Image.new("L", size, 0), outer)
    image = image.convert("RGBA")
    image.putalpha(alpha)
    return image


def glass(size, item, radius=4, shade=(WHITE, .22), ring=True):
    """Parts that lie over a video: a see-through box with a ring at its edge, or a thin outline without focus."""
    x1, y1, x2, y2 = item

    def grown(by):
        return mask(size, (x1 - by, y1 - by, x2 + by, y2 + by), radius + by)

    outer, inner = (grown(OUT), grown(GAP)) if ring else (grown(0), grown(-2))
    colour, alpha = shade
    image = Image.new("RGB", size, WHITE)
    image.paste(Image.new("RGB", size, colour), mask=inner)
    edge = ImageChops.subtract(outer, inner)
    alpha = Image.eval(inner, lambda v: round(v * alpha))
    image = image.convert("RGBA")
    image.putalpha(ImageChops.add(alpha, edge if ring else Image.eval(edge, lambda v: round(v * .5))))
    return image


def ramp(length, stops, vertical=False, flip=False):
    """White alpha ramp. stops: [(position 0..1, alpha 0..1), ...], as in a CSS gradient."""
    values = []
    for i in range(length):
        at = (i + 0.5) / length
        value = stops[0][1] if at <= stops[0][0] else stops[-1][1]
        for (p1, a1), (p2, a2) in zip(stops, stops[1:]):
            if p1 <= at <= p2:
                value = a1 + (a2 - a1) * (at - p1) / (p2 - p1)
        values.append(round(value * 255))
    if flip:
        values.reverse()
    alpha = Image.new("L", (length, 1))
    alpha.putdata(values)
    alpha = alpha.resize((length, 16), Image.NEAREST)
    if vertical:
        alpha = alpha.transpose(Image.ROTATE_270)  # first stop at the top
    return solid(alpha.size, WHITE, alpha)


def icon(path, stroke, size=80):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="{0}" height="{0}" viewBox="0 0 24 24" fill="none" '
           'stroke="#fff" stroke-width="{1}" stroke-linecap="round" stroke-linejoin="round"><path d="{2}"/></svg>'
           ).format(size * 4, stroke, path)
    image = Image.open(io.BytesIO(cairosvg.svg2png(svg.encode()))).convert("RGBA")
    return solid((size, size), WHITE, image.getchannel("A").resize((size, size), Image.LANCZOS))


def action_parts(folder="hm", accent_colour=ACCENT, only_accent=False):
    """Tiles of the pages of a film and a show with their icon baked in: 238x150, the 224x136 tile at 7,7.

    Kodi draws a texture per button state and has no icon of its own in a button. In the filled icons the
    drawing on top is cut out of the shape. The icon sits higher in the "-2" tiles, over a label of two lines.
    """
    size, box, side = (238, 150), (OUT, OUT, OUT + 224, OUT + 136), 48
    for name, (path, shape, accent) in ACTIONS.items():
        if only_accent and not accent:
            continue
        fill = accent_colour if accent else RAISED
        drawing = icon(path, ACTION_STROKE.get(name, 2.25), side).getchannel("A") if path else Image.new("L", (side, side), 0)
        if shape:
            svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="192" height="192" viewBox="0 0 24 24"><path d="%s" '
                   'fill="#fff" stroke="#fff" stroke-width="1.5" stroke-linejoin="round"/></svg>' % shape)
            solid_shape = Image.open(io.BytesIO(cairosvg.svg2png(svg.encode()))).convert("RGBA").getchannel("A")
            drawing = ImageChops.subtract(solid_shape.resize((side, side), Image.LANCZOS), drawing)
        for lines, top in (("", 22), ("-2", 8)):
            if lines and name not in TWO_LINES:
                continue
            place = Image.new("L", size, 0)
            place.paste(drawing, (OUT + (224 - side) // 2, OUT + top))
            for state, image in (("fo", focus(size, box, fill=fill)), ("nofo", solid(size, fill, mask(size, box, 4)))):
                image.paste(Image.new("RGBA", size, WHITE + (255,)), mask=place)
                save(image, "%s/action_%s%s-%s.png" % (folder, name, lines, state))


def hm_parts():
    save(solid((16, 16), WHITE, Image.new("L", (16, 16), 255)), "hm/white.png")
    for name, size, radius in (("fill_r2", 16, 2), ("fill_r4", 32, 4), ("fill_r6", 32, 6)):
        save(solid((size, size), WHITE, mask((size, size), (0, 0, size, size), radius)), "hm/%s.png" % name)
    # corner masks for artwork, drawn at twice the size: radius 4 on screen
    for name, size in (("poster", (496, 744)), ("wide", (1056, 594))):
        save(solid(size, WHITE, mask(size, (0, 0) + size, 8)), "hm/mask_%s.png" % name)
    # outline of a badge ("HD", "5.1"), 2px, use with border="8"
    outline = ImageChops.subtract(mask((32, 32), (0, 0, 32, 32), 4), mask((32, 32), (2, 2, 30, 30), 2))
    save(solid((32, 32), WHITE, outline), "hm/outline_r4.png")
    # placed 7px outside the item, use with border="16"
    save(focus((48, 48), inset((48, 48), OUT)), "hm/ring.png")
    # buttons, 7px of padding on every side for the ring, use with border="16"
    size, box = (48, 48), inset((48, 48), OUT)
    for name, fill in (("button", RAISED), ("button-accent", ACCENT)):
        save(focus(size, box, fill=fill), "hm/%s-fo.png" % name)
        save(solid(size, fill, mask(size, box, 4)), "hm/%s-nofo.png" % name)

    dense = 0.88
    save(ramp(1440, [(0, 1), (.34, dense), (.72, 0)]), "hm/scrim_hero_left.png")
    save(ramp(810, [(0, 1), (.30, dense), (.74, 0)], True, True), "hm/scrim_hero_bottom.png")
    save(ramp(1920, [(0, 1), (.17, 1), (.32, dense), (.78, 0)]), "hm/scrim_rail.png")
    save(ramp(1920, [(0, 1), (.32, 1), (.44, dense), (.82, 0)], flip=True), "hm/scrim_panel.png")
    save(ramp(96, [(0, dense), (1, 0)], True, True), "hm/scrim_card.png")
    # under the name of a genre card, over all of the card: light enough to keep the picture down to its edge
    save(ramp(297, [(0, 0), (.25, 0), (.70, .62), (1, .68)], True), "hm/scrim_genre.png")
    save(ramp(56, [(0, 1), (1, 0)], True), "hm/scrim_top.png")
    video_parts()

    for name, path in ICONS.items():
        save(icon(path, STROKE.get(name, 2.25)), "hm/icon_%s.png" % name)


def video_parts():
    """Playback controls and panels over the video. Everything is see-through, the names of the colours are video_*."""
    # behind the title at the top and the controls at the bottom
    save(ramp(512, [(0, .76), (.42, .64), (.7, .3), (1, 0)], True), "hm/scrim_osd_top.png")
    save(ramp(512, [(0, 0), (.25, .3), (.5, .66), (1, .82)], True), "hm/scrim_osd.png")
    # only the seek bar: lighter under it, where the subtitles are
    save(ramp(512, [(0, 0), (.25, .3), (.5, .66), (.61, .66), (.76, .4), (1, .4)], True), "hm/scrim_osd_bar.png")
    # round focus of the icons: 4px of padding, so it can grow inside the list of buttons
    size = (112, 112)
    save(glass(size, (12, 12, 100, 100), radius=44), "hm/osd_focus.png")
    save(solid(size, WHITE, mask(size, (0, 0) + size, 56)), "hm/osd_disc.png")  # behind the spinner
    # position in the video, drawn as the nib of a slider of the same height
    thumb = ImageChops.lighter(mask((64, 64), (16, 16, 48, 48), 16),
                               Image.eval(mask((64, 64), (4, 4, 60, 60), 28), lambda v: round(v * .35)))
    save(solid((64, 64), WHITE, thumb), "hm/osd_thumb.png")
    save(solid((16, 16), WHITE, mask((16, 16), (6, 0, 9, 16), 0)), "hm/osd_chapter.png")
    # buttons and rows, the same measures as button-*, dlg-* and lists/focus.png
    for name, size, by in (("glass", (48, 48), OUT), ("glass_dlg", (80, 80), 10)):
        save(glass(size, inset(size, by)), "hm/%s-fo.png" % name)
        save(glass(size, inset(size, by), shade=(WHITE, .1), ring=False), "hm/%s-nofo.png" % name)
    # a button with nothing but the video behind it brings its own dark
    save(glass((48, 48), inset((48, 48), OUT), shade=((0, 0, 0), .66)), "hm/glass_dark-fo.png")
    save(glass((48, 48), inset((48, 48), OUT), shade=((0, 0, 0), .66), ring=False), "hm/glass_dark-nofo.png")


def estuary_parts():
    """Same names, canvases and padding as Estuary, new look."""
    # 80x80 buttons with 20px of transparent padding: use with border="30"
    size = (80, 80)
    box = inset(size, 20)
    for name in ("button", "dialogbutton"):
        save(focus(size, box, fill=RAISED), "buttons/%s-fo.png" % name)
        save(solid(size, RAISED, mask(size, box, 4)), "buttons/%s-nofo.png" % name)
    save(solid(size, SURFACE, mask(size, box, 4)), "buttons/button-alt-nofo.png")
    save(solid(size, SURFACE, mask(size, box, 6)), "dialogs/dialog-bg.png")
    save(solid((48, 48), SURFACE, Image.new("L", (48, 48), 255)), "dialogs/dialog-bg-nobo.png")
    for name, colour, alpha in (("black", (0, 0, 0), 255), ("white", WHITE, 255), ("white50", WHITE, 128)):
        save(solid((16, 16), colour, Image.new("L", (16, 16), alpha)), "colors/%s.png" % name)
    # dialog buttons: 10px of padding, so a 100px high control shows an 80px button. border="30"
    box = inset((80, 80), 10)
    for name, fill in (("dlg", RAISED), ("dlg-accent", ACCENT)):
        save(focus((80, 80), box, fill=fill), "buttons/%s-fo.png" % name)
        save(solid((80, 80), fill, mask((80, 80), box, 4)), "buttons/%s-nofo.png" % name)
    # rows on the page background (settings): surface fill only while focused, border="16"
    save(focus((48, 48), inset((48, 48), OUT), fill=SURFACE), "lists/focus-bg.png")
    # settings category button: only the current-section mark (the ring is drawn over it). Exact size 400x80.
    mark = mask((400, 80), (11, 22, 16, 58), 2)
    save(solid((400, 80), WHITE, mark), "lists/category-mark.png")  # tinted in the XML
    save(category_focus(ACCENT_BRIGHT), "lists/category-focus.png")

    # full-bleed list rows: the ring is inside the row, use with border="16"
    save(focus((48, 48), inset((48, 48), OUT), fill=RAISED), "lists/focus.png")
    # ring over a thumbnail, inside its bounds, use with border="8"
    save(focus((32, 32), inset((32, 32), OUT), radius=1), "buttons/thumbnail_focused.png")
    # round buttons
    save(focus((120, 120), inset((120, 120), 20), radius=40, fill=RAISED), "buttons/roundbutton-fo.png")

    # switches, 120x75, pill at 29,21 - 88,52
    size, pill = (120, 75), (28, 21, 88, 53)
    off = solid(size, GREY, mask(size, pill, 16))
    off.paste(Image.new("RGBA", size, RAISED + (255,)), mask=mask(size, (31, 24, 85, 50), 13))
    off.paste(Image.new("RGBA", size, GREY + (255,)), mask=mask(size, (35, 28, 53, 46), 9))
    save(off, "buttons/radio-button-off.png")
    on = solid(size, WHITE, mask(size, pill, 16))
    on.paste(Image.new("RGBA", size, BG + (255,)), mask=mask(size, (63, 28, 81, 46), 9))
    save(on, "buttons/radio-button-on.png")

    # sliders: an 8px track in the 28px high canvas, and a round nib
    size = (150, 28)
    save(solid(size, MID, mask(size, (0, 10, 150, 18), 2)), "buttons/slider-back.png")
    size = (28, 28)
    save(solid(size, WHITE, mask(size, (4, 4, 24, 24), 10)), "buttons/slider-nib.png")

    # progress bar: a third of the canvas height, square ends (it is stretched)
    bar = mask((32, 30), (0, 10, 32, 20), 0)
    for name in ("texturebg_white", "texturebg_border_white"):
        save(solid((32, 30), WHITE, bar), "progress/%s.png" % name)

    guide_parts("", ACCENT_BRIGHT)


def category_focus(bright):
    """The mark with the ring, for the category buttons of the add-on settings dialog (they can scroll)."""
    ringed = focus((400, 80), inset((400, 80), OUT), fill=RAISED)
    ringed.paste(Image.new("RGBA", (400, 80), bright + (255,)), mask=mask((400, 80), (11, 22, 16, 58), 2))
    return ringed


def guide_parts(folder, bright):
    """TV guide, over the time that has passed: a dim, and a thin line at now. The line is in the border."""
    for name, line in (("vertical", (29, 0, 32, 32)), ("horizontal", (0, 29, 32, 32))):
        past = solid((32, 32), BG, Image.new("L", (32, 32), 64))
        past.paste(bright + (255,), line)
        save(past, folder + "windows/pvr/epg_progress_%s.png" % name)


def preset_parts():
    """The parts with a baked accent once more for every other preset, see Includes_HM_Accent.xml."""
    for name, (colour, bright) in PRESETS.items():
        folder = "hm/" + name
        for style, size, by in (("button-accent", (48, 48), OUT), ("dlg-accent", (80, 80), 10)):
            box = inset(size, by)
            save(focus(size, box, fill=colour), "%s/%s-fo.png" % (folder, style))
            save(solid(size, colour, mask(size, box, 4)), "%s/%s-nofo.png" % (folder, style))
        action_parts(folder, colour, True)
        save(category_focus(bright), folder + "/category-focus.png")
        guide_parts(folder + "/", bright)


def addon_art():
    def motif(draw, cx, cy, unit, scale):
        """A focused card: white ring, bg gap, raised card with an accent progress bar."""
        def box(w, h, radius, colour, dx=0, dy=0):
            x, y = (cx + dx * unit) * scale, (cy + dy * unit) * scale
            w, h = w * unit * scale / 2, h * unit * scale / 2
            draw.rounded_rectangle((x - w, y - h, x + w, y + h), radius * unit * scale, fill=colour)
        box(300, 300, 58, WHITE)
        box(256, 256, 36, BG)
        box(224, 224, 20, RAISED)
        box(168, 20, 6, MID, dy=70)
        box(96, 20, 6, ACCENT_BRIGHT, dx=-36, dy=70)

    big = Image.new("RGB", (2048, 2048), BG)
    motif(ImageDraw.Draw(big), 256, 256, 1, 4)
    big.resize((512, 512), Image.LANCZOS).save(os.path.join(SKIN, "resources/icon.png"), optimize=True)
    big = Image.new("RGB", (3840, 2160), BG)
    motif(ImageDraw.Draw(big), 960, 540, 1.2, 2)
    big.resize((1920, 1080), Image.LANCZOS).save(os.path.join(SKIN, "resources/fanart.jpg"), quality=90)


if __name__ == "__main__":
    hm_parts()
    action_parts()
    estuary_parts()
    preset_parts()
    addon_art()
