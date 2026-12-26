# Home Minimal

A Kodi skin for films and TV shows, made to be read from the sofa and used with a remote. The home screen shows one row of posters at a time and describes the one in focus. Selecting a film or an episode opens its page, with the plot, the cast and a button to play it. The page of a show goes on with the next episode. Movies and TV Shows can be sorted, browsed by genre and searched by first letter. The skin is based on Estuary, Kodi's default skin.

The repository holds three add-ons:

- `skin.home.minimal`: the skin
- `plugin.video.homeminimal`: a helper the skin needs. It fills the rows of the home screen, runs the search, finds which first letters a list has, picks the pictures of the genre cards, finds the next episode of a show, runs the Watched and Favourite buttons and keeps the clock up to date.
- `repository.homeminimal`: a Kodi repository, so updates install themselves

| | |
|---|---|
| ![Home screen](skin.home.minimal/resources/screenshot-01.jpg) | ![Menu open](skin.home.minimal/resources/screenshot-02.jpg) |
| ![Movies](skin.home.minimal/resources/screenshot-03.jpg) | ![Sort panel](skin.home.minimal/resources/screenshot-04.jpg) |
| ![Seasons of a show](skin.home.minimal/resources/screenshot-05.jpg) | ![Episodes of a season](skin.home.minimal/resources/screenshot-06.jpg) |
| ![Genres](skin.home.minimal/resources/screenshot-07.jpg) | ![Page of a film](skin.home.minimal/resources/screenshot-08.jpg) |
| ![Settings of the skin](skin.home.minimal/resources/screenshot-09.jpg) | ![Playback controls](skin.home.minimal/resources/screenshot-10.jpg) |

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

The first time it runs, the helper changes four Kodi settings:

| Setting | Set to | Why |
|---|---|---|
| Show parent folder items | off | no ".." card at the start of every row |
| Select first unwatched TV show season / episode | on first entry | a season opens at the next episode to watch |
| Show "All items" entry | off | no "All seasons" card among the seasons |
| Default select action | Show information | OK on a film or episode opens its page instead of playing it. New in 0.2.0, so it is also set once after an update |

It sets each of them once. Change them back in Kodi's settings if you like; the skin works either way. The home screen always opens the page. If Kodi crashes before its first normal exit, they are set one more time at the next start. The settings stay as they are when you remove the add-ons.

You can turn this off, or put the four settings back to Kodi's own, under "Kodi settings" on the settings page of the skin.

## Home screen

The home screen has up to eight rows and shows one at a time. A row with nothing in it is left out.

| Row | What is in it |
|---|---|
| Continue watching | what you have begun, and the next episode of every show you follow ("S2 E5 · Up next"), last watched first. Every show is there once. Specials are only there when you have begun one |
| Recently added TV Shows, Recently added Movies | the newest |
| Favourites | the films, shows and episodes among Kodi's favourites. Other favourites are left out |
| Unwatched movies | a choice of films you have not begun; another one every day |
| Watch again | films and shows you have seen; another choice every day |
| Two genre rows, such as "Drama movies" | films of the two genres that have the most. Off at first |

## Settings of the skin

Open Settings and go up to "Home Minimal settings", or use Kodi's own way: Settings, Interface, Skin, "Configure skin".

- **Home rows**: turn each row on or off, and move it with the arrows
- **General**: next episodes in Continue watching, going round at the ends of the home screen, slide animations, scrolling of long texts, touch mode
- **Accent colour**: red, blue, green, purple or amber, for buttons, progress bars and marks. The focus stays white. Kodi's own setting "Colours" is the same thing
- **Kodi settings**: see above
- **On screen display**: closing the playback controls by themselves
- **About**: the versions of the skin and the helper

Everything works at once, without a restart. Kodi loads the skin again for another colour, which takes a moment.

## Search

