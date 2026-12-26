# Writes Custom_1150_Search.xml
def ind(t, n):
    return "\n".join(("\t" * n + l) if l else l for l in t.strip("\n").split("\n"))

N = "NotifyAll(plugin.video.homeminimal,search.%s)"
P = "Window(Home).Property(hm.search.%s)"
ON = "System.AddonIsEnabled(plugin.video.homeminimal)"

# ---------- keys ----------
keys = []
def key(label="", icon="", visible="", click=None):
    s = "<item>\n\t<label>%s</label>\n" % label
    if icon:
        s += "\t<icon>%s</icon>\n" % icon
    s += "\t<onclick>%s</onclick>\n" % click
    if visible:
        s += "\t<visible>%s</visible>\n" % visible
    keys.append(s + "</item>")

D = "!String.IsEmpty(%s)" % (P % "digits")
key("0-9", visible="!" + D, click="SetProperty(hm.search.digits,1,home)")
key("$LOCALIZE[31633]", visible=D, click="ClearProperty(hm.search.digits,home)")
key(icon="hm/icon_space.png", click=N % "space")
key(icon="hm/icon_backspace.png", click=N % "delete")
key(icon="hm/icon_close.png", click=N % "clearquery")
for c in "abcdefghijklmnopqrstuvwxyz":
    key(c.upper(), visible="!" + D, click=N % ("key." + c))
for c in "0123456789":
    key("$NUMBER[%s]" % c, visible=D, click=N % ("key." + c))

def fill(w, h, left=0, top=0):
    return '''<control type="image">
	<left>%d</left>
	<top>%d</top>
	<width>%d</width>
	<height>%d</height>
	<texture border="8" colordiffuse="surface_raised">hm/fill_r4.png</texture>
</control>''' % (left, top, w, h)

def icon(left, top, size, texture, colour, visible=""):
    v = "\n\t<visible>%s</visible>" % visible if visible else ""
    return '''<control type="image">
	<left>%d</left>
	<top>%d</top>
	<width>%d</width>
	<height>%d</height>
	<texture colordiffuse="%s">%s</texture>%s
</control>''' % (left, top, size, size, colour, texture, v)

def label(left, top, w, h, font, colour, text, extra=""):
    return '''<control type="label">
	<left>%d</left>
	<top>%d</top>
	<width>%d</width>
	<height>%d</height>
	<aligny>center</aligny>
	<font>%s</font>
	<textcolor>%s</textcolor>
	<selectedcolor>%s</selectedcolor>
	<label>%s</label>%s
</control>''' % (left, top, w, h, font, colour, colour, text, extra)

def group(left, top, w, h, body, extra=""):
    return '''<control type="group">
	<left>%d</left>
	<top>%d</top>
	<width>%d</width>
	<height>%d</height>%s
%s
</control>''' % (left, top, w, h, extra, ind(body, 1))

def ring(visible=""):
    v = "\n\t<visible>%s</visible>" % visible if visible else ""
    return '''<control type="image">
	<left>-7</left>
	<right>-7</right>
	<top>-7</top>
	<bottom>-7</bottom>
	<texture border="16">hm/ring.png</texture>%s
</control>''' % v

def static_cell(left, top, w, h, body, listid, focused):
    if focused:
        body += "\n" + ring("Control.HasFocus(%d)" % listid)
    return group(left, top, w, h, body)

def keylayout(focused):
    colour = "text" if focused else "text_secondary"
    body = "\n".join([fill(46, 64), label(0, 0, 46, 64, "hm_meta", colour, "$INFO[ListItem.Label]", "\n\t<align>center</align>"),
                      icon(7, 16, 32, "$INFO[ListItem.Icon]", colour)])
    return static_cell(8, 10, 46, 64, body, 6300, focused)

