"""Tests get a folder of their own before any part of McGames is loaded: never the person's games, settings or
backups."""

import json
import os
import tempfile
from pathlib import Path

import pytest

HOME = tempfile.TemporaryDirectory(prefix="mcgames-tests-")
PLACE = Path(HOME.name)
(PLACE / "games").mkdir()
(PLACE / "support").mkdir()
(PLACE / "support/place.json").write_text(json.dumps({"folder": str(PLACE / "games")}), "utf-8")
os.environ["MCGAMES_SUPPORT"] = str(PLACE / "support")


@pytest.fixture(autouse=True, scope="session")
def separate():
    from gamedeck.paths import BASE

    assert BASE == PLACE / "games"
    yield
    HOME.cleanup()
