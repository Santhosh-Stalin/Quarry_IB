#!/bin/bash
# Checks GitHub for a newer Quarry and installs it. Your worksheets, progress and added papers are kept.
DEST="$HOME/Quarry"
REPO="Santhosh-Stalin/Quarry_IB"
have="$(cat "$DEST/VERSION" 2>/dev/null || echo 0)"
echo "Installed version: $have"
latest="$(curl -fsSL "https://api.github.com/repos/$REPO/releases/latest" | sed -n 's/.*"tag_name": *"v\{0,1\}\([^"]*\)".*/\1/p' | head -1)"
[ -n "$latest" ] || { echo "Could not reach GitHub. Check your internet connection."; read -r -p "Press Return to close. " _ || true; exit 1; }
echo "Latest version:    $latest"
if [ "$have" = "$latest" ]; then echo "You already have the latest version."; read -r -p "Press Return to close. " _ || true; exit 0; fi
read -r -p "Install $latest now? (y/n) " ans
[ "$ans" = "y" ] || exit 0
T="$(mktemp -d)"
curl -fL -o "$T/q.zip" "https://github.com/$REPO/releases/latest/download/Quarry-Mac-System.zip" || { echo "Download failed."; exit 1; }
unzip -q "$T/q.zip" -d "$T" && bash "$T/Quarry/install.command"
rm -rf "$T"
