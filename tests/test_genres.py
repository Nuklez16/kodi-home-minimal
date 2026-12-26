"""Pictures of the genre cards."""
from resources.lib import genres


def fanart(name):
    return {"fanart": "image://%s/" % name, "poster": "image://%s-poster/" % name}


def test_newest_title_with_fanart():
    art = {1: {"poster": "image://p/"}, 2: fanart("two"), 3: fanart("three")}
    chosen = genres.choose([(1, ["Drama"]), (2, ["Drama"]), (3, ["Drama"])], art.get)
    assert chosen == {"Drama": "image://two/" + genres.FANART_SIZE}


def test_no_title_twice_when_there_is_another():
    art = {1: fanart("one"), 2: fanart("two")}
    chosen = genres.choose([(1, ["Crime", "Drama"]), (2, ["Drama"])], art.get)
    assert chosen["Crime"].startswith("image://one/")
    assert chosen["Drama"].startswith("image://two/")
    # one title only: better the same picture twice than none
    chosen = genres.choose([(1, ["Crime", "Drama"])], art.get)
    assert chosen["Crime"] == chosen["Drama"]


def test_poster_and_nothing():
    art = {1: {"poster": "image://p/"}, 2: {}}
    chosen = genres.choose([(1, ["War"]), (2, ["Western"])], art.get)
    assert chosen == {"War": "image://p/" + genres.POSTER_SIZE}


def test_art_is_asked_once_per_title_and_not_for_all():
    asked = []

    def art_of(title_id):
        asked.append(title_id)
        return {}

    genres.choose([(i, ["A", "B"]) for i in range(500)], art_of)
    assert sorted(asked) == list(range(genres.TRIES))


def test_publish_clears_what_is_left_over():
    class Library(object):
        names = ["Drama", "War"]

        def titles_with_genres(self, kind):
            return [(i, [name]) for i, name in enumerate(self.names)] if kind == "movie" else []

        def genres(self, kind):
            return [{"label": name, "genreid": 7 + i} for i, name in enumerate(self.names)]

        def art(self, kind, title_id):
            return fanart("art%d" % title_id)

    class Window(dict):
        def getProperty(self, key):
            return self.get(key, "")

        def setProperty(self, key, value):
            self[key] = value

    library, window = Library(), Window()
    assert genres.publish(window, library) == 2
    assert window["hm.genre.1.path"] == "videodb://movies/genres/8/"
    library.names = ["Drama"]
    assert genres.publish(window, library) == 1
    assert window["hm.genre.1.path"] == window["hm.genre.1.art"] == ""
