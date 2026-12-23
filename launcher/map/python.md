# Program: Python modules

Written by `tools/map.py`, not by hand.

## __init__.py: McGames: plays Windows games on a Mac

__init__.py. [gamedeck/__init__.py](../gamedeck/__init__.py)

## __main__.py: Command line: python -m gamedeck <command>

__main__.py. [gamedeck/__main__.py](../gamedeck/__main__.py)

- `run_setup`: Progress for the terminal; the window has its own
- `main`

## advisor.py: Pure rules over one finished session: measurements + log signatures -> suggestions

advisor.py. [gamedeck/advisor.py](../gamedeck/advisor.py)

- `scan_log`: Count known problems
- `percentile`
- `segments`: FPS for each group of settings used in one session: [{resolution, level, fps_cap, fps_avg, ...}], longest first
- `summarize`: samples: [{fps, gpu, cpu, rss_mb, swap_mb, thermal}] with None for missing readings
- `fps_cap`: The limit the game holds, set by the player, the game or vsync: most readings sit on one round value
- `from_feedback`: What the player saw beats what the counters say
- `advise`: tried: backends that already crashed or ran worse for this game; never proposed again

## apps.py: The Windows programs of the stores

apps.py. [gamedeck/apps.py](../gamedeck/apps.py)

- `installed`
- `programs`: Everything that needs SETTINGS: the launcher is started by its installer, by itself and by its updater
- `fix_galaxy`: Its pages stay blank when the graphics chip draws them
- `prepare`: What an extra launcher needs to work in Wine. -> True when nothing is left to do
- `installer`
- `install_command`: The program to run and its arguments; Windows opens an .msi with its own installer program
- `installing`: The app whose installer window is open now, also after the launcher was restarted. msiexec serves many installers, so it counts only for the app that was `started` here
- `download`

## bottle.py: What McGames writes inside the Windows folder: rules in its registry, and where the person's files are

bottle.py. [gamedeck/bottle.py](../gamedeck/bottle.py)

- `override_dll`: Per-game Wine DLL choice. "" switches the DLL off, "b" is Wine's own, "n,b" prefers the game's
- `no_crash_window`: Wine's "Program Error" window keeps a crashed game alive until someone closes it
- `keep_off_d3dmetal`: Whisky does this only for the program it starts itself, not for a game that a launcher starts
- `dxmt_ready`: True if each of these programs has all the rules that keep_off_d3dmetal and use_dxmt write
- `use_dxmt`: Whisky points only the program it starts at DXMT
- `section`: This program's DLL rules in user.reg
- `set_client_language`: Steam's own language in the bottle: the first key serves games, the second the client's windows
- `without_steam_overlay`: Steam's overlay calls SwapDeviceContextState, which DXMT does not have: the game dies with its first frames
- `users_dir`: Windows home folder of the bottle: the one with the freshest AppData

## choices.py: What the player chose for each game, and what the launcher has already written for it

choices.py. [gamedeck/choices.py](../gamedeck/choices.py)

- `everything`
- `of`
- `save`
- `forget_written`
- `overlay_on`: The game's own choice, else the common setting
- `set_overlay`

## clients.py: The programs of the stores, on both sides: which are open, what keeps them open, open and close them by hand

clients.py. [gamedeck/clients.py](../gamedeck/clients.py)

- `mac_app`: Where the Mac's own program is, or None
- `main_process`
- `programs`
- `why`: What keeps a running client open, most important first
- class `Clients`:
- `Clients.installed`
- `Clients.game`
- `Clients.state`: [{id, on, side, why, mb, free, opening}] of every client that is installed or open. free: it may be opened now
- `Clients.opening`: Asked to open and no window yet
- `Clients.windows_busy`: A Windows game runs or starts
- `Clients.open`
- `Clients.second_try`: Wine now and then drops a program in its first seconds
- `Clients.close`: Asked by the person

## compat.py: Public compatibility evidence

compat.py. [gamedeck/compat.py](../gamedeck/compat.py)

