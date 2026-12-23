"""The folder the person chose for Windows games, and where that choice is remembered.

Everything that grows or belongs to the person lives in it: Windows with its games, settings, downloads. The program
itself holds none of that, so it can be updated, moved or thrown away like any other. This file must not import
paths."""

import json
import os
import tempfile
from pathlib import Path

NAME = "Games Windows"
SUPPORT = Path(os.environ.get("MCGAMES_SUPPORT") or Path.home() / "Library/Application Support/McGames")
FILE = SUPPORT / "place.json"
CLOUD = Path.home() / "Library/Mobile Documents"


def base(folder):
    """Up to 0.3 the launcher's source was in the folder and the games inside it. They stay there: moving them would
    break the paths that Whisky and Epic remember."""
    old = Path(folder) / "launcher"
    return old if (old / "bottles").is_dir() else Path(folder)


def ours(folder):
    return (base(folder) / "bottles").is_dir()


def suggested():
    return Path.home() / NAME


def remembered(file=None):
    try:
        return Path(json.loads((file or FILE).read_text("utf-8"))["folder"])
    except OSError, ValueError, KeyError, TypeError:
        return None


def folder():
    return remembered() or suggested()


def state(file=None):
    """chosen: nothing to ask. missing: the folder is gone, for example its disk is not connected. new: first start."""
    now = remembered(file)
    if now is None and ours(suggested()):
        now = remember(suggested(), file)
    return {
        "state": "new" if now is None else "chosen" if now.is_dir() else "missing",
        "folder": str(now or suggested()),
    }


def remember(path, file=None):
    file = file or FILE
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({"folder": str(path)}, ensure_ascii=False), "utf-8")
    return path


def links(path):
    """Windows in Wine needs symbolic links, which disks formatted as exFAT or FAT do not have."""
    with tempfile.TemporaryDirectory(dir=path) as d:
        try:
            os.symlink("a", os.path.join(d, "b"))
        except OSError:
            return False
    return True


def choose(path, file=None):
    """Take an empty or an earlier folder as it is; in any other one make a folder of our own. -> the folder"""
    path = Path(path).expanduser().resolve()
    if path.is_relative_to(CLOUD):
        raise ValueError("cloud")
    if path.is_dir() and not ours(path) and any(x.name != ".DS_Store" for x in path.iterdir()):
        path /= NAME
    made = not path.exists()
    try:
        path.mkdir(parents=True, exist_ok=True)
        fits = links(path)
    except OSError:
        raise ValueError("not_writable") from None
    if not fits:
        if made:
            path.rmdir()
        raise ValueError("no_links")
    return remember(path, file)


def main(args):
    """`state` or `choose <folder>`, asked by the window before anything else starts."""
    try:
        out = {"state": "chosen", "folder": str(choose(args[1]))} if args[:1] == ["choose"] else state()
    except ValueError as e:
        out = {"error": str(e)}
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    import sys

    main(sys.argv[1:])
