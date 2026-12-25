import json

import pytest

from gamedeck import (
    gog,
    paths,
    sizes,
)


def gog_copy(folder, game, root=None, **k):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ("goggame-%s.info" % game)).write_text(
        "\ufeff" + json.dumps({"gameId": game, "rootGameId": root or game, "name": "G" + game, **k}), "utf-8"
    )


def test_gog_copies_are_found_whoever_installed_them(tmp_path, monkeypatch):
    monkeypatch.setattr(gog, "GOG_MAC", tmp_path / "mac")
    task = [
        {"type": "URLTask", "link": "x"},
        {"type": "FileTask", "isPrimary": True, "path": "bin\\g.exe", "arguments": '-a "b c"', "workingDir": "bin"},
    ]
    ours = tmp_path / paths.GOG_IN_BOTTLE
    gog_copy(ours / "One", "1", playTasks=task)
    gog_copy(ours / "One", "2", root="1")
    gog_copy(ours / "Half", "3")
    (ours / "Half/.gogdl-resume").write_text("x")
    gog_copy(tmp_path / paths.GOG_GALAXY_GAMES[0] / "Four", "4")
    gog_copy(tmp_path / "mac/Five.app/Contents/Resources", "5")
    gog_copy(tmp_path / "mac/Six/Six.app/Contents/Resources", "6")
    got = gog.installed(tmp_path)
    assert {k: v["where"] for k, v in got.items()} == {"1": "windows", "4": "windows", "5": "mac", "6": "mac"}
    assert (got["1"]["exe"], got["1"]["args"], got["1"]["folder"]) == ("bin/g.exe", ["-a", "b c"], "bin")
    assert (
        gog.interrupted(tmp_path, {"percent": 40.0})
        and not gog.interrupted(tmp_path, {"percent": 100.0})
        and not gog.interrupted(tmp_path, {})
        and gog.mac_app(got["6"]["dir"]).name == "Six.app"
        and gog.mac_app(got["5"]["dir"]).name == "Five.app"
    )


def test_gog_sign_in_takes_the_whole_address():
    code = "Ab-_" * 20
    assert (
        gog.code_of(" https://embed.gog.com/on_login_success?origin=client&code=%s&x=1 " % code)
        == code
        == gog.code_of(code)
    )
    for bad in ("", "https://www.gog.com/", "a b c"):
        with pytest.raises(ValueError, match="bad_gog_code"):
            gog.code_of(bad)


def test_gog_library_reads_every_page_and_only_its_own_games():
    pages = [
        {
            "items": [{"platform_id": "gog", "external_id": "2"}, {"platform_id": "steam", "external_id": "9"}],
            "next_page_token": "t",
        },
        {"items": [{"platform_id": "gog", "external_id": "1"}]},
    ]
    asked = []
    assert gog.owned_ids(
        {"user_id": "u", "access_token": "x"}, lambda url: asked.append(url) or pages[len(asked) - 1]
    ) == ["1", "2"]
    assert asked[1].endswith("/releases?page_token=t")
    game = {
        "game_type": "game",
        "title": "X",
        "content_system_compatibility": {"windows": True, "osx": False},
        "images": {"logo2x": "//i/x.jpg"},
    }
    assert gog.product(game) == {
        "name": "X",
        "mac": False,
        "windows": True,
        "art": "https://i/x.jpg",
        "page": None,
    } and gog.product({**game, "game_type": "dlc"}) == {"skip": True}


def test_gog_download_numbers(tmp_path):
    log = tmp_path / "gog-1.log"
    log.write_text(
        "[PROGRESS] INFO: = Progress: 12.50 125/1000, Running for: 00:00:10, ETA: 00:01:10\n"
        "[PROGRESS] INFO:  + Download\t- 2.00 MiB/s (raw) / 3.00 MiB/s (decompressed)\n"
    )
    assert gog.progress(log) == {"percent": 12.5, "done": 125, "total": 1000, "eta": 70, "speed": 2097152}

    line = " ".join(gog.install_command("77", False, tmp_path))
    assert gog.installing("x\n%s\ngrep %s download 5 \n" % (line, "gogdl")) == {"77"}


def test_gog_size_and_the_kept_answer(tmp_path):
    d = {
        "size": {
            "*": {"download_size": 1, "disk_size": 2},
            "en-US": {"download_size": 10, "disk_size": 20},
            "fr-FR": {"download_size": 100, "disk_size": 200},
        }
    }
    assert gog.download_size(d, "fr")["disk"] == 202 and gog.download_size(d, "uk")["disk"] == 22

    class Store:
        asked = 0

        def size(self, game, profile, language):
            Store.asked += 1
            if Store.asked > 1:
                raise OSError
            return {"disk": 5}

    ask = lambda now: sizes.of("k", {}, {"where": "windows"}, None, Store(), tmp_path / "s.json", now)
    assert ask(100) == ask(200) == {"disk": 5} and Store.asked == 1
    assert ask(100 + sizes.KEEP * 2) == {"disk": 5} and Store.asked == 2  # No answer: the old one stays.


def test_favourites_of_gog():
    from gamedeck import gog

    tags = [{"id": "9", "name": "FAVORITE"}, {"id": "8", "name": "BACKLOG"}]
    pages = [[{"id": 1, "tags": ["9"]}, {"id": 2, "tags": ["8"]}], [{"id": 3, "tags": ["8", "9"]}]]
    ask = lambda url: {"tags": tags, "products": pages[int(url[-1]) - 1], "totalPages": 2}
    assert gog.tagged(ask) == {"1", "3"}
    assert gog.tagged(lambda url: {"tags": [], "products": [], "totalPages": 1}) == set()


def test_settings_that_only_the_installer_copies(tmp_path):
    inside = tmp_path / "gog-support/1207659142/app"
    (inside / "dragon").mkdir(parents=True)
    (inside / "dosbox_game.conf").write_text("[sdl]")
    (inside / "dragon/SW.CFG").write_text("new")
    (tmp_path / "dragon").mkdir()
    (tmp_path / "dragon/SW.CFG").write_text("the person's")
    assert gog.complete(tmp_path) == 1 and gog.complete(tmp_path) == 0
    assert (tmp_path / "dosbox_game.conf").read_text() == "[sdl]"
    assert (tmp_path / "dragon/SW.CFG").read_text() == "the person's"