# ---------- cards. The lists cannot take the focus: a button (list id + 10) does, and moves their selection ----------
def card(kind, btn, focused):
    on = "Control.HasFocus(%d)" % btn
    w, h = {"poster": (248, 372), "wide": (528, 297), "person": (248, 300)}[kind]
    mask = "hm/mask_wide.png" if kind == "wide" else "hm/mask_poster.png"
    art = {"poster": "$VAR[HM_PosterVar]", "wide": "$VAR[HM_WideVar]", "person": "$INFO[ListItem.Art(thumb)]"}[kind]
    inner = [fill(w, h)]
    if kind == "person":
        inner.append(icon(76, 102, 96, "hm/icon_person.png", "text_secondary", "String.IsEmpty(ListItem.Art(thumb))"))
    else:
        inner.append('''<control type="textbox">
	<left>24</left>
	<right>24</right>
	<top>24</top>
	<bottom>24</bottom>
	<align>center</align>
	<aligny>center</aligny>
	<font>hm_label</font>
	<textcolor>text</textcolor>
	<selectedcolor>text</selectedcolor>
	<label>$INFO[ListItem.Label]</label>
</control>''')
    inner.append('''<control type="image">
	<width>%d</width>
	<height>%d</height>
	<aspectratio scalediffuse="false">scale</aspectratio>
	<texture background="true" diffuse="%s">%s</texture>
</control>''' % (w, h, mask, art))
    if kind != "person":
        inner.append('''<control type="group">
	<visible>ListItem.IsResumable + !ListItem.IsFolder</visible>
	<control type="image">
		<bottom>0</bottom>
		<height>96</height>
		<texture colordiffuse="bg">hm/scrim_card.png</texture>
	</control>
	<include content="HM_ProgressBar">
		<param name="left" value="16" />
		<param name="right" value="16" />
		<param name="bottom" value="16" />
	</include>
</control>''')
    zoom = ""
    if focused:
        inner.append(ring(on))
        zoom = '\n\t<animation effect="zoom" start="100" end="106" center="auto" time="150" tween="cubic" easing="out" condition="%s">Conditional</animation>' % on
    watched = "[!ListItem.IsFolder + Integer.IsGreater(ListItem.PlayCount,0)] | [ListItem.IsFolder + String.IsEqual(ListItem.Property(UnWatchedEpisodes),0)]"
    labels = [label(0, 0, w, 38, "hm_label", "text_secondary", "$INFO[ListItem.Label]")]
    if focused:
        labels.append(label(0, 0, w, 38, "hm_label", "text", "$INFO[ListItem.Label]", "\n\t<visible>%s</visible>" % on))
    if kind == "person":
        labels.append(label(0, 38, w, 34, "hm_meta", "text_secondary", "$INFO[ListItem.Property(hm.sub)]"))
    else:
        labels.append(label(0, 38, w, 34, "hm_meta", "text_secondary", "$VAR[HM_CardSubVar]", "\n\t<visible>![%s]</visible>" % watched))
        labels.append(label(0, 38, w - 34, 34, "hm_meta", "text_secondary", "$VAR[HM_CardSubVar]", "\n\t<visible>%s</visible>" % watched))
        labels.append(icon(w - 34, 38, 34, "hm/icon_tick.png", "text", watched))
    return group(16, 24, w, h, "\n".join(inner), zoom) + "\n" + group(16, 24 + h + 32, w, 72, "\n".join(labels))

def layouts(kind, btn):
    iw, ih = {"poster": (280, 516), "wide": (560, 440), "person": (280, 440)}[kind]
    return "".join('<%slayout width="%d" height="%d">\n%s\n</%slayout>\n' % (n, iw, ih, ind(card(kind, btn, f), 1), n)
                   for n, f in (("item", False), ("focused", True)))

# ---------- rows of cards ----------
NONEMPTY = "Integer.IsGreater(Container(%d).NumItems,0)"
RESULTS = [("movies", 6001, "$LOCALIZE[342]", "poster"), ("tvshows", 6002, "$LOCALIZE[31206]", "poster"),
           ("episodes", 6003, "$LOCALIZE[20360]", "wide"), ("people", 6004, "$LOCALIZE[31630]", "person")]
