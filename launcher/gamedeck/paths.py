from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CACHE = ROOT / "cache"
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
LEGENDARY = ROOT / ".venv/bin/legendary"
STEAM_IN_BOTTLE = "drive_c/Program Files (x86)/Steam"
EPIC_IN_BOTTLE = "drive_c/Epic Games"
EPIC_MAC = HOME / "Games/Epic"
EPIC_MANIFESTS = "drive_c/ProgramData/Epic/EpicGamesLauncher/Data/Manifests"  # What Epic's own launcher has installed
GOGDL = ROOT / "native/bin/gogdl"
GOG_IN_BOTTLE = "drive_c/GOG Games"
GOG_GALAXY_GAMES = ("drive_c/Program Files/GOG Galaxy/Games", "drive_c/Program Files (x86)/GOG Galaxy/Games")
GOG_MAC = HOME / "Games/GOG"
