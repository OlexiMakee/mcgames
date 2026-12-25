"""Games that are being removed. McGames removes those of Epic and GOG itself. Steam asks the person once more, and its
log says nothing about a refusal, so its question is followed as a window: it opens, it closes, and the game is gone or
still there."""

import time

from . import windows

STEAM = {
    "windows": r"\\Steam\\(?!steamapps\\)",
    "mac": r"/Steam\.AppBundle/|/Steam Helper",
}
NO_QUESTION = 90  # The Mac's Steam may have to start first
AFTER_ANSWER = 10  # Steam deletes within seconds of a yes
FORGOTTEN = 3600


def questions(side, rows, max_age=0):
    return windows.questions(rows, STEAM[side], max_age)


class Removals:
    def __init__(self):
        self.now = {}  # key: None while McGames works, or {side, before, at, asked, closed} while Steam does

    def begin(self, key):
        self.now[key] = None

    def end(self, key):
        self.now.pop(key, None)

    def ask(self, key, side, before, now=None):
        """Steam was told. `before`: its small windows at that moment, which are not the question."""
        self.now[key] = {"side": side, "before": before, "at": now or time.time(), "asked": False, "closed": None}

    def state(self, rows, installed, now=None):
        """{key: "works" or "asks"}. Asked for every two seconds."""
        now, out = now or time.time(), {}
        for key, s in list(self.now.items()):
            if s is None:
                out[key] = "works"
                continue
            if key not in installed or self.over(s, rows, now):
                self.end(key)
                continue
            out[key] = "asks" if s["asked"] and not s["closed"] else "works"
        return out

    @staticmethod
    def over(s, rows, now):
        """The person said no, or no question ever came."""
        if questions(s["side"], rows, 1) - s["before"]:
            s["asked"], s["closed"] = True, None
        elif s["asked"] and not s["closed"]:
            s["closed"] = now
        if s["closed"]:
            return now - s["closed"] > AFTER_ANSWER
        return now - s["at"] > (FORGOTTEN if s["asked"] else NO_QUESTION)
