#!/bin/bash
# Fresh Apple Silicon Mac bootstrap. No already-downloaded project paths are used.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK="$HOME/X360-Toolkit-Workspace-v02"
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"
umask 077
pause_exit() { echo; read -r -p "Press Return to close this window..." answer || true; exit "$1"; }
echo
echo "X360 Studio | Dependency setup"
echo "Workspace: $WORK"
echo "This installs public build prerequisites, not games or title-specific adapters."
if [ "$(uname -s)" != Darwin ] || [ "$(uname -m)" != arm64 ]; then
  echo "Use an Apple Silicon Mac in native arm64 mode. Windows/Linux and iOS devices cannot use this Xcode build runner."
  pause_exit 1
fi
if [ -L "$WORK" ]; then echo "Refusing a symlinked workspace."; pause_exit 1; fi
for entry in downloads reports program developer-dir.txt python-path.txt; do
  if [[ -L "$WORK/$entry" ]]; then echo "Workspace link needs review: $WORK/$entry"; pause_exit 1; fi
done
mkdir -p "$WORK/downloads" "$WORK/reports" "$WORK/program"
chmod 700 "$WORK"
# Locate full Xcode without changing the system-wide developer directory.
valid_dev() { [ -n "$1" ] && [ -x "$1/usr/bin/xcodebuild" ] && [ -d "$1/Platforms" ]; }
DEV=""
saved_dev="$(cat "$WORK/developer-dir.txt" 2>/dev/null || true)"
for candidate in "${DEVELOPER_DIR:-}" "$saved_dev" "$(/usr/bin/xcode-select -p 2>/dev/null || true)" /Applications/Xcode.app/Contents/Developer /Applications/Xcode*.app/Contents/Developer; do
  valid_dev "$candidate" || continue
  sdk="$(DEVELOPER_DIR="$candidate" /usr/bin/xcrun --sdk iphoneos --show-sdk-version 2>/dev/null || true)"
  if [[ "${sdk%%.*}" =~ ^[0-9]+$ ]] && [[ "${sdk%%.*}" -ge 26 ]] && DEVELOPER_DIR="$candidate" /usr/bin/xcodebuild -checkFirstLaunchStatus >/dev/null 2>&1; then
    DEV="$candidate"
    break
  fi
done
if ! valid_dev "$DEV"; then
  echo "Full Xcode with iOS SDK 26+ is required. Open Xcode once and finish installing the iOS platform."
  read -r -p "Open Apple's Xcode download page now? [Y/n] " answer
  if [ "$answer" != "n" ] && [ "$answer" != "N" ]; then
    /usr/bin/open "https://developer.apple.com/xcode/resources/"
  fi
  echo "After installation, open Xcode, complete its first-launch setup and install the iOS platform. Reopen Fresh-Setup.command."
  echo "If Xcode is in a nonstandard location, use Xcode's Locations settings to select its command line tools."
  pause_exit 1
fi
export DEVELOPER_DIR="$DEV"
printf '%s\n' "$DEV" > "$WORK/developer-dir.txt"
if ! /usr/bin/xcodebuild -checkFirstLaunchStatus > /dev/null 2>&1; then
  echo "Xcode initial setup is not complete. Open Xcode and accept the licence and requested components."
  /usr/bin/open "${DEV%/Contents/Developer}" || true
  echo "Then run Install Studio.command again."
  pause_exit 1
fi
IOS_SDK="$(/usr/bin/xcrun --sdk iphoneos --show-sdk-version 2>/dev/null || true)"
SDK_MAJOR="${IOS_SDK%%.*}"
if ! [[ "$SDK_MAJOR" =~ ^[0-9]+$ ]] || [ "$SDK_MAJOR" -lt 26 ]; then
  echo "iPhoneOS SDK 26 or newer is required. Install the iOS platform in full Xcode, or update Xcode."
  /usr/bin/open "https://developer.apple.com/xcode/resources/" || true
  pause_exit 1
fi
echo "Xcode: $DEV"
echo "iPhoneOS SDK: $IOS_SDK"
find_python() {
  PY=""
  for p in /opt/homebrew/bin/python3 /usr/local/bin/python3 "$(command -v python3 2>/dev/null || true)"; do
    if [ -n "$p" ] && [ -x "$p" ] && "$p" -c 'import sys,platform; sys.exit(not(sys.version_info >= (3,11) and platform.machine()=="arm64"))' 2>/dev/null; then
      PY="$p"; break
    fi
  done
}
find_python
packages=()
[ -n "$PY" ] || packages+=("python")
command -v cmake >/dev/null 2>&1 || packages+=("cmake")
command -v ninja >/dev/null 2>&1 || packages+=("ninja")
command -v pkg-config >/dev/null 2>&1 || packages+=("pkgconf")
if [ "${packages[0]+yes}" = "yes" ]; then
  BREW="$(command -v brew || true)"
  if [ -z "$BREW" ] && [ -x /opt/homebrew/bin/brew ]; then BREW=/opt/homebrew/bin/brew; fi
  if [ -z "$BREW" ]; then
    echo "Missing tools: ${packages[*]}. Install them separately or use Homebrew from https://brew.sh/ and run setup again."
    pause_exit 1
  fi
  echo "Missing CLI packages: ${packages[*]}"
  read -r -p "Install them using Homebrew? [Y/n] " answer
  if [ "$answer" = n ] || [ "$answer" = N ]; then pause_exit 1; fi
  "$BREW" install "${packages[@]}"
fi
find_python
if [ -z "$PY" ]; then echo "Python 3.11+ was not located after setup."; pause_exit 1; fi
printf '%s\n' "$PY" > "$WORK/python-path.txt"
echo
echo "Next: download verified ReXGlue SDK and MoltenVK; obtain pinned ReXGlue and XeniOS sources; build the ISO extraction utility."
echo "Source checkouts and compiled libraries can require considerable disk space and time."
read -r -p "Continue with public dependency setup? [Y/n] " answer
if [ "$answer" = n ] || [ "$answer" = N ]; then pause_exit 1; fi
FLAGS=(--sources --extractor)
read -r -p "Build XeniOS graphics for automatic trials now? [Y/n] " answer
if [ "$answer" != n ] && [ "$answer" != N ]; then FLAGS+=(--graphics); fi
set +e
"$PY" -I -B -u "$HERE/cli.py" --root "$WORK" setup "${FLAGS[@]}" 2>&1 | /usr/bin/tee "$WORK/reports/Setup.log"
status=${PIPESTATUS[0]}
set -e
if [ "$status" -ne 0 ]; then
  echo "Setup stopped. Retain $WORK/reports/Setup.log and SetupResult.json and rerun after resolving the reported issue."
  pause_exit "$status"
fi
if [[ "${1:-}" == "--studio" ]]; then echo "Dependency setup complete. Continuing to Studio."; exit 0; fi
echo "Public setup finished. Choose 9 and run Install Studio.command for graphical trials."
if [ ! -e "$WORK/X360 Toolkit.app" ]; then
  if ! "$PY" "$HERE/toolkit.py" --root "$WORK" make-app; then
    echo "Launcher creation failed; the Terminal menu remains available."
  fi
fi
exec "$PY" "$HERE/toolkit.py" --root "$WORK" menu
