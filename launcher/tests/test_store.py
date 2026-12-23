import pytest

from gamedeck import choices, service, store


def test_torn_jsonl_line(tmp_path):
    p = tmp_path / "a.jsonl"
    p.write_text('{"a":1}\n{"a":')
    assert store.read_jsonl(p) == [{"a": 1}]


def test_overlay_choice_of_a_game_beats_the_common_one(tmp_path, monkeypatch):
    monkeypatch.setattr(choices, "FILE", tmp_path / "u.json")
    monkeypatch.setattr(choices, "config", lambda: {"overlay": True})
    choices.set_overlay("a", False)
    assert (choices.overlay_on("a"), choices.overlay_on("b"), choices.overlay_on()) == (False, True, True)
    choices.set_overlay("a", True)
    assert choices.of("a")["overlay"] is None


def test_same_as_macos_remembers_the_last_light_and_dark_theme(tmp_path, monkeypatch):
    from gamedeck import store

    monkeypatch.setattr(store, "DATA", tmp_path)
    for name in ("light-warm", "black", "auto"):
        service.change_config(theme=name)
    c = store.config()
    assert (c["theme"], c["theme_light"], c["theme_dark"]) == ("auto", "light-warm", "black")
    for bad in ({"theme": "pink"}, {"theme_dark": "light"}, {"sidebar": "x"}):
        with pytest.raises(ValueError):
            service.change_config(**bad)


def test_support_page_takes_only_web_links(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "RECIPES", tmp_path)
    (tmp_path / "support.json").write_text(
        '{"links": [{"name": "a", "url": "javascript:1"}, {"name": "b", "url": "https://x"}], "wallets": '
        '[{"name": "c"}]}'
    )
    got = service.support()
    assert [x["name"] for x in got["links"]] == ["b"] and got["wallets"] == []
