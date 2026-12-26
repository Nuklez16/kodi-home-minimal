# Home Minimal

A Kodi skin for films and TV shows, made to be read from the sofa and used with a remote. The home screen shows one row of posters at a time and describes the one in focus. The skin is based on Estuary, Kodi's default skin.

The repository holds three add-ons:

- `skin.home.minimal`: the skin
- `plugin.video.homeminimal`: a helper the skin needs. It fills the rows of the home screen, runs the search and keeps the clock up to date.
- `repository.homeminimal`: a Kodi repository, so updates install themselves

| | |
|---|---|
| ![Home screen](skin.home.minimal/resources/screenshot-01.jpg) | ![Menu open](skin.home.minimal/resources/screenshot-02.jpg) |
| ![Movies](skin.home.minimal/resources/screenshot-03.jpg) | ![Sort panel](skin.home.minimal/resources/screenshot-04.jpg) |
| ![Seasons of a show](skin.home.minimal/resources/screenshot-05.jpg) | ![Episodes of a season](skin.home.minimal/resources/screenshot-06.jpg) |

The films and shows in the pictures are made up.

## Requirements

Kodi 21 (Omega). The skin was tested on Kodi 20.5 without a screen, using a script and a made-up library. It has not been run on Kodi 21 or on a real TV yet.

## Install

1. Download `repository.homeminimal-1.0.0.zip` from this repository to the device, or to a place Kodi can reach.
2. In Kodi, open Settings, System, Add-ons and turn on "Unknown sources".
3. Open Settings, Add-ons, "Install from zip file" and choose the file.
4. Choose "Install from repository", Home Minimal Repository, Look and feel, Skin, Home Minimal, Install. The helper is installed with it.
5. Answer Yes when Kodi asks whether to switch to the skin. You can also choose it later under Settings, Interface, Skin.

Kodi installs a new version by itself after the version number of an add-on goes up.

## What the helper changes in Kodi

The first time it runs, the helper changes three Kodi settings:

| Setting | Set to | Why |
|---|---|---|
| Show parent folder items | off | no ".." card at the start of every row |
| Select first unwatched TV show season / episode | on first entry | a season opens at the next episode to watch |
| Show "All items" entry | off | no "All seasons" card among the seasons |

It does this once. Change them back in Kodi's settings if you like; the skin works either way. If Kodi crashes before its first normal exit, they are set one more time at the next start. The settings stay as they are when you remove the add-ons.

## Remote and keyboard

| Key | What it does |
|---|---|
| Left, from the first poster | opens the menu |
| Right or Back, in the menu | closes the menu |
| Up and Down, on the home screen | the next or previous row |
| Up, from the top row of Movies or TV Shows | the Sort button |
| OK, twice on the same sort order | reverses the order |
| Back, in Movies or TV Shows | opens the menu |
| Info, or `I` | information about the film, show or episode |
| Menu, `C`, or hold OK | more actions, such as "Mark as watched" |
| Power button, or `S` | power menu: exit, power off, restart |

## Known limitations

- The menu has Search, Home, Movies, TV Shows, Live TV (when a TV add-on is set up) and Settings. There are no entries for Music, Pictures, Games, Weather or Favourites. Those windows work, but only when something else opens them, such as a key mapping.
- The skin has no button for the power menu. A remote without a power button needs a key mapped to `ActivateWindow(ShutdownMenu)`.
- A long plot on the home screen stops after three lines, sometimes in the middle of a sentence. The information dialog has all of it.
- Shows can be sorted by number of episodes. Kodi cannot sort them by number of unwatched episodes.
- When sorted by date added, dates have the short format of your region, such as 12/24/2026.
- Live TV and music use Estuary's layout and side menu in the new colours.
- The information dialog has no "watched" button. Use the menu key on the poster.
- Versions and extras of a film, new in Kodi 21, could not be tried on Kodi 20.
- Only English texts for the parts that are new in this skin.

## Development

To run the skin from a clone, link the two add-ons into Kodi's add-on folder (`~/.kodi/addons` on Linux), restart Kodi and enable them under Settings, Add-ons, My add-ons:

```sh
git clone https://github.com/Nuklez16/kodi-home-minimal
ln -s "$PWD/kodi-home-minimal/skin.home.minimal" "$PWD/kodi-home-minimal/plugin.video.homeminimal" ~/.kodi/addons/
```

Tools, all in `tools/`:

- `check_skin.py` finds broken references in the skin's XML: includes, variables, colours, fonts, texts and pictures
- `find_unused_media.py` lists pictures, texts and includes nothing uses
- `make_textures.py` draws the skin's own pictures
- `kodi-test.sh` starts Kodi without a screen, presses keys and takes screenshots; see `tools/README.md`
- `build_repo.py` builds the zips and the listing in `repo/`. Raise the version in `addon.xml` first, or Kodi will not offer the update.

Tests: `python3 -m pytest -q tests`

## Credits and licences

- Estuary by phil65 and Team Kodi: artwork CC BY-SA 4.0, code GPL-2.0. The skin has the same licences, see `skin.home.minimal/LICENSE.txt`.
- Atkinson Hyperlegible Next by the Braille Institute: SIL Open Font License, see `skin.home.minimal/fonts/atkinson_license.txt`.
- Noto Mono by Google: SIL Open Font License, see `skin.home.minimal/fonts/noto_license.txt`.
- The helper: GPL-2.0 or later.

Home Minimal is not made or endorsed by Team Kodi.
