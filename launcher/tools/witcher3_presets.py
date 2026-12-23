"""Builds recipes/graphics.json from the presets that ship with The Witcher 3 (DirectX 11 table).

Run again after a game update: .venv/bin/python -m tools.witcher3_presets <graphicsdx11.xml>"""

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from gamedeck.paths import RECIPES
from gamedeck.store import read_json, write_json


def build(xml_text):
    root = ET.fromstring(xml_text)
    group = next(g for g in root.iter("Group") if g.get("id") == "Graphics")
    options = {
        v.get("id"): {
            o.get("id"): [(e.get("overrideGroup"), e.get("varId"), e.get("value")) for e in o.iter("Entry")]
            for o in v.iter("Option")
        }
        for v in group.iter("Var")
    }
    out = {}
    for preset in group.iter("Preset"):
        level = preset.get("displayName")
        if level not in ("low", "medium", "high"):
            continue
        ini = {}
        for e in preset.iter("Entry"):
            var, value = e.get("varId"), e.get("value")
            # HairWorks crashes or halves FPS on Apple GPUs in every report found.
            value = "0" if var.startswith("Virtual_HairWorks") else value
            for section, key, val in options.get(var, {}).get(value, []) or [(e.get("overrideGroup"), var, value)]:
                if section and key and not key.startswith("Virtual_"):
                    ini.setdefault(section, {})[key] = val.strip()
        out[level] = ini
    return out


if __name__ == "__main__":
    raw = Path(sys.argv[1]).read_bytes()
    text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
    table = read_json(RECIPES / "graphics.json", {})
    table["steam:292030"] = {
        "file": "Documents/The Witcher 3/user.settings",
        "cloud": True,
        "resolution": {"Viewport": {"Resolution": '"%dx%d"'}},
        "levels": build(text.split("?>", 1)[-1]),
    }
    write_json(RECIPES / "graphics.json", table)
    print(json.dumps({k: sum(map(len, v.values())) for k, v in table["steam:292030"]["levels"].items()}))