PERSON = [("pmovies", 6005, "$LOCALIZE[342]", "poster"), ("ptvshows", 6006, "$LOCALIZE[31206]", "poster")]
HEIGHT = {"poster": 556, "wide": 480, "person": 480}
LISTH = {"poster": 516, "wide": 440, "person": 440}

def nav(rows, i, up_first):
    ids = [r[1] for r in rows]
    out = []
    def chain(tag, others, last):
        for n, j in enumerate(others):
            cond = " + ".join([NONEMPTY % j] + ["!" + NONEMPTY % k for k in others[:n]])
            out.append('<%s condition="%s">SetFocus(%d)</%s>' % (tag, cond, j + 10, tag))
        if others:
            out.append('<%s condition="%s">%s</%s>' % (tag, " + ".join("!" + NONEMPTY % k for k in others), last, tag))
        else:
            out.append("<%s>%s</%s>" % (tag, last, tag))
    chain("onup", ids[:i][::-1], up_first)
    chain("ondown", ids[i + 1:], "noop")
    return "\n".join(out)

def clicks(groupname, list_id):
    btn = list_id + 10
    pos = "$INFO[Container(%d).CurrentItem]" % list_id
    out = ["SetProperty(hm.search.focus,%d,home)" % btn, "SetProperty(hm.search.pos.%d,%s,home)" % (btn, pos)]
    if groupname == "people":
        out.append(N % ("person." + pos))
        return "\n".join("<onclick>%s</onclick>" % c for c in out)
    if groupname in ("tvshows", "ptvshows"):
        if list_id < 6005:
            out.append(N % "opened")
        out = ["<onclick>%s</onclick>" % c for c in out]
        out.append('<onclick>ActivateWindow(Videos,"$INFO[Container(%d).ListItem.FolderPath]",return)</onclick>' % list_id)
    else:
        # The service answers in hm.search.page, and the timer hm_search_page opens the page
        out.append(N % ("info.%d.%s" % (list_id, pos)))
        out = ["<onclick>%s</onclick>" % c for c in out]
    return "\n".join(out)

def rowgroups(rows, back, up_first):
    groups, slides = [], []
    for i, (name, list_id, heading, kind) in enumerate(rows):
        btn = list_id + 10
        below = " | ".join("String.IsEqual(%s,%d)" % (P % "row", r[1]) for r in rows[i + 1:])
        fade = ""
        if below:
            fade = '\n\t<animation effect="fade" start="100" end="0" time="200" condition="%s">Conditional</animation>' % below
            slides.append('<animation effect="slide" end="0,-%d" time="200" tween="sine" easing="inout" condition="%s + [%s]">Conditional</animation>'
                          % (HEIGHT[kind], NONEMPTY % list_id, below))
        more = "$VAR[HM_SearchMore_%s]" % name if list_id < 6005 else ""
        count = "$INFO[%s,  [COLOR text_secondary],[/COLOR]]" % (P % ("count." + name))
        head = label(16, 0, 1600, 44, "hm_heading", "text", heading + count + more, "\n\t<include>HM_FadeWithMenu</include>")
        cursor = '''<control type="button" id="%d">
	<left>16</left>
	<top>100</top>
	<width>1</width>
	<height>1</height>
	<texturefocus></texturefocus>
	<texturenofocus></texturenofocus>
	<label></label>
%s
	<onleft condition="Integer.IsEqual(Container(%d).CurrentItem,1)">SetFocus(7103)</onleft>
	<onleft condition="!Integer.IsEqual(Container(%d).CurrentItem,1)">Control.Move(%d,-1)</onleft>
	<onright>Control.Move(%d,1)</onright>
%s
	<onfocus>SetProperty(hm.search.row,%d,home)</onfocus>
%s
</control>''' % (btn, ind(nav(rows, i, up_first), 1), list_id, list_id, list_id, list_id,
                ind("\n".join("<onback>%s</onback>" % b for b in back), 1), list_id, ind(clicks(name, list_id), 1))
        listing = '''<control type="list" id="%d">
	<left>0</left>
	<top>40</top>
	<width>1760</width>
	<height>%d</height>
	<orientation>horizontal</orientation>
	<scrolltime tween="cubic" easing="out">200</scrolltime>
	<preloaditems>1</preloaditems>
%s
</control>''' % (list_id, LISTH[kind], ind(layouts(kind, btn), 1))
        groups.append(group(0, 0, 1760, HEIGHT[kind], "\n".join([head, listing, cursor]),
                            "\n\t<visible>%s</visible>%s" % (NONEMPTY % list_id, fade)))
    return '''<control type="grouplist">
	<left>160</left>
	<top>240</top>
	<width>1760</width>
	<height>2100</height>
	<orientation>vertical</orientation>
	<itemgap>0</itemgap>
	<usecontrolcoords>true</usecontrolcoords>
	<scrolltime>0</scrolltime>
%s
%s
</control>''' % (ind("\n".join(slides), 1), ind("\n".join(groups), 1))

