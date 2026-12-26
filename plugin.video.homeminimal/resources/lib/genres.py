"""A picture for every genre card, from one of the films or shows in it."""

SLOTS = 100  # the skin reads hm.genre.0 to hm.genre.99, see HM_GenreArtVar
TRIES = 6  # titles to look at per genre before a poster or a repeated title will do

# Kodi scales the picture once and keeps the small copy: a full fanart per card would need 8 MB each.
FANART_SIZE = "transform?width=960&height=540"
POSTER_SIZE = "transform?width=800&height=1200"


def scaled(url, size):
    """The picture in the given size. Kodi's library gives pictures as image://<address>/."""
    return url + size if url.startswith("image://") and url.endswith("/") else url


def picture(art):
    """(rank, url) of the best picture of a title: 0 fanart, 1 poster, 2 none."""
    if art.get("fanart"):
        return 0, scaled(art["fanart"], FANART_SIZE)
    if art.get("poster"):
        return 1, scaled(art["poster"], POSTER_SIZE)
    return 2, ""


def choose(titles, art_of):
    """{genre: picture url}.

    titles   [(id, [genre, ...]), ...], the most recently added first
    art_of   art_of(id) returns the art of a title; asked once per title

    Every genre gets its newest title with fanart that no other genre shows. Genres
    with few titles choose first, they have the least to choose from. The same library
    always gives the same pictures.
    """
    members = {}
    for title_id, names in titles:
        for name in names:
            members.setdefault(name, []).append(title_id)
    pictures, used, result = {}, set(), {}
    for name in sorted(members, key=lambda key: (len(members[key]), key)):
        best = None
        for place, title_id in enumerate(members[name][:TRIES]):
            if title_id not in pictures:
                pictures[title_id] = picture(art_of(title_id))
            rank, url = pictures[title_id]
            if url and (best is None or (rank, title_id in used, place) < best[0]):
                best = ((rank, title_id in used, place), title_id, url)
                if best[0][:2] == (0, False):
                    break
        if best:
            used.add(best[1])
            result[name] = best[2]
    return result


def cards(library):
    """[(path of the genre's folder, picture url), ...] for films and shows."""
    result = []
    for kind, folder in (("movie", "movies"), ("tvshow", "tvshows")):
        chosen = choose(library.titles_with_genres(kind), lambda title_id: library.art(kind, title_id))
        for genre in library.genres(kind):
            url = chosen.get(genre.get("label"))
            if url:
                result.append(("videodb://%s/genres/%d/" % (folder, genre["genreid"]), url))
    return result[:SLOTS]


def publish(window, library):
    """Set hm.genre.<n>.path and hm.genre.<n>.art on the Home window."""
    found = cards(library)
    for slot in range(SLOTS):
        path, url = found[slot] if slot < len(found) else ("", "")
        for name, value in (("path", path), ("art", url)):
            key = "hm.genre.%d.%s" % (slot, name)
            if window.getProperty(key) != value:
                window.setProperty(key, value)
    return len(found)
