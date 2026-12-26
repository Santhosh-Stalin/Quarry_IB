#!/bin/bash
# Turns a Quarry Mac zip into a disk image. Run on a Mac (it uses hdiutil):
#   bash make_dmg.sh Quarry-Mac-Full.zip      ->  Quarry-Mac-Full.dmg next to the zip
set -e
ZIP="${1:?usage: make_dmg.sh path/to/Quarry-Mac-*.zip}"
OUT="${ZIP%.zip}.dmg"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
mkdir "$T/root"
unzip -q "$ZIP" -d "$T/root"
VER="$(cat "$T/root/Quarry/VERSION" 2>/dev/null || echo "")"
[ -f "$T/root/Quarry/README-Mac.txt" ] && cp "$T/root/Quarry/README-Mac.txt" "$T/root/READ ME FIRST.txt"
rm -f "$OUT"
hdiutil create -volname "Quarry $VER" -srcfolder "$T/root" -ov -format UDZO "$OUT"
echo "Made $OUT"
