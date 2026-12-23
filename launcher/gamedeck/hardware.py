"""Facts about this Mac and the installed free tools."""

import json
import re
import shutil
import subprocess
import time

from . import engine
from .paths import BASE, LEGENDARY


def _out(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()
    except OSError, subprocess.TimeoutExpired:
        return ""


_pads = {"at": 0.0, "list": []}


def parse_gamepads(text):
    """Joysticks (usage 4) and gamepads (5). Steam's virtual pads have no transport and are not real devices."""
    found = {}
    for line in text.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("PrimaryUsage") in (4, 5) and d.get("Transport") and d.get("Product"):
            found[(d["Product"], d["Transport"], d.get("LocationID"))] = {
                "name": d["Product"],
                "cable": d["Transport"] == "USB",
            }
    return list(found.values())


def batteries(text):
    """{product: percent} from `ioreg`. macOS tells it for Bluetooth devices only."""
    found = {}
    for part in re.split(r"^[ |]*\+-o ", text, flags=re.M):
        name, level = re.search(r'"Product" = "([^"]+)"', part), re.search(r'"BatteryPercent" = (\d+)', part)
        if name and level:
            found[name[1]] = int(level[1])
    return found


def gamepads(max_age=5):
    if time.monotonic() - _pads["at"] > max_age or not _pads["at"]:
        pads = parse_gamepads(_out("hidutil", "list", "--ndjson", "--matching", '{"PrimaryUsagePage":1}'))
        if any(not p["cable"] for p in pads):
            levels = batteries(_out("ioreg", "-r", "-l", "-k", "BatteryPercent"))
            pads = [{**p, "battery": None if p["cable"] else levels.get(p["name"])} for p in pads]
        _pads.update(at=time.monotonic(), list=pads)
    return _pads["list"]


def disk():
    d = shutil.disk_usage(BASE)
    return {"free": d.free, "total": d.total}


def detect():
    display = json.loads(_out("system_profiler", "SPDisplaysDataType", "-json") or "{}")
    gpu = (display.get("SPDisplaysDataType") or [{}])[0]
    return {
        "chip": _out("sysctl", "-n", "machdep.cpu.brand_string"),
        "cpu_cores": [int(_out("sysctl", "-n", "hw.perflevel%d.physicalcpu" % i) or 0) for i in (0, 1)],
        "gpu_cores": int(re.sub(r"\D", "", str(gpu.get("sppci_cores", "0"))) or 0),
        "ram_gb": round(int(_out("sysctl", "-n", "hw.memsize") or 0) / 2**30),
        "macos": _out("sw_vers", "-productVersion"),
        "rosetta": _out("arch", "-x86_64", "/usr/bin/uname", "-m") == "x86_64",
        **engine.facts(),
        "legendary": _out(str(LEGENDARY), "--version") if LEGENDARY.exists() else "",
    }