def words(left, top, w, h, font, colour, text, extra=""):
    return label(left, top, w, h, font, colour, text, extra + "\n\t<include>HM_FadeWithMenu</include>")

PERSONON = "!String.IsEmpty(%s)" % (P % "person")
FADEPERSON = '<animation effect="fade" start="100" end="0" time="200" condition="%s">Conditional</animation>' % PERSONON
IDLE = "String.IsEqual(%s,idle)" % (P % "state")
RECENT = "!String.IsEmpty(%s)" % (P % "recents")

# ---------- results ----------
def chip(focused):
    colour = "text" if focused else "text_secondary"
    body = "\n".join([fill(400, 80), icon(24, 24, 32, "hm/icon_search.png", colour),
                      label(76, 0, 300, 80, "hm_label", colour, "$INFO[ListItem.Property(q)]")])
    return static_cell(8, 8, 400, 80, body, 6200, focused)

chips = "\n".join('''<item>
	<property name="q">$INFO[%s]</property>
	<onclick>%s</onclick>
	<visible>!String.IsEmpty(%s)</visible>
</item>''' % (P % ("recent.%d" % i), N % ("recent.%d" % i), P % ("recent.%d" % i)) for i in range(1, 9))

message = lambda state, body: group(0, 0, 1920, 1080, body, "\n\t<visible>String.IsEqual(%s,%s)</visible>" % (P % "state", state))

results = "\n".join([
    rowgroups(RESULTS, ["6100"], "SetFocus(6300)"),
    message("none", words(176, 330, 1648, 60, "hm_title", "text", "$LOCALIZE[31625] “$INFO[%s]”" % (P % "q")) + "\n"
            + words(176, 406, 1648, 44, "hm_body", "text_secondary", "$LOCALIZE[31626]")),
    message("busy", words(176, 330, 1648, 44, "hm_body", "text_secondary", "$LOCALIZE[31631]")),
    message("idle", words(176, 256, 1648, 44, "hm_heading", "text", "$LOCALIZE[31622]", "\n\t<visible>%s</visible>" % RECENT) + "\n"
            + words(176, 330, 1648, 44, "hm_body", "text_secondary", "$LOCALIZE[31624]", "\n\t<visible>!%s</visible>" % RECENT)),
    '''<control type="panel" id="6200">
	<left>168</left>
	<top>320</top>
	<width>1664</width>
	<height>192</height>
	<orientation>vertical</orientation>
	<scrolltime>0</scrolltime>
	<visible>%s + %s</visible>
	<onup>6300</onup>
	<ondown>6210</ondown>
	<onleft>7103</onleft>
	<onright>noop</onright>
	<onback>6100</onback>
	<itemlayout width="416" height="96">
%s
	</itemlayout>
	<focusedlayout width="416" height="96">
%s
	</focusedlayout>
	<content>
%s
	</content>
</control>''' % (IDLE, RECENT, ind(chip(False), 2), ind(chip(True), 2), ind(chips, 2)),
    '''<control type="button" id="6210">
	<left>169</left>
	<top>529</top>
	<width>460</width>
	<include content="HM_Button">
		<param name="zoom" value="false" />
	</include>
	<label>$LOCALIZE[31623]</label>
	<visible>%s + %s</visible>
	<onup>6200</onup>
	<ondown>noop</ondown>
	<onleft>7103</onleft>
	<onright>noop</onright>
	<onback>6100</onback>
	<onclick>SetFocus(6300)</onclick>
	<onclick>%s</onclick>
</control>''' % (IDLE, RECENT, N % "clear")])

