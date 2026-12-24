from gamedeck import windows_input

KEY = "steam:33230"
PAD = [{"name": "DualSense Wireless Controller", "cable": False}]
INI = "[Input]\r\nSelectedInput=KeyboardMouse2\r\nHighProfileToggle=0\r\n[KeyboardMouse2]\r\nButton1=57\r\n"


def test_an_old_game_gets_the_buttons_and_uses_the_controller(monkeypatch, tmp_path):
    saved = {}
    monkeypatch.setattr(windows_input.choices, "of", lambda key: saved)
    monkeypatch.setattr(windows_input.choices, "save", lambda key, **c: saved.update(c))
    monkeypatch.setattr(windows_input, "event", lambda *a, **k: None)
    monkeypatch.setattr(windows_input.graphics.files, "backup", lambda p: None)
    recipe = windows_input.recipes.of("controller", KEY)
    path = tmp_path / recipe["file"]
    go = lambda pads=PAD: windows_input.prepare(KEY, tmp_path, pads)
    now = lambda section: windows_input.values(path.read_bytes().decode(), section)
    chosen = lambda: now("Input")["SelectedInput"]

    assert not go()  # The game has not run yet and has no file.
    path.parent.mkdir(parents=True)
    path.write_bytes(INI.encode())
    assert not go([]) and chosen() == "KeyboardMouse2"
    assert go() and chosen() == "Wireless Controller"
    assert now("Wireless Controller") == recipe["bindings"] and now("KeyboardMouse2") == {"Button1": "57"}
    assert b"HighProfileToggle=0\r\n" in path.read_bytes()
    assert not go()

    by_hand = path.read_bytes().replace(b"SelectedInput=Wireless Controller", b"SelectedInput=KeyboardMouse2")
    path.write_bytes(by_hand.replace(b"Button2=2", b"Button2=3"))
    assert not go() and chosen() == "KeyboardMouse2"  # Chosen with the controller there: the person's own
    go([])
    assert go() and chosen() == "Wireless Controller"  # Without it the game had fallen back.
    assert now("Wireless Controller")["Button2"] == "3"  # Buttons changed in the game stay.
