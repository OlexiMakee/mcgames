# Native parts: Swift, C, shell

Written by `tools/map.py`, not by hand.

## app/App.swift: The window, the menu bar, the shortcut, and what macOS lets only an app do: focus, monitors, the microphone question

[native/app/App.swift](../native/app/App.swift)

- class `App`: The window, the menu bar, the shortcut, and what macOS lets only an app do: focus, monitors, the microphone question
- func `tr`
- func `applicationDidFinishLaunching`
- func `paint`: The title bar shows the window's own color, so it takes the page color of the theme in style.css
- func `page`
- func `failed`
- func `toggleHud`
- func `toggleSide`
- func `focusGame`: Dark Souls ignores the controller until its window is active, and a game started from here opens behind us
- func `askAfterGame`: The game has just closed, so the question may come forward; once per session
- func `follow`: A window dragged to another monitor becomes the choice for the next start
- func `reportMic`: The settings page shows what macOS remembers; only this process can ask
- func `updateRemote`: The Mac from the controller
- func `leave`: The Python side has put everything into the Trash; what macOS keeps for the app goes here
- func `poll`: Once a second
- func `hotkey`: Carbon hot keys work over a full-screen game without the Accessibility permission
- func `menu`
- func `add`
- func `applicationShouldTerminateAfterLastWindowClosed`: Closing the window keeps recording the running game; Quit ends it
- func `applicationShouldHandleReopen`
- func `applicationWillTerminate`

## app/Overlay.swift: Numbers over the game: click-through, never takes focus, follows into full-screen spaces

[native/app/Overlay.swift](../native/app/Overlay.swift)

- class `NotchShape`: The notch's own outline: round corners below, and above the sides flow outwards into the edge of the screen
- class `Overlay`: Numbers over the game: click-through, never takes focus, follows into full-screen spaces
- func `line`
- func `value`
- func `gb`
- func `show`

## app/Page.swift: The launcher's page

[native/app/Page.swift](../native/app/Page.swift)

- class `PageView`: The launcher's page
- class `PageRules`: Links lead to the browser; the window itself never leaves the launcher's page
- func `webView`
- func `webView`
- func `webViewWebContentProcessDidTerminate`: The page's own process ended, for example when memory ran out: show the page again instead of an empty window

## app/Place.swift: The folder for Windows games: asked once at the first start, remembered by the Python side (place.py)

[native/app/Place.swift](../native/app/Place.swift)

- class `Place`: The folder for Windows games: asked once at the first start, remembered by the Python side (place.py)
- func `tr`
- func `ask`
- func `ready`: True once there is a folder; false when the person chose to quit
- func `take`
- func `pick`
- func `free`

## app/Remote.swift: The Mac from a PlayStation controller: its touchpad is a touchpad, Cross is the space bar, its arrows are arrows

[native/app/Remote.swift](../native/app/Remote.swift)

- class `Remote`: The Mac from a PlayStation controller: its touchpad is a touchpad, Cross is the space bar, its arrows are arrows
- func `update`: Once a second
- func `now`
- func `begin`
- func `end`
- struct `Touch`
- func `look`
- func `finger`
- func `corner`
- func `press`
- func `key`
- func `wake`: Over Bluetooth a DualSense sends a short report without the touchpad until someone reads its calibration; then both fingers seem to rest in the upper left corner
- func `changed`
- func `move`
- func `way`
- func `point`
- func `click`
- func `scroll`

## app/Screens.swift: The monitor that shows most of the program's biggest window

[native/app/Screens.swift](../native/app/Screens.swift)

- func `screen`: The monitor that shows most of the program's biggest window
- func `shared`

## app/Server.swift: The Python side: starts it, asks it, tells it

[native/app/Server.swift](../native/app/Server.swift)

- class `Server`: The Python side: starts it, asks it, tells it
- func `owns`
- func `start`: `ready` once it answers, `stopped` if it ends by itself
- func `stop`: The server holds our end of this pipe and quits when it closes
- func `request`
- func `live`
- func `post`

## app/main.swift: Starts the window

[native/app/main.swift](../native/app/main.swift)

## displays.swift: displays -> JSON list of connected monitors

[native/displays.swift](../native/displays.swift)

- func `ids`
- func `key`: Display numbers can change between connections; vendor, model and serial do not

## icon.swift: Draws the app icon: swift icon.swift <out.iconset> <Quantico-Bold.ttf>

[native/icon.swift](../native/icon.swift)

## sensors.swift: One JSON line per second: load, memory and temperatures

[native/sensors.swift](../native/sensors.swift)

- struct `KeyInfo`
- struct `Version`
- struct `Limits`
- struct `Request`: Field order and padding mirror the AppleSMC driver's 80-byte request
- class `SMC`
- func `call`
- func `float`
- func `hottest`: Hottest plausible core: idle cores report nonsense such as 0 or negative values
- func `chip`
- func `ticks`
- func `ramUsedMB`: Same formula as "Memory Used" in Activity Monitor: app + wired + compressed
- func `swapMB`
- func `gpu`

## sound.swift: sound -> JSON list of sound devices sound play <id> -> two short soft tones on that device sound listen <id> -> records 3 seconds, keeps nothing, prints the loudest level from 0 to 100

[native/sound.swift](../native/sound.swift)

- func `address`
- func `text`
- func `number`
- func `list`
- func `use`
- func `play`
- func `listen`

## windows.swift: windows -> {"pids": processes with a real window on the screen, "front": the one whose window is on top, or 0, "questions": {window: process} of windows as small as a question, on any desktop}

[native/windows.swift](../native/windows.swift)

## epic-parent.c: EpicGamesLauncher.exe: starts the program given as the first argument and stays its parent until it ends

[native/epic-parent.c](../native/epic-parent.c)

## rockstar-helper.c: Starts the real SocialClubHelper with --in-process-gpu: no translator here can draw into another process's window

[native/rockstar-helper.c](../native/rockstar-helper.c)

## sound-guard.c: Loaded into every Windows program by the engine's start program (gamedeck/engine_sound.py)

[native/sound-guard.c](../native/sound-guard.c)

## vibration/p.c: xinput1_3 proxy: strengthens and sustains vibration, passes everything else to Wine's xinput1_4

[native/vibration/p.c](../native/vibration/p.c)

## window-follow.c: Borderless window that fills whichever monitor the player drags it to: window-follow.exe <window class> <x> <y> x, y = a point on the monitor to begin with

[native/window-follow.c](../native/window-follow.c)

## window-place.c: window-place.exe <program.exe> <x> <y>: puts the window of that running game on the monitor at x, y and leaves

[native/window-place.c](../native/window-place.c)

## build.sh: Builds McGames.app from source and puts it into Applications

[native/build.sh](../native/build.sh)

## sign.sh: Signs the app with a certificate made on this Mac, so macOS knows the next build as the same app and keeps the microphone answer

[native/sign.sh](../native/sign.sh)

## legendary: legendary with the app's own Python

[native/legendary](../native/legendary)

## whisky-wrap: legendary calls: whisky-wrap <game.exe> <args...>; Whisky needs "--" before the game's arguments

[native/whisky-wrap](../native/whisky-wrap)
