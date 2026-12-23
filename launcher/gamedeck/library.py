"""One game table from both stores. Key = 'steam:<appid>' or 'epic:<app name>'."""
import json
import time

from . import compat, epic, languages, steam
from .bottle import bottle_path
from .paths import CACHE, DATA, MAC_STEAM, STEAM_IN_BOTTLE
from .store import event, read_json, write_json

GAMES = DATA / "games.json"


def load():
    return read_json(GAMES, {"at": 0, "games": {}})


def scan():
    """Ownership and names. Network only for Steam ids never seen before."""
    bottle = bottle_path()
    names = read_json(CACHE / "steam_store.json", {})
    ids, played = steam.owned_ids(bottle)
    # Records made before 0.2.6 have no picture.
    new = [i for i in ids if str(i) not in names or names[str(i)] and "art" not in names[str(i)]]
    if new:
        got = steam.store_items(new)
        names.update({str(i): got.get(i) or names.get(str(i)) and {**names[str(i)], "art": ""} for i in new})
        write_json(CACHE / "steam_store.json", names)
    fav = steam.favorites(bottle)
    games = {}
    for i in ids:
        x = names.get(str(i))
        if x:
            games["steam:%d" % i] = {"store": "steam", "appid": i, "name": compat.clean_title(x["name"]),
                                     "mac": x["mac"], "art": x.get("art", ""), "minutes": played.get(i, (0, 0))[0],
                                     "played_at": played.get(i, (0, 0))[1], "favorite": i in fav}
    known = read_json(languages.CACHE_FILE, {})
    fresh = [g["appid"] for k, g in games.items() if k not in known]
    if fresh:
        write_json(languages.CACHE_FILE, {**known, **{"steam:%d" % i: v for i, v in steam.store_languages(fresh).items()}})
    lib = epic.cached_library()
    if epic.signed_in():
        for app, g in epic.online_library().items():
            lib[app] = {**lib.get(app, {}), **g, "minutes": lib.get(app, {}).get("minutes", 0)}
    for app, g in lib.items():
        games["epic:" + app] = {"store": "epic", "app": app, "name": compat.clean_title(g["name"]),
                                "mac": g["mac"], "minutes": g["minutes"], "favorite": False,
                                "art": g.get("art", "")}
    old = load()["games"]
    write_json(GAMES, {"at": int(time.time()), "games": games})
    added = sorted(set(games) - set(old))
    if old and added:
        event("games_added", keys=added)
    return games


def installed():
    """Live state, read on every request: manifests are tiny local files."""
    out = {}
    for where, base in (("mac", MAC_STEAM), ("windows", bottle_path() / STEAM_IN_BOTTLE)):
        for appid, f in steam.installed(base / "steamapps").items():
            key = "steam:%d" % appid
            # A finished install beats a half-downloaded copy on the other side.
            if key not in out or (f["ready"] and not out[key]["ready"]):
                out[key] = {**f, "where": where}
    for app, f in epic.installed().items():
        out["epic:" + app] = {**f, "where": "mac" if f["platform"] == "Mac" else "windows"}
    return out


def refresh():
    games = scan()
    errors = compat.refresh(games)
    write_json(CACHE / "refresh.json", {"at": int(time.time()), "errors": errors})
    event("refresh", games=len(games), errors=errors)
    return errors


if __name__ == "__main__":
    print(json.dumps(refresh()))
