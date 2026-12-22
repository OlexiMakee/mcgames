"""Connected monitors, and which one a game opens on.

Nothing here rearranges the desk: a game gets its monitor through its own settings file (`output` in recipes/graphics.json)."""
import json
import subprocess
import time

from .paths import ROOT

TOOL = ROOT / "native/bin/displays"
_seen = {"at": 0.0, "list": []}


def connected(max_age=5):
    if time.monotonic() - _seen["at"] > max_age or not _seen["at"]:
        try:
            out = subprocess.run([str(TOOL)], capture_output=True, text=True, timeout=10, check=True).stdout
            _seen["list"] = json.loads(out)
        except (OSError, ValueError, subprocess.SubprocessError):
            _seen["list"] = []
        _seen["at"] = time.monotonic()
    return _seen["list"]


def choose(monitors, wanted):
    """The wanted monitor if it is connected, else the main one."""
    return next((d for d in monitors if d["id"] == wanted), None) or next((d for d in monitors if d["main"]), None)


def number(monitors, d):
    """How Windows counts it: the main monitor is 0, the others follow in macOS order."""
    return sorted(monitors, key=lambda x: not x["main"]).index(d)
