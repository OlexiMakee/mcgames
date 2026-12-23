"""What single games need, shipped as data in recipes/. No game is named in the code.

A key is a store and its number. A text instead of a record means "the same as that key": one game bought elsewhere."""

from .paths import RECIPES
from .store import read_json


def load(name, table=None):
    table = read_json(RECIPES / (name + ".json"), {}) if table is None else table
    return {k: table.get(v, {}) if isinstance(v, str) else v for k, v in table.items()}


def of(name, key, table=None):
    return load(name, table).get(key, {})
