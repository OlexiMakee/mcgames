from gamedeck import service, steam


def test_steam_playtime():
    t = '"UserLocalConfigStore" { "Software" { "apps" { "10" { "Playtime" "90" "x" { "y" "1" } } "20" { } } } }'
    assert steam.playtime(t) == {10: (90, 0), 20: (0, 0)}


def test_steam_manifest():
    t = steam.manifest(5, 'A "B"', "A", "old")
    assert '"BetaKey"\t\t"old"' in t and '"A \\"B\\""' in t and t.count("{") == t.count("}")


def test_steam_is_ready_only_after_its_own_start(tmp_path):
    log = tmp_path / "console_log.txt"
    assert not steam.is_ready(log, 0)
    log.write_text("System startup time: 12 seconds\n" * 9)
    size = log.stat().st_size
    assert not steam.is_ready(log, size)
    with log.open("a") as f:
        f.write("System startup time: 11 seconds\n")
    assert steam.is_ready(log, size)
    log.write_text("System startup time: 10 seconds\n")
    assert steam.is_ready(log, size)


def test_last_start_comes_from_steam_or_from_our_own_history():
    t = '"Software"\n{\n"apps"\n{\n"10"\n{\n"LastPlayed"\t\t"500"\n"Playtime"\t\t"90"\n}\n}\n}'
    assert steam.playtime(t) == {10: (90, 500)}
    assert service.played_at({"played_at": 500}, [{"start": 700}]) == 700
    assert service.played_at({"played_at": 500}, []) == 500
    assert service.played_at({}, []) == 0


def test_cover_address_with_a_hash():
    from gamedeck import steam

    a = {"asset_url_format": "steam/apps/7/${FILENAME}?t=1", "header": "ab12/header.jpg"}
    assert steam.picture(a) == "https://shared.steamstatic.com/store_item_assets/steam/apps/7/ab12/header.jpg?t=1"
    assert steam.picture({}) == ""


def test_steam_size_counts_only_what_this_system_gets():
    part = lambda n, **c: {"config": c, "manifests": {"public": {"size": str(n), "download": str(n // 2)}}}
    app = {
        "depots": {
            "1": part(100),
            "2": part(10, oslist="windows"),
            "3": part(20, oslist="macos"),
            "4": part(1, language="french"),
            "5": part(2, language="english"),
            "6": {**part(500), "dlcappid": "9"},
            "7": {**part(500), "sharedinstall": "1"},
            "8": part(500, osarch="32"),
            "branches": {"public": {}},
            "baselanguages": "",
        }
    }
    assert steam.depots_size(app, False, "english") == {"disk": 112, "download": 56, "about": False, "most": False}
    assert steam.depots_size(app, True, "french")["disk"] == 121
    assert steam.depots_size({}, False, "english") is None
    shop = {"pc_requirements": {"minimum": "<strong>Storage:</strong> 50 GB available space"}, "mac_requirements": []}
    assert (
        steam.shop_size(shop, False) == {"disk": 50 * 10**9, "download": None, "about": True}
        and steam.shop_size(shop, True) is None
    )


def test_a_part_that_may_be_a_copy_of_another_is_said_so():
    def part(gigabytes, **config):
        return {"config": config, "manifests": {"public": {"size": gigabytes * 1e9, "download": 1}}}

    portal = {"depots": {"401": part(4.18), "402": part(0.16, oslist="windows"), "409": part(3.85)}}
    assert steam.depots_size(portal, False, "english")["most"]
    voices = {"depots": {"1": part(30), "2": part(4, language="english"), "3": part(4.1)}}
    assert not steam.depots_size(voices, False, "english")["most"]
