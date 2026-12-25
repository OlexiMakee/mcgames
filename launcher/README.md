# gamedeck

Inside of McGames. `../Install.command` builds a self-contained app (`native/build.sh`: window, Python, this code, helpers) into Applications.

Program and person are apart. The program is only read, and its signature seals it. Everything else is in the folder the person chose
(`place.py` remembers it in `~/Library/Application Support/McGames`): `bottles/` Windows and its games, `data/` settings and history, `cache/`
what can be fetched again. Up to 0.3 these were inside this `launcher` folder; such a folder is recognised and used where it is.
`setup.py` fetches Whisky, Wine and the rest from inside the app (first start; Settings, Components). `remove.py` takes it all away again.

Where new things go: a store is a class in `stores.py`; a launcher that games need is a line in `apps.py` and `clients.py`, with a module of its own if it
is as difficult as `rockstar.py`; what one single game needs is data in `recipes/`, never code. Which games exist, where they run,
which launchers they need and their size comes from the stores and the databases, so any library works.

| Path | What |
|---|---|
| gamedeck/ | Python core. `rules.py` and `advisor.py` hold every decision |
| map/ | What every part is for, for people and memory_os |
| web/ | Window content; `i18n.js` holds all text, Ukrainian and English |
| native/ | `app/` is the window (`build.sh` rebuilds it); also the Epic wrapper, optional rumble booster |
| data/ | Personal, never published: games, sessions, suggestions, user choices, events, backups |
| recipes/curated.json | Hand-checked per-game facts: Steam branch, arguments, fixed file edits |
| recipes/graphics.json | Graphics levels per game; Unreal games need no entry. `tools/witcher3_presets.py` rebuilds Witcher 3 |
| recipes/support.json | Links and wallets shown under Settings, Support the project |
| data/feedback.jsonl | Player's answers after a game; they weigh most in the score |
| cache/ | Re-downloadable evidence and run logs |
| bottles/Steam | Whisky bottle with Windows Steam and its games. Deleting it deletes the games |

How it is built. Three layers that talk only through a local JSON API (`gamedeck/server.py`: `state`, `live`, `game`, actions), so each can be rewritten alone, in another language too:

