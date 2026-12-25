from gamedeck import dosbox

CONF = "[sdl]\r\nfullscreen=true\r\nfullresolution=original\r\noutput=overlay\r\n# caf\xe9\r\n[autoexec]\r\nsw.exe\r\n"


def test_a_dos_game_draws_with_opengl_at_the_size_of_the_screen(tmp_path):
    (tmp_path / "DOSBOX").mkdir()
    conf = tmp_path / "dosbox_game.conf"
    conf.write_bytes(CONF.encode("latin-1"))
    assert dosbox.prepare(tmp_path) == 0  # No DOSBox here: another program's file.
    (tmp_path / "DOSBOX/DOSBox.exe").touch()
    assert dosbox.prepare(tmp_path) == 1
    want = CONF.replace("original", "desktop").replace("overlay", "opengl")
    assert conf.read_bytes().decode("latin-1") == want
    assert dosbox.prepare(tmp_path) == 0


def test_a_choice_that_works_stays():
    text = "output=surface\nfullresolution=1280x800\n"
    assert dosbox.fit(text) == text
    assert dosbox.fit("fullresolution = 0x0\noutput = ddraw\n") == "fullresolution = desktop\noutput = opengl\n"
    filters = "output=ddraw\nscaler=%s\n"
    assert "scaler=normal2x" in dosbox.fit(filters % "super2xsai")
    assert "scaler=normal3x" in dosbox.fit(filters % "normal3x") and "scaler=none" in dosbox.fit(filters % "none")
