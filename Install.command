#!/bin/sh
# Builds McGames and puts it into Applications. The app then asks for a folder and installs the rest itself.
# Safe to run again: it updates. Afterwards this folder is not needed and may be deleted.
set -eu
cd "$(dirname "$0")"
say() { printf '\n== %s\n' "$1"; }

[ "$(uname -m)" = arm64 ] || { echo "McGames needs a Mac with Apple silicon (M1 or newer)."; exit 1; }
[ "$(sw_vers -productVersion | cut -d. -f1)" -ge 15 ] || { echo "McGames needs macOS 15 or newer."; exit 1; }
if ! xcode-select -p >/dev/null 2>&1; then
  xcode-select --install || true
  echo "Apple's command line tools are being installed. When that window is done, run Install.command again."
  exit 1
fi
if ! arch -x86_64 /usr/bin/true 2>/dev/null; then
  say "Rosetta (Apple asks you to accept its licence)"
  softwareupdate --install-rosetta
fi

say "Building McGames (about 60 MB to download the first time)"
if pgrep -f "McGames.app/Contents/MacOS/Games" >/dev/null; then echo "Quit McGames first, then run Install.command again."; exit 1; fi
app="$(launcher/native/build.sh | tail -1)"
# Up to 0.3 the games were kept inside this folder. They stay where they are.
if [ -d launcher/bottles ] && [ ! -e "$HOME/Library/Application Support/McGames/place.json" ]; then
  (cd "$app/Contents/Resources/launcher" && PYTHONDONTWRITEBYTECODE=1 ../python/bin/python3 -m gamedeck.place choose "$OLDPWD")
fi

say "Done: $app"
if [ -z "${MCGAMES_NO_OPEN:-}" ]; then open "$app"; fi
