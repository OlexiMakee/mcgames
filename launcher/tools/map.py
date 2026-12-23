"""Writes map/: what every part of the program and of its window is for, in the Markdown that memory_os indexes.

`python tools/map.py` after a change; a test fails while the map is behind the code. memory_os reads names from Python
and JavaScript by itself, but not Swift, C, shell, or what a button does, and it takes 40 headings from one file."""

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT, LIMIT = ROOT / "map", 40
NOTE = "Written by `tools/map.py`, not by hand."


def sentence(text):
    """First sentence, on one line."""
    text = " ".join(text.split())
    m = re.match(r"(.+?[.:?!])(?= [A-Z`(]|$)", text)
    return (m[1] if m else text).rstrip(".:")


def link(path):
    return "[%s](../%s)" % (path.relative_to(ROOT), path.relative_to(ROOT))


def above(lines, i, mark):
    """The comment right above a line."""
    out = []
    while i > 0 and lines[i - 1].strip().startswith(mark):
        i -= 1
        out.insert(0, lines[i].strip().lstrip(mark).strip())
    return " ".join(out)


def python(folder):
    for path in sorted((ROOT / folder).glob("*.py")):
        tree = ast.parse(path.read_text("utf-8"))
        rows = ["%s. %s" % (path.name, link(path)), ""]
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                rows.append("- class `%s`: %s" % (node.name, sentence(ast.get_docstring(node) or "")))
                inner, prefix = node.body, node.name + "."
            else:
                inner, prefix = [node], ""
            for f in inner:
                if isinstance(f, ast.FunctionDef) and not f.name.startswith("_"):
                    doc = sentence(ast.get_docstring(f) or "")
                    rows.append("- `%s%s`%s" % (prefix, f.name, doc and ": " + doc))
        yield "%s: %s" % (path.name, sentence(ast.get_docstring(tree) or "no description")), rows


def english():
    """{key: words} of the English half of i18n.js, only the plain texts."""
    t = (ROOT / "web/i18n.js").read_text("utf-8").split("\n  uk: {")[0]
    found = re.findall(r"^ {4}(\w+): (?:\([^)]*\) =>|\w+ =>)?\s*[\"`'](.*?)[\"`'],?$", t, re.M)
    return {k: re.sub(r"\$\{.*?\}+", "…", v) for k, v in found}


def pieces(source):
    """(name, comment, code) of every function of a page module."""
    lines = source.split("\n")
    starts = [i for i, x in enumerate(lines) if re.match(r"(export )?(async )?(function \w|const \w+ = .*=>)", x)]
    for n, i in enumerate(starts):
        end = starts[n + 1] if n + 1 < len(starts) else len(lines)
        name = re.search(r"(?:function|const) (\w+)", lines[i])[1]
        yield name, above(lines, i, "//"), "\n".join(lines[i:end])


def page(path, words):
    for name, note, code in pieces(path.read_text("utf-8")):
        keys = [k for k in dict.fromkeys(re.findall(r"\bT\.(\w+)", code)) if k in words]
        does = sorted(set(re.findall(r'\b(?:act|call)\(\s*"(\w+)', code)))
        shown = "; ".join(words[k] for k in keys)
        if not (note or keys or does):
            continue
        title = "%s %s: %s" % (path.name, name, sentence(note) if note else words[keys[0]] if keys else does[0])
        rows = [note, ""] if note else []
        rows += ["- Actions: " + ", ".join("`%s`" % d for d in does)] if does else []
        rows += ["- Words (`i18n.js`): " + ", ".join("`%s`" % k for k in keys), "- Shown: " + shown] if keys else []
        yield title, rows


def actions():
    """What the window can ask the program for, who does it and where the button is."""
    server = (ROOT / "gamedeck/server.py").read_text("utf-8")
    users = [*sorted((ROOT / "web").glob("*.js")), *sorted((ROOT / "native/app").glob("*.swift"))]
    texts = {p: p.read_text("utf-8") for p in users}
    rows = [("GET", *x) for x in re.findall(r'"/api/(\w+)": lambda: ([\w.]+)\(', server)]
    rows += [("POST", *x) for x in re.findall(r'^ {8}"(\w+)": lambda b: ([\w.]+)\(', server, re.M)]
    for method, name, target in rows:
        asks = r'(?:act|call|post|get)\(\s*["`](?:/api/)?%s\b|/api/%s\b' % (name, name)
        used = [p for p, t in texts.items() if re.search(asks, t)]
        title = "Action %s: %s, used in %s" % (name, target.removeprefix("svc."), ", ".join(p.name for p in used))
        yield title, ["`%s /api/%s`. %s" % (method, name, ", ".join(map(link, used)))]


