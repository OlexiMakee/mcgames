"""Which sound devices the Mac has and which one a Windows game gets.

The choice is Wine's own: `DefaultOutput` and `DefaultInput` in its registry. It is written before a game starts, so the
sound of macOS itself stays as it is. Games for Mac follow macOS and cannot be told."""

import json
import re
import subprocess
import time
import uuid

from . import bottle, choices, engine
from .paths import ROOT
from .store import config, event

TOOL = ROOT / "native/bin/sound"
KINDS = ("output", "input")
KEY = r"HKCU\Software\Wine\Drivers\winecoreaudio.drv"
SECTION = r"Software\\Wine\\Drivers\\winecoreaudio.drv"
VALUE = {"output": ("DefaultOutput", 0), "input": ("DefaultInput", 1)}
_seen = {"at": 0.0, "list": []}


def devices(max_age=5):
    if time.monotonic() - _seen["at"] > max_age or not _seen["at"]:
        try:
            out = subprocess.run([str(TOOL)], capture_output=True, text=True, timeout=10, check=True).stdout
            _seen["list"] = json.loads(out)
        except OSError, ValueError, subprocess.SubprocessError:
            _seen["list"] = []
        _seen["at"] = time.monotonic()
    return _seen["list"]


def known(kind, device):
    """{id, name} to remember. The name stays readable when the device is away."""
    if kind not in KINDS:
        raise ValueError("bad_settings")
    if device is None:
        return None
    d = next((x for x in devices() if x["id"] == device and x[kind]), None)
    if not d:
        raise ValueError("bad_settings")
    return {"id": d["id"], "name": d["name"]}


def chosen(kind, key=None):
    """The game's own choice, else the common one. None = the same as macOS."""
    own = choices.of(key).get("sound_" + kind) if key else None
    if own == "auto":
        return None
    return own or config()["sound_" + kind]


def missing(key=None):
    """Names of chosen devices that are not connected: the game gets the one of macOS."""
    here = {x["id"] for x in devices()}
    return [d["name"] for d in (chosen(k, key) for k in KINDS) if d and d["id"] not in here]


def section(registry, name):
    """One key of user.reg: {value name: written value}."""
    _, found, rest = registry.partition("\n[%s]" % name)
    body = rest.partition("\n[")[0] if found else ""
    return dict(re.findall(r'^"((?:[^"\\]|\\.)*)"=(.*)$', body, re.M))


def guid_of(registry, kind, device):
    """Wine's number of the device, "" when it has not met it yet."""
    name = r"%s\\devices\\%d,%s" % (SECTION, VALUE[kind][1], device)
    data = section(registry, name).get("guid", "").removeprefix("hex:").replace(",", "")
    return str(uuid.UUID(bytes_le=bytes.fromhex(data))).upper() if len(data) == 32 else ""


def write(key):
    """Before a Windows game starts. A device that is not connected is left out, so the game follows macOS."""
    path = engine.folder() / "user.reg"
    registry = path.read_text(errors="replace") if path.exists() else ""
    here = {x["id"] for x in devices(max_age=0)}
    for kind in KINDS:
        name, side = VALUE[kind]
        d = chosen(kind, key)
        if not d or d["id"] not in here:
            # The file is late by some seconds while Wine runs, so a value from an earlier game may not be in it yet.
            if name in section(registry, SECTION) or _written.pop(kind, None):
                engine.run(bottle.REG, "delete", KEY, "/v", name, "/f")
            continue
        guid = guid_of(registry, kind, d["id"]) or _numbers.get((kind, d["id"]))
        if not guid:
            # Wine takes a number that is already there, so a device can be chosen before its first use.
            new = uuid.uuid4()
            guid = _numbers[(kind, d["id"])] = str(new).upper()
            place = r"%s\devices\%d,%s" % (KEY, side, d["id"])
            engine.run(bottle.REG, "add", place, "/v", "guid", "/t", "REG_BINARY", "/d", new.bytes_le.hex(), "/f")
        engine.run(bottle.REG, "add", KEY, "/v", name, "/d", "{0.0.%d.00000000}.{%s}" % (side, guid), "/f")
        _written[kind] = True
    away = missing(key)
    if away:
        event("sound_device_missing", key=key, count=len(away))


_written, _numbers = {}, {}


def test(kind, device=None):
    """Output: two soft tones. Input: the loudest level of the next three seconds, 0 to 100."""
    main = next((x["id"] for x in devices(max_age=0) if x["main_" + kind]), None)
    device = device or main
    if device not in {x["id"] for x in devices() if x[kind]}:
        raise RuntimeError("sound_missing")
    r = subprocess.run(
        [str(TOOL), "play" if kind == "output" else "listen", device], capture_output=True, text=True, timeout=20
    )
    if r.returncode:
        raise RuntimeError("sound_failed")
    return int(r.stdout) if kind == "input" else None
