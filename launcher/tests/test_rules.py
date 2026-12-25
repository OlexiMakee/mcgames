import json

import pytest
from helpers import HW, M4, played

from gamedeck import (
    compat,
    pe,
    rules,
)

NONE = {"whisky": None, "bridgeplay": None, "pcgw": None, "agw": None, "highball": None}


WIN = {"name": "X", "mac": False}


def pcgw(**k):
    return {"d3d": [], "opengl": False, "vulkan": False, "anticheat": [], **k}


def report(**k):
    return {
        "method": "crossover",
        "backend": "DXMT",
        "rating": "VERY GOOD",
        "chip": "M4 BASE",
        "graphics": "HIGH",
        "fps": 60,
        **k,
    }


def trial(name, rating=None, problems=(), level="medium", avg=60, low=55, cap=None, exit="normal"):
    seg = {
        "level": level,
        "resolution": None,
        "fps_cap": cap,
        "fps_avg": avg,
        "fps_low": low,
        "fps_samples": 500,
        "gpu": 90,
    }
    s = {
        "where": "windows",
        "exit": exit,
        "seconds": 900,
        "log": {},
        "settings": {"graphicsBackend": name, "level": level},
        "summary": {**seg, "by_settings": [seg]},
    }
    return {**s, "feedback": {"rating": rating, "problems": list(problems)}} if rating else s


@pytest.mark.parametrize(
    "api,backend,reason",
    [
        (pcgw(d3d=[11]), "dxmt", "d3d11_metal"),
        (pcgw(d3d=[9, 11]), "dxmt", "d3d11_metal"),
        (pcgw(d3d=[12]), None, "d3d12_needs_gptk"),
        (pcgw(d3d=[9]), "wined3d", "old_d3d"),
        (pcgw(vulkan=True), None, "vulkan_opengl"),
        (None, None, "no_api_data"),
    ],
)
def test_backend_table(api, backend, reason):
    p = rules.profile(WIN, {**NONE, "pcgw": api}, HW)
    assert p["settings"].get("graphicsBackend") == backend and reason in p["reasons"]
    assert p["settings"].get("dxvk", False) == (backend == "dxvk")


def test_proven_beats_rules_and_user_beats_proven():
    ev, cur = {**NONE, "pcgw": pcgw(d3d=[11])}, {"proven": {"graphicsBackend": "dxvk"}}
    assert rules.profile(WIN, ev, HW, cur)["settings"] == {"graphicsBackend": "dxvk", "dxvk": True}
    p = rules.profile(WIN, ev, HW, cur, user={"settings": {"graphicsBackend": "dxmt"}})
    assert p["settings"] == {"graphicsBackend": "dxmt", "dxvk": False}


def test_mac_build_and_32bit():
    g = {"name": "X", "mac": True}
    assert rules.profile(g, NONE, HW)["verdict"] == "native"
    assert rules.profile(g, {**NONE, "pcgw": pcgw(mac32="true", mac64="false")}, HW)["where"] == "windows"


def test_kernel_anticheat_is_never_good():
    ev = {**NONE, "pcgw": pcgw(d3d=[11], anticheat=["BattlEye"]), "agw": {"crossover": "perfect", "wine": "perfect"}}
    assert rules.profile(WIN, ev, HW)["verdict"] == "issues"


def test_profile_is_deterministic():
    ev = {**NONE, "pcgw": pcgw(d3d=[11])}
    assert len({json.dumps(rules.profile(WIN, ev, HW), sort_keys=True) for _ in range(20)}) == 1


def test_player_reports_choose_backend_and_level():
    ev = {**NONE, "pcgw": pcgw(d3d=[11]), "players": [report(backend="DXVK"), report(rating="PLAYABLE", chip="M1 PRO")]}
    p = rules.profile(WIN, ev, M4)
    assert p["settings"]["graphicsBackend"] == "dxvk" and "players" in p["reasons"] and p["level"] == "high"
    only12 = {**ev, "pcgw": pcgw(d3d=[12])}
    assert rules.profile(WIN, only12, M4)["verdict"] == "setup"
    faster = {**ev, "players": [report(chip="M4 MAX")]}
    assert rules.profile(WIN, faster, M4)["level"] == "medium"


def test_report_from_the_same_chip_decides():
    r = [report(backend="DXVK", rating="EXCELLENT", chip=c) for c in ("M3 BASE", "M4 PRO", "M3 PRO")] + [report()]
    assert (
        rules.profile(WIN, {**NONE, "pcgw": pcgw(d3d=[11]), "players": r}, M4)["settings"]["graphicsBackend"] == "dxmt"
    )


