from gamedeck import compat


def test_wiki_parsing():
    t = (
        "{{API\n|direct3d versions      = 9.0c, 11\n|opengl versions = \n|macos intel 32-bit app = true\n}}\n"
        "Easy Anti-Cheat"
    )
    p = compat.parse_pcgw(t)
    assert p["d3d"] == [9, 11] and not p["opengl"] and p["mac32"] == "true" and p["anticheat"] == ["Easy Anti-Cheat"]
    assert compat.title_variants("DARK SOULS™: REMASTERED")[:3] == [
        "DARK SOULS: REMASTERED",
        "Dark Souls: Remastered",
        "Dark Souls Remastered",
    ]


def test_player_page_parsing():
    card = (
        'data-slot="card" ><p>CrossOver</p><span data-slot="badge" class="a">DXVK</span><span '
        'data-slot="badge">VERY GOOD</span>'
        "<dt>Graphics:</dt><dd>HIGH</dd><dt>FPS:</dt><dd>45</dd><dt>Chip:</dt><dd>M4<!-- --> <!-- -->BASE</dd>"
    )
    r = compat.parse_players("<div " + card)[0]
    assert (r["method"], r["backend"], r["rating"], r["fps"], r["chip"]) == (
        "crossover",
        "DXVK",
        "VERY GOOD",
        45,
        "M4 BASE",
    )


def test_highball_notes_are_read_by_their_first_statement():
    f = lambda note, status="community": compat.highball_value({"status": status, "notes": note})
    assert f("Reported perfect on DXMT after 11 minutes.") == "perfect"
    assert f("Does not start. Among Us, which works, loads the same library.") == "unplayable"
    assert f("The game refuses to start without AVX, so the recipe adds it. Playable at 40 fps.") == "playable"
    assert f("A 2009 game.") is None and f("works", "blocked-anticheat") is None


def test_epic_copy_finds_reports_by_its_steam_number():
    assert compat.parse_pcgw("{{Infobox game\n|steam appid  = 1174180\n}}")["steam"] == 1174180
    assert compat.parse_pcgw("{{Infobox game\n|steam appid  = \n}}")["steam"] is None
