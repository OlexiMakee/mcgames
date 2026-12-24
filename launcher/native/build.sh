#!/bin/sh
# Builds McGames.app from source and puts it into Applications. `build.sh helpers` builds only the Windows helpers.
# Needs Apple's command line tools; Python and zig are fetched into .tools. The app holds all it needs, so this folder
# may be deleted afterwards. MCGAMES_APPS: another place for the app.
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
code="$here/.."
tools="$code/.tools"
apps="$HOME/Applications"
if [ -w /Applications ]; then apps=/Applications; fi
apps="${MCGAMES_APPS:-$apps}"
app="$apps/McGames.app"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$here/bin"

# Built aside and renamed: a failed build must not leave half a file, and a running game keeps its own copy.
win() {
  out="$1"
  shift
  zig cc -target x86_64-windows-gnu -O2 -s -o "$tmp/$out" "$@" && mv "$tmp/$out" "$here/bin/$out"
}
helpers() {
  zig() { "$tools/build/bin/python" -m ziglang "$@"; }
  win window-follow.exe -municode -Wl,--subsystem,windows "$here/window-follow.c"
  win window-place.exe -municode -Wl,--subsystem,windows "$here/window-place.c"
  win rockstar-helper.exe -municode -Wl,--subsystem,windows "$here/rockstar-helper.c"
  win EpicGamesLauncher.exe -municode -Wl,--subsystem,windows "$here/epic-parent.c"
  win booster.dll -shared "$here/vibration/p.c" "$here/vibration/p.def"
  # For the Mac side of the engine, which is an Intel program.
  /usr/bin/cc -arch x86_64 -mmacosx-version-min=11.0 -dynamiclib -O2 -o "$tmp/sound-guard.dylib" "$here/sound-guard.c"
  codesign -f -s - "$tmp/sound-guard.dylib" 2>/dev/null
  mv "$tmp/sound-guard.dylib" "$here/bin/sound-guard.dylib"
}

# Compiled now, because the sealed app must not write anything into itself later.
compiled() { "$tools/runtime/bin/python3" -m compileall -q --invalidation-mode unchecked-hash "$1"; }

# Python in two copies: `runtime` goes into the app, `build` has the compiler. Fetched again when the list changes.
fetch() {
  want="$(cat "$code/requirements.txt" "$code/requirements-build.txt" | shasum | cut -c1-40)"
  if [ "$(cat "$tools/ready" 2>/dev/null)" = "$want" ]; then return; fi
  if [ ! -x "$tools/uv/bin/uv" ]; then
    /usr/bin/python3 -m venv "$tools/uv"
    "$tools/uv/bin/python" -m pip install --quiet --disable-pip-version-check uv==0.9.18
  fi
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
  (
    cd "$tools/runtime"
    rm -rf include share lib/tcl* lib/tk* lib/itcl* lib/thread*
    cd lib/python3.14
    rm -rf test idlelib tkinter ensurepip site-packages/pip
  )
  compiled "$tools/runtime/lib/python3.14" >/dev/null || true
  echo "$want" > "$tools/ready"
}
fetch

if [ "${1:-}" = helpers ]; then helpers; exit; fi
helpers & side=$!
mkdir -p "$tmp/app/Contents/MacOS" "$tmp/app/Contents/Resources"
swiftc -O "$here"/app/*.swift -o "$tmp/app/Contents/MacOS/Games" & main=$!
swiftc "$here/icon.swift" -o "$tmp/icon"
"$tmp/icon" "$tmp/i.iconset" "$code/web/Quantico-Bold.ttf"
iconutil -c icns "$tmp/i.iconset" -o "$tmp/app/Contents/Resources/icon.icns"
for tool in sensors displays windows sound; do swiftc -O "$here/$tool.swift" -o "$here/bin/$tool"; done
wait $main
version="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$code/gamedeck/__init__.py")"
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
<key>CFBundleShortVersionString</key><string>$version</string>
<key>LSMinimumSystemVersion</key><string>15.0</string>
<key>NSHighResolutionCapable</key><true/>
<key>NSDownloadsFolderUsageDescription</key><string>McGames looks here for the Game Porting Toolkit that you download from Apple.</string>
<key>NSMicrophoneUsageDescription</key><string>Games use the microphone only for voice chat. They also run without it.</string>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
</dict></plist>
P
words() { # language, microphone, Downloads
  mkdir -p "$tmp/app/Contents/Resources/$1.lproj"
  printf '"NSMicrophoneUsageDescription" = "%s";\n"NSDownloadsFolderUsageDescription" = "%s";\n' "$2" "$3" \
    > "$tmp/app/Contents/Resources/$1.lproj/InfoPlist.strings"
}
words uk "Мікрофон потрібен іграм лише для голосового чату. Без нього вони теж працюють." \
  "Тут McGames шукає Game Porting Toolkit, який ти завантажуєш з Apple."
words en "Games use the microphone only for voice chat. They also run without it." \
  "McGames looks here for the Game Porting Toolkit that you download from Apple."
# The program itself: only what it reads, no person's data.
wait $side
in="$tmp/app/Contents/Resources/launcher"
mkdir -p "$in/native/vibration" "$in/bin"
cp -R "$code/gamedeck" "$code/web" "$code/recipes" "$in/"
cp -R "$here/bin" "$here/whisky-wrap" "$in/native/"
cp "$here/vibration/vibration.ini" "$in/native/vibration/"
cp "$here/legendary" "$in/bin/legendary"
rm -rf "$in/gamedeck/__pycache__" "$in/native/bin/gogdl"
python="$tmp/app/Contents/Resources/python"
cp -cR "$tools/runtime" "$python" 2>/dev/null || cp -R "$tools/runtime" "$python"
compiled "$in/gamedeck"
find "$tmp/app" -name .DS_Store -delete
"$here/sign.sh" "$tmp/app"
# The folder itself stays, so the Dock keeps finding the app after a rebuild.
mkdir -p "$apps"
# Up to 0.3 the app was next to the source. Moved, not copied, so the Dock keeps it.
old="$code/../McGames.app"
if [ -d "$old" ] && [ -z "${MCGAMES_APPS:-}" ]; then
  if [ -e "$app" ]; then rm -rf "$old"; else mv "$old" "$app"; fi
fi
mkdir -p "$app"
rm -rf "$app/Contents"
mv "$tmp/app/Contents" "$app/Contents"
echo "$app"
