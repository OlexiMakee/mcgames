from gamedeck import sizes


def test_a_game_that_was_here_is_known_exactly(tmp_path):
    class Store:
        def size(self, *a):
            return {"disk": 9, "download": 5, "about": False}

    file, profile = tmp_path / "sizes.json", {"where": "windows"}
    assert sizes.of("k", {}, profile, None, Store(), file)["disk"] == 9
    sizes.remember("k", {"where": "windows", "size": 4}, file)
    sizes.remember("k", {"where": "mac", "size": 0}, file)
    assert sizes.of("k", {}, profile, None, Store(), file)["disk"] == 4
    assert sizes.of("k", {}, {"where": "mac"}, None, Store(), file)["disk"] == 9
