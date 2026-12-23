"""Apple's Metal HUD as an FPS meter: free, built into macOS, works in any Metal game, Wine ones included.

It is loaded hidden with the Steam client and only logs. The visible numbers are drawn by the launcher app."""

import plistlib
import re
import subprocess
from pathlib import Path

TOGGLE = "com.apple.metal.hud.notify.ToggleEnabled"
LINE = re.compile(r"(\d\d):(\d\d):(\d\d\.\d+)\s+\S+\s+(.*?)\[(\d+):[0-9a-f]+\].*?metal-HUD: (\d+),([\d.]+)")
PREDICATE = 'subsystem == "com.apple.metal.hud" AND eventMessage BEGINSWITH "metal-HUD"'


ENVIRONMENT = {
    "MTL_HUD_ENABLED": "1",
    "MTL_HUD_LOG_ENABLED": "1",
    "MTL_HUD_HIDDEN": "1",
    "MTL_HUD_ELEMENTS": None,
    "WINEDEBUG": "fixme-all,+fps",
}  # Games on OpenGL are not seen by the HUD; Wine counts their frames itself.
WINE_LINE = re.compile(r"trace:fps:wglSwapBuffers @ approx ([\d.]+)fps")


def toggle():
    """Reaches every process with a loaded HUD, so use it only when a native game is the sole one."""
    subprocess.run(["/usr/bin/notifyutil", "-p", TOGGLE], check=True, timeout=10)


def parse(line):
    """-> (seconds of day, pid, frame number, the game's video memory in MB) or None"""
    m = LINE.search(line)
    return m and (int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]), int(m[5]), int(m[6]), float(m[7]))


def parse_wine(line):
    m = WINE_LINE.search(line)
    return round(float(m[1]), 1) if m else None


def fps(prev, cur):
    """Frames per second between two log lines of one process."""
    dt = (cur[0] - prev[0]) % 86400
    return round((cur[2] - prev[2]) / dt, 1) if dt > 0.2 and cur[2] >= prev[2] else None


def stream():
    return subprocess.Popen(
        ["/usr/bin/log", "stream", "--style", "compact", "--predicate", PREDICATE],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )


def set_mac_app(install_dir, enabled):
    """Native games start through Steam, so the HUD is switched per app, before launch."""
    done = []
    for info in Path(install_dir).glob("**/*.app/Contents/Info.plist"):
        if ".app/" in str(info.parent.parent.relative_to(install_dir).parent):
            continue
        with info.open("rb") as f:
            bundle = plistlib.load(f).get("CFBundleIdentifier")
        if not bundle:
            continue
        for key in ("MetalForceHudEnabled", "MetalHudLoggingEnabled"):
            cmd = ["write", bundle, key, "-bool", "YES"] if enabled else ["delete", bundle, key]
            subprocess.run(["/usr/bin/defaults", *cmd], capture_output=True, timeout=10)
        done.append(bundle)
    return done