results += '''
<!-- Kodi opens the page of a film or episode only from a list that reads a path itself: this one, with only that title -->
<control type="list" id="6020">
	<left>-3000</left>
	<width>10</width>
	<height>10</height>
	<itemlayout width="10" height="10" />
	<focusedlayout width="10" height="10" />
	<content>$VAR[HM_SearchPageVar]</content>
</control>'''
results = '''<control type="group">
	<visible>%s</visible>
	%s
%s
</control>''' % (ON, FADEPERSON, ind(results, 1))

# ---------- query field and keys ----------
ids = [r[1] for r in RESULTS]
down = []
for n, j in enumerate(ids):
    cond = " + ".join(["String.IsEqual(%s,results)" % (P % "state"), NONEMPTY % j] + ["!" + NONEMPTY % k for k in ids[:n]])
    down.append('<ondown condition="%s">SetFocus(%d)</ondown>' % (cond, j + 10))
down.append('<ondown condition="%s + %s">SetFocus(6200)</ondown>' % (IDLE, RECENT))

field = '''<control type="button" id="6100">
	<left>169</left>
	<top>47</top>
	<width>1662</width>
	<include content="HM_Button">
		<param name="zoom" value="false" />
	</include>
	<label></label>
	<onup>noop</onup>
	<ondown>6300</ondown>
	<onleft>7103</onleft>
	<onright>noop</onright>
	<onfocus>ClearProperty(hm.search.row,home)</onfocus>
	<onclick>%s</onclick>
</control>''' % (N % "keyboard")
inside = "\n".join([
    icon(204, 74, 40, "hm/icon_search.png", "text_secondary"),
    label(268, 54, 1160, 80, "hm_heading", "text", "$INFO[%s]" % (P % "q")),
    label(268, 54, 1160, 80, "hm_heading", "text_secondary", "$LOCALIZE[31620]", "\n\t<visible>String.IsEmpty(%s)</visible>" % (P % "q")),
    label(1440, 54, 360, 80, "hm_meta", "text_secondary", "$LOCALIZE[31621]",
          "\n\t<align>right</align>\n\t<visible>Control.HasFocus(6100)</visible>")])
keylist = '''<control type="list" id="6300">
	<left>168</left>
	<top>142</top>
	<width>1674</width>
	<height>84</height>
	<orientation>horizontal</orientation>
	<scrolltime>0</scrolltime>
	<onup>6100</onup>
%s
	<onleft>7103</onleft>
	<onright>noop</onright>
	<onback>6100</onback>
	<onfocus>ClearProperty(hm.search.row,home)</onfocus>
	<itemlayout width="54" height="84">
%s
	</itemlayout>
	<focusedlayout width="54" height="84">
%s
	</focusedlayout>
	<content>
%s
	</content>
</control>''' % (ind("\n".join(down), 1), ind(keylayout(False), 2), ind(keylayout(True), 2), ind("\n".join(keys), 2))
header = '''<control type="group">
	<visible>%s</visible>
	%s
%s
</control>''' % (ON, FADEPERSON, ind("\n".join([field, group(0, 0, 1920, 1080, inside, "\n\t<include>HM_FadeWithMenu</include>"), keylist]), 1))