def native():
    kinds = (("*.swift", "//"), ("*.c", "//"), ("*.sh", "#"), ("legendary", "#"), ("whisky-wrap", "#"))
    files = [(p, mark) for pattern, mark in kinds for p in sorted((ROOT / "native").rglob(pattern))]
    for path, mark in files:
        lines = [x for x in path.read_text("utf-8").split("\n") if not x.startswith("#!")]
        notes = [i for i, x in enumerate(lines) if x.strip().startswith(("/*", mark))]
        first = notes[0] if notes else None
        own = next((i for i, x in enumerate(lines) if re.match(r"(final )?(class|enum|struct) %s\b" % path.stem, x)), 0)
        while own and lines[own - 1].startswith(mark):  # A file with several types is about the one it is named after.
            first = own = own - 1
        note = ""
        if first is not None:
            last = first
            while last < len(lines) and lines[last].strip().startswith((mark, "*", "/*")):
                last += 1
            note = " ".join(re.sub(r"^\s*(/\*+|\*/|\*|/+|#+)\s?|\*/\s*$", "", x) for x in lines[first:last])
        rows = [link(path), ""]
        for i, x in enumerate(lines):
            m = re.match(r"\s*(?:@\w+ )?(?:private |final )*(func|class|struct|enum) (\w+)", x)
            if m and path.suffix == ".swift":
                doc = sentence(above(lines, i, "/"))
                rows.append("- %s `%s`%s" % (m[1], m[2], doc and ": " + doc))
        yield "%s: %s" % (path.relative_to(ROOT / "native"), sentence(note)), rows


def recipes():
    import json

    for path in sorted((ROOT / "recipes").glob("*.json")):
        data = json.loads(path.read_text("utf-8"))
        games = [k for k in data if not k.startswith("_")] if isinstance(data, dict) else []
        yield "Recipes %s: %s" % (path.name, ", ".join(games[:12])), [link(path)]


def documents():
    """{file name: text}"""
    words, out = english(), {}

    def add(name, title, parts):
        parts = list(parts)
        for n in range(0, len(parts), LIMIT - 1):
            tail = "" if n == 0 else "-%d" % (n // (LIMIT - 1) + 1)
            body = ["# " + title, "", NOTE]
            for head, rows in parts[n : n + LIMIT - 1]:
                body += ["", "## " + head.rstrip(": "), "", *rows]
            text = re.sub(r"\n{3,}", "\n\n", "\n".join(x.rstrip() for x in body)).rstrip() + "\n"
            out[name + tail + ".md"] = text

    add("python", "Program: Python modules", python("gamedeck"))
    add("tools", "Tools and data of the project", [*python("tools"), *recipes()])
    add("actions", "Actions: what the window asks the program for", actions())
    add("native", "Native parts: Swift, C, shell", native())
    for path in sorted((ROOT / "web").glob("*.js")):
        if path.name not in ("i18n.js", "brands.js", "icons.js"):
            add("window-" + path.stem, "Window: " + path.name, page(path, words))
    index = ["# Map of McGames", "", NOTE + " Start with [README](../README.md).", ""]
    index += ["- [%s](%s): %s" % (n, n, t.split("\n")[0][2:]) for n, t in sorted(out.items())]
    out["README.md"] = "\n".join(index) + "\n"
    return out


def main():
    OUT.mkdir(exist_ok=True)
    new = documents()
    for old in OUT.glob("*.md"):
        if old.name not in new:
            old.unlink()
    for name, text in new.items():
        (OUT / name).write_text(text, "utf-8")
    print("%d files in map/" % len(new))


if __name__ == "__main__":
    sys.exit(main())
