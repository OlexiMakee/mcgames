from gamedeck import monitor, profiles


def test_installers_and_launchers_are_not_the_game():
    inst = {"steam:1": {"dir": "/x/The Witcher 3", "where": "windows"}}
    base = "C:\\Steam\\common\\The Witcher 3\\"
    row = lambda pid, rel: (pid, 1.0, 100 * pid, base + rel)
    helpers = [row(9, "REDprelauncher.exe"), row(8, "_CommonRedist\\DirectX\\dx.exe"), row(7, "setup_redlauncher.exe")]
    assert monitor.find_game(helpers, inst) is None
    assert monitor.find_game(helpers + [row(2, "bin\\x64\\witcher3.exe")], inst)[1][0] == 2


def test_main_program_of_a_valve_game_is_not_an_editor(tmp_path):
    for name, size in (("hl2.exe", 10), ("bin/hammer.exe", 900), ("bin/vrad.exe", 50)):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_bytes(b"x" * size)
    assert profiles.main_exe(tmp_path).name == "hl2.exe"
    (tmp_path / "bin/x64").mkdir()
    (tmp_path / "bin/x64/witcher3.exe").write_bytes(b"x" * 500)
    assert profiles.main_exe(tmp_path).name == "witcher3.exe"
    noita = tmp_path / "Noita"
    noita.mkdir()
    for name, size in (("noita.exe", 10), ("noita_dev.exe", 20)):
        (noita / name).write_bytes(b"x" * size)
    assert profiles.main_exe(noita).name == "noita.exe"
