# Traps

What went wrong once and why the code is as it is. One heading per trap, so a search finds it.

## DirectX translator is shared by the whole bottle

system32 is shared by the bottle: the last program Whisky prepared decides which translator all games get. Prepare Steam
first, the game second (`engine.applaunch`).

## Steam overlay kills DXMT games

DXMT has no `SwapDeviceContextState`, so Steam's overlay kills the game: it is off for DXMT games
(`bottle.without_steam_overlay`).

## Games overwrite their graphics settings on the first run

Games rewrite their settings on the first run on a new computer: `Profiles.check_graphics` writes the level once more.

## Games open on the main monitor

Games open on the macOS main monitor unless their own settings name another: `output` in `recipes/graphics.json` (GTA V,
Witcher 3). The monitor choice is offered only for those; the launcher never changes the main monitor.

## GTA V freezes on a black screen without focus

GTA V freezes on a black screen while another window has the focus, so `PauseOnFocusLoss` is written as 0.

## Restart McGames after a change of data formats

The running app reads `data/*.json` and `recipes/*.json` live but keeps its old code: restart it after changing the
format of those files.

## macOS closes a game at its second use of the sound device

`!status` in `mmdevapi_private.h`, exception c000001d inside Apple's `caulk` library. Apple's sound pool gives free
memory back with `MADV_FREE` in 4 KB steps; an Apple processor drops 16 KB at once, together with the pool's own record.
It happens only when memory runs short, so ten clean starts prove nothing. `native/sound-guard.c` keeps the pages at the
ends, `engine_sound` makes the engine load it. Measured with memory used up: 4 of 8 starts died without it, 0 of 8 with
it. Do not use `DYLD_INSERT_LIBRARIES` for this: a missing file there stops every Windows program.
`Player.watch_sound` still starts a game again, up to 3 times, for an engine that does not take the guard.

## Marks of favourites go to each store in its own way

Steam: the file `cloud-storage-namespace-1.json` of the Mac's Steam, only while that Steam is closed, else it writes its
own version over it. GOG: plain GET requests to `account/tags`; POST gives 403. Epic: the library's static collection;
its records do not always name the app, so games are matched by namespace and item, and a mark without a name can be
removed only by a path without one (404 otherwise).

## FPS of OpenGL games

Metal's HUD does not see OpenGL games (DirectX 9 through WineD3D): their FPS comes from Wine's own `+fps` log
(`monitor.WineFps`).

## Two Steams on one Mac sign each other out, cloud saves are lost

