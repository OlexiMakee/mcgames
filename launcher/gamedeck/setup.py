"""Everything a new Mac needs before the first Windows game. Each step looks first and does only what is missing, so
running it again is safe and also repairs. Versions are pinned to the ones the recipes were tested with."""

import plistlib
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from . import bottle, dxmt, engine
from .monitor import windows_running
from .net import fetch
from .paths import CACHE, GOGDL, ROOT, STEAM_IN_BOTTLE, WHISKY_CMD, WHISKY_LIBS
from .store import event, set_config

WHISKY = {
    "url": "https://github.com/frankea/Whisky/releases/download/app-v3.10.6/Whisky-3.10.6.dmg",
    "sha256": "0151aecb9e6d95b3b64009c6ae5276894a474847c869c70e4e4d8fd26540f5a7",
}
ENGINE = {
    "url": "https://github.com/frankea/Whisky/releases/download/v4.8.11/Libraries.tar.gz",
    "sha256": "3eaf9e3679942b614ad7360ee99edbdb4fd4e053653d1adefa680b3d4307b852",
}
DXMT = {
    "url": "https://github.com/3Shain/dxmt/releases/download/v0.81/dxmt-v0.81.tar.gz",
    "sha256": "476e59eccd974c3dc74510ea8a9d8d923684414ff1a67c3c76d919cc05eccbe3",
}
# Valve replaces this file without notice, so there is no checksum to pin; it comes from Valve over HTTPS.
STEAM = {"url": "https://cdn.cloudflare.steamstatic.com/client/installer/SteamSetup.exe"}
GOGDL_FILE = {
    "url": "https://github.com/Heroic-Games-Launcher/heroic-gogdl/releases/download/v1.4.1/gogdl_macos_arm64",
    "sha256": "5ddf2ae5382c8366ff97a48f7472bc3f60fe9cfb05cc9884282ca0e9bcfdd32f",
}
HELPERS = ("window-follow.exe", "rockstar-helper.exe", "EpicGamesLauncher.exe")
# Wine shows these as raw Sony pads, which most games ignore. Without Hidraw they become Xbox pads with vibration.
DUALSENSE = ("054C/0CE6", "054C/0DF2")
_pads = {}


def run(*cmd, timeout=300):
    r = subprocess.run([str(x) for x in cmd], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise RuntimeError("%s: %s" % (Path(str(cmd[0])).name, (r.stderr or r.stdout).strip()[-300:]))
    return r.stdout


def download(item, progress):
    dest = CACHE / "installers" / item["url"].rsplit("/", 1)[1]
    return fetch(item["url"], dest, item.get("sha256"), progress)


# ---- what is there


def has_rosetta():
    return subprocess.run(["/usr/bin/arch", "-x86_64", "/usr/bin/true"], capture_output=True).returncode == 0


def has_engine():
    return (WHISKY_LIBS / "WhiskyWineVersion.plist").exists()


def has_bottle():
    return (bottle.bottle_path() / "Metadata.plist").exists()


def has_steam():
    return (bottle.bottle_path() / STEAM_IN_BOTTLE / "steam.exe").exists()


def has_controller():
    """The registry is several MB and is asked for often, so the answer is kept until the file changes."""
    path = bottle.bottle_path() / "system.reg"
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


def add_whisky(progress):
    dmg = download(WHISKY, progress)
    app = WHISKY_CMD.parent.parent.parent
    with tempfile.TemporaryDirectory() as mount:
        run("/usr/bin/hdiutil", "attach", dmg, "-nobrowse", "-readonly", "-mountpoint", mount)
        try:
            run("/usr/bin/codesign", "--verify", "--deep", "--strict", Path(mount) / app.name)
            run("/usr/bin/ditto", Path(mount) / app.name, app)
        finally:
            run("/usr/bin/hdiutil", "detach", mount, "-force")
    dmg.unlink()


def add_engine(progress, libs=WHISKY_LIBS):
    archive = download(ENGINE, progress)
    libs.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=libs.parent) as tmp:
        run("/usr/bin/tar", "-xzf", archive, "-C", tmp, timeout=900)
        if libs.exists():
            # Without its version file it is a broken engine; still the person's folder, so it is moved, not deleted.
            libs.rename(libs.with_name("Libraries.broken"))
        (Path(tmp) / "Libraries").rename(libs)
    archive.unlink()