def test_score_follows_logs_and_feedback():
    ev = {**NONE, "pcgw": pcgw(d3d=[11]), "players": [report()]}

    def run(*own):
        p = rules.profile(WIN, ev, M4, own=own)
        return p["score"], p["verdict"]

    assert run() == (85, "good")
    slow = run(played(fps_avg=20, fps_low=15))
    assert slow[0] < 60 and slow[1] == "issues"
    assert run(played("bad"))[1] == "bad"
    assert run(played("bad"), played("good"))[1] == "works"
    # Sessions with another translator say nothing about the current one.
    assert run(played("bad", backend="wined3d")) == (85, "good")


def test_good_feedback_keeps_the_translator():
    ev = {**NONE, "pcgw": pcgw(d3d=[11])}
    assert rules.profile(WIN, ev, M4, own=[played("good", backend="dxvk")])["settings"]["graphicsBackend"] == "dxvk"


def test_mac_game_ignores_windows_ratings():
    ev = {
        **NONE,
        "whisky": {"rating": "broken", "variants": [{}]},
        "players": [report(rating="UNPLAYABLE"), report(method="native")],
    }
    p = rules.profile({"name": "X", "mac": True}, ev, M4)
    assert p["score"] == 85 and p["todo"] == [] and p["settings"] == {}


def test_the_chosen_branch_stays_with_directx12_too():
    ev, cur = {**NONE, "pcgw": pcgw(d3d=[12])}, {"branch": "next-gen", "d3d": [11, 12], "args": ["--x"]}
    full = {**M4, "backends": {**M4["backends"], "d3dMetal": True}}
    for hw in (M4, full):
        p = rules.profile(WIN, ev, hw, cur)
        assert p["branch"] == "next-gen" and p["args"] == ["--x"] and p["settings"]["graphicsBackend"] == "dxmt"


def test_a_new_block_outweighs_old_good_reports():
    ev = {**NONE, "pcgw": pcgw(d3d=[11]), "players": [report(rating="EXCELLENT")] * 5}
    assert rules.profile(WIN, ev, M4)["verdict"] != "anticheat"
    assert rules.profile(WIN, {**ev, "hand": {"value": "unplayable", "blocked": True}}, M4)["verdict"] == "anticheat"


def test_a_described_test_picks_the_translator_that_is_here():
    ev, cur = {**NONE, "pcgw": pcgw(d3d=[11])}, {"hint": {"graphicsBackend": "d3dMetal"}}
    full = {**M4, "backends": {**M4["backends"], "d3dMetal": True}}
    assert rules.profile(WIN, ev, full, cur)["settings"]["graphicsBackend"] == "d3dMetal"
    assert rules.profile(WIN, ev, M4, cur)["settings"]["graphicsBackend"] == "dxmt"


def test_unreal_gets_dx11_argument():
    ev = {**NONE, "pcgw": pcgw(d3d=[11, 12])}
    assert rules.profile(WIN, ev, M4, engine="unreal")["args"] == ["-dx11"]
    assert rules.profile(WIN, ev, M4)["args"] == []


def test_extra_launchers_follow_the_store():
    t = (
        "{{Availability/row| Steam | 1 | Steam, Uplay | x | | Windows }}\n"
        "{{Availability/row| Epic Games Store | y | DRM-free | | | Windows }}"
    )
    assert compat.parse_apps(t) == {"steam": ["ubisoft"], "epic": []}
    ev = {**NONE, "pcgw": pcgw(d3d=[11], apps={"steam": ["ea"]})}
    assert rules.profile({**WIN, "store": "steam"}, ev, M4)["todo"] == ["app:ea"]


def test_reports_with_a_missing_translator_count_less():
    r = [report(backend="D3D_METAL", rating="EXCELLENT") for _ in range(3)] + [
        report(backend="DXMT", rating="PLAYABLE")
    ]
    p = rules.profile(WIN, {**NONE, "pcgw": pcgw(d3d=[11]), "players": r}, M4)
    assert p["score"] < 80 and "gptk_optional" in p["todo"]
    # A test with this very game says more than the reports, in both directions.
    ev = {**NONE, "pcgw": pcgw(d3d=[11])}
    tested = lambda name: {"proven": {"graphicsBackend": name}}
    assert "gptk_optional" in rules.profile(WIN, ev, M4, tested("d3dMetal"))["todo"]
    assert rules.profile(WIN, {**ev, "players": r}, M4, tested("dxmt"))["todo"] == []


