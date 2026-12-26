"""Implementation of tools/kodi-test.sh (headless Kodi instances for skin development)."""
import base64
import fcntl
import glob
import json
import os
import re
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET

TOOLS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(TOOLS)
BASE = os.environ.get("KODI_TEST_BASE", "/tmp/claude-0/s/326009767698/scratchpad/kodi")
LIBRARY = os.environ.get("KODI_LIBRARY", os.path.join(BASE, "library"))
KODI_BIN = "/usr/lib/x86_64-linux-gnu/kodi/kodi.bin"
GUI_ADDON = "/usr/share/kodi/addons/xbmc.gui/addon.xml"
SKIN = "skin.home.minimal"
PLUGIN = "plugin.video.homeminimal"
HELPER = "script.testhelper"

# log -e: skin problems we always want, and environmental noise we hide
SKIN_PATTERNS = re.compile(
    r"has invalid|invalid include|invalid (variable|expression|condition|type|texture|font)|Unable to load|"
    r"Unable to (find|parse|resolve)|Label Formating|Label Formatting|Misformatted|XMLHandle|Error loading|"
    r"Failed to (load|parse|open skin)|missing closing|unmatched|could ?n[o']t (load|find|parse)|"
    r"asked to focus|Traceback|EXCEPTION|Skin .*(error|invalid)|<skin", re.I)
NOISE = re.compile(
    r"ActiveAE|ActiveAESink|Zeroconf|mirrors\.kodi\.tv|CRepository|CCurlFile|VDPAU|VAAPI|DBus|"
    r"CViewStateSettings|JSONRPC: Could not parse type|libva|CAESinkALSA|OutputPicture|MSGQ_NOT_INIT|/media/qr/", re.I)

KEYS = {"left": "Input.Left", "right": "Input.Right", "up": "Input.Up", "down": "Input.Down",
        "select": "Input.Select", "back": "Input.Back", "home": "Input.Home",
        "contextmenu": "Input.ContextMenu", "info": "Input.Info", "osd": "Input.ShowOSD"}


def die(message):
    sys.exit("kodi-test: " + message)


class Instance:
    def __init__(self, name):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            die("bad instance name %r" % name)
        self.name = name
        self.home = os.path.join(BASE, "home-" + name)
        self.data = os.path.join(self.home, ".kodi")
        self.userdata = os.path.join(self.data, "userdata")
        self.logfile = os.path.join(self.data, "temp", "kodi.log")
        self.statefile = os.path.join(self.home, "instance.json")
        try:
            with open(self.statefile) as handle:
                self.state = json.load(handle)
        except (OSError, ValueError):
            self.state = {}

    def save(self):
        with open(self.statefile + ".tmp", "w") as handle:
            json.dump(self.state, handle, indent=1)
        os.replace(self.statefile + ".tmp", self.statefile)

    # ---- processes -------------------------------------------------------
    def alive(self, kind):
        """True if the recorded pid is still the process this instance started."""
        pid = self.state.get(kind + "_pid")
        if not pid:
            return False
        try:
            with open("/proc/%d/stat" % pid) as handle:
                fields = handle.read().rsplit(")", 1)[1].split()
            return fields[0] != "Z" and fields[19] == self.state.get(kind + "_start")
        except OSError:
            return False

    def record(self, kind, pid):
        with open("/proc/%d/stat" % pid) as handle:
            self.state[kind + "_start"] = handle.read().rsplit(")", 1)[1].split()[19]
        self.state[kind + "_pid"] = pid
        self.save()

    def end(self, kind, timeout=10):
        for sig in (signal.SIGTERM, signal.SIGKILL):
            if not self.alive(kind):
                return
            os.kill(self.state[kind + "_pid"], sig)
            deadline = time.time() + timeout
            while self.alive(kind) and time.time() < deadline:
                time.sleep(0.2)

    # ---- JSON-RPC --------------------------------------------------------
    def post(self, payload, timeout=30):
        if "port" not in self.state:
            die("instance %r has not been started" % self.name)
        request = urllib.request.Request("http://127.0.0.1:%d/jsonrpc" % self.state["port"],
                                         data=payload.encode(), headers={"Content-Type": "application/json"})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(request, timeout=timeout) as response:
            return response.read().decode()

    def rpc(self, method, params=None, timeout=30):
        body = {"jsonrpc": "2.0", "id": 1, "method": method}
        if params is not None:
            body["params"] = params
        reply = json.loads(self.post(json.dumps(body), timeout))
        if "error" in reply:
            raise RuntimeError("%s: %s" % (method, json.dumps(reply["error"])))
        return reply["result"]

    def builtin(self, command, timeout=20):
        token = str(time.time_ns())
        ack = os.path.join(self.data, "temp", "testhelper.ack")
        self.rpc("Addons.ExecuteAddon", {"addonid": HELPER, "params": [
            base64.urlsafe_b64encode(command.encode()).decode(), token]})
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                with open(ack) as handle:
                    if handle.read() == token:
                        return
            except OSError:
                pass
            time.sleep(0.05)
        die("builtin %r was not acknowledged by %s (see log)" % (command, HELPER))

    def booleans(self, *conditions):
        return self.rpc("XBMC.GetInfoBooleans", {"booleans": list(conditions)})

    def labels(self, *labels):
        return self.rpc("XBMC.GetInfoLabels", {"labels": list(labels)})


