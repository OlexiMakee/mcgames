# Window: format.js

Written by `tools/map.py`, not by hand.

## format.js time: Length of play in hours and minutes

Length of play in hours and minutes.

- Words (`i18n.js`): `sec`, `min`, `locale`, `hour`
- Shown: s; min; en-GB; h

## format.js day: Date in the language of the page, only the time for today

Date in the language of the page, only the time for today.

- Words (`i18n.js`): `locale`
- Shown: en-GB

## format.js lastPlayed: The date; without one the hours, which Epic does count

The date; without one the hours, which Epic does count.

- Words (`i18n.js`): `played`, `neverPlayed`, `lastPlayed`, `locale`
- Shown: … played; Not played yet; Last played: …; en-GB

## format.js gb: Bytes as GB

Bytes as GB.

- Words (`i18n.js`): `locale`
- Shown: en-GB

## format.js translator: Name of the translator from DirectX to Metal

Name of the translator from DirectX to Metal.

- Words (`i18n.js`): `standard`
- Shown: standard

## format.js marks: `shop`: the mark of the store is a button that opens the game's page there

`shop`: the mark of the store is a button that opens the game's page there.

- Actions: `shop`
- Words (`i18n.js`): `openShop`
- Shown: Open the game's page in …

## format.js ring: Something goes on: a quiet turning ring, or one that fills when the share is known

Something goes on: a quiet turning ring, or one that fills when the share is known. Words beside it say what.

## format.js doing: What happens to a game now besides playing: {text, p, look}, or null

What happens to a game now besides playing: {text, p, look}, or null. A share is shown only when the store tells one.

- Words (`i18n.js`): `startAsks`, `isStarting`, `loadIdle`, `loading`
- Shown: waits for your answer in Steam; starting; download is paused; downloading

## format.js langName: Name of a language in the language of the page

Name of a language in the language of the page.

- Words (`i18n.js`): `locale`
- Shown: en-GB

## format.js progress: `now` null = the length is unknown, so the bar only moves

`now` null = the length is unknown, so the bar only moves.

## format.js dlText: State of a download in one line: percent, speed, time left

State of a download in one line: percent, speed, time left.

- Words (`i18n.js`): `dlStopped`, `dlClient`, `dlPreparing`, `dlOf`, `dlSpeed`, `dlLeft`
- Shown: The download stopped at …%.; … is downloading it; the details are in its window.; Preparing the download…; … of … GB; … MB/s; … left

## format.js download: Progress of a download on its card and on the game's page

Progress of a download on its card and on the game's page.

- Words (`i18n.js`): `loading`
- Shown: downloading

## format.js componentBar: Progress of an extra launcher that is being downloaded or installed

Progress of an extra launcher that is being downloaded or installed.

- Words (`i18n.js`): `needs`, `appInstalling`
- Shown: What it needs; Installing …. Confirm in the installer window.
