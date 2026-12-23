"""Rules of the code itself: parts depend on each other in one direction only."""

import ast
import importlib.util
import re

from gamedeck import server
from gamedeck.paths import ROOT


def cycles(graph):
    done, found = set(), []

    def go(name, path):
        if name in path:
            return found.append(path[path.index(name) :] + [name])
        if name not in done:
            for other in graph.get(name, ()):
                go(other, [*path, name])
            done.add(name)

    for name in graph:
        go(name, [])
    return found


def imports(path):
    for n in ast.walk(ast.parse(path.read_text("utf-8"))):
        if isinstance(n, ast.ImportFrom) and n.level == 1:
            yield from [n.module] if n.module else [a.name for a in n.names]


def test_no_circles():
    assert not cycles({p.stem: list(imports(p)) for p in (ROOT / "gamedeck").glob("*.py")})
    pages = (ROOT / "web").glob("*.js")
    assert not cycles({p.name: re.findall(r'from "\./([\w-]+\.js)"', p.read_text("utf-8")) for p in pages})


def test_only_the_engine_modules_know_which_engine_it_is():
    """paths.py only names the places; `config()["bottle"]` is the engine's name for its Windows folder."""
    inside = re.compile(r"WHISKY_(CMD|LIBS|LOGS|REGISTRY)|WhiskyCmd|com\.franke|config\(\)\[.bottle.\]")
    others = [p for p in (ROOT / "gamedeck").glob("*.py") if not p.stem.startswith("engine") and p.stem != "paths"]
    assert not [p.name for p in others if inside.search(p.read_text("utf-8"))]


def text(name):
    return (ROOT / name).read_text("utf-8")


# place.py runs before the page is open: its answers are worded in Place.swift.
def test_every_error_has_words_in_both_languages():
    code = "\n".join(p.read_text("utf-8") for p in (ROOT / "gamedeck").glob("*.py") if p.stem != "place")
    raised = set(re.findall(r'(?:RuntimeError|ValueError)\("([a-z]+(?:_[a-z]+)+)"\)', code))
    assert raised <= server.KNOWN
    parts = re.findall(r"\n    error: \{(.*?)\n    \}", text("web/i18n.js"), re.S)
    words = [set(re.findall(r"^      (\w+):", p, re.M)) for p in parts]
    assert len(words) == 2 and words[0] == words[1] and words[0] >= server.KNOWN


def test_the_window_has_the_colours_of_the_page():
    window = dict(re.findall(r'"([\w-]+)": 0x(\w{6})', text("native/app/App.swift")))
    css = text("web/style.css")
    page = dict(re.findall(r'\[data-theme="([\w-]+)"\] \{[^}]*?--bg: #(\w+);', css))
    page["light-cool"], page["dark-cool"] = re.search(r"--bg: light-dark\(#(\w{6}), #(\w{6})\)", css).groups()
    assert window == {k: v if len(v) == 6 else "".join(c * 2 for c in v) for k, v in page.items()}


def test_the_map_for_memory_os_is_up_to_date():
    spec = importlib.util.spec_from_file_location("project_map", ROOT / "tools/map.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    now = {p.name: p.read_text("utf-8") for p in (ROOT / "map").glob("*.md")}
    assert now == module.documents(), "run: python tools/map.py"