def test_a_steady_limit_scores_well():
    s = {
        "exit": "normal",
        "seconds": 600,
        "log": {},
        "summary": {"fps_samples": 500, "fps_avg": 30, "fps_low": 29, "fps_cap": 30},
    }
    assert rules.session_value(s) == 90
    s["summary"].update(fps_cap=None, fps_low=22)
    assert rules.session_value(s) == 60


def test_recommended_translator_starts_from_the_network_and_follows_tests():
    ev = {**NONE, "pcgw": pcgw(d3d=[11])}
    rec = lambda *own, hw=HW, e=ev: tuple(rules.profile(WIN, e, hw, own=own)["recommended"].values())
    assert rec() == ("dxmt", "web")
    assert rec(trial("dxvk")) == ("dxvk", "tests")
    assert rec(trial("dxmt", "bad", ["glitches"])) == ("dxvk", "web")
    assert rec(trial("dxmt", "bad", ["controller"])) == ("dxmt", "web")
    assert rec(trial("dxmt", "good"), trial("dxmt", exit="early")) == ("dxvk", "web")
    assert rec(trial("dxmt", exit="early"), trial("dxmt", "good")) == ("dxmt", "tests")
    d12 = {"backends": {**HW["backends"], "d3dMetal": True}}
    assert rec(trial("d3dMetal", exit="early"), hw=d12, e={**NONE, "pcgw": pcgw(d3d=[12])}) == ("d3dMetal", "web")


def test_recommended_level_follows_tests():
    t = rules.tested_level
    assert t([], "medium") == ("medium", False)
    assert t([trial("dxmt", avg=30, low=29, cap=30)], "medium") == ("medium", True)
    assert t([trial("dxmt", level="high", avg=50, low=42)], "medium") == ("high", True)
    assert t([trial("dxmt", avg=22, low=15)], "medium") == ("low", True)
    assert t([trial("dxmt", level="low")], "medium") == ("medium", False)
    assert t([trial("dxmt", avg=22, low=15), trial("dxmt", avg=45, low=40)], "medium") == ("medium", True)


def test_rockstar_games_keep_dxmt_even_after_a_failure():
    ev = {**NONE, "pcgw": pcgw(d3d=[11], apps={"epic": ["rockstar"]})}
    own = [
        {
            "where": "windows",
            "exit": "early",
            "log": {"crash": {}},
            "seconds": 70,
            "settings": {"graphicsBackend": "dxmt"},
            "summary": {"fps_samples": 5},
        }
    ]
    p = rules.profile({"store": "epic", "mac": False}, ev, HW, own=own)
    assert p["settings"]["graphicsBackend"] == "dxmt"


def test_rockstar_game_keeps_dxmt_whatever_was_picked():
    ev = {**NONE, "pcgw": {**pcgw(d3d=[11]), "apps": {"epic": ["rockstar"]}}}
    p = rules.profile(
        {"store": "epic"}, ev, HW, installed={"where": "windows"}, user={"settings": {"graphicsBackend": "wined3d"}}
    )
    assert p["locked"] and p["settings"]["graphicsBackend"] == "dxmt"


def test_not_working_is_said_only_after_own_tests():
    """Strangers' failures make a game unlikely; one success of anybody makes it possible."""
    v = lambda **ev: rules.profile(WIN, {**NONE, **ev}, M4)["verdict"]
    dx11 = {"d3d": [11], "anticheat": []}
    failed = {"crossover": "unplayable", "wine": "unplayable"}
    fine = {"value": "playable", "renderer": "dxmt", "blocked": False}
    broken = {"rating": "broken", "variants": [{"settings": {}}]}
    assert v(pcgw=dx11, agw=failed) == v(pcgw=dx11, whisky=broken) == "unknown"  # One failed attempt.
    assert v(pcgw=dx11, agw=failed, whisky=broken) == "unlikely"
    assert v(pcgw=dx11, agw=failed, highball=fine) == "issues"
    assert v(pcgw=dx11) == "unknown"
    ac = {**dx11, "anticheat": ["BattlEye"]}
    assert (
        v(pcgw=ac)
        == v(pcgw=ac, agw=failed)
        == v(highball={"value": None, "renderer": None, "blocked": True})
        == "anticheat"
    )
    assert v(pcgw=ac, highball=fine) == "issues"


