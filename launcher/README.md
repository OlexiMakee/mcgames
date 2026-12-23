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

- `gamedeck/`, Python, standard library plus legendary (Epic) and gogdl (GOG). `service.py` only puts the parts together: `profiles` (settings for a game), `game_languages`, `running` (what runs, stop, Kill all), `play` (Play), `installs` (install, remove, components), `learning` (advice), `stores` (Steam, Epic and GOG behind the same methods; a new store is one class there), `clients` (the stores' own programs: which are open, what for, open and close). `steam_client` (Windows Steam), `steam_keeper` (closes it), `mac_steam`, `choices`, `history`, `proc` are small tools for them.
- `web/`, plain JavaScript modules, no packages. Every part of the page is a function "state -> elements"; `dom.js` (`patch`) changes only the differences, `motion.js` moves the cards when a menu slides. `state.js` is the only file that talks to the server.
- `native/app/`, Swift: window, menu bar, shortcut, numbers over the game (`Overlay`), monitors, the server process (`Server`).

`live` is asked for every second, so nothing in it may start a slow program: `epic.installed` reads legendary's file instead of running it.

Verdicts (`rules.verdict`): `works` and `bad` need the player's own tests; the player can also choose any category (`category` in `user_profiles.json`). Strangers' successes outweigh their failures, because one success
proves that a way exists. `unlikely` needs two independent failures and no success; `anticheat` is a kernel driver; otherwise `unknown`.
Epic games find their reports by the Steam number from PCGamingWiki.

32-bit games run in Wine's WoW64 mode: only their own code is 32-bit, Wine and the Mac libraries are 64-bit. Checked with a small program:
WineD3D (DirectX 9), DXMT (DirectX 11) and OpenGL draw. D3DMetal is 64-bit only, so the rules never choose it for such a game.

Tests: `.venv/bin/python -m pytest tests -q`, in a Python 3.14 environment with `requirements.txt` and pytest.

Traps:

- system32 is shared by the bottle: the last program Whisky prepared decides which translator all games get. Prepare Steam first, the game second (`bottle.applaunch`).
- DXMT has no `SwapDeviceContextState`, so Steam's overlay kills the game: it is off for DXMT games (`bottle.without_steam_overlay`).
- Games rewrite their settings on the first run on a new computer: `Profiles.check_graphics` writes the level once more.
- Games open on the macOS main monitor unless their own settings name another: `output` in `recipes/graphics.json` (GTA V, Witcher 3). The monitor choice is offered only for those; the launcher never changes the main monitor.
- GTA V freezes on a black screen while another window has the focus, so `PauseOnFocusLoss` is written as 0.
- The running app reads `data/*.json` and `recipes/*.json` live but keeps its old code: restart it after changing the format of those files.
- macOS 26 sometimes kills an Intel program that opens the sound device a second time (`!status` in `mmdevapi_private.h`; Apple Developer Forums, thread 824550). `Player.watch_sound` starts the game again, up to 3 times, and such a start is not recorded.
- Metal's HUD does not see OpenGL games (DirectX 9 through WineD3D): their FPS comes from Wine's own `+fps` log (`monitor.WineFps`).
- One account, two Steams on one Mac (two computers are fine): both come from one address, so starting Windows Steam signs the Mac one out (`Session Replaced` in its connection_log) and it never signs in again by itself, so Mac games lose cloud saves. `mac_steam.prepare` closes Windows Steam and restarts the Mac one before a Mac game.
- Windows Steam never idles: it stays while its own window is on the screen (`native/windows.swift`); otherwise `steam_keeper` closes it 30 s after a Windows game, once `cloud_log.txt` shows the saves uploaded (10 min at most). It stays for a live download, and 10 min after a sign-in, install or failed start. Then the Mac one is restarted if it was open and lost the account, never during a Mac game.
- Steam runs hidden, and before the first start it may ask something (a licence, Steam Input). `Player.watch_question` shows its window; the player answers.
- FPS that sits on one value is a limit, not a weak processor (`advisor.fps_cap`).
- DXMT is 0.81, newer than Whisky's 0.80. `gamedeck/dxmt.py` installs or restores it; Whisky accepts only D3D DLLs without Wine's builtin marker.
- Steam drops commands sent before "System startup time" appears in its console log (`steam.is_ready`).
- A session's FPS is split by settings (`advisor.segments`): resolution, level, held FPS limit. One mean over a whole session once showed 35 for a game locked at 30.
- Game language: Steam reads `UserConfig.language` of a manifest only at start-up, so Steam is closed for the change. Epic gets `--language` at launch. Some games keep their own language (`language` in `recipes/graphics.json`).
- Steam client language in the bottle needs two registry keys: `Valve\Steam` and `Valve\Steamsteamglobal`. The first alone leaves the client's windows in the old language.
- Rockstar launcher: starts only on DXMT ("failed to initialize" otherwise). Its sign-in page stays white, because no translator here draws into another process's window; `native/rockstar-helper.c` stands in for `SocialClubHelper.exe` and adds `--in-process-gpu`. The original is `SocialClubHelper_real.exe`.
- Epic games that need the Rockstar launcher: it accepts them only from a parent process named `EpicGamesLauncher.exe`; otherwise it opens its own shop, where the Epic copy looks unbought. `native/epic-parent.c` is that parent (`GAMEDECK_PARENT` in `native/whisky-wrap`). Ownership is still checked with Epic through the one-time code from legendary, so the Epic store itself is not needed.
- GTA V: BattlEye hangs at "Updating...", so `recipes/curated.json` passes Rockstar's own `-nobattleye` (story mode only). `PlayGTAV.exe` and `*_BE.exe` do not count as the running game (`STARTERS` in `monitor.py`).
- A game started by another launcher does not get Whisky's DLL choices. After the GPTK import GTA V drew through DXMT but loaded D3DMetal's `d3d12` and `nvapi64`, and died inside D3DMetal as the story began (0xc0000005). `bottle.keep_off_d3dmetal` switches those DLLs off for the game's own exe.
- Never set `ROSETTA_ADVERTISE_AVX=1` for the Rockstar launcher: its service stops answering ("Failed to connect to the Rockstar Games Library Service"). Environment written by `write_settings` stays until removed.

CLI: `.venv/bin/python -m gamedeck state|game|launch|apply|hud|refresh`. Tests: `.venv/bin/python -m pytest tests -q`.
- A game started by another launcher does not inherit Whisky's DXMT rules: `bottle.use_dxmt` writes them for the game's own exe. Without them GTA V silently ran on D3DMetal and froze or crashed (0xc000001d in the intro video) at random. Check what is really loaded with `vmmap <pid> | grep winemetal`.

## Stores' own programs

McGames starts games without them. They are for those who want them: Settings, Store programs, or an icon in the bottom bar.

- `clients.CLIENTS` is the table of programs, `clients.why` turns facts into reasons (game, download, sign-in, account taken by the other Steam). A new program is one row there, one in `apps.APPS` and one icon in `web/brands.js`.
- A game is recognised by its process path inside the bottle, so it does not matter who started or installed it. Epic writes `C:/...`; `monitor.processes` turns the slashes. The whole path is compared, because Epic's launcher has a folder named `Portal`.
- No program opens during a Windows game: they share system32, and the last one prepared replaces the game's translator.
- Games that Epic's launcher installed are read from its manifests and handed to legendary (`epic.adopt`). The other way does not work: a game installed by McGames is not in Epic's launcher.
- GOG Galaxy needs `wined3d` to start (Whisky's standard settings switch off d3d12.dll) and `--disable-gpu` to draw its pages. It overwrites `QTWEBENGINE_CHROMIUM_FLAGS`, so the flag goes into its own config.json (`apps.fix_galaxy`).
- Galaxy needs about 25 s to show its window, so the icon says "opening" until then. Wine sometimes drops a program in its first seconds; `Clients.second_try` starts it once more.
- The Rockstar launcher opened without a game died as its main window appeared: it took D3DMetal's `nvapi64`, which lacks a function it calls. `apps.prepare` switches that DLL off for `Launcher.exe`.
- The Mac's own programs are looked for in both `/Applications` and `~/Applications` (Epic installs itself there). Games installed by Epic for Mac itself are not read yet.
- Tested: Steam, Epic, GOG Galaxy up to the sign-in page, Rockstar. Ubisoft Connect, EA App, Battle.net: only that their installers open.

## Size before installation

`sizes.py` asks the store when a game's page is open and keeps the answer for two weeks. Steam: the parts for this system and language from the
public record at api.steamcmd.net, else the rounded figure of the shop. Epic and GOG: legendary and gogdl. DLCs are not counted. Checked against
installed games: within 1% except where Steam's parts overlap (Portal: 8.2 GB announced, 4.4 GB on disk) or DLCs come along (The Witcher 3).

## GOG

`gogdl` downloads, `gog.py` does the rest: sign-in through the browser (the address of the blank page has the code), the library from GOG's own service, games found by `goggame-<id>.info`. Games go to `C:\GOG Games`, Mac versions to `~/Games/GOG`. No launcher and no anti-copy check: McGames starts the exe itself.
Checked with a real account and a real download of a Mac game. Its start script runs `./dosbox/dosbox`, so `monitor.full_path` asks macOS for the whole path. A Windows game from GOG was only tried with a pretend folder.

## Failed Rockstar starts

Its pages sometimes fail to load in 30 seconds (`launcher.log`: "Setting error condition", code 17). The launcher then leaves
`SocialClubHelper` running, and every later start fails on it. `watch_rockstar` cleans up and starts once more, then shows an error;
`start_game` also cleans up what an earlier failed start left.

## Microphone

macOS ties the answer to the app's signing requirement. An ad-hoc signature has the hash of the build there, so every rebuild asked
again. `build.sh` signs with a requirement on the identifier alone, which stays the same. The price: another local program that calls
itself `local.gamedeck` would get the same answer.

## Moving a game between monitors

In borderless mode GTA V puts its window back on the monitor from its settings every frame, whatever moves it. So it runs in its
windowed mode (`Windowed` 1) and `native/window-follow.c` makes that window borderless and full-screen on whichever monitor it is on.
It starts once GTA5.exe runs, aims at the chosen monitor first, then follows the player; a window outside every monitor goes to the
main one. `App.swift` (`follow`) reports the monitor after 5 seconds of rest and `window_moved` saves it, unless the chosen one is
unplugged. The monitor buttons also work during the game. For another game with this habit add `follow` (window class) to
`recipes/graphics.json`. Not tested with a real cable pull and a real drag in Mission Control, only by moving the window from Windows.

## Kill all

`kill_all` ends the bottle's Wine server with everything in it, then whatever `launched` still finds: starts, Epic downloads (they
resume later), the running Mac game. Other bottles and Mac Steam stay.

## What GTA V needs (Epic, also the pattern for other Rockstar games)

Play does all of this before every start, so a fresh download works the same way. The game menu shows each step's state (`Service.setup_state`).

1. Whisky with DXMT 0.81 (`gamedeck/dxmt.py`).
2. `engine.correct`: Wine's `macdrv_DestroyWindow` releases the window's surfaces under the window lock and deadlocks with a presenting thread. GTA closes its splash window at that very moment, so the screen stayed black at random, with menu music. The correction swaps two steps in `winemac.so`; exact bytes are checked, the original is `data/backup/winemac.so.original`. A Whisky engine update brings the old file back, and the next Play corrects it again. `engine_unknown` in the event log means the engine changed and the correction must be looked at again.
3. Rockstar Games Launcher: button in the game menu; the person accepts the terms and signs in.
4. `apps.fix_rockstar`: its pages stay white without `rockstar-helper.exe`.
5. `epic-parent.c`: the game must be started by a process named `EpicGamesLauncher.exe`.
6. `bottle.use_dxmt` and `keep_off_d3dmetal`: DLL rules for the game's own exe.
7. `NSMicrophoneUsageDescription` in the app: GTA opens the microphone, and macOS asks on behalf of the app that started it. Without the text macOS aborts the request inside Wine, and the game waits forever: black screen after the intro, only when started from the app. Starts from a terminal hide this, because there the request belongs to the terminal: test through the app itself.
8. `-nobattleye`, the monitor and its resolution, the graphics level.
9. legendary passes the Epic account's one-time code. Rockstar confirms ownership with Epic online ("valid entitlement" in its launcher.log), so the Epic Games launcher itself is not needed.
