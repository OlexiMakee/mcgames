"""Which settings each game gets: evidence, hardware, own history and the player's choice, and writing them down."""

import re
from pathlib import Path

from . import bottle, choices, compat, engine, graphics, hardware, history, library, recipes, rules
from .store import event

HELPER_EXE = re.compile(r"redist|setup|unins|crash|report|install|dxweb|dotnet|cleanup|launcher|touchup", re.I)


def main_exe(folder, known=()):
    """The program Whisky should attach the profile to: known names first, then the largest non-helper."""
    exes = [p for p in Path(folder).rglob("*") if p.suffix.lower() == ".exe" and p.is_file()]
    names = {k.lower() for k in known}
    for p in sorted(exes):
        if p.name.lower() in names:
            return p
    main = [p for p in exes if not HELPER_EXE.search(p.name)] or exes
    # Valve's games keep larger editor tools in bin beside the small hl2.exe.
    top = [p for p in main if p.parent == Path(folder)]
    main = [p for p in main if p.parent != Path(folder) / "bin"] if top else main
    return max(main, key=lambda p: (p.stat().st_size, str(p)), default=None)


def pe_bits(path):
    """32 or 64 from the header of a Windows program, None if it is not one."""
    try:
        with open(path, "rb") as f:
            f.seek(0x3C)
            f.seek(int.from_bytes(f.read(4), "little"))
            head = f.read(6)
    except OSError:
        return None
    return {0x14C: 32, 0x8664: 64}.get(int.from_bytes(head[4:6], "little")) if head[:4] == b"PE\0\0" else None


class Profiles:
    def __init__(self):
        self.reload()

    def reload(self):
        """After a refresh or an installation."""
        self.hw, self.evidence = hardware.detect(), compat.Evidence()
        self.bits, self.through = {}, {}

    def facts(self, key, game, curated=None):
        curated = self.curated() if curated is None else curated
        return {**self.evidence.for_game(key, game), "hand": curated.get(key, {}).get("report")}

    def curated(self):
        return recipes.load("curated")

    def profile(self, key, game, installed, curated=None, users=None, own=None, engine=None):
        curated = self.curated() if curated is None else curated
        users = choices.everything() if users is None else users
        own = history.by_game().get(key, []) if own is None else own
        return rules.profile(
            game,
            self.facts(key, game, curated),
            self.hw,
            curated.get(key),
            self.with_bits(key, game, installed.get(key)),
            users.get(key),
            own,
            engine,
        )

    def with_bits(self, key, game, inst):
        """The program's own header is more reliable than the wiki. Read once, when the game is complete."""
        if not inst or inst["where"] != "windows" or not inst.get("ready"):
            return inst
        if key not in self.bits:
            exe = self.exe_of(key, game, inst) if Path(inst["dir"]).is_dir() else None
            self.bits[key] = pe_bits(exe) if exe else None
        return {**inst, "bits": self.bits[key]}

    def launchers(self, key, game, inst):
        """Programs that an installed game starts through. Kept, because the rules are too slow for every poll."""
        at = (key, inst["where"])
        if at not in self.through:
            todo = self.profile(key, game, {key: inst})["todo"] if inst["where"] == "windows" else []
            self.through[at] = [x[4:] for x in todo if x.startswith("app:")]
        return self.through[at]

    def settings_for(self, key):
        """What a session is recorded with."""
        game = library.load()["games"].get(key)
        if not game:
            return {}
        p = self.profile(key, game, library.installed())
        return {**p["settings"], "level": self.level(key, p)} if p["where"] == "windows" else p["settings"]

    def closest(self, reports):
        """Nearest hardware first; the page shows only a few."""
        return sorted(reports, key=lambda r: -rules.closeness(r["chip"], self.hw["chip"]))[:8]

    # ---- the translator, written into Whisky

    def exe_of(self, key, game, inst):
        w = self.facts(key, game)["whisky"]
        return Path(inst["dir"]) / inst["exe"] if inst.get("exe") else main_exe(inst["dir"], w["exeNames"] if w else ())

    def write(self, key):
        """False when there is nothing to write yet."""
        inst = library.installed().get(key)
        if not inst or inst["where"] != "windows":
            return False
        g = library.load()["games"][key]
        exe = self.exe_of(key, g, inst)
        if not exe:
            return False
        s = self.profile(key, g, {key: inst})["settings"]
        if engine.write_settings(exe, overrides=s):
            event("profile_applied", key=key, exe=exe.name, settings=s)
        if s.get("graphicsBackend") == "dxmt" and g["store"] == "steam":
            bottle.without_steam_overlay(exe.name)
        return True

    def set_backend(self, key, backend):
        """None returns to the recommended one."""
        if backend is not None and not self.hw["backends"].get(backend):
            raise ValueError("bad_settings")
        choices.save(key, settings={"graphicsBackend": backend})
        event("user_profile", key=key, settings={"graphicsBackend": backend})
        self.write(key)

    # ---- the game's own graphics settings

    def level(self, key, profile):
        """Chosen level, or the recommended one. 'off' = never touch the game's files."""
        return choices.of(key).get("level") or profile["level"]

    def set_level(self, key, level):
        """low|medium|high|off, or None for the recommended level."""
        if level not in (None, "off", *graphics.LEVELS):
            raise ValueError("bad_settings")
        choices.save(key, level=level, applied=None)
        event("graphics_level", key=key, level=level)

    def graphics_state(self, key, inst, profile):
        if not inst or not inst["ready"] or inst["where"] != "windows":
            return None
        if not graphics.plan(key, inst["dir"], bottle.users_dir(), "medium"):
            return None
        return {
            "level": choices.of(key).get("level"),
            "recommended": profile["level"],
            "source": profile["level_source"],
        }

    def graphics_now(self, key, inst):
        return graphics.current(key, inst["dir"], bottle.users_dir()) if inst["where"] == "windows" else {}

    def write_graphics(self, key, inst, profile):
        """Write a level once. Later changes made inside the game stay until another level is chosen."""
        level, users = self.level(key, profile), bottle.users_dir()
        done = choices.of(key).get("applied") == level and not graphics.on_auto(key, users)
        if level == "off" or done or not graphics.ready(key, users):
            return
        if graphics.apply(key, inst["dir"], users, level):
            event("graphics", key=key, level=level)
        if graphics.plan(key, inst["dir"], users, level):
            choices.save(key, applied=level)

    def check_graphics(self, key):
        """After the first session with a level: write it once more if the game reset it."""
        user, inst = choices.of(key), library.installed().get(key)
        if inst and user.get("applied") and user.get("checked") != user["applied"]:
            choices.save(key, checked=user["applied"])
            if graphics.was_reset(key, inst["dir"], bottle.users_dir(), user["applied"]):
                choices.save(key, applied=None)
                event("graphics_reset_by_game", key=key)
