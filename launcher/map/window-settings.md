# Window: settings.js

Written by `tools/map.py`, not by hand.

## settings.js check: A setting that is on or off

A setting that is on or off.

- Actions: `config`

## settings.js pick: A setting with one choice out of several

A setting with one choice out of several.

- Actions: `config`
- Words (`i18n.js`): `parts`
- Shown: Components

## settings.js settings: The settings page: the row of tabs and the boxes of the open one

The settings page: the row of tabs and the boxes of the open one.

- Words (`i18n.js`): `settings`
- Shown: Settings

## settings.js language: Language of the page

Language of the page.

- Words (`i18n.js`): `appLanguage`
- Shown: Language

## settings.js themes: Colours, by day and by night

Colours, by day and by night.

- Words (`i18n.js`): `theme`, `themeNote`
- Shown: Theme; Same as macOS uses your last choices: … and ….

## settings.js numbers: Which numbers are shown over a game

Which numbers are shown over a game.

- Words (`i18n.js`): `ovTitle`, `ovKey`, `ovShow`, `ovNote`
- Shown: Numbers during play; Ctrl + Option + F shows or hides them in the game.; Show over the game; Logs keep every reading.

## settings.js devices: One device out of the connected ones, or the same as macOS

One device out of the connected ones, or the same as macOS. A chosen device that is away stays in the list.

- Actions: `config`
- Words (`i18n.js`): `saved`, `soundAway`, `soundMissing`
- Shown: Saved.; … (not connected); … is not connected. Until it returns, games use the device of macOS.

## settings.js present: The chosen device if it is connected; without one the server takes the device of macOS

The chosen device if it is connected; without one the server takes the device of macOS.

## settings.js output: Where games play their sound

Where games play their sound.

- Actions: `sound_test`
- Words (`i18n.js`): `soundPlay`, `soundNote`
- Shown: Play a test sound; For Windows games, from their next start. Mac games always follow macOS. A game's own menu can differ.

## settings.js input: The microphone: which one, whether it hears, and what macOS answered

The microphone: which one, whether it hears, and what macOS answered.

- Actions: `mic_settings`, `sound_test`
- Words (`i18n.js`): `mic`, `soundSpeak`, `soundListen`, `micChange`
- Shown: Microphone; Say something, it listens for 3 seconds.; Test the microphone; Change in macOS settings

## settings.js controllers: Connected controllers

Connected controllers.

- Words (`i18n.js`): `gamepad`, `padCable`, `noGamepad`, `padNote`
- Shown: Controller; cable; none; Games see a DualSense as an Xbox controller.

## settings.js play: What happens while a game runs and after it

What happens while a game runs and after it.

- Words (`i18n.js`): `playing`, `awake`, `askSetting`
- Shown: During and after play; Keep the screen on while a game runs; Ask for feedback after playing

## settings.js starts: Language and monitor of games that have no choice of their own

Language and monitor of games that have no choice of their own.

- Actions: `config`
- Words (`i18n.js`): `changeStoreLang`, `langApplying`, `saved`, `langDefaultNote`, `display`, `displayAuto`, `displayNote`
- Shown: Change store language; Changing the language, Steam will restart.; Saved.; Also changes games that have it.; Monitor; Main monitor; For games that can choose a monitor. A game's own menu overrides it.

## settings.js signIn: Sign-in with a code that the store shows in the browser

Sign-in with a code that the store shows in the browser.

- Actions: `open_client`
- Words (`i18n.js`): `epicOk`, `signIn`, `steamOpening`, `steamSignIn`, `epicHow`, `epicOpen`, `epicDone`, `gogHow`, `gogOpen`, `gogField`
- Shown: Signed in.; Sign in; Steam is opening. The first time it updates itself for a few minutes.; Sign in to Steam; Sign in on Epic's page and copy the authorizationCode. Never show it to anyone.; Open Epic sign-in; Signed in, updating your library.; Sign in on GOG's page. When it turns blank, copy its address here. Never show it to anyone.; Open GOG sign-in; Address of the blank page

## settings.js programs: Programs of one store

Programs of one store. Windows ones can be added here; the Mac's own ones are only shown when they are there.

- Actions: `install_client`
- Words (`i18n.js`): `install`, `appFailed`
- Shown: Install; Couldn't install …. Try again.

## settings.js stores: Every store with its account and programs, then the launchers that only some games need

Every store with its account and programs, then the launchers that only some games need.

- Words (`i18n.js`): `launchers`, `clientsNote`
- Shown: Other launchers; Not needed to play: McGames starts games itself. Games started from these programs are noticed too.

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
