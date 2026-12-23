import pytest

from gamedeck import __version__, reports


def test_a_report_keeps_the_element_and_nothing_else():
    where = {"code": ["settings.js:120", "library.js:70"], "path": "#grid > div", "typed": "secret", "game": None}
    new = reports.add("bug", "  Broken  ", where)["id"]
    row = next(r for r in reports.opened() if r["id"] == new)
    assert row["text"] == "Broken" and row["version"] == __version__
    assert row["where"] == {"code": ["settings.js:120", "library.js:70"], "path": "#grid > div"}
    reports.close(new, "abc123")
    assert new not in {r["id"] for r in reports.opened()}
    with pytest.raises(KeyError):
        reports.close(new)


def test_an_empty_or_unknown_report_is_refused():
    for kind, text, where in (("bug", " ", {}), ("praise", "x", {}), ("bug", "x", "y")):
        with pytest.raises(ValueError):
            reports.add(kind, text, where)
