"""Brings the engine to a new Mac: Whisky, its Wine, the newer DXMT, the correction, the Windows folder. Versions are
pinned to the ones the recipes were tested with. The rest of the setup is in `setup.py`."""

import plistlib
import shutil
import tempfile
from pathlib import Path

from . import engine, engine_dxmt, engine_fix
from .monitor import windows_running
from .net import installer
from .paths import WHISKY_CMD, WHISKY_LIBS
from .proc import run
from .store import set_config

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


def has_engine():
    return (WHISKY_LIBS / engine_fix.VERSION).exists()


def add_whisky(progress):
    dmg = installer(WHISKY, progress)
    app = engine.APP
    with tempfile.TemporaryDirectory() as mount:
        run("/usr/bin/hdiutil", "attach", dmg, "-nobrowse", "-readonly", "-mountpoint", mount)
        try:
            run("/usr/bin/codesign", "--verify", "--deep", "--strict", Path(mount) / app.name)
            run("/usr/bin/ditto", Path(mount) / app.name, app)
        finally:
            run("/usr/bin/hdiutil", "detach", mount, "-force")
    dmg.unlink()


def add_engine(progress, libs=WHISKY_LIBS):
    archive = installer(ENGINE, progress)
    libs.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=libs.parent) as tmp:
        run("/usr/bin/tar", "-xzf", archive, "-C", tmp, timeout=900)
        if libs.exists():
            # Without its version file it is a broken engine; still the person's folder, so it is moved, not deleted.
            libs.rename(libs.with_name("Libraries.broken"))
        (Path(tmp) / "Libraries").rename(libs)
    archive.unlink()


def add_dxmt(progress, libs=WHISKY_LIBS, backup=engine_dxmt.BACKUP):
    archive = installer(DXMT, progress)
    with tempfile.TemporaryDirectory() as tmp:
        run("/usr/bin/tar", "-xzf", archive, "-C", tmp)
        release = next(p.parent for p in Path(tmp).rglob("x86_64-windows") if p.is_dir())
        engine_dxmt.install(release, libs, backup)
    archive.unlink()


def fix_engine(progress):
    if not engine_fix.ensure(lambda: not windows_running()):
        raise RuntimeError("this Wine engine is not the tested one, its fix was left out")


def add_bottle(progress):
    """Whisky makes the bottle in its own folder; the games are big, so it moves next to the launcher."""
    name = engine.folder().name
    if name in {p.name for p in engine.registered()} | {b["name"] for b in listed()}:
        name = "McGames"  # The person already has a bottle with this name, and Whisky finds bottles by name.
        set_config(bottle=name)
    before = set(engine.registered())
    run(WHISKY_CMD, "create", name)
    made = next(p for p in engine.registered() if p not in before)
    target = engine.folder()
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
    for p in engine.registered():
        try:
            with (p / "Metadata.plist").open("rb") as f:
                out.append({"name": plistlib.load(f)["info"]["name"], "path": p})
        except OSError, KeyError, plistlib.InvalidFileException:
            continue
    return out


# The same shape as in setup.py
STEPS = (
    ("whisky", WHISKY_CMD.exists, add_whisky, ()),
    ("wine", has_engine, add_engine, ()),
    ("dxmt", engine_dxmt.current, add_dxmt, ("wine",)),
    ("wine_fix", engine_fix.corrected, fix_engine, ("wine",)),
    ("bottle", engine.has_folder, add_bottle, ("rosetta", "whisky", "wine")),
)
