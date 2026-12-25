"""Which programs have a window on the screen now, and whose is in front. A store without one works in the
background."""

import json
import re
import subprocess
import time

from .paths import ROOT

TOOL = ROOT / "native/bin/windows"
_seen = {"at": 0.0, "pids": None, "front": 0, "questions": {}}


def pids(max_age=3):
    """Set of process ids, or None when macOS could not be asked."""
    if not _seen["at"] or time.monotonic() - _seen["at"] > max_age:
        try:
            out = subprocess.run([str(TOOL)], capture_output=True, text=True, timeout=10, check=True).stdout
            now = json.loads(out)
            _seen["pids"], _seen["front"] = set(now["pids"]), now["front"]
            _seen["questions"] = now.get("questions", {})
        except OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError:
            _seen["pids"], _seen["front"], _seen["questions"] = None, 0, {}
        _seen["at"] = time.monotonic()
    return _seen["pids"]


def shown(rows, pattern, max_age=3):
    """Does a program whose path matches have a window? None = unknown."""
    seen = pids(max_age)
    return None if seen is None else any(r[0] in seen and re.search(pattern, r[3], re.I) for r in rows)


def front(rows, pattern, max_age=3):
    """Is the window on top one of a program whose path matches?"""
    return pids(max_age) is not None and any(r[0] == _seen["front"] and re.search(pattern, r[3], re.I) for r in rows)


def questions(rows, pattern, max_age=3):
    """Ids of the windows, small as a question is, of programs whose path matches."""
    pids(max_age)
    mine = {r[0] for r in rows if re.search(pattern, r[3], re.I)}
    return {w for w, pid in _seen["questions"].items() if pid in mine}
