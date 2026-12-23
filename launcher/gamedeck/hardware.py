"""Facts about this Mac and the installed free tools."""

import json
import plistlib
import re
import shutil
import subprocess
import time

from .paths import BASE, LEGENDARY, WHISKY_CMD, WHISKY_LIBS


def _out(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()
    except OSError, subprocess.TimeoutExpired:
        return ""


def _plist(path):
    try:
        with open(path, "rb") as f:
            return plistlib.load(f)
    except OSError, plistlib.InvalidFileException:
        return {}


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


def gamepads(max_age=5):
    if time.monotonic() - _pads["at"] > max_age or not _pads["at"]:
        _pads.update(
            at=time.monotonic(),
            list=parse_gamepads(_out("hidutil", "list", "--ndjson", "--matching", '{"PrimaryUsagePage":1}')),
        )
    return _pads["list"]


def disk():
    d = shutil.disk_usage(BASE)
    return {"free": d.free, "total": d.total}


def detect():
    display = json.loads(_out("system_profiler", "SPDisplaysDataType", "-json") or "{}")
    gpu = (display.get("SPDisplaysDataType") or [{}])[0]
    engine = _plist(WHISKY_LIBS / "WhiskyWineVersion.plist")
    v = engine.get("version", {})
    libs = WHISKY_LIBS
    d3dmetal = any((libs / "Wine/lib/external").glob("D3DMetal.framework")) or any(libs.glob("*/D3DMetal.framework"))
    return {
        "chip": _out("sysctl", "-n", "machdep.cpu.brand_string"),
        "cpu_cores": [int(_out("sysctl", "-n", "hw.perflevel%d.physicalcpu" % i) or 0) for i in (0, 1)],
        "gpu_cores": int(re.sub(r"\D", "", str(gpu.get("sppci_cores", "0"))) or 0),
        "ram_gb": round(int(_out("sysctl", "-n", "hw.memsize") or 0) / 2**30),
        "macos": _out("sw_vers", "-productVersion"),
        "rosetta": _out("arch", "-x86_64", "/usr/bin/uname", "-m") == "x86_64",
        "whisky": _plist(WHISKY_CMD.parent.parent / "Info.plist").get("CFBundleShortVersionString", ""),
        "engine": ".".join(str(v.get(k, 0)) for k in ("major", "minor", "patch")) if v else "",
        "backends": {
            "dxvk": (libs / "DXVK/x64/d3d11.dll").exists(),
            "dxmt": (libs / "DXMT/x64/d3d11.dll").exists(),
            "d3dMetal": d3dmetal,
            "wined3d": bool(v),
        },
        "legendary": _out(str(LEGENDARY), "--version") if LEGENDARY.exists() else "",
    }
