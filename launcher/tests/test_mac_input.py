import plistlib
import subprocess

from gamedeck import choices, mac_input, vibration

KEY = "steam:367520"
PAD = [{"name": "DualSense Wireless Controller", "cable": False}]


def test_a_mac_game_gets_its_controller_settings_once(monkeypatch, tmp_path):
    """The real `defaults`, on a domain that is a file of this test."""
    path = tmp_path / "game.plist"
    recipe = {
        "domain": str(path.with_suffix("")),
        "keys": {"NativeInput": [0, 1], "AppleMFi": [0, 1]},
        "controller": "DualSense",
    }
    monkeypatch.setattr(mac_input.recipes, "of", lambda table, key: recipe if key == KEY else {})
    monkeypatch.setattr(mac_input, "file", lambda r: path)
    monkeypatch.setattr(mac_input, "event", lambda *a, **k: None)
    real = subprocess.run
    monkeypatch.setattr(mac_input.subprocess, "run", lambda cmd, **k: real(cmd, **k))
    values = lambda: {k: mac_input.read(recipe)[k] for k in recipe["keys"]}

    assert vibration.state(KEY, None) is None  # Never started: no settings to change
    mac_input.first_time(KEY, PAD)
    assert not path.exists()

    path.write_bytes(plistlib.dumps({"NativeInput": 0, "AppleMFi": 1, "save": "mine"}))
    mac_input.first_time(KEY, [{"name": "Xbox Wireless Controller"}])
    assert values() == {"NativeInput": 0, "AppleMFi": 1}
    mac_input.first_time(KEY, PAD)
    assert vibration.state(KEY, None) is True
    vibration.switch(KEY, None, False)
    assert values() == {"NativeInput": 0, "AppleMFi": 1}  # As it was before, not all off
    mac_input.first_time(KEY, PAD)
    assert vibration.state(KEY, None) is False  # The person's choice stays
    assert plistlib.loads(path.read_bytes())["save"] == "mine"
    choices.save(KEY, input_done=None, input_before=None)


def test_the_shipped_recipe_is_whole():
    r = mac_input.recipe(KEY)
    assert r["controller"] and all(len(v) == 2 for v in r["keys"].values())
    assert mac_input.recipe("steam:570940") is None
