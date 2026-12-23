import uuid

import pytest

from gamedeck import choices, engine, sound
from gamedeck.store import set_config

SPEAKERS = {"id": "BuiltInSpeakerDevice", "name": "Speakers", "output": True, "input": False, "main_output": True}
TV = {"id": "tv-1", "name": "TV", "output": True, "input": False, "main_output": False}
NUMBER = uuid.UUID("691B5B56-193F-4274-8F6F-EB5D8ED2B243")
REGISTRY = (
    "WINE REGISTRY Version 2\n\n[%s] 17\n%s\n[%s\\\\devices\\\\0,BuiltInSpeakerDevice] 17\n"
    '"guid"=hex:56,5b,1b,69,3f,19,74,42,8f,6f,eb,5d,8e,d2,b2,43\n\n'
)


@pytest.fixture
def mac(monkeypatch, tmp_path):
    """A Mac with speakers and a TV; what is written to the registry is collected."""
    calls = []
    monkeypatch.setattr(sound, "devices", lambda max_age=5: [SPEAKERS, TV])
    monkeypatch.setattr(sound, "_written", {})
    monkeypatch.setattr(sound, "_numbers", {})
    monkeypatch.setattr(engine, "folder", lambda: tmp_path)
    monkeypatch.setattr(engine, "run", lambda *a, **k: calls.append(a[1:]))
    monkeypatch.setattr(choices, "of", lambda key: choices_of.get(key, {}))
    choices_of = {}
    (tmp_path / "user.reg").write_text(REGISTRY % (sound.SECTION, "", sound.SECTION))
    yield calls, choices_of, tmp_path / "user.reg"
    set_config(sound_output=None, sound_input=None)


def test_nothing_is_written_while_games_follow_macos(mac):
    sound.write("g")
    assert mac[0] == []


def test_the_chosen_device_is_named_by_the_number_that_wine_gave_it(mac):
    set_config(sound_output=sound.known("output", SPEAKERS["id"]))
    sound.write("g")
    assert [c[:4] + c[5:] for c in mac[0]] == [
        ("add", sound.KEY, "/v", "DefaultOutput", "{0.0.0.00000000}.{%s}" % str(NUMBER).upper(), "/f")
    ]


def test_a_device_new_to_wine_gets_a_number_first_and_keeps_it(mac):
    calls, own, _ = mac
    own["g"] = {"sound_output": sound.known("output", "tv-1")}
    sound.write("g")
    sound.write("g")
    number = uuid.UUID(bytes_le=bytes.fromhex(calls[0][7]))
    assert calls[0][1].endswith(r"\devices\0,tv-1") and len(calls) == 3
    assert calls[1] == calls[2] and str(number).upper() in calls[1][5]


def test_the_choice_is_taken_back_for_a_game_that_follows_macos_and_for_a_device_that_is_away(mac):
    calls, own, registry = mac
    set_config(sound_output={"id": "gone", "name": "Headphones"})
    registry.write_text(REGISTRY % (sound.SECTION, '"DefaultOutput"="{0.0.0.00000000}.{1}"\n', sound.SECTION))
    assert sound.missing() == ["Headphones"]
    sound.write("g")
    assert calls == [("delete", sound.KEY, "/v", "DefaultOutput", "/f")]
    own["g"] = {"sound_output": "auto"}
    assert sound.chosen("output", "g") is None and sound.missing("g") == []


def test_only_a_connected_device_of_the_right_kind_can_be_chosen(mac):
    for kind, device in (("output", "gone"), ("input", "tv-1"), ("video", "tv-1")):
        with pytest.raises(ValueError):
            sound.known(kind, device)
