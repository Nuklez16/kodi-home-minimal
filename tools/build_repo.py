#!/usr/bin/env python3
"""Build the Kodi add-on repository served from GitHub.

Writes, under repo/ (committed, served by raw.githubusercontent.com):
  addons.xml, addons.xml.md5
  <addon id>/<addon id>-<version>.zip   one per add-on, older versions removed
  <addon id>/icon.png                   where the add-on has one
and repository.homeminimal-<version>.zip at the repository root, the one file
a user installs by hand.

Kodi only offers an update when an add-on's version in addon.xml goes up, so
bump the version before running this.  Usage: tools/build_repo.py [--check]
(--check exits 1 if repo/ is out of date with the sources).
"""
import hashlib
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDONS = ("skin.home.minimal", "plugin.video.homeminimal", "repository.homeminimal")
REPO = os.path.join(ROOT, "repo")
SKIP_DIRS = {"__pycache__", ".git", ".pytest_cache"}
SKIP_SUFFIXES = (".pyc", ".pyo", ".DS_Store")
# Fixed timestamp so the same sources always give byte-identical zips.
STAMP = (2020, 1, 1, 0, 0, 0)


def addon_xml(addon_id):
    with open(os.path.join(ROOT, addon_id, "addon.xml"), encoding="utf-8") as handle:
        return handle.read()


def version_of(addon_id):
    root = ET.fromstring(addon_xml(addon_id))
    if root.get("id") != addon_id:
        sys.exit("%s/addon.xml has id %r" % (addon_id, root.get("id")))
    return root.get("version")


def files_of(addon_id):
    base = os.path.join(ROOT, addon_id)
    found = []
    for folder, dirs, names in os.walk(base):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(names):
            if not name.endswith(SKIP_SUFFIXES):
                found.append(os.path.join(folder, name))
    return found


def write_zip(addon_id, target):
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files_of(addon_id):
            name = os.path.relpath(path, ROOT).replace(os.sep, "/")
            info = zipfile.ZipInfo(name, STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(path, "rb") as handle:
                archive.writestr(info, handle.read())


def build(out):
    if os.path.isdir(out):
        shutil.rmtree(out)
    entries = []
    for addon_id in ADDONS:
        version = version_of(addon_id)
        write_zip(addon_id, os.path.join(out, addon_id, "%s-%s.zip" % (addon_id, version)))
        for icon in ("icon.png", os.path.join("resources", "icon.png")):
            source = os.path.join(ROOT, addon_id, icon)
            if os.path.exists(source):
                target = os.path.join(out, addon_id, icon)
                os.makedirs(os.path.dirname(target), exist_ok=True)
                shutil.copyfile(source, target)
        text = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", addon_xml(addon_id)).strip()
        entries.append(text)
    listing = '<?xml version="1.0" encoding="UTF-8"?>\n<addons>\n%s\n</addons>\n' % "\n".join(entries)
    ET.fromstring(listing)  # must parse
    with open(os.path.join(out, "addons.xml"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(listing)
    digest = hashlib.md5(listing.encode("utf-8")).hexdigest()
    with open(os.path.join(out, "addons.xml.md5"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(digest)
    return {addon_id: version_of(addon_id) for addon_id in ADDONS}


def tree_digest(folder):
    digest = hashlib.sha256()
    for base, dirs, names in os.walk(folder):
        dirs.sort()
        for name in sorted(names):
            path = os.path.join(base, name)
            digest.update(os.path.relpath(path, folder).encode())
            with open(path, "rb") as handle:
                digest.update(handle.read())
    return digest.hexdigest()


def main():
    if "--check" in sys.argv:
        import tempfile
        with tempfile.TemporaryDirectory() as scratch:
            fresh = os.path.join(scratch, "repo")
            build(fresh)
            if not os.path.isdir(REPO) or tree_digest(fresh) != tree_digest(REPO):
                sys.exit("repo/ is out of date: run tools/build_repo.py")
        print("repo/ is up to date")
        return
    versions = build(REPO)
    # The hand-installed repository zip, at a stable place in the repo root.
    for name in os.listdir(ROOT):
        if re.match(r"repository\.homeminimal-.*\.zip$", name):
            os.remove(os.path.join(ROOT, name))
    name = "repository.homeminimal-%s.zip" % versions["repository.homeminimal"]
    shutil.copyfile(os.path.join(REPO, "repository.homeminimal", name), os.path.join(ROOT, name))
    for addon_id, version in versions.items():
        print("%s %s" % (addon_id, version))


if __name__ == "__main__":
    main()
