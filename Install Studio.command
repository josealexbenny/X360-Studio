#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
work="$HOME/X360-Toolkit-Workspace-v02"
if [[ $(uname -s) != Darwin || $(uname -m) != arm64 ]];then echo "Needs Apple Silicon macOS.";exit 1;fi
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
if [[ -L "$work" || -L "$work/program" ]]; then echo "Unexpected workspace link.";exit 1;fi
for entry in downloads reports dependencies extracted builds profiles adapters recipe-work tools layouts-touch1 repairs developer-dir.txt python-path.txt; do
  if [[ -L "$work/$entry" ]]; then echo "Workspace link needs review: $work/$entry"; exit 1; fi
done
echo "X360 Studio • release candidate 0.8.0-rc2"
echo "Only use your own legally obtained dumps where permitted. Never share game data or generated IPAs."
echo "This setup runs local and external build scripts. Read Dependencies.md before continuing."
if [[ ! -s "$work/python-path.txt" || ! -f "$work/workspace.json" || ! -x "$(cat "$work/python-path.txt" 2>/dev/null)" || "${1:-}" == "--repair" ]] || grep -Eq '"status"[[:space:]]*:[[:space:]]*"(stopped|started)"' "$work/reports/SetupResult.json" 2>/dev/null; then
  echo "Set up dependencies in $work"
  read -r -p "Proceed with guided setup? [y/N] " reply
  [[ "$reply" == y || "$reply" == Y ]] || exit 1
  /bin/bash Engine/Fresh-Setup.command --studio
fi
py="$(cat "$work/python-path.txt")"
"$py" -I -B -c 'import sys, platform; sys.exit(0 if sys.version_info >= (3,11) and platform.machine()=="arm64" else "Need ARM64 Python 3.11+. Run setup with --repair.")'
saved_dev="$(cat "$work/developer-dir.txt" 2>/dev/null || true)"
chosen_dev=""
for candidate in "${DEVELOPER_DIR:-}" "$saved_dev" "$(/usr/bin/xcode-select -p 2>/dev/null || true)" /Applications/Xcode.app/Contents/Developer /Applications/Xcode*.app/Contents/Developer; do
  [[ -n "$candidate" && -x "$candidate/usr/bin/xcodebuild" && -d "$candidate/Platforms" ]] || continue
  sdk="$(DEVELOPER_DIR="$candidate" /usr/bin/xcrun --sdk iphoneos --show-sdk-version 2>/dev/null || true)"
  if [[ "${sdk%%.*}" =~ ^[0-9]+$ ]] && [[ "${sdk%%.*}" -ge 26 ]] && DEVELOPER_DIR="$candidate" /usr/bin/xcodebuild -checkFirstLaunchStatus >/dev/null 2>&1; then
    chosen_dev="$candidate"
    break
  fi
done
if [[ -z "$chosen_dev" ]]; then
  echo "Open full Xcode, finish first launch, install the iOS 26+ platform and select Xcode in Settings > Locations. Run the installer again."
  exit 1
fi
export DEVELOPER_DIR="$chosen_dev"
echo "Using $DEVELOPER_DIR (iPhoneOS $sdk)"
if [[ "$saved_dev" != "$chosen_dev" ]]; then
  dev_tmp="$(mktemp "$work/.studio-dev.XXXXXXXX")"
  printf '%s\n' "$chosen_dev" > "$dev_tmp"
  mv "$dev_tmp" "$work/developer-dir.txt"
fi
echo "Checking your installed dependencies…"
"$py" -I -B Engine/cli.py doctor > /dev/null
"$py" -I -B verify_engine.py readiness "$work/reports/Doctor.json"
target="$HOME/Applications"
mkdir -p "$target" "$work/program"
tmp="$(mktemp -d "$target/.x360studio.XXXXXXXX")"
trap 'rm -rf "$tmp"' EXIT
app="$tmp/X360 Studio 0.8.0-rc2.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
engine="$(mktemp -d "$work/program/Studio-0.8.0-rc2-XXXXXXXX")"
echo "Checking engine files in $engine"
"$py" -I -B verify_engine.py "$engine" "$app/Contents/Info.plist" copy
cp studio.html Touch-Designer.html "$app/Contents/Resources/"
cp Studio.icns "$app/Contents/Resources/"
echo "Building X360 Studio 0.8.0-rc2 locally with Xcode…"
/usr/bin/xcrun --sdk macosx clang -fobjc-arc -fblocks -O2 -arch arm64 -mmacosx-version-min=13.0 -framework Cocoa -framework WebKit Studio.m -o "$app/Contents/MacOS/Studio"
/usr/bin/codesign --force --sign - "$app"
dest="$target/X360 Studio 0.8.0-rc2.app"
if [[ -e "$dest" ]];then dest="$target/X360 Studio 0.8.0-rc2 ${engine##*-}.app";fi
/usr/bin/codesign --verify --strict "$app"
echo "Testing a sample folder in an isolated workspace…"
"$py" -I -B verify_engine.py "$engine" "$app/Contents/Info.plist" test
echo "Checking the touch overlay against your iOS SDK…"
if ! "$py" -I -B check-touch.py; then
  echo "Touch preflight failed. Review the Xcode error above. Your previous Studio remains available."
  exit 1
fi
echo "Checking diagnostic code against the iPhoneOS SDK…"
/usr/bin/xcrun --sdk iphoneos clang++ -x objective-c++ -std=c++23 -fobjc-arc -fblocks -target arm64-apple-ios26.0 -isysroot "$(/usr/bin/xcrun --sdk iphoneos --show-sdk-path)" -fsyntax-only -include Engine/StudioProbe.h /dev/null
mv "$app" "$dest"
echo "Installed $dest"
echo "Keep older Studio versions closed while building."
/usr/bin/open -n "$dest"
