# Window: settings.js

Written by `tools/map.py`, not by hand.

## settings.js check: A setting that is on or off

A setting that is on or off.

- Actions: `config`

## settings.js pick: A setting with one choice out of several

A setting with one choice out of several.

- Actions: `config`

## settings.js settings: The settings page, all sections in order

The settings page, all sections in order.

- Words (`i18n.js`): `parts`
- Shown: Components

## settings.js looks: Language of the page and its colours, by day and by night

Language of the page and its colours, by day and by night.

- Words (`i18n.js`): `appLanguage`, `theme`, `themeNote`
- Shown: Language; Theme; Same as macOS uses your last choices: … and ….

## settings.js numbers: Which numbers are shown over a game, and whether a question comes after it

Which numbers are shown over a game, and whether a question comes after it.

- Words (`i18n.js`): `ovTitle`, `ovKey`, `ovShow`, `ovNote`, `askSetting`
- Shown: Numbers during play; Ctrl + Option + F shows or hides them in the game.; Show over the game; Logs keep every reading.; Ask for feedback after playing

## settings.js microphone: Microphone for voice chat: what macOS answered, and the way to change it

Microphone for voice chat: what macOS answered, and the way to change it.

- Actions: `mic_settings`
- Words (`i18n.js`): `mic`, `micChange`
- Shown: Microphone; Change in macOS settings

## settings.js storeLanguage: Language in which games are installed

Language in which games are installed.

- Actions: `config`
- Words (`i18n.js`): `changeStoreLang`, `langApplying`, `saved`, `langDefaultNote`
- Shown: Change store language; Changing the language, Steam will restart.; Saved.; Also changes games that have it.

## settings.js signIn: Sign-in with a code that the store shows in the browser

Sign-in with a code that the store shows in the browser.

- Words (`i18n.js`): `epicOk`, `signIn`
- Shown: Signed in.; Sign in

## settings.js accounts: Accounts of Epic and GOG; Steam signs in inside its own window

Accounts of Epic and GOG; Steam signs in inside its own window.

- Words (`i18n.js`): `epicHow`, `epicOpen`, `epicDone`, `gogHow`, `gogOpen`, `gogField`
- Shown: Sign in on Epic's page and copy the authorizationCode. Never show it to anyone.; Open Epic sign-in; Signed in, updating your library.; Sign in on GOG's page. When it turns blank, copy its address here. Never show it to anyone.; Open GOG sign-in; Address of the blank page

## settings.js clients: Windows programs can be added here; the Mac's own ones are only shown when they are there

Windows programs can be added here; the Mac's own ones are only shown when they are there.

- Actions: `install_client`
- Words (`i18n.js`): `clients`, `clientsNote`, `install`, `appFailed`
- Shown: Store programs; Not needed to play: McGames starts games itself. Games started from these programs are noticed too.; Install; Couldn't install …. Try again.

## settings.js data: Refresh of game data by hand, and which sources failed

Refresh of game data by hand, and which sources failed.

- Actions: `refresh`
- Words (`i18n.js`): `base`, `baseFailed`, `refreshStarted`, `refreshNow`
- Shown: Game data; No answer last time: …. The previous data is still in use.; Updating, this takes a few minutes.; Update now

## settings.js mac: Facts about this Mac and the installed tools

Facts about this Mac and the installed tools.

- Words (`i18n.js`): `mac`, `macInfo`, `translators`, `yes`, `nope`
- Shown: This Mac; …, … GPU cores, … GB, macOS …. Whisky …, Wine engine ….; DirectX translators; available; missing

## settings.js leave: The program goes; what grew around it is asked about, and nothing is ticked beforehand

The program goes; what grew around it is asked about, and nothing is ticked beforehand.

- Words (`i18n.js`): `leave`, `leaveNote`, `leaveButton`
- Shown: Remove McGames; You choose what else goes with it. Everything goes to the Trash first.; Remove…

## settings.js askLeave: Removal of McGames: what goes with it is counted and ticked here

Removal of McGames: what goes with it is counted and ticked here.

- Actions: `removal`, `remove`
- Words (`i18n.js`): `leaveCount`, `leaveAsk`, `gb`, `leaveTrash`, `leaveTitle`, `leaveYes`, `leaving`
- Shown: Counting the sizes…; The program and its downloaded data will go. Remove these too?; GB; Mac games stay. Space is freed when you empty the Trash.; Remove McGames from this Mac?; Remove; Removing McGames…

## settings.js support: Links and wallets for those who want to support the project

Links and wallets for those who want to support the project.

- Words (`i18n.js`): `copied`, `support`, `supportNote`, `repository`, `copy`
- Shown: Copied.; Support the project; McGames is free. If it helped you, you can thank the author.; GitHub page; Copy