- `norm`
- `clean_title`
- `title_variants`
- `template`: Fields of the first {{name ...}} wiki template, nested templates kept inside values
- `plain`
- `d3d_versions`
- `parse_pcgw`
- `steam_id`: The game's number in Steam, also for a copy from Epic: reports of players are filed under it
- `parse_apps`: {store: [extra launcher]} from the third column of the store table
- `parse_players`: Reports of real Macs from one macgamingdb.app page
- `parse_agw`
- `highball_value`: perfect, playable or unplayable, as one entry of Highball's database puts it; None when it does not say
- `highball`: Highball's open database: outcomes on Macs (CC0) and odds derived from ProtonDB (ODbL 1.0, Linux only)
- `highball_report`: One player's report in the shape of parse_players, without anything about who wrote it
- `highball_reports`: What players reported through Highball (CC0): {Steam id or name: [report]}, the latest of a player for a translator
- `whisky_db`
- `bridgeplay`
- `players`: One page per game, by Steam id
- `refresh`: Fetch every source; one dead source must not lose the others
- class `Evidence`: Read-only view over the cached sources
- `Evidence.for_game`

## displays.py: Connected monitors, and which one a game opens on

displays.py. [gamedeck/displays.py](../gamedeck/displays.py)

- `connected`
- `choose`: The wanted monitor if it is connected, else the main one
- `number`: How Windows counts it: the main monitor is 0, the others follow in macOS order

## engine.py: The Windows engine: the only door to the program that runs Windows programs on this Mac

engine.py. [gamedeck/engine.py](../gamedeck/engine.py)

- `facts`: Versions and the DirectX translators that it has
- `plist`
- `folder`
- `has_folder`
- `adopt`: Games kept from an earlier McGames: its settings are gone, but the only Windows in the folder is the right one
- `registered`
- `ensure_registered`: Whisky's app can write back an old bottle list; re-adding is cheap and idempotent
- `command`: `wait`: until the program ends; without it Whisky returns as soon as the program has started
- `run`: A short job
- `start`: A program that lives on by itself, its output in the log of `tag`
- `start_steam_game`
- `wrapper_environment`: For the program that calls WRAPPER
- `prepare`: Whisky deploys the program's DLLs into the bottle and returns the shell command that starts it
- `applaunch`: Steam command with the game's own DLLs in place
- `is_command`: This line of `ps` is a start made here
- `kill`: End every Windows program of this folder and nothing from other ones: its own Wine server does it
- `settings_file`: Whisky names the file '<stem>-<first 4 bytes of sha256(bottle-relative path)>.plist'
- `read_settings`
- `write_settings`: Replace only the keys gamedeck manages; keep what the user set in Whisky
- `log_sizes`
- `new_log_lines`
- `own_files`: What it put on this Mac
- `forget_folders`: Off Whisky's list; the folders themselves stay

## engine_dxmt.py: A newer DXMT inside Whisky's engine

engine_dxmt.py. [gamedeck/engine_dxmt.py](../gamedeck/engine_dxmt.py)

- `targets`: (source, path inside LIBS). winemetal is Wine's half and must match the DLLs
- `like_original`: Whisky refuses D3D DLLs that carry Wine's builtin marker, and upstream releases do
- `put`
- `current`
- `install`

## engine_fix.py: Corrections to Whisky's Wine engine, and a copy of the last engine that took them

engine_fix.py. [gamedeck/engine_fix.py](../gamedeck/engine_fix.py)

- `blocks`
- `moved`: The same instructions `by` bytes further: addresses are relative to the place, so they change by the opposite
- `calls`: Library functions called in this block, in order
- `unlock_first`: B before A
- `corrected`
- `correct`: True when the engine has the correction
- `stamp`: What tells one engine from another: its version and the two files that McGames changes in it
- `clone`: APFS shares the blocks, so the copy of 1.5 GB takes no space until Whisky replaces its own
- `weight`: (files, bytes): the same before and after a copy, unless something was writing into the folder
- `keep`: Remember this engine if it is corrected
- `restore`: The remembered engine instead of one that no correction fits
- `ensure`: The engine with the correction, or the remembered one. idle(): no Windows program runs

## engine_setup.py: Brings the engine to a new Mac

engine_setup.py. [gamedeck/engine_setup.py](../gamedeck/engine_setup.py)

- `has_engine`
- `add_whisky`
- `add_engine`
- `add_dxmt`
- `fix_engine`
- `add_bottle`: Whisky makes the bottle in its own folder; the games are big, so it moves next to the launcher
- `listed`

## epic.py: Epic library

epic.py. [gamedeck/epic.py](../gamedeck/epic.py)

