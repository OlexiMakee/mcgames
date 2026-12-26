# Program: Python modules

Written by `tools/map.py`, not by hand.

## play.py: Play: puts everything a game needs in place, in the right order, and starts it on the chosen monitor

play.py. [gamedeck/play.py](../gamedeck/play.py)

- `setup_state`: Everything the game needs beyond its own files, in the order Play puts it in place
- class `Player`:
- `Player.launch`: One game at a time: two would share the memory and the same bottle DLLs
- `Player.start`
- `Player.prepare`: The Windows side: the engine, extra launchers, the game's files and settings. -> the profile used
- `Player.use_display`: Tell the game its monitor and match the resolution to it
- `Player.begun`: The game's program runs now, however it was started
- `Player.follow_window`: Put the running game on the chosen monitor and let its window follow the player from there on
- `Player.aim`: A helper started before goes first: two would pull the window apart
- `Player.window_moved`: The player dragged the game to another monitor
- `Player.set_display`
- `Player.watch_question`: Steam runs hidden, and a question it asks before the start (about the controller, the cloud) stays unseen
- `Player.watch_service`: The store starts its program (EA, Ubisoft) before the game, and the game waits for it
- `Player.watch_sound`: macOS 26 sometimes kills an Intel program that opens the sound device a second time: a check fails inside Apple's own audio library. engine_sound prevents it; this is for an engine that does not take the guard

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
- class `Profiles`:
- `Profiles.reload`: After a refresh or an installation
- `Profiles.facts`
- `Profiles.curated`
- `Profiles.profile`
- `Profiles.with_bits`: What the program says about itself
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

## remote.py: The Mac from a PlayStation controller. native/app/Remote.swift does the work, because macOS lets only the app itself move the pointer; here is what it has to know: when a game has the controller

remote.py. [gamedeck/remote.py](../gamedeck/remote.py)

- `strangers`: Windows programs that are no store's: most likely a game, also one that is not in the library
- class `Remote`:
- `Remote.tell`
- `Remote.open_settings`: Only the person can allow it, in macOS itself

## removals.py: Games that are being removed

removals.py. [gamedeck/removals.py](../gamedeck/removals.py)

- `questions`
- class `Removals`:
- `Removals.begin`
- `Removals.end`
- `Removals.ask`: Steam was told
- `Removals.state`: {key: "works" or "asks"}
- `Removals.over`: The person said no, or no question ever came

## remove.py: Taking McGames off this Mac

remove.py. [gamedeck/remove.py](../gamedeck/remove.py)

- `paths`: {choice: what it takes away}, only what is there
- `size`: du counts 200 GB of games in seconds; walking them in Python takes much longer
- `choices`
- `remove`: The program itself goes last: after a failure it is still there to say so
- `drop_empty`

## reports.py: Bugs and wishes that the person sends from the window, each with the exact element it is about

reports.py. [gamedeck/reports.py](../gamedeck/reports.py)

- `add`: -> {id} of the new report
- `clip`
- `opened`
- `close`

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
- `api_versions`: The wiki knows every version a game can use; the program itself (`own_d3d`) only some, so it comes last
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
- `gptk_helps`: The game was tested on D3DMetal, or several Macs report it as good there, and it is not installed here
- `graphics_level`: Best level that a Mac no faster than this one holds at 50+ FPS; 'medium' without such reports
- `tested_level`: Correct the network's level by tests -> (level, True if tests decided)
- `arguments`: Command line that keeps the game away from DirectX 12 when nothing here can run it
- `marks`: Icons of the card: where it runs, its store, and the launchers that a Windows game needs besides
- `profile`: Full recommendation

## running.py: What runs now: the games, a start in progress, and how to end them

running.py. [gamedeck/running.py](../gamedeck/running.py)

- class `Running`:
- `Running.current`
- `Running.games`: {key: process} of every running library game, also those started without the launcher
- `Running.refuse_while_playing`
- `Running.stop`
- `Running.close_others`: Close every other game and wait until its session is saved
- `Running.launched`: {pid: name} of everything that came from here
- `Running.kill_all`: For a hang: end everything at once, without asking the programs. -> how many were ended

