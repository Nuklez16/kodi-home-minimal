# Headless Kodi test harness

```sh
tools/kodi-test.sh start t1              # Xvfb + Kodi + skin + plugin + sample library (~15 s fresh, ~10 s after stop)
tools/kodi-test.sh shot t1 /tmp/x.png    # 1920x1080 screenshot
tools/kodi-test.sh key t1 right down select        # left/right/up/down/select/back/home/contextmenu/info/osd or any action name
tools/kodi-test.sh builtin t1 'ActivateWindow(Videos,videodb://movies/titles/,return)'
tools/kodi-test.sh info t1 System.CurrentWindow Container.NumItems 'Control.HasFocus(9000)'
tools/kodi-test.sh rpc t1 '{"jsonrpc":"2.0","id":1,"method":"JSONRPC.Ping"}'
tools/kodi-test.sh reload t1             # ReloadSkin(); addon dirs are symlinks, so XML edits are live
tools/kodi-test.sh log t1 [-e [--all]]   # tail, or distinct errors/skin warnings (--all keeps environment noise)
tools/kodi-test.sh status|stop|clean t1  # clean = stop and delete the instance
```
The name defaults to `default`; each instance has its own HOME, display and ports under
`/tmp/claude-0/s/326009767698/scratchpad/kodi/`. Overrides: `KODI_SKIN=skin.estuary`, `KODI_TEST_BASE`,
`KODI_LIBRARY`, `KODI_DISPLAY`, `KODI_PORT`, `KODI_TCPPORT`, `KODI_KEY_DELAY`.
Library: `tools/make_test_library.py [dir] [--force] [--extra N]` (needs Pillow, ffmpeg). `--extra 160` adds 160 films and
40 shows with no titles in Q or X, to try the letters and long lists. Make it in a folder of its own and start with
`KODI_LIBRARY=<that folder>`. `--long` adds the show "Long Takes" and the film "One Long Take": 90 seconds each, with chapters,
two audio tracks and two subtitles, for the prompts and panels of the player. The other videos are too short for those.
Set `KODI_LIBRARY` for every `start`.

Caveats
- The test Kodi is 20.5 (Nexus), the skin targets 21 (Omega). `start` bumps the system `xbmc.gui` to 5.17.0.
- On 20: `DialogFavourites.xml` is required but Omega skins lack it; video version/extras infolabels,
  windows and strings 40000+ do not exist (blank labels in Video info). Check such things on 21.
- `key home` does not close modal dialogs; use `key back` first. In Estuary widgets `back` jumps to the first
  item; `left` from there returns to the menu. Check focus with `info System.CurrentControlID`.
- Info/booleans are printed as `label=... bool=...`; read the one that matches what you asked.
- Plugin service code is not hot-reloaded: disable/enable it (`Addons.SetAddonEnabled`) or stop/start.
- Playing a sample file (8 s) overwrites its nominal runtime and watch state; `clean` + `start` restores them.
- Software GL: each running instance uses most of a CPU core, so stop instances you are not using.
- `start` waits for the whole sample library. For the empty state, start, then remove the films and shows over
  JSON-RPC (`VideoLibrary.RemoveMovie`, `RemoveTVShow`); do not stop and start in between.
- Ubuntu 24.04 has Python 3.12.3, which can crash Kodi without a word when several plugin or script calls overlap
  (`Py_EndInterpreter` in the core dump, fixed in Python 3.12.7). `builtin` runs a script too: go easy on it while rows load.
- Expected in `log -e` on 20: `font_clock(roboto-thin.ttf)` (stock Estuary, before the switch), `selectvideoversion`
  and `selectvideoextra` (windows of 21), and control 15100 in Weather without a weather add-on.

Static checks: `python3 tools/check_skin.py` (exit code 1 on a broken reference), `python3 tools/find_unused_media.py`.
