import pytest

from gamedeck import remote


def test_a_windows_game_is_told_from_the_stores_and_from_windows_itself():
    row = lambda pid, path: (pid, 0, 1, path)
    rows = [
        row(1, r"C:\Program Files (x86)\Steam\steam.exe"),
        row(2, r"C:\Program Files (x86)\Steam\steamapps\common\Game\game.exe"),
        row(3, r"C:\windows\system32\services.exe"),
        row(4, r"D:\Old\setup\doom.exe"),
        row(5, r"C:\Program Files\Epic Games\Launcher\Portal\Binaries\Win64\EpicGamesLauncher.exe"),
        row(6, "/Applications/VLC.app/Contents/MacOS/VLC"),
    ]
    assert remote.strangers(rows) == [2, 4]


def test_only_known_states_are_told():
    r = remote.Remote()
    r.tell("game")
    assert r.status == "game"
    with pytest.raises(ValueError):
        r.tell("broken")
