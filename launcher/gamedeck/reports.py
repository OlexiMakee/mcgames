"""Bugs and wishes that the person sends from the window, each with the exact element it is about.

They stay in data/reports.jsonl on this Mac and go nowhere by themselves. A second line with the same id and `done`
closes a report. `python -m gamedeck reports` prints the open ones for whoever fixes them."""

import time
import uuid

from . import __version__
from .paths import DATA
from .store import append_jsonl, read_jsonl

FILE = DATA / "reports.jsonl"
KINDS = ("bug", "feature")
# What the window may tell about the element: a fixed list, so nothing else gets into the file.
FIELDS = ("code", "path", "element", "words", "heading", "page", "tab", "game", "window", "theme", "lang")


def add(kind, text, target):
    """-> {id} of the new report"""
    text = str(text).strip()[:4000]
    if kind not in KINDS or not text or not isinstance(target, dict):
        raise ValueError("bad_settings")
    where = {k: clip(target[k]) for k in FIELDS if target.get(k)}
    report = {"id": uuid.uuid4().hex[:8], "at": int(time.time()), "kind": kind, "text": text}
    append_jsonl(FILE, {**report, "version": __version__, "where": where})
    return {"id": report["id"]}


def clip(value):
    return [str(x)[:300] for x in value[:8]] if isinstance(value, list) else str(value)[:600]


def opened():
    rows = read_jsonl(FILE)
    done = {r["id"] for r in rows if "done" in r}
    return [r for r in rows if "done" not in r and r["id"] not in done]


def close(report, note=""):
    if report not in {r["id"] for r in opened()}:
        raise KeyError(report)
    append_jsonl(FILE, {"id": report, "at": int(time.time()), "done": note})