- `gamedeck/`, Python, standard library plus legendary (Epic) and gogdl (GOG). `service.py` only puts the parts together: `profiles` (settings for a game), `game_languages`, `running` (what runs, stop, Kill all), `play` (Play), `installs` (install, remove, components), `learning` (advice), `stores` (Steam, Epic and GOG behind the same methods; a new store is one class there), `clients` (the stores' own programs: which are open, what for, open and close). `steam_client` (Windows Steam), `steam_keeper` (closes it), `one_steam` (only one of the two at a time), `mac_steam`, `choices`, `history`, `proc` are small tools for them. `engine` is the only door to Whisky and its Wine (`engine_fix`, `engine_dxmt` and `engine_setup` behind it); a test keeps every other module away from them, so another engine can take their place.
- `web/`, plain JavaScript modules, no packages. Every part of the page is a function "state -> elements"; `dom.js` (`patch`) changes only the differences, `motion.js` moves the cards when a menu slides, `game.js` is a game's page and `tune.js` its foldable settings. `state.js` is the only file that talks to the server.
- `native/app/`, Swift: window, menu bar, shortcut, numbers over the game (`Overlay`), monitors, the server process (`Server`).

`live` is asked for every second, so nothing in it may start a slow program: `epic.installed` reads legendary's file instead of running it.

Verdicts (`rules.verdict`): `works` and `bad` need the player's own tests; the player can also choose any category (`category` in `user_profiles.json`). Strangers' successes outweigh their failures, because one success
proves that a way exists. `unlikely` needs two independent failures and no success; `anticheat` is a kernel driver; otherwise `unknown`.
Epic games find their reports by the Steam number from PCGamingWiki.

32-bit games run in Wine's WoW64 mode: only their own code is 32-bit, Wine and the Mac libraries are 64-bit. Checked with a small program:
WineD3D (DirectX 9), DXMT (DirectX 11) and OpenGL draw. D3DMetal is 64-bit only, so the rules never choose it for such a game.

Favourites (`favorites.py`): the star goes to every store that has the game, and changes made in a store come back.

Sound (`sound.py`, `native/sound.swift`): output and microphone for all Windows games or for one, by Wine's own registry values, written before
each start. A device that is away is left out, so the game follows macOS. Mac games always follow macOS. `native/sound-guard.c` prevents a crash
inside Apple's sound library when memory runs short, see [TRAPS.md](TRAPS.md).

Reports (`reports.py`, `web/report.js`): Option + double click, or Option + click with two fingers, on anything in the window. The message goes to
`data/reports.jsonl` with the lines of code that drew the element. Nothing leaves this Mac.

Tests: `.venv/bin/python -m pytest tests -q`, in a Python 3.14 environment with `requirements.txt` and pytest. They get an empty
folder of their own and never see real games. GitHub runs them at every push, then installs McGames from nothing on a clean Mac
(`.github/workflows/check.yml`).

Rules for changes, also for AI agents: [AGENTS.md](AGENTS.md). What each file, page part and action is for: [map/README.md](map/README.md),
written by `tools/map.py`. `tools/index.py` puts all of it into [memory_os](https://github.com/OlexiMakee/memory_os) for searching.

What went wrong once, and why the code is as it is: [TRAPS.md](TRAPS.md). Which games were tried: [TESTED.md](TESTED.md).

CLI: `.venv/bin/python -m gamedeck state|game|launch|apply|hud|refresh|reports`.

## Stores' own programs

McGames starts games without them. They are for those who want them: Settings, Stores, or an icon in the bottom bar.

- `clients.CLIENTS` is the table of programs, `clients.why` turns facts into reasons (game, download, sign-in, account taken by the other Steam). A new program is one row there, one in `apps.APPS` and one icon in `web/brands.js`.
- A game is recognised by its process path inside the bottle, so it does not matter who started or installed it. Epic writes `C:/...`; `monitor.processes` turns the slashes. The whole path is compared, because Epic's launcher has a folder named `Portal`.
- No program opens during a Windows game: they share system32, and the last one prepared replaces the game's translator.
- Games that Epic's launcher installed are read from its manifests and handed to legendary (`epic.adopt`). The other way does not work: a game installed by McGames is not in Epic's launcher.
- GOG Galaxy needs `wined3d` to start (Whisky's standard settings switch off d3d12.dll) and `--disable-gpu` to draw its pages. It overwrites `QTWEBENGINE_CHROMIUM_FLAGS`, so the flag goes into its own config.json (`apps.fix_galaxy`).
- Galaxy needs about 25 s to show its window, so the icon says "opening" until then. Wine sometimes drops a program in its first seconds; `Clients.second_try` starts it once more.
- The Rockstar launcher opened without a game died as its main window appeared: it took D3DMetal's `nvapi64`, which lacks a function it calls. `apps.prepare` switches that DLL off for `Launcher.exe`.
- The Mac's own programs are looked for in both `/Applications` and `~/Applications` (Epic installs itself there). Games that Epic's Mac launcher installed are read from its `LauncherInstalled.dat` and started through it (`epic.of_mac_client`); tested only with a pretend game.
- Tested: Steam, Epic, GOG Galaxy up to the sign-in page, Rockstar. Ubisoft Connect, EA App, Battle.net: only that their installers open.

## Game Porting Toolkit

Only Apple gives it out, after a sign-in, and Whisky does not contain it. The button on a game's page (`installs.Toolkit`) opens Apple's page and waits up
to an hour for the file in Downloads. `engine_toolkit.py` opens the image, checks Apple's signatures and puts the library where Whisky's own import puts it
(`com.franke.Whisky/D3DMetal`). Then Whisky's app is opened for a few seconds without a window: at its start it moves a kept library into its Wine. The result
is the same, file by file, as after the import in Whisky's settings. A new engine without D3DMetal gets it back by the same button, without a download.

Apple's addresses are in `recipes/links.json`. `updates.py` reads the published copy of that file at every start, so a moved page is corrected by one commit,
without a new version; links to other sites than developer.apple.com are ignored. `.github/workflows/links.yml` asks once a week whether the pages are there.

## Size before installation

`sizes.py` asks the store when a game's page is open and keeps the answer for two weeks. Steam: the parts for this system and language from the
public record at api.steamcmd.net, else the rounded figure of the shop. Epic and GOG: legendary and gogdl. DLCs are not counted. Checked against
installed games: within 1% except where Steam's parts overlap (Portal: 8.2 GB announced, 4.4 GB on disk). There the page says "up to", and a game
that was installed here once shows its real size. The other exception is when DLCs come along (The Witcher 3).

## GOG

`gogdl` downloads, `gog.py` does the rest: sign-in through the browser (the address of the blank page has the code), the library from GOG's own service, games found by `goggame-<id>.info`. Games go to `C:\GOG Games`, Mac versions to `~/Games/GOG`. No launcher and no anti-copy check: McGames starts the exe itself.
Checked with a real account and a real download of a Mac game. Its start script runs `./dosbox/dosbox`, so `monitor.full_path` asks macOS for the whole path. A Windows game too: POSTAL, installed and played from the window, 94 FPS.

## Failed Rockstar starts

Its pages sometimes fail to load in 30 seconds (`launcher.log`: "Setting error condition", code 17). The launcher then leaves
`SocialClubHelper` running, and every later start fails on it. `watch_rockstar` cleans up and starts once more, then shows an error;
`start_game` also cleans up what an earlier failed start left.

## Vibration of a Mac game over Bluetooth

Hollow Knight (Mac, Steam) sends its rumble in the form a DualSense takes only by cable; over Bluetooth nothing happens. With its own settings Native Input
and Apple MFi on, macOS drives the controller and it vibrates. `mac_input.py` sets the two once, before a start with a DualSense connected, and never
again: a later change in the game or on its page stays. Confirmed by a player. Not tested: other controllers, and whether a button layout of one's own
survives; the switch on the game's page brings the old values back. A game that has never run has no settings yet, so it gets them at the second start.

Windows games that need the same kind of help are in `recipes/controller.json` (`windows_input.py`): Assassin's Creed 2 gets a DualSense's buttons and
uses it whenever it is connected. The game creates that file on its first run, so it works from the second start on.

## Microphone

macOS ties the answer to the app's signing requirement. `native/sign.sh` makes a certificate on this Mac at the first build and keeps
it in `~/Library/Application Support/McGames/signing`; the requirement is the identifier and this certificate. So a new build keeps the
answer, and another program that only calls itself `local.gamedeck` does not get it. Free, no Apple account. macOS keeps the
requirement of the build that asked: on a Mac that had 0.4 or older, `tccutil reset Microphone local.gamedeck` makes it ask once more
and remember the stricter one.

## The window from a controller

`web/pad.js` reads the controller through the page's Gamepad API: arrows or the left stick walk to the nearest button, Cross presses,
Circle goes back, L1 and R1 change the view, the right stick scrolls. A list opens as a dialog, because a page may not open the system's
one without a click. WebKit gives the controller only to the window in front, so a game keeps it to itself. Checked with an imitated
controller in the page and not yet with a real DualSense.

## Moving a game between monitors

A game's monitor is chosen in Settings on its page. Three ways, in this order: the game's own file (`output` in
`recipes/graphics.json`); `native/window-place.c`, which waits for the window of the running game, puts it on the monitor and leaves;
nothing for Mac games, which only macOS may place. Without a choice nobody touches the window. The second way is checked with a test
window (normal, full-screen, one that pulls itself back three times); a game that switches the monitor's mode itself may refuse.

In borderless mode GTA V puts its window back on the monitor from its settings every frame, whatever moves it. So it runs in its
windowed mode (`Windowed` 1) and `native/window-follow.c` makes that window borderless and full-screen on whichever monitor it is on.
It starts once GTA5.exe runs, aims at the chosen monitor first, then follows the player; a window outside every monitor goes to the
main one. `App.swift` (`follow`) reports the monitor after 5 seconds of rest and `window_moved` saves it, unless the chosen one is
unplugged. The choice also works during the game. For another game with this habit add `follow` (window class) to
`recipes/graphics.json`. Not tested with a real cable pull and a real drag in Mission Control, only by moving the window from Windows.

## Kill all

`kill_all` ends the bottle's Wine server with everything in it, then whatever `launched` still finds: starts, Epic downloads (they
resume later), the running Mac game. Other bottles and Mac Steam stay.

## What GTA V needs (Epic, also the pattern for other Rockstar games)

Play does all of this before every start, so a fresh download works the same way. The game menu shows each step's state (`Service.setup_state`).

1. Whisky with DXMT 0.81 (`gamedeck/engine_dxmt.py`).
2. `engine_fix.correct`: Wine's `macdrv_DestroyWindow` releases the window's surfaces under the window lock and deadlocks with a presenting thread. GTA closes its splash window at that very moment, so the screen stayed black at random, with menu music. The correction swaps two steps in `winemac.so`. It finds them by what they do (which functions are called, `macho.py`), not by the bytes of one build: checked on engine 4.8.11 and on 4.9.0-beta.1. A good engine is copied aside (`engine.keep`, a clone, so it takes no space on APFS). If an update of Whisky brings an engine where the place is not found, the next Play puts the copy back (`engine.ensure`) and keeps the new one as `Libraries.replaced`.
3. Rockstar Games Launcher: button in the game menu; the person accepts the terms and signs in.
4. `apps.fix_rockstar`: its pages stay white without `rockstar-helper.exe`.
5. `epic-parent.c`: the game must be started by a process named `EpicGamesLauncher.exe`.
6. `bottle.use_own_translator` and `keep_off_d3dmetal`: DLL rules for the game's own exe.
7. `NSMicrophoneUsageDescription` in the app: GTA opens the microphone, and macOS asks on behalf of the app that started it. Without the text macOS aborts the request inside Wine, and the game waits forever: black screen after the intro, only when started from the app. Starts from a terminal hide this, because there the request belongs to the terminal: test through the app itself.
8. `-nobattleye`, the monitor and its resolution, the graphics level.
9. legendary passes the Epic account's one-time code. Rockstar confirms ownership with Epic online ("valid entitlement" in its launcher.log), so the Epic Games launcher itself is not needed.
