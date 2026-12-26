#!/usr/bin/env python3
"""List skin textures, skin strings, includes, variables, playlists and backgrounds nothing refers to.

Read-only. The result is a list of candidates to check by hand: Kodi core loads some textures by
file name, and add-ons may use skin files, so those are filtered out here where they are known.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIN = ROOT / "skin.home.minimal"

# Loaded by Kodi itself, or from a path assembled at run time.
KEEP = re.compile(
    r"^(Default|Overlay)|^(flags|weather|calibrate|icons/pvr|icons/infoscreen|icons/settings)/|^pointer_|^spinner"
)


def read(path):
    return path.read_text(encoding="utf-8", errors="replace")


def sources():
    files = list((SKIN / "xml").glob("*.xml")) + list((SKIN / "colors").glob("*.xml")) + [SKIN / "addon.xml"]
    files += list((SKIN / "playlists").glob("*.xsp"))
    files += [p for p in ROOT.rglob("*.py") if "tools" not in p.parts]
    return re.sub(r"<!--.*?-->", "", "\n".join(read(p) for p in files), flags=re.S)


def dynamic_dirs(text):
    """Folders used as `dir/$INFO[...]`, `dir/$VAR[...]`, `dir/$PARAM[...]` or `$INFO[label,dir/,.png]`."""
    return set(re.findall(r"([\w/\-]+)/[\w\-]*\$(?:INFO|VAR|PARAM|ESCINFO)\[", text)) | set(
        re.findall(r"\$(?:ESC)?INFO\[[^\]]*?,([\w/\-]+)/[\w\-]*,", text))


def main():
    text = sources()
    dirs = dynamic_dirs(text)

    print("# textures")
    for path in sorted((SKIN / "media").rglob("*")):
        if not path.is_file() or path.suffix.lower() not in (".png", ".jpg", ".gif"):
            continue
        rel = path.relative_to(SKIN / "media").as_posix()
        folder = rel.rsplit("/", 1)[0] if "/" in rel else ""
        if KEEP.search(rel) or any(folder == d or folder.startswith(d + "/") for d in dirs):
            continue
        # a reference is the path (possibly with a $PARAM for part of the file name handled above)
        if rel not in text:
            print(rel)

    print("# skin strings")
    po = read(SKIN / "language/resource.language.en_gb/strings.po")
    for number in re.findall(r'msgctxt "#(31\d{3})"', po):
        if not re.search(r"(?<![\d#.])%s(?![\d])" % number, text):
            print(number)

    for kind, ref in (
        ("include", r"<include(?:\s[^>]*)?>\s*{0}\s*</include>|content=\"{0}\"|<include>{0}</include>"),
        ("variable", r"\$(?:ESC)?VAR\[{0}[\],]"),
        ("expression", r"\$EXP\[{0}\]"),
    ):
        print("# %ss" % kind)
        for name in re.findall(r'<%s name="([^"]+)"' % kind, text):
            if not re.search(ref.format(re.escape(name)), text):
                print(name)

    print("# playlists and backgrounds")
    for path in sorted((SKIN / "playlists").glob("*")) + sorted((SKIN / "extras/backgrounds").glob("*")):
        if path.name not in text and "extras/%s/%s" % (path.parent.name, path.name) not in text:
            print(path.relative_to(SKIN).as_posix())


if __name__ == "__main__":
    main()
