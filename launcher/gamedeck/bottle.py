"""What McGames writes inside the Windows folder: rules in its registry, and where the person's files are."""

from . import engine

REG = r"C:\windows\system32\reg.exe"


def override_dll(exe_name, dll, mode):
    """Per-game Wine DLL choice. "" switches the DLL off, "b" is Wine's own, "n,b" prefers the game's."""
    engine.run(REG, "add", r"HKCU\Software\Wine\AppDefaults\%s\DllOverrides" % exe_name, "/v", dll, "/d", mode, "/f")


def no_crash_window():
    """Wine's "Program Error" window keeps a crashed game alive until someone closes it. The log has the same facts."""
    path = engine.folder() / "user.reg"
    if path.exists() and '"ShowCrashDialog"=dword:00000000' in path.read_text(errors="replace"):
        return
    engine.run(REG, "add", r"HKCU\Software\Wine\WineDbg", "/v", "ShowCrashDialog", "/t", "REG_DWORD", "/d", "0", "/f")


# Libraries that lead to D3DMetal. A game that draws through DXMT must not load them.
D3DMETAL_DLLS = ("d3d12", "d3d12core", "nvapi64", "nvngx")
DXMT_DLLS = ("d3d11", "dxgi", "d3d10core")


def keep_off_d3dmetal(exe_name):
    """Whisky does this only for the program it starts itself, not for a game that a launcher starts."""
    path = engine.folder() / "user.reg"
    registry = path.read_text(errors="replace") if path.exists() else ""
    for dll in D3DMETAL_DLLS:
        for name in (dll, "*" + dll):
            if '"%s"=""' % name not in section(registry, exe_name):
                override_dll(exe_name, name, "")


def dxmt_ready(exe_names):
    """True if each of these programs has all the rules that keep_off_d3dmetal and use_own_translator write."""
    path = engine.folder() / "user.reg"
    registry = path.read_text(errors="replace") if path.exists() else ""
    rules = ['"%s"="n,b"' % x for x in DXMT_DLLS] + ['"%s"=""' % x for x in D3DMETAL_DLLS]
    return all(r in section(registry, x) for x in exe_names for r in rules)


def use_own_translator(exe_name):
    """The DXMT or DXVK that Whisky has put into the bottle. It points only the program it starts at it. One started by
    another program is not told, takes D3DMetal's d3d11 instead and freezes or crashes at random."""
    path = engine.folder() / "user.reg"
    registry = path.read_text(errors="replace") if path.exists() else ""
    for name in DXMT_DLLS:
        if '"%s"="n,b"' % name not in section(registry, exe_name):
            override_dll(exe_name, name, "n,b")


def section(registry, exe_name):
    """This program's DLL rules in user.reg."""
    _, found, rest = registry.partition("[Software\\\\Wine\\\\AppDefaults\\\\%s\\\\DllOverrides]" % exe_name)
    return rest.partition("\n[")[0] if found else ""


def set_client_language(language):
    """Steam's own language in the bottle: the first key serves games, the second the client's windows.
    Only while Steam is closed: it writes the old one back on exit.
    --follow waits for reg.exe; without it Steam could start first."""
    for key in (r"HKCU\Software\Valve\Steam", r"HKCU\Software\Valve\Steamsteamglobal"):
        engine.run(REG, "add", key, "/v", "Language", "/d", language, "/f")


def without_steam_overlay(exe_name):
    """Steam's overlay calls SwapDeviceContextState, which DXMT does not have: the game dies with its first frames.
    The name with * covers loading by full path, which is how Steam injects it."""
    for name in ("gameoverlayrenderer64", "*gameoverlayrenderer64"):
        override_dll(exe_name, name, "")


def users_dir():
    """Windows home folder of the bottle: the one with the freshest AppData."""
    homes = [p for p in (engine.folder() / "drive_c/users").iterdir() if (p / "AppData/Local").is_dir()]
    return max(homes, key=lambda p: (p / "AppData/Local").stat().st_mtime)
