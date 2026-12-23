#!/bin/sh
# Builds McGames.app from source and puts it into Applications. `build.sh helpers` builds only the Windows helpers.
# Needs Apple's command line tools; Python and zig are fetched into .tools. The app holds all it needs, so this folder
# may be deleted afterwards. MCGAMES_APPS: another place for the app.
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
code="$here/.."
tools="$code/.tools"
if [ -n "${MCGAMES_APPS:-}" ]; then apps="$MCGAMES_APPS"; elif [ -w /Applications ]; then apps=/Applications; else apps="$HOME/Applications"; fi
app="$apps/McGames.app"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$here/bin"

# Built aside and renamed: a failed build must not leave half a file, and a running game keeps its own copy.
win() { out="$1"; shift; zig cc -target x86_64-windows-gnu -O2 -s -o "$tmp/$out" "$@" && mv "$tmp/$out" "$here/bin/$out"; }
helpers() {
  zig() { "$tools/build/bin/python" -m ziglang "$@"; }
  win window-follow.exe -municode -Wl,--subsystem,windows "$here/window-follow.c"
  win rockstar-helper.exe -municode -Wl,--subsystem,windows "$here/rockstar-helper.c"
  win EpicGamesLauncher.exe -municode -Wl,--subsystem,windows "$here/epic-parent.c"
  win booster.dll -shared "$here/vibration/p.c" "$here/vibration/p.def"
}

# Python in two copies: `runtime` goes into the app, `build` has the compiler. Fetched again when the list changes.
fetch() {
  want="$(cat "$code/requirements.txt" "$code/requirements-build.txt" | shasum | cut -c1-40)"
  if [ "$(cat "$tools/ready" 2>/dev/null)" = "$want" ]; then return; fi
  [ -x "$tools/uv/bin/uv" ] || { /usr/bin/python3 -m venv "$tools/uv" && "$tools/uv/bin/python" -m pip install --quiet --disable-pip-version-check uv==0.9.18; }
  uv() { UV_PYTHON_INSTALL_DIR="$tools/python" "$tools/uv/bin/uv" --quiet "$@"; }
  uv python install --no-bin 3.14
  # Looked for in our own folder only: an empty answer here must never turn into a copy of something else.
  home="$(ls -d "$tools"/python/cpython-3.14.*-macos-aarch64-none | tail -1)"
  [ -n "$home" ] && [ -x "$home/bin/python3.14" ] || { echo "Python was not downloaded" >&2; exit 1; }
  py="$home/bin/python3.14"
  uv venv --clear --python "$py" "$tools/build"
  uv pip install --python "$tools/build/bin/python" -r "$code/requirements-build.txt"
  rm -rf "$tools/runtime"
  cp -R "$home" "$tools/runtime"
  uv pip install --python "$tools/runtime/bin/python3" --break-system-packages -r "$code/requirements.txt"
  (cd "$tools/runtime" && rm -rf include share lib/tcl* lib/tk* lib/itcl* lib/thread* lib/python3.14/test lib/python3.14/idlelib lib/python3.14/tkinter lib/python3.14/ensurepip lib/python3.14/site-packages/pip)
  "$tools/runtime/bin/python3" -m compileall -q --invalidation-mode unchecked-hash "$tools/runtime/lib/python3.14" >/dev/null || true
  echo "$want" > "$tools/ready"
}
fetch

if [ "${1:-}" = helpers ]; then helpers; exit; fi
helpers & side=$!
mkdir -p "$tmp/app/Contents/MacOS" "$tmp/app/Contents/Resources"
swiftc -O "$here"/app/*.swift -o "$tmp/app/Contents/MacOS/Games" & main=$!
swiftc "$here/icon.swift" -o "$tmp/icon" && "$tmp/icon" "$tmp/i.iconset" "$here/../web/Quantico-Bold.ttf" && iconutil -c icns "$tmp/i.iconset" -o "$tmp/app/Contents/Resources/icon.icns"
swiftc -O "$here/sensors.swift" -o "$here/bin/sensors"
swiftc -O "$here/displays.swift" -o "$here/bin/displays"
swiftc -O "$here/windows.swift" -o "$here/bin/windows"
wait $main
cat > "$tmp/app/Contents/Info.plist" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>local.gamedeck</string>
<key>CFBundleName</key><string>McGames</string>
<key>CFBundleExecutable</key><string>Games</string>
<key>CFBundleDevelopmentRegion</key><string>en</string>
<key>CFBundleIconFile</key><string>icon</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>0.4.0</string>
<key>LSMinimumSystemVersion</key><string>14.0</string>
<key>NSHighResolutionCapable</key><true/>
<key>NSMicrophoneUsageDescription</key><string>Games use the microphone only for voice chat. They also run without it.</string>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
</dict></plist>
P
mkdir -p "$tmp/app/Contents/Resources/uk.lproj" "$tmp/app/Contents/Resources/en.lproj"
echo '"NSMicrophoneUsageDescription" = "Мікрофон потрібен іграм лише для голосового чату. Без нього вони теж працюють.";' > "$tmp/app/Contents/Resources/uk.lproj/InfoPlist.strings"
echo '"NSMicrophoneUsageDescription" = "Games use the microphone only for voice chat. They also run without it.";' > "$tmp/app/Contents/Resources/en.lproj/InfoPlist.strings"
# The program itself: only what it reads, no person's data.
wait $side
in="$tmp/app/Contents/Resources/launcher"
mkdir -p "$in/native/vibration" "$in/bin"
cp -R "$code/gamedeck" "$code/web" "$code/recipes" "$in/"
cp -R "$here/bin" "$here/whisky-wrap" "$in/native/"
cp "$here/vibration/vibration.ini" "$in/native/vibration/"
cp "$here/legendary" "$in/bin/legendary"
rm -rf "$in/gamedeck/__pycache__" "$in/native/bin/gogdl"
cp -cR "$tools/runtime" "$tmp/app/Contents/Resources/python" 2>/dev/null || cp -R "$tools/runtime" "$tmp/app/Contents/Resources/python"
"$tools/runtime/bin/python3" -m compileall -q --invalidation-mode unchecked-hash "$in/gamedeck"
find "$tmp/app" -name .DS_Store -delete
# macOS keeps the microphone answer for whoever matches this requirement. By default it is the hash of this very build,
# so every rebuild asked again.
codesign --force -s - -r='designated => identifier "local.gamedeck"' "$tmp/app"
# The folder itself stays, so the Dock keeps finding the app after a rebuild.
mkdir -p "$apps"
# Up to 0.3 the app was next to the source. Moved, not copied, so the Dock keeps it.
old="$code/../McGames.app"
if [ -d "$old" ] && [ -z "${MCGAMES_APPS:-}" ]; then if [ -e "$app" ]; then rm -rf "$old"; else mv "$old" "$app"; fi; fi
mkdir -p "$app"
rm -rf "$app/Contents"
mv "$tmp/app/Contents" "$app/Contents"
echo "$app"
