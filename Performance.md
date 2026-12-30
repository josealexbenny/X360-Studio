# Performance experiments

## Use existing controls first
- Metal first; choose Low (called Potato in older builds), 30 FPS, 1× render resolution, Reduced display output, anisotropic filtering Off, background Metal shaders Off. Restart where indicated.
- 1× is the lowest supported render-scale choice exposed by the host; Reduced output changes presentation density, not necessarily guest render resolution. No fractional scale is claimed.
- Compatible automatic builds add an optional 25 FPS cap. Choose Low first, then 25. This changes the requested cap, not a promise of stable 25 FPS or correct timing. Return to 30 if game speed, physics or audio changes. Existing presets, renderer defaults and dependency binaries are untouched.
- No cache deletion, memory-limit bypass, forced clock changes, or global driver patch. Do not benchmark while file verification runs. Let an overheated device cool naturally before another run.

## Repeatable standalone experiment
Keep the working app and saves. Use one test build and one save/route, same controls, same display brightness, no charging during runs if practical. Test 30 cap vs 25 cap separately after cooling. Restart, wait for initial shader work, then run the same 5-minute route twice per cap. Record FPS range/typical FPS, frame drops, CPU/GPU HUD readings, RAM and heat at start and end; HUD counters are indicative, not a GPU profiler. Note audio/physics, missing textures or crashes. Keep the lower cap only if correct and repeatably smoother/cooler. Compare 1× with 2× only if already running 2×; avoid extra heat to demonstrate an expected loss.

Studio-Launch.txt records the requested renderer, graphics arguments and thermal state at launch; it does not record continuous frame times. For real sub-native resolution changes, inspect the exact upstream shader/render-target/resolve implementation and prototype against a separate runtime/driver build with synthetic content first. Do not guess fractional settings or treat output scaling as guest resolution. At this stage none of the new performance behavior is device-verified.