## server.py: Local JSON API for the window

server.py. [gamedeck/server.py](../gamedeck/server.py)

- `actions`
- `make`
- `serve`

## service.py: Puts the parts together and gathers what the window shows

service.py. [gamedeck/service.py](../gamedeck/service.py)

- `support`: Only web links and plain text get to the page: this file is edited by hand
- `played_at`: The last start that Steam or this launcher knows of; 0 = unknown
- `change_config`
- class `Service`:
- `Service.live`: Cheap enough to poll
- `Service.state`
- `Service.game`
- `Service.size`: What an installation would take, asked when the game's page is open
- `Service.facts`: What the wikis and other players say
- `Service.refresh`
- `Service.parts_ready`
- `Service.set_config`
- `Service.set_vibration`
- `Service.set_overlay`
- `Service.set_category`: None gives the choice back to the rules
- `Service.toggle_overlay`: The shortcut and the button: for the running game, or for all when none runs
- `Service.set_sound`: device: its id, "auto" for the one of macOS, None for the common choice
- `Service.test_sound`
- `Service.show_files`
- `Service.open_shop`: The game's page in its store. -> the program that shows it, or None for the browser
- `Service.remove`: McGames leaves this Mac
- `Service.install_client`
- `Service.set_mic`
- `Service.open_mic_settings`: Only macOS itself can change the answer
- `Service.epic_login`
- `Service.gog_login`

## setup.py: Everything a new Mac needs before the first Windows game

setup.py. [gamedeck/setup.py](../gamedeck/setup.py)

- `has_rosetta`
- `has_steam`
- `has_controller`: The registry is several MB and is asked for often, so the answer is kept until the file changes
- `add_rosetta`
- `add_steam`
- `add_controller`
- `add_gogdl`
- `add_helpers`
- `state`
- `install`: -> {step: error} of what did not work

## shop.py: The page of a game in its store, opened in the program that serves this copy: the Mac's Steam for a Mac game, the Windows one for a Windows game, and the same with Epic and GOG

shop.py. [gamedeck/shop.py](../gamedeck/shop.py)

