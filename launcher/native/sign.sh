#!/bin/sh
# Signs the app with a certificate made on this Mac, so macOS knows the next build as the same app and keeps the
# microphone answer. Free: no Apple account. The key never leaves the Mac and signs nothing else.
# Everything happens in a keychain and a home folder of its own: the person's keychains are never opened or listed.
set -eu
app="$1"
own="${MCGAMES_SUPPORT:-$HOME/Library/Application Support/McGames}/signing"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
ssl=/usr/bin/openssl

if [ ! -s "$own/key.pem" ] || ! $ssl x509 -in "$own/cert.pem" -noout -checkend 0 >/dev/null 2>&1; then
  mkdir -p "$own"
  chmod 700 "$own"
  cat > "$tmp/request" <<'P'
[req]
distinguished_name=name
x509_extensions=use
prompt=no
[name]
CN=McGames on this Mac
[use]
basicConstraints=critical,CA:false
keyUsage=critical,digitalSignature
extendedKeyUsage=critical,codeSigning
P
  (
    umask 077
    $ssl req -x509 -newkey rsa:2048 -nodes -days 7300 -config "$tmp/request" -keyout "$tmp/key" -out "$tmp/cert" 2>/dev/null
  )
  mv "$tmp/cert" "$own/cert.pem"
  mv "$tmp/key" "$own/key.pem"
fi

hash="$($ssl x509 -in "$own/cert.pem" -noout -fingerprint -sha1 | cut -d= -f2 | tr -d :)"
word="$($ssl rand -hex 16)"
chain="$tmp/sign.keychain-db"
$ssl pkcs12 -export -inkey "$own/key.pem" -in "$own/cert.pem" -out "$tmp/both.p12" -passout "pass:$word"
export HOME="$tmp/home"
mkdir -p "$HOME/Library/Keychains" "$HOME/Library/Preferences"
security create-keychain -p "$word" "$chain"
security unlock-keychain -p "$word" "$chain"
security import "$tmp/both.p12" -k "$chain" -P "$word" -T /usr/bin/codesign >/dev/null
security set-key-partition-list -S apple-tool:,apple: -s -k "$word" "$chain" >/dev/null
security list-keychains -s "$chain"
codesign --force -s "$hash" --keychain "$chain" \
  -r="designated => identifier \"local.gamedeck\" and certificate leaf = H\"$hash\"" "$app"
security delete-keychain "$chain"