Two computers are fine; two Steams on one Mac come from one address, so the server signs out the first (`Session
Replaced` in its connection_log) and it never signs in again by itself. So only one is open at a time (`one_steam.py`,
the user's rule of 2026-12-23): the Mac's Steam closes the normal way before Windows Steam starts, and opens again after
it if it was open before. `data/mac_steam_away.json` remembers that through a crash. For a Mac game Windows Steam closes
and stays closed. A Steam with a running game, a moving download or an upload of saves is not cut off: Play says why it
waits. The Mac's Steam opened by hand during a Windows game is closed and comes back after the game; the game itself
goes on. Every start of Windows Steam must go through `one_steam`, never `steam_client.start` directly.

## Assassin's Creed 2 ignores a DualSense

It sees the controller (DirectInput, named "Wireless Controller"), writes a wrong button layout for it into
`Assassin2.ini` and stays on the keyboard. `recipes/controller.json` has the layout that works: the one the game ships
for "Controller (XUSB Gamepad)", since Wine shows the DualSense as an Xbox pad. Steam Input has to be on its default:
forced on, it hides the controller, and the game goes back to the keyboard by itself. In `localconfig.vdf`
`UseSteamControllerConfig` 1 is the default, 0 forced off, 2 forced on (read from controller.txt). Confirmed by a player,
with vibration, over Bluetooth.

## When Windows Steam closes

Whose Steam is it? If its window was open before the game, it is the person's: it stays after the game, and closes 10 min
after its window is gone. If McGames started it for the game, `steam_keeper` closes it 30 s after the game, once
`cloud_log.txt` shows the saves uploaded (10 min at most); with its window open only when another program has been in
front for 5 min (`native/windows.swift`), since the person may be setting up a controller there. It also stays for a live
download, and 10 min after a sign-in, install or failed start. A Mac game or the Mac's Steam opened by hand closes it at
once. "Bring back Steam for Mac" is on its card in the bottom bar.

## Steam asks a question behind the scenes

Steam runs hidden, and before the first start it may ask something (a licence, Steam Input). `Player.watch_question`
shows its window; the player answers.

## FPS that sits on one value

FPS that sits on one value is a limit, not a weak processor (`advisor.fps_cap`).

## DXMT version

DXMT is 0.81, newer than Whisky's 0.80. `gamedeck/engine_dxmt.py` installs or restores it; Whisky accepts only D3D DLLs without
Wine's builtin marker.

## Steam drops early commands

Steam drops commands sent before "System startup time" appears in its console log (`steam.is_ready`).

## FPS of a session is split by settings

A session's FPS is split by settings (`advisor.segments`): resolution, level, held FPS limit. One mean over a whole
session once showed 35 for a game locked at 30.

## Game language

Game language: Steam reads `UserConfig.language` of a manifest only at start-up, so Steam is closed for the change. Epic
gets `--language` at launch. Some games keep their own language (`language` in `recipes/graphics.json`).

## Language of the Steam client

Steam client language in the bottle needs two registry keys: `Valve\Steam` and `Valve\Steamsteamglobal`. The first alone
leaves the client's windows in the old language.

## Rockstar launcher: white sign-in page, failed to initialize

Rockstar launcher: starts only on DXMT ("failed to initialize" otherwise). Its sign-in page stays white, because no
translator here draws into another process's window; `native/rockstar-helper.c` stands in for `SocialClubHelper.exe` and
adds `--in-process-gpu`. The original is `SocialClubHelper_real.exe`.

## Epic games that need the Rockstar launcher

Epic games that need the Rockstar launcher: it accepts them only from a parent process named `EpicGamesLauncher.exe`;
otherwise it opens its own shop, where the Epic copy looks unbought. `native/epic-parent.c` is that parent
(`GAMEDECK_PARENT` in `native/whisky-wrap`). Ownership is still checked with Epic through the one-time code from
legendary, so the Epic store itself is not needed.

## GTA V and BattlEye

GTA V: BattlEye hangs at "Updating...", so `recipes/curated.json` passes Rockstar's own `-nobattleye` (story mode only).
`PlayGTAV.exe` and `*_BE.exe` do not count as the running game (`STARTERS` in `monitor.py`).

## GTA V crashes inside D3DMetal

A game started by another launcher does not get Whisky's DLL choices. After the GPTK import GTA V drew through DXMT but
loaded D3DMetal's `d3d12` and `nvapi64`, and died inside D3DMetal as the story began (0xc0000005).
`bottle.keep_off_d3dmetal` switches those DLLs off for the game's own exe.

## Rockstar service stops answering with AVX

Never set `ROSETTA_ADVERTISE_AVX=1` for the Rockstar launcher: its service stops answering ("Failed to connect to the
Rockstar Games Library Service"). Environment written by `write_settings` stays until removed.

## GTA V silently on D3DMetal, froze or crashed at random

A game started by another launcher does not inherit Whisky's DXMT rules: `bottle.use_own_translator` writes them for the game's
own exe. Without them GTA V silently ran on D3DMetal and froze or crashed (0xc000001d in the intro video) at random.
Check what is really loaded with `vmmap <pid> | grep winemetal`.

## EA, Ubisoft Connect and Battle.net with Whisky's standard settings

- **EA** dies 2-3 seconds after its start in D3DMetal, which a program without DLL rules gets. DXVK shows its window.
  Its folder `EA Desktop/EA Desktop` is a Windows link that macOS does not follow: `apps.program` looks into the
  version folders. Its `EABackgroundService.exe` outlives a crash, and beside it the next
  window stays empty: `Clients.end_leftovers`.
  With DXVK it still dies in some starts, in `objc_release` on the program's Cocoa thread, soon after it closed a trial
  graphics window (6 logs, the same address; GOG Galaxy and installers too). The cause is in the engine and not fixed.
  A game started through Steam then ends without a word: `Player.watch_service` starts both again.
- **Ubisoft Connect** stays white with WineD3D and `UplayWebCore.exe` keeps 50-70% of a core busy. DXVK draws it.
- **Battle.net** shows its spinning logo for ever: each page process ends at `libcef+0x16d00e1` (WineHQ bug 59839),
  where Chromium expects `VirtualProtect` to report a written page as `PAGE_READWRITE`. `WINE_SIMULATE_WRITECOPY=1`
  makes the engine do that. Its pages also need DXVK.

## Mass Effect Legendary Edition: a running game that `ps` does not name

Its menu starts the games with a command line that begins with a space, so the program's name is empty and `ps` shows
the first argument (`-NoHomeDir`). `monitor.nameless` finds the .exe that is mapped into the process instead.

The menu stays open beside the game and after it, and Steam and EA count it as the game. Closing Steam then leaves the
menu without its store, so `Running.games` counts an open menu too (`monitor.MENU`); a session is only the game itself.

## Old games: a MacBook's screen has no 640x480, 800x600 or 1024x768

macOS offers such a screen only sizes of its own shape, from 960x600 up, so `ChangeDisplaySettings` answers -2 and an old full-screen game ends
with an error, a black screen or a picture in the corner. The log line is `NtUserChangeDisplaySettings Changing ... returned -2`; `advisor` names it as
`screen_mode`, and the page says what to choose. What helps: the game's own settings file with a size that exists (`replace` in
`recipes/curated.json`; `{w}`, `{h}` = the chosen monitor, `home` = a file in the person's Windows folder). Fallout 1 and 2 take 1024x640, Arx Fatalis and
Defense Grid the whole screen. Fallout copies its settings into `AppData/Roaming` at the first start, so they must be right before it. Its double scaling
needs an even height and fails at 1169. An outer monitor may lack 1024x640: not tested.

Wine can imitate the old sizes (`HKCU\Software\Wine\X11 Driver`, `EmulateModeset=Y`), but only for the whole bottle and after a restart of it, a rule for one
program does nothing. Everything drawn with OpenGL is then enlarged twice and cut. With `Direct3D\renderer=vulkan` Defense Grid was right, Fallout and
Castlevania crashed. So McGames does not use it.

A game without the focus gives the Mac its own size back, and its picture sits in the corner of a grey screen. That is no fault: bring it to the front before
judging a picture.

## DOS games (DOSBox)

`dosbox.py` changes three values before each start, and only where the shipped file still says `output=overlay` or `ddraw`: DirectDraw crashes inside WineD3D
(page fault in DOSBox), so `opengl`; `fullresolution` becomes `desktop`; smoothing filters become `normal2x`, because `super2xsai` left Daggerfall
a small, cut picture. GOG's DOS games keep their `.conf` files in `gog-support/<id>/app`, and only GOG's own installer copies them out: `gog.complete`.
FPS of a DOS game in the bar is how often DOSBox redraws. A still menu gives 9 to 20, that says nothing about speed.

## Epic: games for phones, games of EA

Epic's library also has Android games (LIMBO, Double Dragon Trilogy, KOTOR): `releaseInfo` names only "Android", there is no file for a computer.
`legendary list` leaves out what EA and Ubisoft hand out themselves unless it is asked with `--third-party`.

## DOOM 64: the world stays black on Vulkan

Weapon and numbers are there, walls are not (KEX engine, MoltenVK). DirectX 11 through DXMT is right. `+r_rhirenderfamily` on the command line is
ignored, so the recipe writes `kexengine.cfg`, also before the first start.

## Pages of games in the stores

`shop.py` opens the page in the program that serves this copy (`steam://store/<id>`, `com.epicgames.launcher://store/p/<page>`, Galaxy's
`goggalaxy://openStoreUrl/<address>`), else in the browser. Epic names no page in the data of a game. Its public list knows two thirds, PCGamingWiki
nearly all others; the rest get a search in the browser, because Epic's program ignores the address of a search. Checked by hand: Windows Steam,
Mac Epic. Windows Epic asks for its own sign-in first. Galaxy not tried.

## What goes on, in the bottom bar

One function, `doing` in `web/format.js`, says what happens to a game (starts, downloads, is removed), for the bar, the cards and the buttons. The ring
fills when the store tells the share, else a quarter of it turns; a download that stands still does not turn. Steam's log tells of a yes to its question
about a removal but not of a no, so `removals.py` watches the question itself: a new small window of Steam (648x224), found by size, because macOS gives
window titles only to programs that may record the screen. Closed and the game still there after 10 seconds = no. Tried with Windows Steam; not with the
Mac's.

## The Mac from a DualSense

`native/app/Remote.swift` reads the touchpad through Apple's GameController 120 times a second and posts mouse and key events; macOS allows that only
after the person turns McGames on under Accessibility. The values are read, not awaited: the page inside the app listens to the same controller. It is
quiet while a library game runs or starts, while a Windows program of no store runs, and while the app in front is a game by its category or folder.
A Mac game that is not in the library and does not call itself a game is not noticed. In McGames' own window Cross stays "press", see `web/pad.js`.
Over Bluetooth a DualSense starts with a short report (id 1, 10 bytes) without the touchpad; GameController then shows both fingers at -1, 1. Reading
feature report 5 brings the full one (id 0x31), and an untouched pad reads 0, 0.
