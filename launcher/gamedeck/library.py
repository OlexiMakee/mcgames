"""One game table from all stores. Key = 'steam:<appid>', 'epic:<app name>' or 'gog:<id>'."""

import json
import time

from . import compat, epic, gog, languages, shop, steam, steam_favorites
from .engine import folder
from .paths import CACHE, DATA, MAC_STEAM, STEAM_IN_BOTTLE
from .store import event, read_json, write_json

GAMES = DATA / "games.json"
WAITING = DATA / "favorites_waiting.json"  # {key: wanted}: marks that their store has not taken yet, see favorites.py


def load():
    return read_json(GAMES, {"at": 0, "games": {}})


def scan():
    """Ownership and names. Network only for Steam ids never seen before."""
    bottle = folder()
    names = read_json(CACHE / "steam_store.json", {})
    ids, played = steam.owned_ids(bottle)
    # Records made before 0.2.6 have no picture.
    new = [i for i in ids if str(i) not in names or names[str(i)] and "art" not in names[str(i)]]
    if new:
        got = steam.store_items(new)
        names.update({str(i): got.get(i) or names.get(str(i)) and {**names[str(i)], "art": ""} for i in new})
        write_json(CACHE / "steam_store.json", names)
    fav = steam_favorites.read(bottle)
    games = {}
    for i in ids:
        x = names.get(str(i))
        if x:
            games["steam:%d" % i] = {
                "store": "steam",
                "appid": i,
                "name": compat.clean_title(x["name"]),
                "mac": x["mac"],
                "art": x.get("art", ""),
                "minutes": played.get(i, (0, 0))[0],
                "played_at": played.get(i, (0, 0))[1],
                "favorite": i in fav,
            }
    known = read_json(languages.CACHE_FILE, {})
    fresh = [g["appid"] for k, g in games.items() if k not in known]
    if fresh:
        write_json(
            languages.CACHE_FILE, {**known, **{"steam:%d" % i: v for i, v in steam.store_languages(fresh).items()}}
        )
    lib = epic.cached_library()
    if epic.signed_in():
        # Epic's own cache also names phone games and tools; the hours are all that only it knows.
        lib = {
            app: {**lib.get(app, {}), **g, "minutes": lib.get(app, {}).get("minutes", 0)}
            for app, g in epic.online_library().items()
        }
    for app, g in lib.items():
        games["epic:" + app] = {
            "store": "epic",
            "app": app,
            "name": compat.clean_title(g["name"]),
            "mac": g["mac"],
            "minutes": g["minutes"],
            "art": g.get("art", ""),
            "launchers": g.get("launchers", []),
            "namespace": g.get("namespace"),
        }
    old = load()["games"]
    owned = gog.library()
    if owned is None:
        games.update({k: g for k, g in old.items() if g["store"] == "gog"})
    for i, g in (owned or {}).items():
        games["gog:" + i] = {
            "store": "gog",
            "app": i,
            "name": compat.clean_title(g["name"]),
            "mac": g["mac"],
            "minutes": 0,
            "art": g["art"],
            "page": g.get("page"),
        }
    # A copy from GOG's own installer works without an account.
    for i, f in gog.installed(bottle).items():
        games.setdefault(
            "gog:" + i,
            {
                "store": "gog",
                "app": i,
                "name": compat.clean_title(f["name"] or i),
                "mac": f["where"] == "mac",
                "minutes": 0,
                "art": "",
            },
        )
    marked = epic.favorites()
    if marked is not None:
        marked = {app for app, g in lib.items() if g["item"] in marked}
    for store, apps in (("epic", marked), ("gog", gog.favorites())):
        for k, g in games.items():
            if g["store"] == store:
                g["favorite"] = old.get(k, {}).get("favorite", False) if apps is None else g["app"] in apps
    for k, on in read_json(WAITING, {}).items():
        if k in games:
            games[k]["favorite"] = on
    write_json(GAMES, {"at": int(time.time()), "games": games})
    added = sorted(set(games) - set(old))
    if old and added:
        event("games_added", keys=added)
    return games


def mark(keys, on):
    lib = load()
    for k in keys:
        lib["games"][k]["favorite"] = on
    write_json(GAMES, lib)


def installed():
    """Live state, read on every request: manifests are tiny local files."""
    out = {}
    for where, base in (("mac", MAC_STEAM), ("windows", folder() / STEAM_IN_BOTTLE)):
        for appid, f in steam.installed(base / "steamapps").items():
            key = "steam:%d" % appid
            # A finished install beats a half-downloaded copy on the other side.
            if key not in out or (f["ready"] and not out[key]["ready"]):
                out[key] = {**f, "where": where}
    mac = epic.of_mac_client()
    owned = load()["games"] if mac else {}
    for app, f in {
        **{k: x for k, x in epic.of_client(folder()).items() if x["ready"]},
        **{k: x for k, x in mac.items() if "epic:" + k in owned},
        **epic.installed(),
    }.items():
        out["epic:" + app] = {**f, "where": "mac" if f["platform"] == "Mac" else "windows"}
    for i, f in gog.installed(folder()).items():
        out["gog:" + i] = f
    return out


def refresh():
    games = scan()
    errors = compat.refresh(games)
    if any(g["store"] == "epic" for g in games.values()):
        try:
            shop.refresh_epic()
        except (OSError, ValueError) as e:
            errors["epic_pages"] = type(e).__name__  # The list from last time stays.
    write_json(CACHE / "refresh.json", {"at": int(time.time()), "errors": errors})
    event("refresh", games=len(games), errors=errors)
    return errors


if __name__ == "__main__":
    print(json.dumps(refresh()))
