# Window: game.js

Written by `tools/map.py`, not by hand.

## game.js measure: The store is asked after the page is there: its answer can take a few seconds

The store is asked after the page is there: its answer can take a few seconds. An unknown size is asked for again next time.

- Actions: `size`

## game.js need: Before installation: how much space the game takes, and whether there is enough

Before installation: how much space the game takes, and whether there is enough.

- Words (`i18n.js`): `sizeWait`, `sizeUnknown`, `sizeMost`, `sizeNeeds`, `sizeLoads`, `sizeShort`
- Shown: Asking the store for the size…; The store did not tell the size.; Needs up to … GB, without add-ons.; Needs about … GB, without add-ons.; Download: … GB.; Not enough space: … GB free.

## game.js close: The content stays until the menu has slid away

The content stays until the menu has slid away.

## game.js setupName: Settings of a session in words: level, resolution, FPS limit

Settings of a session in words: level, resolution, FPS limit.

- Words (`i18n.js`): `customLevel`, `fpsLimit`, `noLimit`
- Shown: custom settings; … FPS limit; no limit

## game.js report: min

- Words (`i18n.js`): `min`
- Shown: min

## game.js macPart: A Mac game needs no translators or Windows ratings, so its page shows Mac facts only

A Mac game needs no translators or Windows ratings, so its page shows Mac facts only.

- Words (`i18n.js`): `arm`, `intel`, `bit32`, `archUnknown`, `macTitle`, `macRating`
- Shown: Built for Apple silicon.; Built for Intel Macs, runs through Rosetta.; 32-bit, current macOS can't run it.; The databases don't list the processor type.; Mac version; AppleGamingWiki rating

## game.js needs: Extra launchers and Apple's toolkit

Extra launchers and Apple's toolkit. One button installs every missing launcher.

- Actions: `install_components`
- Words (`i18n.js`): `needs`, `gptk`, `gptkBetter`, `gptkLink`, `appReady`, `appMissing`, `setupDone`, `setupSignIn`, `setupLater`, `appFailed`
- Shown: What it needs; Component required: Game Porting Toolkit; Component recommended: Game Porting Toolkit; Apple's page; … is installed.; …: the game won't start without it.; ready; sign in from settings; the launcher does this when the game starts; Couldn't install …. Try again.

## game.js windowsPart: How a Windows game runs here: translator, graphics level, reports of other players, past sessions

How a Windows game runs here: translator, graphics level, reports of other players, past sessions.

- Actions: `level`, `profile`, `vibration`
- Words (`i18n.js`): `how`, `bits32`, `translator`, `saved`, `recommended`, `graphics`, `graphicsNote`, `vibration`, `vibOff`, `vibOn`, `off`, `on`, `wikis`, `odds`
- Shown: How it runs; The game is 32-bit. Wine runs it on current macOS too.; DirectX translator; Saved.; Recommended: …, …[by]}; Game graphics; Applies from the next start.; Stronger DualSense vibration; Off, the original file is back.; On. Play offline.; Turn off; Turn on; Compatibility databases; On Linux, which also uses Wine: … (ProtonDB, reports: …). For a Mac it is only a hint.

## game.js category: The player may disagree with the rules; "automatic" gives the choice back to them

The player may disagree with the rules; "automatic" gives the choice back to them.

- Actions: `category`
- Words (`i18n.js`): `category`, `saved`, `autoCategory`
- Shown: Category; Saved.; Automatic: …

## game.js gameLanguage: Choice of the language of one game

Choice of the language of one game.

- Actions: `language`
- Words (`i18n.js`): `changeLang`, `langApplying`, `saved`, `voiced`, `langUnknown`
- Shown: Change language; Changing the language, Steam will restart.; Saved.; , voiced; Available languages unknown.

## game.js monitor: Offered only when there is a choice

Offered only when there is a choice. A monitor that is not connected now falls back to the main one.

- Actions: `display`
- Words (`i18n.js`): `display`, `displayMain`
- Shown: Monitor; main

## game.js sound: Sound devices of this game

Sound devices of this game. Empty = the common choice from the settings.

- Actions: `sound`
- Words (`i18n.js`): `applied`, `soundAway`
- Shown: Changed. Takes effect at the next start.; … (not connected)

## game.js uninstall: Removal of a game, after a question

Removal of a game, after a question.

- Actions: `uninstall`
- Words (`i18n.js`): `uninstallAsk`, `uninstall`, `uninstallSteam`, `uninstalled`
- Shown: Uninstall …?; Uninstall; Confirm once more in the Steam window.; … is removed.

## game.js files: Space that an installed game takes, its folder in Finder, removal

Space that an installed game takes, its folder in Finder, removal.

- Actions: `files`
- Words (`i18n.js`): `takes`, `openFiles`, `removing`, `uninstall`
- Shown: Takes … GB; Open in Finder; removing; Uninstall

## game.js star: The mark goes to every store where the person owns the game; the note says to which

The mark goes to every store where the person owns the game; the note says to which.

- Actions: `favorite`
- Words (`i18n.js`): `favoriteLater`, `favoriteNone`, `favoriteRemove`, `favoriteAdd`
- Shown: Steam shows it after its next start.; Not signed in: …. The mark is passed on after sign-in.; Remove from Favourites; Add to Favourites

## game.js mainButton: The big button of a game

The big button of a game: Install, Play, Stop, Resume.

- Actions: `install`, `launch`, `stop`
- Words (`i18n.js`): `stopping`, `stopGame`, `starting`, `isStarting`, `stillLoading`, `replaceGame`, `play`, `backInstall`, `branchInstall`, `steamInstall`, `dlResume`, `install`, `installMac`
- Shown: Closing the game.; Close game; Starting …; starting; Still downloading; Quit … and play; Play; The game is downloading in the background.; Adding the game to Steam's download queue.; Opening Steam, confirm the installation there.; Resume download; Install; Install on Mac

## game.js panel: The side page of one game, from its picture to its history

The side page of one game, from its picture to its history.

- Actions: `overlay`
- Words (`i18n.js`): `close`, `played`, `more`, `noScore`, `score`, `waitStart`, `unsaved`, `ovGame`, `fpsBySettings`, `sessions`, `players`, `playersNone`
- Shown: Close; … played; More; No score yet; Score … out of 100; … is starting.; Unsaved progress will be lost.; Show FPS and readings in the game; FPS by settings; Recent sessions; Mac owner reports; No reports from Macs found yet.
