# Testing and contributions

Please share the repository link with other testers. Keep game files, translated code, IPAs, keys, signing files and unfiltered logs private. Use the compatibility issue template. Record your device, system version, exact title revision, Studio version, settings, what you tried and the first relevant redacted error. Describe whether you reached menus, gameplay, saving and a cold restart.

Use synthetic input for regression tests. Changes to the editor live in Engine/Touch.html. Regenerate Touch-Designer.html by replacing the // SCENE marker with the contents of scene.js. Keep the UIKit gameplay view in Engine/Touch.inc in sync. Review changes before updating the corresponding SHA-256 entries in EngineFiles.json. Run bash verify.sh before submitting. Include only original contributions or files you have permission to share.
