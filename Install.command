#!/bin/sh
# Installs everything Mc'Games needs and builds the app next to this file. Safe to run again: it updates and repairs.
set -eu
cd "$(dirname "$0")"
say() { printf '\n== %s\n' "$1"; }

[ "$(uname -m)" = arm64 ] || { echo "Mc'Games needs a Mac with Apple silicon (M1 or newer)."; exit 1; }
[ "$(sw_vers -productVersion | cut -d. -f1)" -ge 14 ] || { echo "Mc'Games needs macOS 14 or newer."; exit 1; }
if ! xcode-select -p >/dev/null 2>&1; then
  xcode-select --install || true
  echo "Apple's command line tools are being installed. When that window is done, run Install.command again."
  exit 1
fi
if ! arch -x86_64 /usr/bin/true 2>/dev/null; then
  say "Rosetta (Apple asks you to accept its licence)"
  softwareupdate --install-rosetta
fi

cd launcher
say "Python and its packages"
if [ ! -x .venv/bin/python ]; then
  # Apple's Python is too old for legendary, so a newer one goes into this folder only.
  /usr/bin/python3 -m venv .tools/uv
  .tools/uv/bin/python -m pip install --quiet --disable-pip-version-check uv==0.9.18
  UV_PYTHON_INSTALL_DIR="$PWD/.tools/python" .tools/uv/bin/uv venv --quiet --seed --managed-python --python 3.14 .venv
fi
.venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt
say "Building the app"
native/build.sh
say "Whisky, Wine, DXMT, Steam for Windows (about 550 MB to download)"
.venv/bin/python -m gamedeck setup || echo "Something is missing. The app shows what, with a button to try again."

say "Done"
cd ..
if [ -z "${MCGAMES_NO_OPEN:-}" ]; then open "Mc'Games.app"; fi
