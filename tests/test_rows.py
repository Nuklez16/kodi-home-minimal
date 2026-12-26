from resources.lib import rows


class Home:
    """The Home window, its lists and a clock."""

    def __init__(self, shown=""):
        self.properties = {rows.SHOWN: shown} if shown else {}
        self.updating = set()
        self.ready = True
        self.now = 100.0
        self.started = []
        self.inside = {}

    def getProperty(self, key):
        return self.properties.get(key, "")

    def setProperty(self, key, value):
        self.properties[key] = value
        if key.startswith("hm.path."):
            self.started.append(int(key[-3:]))

    def clearProperty(self, key):
        self.properties.pop(key, None)

    def condition(self, text):
        if text == rows.READY:
            return self.ready
        return any(text == "Container(%d).IsUpdating" % row for row in self.updating)

    def rows(self, *names):
        """What is in a row is its name, or what self.inside says."""
        return [rows.Row(name, name.title(), "plugin://x/?action=" + name, lambda name=name: self.inside.get(name, name))
                for name in names]


def loader(home):
    return rows.Rows(home, home.condition, lambda: home.now)


def run(home, subject, steps=60):
    """Lets time go by until everything is loaded. Returns the lists that were started."""
    before = len(home.started)
    for _ in range(steps):
        subject.step()
        home.now += 0.1
    return home.started[before:]


def test_rows_start_one_at_a_time():
    home = Home()
    subject = loader(home)
    assert subject.step() is False
    subject.reload("7", home.rows("a", "b", "c"))
    assert subject.step() is True
    assert home.started == [501]
    assert home.properties["hm.path.501"] == "plugin://x/?action=a&reload=7"
    assert home.properties["hm.title.502"] == "B"
    home.updating = {501}
    for _ in range(5):  # a slow request
        home.now += 1
        assert subject.step() is True
    assert home.started == [501]
    home.updating = set()
    home.now += rows.SECONDS / 2  # its interpreter may still be on the way out
    subject.step()
    assert home.started == [501]
    home.now += rows.SECONDS
    subject.step()
    assert home.started == [501, 502]
    assert run(home, subject) == [503]
    assert subject.step() is False


def test_row_on_screen_goes_first_then_its_neighbours():
    home = Home(shown="503")
    subject = loader(home)
    subject.reload("7", home.rows(*"abcdef"))
    assert run(home, subject) == [503, 504, 502, 505, 506, 501]


def test_empty_and_unchanged_rows_need_no_request():
    home = Home()
    home.inside["b"] = ""
    subject = loader(home)
    subject.reload("7", home.rows("a", "b", "c"))
    assert run(home, subject) == [501, 503]
    subject.reload("8", home.rows("a", "b", "c"))
    assert run(home, subject) == []
    home.inside.update(a="", b="something", c="other")
    subject.reload("9", home.rows("a", "b", "c"))
    assert run(home, subject) == [502, 503]
    assert "hm.path.501" not in home.properties


def test_nothing_anywhere():
    home = Home()
    home.inside.update(a="", b="")
    subject = loader(home)
    subject.reload("7", home.rows("a", "b"))
    assert run(home, subject) == []
    assert home.properties[rows.EMPTY] == "1"
    home.inside["b"] = "x"
    subject.look_again("b")
    assert run(home, subject) == [502]
    assert rows.EMPTY not in home.properties
    subject.reload("8", [])
    assert home.properties[rows.EMPTY] == "1"
    assert "hm.path.502" not in home.properties and "hm.title.502" not in home.properties


def test_waits_for_the_home_screen():
    home = Home()
    home.ready = False
    subject = loader(home)
    subject.reload("7", home.rows("a"))
    assert subject.step() is False
    subject.reload("8", home.rows("a"))  # changed again while away
    home.ready = True
    subject.step()
    assert home.properties["hm.path.501"].endswith("reload=8")
    assert home.started == [501]


def test_new_reload_starts_over_without_overlap():
    home = Home()
    subject = loader(home)
    subject.reload("7", home.rows("a", "b"))
    subject.step()
    home.updating = {501}
    home.inside.update(a="new", b="new")
    subject.reload("8", home.rows("a", "b"))
    home.now += 1
    subject.step()
    assert home.started == [501]
    home.updating = set()
    assert run(home, subject) == [501, 502]


def test_rest_keeps_only_the_row_on_screen():
    home = Home(shown="502")
    subject = loader(home)
    subject.reload("7", home.rows("a", "b", "c"))
    run(home, subject)
    home.ready = False
    subject.rest()
    assert [key for key in home.properties if key.startswith("hm.path.")] == ["hm.path.502"]
    assert run(home, subject) == []
    # back on the home screen: Kodi itself loads the row on screen again, the others wait for it
    home.ready, home.updating = True, {502}
    assert run(home, subject) == []
    home.updating = set()
    assert run(home, subject) == [503, 501]


def test_rows_that_change_places():
    home = Home()
    subject = loader(home)
    subject.reload("7", home.rows("a", "b", "c"))
    run(home, subject)
    home.properties[rows.SHOWN] = "503"
    subject.reload("8", home.rows("c", "b"))
    assert home.properties[rows.SHOWN] == "501"  # still the row that was on screen
    assert "hm.path.501" not in home.properties and "hm.path.503" not in home.properties
    assert home.properties["hm.path.502"].endswith("reload=7")
    assert home.properties[rows.WAIT] == "1"
    assert run(home, subject) == [501]
    assert rows.WAIT not in home.properties
    subject.reload("9", home.rows("b"))  # without the one on screen
    assert rows.SHOWN not in home.properties
    assert run(home, subject) == [501]


def test_the_first_row_is_waited_for():
    home = Home()
    home.inside["a"] = ""
    subject = loader(home)
    subject.reload("7", home.rows("a", "b"))
    assert home.properties[rows.WAIT] == "1"
    subject.step()  # empty
    subject.step()
    assert home.started == [502] and home.properties[rows.WAIT] == "1"
    run(home, subject)
    assert rows.WAIT not in home.properties


def test_clear():
    home = Home(shown="501")
    subject = loader(home)
    subject.reload("7", home.rows("a", "b"))
    subject.step()
    subject.clear()
    assert home.properties == {rows.SHOWN: "501"}
    assert run(home, subject) == []