# ---------- one person's titles ----------
person = '''<!-- The titles of one person -->
<control type="group">
	<visible>%s</visible>
	<animation effect="fade" start="0" end="100" time="200" tween="cubic" easing="out">Visible</animation>
%s
	<control type="image">
		<width>1920</width>
		<height>200</height>
		<texture colordiffuse="bg">hm/white.png</texture>
	</control>
%s
%s
</control>''' % (PERSONON,
    ind(rowgroups(PERSON, ["6014", "ClearProperty(hm.search.person,home)", N % "closeperson"], "noop"), 1),
    ind(words(176, 54, 1648, 56, "hm_title", "text", "$INFO[%s]" % (P % "person")), 1),
    ind(words(176, 118, 1648, 34, "hm_meta", "text_secondary", "$INFO[%s]" % (P % "personcount")), 1))

off = '''<!-- Without the helper there is nothing to search with -->
<control type="group">
	<visible>!%s</visible>
%s
%s
</control>
<control type="button" id="6910">
	<left>169</left>
	<top>489</top>
	<width>420</width>
	<include content="HM_Button">
		<param name="style" value="button-accent" />
		<param name="zoom" value="false" />
	</include>
	<label>$LOCALIZE[31629]</label>
	<visible allowhiddenfocus="true">!%s</visible>
	<onleft>7103</onleft>
	<onright>noop</onright>
	<onup>noop</onup>
	<ondown>noop</ondown>
	<onclick>EnableAddon(plugin.video.homeminimal)</onclick>
</control>''' % (ON, ind(words(176, 300, 1648, 60, "hm_title", "text", "$LOCALIZE[31627]"), 1),
                 ind(words(176, 380, 1648, 44, "hm_body", "text_secondary", "$LOCALIZE[31628]"), 1), ON)

xml = '''<?xml version="1.0" encoding="UTF-8"?>
<window id="1150">
	<!--
		Home Minimal: the search page. The helper's service (resources/lib/search.py) fills the lists and answers
		NotifyAll(plugin.video.homeminimal,search.*). Window properties hm.search.* are explained there; the skin adds
		hm.search.row (the row of cards on screen, for the slide) and hm.search.digits.

		Control ids: 6100 query field, 6300 keys, 6200 recent searches, 6210 clear them, 6900 the page, 6910 turn on the
		helper. Rows of cards: 6001-6004 movies, TV shows, episodes, people; 6005 and 6006 the movies and shows of one person.
		Kodi runs no onclick for a list the helper fills, so the focus is on an invisible button, list id + 10, which
		moves the selection of its list. Rows above the one in use are faded out and stay focusable.
	-->
	<defaultcontrol always="true">6900</defaultcontrol>
	<backgroundcolor>bg</backgroundcolor>
	<onload>ClearProperty(hm.search.row,home)</onload>
	<onload>ClearProperty(hm.search.page,home)</onload>
	<onload condition="%s">SetFocus(6300,4,absolute)</onload>
	<onload condition="!%s">SetFocus(6910)</onload>
	<onload condition="%s">NotifyAll(plugin.video.homeminimal,search.open)</onload>
	<controls>
		<include>HM_Background</include>
		<control type="group" id="6900">
			<defaultcontrol>6300</defaultcontrol>
			<include>HM_WindowFade</include>
%s
		</control>
		<include content="HM_MenuRail">
			<param name="section" value="search" />
			<param name="page" value="6900" />
			<param name="back" value="6900" />
		</include>
	</controls>
</window>
''' % (ON, ON, ON, "\n".join(ind(b, 3) for b in (results, header, person, off)))
open(__import__("pathlib").Path(__file__).resolve().parent.parent / "skin.home.minimal/xml/Custom_1150_Search.xml", "w", encoding="utf-8").write(xml)
