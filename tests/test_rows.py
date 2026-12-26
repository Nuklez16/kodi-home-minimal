from resources.lib import rows


class Home:
    """The Home window, its three lists and a clock."""

    def __init__(self, shown=""):
        self.properties = {rows.SHOWN: shown}
        self.updating = set()
        self.ready = True
        self.now = 100.0
        self.started = []

    def getProperty(self, key):
        return self.properties.get(key, "")

    def setProperty(self, key, value):
        self.properties[key] = value
        self.started.append((key, value))

    def clearProperty(self, key):
        self.properties.pop(key, None)

    def condition(self, text):
        if text == rows.READY:
            return self.ready
        return any(text == "Container(%d).IsUpdating" % row for row in self.updating)


def loader(home):
    return rows.Rows(home, home.condition, lambda: home.now)


def test_rows_start_one_at_a_time():
    home = Home()
    subject = loader(home)
    assert subject.step() is False
    subject.reload("7")
    assert subject.step() is True
    assert home.started == [("hm.reload.501", "7")]
    home.updating = {501}
    for _ in range(5):  # a slow request
        home.now += 1
        assert subject.step() is True
    assert len(home.started) == 1
    home.updating = set()
    home.now += rows.SECONDS / 2  # its interpreter may still be on the way out
    subject.step()
    assert len(home.started) == 1
    home.now += rows.SECONDS
    subject.step()
    assert [key for key, _ in home.started] == ["hm.reload.501", "hm.reload.502"]
    home.now += rows.SECONDS
    subject.step()
    assert len(home.started) == 3
    home.now += rows.SECONDS
    assert subject.step() is False


def test_row_on_screen_goes_first():
    home = Home(shown="503")
    subject = loader(home)
    subject.reload("7")
    for _ in range(3):
        subject.step()
        home.now += rows.SECONDS
    assert [key for key, _ in home.started] == ["hm.reload.503", "hm.reload.501", "hm.reload.502"]


def test_waits_for_the_home_screen():
    home = Home()
    home.ready = False
    subject = loader(home)
    subject.reload("7")
    assert subject.step() is False
    subject.reload("8")  # changed again while away
    home.ready = True
    subject.step()
    assert home.started == [("hm.reload.501", "8")]


def test_new_reload_starts_over_without_overlap():
    home = Home()
    subject = loader(home)
    subject.reload("7")
    subject.step()
    home.updating = {501}
    subject.reload("8")
    home.now += 1
    subject.step()
    assert len(home.started) == 1
    home.updating = set()
    for _ in range(3):
        home.now += rows.SECONDS
        subject.step()
    assert home.started[1:] == [("hm.reload.501", "8"), ("hm.reload.502", "8"), ("hm.reload.503", "8")]


def test_clear():
    home = Home()
    subject = loader(home)
    subject.reload("7")
    subject.step()
    subject.clear()
    assert home.properties == {rows.SHOWN: ""}
    home.now += rows.SECONDS
    assert subject.step() is False
