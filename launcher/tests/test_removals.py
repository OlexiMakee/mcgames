"""A removal is shown from the click until the game is gone, also while Steam waits for the person."""

from gamedeck import removals


def follow(monkeypatch, open_windows):
    monkeypatch.setattr(removals, "questions", lambda side, rows, max_age=0: set(open_windows))
    r = removals.Removals()
    r.ask("steam:1", "windows", {"9"}, now=100)
    return r


def test_steams_question_is_followed(monkeypatch):
    seen, here = {"9"}, {"steam:1": {}}
    r = follow(monkeypatch, seen)
    assert r.state([], here, 102) == {"steam:1": "works"}  # Told, its window is not there yet
    seen.add("20")
    assert r.state([], here, 1000) == {"steam:1": "asks"}
    seen.discard("20")
    assert r.state([], here, 1002) == {"steam:1": "works"}  # Answered: Steam deletes
    assert r.state([], {}, 1004) == {} and r.now == {}


def test_a_no_ends_it_and_so_does_silence(monkeypatch):
    seen, here = {"9", "20"}, {"steam:1": {}}
    r = follow(monkeypatch, seen)
    assert r.state([], here, 102)["steam:1"] == "asks"
    seen.clear()
    assert r.state([], here, 104) and not r.state([], here, 104 + removals.AFTER_ANSWER + 1)
    r = follow(monkeypatch, {"9"})
    assert r.state([], here, 101) and not r.state([], here, 101 + removals.NO_QUESTION)


def test_removals_of_mcgames_itself():
    r = removals.Removals()
    r.begin("epic:a")
    assert r.state([], {}) == {"epic:a": "works"}
    r.end("epic:a")
    assert r.state([], {}) == {}