- `refresh_epic`
- `client`: Name of the program in `clients.CLIENTS`
- `epic_page`: The page's name in Epic's store, or None if no list knows it
- `address`: (for the store's program, for a browser)

## sizes.py: How much a game takes before it is installed

sizes.py. [gamedeck/sizes.py](../gamedeck/sizes.py)

- `measured`
- `remember`: A game that goes was here: how much it took is better known than from any store
- `of`: {disk, download, about} in bytes, or None when the store does not say. about: only the shop's rounded figure

## sound.py: Which sound devices the Mac has and which one a Windows game gets

sound.py. [gamedeck/sound.py](../gamedeck/sound.py)

- `devices`
- `known`: {id, name} to remember
- `chosen`: The game's own choice, else the common one
- `missing`: Names of chosen devices that are not connected: the game gets the one of macOS
- `section`: One key of user.reg: {value name: written value}
- `guid_of`: Wine's number of the device, "" when it has not met it yet
- `write`: Before a Windows game starts
- `test`: Output: two soft tones

## steam.py: Steam library: local client files for ownership, public store API for names

steam.py. [gamedeck/steam.py](../gamedeck/steam.py)

- `playtime`: {appid
- `is_ready`: Steam drops commands sent before this line
- `installed`: appid -> facts from appmanifest files
- `manifest`: Minimal manifest
- `owned_ids`
- `store_languages`: {appid: {language: voiced}}
- `twice`: Two big parts of nearly one size are often the same files for two kinds of installation, as in Portal, and Steam's public record does not say which one it takes
- `depots_size`: Sum of the parts Steam would download: for this system and language, without DLCs and common Microsoft files
- `shop_size`: The rounded figure of the system requirements
- `size`
- `picture`: Newer games keep the cover under a name with a hash, so the address cannot be guessed from the id
- `store_items`

## steam_client.py: The Windows Steam client in the bottle: is it up, start, stop, hand it a command

steam_client.py. [gamedeck/steam_client.py](../gamedeck/steam_client.py)

- `folder`
- `exe`
- `asks`: Steam holds the game back until the player answers a question in its window
- `running`
- `signed_in`: Someone has signed in to this Steam
- `tell`: Hand arguments to the client: a second steam.exe passes them on to the running one
- `start`: Start it with the hidden HUD; games inherit it
- `stop`: Ask it to close
- `closing`: It was asked to close a moment ago and is still there
- `settle`: A client on its way out would swallow the next command, and its helper changes the bottle's DLLs
- `open_window`: Its own window, for signing in or with a page of the shop

## steam_favorites.py: Steam's own Favourites: the collection `favorite` in the file that each Steam on this Mac keeps for its account and syncs through its cloud

steam_favorites.py. [gamedeck/steam_favorites.py](../gamedeck/steam_favorites.py)

- `accounts`: Every account that has signed in to this Steam: its folder with the collections
- `entry`: The stored collection, or None without favourites
- `read`: App ids
- `changed`: The new text of the store, or None if nothing changes
- `write`: Only while this Steam is closed. -> True if there was an account to write to

## steam_keeper.py: Windows Steam lives only as long as a Windows game, a download or the person needs it

steam_keeper.py. [gamedeck/steam_keeper.py](../gamedeck/steam_keeper.py)

- class `Keeper`:
- `Keeper.run`
- `Keeper.busy`: Something in the bottle needs Steam, or would suffer from another program started there
- `Keeper.step`
- `Keeper.part`: The person opened the Mac's Steam beside the Windows one
- `Keeper.close`
- `Keeper.give_back`: Not while anything from the Mac's Steam plays: the restart would cut off its saves
- `Keeper.leave`: The launcher quits: nobody would close Steam later

## store.py: Plain-file storage

store.py. [gamedeck/store.py](../gamedeck/store.py)

- `read_json`
- `write_json`
- `append_jsonl`
- `read_jsonl`
- `event`
- `config`
- `set_config`

## stores.py: One class per store, all with the same methods

stores.py. [gamedeck/stores.py](../gamedeck/stores.py)

- `open_url`
- class `Steam`:
- `Steam.launch_mac`
- `Steam.launch_windows`
- `Steam.size`
- `Steam.install`
- `Steam.install_branch`: Steam reads the branch from the manifest at start-up and downloads that version
- `Steam.uninstall`: Steam removes its games itself: it knows the files and syncs the saves first
- class `Epic`:
- `Epic.language`
- `Epic.launch_mac`
- `Epic.launch_windows`
- `Epic.size`
- `Epic.install`
- `Epic.uninstall`: legendary deletes the files it installed; anything else in the folder, such as mods or saves, stays
- class `Gog`:
- `Gog.launch_mac`
- `Gog.launch_windows`: Straight from the folder
- `Gog.size`
- `Gog.install`
- `Gog.uninstall`: To the Trash, not deleted: some GOG games keep their saves in their own folder

## updates.py: What the published McGames knows and this one may not yet: a newer version, and pages of other companies that have moved

updates.py. [gamedeck/updates.py](../gamedeck/updates.py)

- `numbers`
- `look`
- `ask`
- `newer`: The version that is out, or None when this one is as new
- `toolkit_links`: {page, search}

## vibration.py: Vibration of the games in recipes/vibration.json: a rumble booster for a Windows game, `mac_input` for a Mac game

vibration.py. [gamedeck/vibration.py](../gamedeck/vibration.py)

- `state`: True on, False off, None not supported
- `switch`

## windows.py: Which programs have a window on the screen now, and whose is in front

windows.py. [gamedeck/windows.py](../gamedeck/windows.py)

- `pids`: Set of process ids, or None when macOS could not be asked
- `shown`: Does a program whose path matches have a window?
- `front`: Is the window on top one of a program whose path matches?
- `questions`: Ids of the windows, small as a question is, of programs whose path matches

## windows_input.py: Old Windows games that see the controller but neither know its buttons nor use it by themselves, from recipes/controller.json

windows_input.py. [gamedeck/windows_input.py](../gamedeck/windows_input.py)

- `values`: {key: value} of one [section], or None when it is not there
- `changes`: What to write
- `prepare`: Before a start