- `cached_library`
- `legendary`
- `signed_in`
- `launchers`: Epic says itself which games it hands over to another company's program
- `size`: {disk, download} from the list of files that Epic would send
- `online_library`
- `has_account`
- `installed`: Read from legendary's own list
- `of_client`: {app: copy} of what Epic's own launcher in the bottle has installed
- `of_mac_client`: {app: copy} of what Epic's own Mac launcher has installed
- `adopt`: Take a game that Epic's launcher installed into legendary's list, so that it can be started from here
- `uninstall`: legendary drops the game from its list even when files could not be deleted, and only its log says so
- `login`
- `logout`
- `install_command`
- `installing`: Apps whose download runs now; it is detached and survives the launcher window
- `progress`: Numbers from legendary's output: {percent, done, total, speed, eta} in bytes and seconds
- `interrupted`
- `launch_command`

## files.py: Files of other programs: replaced in one step, copied aside before a change, read from the end

files.py. [gamedeck/files.py](../gamedeck/files.py)

- `replace`: A crash or a full disk half-way leaves the old file, never half of the new one
- `backup`: Copy aside what is about to change
- `head`: The first `size` bytes as text, "" without a file
- `tail`: The last `size` bytes as text, "" without a file
- `size`: Counted once for each state of the folder: a big game has many thousands of files

## game_languages.py: The language games start in: what is offered, what was chosen, and handing it to Steam or to the game's own file

game_languages.py. [gamedeck/game_languages.py](../gamedeck/game_languages.py)

- class `GameLanguages`:
- `GameLanguages.state`: What the page offers
- `GameLanguages.chosen`: Chosen for the game, else the common one when the game has it, else None = leave as is
- `GameLanguages.choose`
- `GameLanguages.manifest`
- `GameLanguages.of_store`: What the settings page shows: the chosen language, else the one Windows Steam uses now
- `GameLanguages.pending_clients`: Steam clients whose own language differs from the chosen one
- `GameLanguages.pending_games`: {where: [(manifest, language)]} for installed Steam games set to another language
- `GameLanguages.sync`: Steam reads a game's language only at start-up, so it is closed for the change
- `GameLanguages.write`
- `GameLanguages.sync_soon`: Not while a game runs: the next start of any game does it instead
- `GameLanguages.apply`: Before a start

## gog.py: GOG library, downloads and installed games. gogdl, the free downloader of Heroic, does the sign-in and the files

gog.py. [gamedeck/gog.py](../gamedeck/gog.py)

- `command`
- `environment`: gogdl keeps what it knows about installed games there
- `gogdl`
- `has_account`
- `code_of`: The code itself, or the address of the page on which the sign-in ends
- `login`
- `credentials`: Refreshed by gogdl when they are too old
- `owned_ids`
- `product`: None for DLCs, packs and extras: only a game can be started
- `products`
- `library`: {id: game}, or None when GOG could not be asked; the list from last time stays then
- `info`: GOG's description of one copy
- `main_task`: {exe, args, folder} of GOG's own play button
- `find`: (folder of the copy, its info files)
- `bases`
- `installed`
- `mac_app`
- `download_size`: gogdl's answer: '*' is common to all languages, one more part is the language
- `install_command`
- `installing`: Ids whose download runs now; it is detached and survives the launcher window
- `progress`: Numbers from gogdl's output: {percent, done, total, speed, eta} in bytes and seconds
- `interrupted`: A download broke off and can go on. gogdl leaves a list of finished files in the game's folder, but not whose it is; `done` is the progress of the game asked about, so that an old log of a finished one does not count
- `forget`: Otherwise the next download would fetch only what changed since the removed copy

## graphics.py: Writes a game's own graphics settings before launch, for games that keep them in text files

graphics.py. [gamedeck/graphics.py](../gamedeck/graphics.py)

- `engine`: unreal | unity | None, from files every game of that engine ships
- `edit_ini`: Set {section: {key: value}} and keep every other line, comment and order
- `xml_lines`: (section, match or None, line) for every line; a section is the enclosing element
- `edit_xml`: Like edit_ini, but only for values the file already has: the game writes them all itself
- `edit`
- `read`
- `write`
- `replace`: Fixed one-line edits of a game's own text file, such as which DirectX its launcher picks
- `unreal_targets`: Config files of the game's project; both folder names when the game has not run yet
- `plan`: -> [(file, {section: {key: value}})]; empty = this game is not supported
- `fit`: Match the game's resolution to the monitor it opens on
- `picks_monitor`: True if the game's own settings say which monitor it opens on
- `followed`: Window class of a game that native/window-follow.c keeps full-screen on the monitor the player drags it to
- `always_fits`: Borderless games cover the monitor only at its exact size
- `on_auto`: True if the game threw our level away and chose its own, as GTA V does when the graphics card's name changes
- `set_output`: Write the monitor number, 0 = main
- `crashed`: True if the game wrote its own crash report after that moment
- `has_language`: Some versions of a game lack a language the store lists
- `write_language`: For games that remember their own language and ignore Steam's after the first run
- `ready`: Steam Cloud keeps some settings files: creating one before the first sync would raise a cloud conflict
- `number`
- `values`
- `current`: What the game's file says now -> {resolution, level}; level "custom" = the player changed something. {} = this game's settings can't be read
- `was_reset`: True if the game threw most of the values away
- `apply`: True if any file changed

