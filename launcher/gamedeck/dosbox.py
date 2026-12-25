"""DOS games come with DOSBox and its settings. Two of them do not fit a Mac: it draws through DirectDraw, which ends in
a crash here, and asks the screen for the game's own size, such as 640x480, which a MacBook's screen does not have."""

import re
from pathlib import Path

from . import files

DIRECTDRAW = re.compile(r"^([ \t]*output[ \t]*=[ \t]*)(overlay|ddraw)\b", re.I | re.M)
SMOOTHING = re.compile(r"^([ \t]*scaler[ \t]*=[ \t]*)(?!normal|none)\w+", re.I | re.M)
OWN_SIZE = re.compile(r"^([ \t]*fullresolution[ \t]*=[ \t]*)(original|\d+x\d+)\b", re.I | re.M)


def fit(text):
    """The settings with OpenGL and the screen's own size. Filters that smooth the picture give a small, cut one then
    (Daggerfall). Anything else the person may have chosen stays."""
    if not DIRECTDRAW.search(text):
        return text
    text = SMOOTHING.sub(r"\g<1>normal2x", DIRECTDRAW.sub(r"\g<1>opengl", text))
    return OWN_SIZE.sub(r"\g<1>desktop", text)


def prepare(folder):
    """-> how many files were changed"""
    folder, done = Path(folder), 0
    if not next(folder.glob("**/[dD][oO][sS][bB][oO][xX]*.exe"), None):
        return 0
    for p in folder.glob("**/*.conf"):
        # Not every file with this ending is text; latin-1 keeps each byte as it was.
        old = p.read_bytes().decode("latin-1")
        new = fit(old)
        if new != old:
            files.replace(p, new.encode("latin-1"))
            done += 1
    return done
