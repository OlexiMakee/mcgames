"""The Mac from a PlayStation controller. native/app/Remote.swift does the work, because macOS lets only the app itself
move the pointer; here is what it has to know: when a game has the controller."""

import re
import subprocess

from .clients import CLIENTS

PARTS = re.compile("|".join(parts for side, _, _, parts in CLIENTS.values() if side == "windows"), re.I)
WINDOWS = re.compile(r"[a-z]:\\(?!windows\\)", re.I)
STATES = ("off", "works", "game", "denied", "none")


def strangers(rows):
    """Windows programs that are no store's: most likely a game, also one that is not in the library."""
    return sorted(pid for pid, _, _, path in rows if WINDOWS.match(path) and not PARTS.search(path))


class Remote:
    def __init__(self):
        self.status = "off"

    def tell(self, status):
        if status not in STATES:
            raise ValueError("bad_settings")
        self.status = status

    def open_settings(self):
        """Only the person can allow it, in macOS itself."""
        subprocess.run(
            ["/usr/bin/open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"],
            check=True,
            timeout=20,
        )