def add_dxmt(progress, libs=WHISKY_LIBS, backup=dxmt.BACKUP):
    archive = download(DXMT, progress)
    with tempfile.TemporaryDirectory() as tmp:
        run("/usr/bin/tar", "-xzf", archive, "-C", tmp)
        release = next(p.parent for p in Path(tmp).rglob("x86_64-windows") if p.is_dir())
        dxmt.install(release, libs, backup)
    archive.unlink()


def fix_engine(progress):
    if not engine.ensure(lambda: not windows_running()):
        raise RuntimeError("this Wine engine is not the tested one, its fix was left out")


def add_bottle(progress):
    """Whisky makes the bottle in its own folder; the games are big, so it moves next to the launcher."""
    name = bottle.bottle_path().name
    if name in {p.name for p in bottle.registered()} | {b["name"] for b in listed()}:
        name = "McGames"  # The person already has a bottle with this name, and Whisky finds bottles by name.
        set_config(bottle=name)
    before = set(bottle.registered())
    run(WHISKY_CMD, "create", name)
    made = next(p for p in bottle.registered() if p not in before)
    target = bottle.bottle_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    run(WHISKY_CMD, "remove", name)
    shutil.move(str(made), str(target))
    run(WHISKY_CMD, "add", target)
    meta = target / "Metadata.plist"
    with meta.open("rb") as f:
        d = plistlib.load(f)
    d.setdefault("launcherConfig", {})["compatibilityMode"] = True  # Whisky's own set of fixes for Steam's windows
    with meta.open("wb") as f:
        plistlib.dump(d, f)


def listed():
    out = []
    for p in bottle.registered():
        try:
            with (p / "Metadata.plist").open("rb") as f:
                out.append({"name": plistlib.load(f)["info"]["name"], "path": p})
        except OSError, KeyError, plistlib.InvalidFileException:
            continue
    return out


def windows(*args, timeout=300):
    return run(WHISKY_CMD, "run", bottle.bottle_path().name, *args, timeout=timeout)


def add_steam(progress):
    exe = download(STEAM, progress)
    bottle.ensure_registered()
    windows(exe, "--follow", "--", "/S")
    if not has_steam():
        raise RuntimeError("Steam's installer finished without steam.exe")


def add_controller(progress):
    for pad in DUALSENSE:
        windows(
            r"C:\windows\system32\reg.exe",
            "--follow",
            "--",
            "add",
            r"HKLM\System\CurrentControlSet\Services\winebus\Devices" + "\\" + pad,
            "/v",
            "Hidraw",
            "/t",
            "REG_DWORD",
            "/d",
            "0",
            "/f",
        )
    # Wine writes its registry to the file a little later; until then the step would look undone.
    for _ in range(40):
        if has_controller():
            return
        time.sleep(1)
    raise RuntimeError("the controller setting did not reach the registry")


def add_gogdl(progress):
    tool = download(GOGDL_FILE, progress)
    tool.chmod(0o755)
    GOGDL.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(tool), str(GOGDL))


def add_helpers(progress):
    # The app brings them along; only the source folder has to build them.
    run("/bin/sh", ROOT / "native/build.sh", "helpers", timeout=600)


# id, is it there, get it, what must be there first
STEPS = (
    ("rosetta", has_rosetta, add_rosetta, ()),
    ("whisky", WHISKY_CMD.exists, add_whisky, ()),
    ("wine", has_engine, add_engine, ()),
    ("dxmt", dxmt.current, add_dxmt, ("wine",)),
    ("wine_fix", engine.corrected, fix_engine, ("wine",)),
    ("bottle", has_bottle, add_bottle, ("rosetta", "whisky", "wine")),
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
