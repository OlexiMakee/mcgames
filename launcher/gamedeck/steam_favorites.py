"""Steam's own Favourites: the collection `favorite` in the file that each Steam on this Mac keeps for its account and
syncs through its cloud. Steam reads the file when it starts and writes it when it closes, so it may be changed only
while that Steam is closed. A key named in the file of changes is uploaded at the next start."""

import json
import time

from . import files
from .paths import MAC_STEAM, STEAM_IN_BOTTLE

KEY = "user-collections.favorite"
FOLDER = "config/cloudstorage"
STORE = "cloud-storage-namespace-1.json"
CHANGED = "cloud-storage-namespace-1.modified.json"


def accounts(root):
    """Every account that has signed in to this Steam: its folder with the collections."""
    return [
        p / FOLDER
        for p in sorted((root / "userdata").glob("*"))
        if p.name.isdigit() and p.name != "0" and (p / FOLDER / STORE).exists()
    ]


def entry(folder):
    """The stored collection, or None without favourites."""
    found = dict(json.loads((folder / STORE).read_text("utf-8"))).get(KEY)
    return found if found and found.get("value") and not found.get("is_deleted") else None


def read(bottle):
    """App ids. Both Steams keep a copy of the same account's list; the one changed last is right."""
    newest = {}
    for root in (MAC_STEAM, bottle / STEAM_IN_BOTTLE):
        for folder in accounts(root):
            e, name = entry(folder), folder.parent.parent.name
            if e:
                at = (int(e.get("version") or 0), e.get("timestamp", 0))
                newest[name] = max(newest.get(name, (at, e["value"])), (at, e["value"]))
    return {i for _, value in newest.values() for i in json.loads(value).get("added", [])}


def changed(stored, marks, now):
    """The new text of the store, or None if nothing changes. `marks`: {app id: wanted}. Every other entry stays."""
    pairs = json.loads(stored)
    e = next((e for k, e in pairs if k == KEY), None)
    if e is None:
        e = {"key": KEY, "version": max((x.get("version", "0") for _, x in pairs), key=int, default="0")}
        pairs.append([KEY, e])
    have = json.loads(e["value"]) if e.get("value") else {"id": "favorite", "name": "Favorites"}
    added, removed = have.get("added", []), have.get("removed", [])
    on, off = [i for i, want in marks.items() if want], [i for i, want in marks.items() if not want]
    new = [i for i in added if i not in off] + [i for i in on if i not in added]
    if new == added:
        return None
    have["added"], have["removed"] = new, [i for i in removed if i not in on]
    e.pop("is_deleted", None)
    e.update(timestamp=int(now), value=json.dumps(have, ensure_ascii=False, separators=(",", ":")))
    return json.dumps(pairs, ensure_ascii=False, separators=(",", ":"))


def write(root, marks, now=None):
    """Only while this Steam is closed. -> True if there was an account to write to"""
    folders = accounts(root)
    for folder in folders:
        store, note = folder / STORE, folder / CHANGED
        text = changed(store.read_text("utf-8"), marks, now or time.time())
        if text is None:
            continue
        waiting = json.loads(note.read_text("utf-8")) if note.exists() else []
        files.backup(store)
        files.replace(store, text.encode())
        files.replace(note, json.dumps(sorted({*waiting, KEY}), separators=(",", ":")).encode())
    return bool(folders)
