from helpers import HW, M4, played, session

from gamedeck import advisor


def codes(*a, **k):
    return [(x["code"], x["change"]) for x in advisor.advise(*a, **k)]


def test_advice():
    dx = {"graphicsBackend": "dxvk"}
    assert codes(session(), dx, HW) == [("all_good", None)]
    assert codes(session(seconds=10, exit="early"), dx, HW) == [("crash_switch_backend", {"graphicsBackend": "dxmt"})]
    assert codes(session(seconds=10, exit="early"), dx, HW, tried={"dxmt"}) == [("crash_switch_backend", None)]
    assert codes(session(summary={"fps_avg": 25, "gpu": 97}), dx, HW) == [("gpu_limited", {"graphicsBackend": "dxmt"})]
    assert codes(session(summary={"fps_avg": 25, "gpu": 40}), dx, HW) == [("cpu_limited", None)]
    assert codes(session(summary={"fps_low": 20}), dx, HW) == [("stutter", None)]
    assert codes(session(summary={"fps_avg": 45}), dx, HW, {"fps_avg": 60}) == [
        ("worse_than_before", {"rollback": True})
    ]
    assert codes(session(summary={"fps_samples": 0, "fps_avg": None, "fps_low": None}), dx, HW) == []


def test_log_scan_ignores_steam_helpers():
    line = (
        '072c:err:module:import_dll Library %s (which is needed by L"C:\\\\Program Files '
        '(x86)\\\\Steam\\\\%s") not found'
    )
    got = advisor.scan_log(
        [line % ("SDL2.dll", "bin\\\\gldriverquery.exe"), line % ("MSVCP140.dll", "steamapps\\\\common\\\\X\\\\x.exe")]
    )
    assert got["missing_dll"]["dlls"] == ["msvcp140.dll"]


def test_feedback_advice():
    s, f = played(), advisor.from_feedback
    assert f("good", [], s, s["settings"], M4) == []
    assert f("bad", ["glitches"], s, s["settings"], M4)[0]["change"] == {"graphicsBackend": "dxvk"}
    assert f("ok", ["low_fps"], s, s["settings"], M4, level="medium")[0]["change"] == {"level": "low"}
    assert f("ok", ["stutter"], s, s["settings"], M4, level="low")[0]["change"] is None


def test_steady_limit_is_not_a_weak_processor():
    ok = [{"fps": 60.0, "gpu": 20, "cpu": 30}] * 20 + [{"fps": 30.0, "gpu": 80, "cpu": 40}] * 100
    s = {"where": "windows", "exit": "normal", "seconds": 600, "summary": advisor.summarize(ok), "log": {}}
    assert s["summary"]["fps_cap"] == 30
    assert [x["code"] for x in advisor.advise(s, {}, M4)] == ["all_good"]
    free = [{"fps": 25.0 + i % 9, "gpu": 60, "cpu": 40} for i in range(100)]
    s["summary"] = advisor.summarize(free)
    assert s["summary"]["fps_cap"] is None and advisor.advise(s, {}, M4)[0]["code"] == "cpu_limited"


def test_fps_is_reported_for_each_group_of_settings():
    rows = lambda n, fps, gpu, **k: [{"fps": fps, "gpu": gpu, **(k if not i else {})} for i in range(n)]
    s = advisor.summarize(
        rows(60, 60, 15, setup={"resolution": "1920x1080", "level": "medium"})
        + rows(90, 45, 100)
        + rows(300, 30, 82)
        + rows(60, 38, 99, setup={"resolution": "1920x1080", "level": "high"})
    )
    got = [(g["level"], g["fps_cap"], g["fps_avg"]) for g in s["by_settings"]]
    assert got == [("medium", 30, 30), ("medium", None, 45), ("high", None, 38)]
    assert (s["fps_avg"], s["fps_cap"]) == (30, 30)


def test_an_old_screen_size_is_named_as_the_reason():
    line = '0fbc:err:system:NtUserChangeDisplaySettings Changing L"DISPLAY1" display settings returned -2.'
    lost = session(seconds=6, exit="early", log=advisor.scan_log([line]))
    assert codes(lost, {}, HW) == [("screen_mode", None)]
    assert "screen_mode" not in advisor.scan_log([line.replace("-2", "0")])
