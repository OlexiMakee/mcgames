from gamedeck import languages, steam

MANIFEST = steam.manifest(5, "X", "X", "b")


def test_steam_language_is_read_and_replaced_only_in_user_config():
    assert languages.steam_language(MANIFEST) == "english"
    text = MANIFEST.replace('"MountedConfig"\n\t{\n', '"MountedConfig"\n\t{\n\t\t"language"\t\t"english"\n')
    new = languages.set_steam_language(text, "french")
    assert languages.steam_language(new) == "french" and new.count("english") == 1 and '"BetaKey"\t\t"b"' in new
    empty = '"UserConfig"\n\t{\n\t}\n'
    assert languages.steam_language(languages.set_steam_language(empty, "russian")) == "russian"


def test_languages_from_sources_put_main_ones_first():
    row = lambda n, a=False: {"elanguage": n, "supported": True, "full_audio": a}
    found = languages.from_store([row(1), row(26), row(0, True), row(99)])
    assert languages.order(found) == [
        {"id": "english", "audio": True},
        {"id": "ukrainian", "audio": False},
        {"id": "german", "audio": False},
    ]
    wiki = (
        "{{L10n/switch\n |language  = French\n |interface = true\n |audio     = true\n}}\n{{L10n/switch\n"
        " |language  = Russian\n |interface = hackable\n |audio     = false\n}}"
    )
    assert languages.from_wiki(wiki) == {"french": True}


def test_client_language(tmp_path):
    (tmp_path / "user.reg").write_text(
        '[Software\\\\Valve\\\\Other] 1\n"Language"="x"\n\n[Software\\\\Valve\\\\Steamsteamglobal] 1\n'
        '#time=1\n"A"="b"\n"Language"="english"\n\n'
    )
    assert languages.client_language("windows", tmp_path) == "english"
    vdf = '"Steam"\n{\n "x" "0"\n "language"\t\t"ukrainian"\n}\n"Steamsteamglobal"\n{\n "language"\t\t"ukrainian"\n}\n'
    assert languages.set_mac_client_language(vdf, "french").count("french") == 2
