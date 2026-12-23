"""Everything a new Mac needs before the first Windows game. Each step looks first and does only what is missing, so
running it again is safe and also repairs. Versions are pinned to the ones the recipes were tested with."""

import shutil
import subprocess
import time

from . import engine, engine_setup
from .net import installer
from .paths import GOGDL, ROOT, STEAM_IN_BOTTLE
from .proc import run
from .store import event

# Valve replaces this file without notice, so there is no checksum to pin; it comes from Valve over HTTPS.
STEAM = {"url": "https://cdn.cloudflare.steamstatic.com/client/installer/SteamSetup.exe"}
GOGDL_FILE = {
    "url": "https://github.com/Heroic-Games-Launcher/heroic-gogdl/releases/download/v1.4.1/gogdl_macos_arm64",
    "sha256": "5ddf2ae5382c8366ff97a48f7472bc3f60fe9cfb05cc9884282ca0e9bcfdd32f",
}
HELPERS = ("window-follow.exe", "window-place.exe", "rockstar-helper.exe", "EpicGamesLauncher.exe", "sound-guard.dylib")
# Wine shows these as raw Sony pads, which most games ignore. Without Hidraw they become Xbox pads with vibration.
DUALSENSE = ("054C/0CE6", "054C/0DF2")
_pads = {}


# ---- what is there


def has_rosetta():
    return subprocess.run(["/usr/bin/arch", "-x86_64", "/usr/bin/true"], capture_output=True).returncode == 0


def has_steam():
    return (engine.folder() / STEAM_IN_BOTTLE / "steam.exe").exists()


def has_controller():
    """The registry is several MB and is asked for often, so the answer is kept until the file changes."""
    path = engine.folder() / "system.reg"
    if not path.exists():
        return False
    key = (str(path), path.stat().st_mtime_ns)
    if key not in _pads:
        text = path.read_text("utf-8", "replace")
        _pads.clear()
        _pads[key] = all(r"Services\\winebus\\Devices\\%s]" % x in text for x in DUALSENSE)
    return _pads[key]


# ---- how to get it


def add_rosetta(progress):
    # Its licence is the person's to accept, so only the Terminal installer can do this.
    raise RuntimeError("softwareupdate --install-rosetta")


def add_steam(progress):
    exe = installer(STEAM, progress)
    engine.ensure_registered()
    engine.run(exe, "/S", timeout=300)
    if not has_steam():
        raise RuntimeError("Steam's installer finished without steam.exe")


def add_controller(progress):
    for pad in DUALSENSE:
        engine.run(
            r"C:\windows\system32\reg.exe",
            "add",
            r"HKLM\System\CurrentControlSet\Services\winebus\Devices" + "\\" + pad,
            "/v",
            "Hidraw",
            "/t",
            "REG_DWORD",
            "/d",
            "0",
            "/f",
            timeout=300,
        )
    # Wine writes its registry to the file a little later; until then the step would look undone.
    for _ in range(40):
        if has_controller():
            return
        time.sleep(1)
    raise RuntimeError("the controller setting did not reach the registry")


def add_gogdl(progress):
    tool = installer(GOGDL_FILE, progress)
    tool.chmod(0o755)
    GOGDL.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(tool), str(GOGDL))


def add_helpers(progress):
    # The app brings them along; only the source folder has to build them.
    run("/bin/sh", ROOT / "native/build.sh", "helpers", timeout=600)


# id, is it there, get it, what must be there first
STEPS = (
    ("rosetta", has_rosetta, add_rosetta, ()),
    *engine_setup.STEPS,
    ("steam", has_steam, add_steam, ("bottle",)),
    ("controller", has_controller, add_controller, ("bottle",)),
    ("gogdl", GOGDL.exists, add_gogdl, ()),
    ("helpers", lambda: all((ROOT / "native/bin" / x).exists() for x in HELPERS), add_helpers, ()),
)


def state(steps=STEPS):
    return [[name, bool(there())] for name, there, _, _ in steps]


def install(report=lambda **job: None, steps=STEPS):
    """-> {step: error} of what did not work. One failure stops only the steps that need it."""
    failed, ready = {}, {name for name, ok in state(steps) if ok}
    for name, _, do, needs in steps:
        if name in ready:
            continue
        if not set(needs) <= ready:
            failed[name] = "needs " + ", ".join(sorted(set(needs) - ready))
            continue
        report(step=name, done=0, total=0)
        try:
            do(lambda done, total, name=name: report(step=name, done=done, total=total))
            ready.add(name)
            event("setup", step=name)
        except (OSError, RuntimeError, ValueError, StopIteration, subprocess.SubprocessError) as e:
            failed[name] = str(e)[:300] or type(e).__name__
            event("error", action="setup", step=name, error=failed[name])
    return failed