def wait_for(what, check, timeout=90, interval=0.3):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            result = check()
            if result:
                return result
        except (OSError, RuntimeError, ValueError) as error:
            last = error
        time.sleep(interval)
    die("timed out waiting for %s%s" % (what, " (%s)" % last if last else ""))


# ---- instance setup ------------------------------------------------------
def patch_gui_abi():
    """Kodi 20 ships xbmc.gui 5.16.0; the skin needs 5.17.0. Test machine only."""
    with open(GUI_ADDON) as handle:
        text = handle.read()
    match = re.search(r'id="xbmc\.gui" version="(\d+)\.(\d+)\.(\d+)"', text)
    if match and (int(match[1]), int(match[2])) < (5, 17):
        text = text.replace(match[0], 'id="xbmc.gui" version="5.17.0"')
        with open(GUI_ADDON, "w") as handle:
            handle.write(text)


def port_free(port):
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("0.0.0.0", port))
            return True
        except OSError:
            return False


def start_xvfb(inst):
    """Pick display and ports and start Xvfb, under a lock so parallel starts don't collide."""
    with open(os.path.join(BASE, "alloc.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        taken = set()
        for path in glob.glob(os.path.join(BASE, "home-*")):
            other = Instance(os.path.basename(path)[5:])
            if other.name != inst.name and (other.alive("xvfb") or other.alive("kodi")):
                taken.update((other.state.get("display"), other.state.get("port"), other.state.get("tcpport")))

        def pick(env, start, free):
            if os.environ.get(env):
                return int(os.environ[env])
            for number in range(start, start + 200):
                if number not in taken and free(number):
                    return number
            die("no free value for " + env)

        display = pick("KODI_DISPLAY", 90, lambda n: not os.path.exists("/tmp/.X%d-lock" % n)
                       and not os.path.exists("/tmp/.X11-unix/X%d" % n))
        inst.state.update(display=display, port=pick("KODI_PORT", 8180, port_free),
                          tcpport=pick("KODI_TCPPORT", 9180, port_free))
        with open(os.path.join(inst.home, "xvfb.log"), "w") as log:
            process = subprocess.Popen(["Xvfb", ":%d" % display, "-screen", "0", "1920x1080x24",
                                        "-nolisten", "tcp", "-nocursor"],
                                       stdout=log, stderr=log, start_new_session=True)
        inst.record("xvfb", process.pid)
        wait_for("Xvfb", lambda: os.path.exists("/tmp/.X11-unix/X%d" % display) or
                 (process.poll() is not None and die("Xvfb exited, see %s/xvfb.log" % inst.home)), 15, 0.1)


def seed_config(inst):
    os.makedirs(inst.userdata, exist_ok=True)
    settings = {
        "services.webserver": "true", "services.webserverport": str(inst.state["port"]),
        "services.webserverauthentication": "false", "services.webserverpassword": "",
        "services.esenabled": "false", "services.zeroconf": "false", "services.upnp": "false",
        "services.airplay": "false", "screensaver.mode": "", "general.addonupdates": "2",
        "general.addonnotifications": "false", "addons.unknownsources": "true",
        "debug.showloginfo": "false", "powermanagement.displaysoff": "0",
        "videolibrary.updateonstartup": "false",
        # keep the NFO stream details (nominal runtimes); the sample files are all 8 seconds long
        "myvideos.extractflags": "false", "myvideos.extractthumb": "false",
    }
    path = os.path.join(inst.userdata, "guisettings.xml")
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError):
        root = ET.Element("settings", version="2")
        ET.SubElement(root, "resolutions")
        ET.SubElement(root, "viewstates")
    for key, value in settings.items():
        node = root.find("setting[@id='%s']" % key)
        if node is None:
            node = ET.SubElement(root, "setting", id=key)
        node.attrib.pop("default", None)
        node.text = value
    ET.ElementTree(root).write(path)
    with open(os.path.join(inst.userdata, "advancedsettings.xml"), "w") as handle:
        handle.write("""<advancedsettings version="1.0">
  <loglevel hide="false">1</loglevel>
  <splash>false</splash>
  <jsonrpc><tcpport>%d</tcpport><compactoutput>true</compactoutput></jsonrpc>
</advancedsettings>
""" % inst.state["tcpport"])
    with open(os.path.join(inst.userdata, "sources.xml"), "w") as handle:
        sources = "".join('<source><name>%s</name><path pathversion="1">%s/%s/</path></source>' % (n, LIBRARY, n)
                          for n in ("Movies", "TV"))
        handle.write('<sources><video><default pathversion="1"></default>%s</video></sources>\n' % sources)
    with open(os.path.join(inst.home, ".asoundrc"), "w") as handle:
        handle.write("pcm.!default { type null }\nctl.!default { type null }\n")


def link_addons(inst):
    """Symlink the repo addons into the instance. Returns the ids that are present."""
    addons = os.path.join(inst.data, "addons")
    os.makedirs(addons, exist_ok=True)
    present = []
    for addon_id, source in ((HELPER, os.path.join(TOOLS, HELPER)),
                             (PLUGIN, os.path.join(REPO, PLUGIN)), (SKIN, os.path.join(REPO, SKIN))):
        link = os.path.join(addons, addon_id)
        if os.path.exists(os.path.join(source, "addon.xml")):
            if os.path.islink(link) and os.readlink(link) != source:
                os.unlink(link)
            if not os.path.lexists(link):
                os.symlink(source, link)
            present.append(addon_id)
        elif os.path.islink(link):
            os.unlink(link)
    return present


def launch_kodi(inst):
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy") and k != "WAYLAND_DISPLAY"}
    env.update(HOME=inst.home, DISPLAY=":%d" % inst.state["display"], LIBGL_ALWAYS_SOFTWARE="1",
               KODI_AE_SINK="ALSA")
    env.pop("KODI_DATA", None)
    with open(os.path.join(inst.home, "kodi.out"), "w") as out:
        process = subprocess.Popen([KODI_BIN, "--standalone"], env=env, cwd=inst.home, stdin=subprocess.DEVNULL,
                                   stdout=out, stderr=out, start_new_session=True)
    inst.record("kodi", process.pid)

    def ready():
        if process.poll() is not None:
            die("Kodi exited early, see %s" % inst.logfile)
        return inst.rpc("JSONRPC.Ping", timeout=3) == "pong"
    wait_for("JSON-RPC", ready)
    # wait for the GUI itself (JSON-RPC answers slightly before the home window is up)
    wait_for("home window", lambda: inst.booleans("Window.IsVisible(home)")["Window.IsVisible(home)"])


def addon_enabled(inst, addon_id):
    """None if Kodi does not know the addon."""
    try:
        return inst.rpc("Addons.GetAddonDetails", {"addonid": addon_id, "properties": ["enabled"]})["addon"]["enabled"]
    except RuntimeError:
        return None


def enable_addons(inst, present):
    for addon_id in present:  # helper first: it is needed for UpdateLocalAddons
        if addon_enabled(inst, addon_id) is None:
            if addon_id == HELPER:
                die("Kodi did not pick up %s" % HELPER)
            inst.builtin("UpdateLocalAddons")
            wait_for(addon_id + " to be found (is its addon.xml valid?)",
                     lambda: addon_enabled(inst, addon_id) is not None, 30)
        if not addon_enabled(inst, addon_id):
            inst.rpc("Addons.SetAddonEnabled", {"addonid": addon_id, "enabled": True})
            wait_for(addon_id + " to be enabled (unmet dependency? see log)",
                     lambda: addon_enabled(inst, addon_id), 20)
    if addon_enabled(inst, "repository.xbmc.org"):  # unreachable here; only makes log noise
        inst.rpc("Addons.SetAddonEnabled", {"addonid": "repository.xbmc.org", "enabled": False})


def dialog_open(inst):
    return inst.booleans("Window.IsVisible(yesnodialog)")["Window.IsVisible(yesnodialog)"]


def dismiss_prompts(inst):
    """On first start Kodi 20 asks "enable this add-on?" once per dropped-in addon; close them all."""
    quiet_since = time.time()
    deadline = quiet_since + 45
    while time.time() - quiet_since < 2 and time.time() < deadline:
        if dialog_open(inst):
            inst.rpc("Input.Back")
            quiet_since = time.time()
        time.sleep(0.4)


def current_skin(inst):
    return inst.rpc("Settings.GetSettingValue", {"setting": "lookandfeel.skin"})["value"]


def set_skin(inst, skin):
    if current_skin(inst) == skin:
        return
    errors = []

    def change():
        try:
            inst.rpc("Settings.SetSettingValue", {"setting": "lookandfeel.skin", "value": skin}, 60)
        except Exception as error:  # reported below if the skin did not change
            errors.append(error)
    thread = threading.Thread(target=change, daemon=True)
    thread.start()
    # Kodi asks "keep this skin?" and reverts after a few seconds: click Yes (control 11)
    wait_for("the keep-skin dialog", lambda: dialog_open(inst) or errors, 45, 0.2)
    time.sleep(1)
    inst.builtin("SendClick(yesnodialog,11)")
    thread.join(30)
    wait_for("the dialog to close", lambda: not dialog_open(inst), 20)
    if current_skin(inst) != skin:
        die("could not switch to %s %s (see: log %s -e)" % (skin, errors or "", inst.name))


def library_counts(inst):
    movies = inst.rpc("VideoLibrary.GetMovies", {"limits": {"end": 1}})["limits"]["total"]
    shows = inst.rpc("VideoLibrary.GetTVShows", {"limits": {"end": 1}})["limits"]["total"]
    episodes = inst.rpc("VideoLibrary.GetEpisodes", {"limits": {"end": 1}})["limits"]["total"]
    return movies, shows, episodes


def set_content(inst):
    """Kodi 20 has no JSON-RPC for source content, so write the path rows directly."""
    databases = glob.glob(os.path.join(inst.userdata, "Database", "MyVideos*.db"))
    database = max(databases, key=lambda p: int(re.search(r"(\d+)\.db$", p)[1]))
    connection = sqlite3.connect(database, timeout=30)
    with connection:
        for folder, content, recursive, folder_names in (("Movies", "movies", 2147483647, 1),
                                                         ("TV", "tvshows", 0, 0)):
            path = "%s/%s/" % (LIBRARY, folder)
            values = (content, "metadata.local", recursive, folder_names, "", 0, 0, path)
            columns = "strContent=?, strScraper=?, scanRecursive=?, useFolderNames=?, strSettings=?, noUpdate=?, exclude=?"
            if not connection.execute("UPDATE path SET %s WHERE strPath=?" % columns, values).rowcount:
                connection.execute("INSERT INTO path (strContent, strScraper, scanRecursive, useFolderNames, "
                                   "strSettings, noUpdate, exclude, strPath) VALUES (?,?,?,?,?,?,?,?)", values)
    connection.close()


def apply_watch_state(inst, manifest):
    movies = {m["title"]: m["movieid"] for m in inst.rpc("VideoLibrary.GetMovies", {"properties": ["title"]})["movies"]}
    for movie in manifest["movies"]:
        params = {"movieid": movies[movie["title"]], "playcount": int(movie["watched"]),
                  "resume": {"position": movie["resume"], "total": movie["runtime"] if movie["resume"] else 0}}
        if movie["lastplayed"]:
            params["lastplayed"] = movie["lastplayed"]
        inst.rpc("VideoLibrary.SetMovieDetails", params)
    shows = {s["title"]: s["tvshowid"] for s in inst.rpc("VideoLibrary.GetTVShows", {"properties": ["title"]})["tvshows"]}
    for show in manifest["shows"]:
        ids = {(e["season"], e["episode"]): e["episodeid"] for e in inst.rpc(
            "VideoLibrary.GetEpisodes", {"tvshowid": shows[show["title"]], "properties": ["season", "episode"]})["episodes"]}
        for episode in show["episodes"]:
            params = {"episodeid": ids[(episode["season"], episode["episode"])], "playcount": int(episode["watched"]),
                      "resume": {"position": episode["resume"], "total": episode["runtime"] if episode["resume"] else 0}}
            if episode["lastplayed"]:
                params["lastplayed"] = episode["lastplayed"]
            inst.rpc("VideoLibrary.SetEpisodeDetails", params)


def ensure_library(inst):
    with open(os.path.join(LIBRARY, "manifest.json")) as handle:
        manifest = json.load(handle)
    expected = (len(manifest["movies"]), len(manifest["shows"]), sum(len(s["episodes"]) for s in manifest["shows"]))
    marker = os.path.join(inst.home, "library.done")
    if library_counts(inst) == expected and os.path.exists(marker):
        return False
    set_content(inst)
    inst.rpc("VideoLibrary.Scan", {"showdialogs": False})
    wait_for("library scan (%d movies, %d shows, %d episodes)" % expected,
             lambda: library_counts(inst) == expected
             and not inst.booleans("Library.IsScanningVideo")["Library.IsScanningVideo"], 180, 1)
    apply_watch_state(inst, manifest)
    open(marker, "w").close()
    return True


# ---- subcommands ---------------------------------------------------------
def cmd_start(inst, args):
    started = time.time()
    os.makedirs(inst.home, exist_ok=True)
    skin = os.environ.get("KODI_SKIN", SKIN)
    with open(os.path.join(inst.home, "start.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        inst = Instance(inst.name)
        patch_gui_abi()
        ensure_library_files()
        running = inst.alive("kodi") and inst.alive("xvfb")
        if not running:
            inst.end("kodi")
            inst.end("xvfb")
            start_xvfb(inst)
            seed_config(inst)
        present = link_addons(inst)
        if skin == SKIN and SKIN not in present:
            die("%s/%s/addon.xml is missing" % (REPO, SKIN))
        if not running:
            launch_kodi(inst)
        enable_addons(inst, present)
        dismiss_prompts(inst)
        set_skin(inst, skin)
        if ensure_library(inst) or not running:
            inst.builtin("ReloadSkin()")
            time.sleep(2)
            inst.rpc("Input.Home")
            time.sleep(3)  # let widgets and artwork load
    print("%s '%s' in %.0fs: display=:%d port=%d skin=%s plugin=%s log=%s" % (
        "already running" if running else "started", inst.name, time.time() - started, inst.state["display"],
        inst.state["port"], current_skin(inst), "yes" if PLUGIN in present else "no", inst.logfile))


def ensure_library_files():
    # the generator itself re-checks the version; the lock keeps parallel starts from clashing
    os.makedirs(BASE, exist_ok=True)
    with open(os.path.join(BASE, "library.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        subprocess.run([sys.executable, os.path.join(TOOLS, "make_test_library.py"), LIBRARY],
                       check=True, stdout=subprocess.DEVNULL)


def cmd_stop(inst, args):
    if inst.alive("kodi"):
        try:
            inst.rpc("Application.Quit", timeout=5)
        except (OSError, RuntimeError, ValueError):
            pass
        deadline = time.time() + 20
        while inst.alive("kodi") and time.time() < deadline:
            time.sleep(0.3)
        if inst.alive("kodi"):
            print("Kodi did not quit cleanly; killing it")
            inst.end("kodi", 5)
    inst.end("xvfb")
    print("stopped '%s'" % inst.name)


def cmd_clean(inst, args):
    cmd_stop(inst, args)
    shutil.rmtree(inst.home, ignore_errors=True)
    print("removed " + inst.home)


def cmd_status(inst, args):
    running = inst.alive("kodi")
    print("%s: kodi=%s xvfb=%s display=:%s port=%s home=%s" % (
        inst.name, "running" if running else "stopped", "running" if inst.alive("xvfb") else "stopped",
        inst.state.get("display", "-"), inst.state.get("port", "-"), inst.home))
    if running:
        print("skin=%s window=%s movies/shows/episodes=%s" % (
            current_skin(inst), inst.labels("System.CurrentWindow")["System.CurrentWindow"],
            "/".join(map(str, library_counts(inst)))))


def require_running(inst):
    if not inst.alive("kodi"):
        die("instance %r is not running (tools/kodi-test.sh start %s)" % (inst.name, inst.name))


def cmd_shot(inst, args):
    if len(args) != 1:
        die("usage: shot [name] <out.png>")
    if not inst.alive("xvfb"):
        die("instance %r has no display running" % inst.name)
    out = os.path.abspath(args[0])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.run(["import", "-display", ":%d" % inst.state["display"], "-window", "root", "png:" + out], check=True)
    print(out)


def cmd_rpc(inst, args):
    require_running(inst)
    if len(args) != 1:
        die("usage: rpc [name] '<json>'")
    print(inst.post(args[0], 60))


def cmd_builtin(inst, args):
    require_running(inst)
    if not args:
        die("usage: builtin [name] '<Builtin(...)>'")
    for command in args:
        inst.builtin(command)
    print("ok")


def cmd_key(inst, args):
    require_running(inst)
    if not args:
        die("usage: key [name] <%s|any action name>..." % "|".join(KEYS))
    for i, key in enumerate(args):
        if i:
            time.sleep(float(os.environ.get("KODI_KEY_DELAY", "0.4")))
        if key in KEYS:
            inst.rpc(KEYS[key])
        else:
            inst.rpc("Input.ExecuteAction", {"action": key})
    print("ok")


def cmd_reload(inst, args):
    require_running(inst)
    inst.builtin("ReloadSkin()")
    time.sleep(1)
    wait_for("skin reload", lambda: inst.rpc("JSONRPC.Ping") == "pong", 30)
    print("reloaded")


def cmd_info(inst, args):
    require_running(inst)
    if not args:
        die("usage: info [name] '<InfoLabel or condition>'...")
    labels, booleans = inst.labels(*args), inst.booleans(*args)
    for expression in args:
        print("%s\tlabel=%s\tbool=%s" % (expression, json.dumps(labels.get(expression, ""), ensure_ascii=False),
                                         json.dumps(booleans.get(expression))))


def cmd_log(inst, args):
    if not os.path.exists(inst.logfile):
        die("no log at " + inst.logfile)
    with open(inst.logfile, errors="replace") as handle:
        lines = handle.read().splitlines()
    print(inst.logfile)
    if "-e" not in args:
        print("\n".join(lines[-40:]))
        return
    everything = "--all" in args
    seen = {}
    for index, line in enumerate(lines):
        match = re.match(r"\S+ \S+ T:\d+\s+(\w+) <[^>]*>: (.*)", line)
        if not match:
            continue
        level, message = match[1], match[2]
        bad = level in ("error", "warning", "fatal")
        if not (bad or SKIN_PATTERNS.search(message)) or (not everything and NOISE.search(message)):
            continue
        extra = []
        for following in lines[index + 1:index + 60]:  # multi-line messages (tracebacks, XML errors)
            if re.match(r"\d{4}-\d\d-\d\d ", following):
                break
            extra.append("    " + following)
        key = "\n".join(["%s: %s" % (level, message)] + extra)
        seen[key] = seen.get(key, 0) + 1
    for key, count in seen.items():
        print("[x%d] %s" % (count, key) if count > 1 else key)
    print("-- %d distinct problem line(s)" % len(seen))


COMMANDS = {"start": cmd_start, "stop": cmd_stop, "clean": cmd_clean, "status": cmd_status, "shot": cmd_shot,
            "rpc": cmd_rpc, "builtin": cmd_builtin, "key": cmd_key, "reload": cmd_reload, "info": cmd_info,
            "log": cmd_log}


def main():
    argv = sys.argv[1:]
    if not argv or argv[0] not in COMMANDS:
        die("usage: kodi-test.sh {%s} [name] [args]" % "|".join(COMMANDS))
    command, args = argv[0], argv[1:]
    # The name is optional: take the first argument as a name if it can be one.
    if command in ("start", "stop", "clean", "status", "reload"):
        name = args.pop(0) if args else "default"
    elif command in ("shot", "rpc"):
        name = args.pop(0) if len(args) > 1 else "default"
    elif command == "log":
        name = args.pop(0) if args and not args[0].startswith("-") else "default"
    else:  # builtin, key, info: variadic, so only an existing instance counts as a name
        name = "default"
        if args and re.fullmatch(r"[A-Za-z0-9_-]+", args[0]) and os.path.isdir(os.path.join(BASE, "home-" + args[0])):
            name = args.pop(0)
    try:
        COMMANDS[command](Instance(name), args)
    except (OSError, RuntimeError) as error:
        die(str(error))


if __name__ == "__main__":
    main()
