"""What a finished session teaches: advice from the numbers and from the player's answer."""

import threading
import time

from . import advisor, history, library, rules
from .paths import DATA
from .store import config, event, read_json, write_json

SUGGESTIONS = DATA / "suggestions.json"
PROBLEMS = {"low_fps", "stutter", "glitches", "crash", "no_start", "controller", "sound"}
ASK_SECONDS = 120


class Learning:
    def __init__(self, profiles):
        self.profiles, self.lock = profiles, threading.RLock()
        self.ask = None  # The question about the last session: {session, key, early}

    def of(self, key):
        return [s for s in read_json(SUGGESTIONS, []) if s["key"] == key][-10:]

    def session_ended(self, s):
        self.profiles.check_graphics(s["key"])
        past = [x for x in history.sessions() if x["key"] == s["key"] and x["id"] != s["id"]]
        b = s["settings"].get("graphicsBackend")
        other = [x for x in past if x["settings"].get("graphicsBackend") != b]
        tried = {
            x["settings"].get("graphicsBackend")
            for x in other
            if x["exit"] == "early"
            or "crash" in x["log"]
            or (
                x["summary"]["fps_avg"]
                and s["summary"]["fps_avg"]
                and x["summary"]["fps_avg"] < s["summary"]["fps_avg"]
            )
        }
        base = next((x["summary"] for x in reversed(other) if x["summary"]["fps_samples"] >= advisor.MIN_SAMPLES), None)
        found = advisor.advise(s, s["settings"], self.profiles.hw, base, tried, s["settings"].get("level"))
        self.suggest(s, found)
        if config()["ask_feedback"] and (s["seconds"] >= ASK_SECONDS or s["exit"] == "early"):
            self.ask = {"session": s["id"], "key": s["key"], "early": s["exit"] == "early"}

    def give_feedback(self, session, rating, problems=()):
        """rating good|ok|bad, or None when the player skipped the question."""
        self.ask = None
        if rating is None:
            return
        s = next(x for x in history.sessions() if x["id"] == session)
        if rating not in rules.FEEDBACK or not set(problems) <= PROBLEMS:
            raise ValueError("bad_settings")
        history.add_feedback(
            {
                "session": session,
                "key": s["key"],
                "rating": rating,
                "problems": sorted(problems),
                "at": int(time.time()),
            }
        )
        tried = {
            x["settings"].get("graphicsBackend")
            for x in history.by_game()[s["key"]]
            if x.get("feedback", {}).get("rating") == "bad"
        }
        found = advisor.from_feedback(
            rating, problems, s, s["settings"], self.profiles.hw, tried, s["settings"].get("level")
        )
        if found or rating == "good":
            self.suggest(s, found, "f")

    def suggest(self, s, found, mark=""):
        inst = library.installed()
        if self.profiles.profile(s["key"], library.load()["games"][s["key"]], inst).get("locked"):
            found = [a for a in found if not {"graphicsBackend", "rollback"} & set(a["change"] or {})]
        with self.lock:
            all_ = read_json(SUGGESTIONS, [])
            muted = {(x["code"], str(x["change"])) for x in all_ if x["key"] == s["key"] and x["status"] == "dismissed"}
            for x in all_:
                if x["key"] == s["key"] and x["status"] == "open":
                    x["status"] = "outdated"
            for i, a in enumerate(found):
                if (a["code"], str(a["change"])) not in muted:
                    all_.append({"id": "%s-%s%d" % (s["id"], mark, i), "key": s["key"], "status": "open", **a})
            write_json(SUGGESTIONS, all_)

    def decide(self, sid, accept):
        with self.lock:
            all_ = read_json(SUGGESTIONS, [])
            s = next(x for x in all_ if x["id"] == sid and x["status"] == "open")
            s["status"] = "applied" if accept else "dismissed"
            if accept and s["change"]:
                if s["change"].get("rollback"):
                    self.profiles.set_backend(s["key"], self.previous(s["key"]))
                elif "level" in s["change"]:
                    self.profiles.set_level(s["key"], s["change"]["level"])
                else:
                    self.profiles.set_backend(s["key"], s["change"].get("graphicsBackend"))
            write_json(SUGGESTIONS, all_)
        event("suggestion", id=sid, accept=accept)

    def previous(self, key):
        now = self.profiles.settings_for(key).get("graphicsBackend")
        for s in reversed(history.sessions()):
            if s["key"] == key and s["settings"].get("graphicsBackend") != now:
                return s["settings"].get("graphicsBackend")
        return None
