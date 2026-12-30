#!/usr/bin/env python3
"""Run in a port's project folder: adds performance presets and frame limit choices."""
from pathlib import Path
import shutil, sys

p = Path("ios-app/game_settings.mm")
s = p.read_text()
if '"max60"' in s:
    sys.exit(0)
if not Path(str(p) + ".orig").exists():
    shutil.copy(p, str(p) + ".orig")

def sub(old, new):
    global s
    assert s.count(old) == 1, "not found: " + old
    s = s.replace(old, new)

sub('{"30 FPS", "30"}, {"60 FPS", "60"}', '{"30", "30"}, {"40", "40"}, {"45", "45"}, {"60", "60"}')

# Order: language, frame limit, readback, texture fetch, anisotropic, batching,
# display output, gamma, render resolution, antialiasing.
start = s.index('    {"Potato", "potato"')
end = s.index('};\nNSString* const kPresetKey')
s = s[:start] + '''    {"Low", "potato", {nullptr, "30", "none", "false", "0", nullptr, "false", "false", "1", "none"}},
    {"Balanced", "balanced", {nullptr, "30", "none", "false", "2", nullptr, "false", "false", "1", "fxaa"}},
    {"Quality", "high", {nullptr, "30", "none", "false", "3", nullptr, "true", "false", "2", "fxaa"}},
    {"60 cap", "max60", {nullptr, "60", "none", "false", "2", nullptr, "false", "false", "1", "none"}},
''' + s[end:]

# 6 GB devices report a little under 6 GiB, so start them on Low.
sub("physicalMemory <= 5ULL * 1024 * 1024 * 1024", "physicalMemory <= 6656ULL * 1024 * 1024")
sub('@"Potato for low-end phones, Balanced recommended, High for strong phones. "',
    '@"Low for 6 GB devices, Balanced for most, Quality for M-series and Pro. "\n'
    '                    @"60 cap only raises the limit; a game locked to 30 stays at 30. "')
p.write_text(s)
print("presets added")
