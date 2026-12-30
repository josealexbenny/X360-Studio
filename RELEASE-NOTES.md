# X360 Studio 0.8.0-rc2

This preview builds the Mac app from source and creates unsigned iPhone and iPad test packages. Use an Apple Silicon Mac with full Xcode and iOS SDK 26 or later. Download the named ZIP and follow the README. The checksum is supplied separately.

- Fixed title lookup when macOS exposes two paths to the same extraction directory. Added a regression test and corrected the mock launcher path assertion.
- Updated glass-style Studio panels and touch inspector.
- Three text modes across all layouts, plus per-button input names.
- Fire and Handbrake symbols, visual shape selection and direct input mapping.
- Eight reported titles in the compatibility list, including Black Ops II and Midnight Club.

Back up layouts first. Existing game installs need a new Studio Touch build for this editor. The candidate has separate app identifiers and shares the local workspace. Compatibility depends on the title and revision. Brotherhood still has rendering issues. GTA IV and Spec Ops may need the manual steps in Testing.md.

Bring your own authorized files and signing setup. Share this project link and keep generated game files private.
