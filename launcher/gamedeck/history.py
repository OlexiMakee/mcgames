"""Finished sessions and the player's answers about them."""

from .paths import DATA
from .store import append_jsonl, read_jsonl

SESSIONS = DATA / "sessions.jsonl"
FEEDBACK = DATA / "feedback.jsonl"


def sessions():
    return read_jsonl(SESSIONS)


def by_game():
    """{key: [sessions, oldest first]}, each with the player's answer attached."""
    said = {f["session"]: f for f in read_jsonl(FEEDBACK)}
    out = {}
    for s in sessions():
        if s["id"] in said:
            s["feedback"] = said[s["id"]]
        out.setdefault(s["key"], []).append(s)
    return out


def add_feedback(row):
    append_jsonl(FEEDBACK, row)


def fps_table(rows):
    """Latest result for each group of settings, newest first."""
    out = {}
    for s in reversed(rows):
        for g in s["summary"].get("by_settings", []):
            row = {
                "translator": s["settings"].get("graphicsBackend"),
                **g,
                "level": g["level"] or s["settings"].get("level"),
                "start": s["start"],
            }
            out.setdefault(tuple(row[k] for k in ("translator", "resolution", "level", "fps_cap")), row)
    return list(out.values())[:8]
