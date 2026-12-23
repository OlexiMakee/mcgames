"""Two kinds of places: ROOT is the program, which is only read, and BASE is the person's folder, see place.py."""

from pathlib import Path

from . import place

ROOT = Path(__file__).resolve().parent.parent
BASE = place.base(place.folder())
BOTTLES = BASE / "bottles"
DATA = BASE / "data"
CACHE = BASE / "cache"
RECIPES = ROOT / "recipes"  # What each game needs; shipped with the launcher, unlike data/
WEB = ROOT / "web"
HOME = Path.home()
MAC_STEAM = HOME / "Library/Application Support/Steam"
EPIC_CACHE = HOME / "Library/Application Support/com.epicgames.eglv2/cache/prod"
WHISKY_CMD = Path("/Applications/Whisky.app/Contents/Resources/WhiskyCmd")
WHISKY_LIBS = HOME / "Library/Application Support/com.franke.Whisky/Libraries"
WHISKY_LOGS = HOME / "Library/Logs/com.franke.Whisky"
WHISKY_REGISTRY = HOME / "Library/Containers/com.franke.Whisky/BottleVM.plist"
SENSORS = ROOT / "native/bin/sensors"
# In the app it is beside the program, in the source folder it is in the Python environment.
LEGENDARY = next(
    (p for p in (ROOT / "bin/legendary", ROOT / ".venv/bin/legendary") if p.exists()), ROOT / "bin/legendary"
)
STEAM_IN_BOTTLE = "drive_c/Program Files (x86)/Steam"
EPIC_IN_BOTTLE = "drive_c/Epic Games"
EPIC_MAC = HOME / "Games/Epic"
EPIC_MAC_LIST = HOME / "Library/Application Support/Epic/UnrealEngineLauncher/LauncherInstalled.dat"
EPIC_MANIFESTS = "drive_c/ProgramData/Epic/EpicGamesLauncher/Data/Manifests"  # What Epic's own launcher has installed
GOGDL = place.SUPPORT / "bin/gogdl"
GOG_IN_BOTTLE = "drive_c/GOG Games"
GOG_GALAXY_GAMES = ("drive_c/Program Files/GOG Galaxy/Games", "drive_c/Program Files (x86)/GOG Galaxy/Games")
GOG_MAC = HOME / "Games/GOG"
