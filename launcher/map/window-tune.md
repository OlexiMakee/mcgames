# Window: tune.js

Written by `tools/map.py`, not by hand.

## tune.js gameLanguage: Choice of the language of one game

Choice of the language of one game.

- Actions: `language`
- Words (`i18n.js`): `changeLang`, `langApplying`, `saved`, `voiced`, `langUnknown`
- Shown: Change language; Changing the language, Steam will restart.; Saved.; , voiced; Available languages unknown.

## tune.js monitor: Where a Windows game opens

Where a Windows game opens. The game of a Mac program decides that itself, and macOS lets nobody else.

- Actions: `display`
- Words (`i18n.js`): `display`, `displayMac`, `saved`, `displayAway`, `displayMain`
- Shown: Monitor; macOS places Mac games itself. Move the game to another monitor with its own menu or with the mouse.; Saved.; another monitor (not connected); main

## tune.js sound: Sound devices of this game

Sound devices of this game. Empty = the common choice from the settings.

- Actions: `sound`
- Words (`i18n.js`): `applied`, `soundAway`
- Shown: Changed. Takes effect at the next start.; … (not connected)

## tune.js drawing: The DirectX translator and the game's own graphics level

The DirectX translator and the game's own graphics level.

- Actions: `level`, `profile`
- Words (`i18n.js`): `graphics`, `saved`, `recommended`, `graphicsNote`, `translator`
- Shown: Game graphics; Saved.; Recommended: …, …[by]}; Applies from the next start.; DirectX translator

## tune.js vibration: DualSense vibration over Bluetooth

- Actions: `vibration`
- Words (`i18n.js`): `vibrationWireless`, `vibration`, `saved`, `vibOff`, `vibOn`, `off`, `on`
- Shown: DualSense vibration over Bluetooth; Stronger DualSense vibration; Saved.; Off, the original file is back.; On. Play offline.; Turn off; Turn on

## tune.js overlay: Show FPS and readings in the game

- Actions: `overlay`
- Words (`i18n.js`): `ovGame`
- Shown: Show FPS and readings in the game

## tune.js category: The player may disagree with the rules; "automatic" gives the choice back to them

The player may disagree with the rules; "automatic" gives the choice back to them.

- Actions: `category`
- Words (`i18n.js`): `category`, `saved`, `autoCategory`
- Shown: Category; Saved.; Automatic: …

## tune.js tune: One line until it is opened; what is inside is told next to it

One line until it is opened; what is inside is told next to it. Open or folded for every game alike.

- Words (`i18n.js`): `tune`, `tuneWindows`, `tuneMac`
- Shown: Settings; monitor, language, sound, microphone, graphics; monitor, language, readings
