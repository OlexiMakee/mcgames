# Actions: what the window asks the program for

Written by `tools/map.py`, not by hand.

## Action state: state, used in state.js

`GET /api/state`. [web/state.js](../web/state.js)

## Action live: live, used in app.js, state.js

`GET /api/live`. [web/app.js](../web/app.js), [web/state.js](../web/state.js)

## Action game: game, used in state.js

`GET /api/game`. [web/state.js](../web/state.js)

## Action removal: remove.choices, used in settings.js

`GET /api/removal`. [web/settings.js](../web/settings.js)

## Action size: size, used in game.js

`GET /api/size`. [web/game.js](../web/game.js)

## Action launch: player.launch, used in game.js

`POST /api/launch`. [web/game.js](../web/game.js)

## Action display: player.set_display, used in tune.js

`POST /api/display`. [web/tune.js](../web/tune.js)

## Action moved: player.window_moved, used in App.swift

`POST /api/moved`. [native/app/App.swift](../native/app/App.swift)

## Action stop: running.stop, used in game.js, strip.js

`POST /api/stop`. [web/game.js](../web/game.js), [web/strip.js](../web/strip.js)

## Action kill_all: running.kill_all, used in strip.js

`POST /api/kill_all`. [web/strip.js](../web/strip.js)

## Action install: games.install, used in game.js

`POST /api/install`. [web/game.js](../web/game.js)

## Action uninstall: games.uninstall, used in game.js

`POST /api/uninstall`. [web/game.js](../web/game.js)

## Action install_components: components.install, used in game.js

`POST /api/install_components`. [web/game.js](../web/game.js)

## Action setup: parts.install, used in setup.js

`POST /api/setup`. [web/setup.js](../web/setup.js)

## Action toolkit: toolkit.install, used in game.js

`POST /api/toolkit`. [web/game.js](../web/game.js)

## Action toolkit_cancel: toolkit.cancel, used in game.js

`POST /api/toolkit_cancel`. [web/game.js](../web/game.js)

## Action profile: profiles.set_backend, used in tune.js

`POST /api/profile`. [web/tune.js](../web/tune.js)

## Action category: set_category, used in tune.js

`POST /api/category`. [web/tune.js](../web/tune.js)

## Action favorite: favorites.set, used in game.js

`POST /api/favorite`. [web/game.js](../web/game.js)

## Action level: profiles.set_level, used in tune.js

`POST /api/level`. [web/tune.js](../web/tune.js)

## Action language: languages.choose, used in tune.js

`POST /api/language`. [web/tune.js](../web/tune.js)

## Action suggestion: learning.decide, used in tip.js

`POST /api/suggestion`. [web/tip.js](../web/tip.js)

## Action feedback: learning.give_feedback, used in ask.js

`POST /api/feedback`. [web/ask.js](../web/ask.js)

## Action overlay: set_overlay, used in tune.js

`POST /api/overlay`. [web/tune.js](../web/tune.js)

## Action hud: toggle_overlay, used in strip.js, App.swift

`POST /api/hud`. [web/strip.js](../web/strip.js), [native/app/App.swift](../native/app/App.swift)

## Action vibration: set_vibration, used in tune.js

`POST /api/vibration`. [web/tune.js](../web/tune.js)

## Action sound: set_sound, used in tune.js

`POST /api/sound`. [web/tune.js](../web/tune.js)

## Action sound_test: test_sound, used in settings.js

`POST /api/sound_test`. [web/settings.js](../web/settings.js)

## Action files: show_files, used in game.js

`POST /api/files`. [web/game.js](../web/game.js)

## Action config: set_config, used in app.js, settings.js, state.js, strip.js

`POST /api/config`. [web/app.js](../web/app.js), [web/settings.js](../web/settings.js), [web/state.js](../web/state.js), [web/strip.js](../web/strip.js)

## Action refresh: refresh, used in settings.js, setup.js

`POST /api/refresh`. [web/settings.js](../web/settings.js), [web/setup.js](../web/setup.js)

## Action remove: remove, used in settings.js

`POST /api/remove`. [web/settings.js](../web/settings.js)

## Action report: reports.add, used in report.js

`POST /api/report`. [web/report.js](../web/report.js)

## Action mic: set_mic, used in App.swift

`POST /api/mic`. [native/app/App.swift](../native/app/App.swift)

## Action remote: remote.tell, used in App.swift

`POST /api/remote`. [native/app/App.swift](../native/app/App.swift)

## Action remote_settings: remote.open_settings, used in strip.js

`POST /api/remote_settings`. [web/strip.js](../web/strip.js)

## Action mic_settings: open_mic_settings, used in settings.js

`POST /api/mic_settings`. [web/settings.js](../web/settings.js)

## Action open_client: clients.open, used in settings.js, setup.js, strip.js

`POST /api/open_client`. [web/settings.js](../web/settings.js), [web/setup.js](../web/setup.js), [web/strip.js](../web/strip.js)

## Action shop: open_shop, used in format.js

`POST /api/shop`. [web/format.js](../web/format.js)
