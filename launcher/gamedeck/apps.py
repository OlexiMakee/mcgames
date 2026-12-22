"""Extra launchers some games refuse to start without. Offered, never installed silently."""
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
}


def installed(prefix):
    return {k: (prefix / a["exe"]).exists() for k, a in APPS.items()}


# The Rockstar launcher fails to initialize with DXVK and D3DMetal.
SETTINGS = {"rockstar": {"graphicsBackend": "dxmt", "dxvk": False}}
ROCKSTAR = "drive_c/Program Files/Rockstar Games"
ROCKSTAR_SHIM = ROOT / "native/bin/rockstar-helper.exe"


def programs(name, prefix):
    """Everything that needs SETTINGS: the launcher is started by its installer, by itself and by its updater."""
    return [installer(name)] + [prefix / ROCKSTAR / "Launcher" / n for n in ("Launcher.exe", "LauncherPatcher.exe")]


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
        bottle.write_settings(exe, overrides=SETTINGS[name])
    return fix_rockstar(bottle.bottle_path()) if name == "rockstar" else True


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
    return CACHE / "installers" / name / APPS[name]["url"].rsplit("/", 1)[1]


def installing(rows):
    """The app whose installer window is open now, also after the launcher was restarted."""
    return next((k for k in APPS for r in rows if r[3].replace("\\", "/").endswith("/" + installer(k).name)), None)


def download(name, progress=lambda done, total: None):
    return fetch(APPS[name]["url"], installer(name), progress=progress)