Search, at the top of the menu, shows Movies, TV Shows, Episodes and People in rows while you type. Pick letters on the row under the query field (Up from there and OK opens Kodi's keyboard instead). A group with nothing in it is left out.

- Case and accents do not count. Every word has to be found; words that begin a word of a title come first. One letter only matches the beginning of words.
- Films and shows are matched by title and original title, episodes by their title, people by name (actors of films and shows, directors of films and episodes; the cast of single episodes is not read).
- OK on a person shows their films and shows.
- A search is remembered once you open one of its results, not while you type. The empty page shows the last eight, and can clear them.
- A row holds the best 30 matches. The Play key and the context menu do nothing on the search page; open the page of the title first.

## Remote and keyboard

| Key | What it does |
|---|---|
| OK, on a film or episode | opens its page. OK again plays or resumes it |
| OK, on a show | opens the show with its seasons, or its episodes if it has one season. The focus is on "Play" or "Resume" for the next episode, so OK again plays it |
| Play | plays at once, without the page |
| Left, from the first poster | opens the menu; in Movies and TV Shows, goes to the letters |
| Up and Down, on the letters | jumps to the next or previous letter that has titles |
| Right or OK, on the letters | back to the posters |
| Left or Back, on the letters | opens the menu |
| Right or Back, in the menu | closes the menu |
| Up and Down, on the home screen | the next or previous row, round and round. The settings of the skin can turn that off |
| Right, on the home screen | the next poster. After the last one the row goes on with the first. A row of six or fewer posters does not move; there the focus goes back to the first |
| Back, on the home screen | opens the menu, from any poster |
| Up, from the top row of Movies or TV Shows | the Sort button. "Genre" in its list shows a card for every genre |
| OK, twice on the same sort order | reverses the order |
| Back, in Movies or TV Shows | opens the menu |
| Back, in a genre | back to the genre cards |
| Up, from the seasons, or the episodes of a show with one season | the buttons of the show: play the next episode, watched, favourite, cast and details |
| Down, on a page | the cast, or the seasons of a show. OK on a name finds their other films and shows |
| Info, or `I` | opens the page of the film, show or episode |
| Menu, `C`, or hold OK | more actions, such as "Mark as watched" |
| Power, at the bottom of the menu, or the power button, or `S` | power menu: exit, power off, restart |

## During playback

- The controls lie over the video without boxes: the title at the top, the seek bar and the buttons at the bottom. Panels and dialogs let the video shine through. The progress has the accent colour. Kodi draws subtitles behind all of this and a skin cannot move them, so they are dimmed while the controls are open.
- **Next episode**: in the last 30 seconds of an episode, or from a chapter called "Credits" or the like, a panel offers the episode after it. "Play now" starts it and marks the one before as watched. "Hide" only closes the panel. While the playback controls are open the panel is part of them: go up from the seek bar to reach it. There is none after the last episode, for films, or for a video that is not in the library. In a list of your own it offers what Kodi would play next, if that is an episode.
- Left alone, the video plays to its end. Whether the next episode then starts by itself is up to Kodi's setting "Play next video automatically" (Settings, Player, Videos). It is off in a new Kodi; turn it on for "Episodes". Kodi alone only does this for an episode started from a season. The helper adds the next episode to Kodi's playlist, so it also works from the home screen and from one season to the next.
- **Skip intro**: a button for 10 seconds at the start of a chapter called "Intro", "Opening" or the like, of up to 3 minutes. When the chapters of an episode have no names and the first is that short, the button says "Skip to chapter 2", because it can be part of the story. Files without chapters have no button.
- **Audio & subtitles**: one button in the controls opens both lists. The mark shows what is in use, OK changes it, Back closes the panel. "Find subtitles" and Kodi's own settings are under the lists.

Without the helper there are Kodi's own dialogs for audio and subtitles, and no offers.

## Known limitations

- The menu has Search, Home, Movies, TV Shows, Live TV (when a TV add-on is set up), Settings and Power. There are no entries for Music, Pictures, Games, Weather or Favourites. Those windows work, but only when something else opens them, such as a key mapping.
- Moving through the letters changes the order to Title, A to Z, if the list was sorted another way.
- The letters work with a remote or keyboard. A mouse cannot click a single letter.
- A genre always opens in the order Title, A to Z.
- A genre card shows a picture from the newest film or show in it that no other card uses. Without the helper it is plain.
- The rows of the home screen load one after the other, so right after the start Up and Down can take a second or two to work.
- A row of the home screen takes note of a favourite that was changed elsewhere within a few seconds. A resume point that was only reset, in Kodi's context menu, shows after the next change to the library.
- When a film is marked as watched in Kodi's context menu on the home screen, or a scan of the library ends there, Kodi itself loads all rows again, about two at a time. The helper cannot prevent that. See the next points for what it means with some versions of Python.
- The rows and colours of the settings page need the helper. Without it the home screen has its first three rows as Kodi has them.
- On the home screen, Left on the first poster opens the menu. If you got there by going past the last one, that takes up to a second; before that, Left goes back to the last poster.
- While Right is held down on the home screen, a row can skip a little when it starts over. Without the helper, a row stops at its end and jumps back to the first poster.
- Where Kodi uses Python 3.12.0 to 3.12.6, such as on Ubuntu 24.04, a fault in Python can crash Kodi when several add-ons run at the same moment. The helper avoids that for its own rows; it cannot for other add-ons. Kodi's own builds use Python 3.11, which does not have the fault.
- A long plot on the home screen stops after three lines, sometimes in the middle of a sentence. The Plot button on its page has all of it.
- Shows can be sorted by number of episodes. Kodi cannot sort them by number of unwatched episodes.
- When sorted by date added, dates have the short format of your region, such as 12/24/2026. The pages write 24 Dec 2026, but Kodi does not let a skin do that in its own lists.
- Live TV and music use Estuary's layout and side menu in the new colours.
- "Mark watched" on the page of a show marks all of its episodes. It asks first when some are watched already. A show with hundreds of episodes takes a moment.
- The buttons of a show are not above the episodes of a season when it has several. They are one Back away.
- Films and episodes added with "Add favourite" open their page from Kodi's favourites. Ones added before 0.2.1, or with Kodi's own menu, play at once. The new ones find a film by its title and year, so add it again after changing those.
- The page lists the cast. The director is among the facts, and other crew is not shown: Kodi does not give it to a skin with pictures.
- Sound and subtitles are chosen during playback. Kodi cannot set them before.
- "Skip intro" and the early "Next episode" need chapters with names in the file, such as "Intro" and "Credits". Most files have none; nothing guesses where an intro is.
- While "Skip intro" or "Next episode" is on the screen it has the focus: OK uses the button instead of opening the controls. Back takes it away.
- "Play now" starts the next episode from its beginning, also when it was begun before.
- "Audio & subtitles" lists up to 16 audio tracks and 60 subtitles. "Audio settings" and "Subtitle settings" have all of them.
- On Kodi 20, OK on a video file that is not in the library only says that there is no information. Press Play instead. Kodi 21 plays it.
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
- `make_test_library.py` makes the made-up library for it, with `--long` also videos to try the player
- `kodi-test.sh` starts Kodi without a screen, presses keys and takes screenshots; see `tools/README.md`
- `build_repo.py` builds the zips and the listing in `repo/`. Raise the version in `addon.xml` first, or Kodi will not offer the update.

Tests: `python3 -m pytest -q tests`

## Credits and licences

- Estuary by phil65 and Team Kodi: artwork CC BY-SA 4.0, code GPL-2.0. The skin has the same licences, see `skin.home.minimal/LICENSE.txt`.
- Atkinson Hyperlegible Next by the Braille Institute: SIL Open Font License, see `skin.home.minimal/fonts/atkinson_license.txt`.
- Noto Mono by Google: SIL Open Font License, see `skin.home.minimal/fonts/noto_license.txt`.
- The helper: GPL-2.0 or later.

Home Minimal is not made or endorsed by Team Kodi.
