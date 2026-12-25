"""Pure rules over one finished session: measurements + log signatures -> suggestions.

A suggestion is {code, change, facts}. `change` is None when only the player can act."""

import re

SIGNATURES = (
    (
        "missing_dll",
        re.compile(
            r"Library (\S+\.dll) \(which is needed by L\"[^\"]*(?:steamapps\\\\common|Epic Games)[^\"]*\"\) not found",
            re.I,
        ),
    ),
    ("no_d3d12", re.compile(r"d3d12.*(not supported|failed|not found)|D3D12CreateDevice.*fail", re.I)),
    ("device_lost", re.compile(r"DEVICE_REMOVED|DEVICE_LOST|VK_ERROR_DEVICE_LOST|device lost", re.I)),
    ("out_of_memory", re.compile(r"out of memory|E_OUTOFMEMORY|VK_ERROR_OUT_OF", re.I)),
    ("screen_mode", re.compile(r"ChangeDisplaySettings Changing .* returned -2\b")),  # Old sizes such as 1024x768
    ("mac_sound", re.compile(r"_wassert \(L\"!status\",.*mmdevapi_private\.h", re.I)),  # See Player.watch_sound
    ("crash", re.compile(r"Unhandled (page fault|exception)|unhandled .*exception.*starting debugger", re.I)),
)
NEXT_BACKEND = {"dxmt": "dxvk", "dxvk": "dxmt", "d3dMetal": "dxmt", "wined3d": "dxvk", None: "dxvk"}
VC_RUNTIME = re.compile(r"^(msvcp|vcruntime|msvcr|concrt)\d+", re.I)
MIN_SECONDS = 90
CAPS = (30, 40, 45, 50, 60, 75, 90, 120)
MIN_SAMPLES = 30


def scan_log(lines):
    """Count known problems. Unknown noise is ignored: Wine logs are full of harmless fixmes."""
    out = {}
    for line in lines:
        for code, rx in SIGNATURES:
            m = rx.search(line)
            if m:
                e = out.setdefault(code, {"count": 0, "sample": line.strip()[:240]})
                e["count"] += 1
                if code == "missing_dll":
                    e.setdefault("dlls", [])
                    if m[1].lower() not in e["dlls"]:
                        e["dlls"].append(m[1].lower())
    return out


def percentile(values, q):
    v = sorted(values)
    return v[min(len(v) - 1, int(len(v) * q))] if v else None


def segments(samples, size=15):
    """FPS for each group of settings used in one session: [{resolution, level, fps_cap, fps_avg, ...}], longest first.

    `setup` is stored only when it changes. The FPS limit is read from the FPS itself, so it works for every game."""
    runs, setup, block = [], {}, []

    def close():
        fps = [s["fps"] for s in block if s.get("fps")]
        if len(fps) >= size // 2:
            gpu = [s["gpu"] for s in block if s.get("gpu") is not None]
            # With the GPU full, a steady number is what the hardware gives, not a limit.
            cap = None if gpu and percentile(gpu, 0.5) >= 95 else fps_cap(fps)
            key = (setup.get("resolution"), setup.get("level"), cap)
            if not runs or runs[-1][0] != key:
                runs.append((key, []))
            runs[-1][1].append(block[:])
        block.clear()

    for s in samples:
        if s.get("setup", setup) != setup:
            close()
            setup = s["setup"]
        block.append(s)
        if len(block) == size:
            close()
    close()
    groups, out = {}, []
    for i, (key, blocks) in enumerate(runs):
        # The blocks where settings changed mix two results.
        blocks = blocks[bool(i) : len(blocks) - (i < len(runs) - 1)] or (blocks if len(runs) == 1 else [])
        if blocks:
            groups.setdefault(key, []).extend(s for b in blocks for s in b)
    for (res, level, cap), rows in groups.items():
        fps, gpu = [s["fps"] for s in rows if s.get("fps")], [s["gpu"] for s in rows if s.get("gpu") is not None]
        out.append(
            {
                "resolution": res,
                "level": level,
                "fps_cap": cap,
                "fps_avg": round(sum(fps) / len(fps), 1),
                "fps_low": round(percentile(fps, 0.05), 1),
                "fps_samples": len(fps),
                "gpu": round(percentile(gpu, 0.5)) if gpu else None,
            }
        )
    # Menus and videos barely load the GPU; next to real play they only blur the picture.
    busy = max((g["gpu"] or 0 for g in out), default=0)
    out = [g for g in out if busy < 60 or (g["gpu"] or 0) >= 30]
    return sorted(out, key=lambda g: -g["fps_samples"])


