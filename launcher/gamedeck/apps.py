"""The Windows programs of the stores. Some games refuse to start without one. Offered, never installed silently."""
import json
import os
import re
import shutil

from . import bottle
from .net import fetch
from .paths import CACHE, ROOT

# Official installer addresses of each vendor.
APPS = {
    "ea": {"url": "https://origin-a.akamaihd.net/EA-Desktop-Client-Download/installer-releases/EAappInstaller.exe",
           "exe": "drive_c/Program Files/Electronic Arts/EA Desktop/EA Desktop/EADesktop.exe"},
    "ubisoft": {"url": "https://static3.cdn.ubi.com/orbit/launcher_installer/UbisoftConnectInstaller.exe",
                "exe": "drive_c/Program Files (x86)/Ubisoft/Ubisoft Game Launcher/UbisoftConnect.exe"},
    "rockstar": {"url": "https://gamedownloads.rockstargames.com/public/installer/Rockstar-Games-Launcher.exe",
                 "exe": "drive_c/Program Files/Rockstar Games/Launcher/Launcher.exe"},
    "epic": {"url": "https://launcher-public-service-prod06.ol.epicgames.com/launcher/api/installer/download/EpicGamesLauncherInstaller.msi",
             "exe": "drive_c/Program Files/Epic Games/Launcher/Portal/Binaries/Win64/EpicGamesLauncher.exe"},
    "gog": {"url": "https://webinstallers.gog-statics.com/download/GOG_Galaxy_2.0.exe",
            "exe": "drive_c/Program Files/GOG Galaxy/GalaxyClient.exe"},
    "battlenet": {"url": "https://downloader.battle.net/download/getInstallerForGame?os=win&gameProgram=BATTLENET_APP&version=Live",
                  "file": "Battle.net-Setup.exe", "exe": "drive_c/Program Files (x86)/Battle.net/Battle.net Launcher.exe"},
}


def installed(prefix):
    return {k: (prefix / a["exe"]).exists() for k, a in APPS.items()}


# The Rockstar launcher fails to initialize with DXVK and D3DMetal. GOG Galaxy does not start without d3d12.dll, which
# Whisky's standard settings switch off.
SETTINGS = {"rockstar": {"graphicsBackend": "dxmt", "dxvk": False}, "gog": {"graphicsBackend": "wined3d", "dxvk": False}}
ENVIRONMENT = {"gog": {"QT_QUICK_BACKEND": "software"}}
GALAXY_CONFIG = "drive_c/ProgramData/GOG.com/Galaxy/config.json"
ROCKSTAR = "drive_c/Program Files/Rockstar Games"
ROCKSTAR_SHIM = ROOT / "native/bin/rockstar-helper.exe"


def programs(name, prefix):
    """Everything that needs SETTINGS: the launcher is started by its installer, by itself and by its updater."""
    if name != "rockstar":
        return [prefix / APPS[name]["exe"]]
    return [installer(name)] + [prefix / ROCKSTAR / "Launcher" / n for n in ("Launcher.exe", "LauncherPatcher.exe")]


def fix_galaxy(prefix):
    """Its pages stay blank when the graphics chip draws them. Galaxy replaces QTWEBENGINE_CHROMIUM_FLAGS with its own
    value, made from this field of its settings, so the flag has to be here."""
    if not (prefix / APPS["gog"]["exe"]).exists():
        return False
    file = prefix / GALAXY_CONFIG
    try:
        d = json.loads(file.read_text("utf-8"))
    except (OSError, ValueError):
        d = {}
    flags = d.get("chromiumClientAppArguments")
    flags = flags if isinstance(flags, dict) else {"--disable-renderer-accessibility": ""}
    if "--disable-gpu" not in flags:
        d["chromiumClientAppArguments"] = {**flags, "--disable-gpu": ""}
        file.parent.mkdir(parents=True, exist_ok=True)
        new = file.with_name("config.new")
        new.write_text(json.dumps(d, indent=5), "utf-8")
        os.replace(new, file)
    return True


def fix_rockstar(prefix):
    """Its pages are drawn from another process, which stays white here. The shim starts the original with
    --in-process-gpu. Called before every start, because a Rockstar update brings the original back.
    -> True when the shim is in place."""
    exe = prefix / ROCKSTAR / "Social Club/SocialClubHelper.exe"
    if not exe.exists():
        return False
    shim = ROCKSTAR_SHIM.read_bytes()
    if exe.read_bytes() != shim:
        new = exe.with_name("SocialClubHelper.new")
        shutil.copy2(exe, new)
        os.replace(new, exe.with_name("SocialClubHelper_real.exe"))
        shutil.copy2(ROCKSTAR_SHIM, new)
        os.replace(new, exe)
    return True


def prepare(name):
    """What an extra launcher needs to work in Wine. -> True when nothing is left to do."""
    for exe in programs(name, bottle.bottle_path()) if name in SETTINGS else []:
        bottle.write_settings(exe, overrides=SETTINGS[name], environment=ENVIRONMENT.get(name))
    if name == "rockstar":
        # It asks nvapi64 for a function that D3DMetal's copy does not have, and dies as its main window opens.
        bottle.keep_off_d3dmetal("Launcher.exe")
    return {"rockstar": fix_rockstar, "gog": fix_galaxy}.get(name, lambda prefix: True)(bottle.bottle_path())


def rockstar_fixed(prefix):
    exe = prefix / ROCKSTAR / "Social Club/SocialClubHelper.exe"
    return exe.exists() and exe.read_bytes() == ROCKSTAR_SHIM.read_bytes()


def rockstar_programs(rows):
    """Everything of the Rockstar launcher that runs now, without its background service."""
    return [r for r in rows if re.search(r"\\Rockstar Games\\(Launcher|Social Club)\\", r[3], re.I)
            and not r[3].lower().endswith("service.exe")]


def rockstar_failed(prefix, since=0):
    """True when the launcher's newest log, written after `since`, ends in an error: its pages did not load."""
    logs = list(prefix.glob("drive_c/users/*/Documents/Rockstar Games/Launcher/launcher.log"))
    return any(p.stat().st_mtime >= since and "Setting error condition" in p.read_text("utf-8", "replace") for p in logs)


def installer(name):
    return CACHE / "installers" / name / (APPS[name].get("file") or APPS[name]["url"].rsplit("/", 1)[1])


def install_command(name):
    """What Whisky has to run; Windows opens an .msi with its own installer program."""
    exe = installer(name)
    return [r"C:\windows\system32\msiexec.exe", "--", "/i", "Z:" + str(exe)] if exe.suffix == ".msi" else [str(exe)]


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
