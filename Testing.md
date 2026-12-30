# Troubleshooting & compatibility workarounds

Change one variable at a time. Keep working builds, saves and data backed up, and use separate test installs. A workaround is not evidence of a universal fix.

## Installation and build problems

| Symptom | What to check |
| --- | --- |
| Full Xcode or iPhoneOS SDK missing | Open Xcode, install its iOS components and select the correct developer directory. Repeat SDK checks. |
| Python, CMake, Ninja or pkg-config missing | Complete the guided dependency setup or use native Homebrew. Restart Terminal after changing PATH. |
| Setup stops or dependencies appear incomplete | Read the first error in reports/Setup.log and SetupResult.json; run Setup > Run checks. Retry only after resolving the error. |
| Download, checkout or checksum failure | Verify network access, pinned upstream availability and archive integrity. Do not bypass verification or substitute unreviewed sources. |
| Disk full or compilation killed | Check available space, close dependent builds and reduce parallel jobs. Back up and remove only known disposable test outputs, not original data. |
| Permission or invalid workspace path | Use a user-writable location without spaces; grant only needed folder access. Do not run the entire installer as root. |
| First trial fails after setup | First trial can prepare additional host/runtime sources; check recipe-work trial Prepare.log, then builds run Build.log and Result.json. |
| Cached component mismatch | Back up and move only the affected cache aside with Studio closed; retry after verifying dependencies. Do not erase the whole workspace. |
| Unsupported or ambiguous input | Confirm a valid local extracted layout, select the intended executable. Not every input is supported. |
| Signing or install fails | Confirm device OS, signing identity/workflow, bundle identity, and storage. Packaging success alone does not guarantee install or gameplay. |

## Startup and graphics recovery

**No unique startup pair** means the detector could not confidently assign both startup functions. The builder used the generic manifest. The tester reached gameplay in Midnight Club with this warning. Try the IPA before changing settings. If startup fails, check the data path and launch log before considering a repair.


1. Confirm the app uses the correct local data root and directory layout, and that the transfer completed.
2. For an eligible diagnostic build, use the data verification controls to check the transfer; read Studio-Transfer.txt. Disable repeated checks after verification.
3. Start with Metal if available. Try the low graphics preset (called Potato in some builds), 30 FPS and 1x resolution where supported.
4. If startup hangs, test with background shaders disabled. If needed select Vulkan under **Renderer (Next Launch)**. Fully quit and relaunch.
5. If Vulkan reaches gameplay but is slow or shows defects, return to Metal and fully relaunch. Compare the same scene and keep the configuration that works.
6. If settings are inaccessible, the existing empty-folder overrides can select a renderer when the app starts. Put StudioVulkan or StudioMetal beside the app's game folder in its own Documents directory, not inside game. Use only one marker at a time. Rename StudioVulkan to StudioVulkan-off (or similarly disable StudioMetal) to remove that marker's effect. Fully quit and reopen. A Metal override needs the Metal library to be available. Markers take precedence over the stored menu preference; disable them to return to menu control.
7. Check Studio-Launch.txt for the requested renderer. Check the device runtime log to confirm the actual backend.

These folder names are startup flags, not replacement game files. Switching the menu and using markers request a renderer at launch, but the markers override the normal preference. Neither operation repairs shaders or clears caches.

**Observed example — Spec Ops: The Line:** The initial iOS startup stalled. The user checked data, disabled background shaders, tested Vulkan and subsequently returned to Metal by disabling the Vulkan marker. The user reported normal gameplay after the sequence. Multiple variables changed, so the exact cause remains uncertain. Try the renderer selector first; the folder method is an alternative when needed.

## Build optimization and compatibility checks

- O2 is the initial compiler baseline. If a build crashes, stalls or behaves incorrectly, compare a separate O1 test build with identical game data and graphics settings. The CPU optimization level does not directly change resolution, frame cap or GPU backend.
- Standard mode is the normal baseline. A diagnostic build can collect more evidence; diagnostic single-pass is an experiment, not a universal optimization.
- Keep the successful configuration. A build that compiles is not necessarily compatible.
- The generic compatibility repair workflow is available for suitable automatic trials. It is opt-in, tied to the exact executable fingerprint and validates a candidate generated-code entry before regenerating. A matching saved profile can be selected locally. The validation is not proof of correctness; never apply an unrelated profile. Report recurring crashes with a redacted error and seek review before modifying the build.

**Observed example — Grand Theft Auto IV:** An isolated, revision-specific compatibility repair resolved the reported startup crash. The candidate includes a workflow for such repairs, but the successful local profile is not automatically preinstalled on fresh Macs.

**Observed example — Assassin's Creed: Brotherhood:** Rendering faults remain unresolved with the tested Metal path. Vulkan improved correctness in the user's comparison, but that does not establish complete compatibility. Report results rather than treating either renderer as a guaranteed fix.

## Reporting

Share the title and revision identifier, Studio version, target, Mac/device and OS, requested/actual renderer, O1/O2, build mode, graphics settings, specific symptom and minimal reproduction steps. Attach only relevant redacted log excerpts and screenshots you may share. Never upload protected game data, converted executables, generated game code, signing credentials or private paths.