def summarize(samples):
    """samples: [{fps, gpu, cpu, rss_mb, swap_mb, thermal}] with None for missing readings.
    The headline FPS is that of the settings played longest: a mean over different limits describes none of them."""

    def col(k):
        return [s[k] for s in samples if s.get(k) is not None]

    fps = [x for x in col("fps") if x > 0]
    swap = col("swap_mb")
    seg = segments(samples)
    main = {k: seg[0][k] for k in ("fps_avg", "fps_low", "fps_cap", "gpu")} if seg else {}
    return {
        "samples": len(samples),
        "fps_avg": round(sum(fps) / len(fps), 1) if fps else None,
        "fps_low": round(percentile(fps, 0.05), 1) if fps else None,
        "fps_samples": len(fps),
        "fps_cap": fps_cap(fps) if fps else None,
        "gpu": round(percentile(col("gpu"), 0.5)) if col("gpu") else None,
        "cpu": round(percentile(col("cpu"), 0.5)) if col("cpu") else None,
        "rss_mb": max(col("rss_mb"), default=None),
        "swap_growth_mb": round(max(swap) - swap[0]) if swap else 0,
        "hot": any(col("thermal")),
        **main,
        "by_settings": seg,
    }


def fps_cap(fps):
    """The limit the game holds, set by the player, the game or vsync: most readings sit on one round value."""
    for cap in CAPS:
        if sum(abs(x - cap) <= 0.6 for x in fps) * 2 > len(fps):
            return cap
    return None


def from_feedback(rating, problems, session, settings, hw, tried=(), level=None):
    """What the player saw beats what the counters say."""
    out, windows = [], session["where"] == "windows"
    n = NEXT_BACKEND.get(settings.get("graphicsBackend"))
    other = {"graphicsBackend": n} if windows and n and n not in tried and hw["backends"].get(n) else None
    lower = {"medium": "low", "high": "medium"}.get(level)
    if rating == "good":
        return out
    if {"glitches", "crash", "no_start"} & set(problems):
        out.append({"code": "try_backend", "change": other, "facts": {}})
    if {"low_fps", "stutter"} & set(problems):
        out.append({"code": "lower_graphics", "change": {"level": lower} if lower else None, "facts": {}})
    if "controller" in problems:
        out.append({"code": "controller", "change": None, "facts": {}})
    if "sound" in problems:
        out.append({"code": "sound", "change": None, "facts": {}})
    return out


def advise(session, settings, hw, baseline=None, tried=(), level=None):
    """tried: backends that already crashed or ran worse for this game; never proposed again."""
    s, log, out = session["summary"], session.get("log", {}), []
    windows = session["where"] == "windows"
    b = settings.get("graphicsBackend")

    def add(code, change=None, **facts):
        out.append({"code": code, "change": change, "facts": facts})

    def other_backend():
        n = NEXT_BACKEND.get(b)
        return {"graphicsBackend": n} if n and n not in tried and hw["backends"].get(n) else None

    if windows and "missing_dll" in log:
        vc = [d for d in log["missing_dll"]["dlls"] if VC_RUNTIME.match(d)]
        if vc:
            add("install_vcrun", dlls=vc)
    if windows and "no_d3d12" in log and not hw["backends"]["d3dMetal"]:
        add("needs_gptk")
    if session["exit"] == "early":
        if windows and "screen_mode" in log:
            add("screen_mode")
        elif windows:
            add("crash_switch_backend", other_backend(), seconds=session["seconds"])
        return out
    if windows and "device_lost" in log:
        add("device_lost_switch", other_backend(), count=log["device_lost"]["count"])
    if s["swap_growth_mb"] > 1500 or "out_of_memory" in log:
        add("low_memory", swap_mb=s["swap_growth_mb"], rss_mb=s["rss_mb"])
    if s["hot"]:
        add("thermal")
    if (s["fps_samples"] or 0) < MIN_SAMPLES:
        return out
    if baseline and baseline["fps_avg"] and not s.get("fps_cap") and s["fps_avg"] < baseline["fps_avg"] * 0.85:
        add("worse_than_before", {"rollback": True}, now=s["fps_avg"], before=baseline["fps_avg"])
        return out
    if s.get("fps_cap"):
        pass  # A held limit is the player's choice and says nothing about what the hardware could do.
    elif s["fps_avg"] < 40:
        if (s["gpu"] or 0) >= 85:
            lower = {"medium": "low", "high": "medium"}.get(level)
            add(
                "gpu_limited",
                {"level": lower} if lower else other_backend() if windows else None,
                fps=s["fps_avg"],
                gpu=s["gpu"],
            )
        elif windows:
            add("cpu_limited", fps=s["fps_avg"], gpu=s["gpu"])
    elif s["fps_low"] < s["fps_avg"] * 0.5:
        add("stutter", fps=s["fps_avg"], low=s["fps_low"])
    if not out:
        add("all_good", fps=s["fps_avg"], low=s["fps_low"])
    return out
