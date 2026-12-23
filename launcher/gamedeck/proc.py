"""Programs that must outlive the launcher window, and waiting for them."""

import os
import re
import subprocess
import time
from pathlib import Path

from .paths import CACHE

MAX_LOG = 5_000_000


def log_file(tag):
    return CACHE / "run" / (re.sub(r"\W+", "-", tag) + ".log")


def spawn(cmd, tag, **env):
    """Run detached, output to a file. The file starts over once it is big, so logs never fill the disk."""
    log = log_file(tag)
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("wb" if log.exists() and log.stat().st_size > MAX_LOG else "ab") as f:
        subprocess.Popen(
            cmd, stdout=f, stderr=f, stdin=subprocess.DEVNULL, start_new_session=True, env={**os.environ, **env}
        )


def run(*cmd, timeout=300):
    """Run to the end and return the output; a failure becomes an error with the program's own words."""
    r = subprocess.run([str(x) for x in cmd], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise RuntimeError("%s: %s" % (Path(str(cmd[0])).name, (r.stderr or r.stdout).strip()[-300:]))
    return r.stdout


def wait_until(done, seconds=40, error="no_answer"):
    for _ in range(seconds):
        if done():
            return
        time.sleep(1)
    raise RuntimeError(error)


def to_trash(folder):
    script = (
        "ObjC.import('Foundation'); function run(a) { return $.NSFileManager.defaultManager"
        ".trashItemAtURLResultingItemURLError($.NSURL.fileURLWithPath(a[0]), null, null); }"
    )
    subprocess.run(
        ["/usr/bin/osascript", "-l", "JavaScript", "-e", script, str(folder)], capture_output=True, timeout=120
    )
    if folder.exists():
        raise RuntimeError("uninstall_incomplete")
