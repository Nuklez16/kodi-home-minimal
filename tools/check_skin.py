#!/usr/bin/env python3
"""Static checks for skin.home.minimal. Prints every problem and exits with 1 if there are any.

    python3 tools/check_skin.py

Checks that all XML is well-formed, that nothing is defined twice, and that every include, variable,
expression, colour, font, skin string (31xxx) and texture the skin refers to exists. Names that are put
together at run time ($INFO, $VAR) cannot be checked. $PARAM is filled in with the values the skin passes.
"""
import itertools
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

SKIN = Path(__file__).resolve().parent.parent / "skin.home.minimal"
STRINGS = "language/resource.language.en_gb/strings.po"
HEX = re.compile(r"^(0x)?[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?$")
IMAGE = re.compile(r"\.(png|jpe?g|gif)$", re.I)
PARAM = re.compile(r"\$PARAM\[([^\]]+)\]")
FONT_TAGS = {"font", "font2", "monofont", "titlefont"}
TEXTURE_TAG = re.compile(r"texture|^icon$|^thumb$|imagepath$")


class Checker:
    def __init__(self, skin):
        self.skin = skin
        self.problems = []
        self.trees = {}
        self.params = defaultdict(set)

    def problem(self, where, text):
        self.problems.append("%s: %s" % (where, text))

    def parse(self):
        files = [self.skin / "addon.xml"]
        for pattern in ("xml/*.xml", "colors/*.xml", "playlists/*.xsp"):
            files += sorted(self.skin.glob(pattern))
        for path in files:
            try:
                self.trees[path] = ET.parse(path).getroot()
            except ET.ParseError as error:
                self.problem(path.name, "not well-formed: %s" % error)

    def windows(self):
        return [(p, r) for p, r in self.trees.items() if p.parent.name == "xml" and p.name != "Font.xml"]

    def unique(self, where, kind, names):
        for name, count in Counter(names).items():
            if count > 1:
                self.problem(where, "%s '%s' is defined %d times" % (kind, name, count))
        return set(names)

    def collect(self):
        roots = [root for _, root in self.windows()]

        def named(tag):
            return [e.get("name") for root in roots for e in root.iter(tag) if e.get("name")]

        self.includes = self.unique("xml", "include", named("include"))
        self.variables = self.unique("xml", "variable", named("variable"))
        self.expressions = self.unique("xml", "expression", named("expression"))
        self.unique("xml", "constant", named("constant"))
        self.unique("Timers.xml", "timer", [e.text for root in roots if root.tag == "timers" for e in root.iter("name")])
        for root in roots:
            for element in root.iter("param"):
                value = element.get("value") or element.get("default") or (element.text or "").strip()
                if value:
                    self.params[element.get("name")].add(value)

        colours = self.trees.get(self.skin / "colors/defaults.xml")
        self.colours = self.unique("defaults.xml", "colour", [c.get("name") for c in (colours if colours is not None else ())])

        self.fonts = None
        for fontset in self.trees.get(self.skin / "xml/Font.xml", ()):
            where = "Font.xml (%s)" % fontset.get("id")
            names = self.unique(where, "font", [f.findtext("name") for f in fontset.iter("font")])
            self.fonts = names if self.fonts is None else self.fonts & names  # a font has to be in every set
            for font in fontset.iter("font"):
                filename = font.findtext("filename") or ""
                if filename.lower() != "arial.ttf" and not (self.skin / "fonts" / filename).is_file():
                    self.problem(where, "font file '%s' is missing" % filename)
        self.fonts = self.fonts or set()

        strings = self.skin / STRINGS
        ids = re.findall(r'^msgctxt "#(\d+)"', strings.read_text(encoding="utf-8"), re.M)
        self.strings = self.unique("strings.po", "string", ids)

    def expand(self, text, depth=0):
        """The text with every combination of the values its $PARAMs can have."""
        names = sorted(set(PARAM.findall(text)))
        if not names or depth > 3:
            return {text}
        result = set()
        for values in itertools.product(*(sorted(self.params.get(n, ())) for n in names)):
            filled = text
            for name, value in zip(names, values):
                filled = filled.replace("$PARAM[%s]" % name, value)
            result |= self.expand(filled, depth + 1)
        return result

    def check_texture(self, where, text):
        candidates = [t.strip() for t in self.expand(text)]
        missing = [t for t in candidates if not self.texture_ok(t)]
        # with parameters, many combinations are never used: only complain if none of them exists
        if missing and (len(missing) == len(candidates) or not PARAM.search(text)):
            self.problem(where, "texture '%s' does not exist" % text)

    def texture_ok(self, path):
        if not path or "$" in path or not IMAGE.search(path):
            return True
        if path.startswith("special://skin/"):
            return (self.skin / path[len("special://skin/"):]).is_file()
        return "://" in path or (self.skin / "media" / path).is_file()

    def check_colour(self, where, value):
        value = (value or "").strip()
        if value and "$" not in value and not HEX.match(value) and value not in self.colours:
            self.problem(where, "colour '%s' is not defined" % value)

    def check_text(self, where, text):
        for name in re.findall(r"\$(?:ESC)?VAR\[([^\],$]+)", text):
            if name not in self.variables:
                self.problem(where, "variable '%s' is not defined" % name)
        for name in re.findall(r"\$EXP\[([^\]$]+)\]", text):
            if name not in self.expressions:
                self.problem(where, "expression '%s' is not defined" % name)
        for number in re.findall(r"\$LOCALIZE\[(31\d{3})\]", text):
            if number not in self.strings:
                self.problem(where, "string %s is not in strings.po" % number)
        for name in re.findall(r"\[COLOR[ =]([^\]$]+)\]", text):
            self.check_colour(where, name)

    def check_window(self, path, root):
        where = path.name
        for element in root.iter():
            text = (element.text or "").strip()
            self.check_text(where, text)
            for value in element.attrib.values():
                self.check_text(where, value)
                if IMAGE.search(value):
                    self.check_texture(where, value)
            tag = element.tag.lower()
            if tag == "include" and not element.get("name"):
                for name in self.expand(element.get("content") or text):
                    if name and "$" not in name and not element.get("file") and name not in self.includes \
                            and not PARAM.search(element.get("content") or text):
                        self.problem(where, "include '%s' is not defined" % name)
            for name, value in element.attrib.items():
                if name == "colordiffuse":
                    self.check_colour(where, value)
                elif name in ("fallback", "diffuse"):
                    self.check_texture(where, value)
            if tag.endswith("color") or tag == "colordiffuse":
                self.check_colour(where, text)
            if tag in FONT_TAGS and "$" not in text and text and text not in self.fonts:
                self.problem(where, "font '%s' is not in every font set" % text)
            if tag in ("label", "label2", "altlabel", "hinttext", "heading") and re.match(r"^31\d{3}$", text):
                if text not in self.strings:
                    self.problem(where, "string %s is not in strings.po" % text)
            if TEXTURE_TAG.search(tag) or (tag in ("value", "param") and IMAGE.search(text)):
                self.check_texture(where, text)
            if tag == "param" and element.get("name") in FONT_TAGS:
                value = (element.get("value") or element.get("default") or text).strip()
                if value and "$" not in value and value not in self.fonts:
                    self.problem(where, "font '%s' is not in every font set" % value)

    def check_addon(self):
        root = self.trees.get(self.skin / "addon.xml")
        for assets in root.iter("assets") if root is not None else ():
            for asset in assets:
                if not (self.skin / (asset.text or "")).is_file():
                    self.problem("addon.xml", "asset '%s' does not exist" % asset.text)

    def run(self):
        self.parse()
        self.collect()
        for path, root in self.windows():
            self.check_window(path, root)
        self.check_addon()
        return sorted(set(self.problems))


def main():
    problems = Checker(SKIN).run()
    for line in problems:
        print(line)
    print("%d problem(s)" % len(problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
