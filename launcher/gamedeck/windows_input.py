"""Old Windows games that see the controller but neither know its buttons nor use it by themselves, from
recipes/controller.json.

Such a game keeps the buttons and the chosen device in a text file of its own, which it creates on the first run; so
the recipe works from the second start on. The buttons are written once, and the person may change them afterwards."""

from . import choices, graphics, recipes
from .store import event


def values(text, section):
    """{key: value} of one [section], or None when it is not there."""
    out, here = None, None
    for line in text.splitlines():
        if line.strip().startswith("["):
            here = line.strip().strip("[]")
            out = {} if here == section else out
        elif here == section and "=" in line:
            k, _, v = line.partition("=")
            out[k.strip()] = v.strip()
    return out


def changes(text, recipe, bound, seen):
    """What to write. `bound`: the buttons were written before. `seen`: the controller was there at the last start, so
    another device in the file is the person's choice. Without it the game goes back to the keyboard by itself."""
    device, out = recipe["device"], {}
    if not bound or values(text, device) is None:
        out[device] = recipe["bindings"]
    if not seen:
        out.update(recipe["select"])
    return out


def prepare(key, users_dir, gamepads):
    """Before a start. True when the file was changed."""
    r = recipes.of("controller", key)
    path = r and users_dir / r["file"]
    if not r or not path.exists():
        return False
    mine = choices.of(key)
    if not any(r["controller"] in p["name"] for p in gamepads):
        if mine.get("pad_seen"):
            choices.save(key, pad_seen=False)
        return False
    text, enc = graphics.read(path)
    new = graphics.edit_ini(text, changes(text, r, mine.get("pad_bound"), mine.get("pad_seen")))
    changed = new.splitlines() != text.splitlines()
    if changed:
        graphics.write(path, new, enc)
        event("controller", key=key)
    choices.save(key, pad_bound=True, pad_seen=True)
    return changed
