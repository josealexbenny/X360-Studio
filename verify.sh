#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
for file in 'Install Studio.command' 'Check Builds.command' Engine/Fresh-Setup.command; do bash -n "$file"; done
python3 -B -m unittest discover -s Engine
python3 -B -m unittest test_audit
"${CXX:-c++}" -std=c++17 -Wall -Wextra -Werror Engine/test_renderer.cpp -o "$scratch/test_renderer"
"$scratch/test_renderer"
echo "PASS - all 32 renderer selection combinations."
node test-ui.js
node test-touch.js
engine="$scratch/Studio-0.8.0-rc2-sample"
mkdir "$engine"
python3 -I -B verify_engine.py "$engine" "$scratch/Info.plist" copy
python3 -I -B verify_engine.py "$engine" "$scratch/Info.plist" test
if [[ "$(uname -s)" == Darwin ]]; then
  /usr/bin/xcrun --sdk macosx clang -fobjc-arc -fblocks -O2 -arch arm64 -mmacosx-version-min=13.0 -framework Cocoa -framework WebKit Studio.m -o "$scratch/Studio"
  /usr/bin/xcrun --sdk macosx clang -fobjc-arc -arch arm64 -fsyntax-only Engine/MacLaunch.m
  python3 -B check-touch.py
  /usr/bin/xcrun --sdk iphoneos clang++ -x objective-c++ -std=c++23 -fobjc-arc -fblocks -target arm64-apple-ios26.0 -isysroot "$(/usr/bin/xcrun --sdk iphoneos --show-sdk-path)" -fsyntax-only -include Engine/StudioProbe.h /dev/null
  echo "PASS - macOS compilation and Apple SDK header checks."
else
  echo "SKIPPED - Apple SDK checks require macOS."
fi
