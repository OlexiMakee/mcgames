#!/bin/sh
# Rebuilds ../McGames.app and the helpers from source. `build.sh helpers` builds only the Windows helpers.
# Needs Apple's command line tools; zig comes from .venv (pip package ziglang) or from the system.
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
app="$here/../../McGames.app"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$here/bin"

# Built aside and renamed: a failed build must not leave half a file, and a running game keeps its own copy.
win() { out="$1"; shift; zig cc -target x86_64-windows-gnu -O2 -s -o "$tmp/$out" "$@" && mv "$tmp/$out" "$here/bin/$out"; }
helpers() {
  py="$here/../.venv/bin/python"
  if [ -x "$py" ] && "$py" -c 'import ziglang' 2>/dev/null; then zig() { "$py" -m ziglang "$@"; }
  elif command -v zig >/dev/null; then :
  else echo "zig is missing: .venv/bin/pip install ziglang" >&2; return 1; fi
  win window-follow.exe -municode -Wl,--subsystem,windows "$here/window-follow.c"
  win rockstar-helper.exe -municode -Wl,--subsystem,windows "$here/rockstar-helper.c"
  win EpicGamesLauncher.exe -municode -Wl,--subsystem,windows "$here/epic-parent.c"
  win booster.dll -shared "$here/vibration/p.c" "$here/vibration/p.def"
}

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
<key>CFBundleShortVersionString</key><string>0.3.1</string>
<key>LSMinimumSystemVersion</key><string>14.0</string>
<key>NSHighResolutionCapable</key><true/>
<key>NSMicrophoneUsageDescription</key><string>Games use the microphone only for voice chat. They also run without it.</string>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
</dict></plist>
P
mkdir -p "$tmp/app/Contents/Resources/uk.lproj" "$tmp/app/Contents/Resources/en.lproj"
echo '"NSMicrophoneUsageDescription" = "Мікрофон потрібен іграм лише для голосового чату. Без нього вони теж працюють.";' > "$tmp/app/Contents/Resources/uk.lproj/InfoPlist.strings"
echo '"NSMicrophoneUsageDescription" = "Games use the microphone only for voice chat. They also run without it.";' > "$tmp/app/Contents/Resources/en.lproj/InfoPlist.strings"
# macOS keeps the microphone answer for whoever matches this requirement. By default it is the hash of this very build,
# so every rebuild asked again.
codesign --force -s - -r='designated => identifier "local.gamedeck"' "$tmp/app"
# The folder itself stays, so the Dock keeps finding the app after a rebuild.
old="$here/../../Mc'Games.app"  # the name before 0.2.2
if [ -d "$old" ] && [ ! -e "$app" ]; then mv "$old" "$app"; fi
mkdir -p "$app"
rm -rf "$app/Contents"
mv "$tmp/app/Contents" "$app/Contents"
wait $side
