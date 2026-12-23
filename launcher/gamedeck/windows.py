"""Which programs have a window on the screen now. A store without one works in the background."""
import json
import re
import subprocess
import time

from .paths import ROOT

TOOL = ROOT / "native/bin/windows"
_seen = {"at": 0.0, "pids": None}


def pids(max_age=3):
    """Set of process ids, or None when macOS could not be asked."""
    if not _seen["at"] or time.monotonic() - _seen["at"] > max_age:
        try:
            out = subprocess.run([str(TOOL)], capture_output=True, text=True, timeout=10, check=True).stdout
            _seen["pids"] = set(json.loads(out))
        except (OSError, ValueError, subprocess.SubprocessError):
            _seen["pids"] = None
        _seen["at"] = time.monotonic()
    return _seen["pids"]


def shown(rows, pattern, max_age=3):
    """Does a program whose path matches have a window? None = unknown."""
    seen = pids(max_age)
    return None if seen is None else any(r[0] in seen and re.search(pattern, r[3], re.I) for r in rows)
