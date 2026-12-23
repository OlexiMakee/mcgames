"""Small makers of test data, used by several test files."""

from gamedeck import play, running, steam_client

HW = {"backends": {"dxvk": True, "dxmt": True, "d3dMetal": False, "wined3d": True}}


def session(**k):
    s = {
        "fps_avg": 60,
        "fps_low": 55,
        "fps_samples": 100,
        "gpu": 50,
        "cpu": 90,
        "rss_mb": 3000,
        "swap_growth_mb": 0,
        "hot": False,
        **k.pop("summary", {}),
    }
    return {"where": "windows", "seconds": 900, "exit": "normal", "summary": s, "log": {}, **k}


M4 = {**HW, "chip": "Apple M4"}


def played(rating=None, backend="dxmt", **summary):
    s = {**session(summary=summary), "settings": {"graphicsBackend": backend}}
    return {**s, "feedback": {"rating": rating}} if rating else s


def player(monkeypatch, games):
    run = running.Running()
    monkeypatch.setattr(run, "games", games)
    return play.Player(run, None, None, {}), run


def keeper(monkeypatch, **now):
    import threading
    from types import SimpleNamespace

    from gamedeck import steam_keeper as sk

    now = {"up": True, "games": {}, "saves": False, "download": False, "signed": True, "closed": 0, **now}
    inst = {"steam:1": {"where": "windows", "ready": True}, "steam:2": {"where": "mac", "ready": True}}
    monkeypatch.setattr(sk, "processes", lambda: [])
    monkeypatch.setattr(sk, "event", lambda *a, **k: None)
    monkeypatch.setattr(sk.library, "installed", lambda: inst)
    monkeypatch.setattr(sk.one_steam, "saves_pending", lambda side: now["saves"])
    monkeypatch.setattr(sk.one_steam, "downloading", lambda *a: now["download"])
    monkeypatch.setattr(sk.one_steam, "send_away", lambda: now.update(away=now.get("away", 0) + 1))
    monkeypatch.setattr(sk.mac_steam, "reclaim", lambda: now.update(back=now.get("back", 0) + 1))
    monkeypatch.setattr(steam_client, "running", lambda rows=None: now["up"])
    monkeypatch.setattr(steam_client, "signed_in", lambda: now["signed"])
    monkeypatch.setattr(steam_client, "closing", lambda: False)
    monkeypatch.setattr(steam_client, "told", 0)
    monkeypatch.setattr(steam_client, "stop", lambda: now.update(up=False, closed=now["closed"] + 1))
    run = SimpleNamespace(starting=None, games=lambda rows, inst: now["games"])
    return sk.Keeper(run, threading.RLock()), run, now
