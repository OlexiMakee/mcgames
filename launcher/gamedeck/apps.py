"""The Windows programs of the stores. Some games refuse to start without one. Offered, never installed silently."""

import json
import re

from . import bottle, engine, files, rockstar
from .net import fetch
from .paths import CACHE

# Official installer addresses of each vendor.
APPS = {
    "ea": {
        "url": "https://origin-a.akamaihd.net/EA-Desktop-Client-Download/installer-releases/EAappInstaller.exe",
        "exe": "drive_c/Program Files/Electronic Arts/EA Desktop/EA Desktop/EADesktop.exe",
    },
    "ubisoft": {
        "url": "https://static3.cdn.ubi.com/orbit/launcher_installer/UbisoftConnectInstaller.exe",
        "exe": "drive_c/Program Files (x86)/Ubisoft/Ubisoft Game Launcher/UbisoftConnect.exe",
    },
    "rockstar": {
        "url": "https://gamedownloads.rockstargames.com/public/installer/Rockstar-Games-Launcher.exe",
        "exe": "drive_c/Program Files/Rockstar Games/Launcher/Launcher.exe",
    },
    "epic": {
        "url": "https://launcher-public-service-prod06.ol.epicgames.com/launcher/api/installer/download/EpicGamesLauncherInstaller.msi",
        "exe": "drive_c/Program Files/Epic Games/Launcher/Portal/Binaries/Win64/EpicGamesLauncher.exe",
    },
    "gog": {
        "url": "https://webinstallers.gog-statics.com/download/GOG_Galaxy_2.0.exe",
        "exe": "drive_c/Program Files/GOG Galaxy/GalaxyClient.exe",
    },
    "battlenet": {
        "url": "https://downloader.battle.net/download/getInstallerForGame?os=win&gameProgram=BATTLENET_APP&version=Live",
        "file": "Battle.net-Setup.exe",
        "exe": "drive_c/Program Files (x86)/Battle.net/Battle.net Launcher.exe",
    },
}


def program(name, prefix):
    """The app's main program. EA keeps each version in a folder of its own and points a Windows link at the newest;
    macOS does not follow such a link."""
    exe = prefix / APPS[name]["exe"]
    if name == "ea" and not exe.exists():
        number = lambda p: [int(x) for x in re.findall(r"\d+", p.parts[-3])]
        exe = max(exe.parents[1].glob("[0-9]*/EA Desktop/EADesktop.exe"), key=number, default=exe)
    return exe


def installed(prefix):
    return {k: program(k, prefix).exists() for k in APPS}


# The Rockstar launcher fails to initialize with DXVK and D3DMetal. GOG Galaxy does not start without d3d12.dll, which
# Whisky's standard settings switch off. EA dies in its third second with D3DMetal, and Ubisoft Connect stays white with
# WineD3D and keeps a processor core busy: both draw with DXVK, and so does Battle.net.
SETTINGS = {
    "ea": {"graphicsBackend": "dxvk", "dxvk": True},
    "ubisoft": {"graphicsBackend": "dxvk", "dxvk": True},
    "battlenet": {"graphicsBackend": "dxvk", "dxvk": True},
    "rockstar": {"graphicsBackend": "dxmt", "dxvk": False},
    "gog": {"graphicsBackend": "wined3d", "dxvk": False},
}
# Whisky tells only the program it starts itself; these are the ones that draw.
DRAWING = {
    "ea": ("EADesktop.exe", "EACefSubProcess.exe"),
    "ubisoft": ("upc.exe", "UplayWebCore.exe"),
    "battlenet": ("Battle.net.exe",),
}
# Battle.net's pages end themselves unless a changed page of memory is reported the way Windows does it.
ENVIRONMENT = {"gog": {"QT_QUICK_BACKEND": "software"}, "battlenet": {"WINE_SIMULATE_WRITECOPY": "1"}}
GALAXY_CONFIG = "drive_c/ProgramData/GOG.com/Galaxy/config.json"


def programs(name, prefix):
    """Everything that needs SETTINGS: the launcher is started by its installer, by itself and by its updater."""
    if name != "rockstar":
        return ([installer(name)] if name in DRAWING else []) + [program(name, prefix)]
    return [installer(name)] + [
        prefix / rockstar.FOLDER / "Launcher" / n for n in ("Launcher.exe", "LauncherPatcher.exe")
    ]


def fix_galaxy(prefix):
    """Its pages stay blank when the graphics chip draws them. Galaxy replaces QTWEBENGINE_CHROMIUM_FLAGS with its own
    value, made from this field of its settings, so the flag has to be here."""
    if not (prefix / APPS["gog"]["exe"]).exists():
        return False
    file = prefix / GALAXY_CONFIG
    try:
        d = json.loads(file.read_text("utf-8"))
    except OSError, ValueError:
        d = {}
    flags = d.get("chromiumClientAppArguments")
    flags = flags if isinstance(flags, dict) else {"--disable-renderer-accessibility": ""}
    if "--disable-gpu" not in flags:
        d["chromiumClientAppArguments"] = {**flags, "--disable-gpu": ""}
        files.replace(file, json.dumps(d, indent=5).encode())
    return True


def prepare(name):
    """What an extra launcher needs to work in Wine. -> True when nothing is left to do."""
    for exe in programs(name, engine.folder()) if name in SETTINGS else []:
        engine.write_settings(exe, overrides=SETTINGS[name], environment=ENVIRONMENT.get(name))
    for exe_name in DRAWING.get(name, ()):
        bottle.use_own_translator(exe_name)
    if name == "rockstar":
        # It asks nvapi64 for a function that D3DMetal's copy does not have, and dies as its main window opens.
        bottle.keep_off_d3dmetal("Launcher.exe")
    return {"rockstar": rockstar.fix, "gog": fix_galaxy}.get(name, lambda prefix: True)(engine.folder())


def installer(name):
    return CACHE / "installers" / name / (APPS[name].get("file") or APPS[name]["url"].rsplit("/", 1)[1])


def install_command(name):
    """The program to run and its arguments; Windows opens an .msi with its own installer program."""
    exe = installer(name)
    return [r"C:\windows\system32\msiexec.exe", "/i", "Z:" + str(exe)] if exe.suffix == ".msi" else [str(exe)]


def installing(rows, started=None):
    """The app whose installer window is open now, also after the launcher was restarted. msiexec serves many
    installers, so it counts only for the app that was `started` here."""
    for k in APPS:
        name = installer(k).name if installer(k).suffix != ".msi" else "msiexec.exe" if k == started else None
        if name and any(r[3].replace("\\", "/").endswith("/" + name) for r in rows):
            return k
    return None


def download(name, progress=lambda done, total: None):
    return fetch(APPS[name]["url"], installer(name), progress=progress)