## hardware.py: Facts about this Mac and the installed free tools

hardware.py. [gamedeck/hardware.py](../gamedeck/hardware.py)

- `parse_gamepads`: Joysticks (usage 4) and gamepads (5)
- `gamepads`
- `disk`
- `detect`

## history.py: Finished sessions and the player's answers about them

history.py. [gamedeck/history.py](../gamedeck/history.py)

- `sessions`
- `by_game`: {key: [sessions, oldest first]}, each with the player's answer attached
- `add_feedback`
- `fps_table`: Latest result for each group of settings, newest first

## hud.py: Apple's Metal HUD as an FPS meter: free, built into macOS, works in any Metal game, Wine ones included

hud.py. [gamedeck/hud.py](../gamedeck/hud.py)

- `toggle`: Reaches every process with a loaded HUD, so use it only when a native game is the sole one
- `parse`: -> (seconds of day, pid, frame number, the game's video memory in MB) or None
- `parse_wine`
- `fps`: Frames per second between two log lines of one process
- `stream`
- `set_mac_app`: Native games start through Steam, so the HUD is switched per app, before launch

## installs.py: Downloads and removals: games, the extra launchers some games need, and the common parts

installs.py. [gamedeck/installs.py](../gamedeck/installs.py)

- class `Games`:
- `Games.install`
- `Games.uninstall`: The person has confirmed it in the window
- `Games.downloads`: {key: numbers for the bar}. {"stopped"
- class `Components`: The extra launchers of one game
- `Components.state`
- `Components.install`
- `Components.add`: The bottle has to exist, and an installer beside a running game would change its DLLs
- `Components.work`
- `Components.one`
- class `CommonParts`: Whisky, Wine, DXMT, Windows Steam
- `CommonParts.install`
- `CommonParts.work`

## languages.py: Game languages: what a game offers, and what Steam is told to run it in

languages.py. [gamedeck/languages.py](../gamedeck/languages.py)

- `from_store`: Steam store API rows -> {id: audio}
- `from_wiki`: PCGamingWiki localization table -> {id: audio}. "hackable" is a fan patch, not a menu option
- `order`
- `offered`: What the store says; the wiki covers Epic. [] = unknown
- `steam_language`: Language in an appmanifest; Steam's default is English
- `client_language`: Language of the Steam client itself; None before its first start
- `set_mac_client_language`
- `set_steam_language`: Steam compares UserConfig with MountedConfig at start-up and downloads what the new language needs

## learning.py: What a finished session teaches: advice from the numbers and from the player's answer

learning.py. [gamedeck/learning.py](../gamedeck/learning.py)

- class `Learning`:
- `Learning.of`
- `Learning.session_ended`
- `Learning.give_feedback`: rating good|ok|bad, or None when the player skipped the question
- `Learning.suggest`
- `Learning.decide`
- `Learning.previous`

## library.py: One game table from all stores

library.py. [gamedeck/library.py](../gamedeck/library.py)

- `load`
- `scan`: Ownership and names
- `installed`: Live state, read on every request: manifests are tiny local files
- `refresh`

## mac_steam.py: The Mac's own Steam client: is it up, is it signed in, restart it

mac_steam.py. [gamedeck/mac_steam.py](../gamedeck/mac_steam.py)

- `running`
- `stop`: The normal way, so it finishes its own work
- `start`
- `states`: [(state, line)] in the order Steam wrote them
- `replaced`: Another Steam took the account and this one has not come back
- `signed_in`
- `lost`: The other Steam holds the account now
- `read`
- `reclaim`: Restart this Steam if it is open and lost its account to the other one

## macho.py: The little of Apple's program format that a correction needs: where a function is, which library calls it makes

macho.py. [gamedeck/macho.py](../gamedeck/macho.py)

- class `MachO`: One 64-bit Intel program
- `MachO.function`: (offset, end) of a function; it ends where the next one begins
- `MachO.called`: The library function behind the call whose four address bytes are at this offset, or None

## monitor.py: Watches for running library games, however they were started, and records each session

monitor.py. [gamedeck/monitor.py](../gamedeck/monitor.py)

- `full_path`: A script may start its program as ./dosbox/dosbox, as GOG's Mac games do, and ps shows just that
- `processes`
- `windows_running`: Any Windows program: a game, a store, Wine's own services
- `game_programs`: Names of the game's own programs in its folder, without starters and helpers
- `windows_part`: The folder as it ends in a Windows path
- `find_games`: {key: heaviest process that runs from that installed game's folder}
- `swap_grows`: macOS has moved at least `mb` more to the disk within the last `seconds`
- `find_game`: (key, row) of the heaviest running game, or None
- class `Sensors`: Whole-Mac load, memory and temperatures from native/sensors.swift, one reading per second
- `Sensors.start`
- `Sensors.stop`
- class `Fps`: Latest FPS per process, fed by the system log
- `Fps.start`
- `Fps.stop`
- `Fps.feed`
- `Fps.get`
- class `WineFps`: FPS of an OpenGL game from Wine's log
- `WineFps.get`
- class `Monitor`:
- `Monitor.run`
- `Monitor.setup`
- `Monitor.record`

## net.py: Requests to public services: text, JSON and files, without anything about the person in them

net.py. [gamedeck/net.py](../gamedeck/net.py)

- `get_text`
- `get_bytes`
- `get_json`
- `query`
- `fetch`: A file over HTTPS
- `installer`: A pinned file: {url, sha256}

## one_steam.py: Only one Steam at a time, the Mac's or the Windows one: both use one account from one address, so the server signs out whichever came first, and that one loses cloud saves

one_steam.py. [gamedeck/one_steam.py](../gamedeck/one_steam.py)

- `uploading`: Games whose saves are still on their way to the cloud
- `saves_pending`
- `newest`
- `downloading`: A game of this Steam is on its way and data still arrives
- `refuse_if_busy`: Its games, downloads and saves come first
- `away`: The Mac's Steam made way and is still owed its return
- `send_away`: Close the Mac's Steam and remember to open it again
- `make_way`
- `start_windows`
- `open_windows`
- `to_mac`: Before anything the Mac's Steam is asked for: the Windows one closes
- `back`: Windows Steam has closed: open the Mac's one again if it made way

## paths.py: Two kinds of places

paths.py. [gamedeck/paths.py](../gamedeck/paths.py)

## place.py: The folder the person chose for Windows games, and where that choice is remembered

place.py. [gamedeck/place.py](../gamedeck/place.py)

- `base`: Up to 0.3 the launcher's source was in the folder and the games inside it
- `ours`
- `suggested`
- `remembered`
- `folder`
- `state`: chosen: nothing to ask. missing: the folder is gone, for example its disk is not connected. new: first start
- `remember`
- `links`: Windows in Wine needs symbolic links, which disks formatted as exFAT or FAT do not have
- `choose`: Take an empty or an earlier folder as it is; in any other one make a folder of our own. -> the folder
- `main`: `state` or `choose <folder>`, asked by the window before anything else starts

## play.py: Play: puts everything a game needs in place, in the right order, and starts it on the chosen monitor

play.py. [gamedeck/play.py](../gamedeck/play.py)

- `setup_state`: Everything the game needs beyond its own files, in the order Play puts it in place
- class `Player`:
- `Player.launch`: One game at a time: two would share the memory and the same bottle DLLs
- `Player.start`
- `Player.prepare`: The Windows side: the engine, extra launchers, the game's files and settings. -> the profile used
- `Player.use_display`: Tell the game its monitor and match the resolution to it
- `Player.follow_window`: Put the running game on the chosen monitor and let its window follow the player from there on
- `Player.window_moved`: The player dragged the game to another monitor
- `Player.set_display`
- `Player.watch_question`: Steam runs hidden, and a question it asks before the start (about the controller, the cloud) stays unseen
- `Player.watch_sound`: macOS 26 sometimes kills an Intel program that opens the sound device a second time: a check fails inside Apple's own audio library (caulk, maybe_create_free_node)

## proc.py: Programs that must outlive the launcher window, and waiting for them

proc.py. [gamedeck/proc.py](../gamedeck/proc.py)

- `log_file`
- `spawn`: Run detached, output to a file
- `run`: Run to the end and return the output; a failure becomes an error with the program's own words
- `wait_until`
- `to_trash`

## profiles.py: Which settings each game gets: evidence, hardware, own history and the player's choice, and writing them down

profiles.py. [gamedeck/profiles.py](../gamedeck/profiles.py)

- `main_exe`: The program Whisky should attach the profile to: known names first, then the largest non-helper
- `pe_bits`: 32 or 64 from the header of a Windows program, None if it is not one
- class `Profiles`:
- `Profiles.reload`: After a refresh or an installation
- `Profiles.facts`
- `Profiles.curated`
- `Profiles.profile`
- `Profiles.with_bits`: The program's own header is more reliable than the wiki
- `Profiles.launchers`: Programs that an installed game starts through
- `Profiles.settings_for`: What a session is recorded with
- `Profiles.closest`: Nearest hardware first; the page shows only a few
- `Profiles.exe_of`
- `Profiles.write`: False when there is nothing to write yet
- `Profiles.set_backend`: None returns to the recommended one
- `Profiles.level`: Chosen level, or the recommended one. 'off' = never touch the game's files
- `Profiles.set_level`: low|medium|high|off, or None for the recommended level
- `Profiles.graphics_state`
- `Profiles.graphics_now`
- `Profiles.write_graphics`: Write a level once
- `Profiles.check_graphics`: After the first session with a level: write it once more if the game reset it

## recipes.py: What single games need, shipped as data in recipes/

recipes.py. [gamedeck/recipes.py](../gamedeck/recipes.py)

- `load`
- `of`

## remove.py: Taking McGames off this Mac

remove.py. [gamedeck/remove.py](../gamedeck/remove.py)

- `paths`: {choice: what it takes away}, only what is there
- `size`: du counts 200 GB of games in seconds; walking them in Python takes much longer
- `choices`
- `remove`: The program itself goes last: after a failure it is still there to say so
- `drop_empty`

## rockstar.py: The Rockstar launcher: its games start inside it, it often fails on its first pages, and it leaves programs behind

rockstar.py. [gamedeck/rockstar.py](../gamedeck/rockstar.py)

- `fix`: Its pages are drawn from another process, which stays white here
- `fixed`
- `programs`: Everything of the Rockstar launcher that runs now, without its background service
- `failed`: True when the launcher's newest log, written after `since`, ends in an error: its pages did not load
- `steps`: What Play has to put in place for a game that needs this launcher: [(name, is it ready)]
- `prepare_game`: The game shares the launcher's settings, and that runs on nothing but DXMT
- `close`: A failed launcher leaves programs behind, and every later start fails on them
- `begin`: Start a game through the launcher and watch it. shown(key): called once the game is there
- `watch`: Its pages sometimes fail to load in 30 seconds

## rules.py: Pure decision tables: evidence + hardware + own history -> profile

rules.py. [gamedeck/rules.py](../gamedeck/rules.py)

- `power`: Rough GPU class of 'M4 BASE', only for comparing reports with this Mac
- `closeness`: Weight of a report: this very chip counts most, a weaker one proves more than a stronger one
- `runner`: mac or windows
- `only_32bit`: The program file decides, without one PCGamingWiki does
- `launchers`: The store programs this copy starts through, besides its own store: what the store says, and PCGamingWiki
- `reports`
- `api_versions`
- `players_backend`: The translator other Macs report best, if it can run here
- `failed`: The translator itself let the player down; a silent controller or low FPS says nothing about it
- `proven`: Translator that worked in tests: the latest one the player called good, else the best measured one
- `backend`: Tests on this Mac first, then what the network says without translators that failed here
- `network_backend`: First matching row wins
- `default_variant`
- `session_value`: 0..100 from one recorded session, None when it proves nothing
- `score`: Weighted mean
- `outcomes`: One value for every independent source of the Windows game on Macs; a wiki page counts once, by its best result
- `verdict`
- `gptk_helps`: Several Macs report this game as good on D3DMetal, which is not installed here
- `graphics_level`: Best level that a Mac no faster than this one holds at 50+ FPS; 'medium' without such reports
- `tested_level`: Correct the network's level by tests -> (level, True if tests decided)
- `arguments`: Command line that keeps the game away from DirectX 12 when nothing here can run it
- `marks`: Icons of the card
- `profile`: Full recommendation
