# McGames: rules for agents

Memory OS rule IDs ([memory_os](https://github.com/OlexiMakee/memory_os)). Start: [map/README.md](map/README.md), then [README.md](README.md).

## Find

- Set up once: `.venv/bin/pip install "git+https://github.com/OlexiMakee/memory_os"`, then `.venv/bin/python tools/index.py`.
- Search first: `.venv/bin/memory-os search "<topic>"`. Finds modules, functions, window parts, actions, native programs, lessons.
- Record a lesson: `.venv/bin/memory-os memory write --type fact --summary "..."`. `memory/` stays on this Mac; a lesson others need goes to README, Traps.
- After a change: `.venv/bin/python tools/index.py` rewrites `map/` and the index. Test fails while `map/` is behind.

## Change

- [CR-TESTS] `.venv/bin/python -m pytest tests -q`, `uvx ruff check .`, `uvx ruff format --check .`, `npx prettier --check web`. All clean before commit. GitHub runs the same.
- [CR-CONTRACT] Decisions: pure functions in `rules.py`, `advisor.py`. Page and program talk only through `server.py`. No LLM at runtime.
- [CR-GRAPH] No import circles, Python or page. Test checks.
- [CR-STYLE] Comments say why. One file, one job. Lines 120 at most. No speculative adapters.
- [CR-LANG] Code and docs: short plain English. Words for the person: only `web/i18n.js` and `tr()` in Swift, English and Ukrainian, no long dashes.
- New store: class in `stores.py`. New store program: row in `apps.py`, `clients.py`. Facts about one game: `recipes/`, never code.

## Never

- Change `bottles/` while a game runs.
- Enable `native/vibration` by default: Dark Souls restricts online play for mods.
- Need a paid or cloud service.
- Write tests against the person's own data: `tests/conftest.py` gives them an empty folder.
