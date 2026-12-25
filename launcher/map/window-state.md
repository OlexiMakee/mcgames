# Window: state.js

Written by `tools/map.py`, not by hand.

## state.js details: Loads the page of the open game

Loads the page of the open game.

- Actions: `game`

## state.js load: Loads the whole state and draws the page again

Loads the whole state and draws the page again.

- Actions: `state`

## state.js act: A handler that sends the action, loads the result and says how it went

A handler that sends the action, loads the result and says how it went. `done`: words, or a function of the answer.

- Actions: `live`

## state.js flip: Remembered between starts

Remembered between starts. The page changes at once and does not wait for the answer.

- Actions: `config`
