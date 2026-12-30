# X360 Studio

Build experimental iPhone and iPad ports from your own authorized Xbox 360 software on an Apple Silicon Mac. Studio manages the local toolchain, reuses extracted game folders and packages an unsigned IPA. Design your touch layout on the Mac or edit it during play.

**0.8.0-rc2 · Source installer**  •  [Compatibility](Compatibility.md)  •  [Guide](Guide.md)  •  [Troubleshooting](Testing.md)  •  [Dependencies](Dependencies.md)

![Studio Touch editor showing the Fire icon and text controls over the built-in sample landscape](Touch-preview.png)

*Layout preview with a synthetic background. Try it by opening Touch-Designer.html in a landscape browser and choosing Layout.*

## Before you start

- **Mac** — Apple Silicon, full [Xcode](https://developer.apple.com/xcode/resources/) with the iOS 26+ SDK, network access and ample free disk space. Open Xcode once and finish setup. Studio warns below 30 GB. Some builds need more.
- **Tools** — Native Python 3.11+, Git, CMake, Ninja and pkg-config. With [Homebrew](https://brew.sh/) installed, the guided setup can install missing packages. You can also run `brew install python cmake ninja pkgconf` first.
- **Device** — iOS or iPadOS 26+ and your own app signing and installation method.
- **Input** — Use your own lawful dump only when authorized. Read [permitted use](Use.md) and review the [external code](Dependencies.md) before proceeding. No games, keys or prebuilt game apps are included. Keep your data, IPAs and generated code private.

## Install on your Mac

1. Quit other Studio versions. Keep your existing app, original inputs and saves. Read Dependencies.md and Use.md before accepting any build prompts.
2. Download the named X360-Studio-0.8.0-rc2.zip release asset and unzip it in Downloads. If using a Git checkout, run the installer from the repository root. Open Terminal and run the following commands together.

   ```sh
   cd "$HOME/Downloads/X360-Studio-0.8.0-rc2" &&
   bash "Install Studio.command"
   ```

3. Existing installations reuse compatible dependencies. On a new Mac use the full Xcode app with an iOS 26 or newer SDK and complete its first launch. If you want automatic trials, answer Yes to building the XeniOS graphics base during dependency setup. Review prompts for any external downloads. Failed checks show what is missing. To repeat guided setup, run `bash "Install Studio.command" --repair` from this same directory.
4. The installer checks the engine files, builds and locally signs the Mac app, verifies synthetic imports and checks the touch editor and diagnostics against the Apple SDK. It opens the new app in ~/Applications when successful. A new app name and bundle identifier keep earlier Studio installations available. If setup reports limited functionality, use Setup → Run checks and complete the missing requirements before trying an automatic build.

## Test a title

Use only software you are authorized to process. The default workspace is ~/X360-Toolkit-Workspace-v02. Studio shares dependencies, extraction records, profiles, saved layouts, repairs, reports and build history with your previous installation. Keep only one build session running. The installer may update the workspace's Xcode selection. The Mac app currently targets iPhone and iPad.

- Choose game opens an existing source folder or supported ISO. Select a previously extracted folder directly if it predates the extraction catalog. Recognized unchanged extractions can be reused. The first RC2 trial may rebuild its runtime cache because the recipe file fingerprint changed. Older unnamed folders are left intact.
- Review the name and output filename. The icon button accepts a PNG or JPEG. For the first test keep O2 and Studio Touch. Standard mode and four jobs are under Build options. Leave Compatibility repair empty unless you have a specific diagnosed error.
- Edit layout opens the Mac preview. Choose Layout to start editing. Undo and Redo keep up to 40 edits per session. Each drag or slider adjustment counts as one edit. Hide or Show toggles the panel, and the arrow switches sides. Done saves the draft and Cancel discards it. Use Settings → Export for backups. Mac edits are stored per executable and affect subsequent Studio builds using that layout.
- Review the code trust prompt and choose the build option offered. Open the output in Finder. The IPA is unsigned and requires your own signing workflow. Each build gets a new output folder. The requested Studio Touch app identifier ends in .touch080rc2. Check that your signing software keeps the test install separate before installing. Rebuilds of the same configuration can replace another test install.
- Select Show game data to locate the data root. For a standard default.xex build, copy its contents to Documents/game inside the new device container, keeping default.xex directly under game. Avoid a second nested folder. Other launch executables may need a separate data copy as explained in Guide.md. Leave the shared Mac folder in place.
- In a compatible device build, pause and tap Layout to change controls. The editor works without rebuilding. Existing IPAs retain their previous interface. Incompatible overlays may keep their original controls with a warning.
- Confirm startup, touch input, audio, graphics, save/load and a cold restart. See Testing.md for comparisons and recovery. Keep game files, generated code, IPAs and private logs local.

## Customize the controls

In **Layout → Button**, tap a button or use the arrows to select it. Choose an icon, edit its name and pick a shape. Use **Map input** to change its Xbox input. The artwork alone never changes the action. Choose a parking brake symbol for a driving layout or the Fire symbol for a shooter.

| Text on all layouts | What stays visible |
| --- | --- |
| All text | Custom names, icons and input names unless individually disabled |
| Custom only | Custom names and icons |
| No text | Icons and button surfaces. Assign icons first to avoid blank buttons. |

Switch modes at any time. Names stay saved. **Settings** has camera controls, sprint, JSON import and export. **Layouts** has the directional switch. Existing IPAs need one rebuild for this update.

## What to expect

An IPA can build successfully and still have startup, input or graphics problems. A warning about an ambiguous startup pair means Studio kept the generic manifest. Test the build before attempting any repair. See [reported results](Compatibility.md) for eight titles and [how to report a problem](CONTRIBUTING.md).

## Roadmap

The next areas to investigate are sustained frame pacing and macOS game output. Running the builder on iOS remains a research idea. There is no promised release date for either target.

## Development

Run `bash verify.sh` with Python 3.11+, Node and a C++17 compiler. Apple SDK checks require macOS and Xcode. Run `python3 package.py` to create a source ZIP and checksum in `dist/`. See [release steps](PUBLISH.md) for review and GitHub instructions.

## Licence

X360 Studio's original code is licensed under the
[GNU General Public License v3.0 only](LICENSE).

Contributions, improvements and community forks
are welcome.

Third-party components retain their respective
licences and copyright notices.

## Credits

Special thanks to the developers and contributors
behind ReXGlue, XeniOS, Wolverine iOS, MoltenVK,
extract-xiso and Slang.

See [Third-Party Notices](THIRD-PARTY-NOTICES.md)
for acknowledgements and source references.

## Support the project

If you find X360 Studio useful, consider starring
the repository, sharing it with the community and
contributing compatibility reports.

- [Report an issue](https://github.com/josealexbenny/X360-Studio/issues)
- [Join discussions](https://github.com/josealexbenny/X360-Studio/discussions)

Please share the repository link instead of
redistributing generated game files.