def test_player_moves_a_game_to_another_category():
    ev = {**NONE, "pcgw": {"d3d": [11], "anticheat": []}}
    p = rules.profile(WIN, ev, M4, user={"category": "works"})
    assert (p["verdict"], p["auto"]) == ("works", "unknown")
    assert rules.profile(WIN, ev, M4, user={"category": None})["verdict"] == "unknown"
    assert rules.profile({**WIN, "mac": True}, ev, M4, user={"category": "bad"})["verdict"] == "native"


def test_32bit_game_never_gets_d3dmetal(tmp_path):
    mac = {**M4, "backends": {**M4["backends"], "d3dMetal": True}}
    wiki = {"d3d": [11], "anticheat": [], "win32": "true", "win64": "false"}
    ev = {
        **NONE,
        "pcgw": wiki,
        "players": [
            {
                "method": "crossover",
                "backend": "D3D_METAL",
                "rating": "EXCELLENT",
                "chip": "M4 BASE",
                "graphics": None,
                "fps": 60,
            }
        ],
    }
    p = rules.profile(WIN, ev, mac, user={"settings": {"graphicsBackend": "d3dMetal"}})
    assert p["bits32"] and p["settings"]["graphicsBackend"] == "dxmt"
    # The installed program knows better than the wiki.
    assert (
        rules.profile(WIN, ev, mac, installed={"where": "windows", "bits": 64})["settings"]["graphicsBackend"]
        == "d3dMetal"
    )
    assert rules.only_32bit({"pcgw": {"win32": "true", "win64": "true"}}) is False and rules.only_32bit(NONE) is None
    for machine, bits in ((0x14C, 32), (0x8664, 64)):
        exe = tmp_path / "a.exe"
        exe.write_bytes(
            b"MZ".ljust(0x3C, b"\0") + (0x40).to_bytes(4, "little") + b"PE\0\0" + machine.to_bytes(2, "little")
        )
        assert pe.bits(exe) == bits
    assert pe.bits(tmp_path / "none.exe") is None


def test_directx9_game_uses_the_only_translator_there_is():
    ev = {**NONE, "pcgw": pcgw(d3d=[9]), "players": [report(backend="DXVK")]}
    p = rules.profile(WIN, ev, M4, user={"settings": {"graphicsBackend": "dxvk"}})
    assert p["settings"] == {"graphicsBackend": "wined3d", "dxvk": False} and p["locked"]
    both = {**ev, "pcgw": pcgw(d3d=[9, 11])}
    assert rules.profile(WIN, both, M4)["settings"]["graphicsBackend"] == "dxvk"


def test_marks_of_a_card_come_from_data():
    ev = {**NONE, "pcgw": pcgw(d3d=[11], apps={"steam": ["ubisoft"], "epic": ["rockstar"]})}
    marks = lambda game, ev=ev: rules.profile(game, ev, HW)["marks"]
    assert marks({"name": "X", "mac": True, "store": "steam"}) == ["mac", "steam"]
    assert marks({**WIN, "store": "steam"}) == ["windows", "steam", "ubisoft"]
    assert marks({**WIN, "store": "epic"}) == ["windows", "epic", "rockstar"]
    # Epic names the launcher itself, also for a game without a wiki page, and it is not shown twice.
    p = rules.profile({**WIN, "store": "epic", "launchers": ["ubisoft"]}, NONE, HW)
    assert p["marks"] == ["windows", "epic", "ubisoft"] and p["todo"] == ["app:ubisoft"]
    assert marks({**WIN, "store": "epic", "launchers": ["rockstar"]}) == ["windows", "epic", "rockstar"]


def test_only_riots_own_vanguard_is_an_anticheat():
    from gamedeck import compat

    assert compat.parse_pcgw("The Vanguard edition adds a sword.")["anticheat"] == []
    assert compat.parse_pcgw("Needs [[Riot Vanguard]].")["anticheat"] == ["Riot Vanguard"]


def test_the_program_says_its_directx_when_the_wiki_does_not():
    here = {"where": "windows", "ready": True, "bits": 64, "own_d3d": [11]}
    asked = lambda ev: rules.profile(WIN, {**NONE, **ev}, HW, None, here)["settings"].get("graphicsBackend")
    assert asked({}) == "dxmt"
    assert asked({"pcgw": pcgw(d3d=[9])}) == "wined3d"
