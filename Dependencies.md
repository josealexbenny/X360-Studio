# Dependencies and trust

## What to prepare yourself

- A native arm64 Apple Silicon Mac with a macOS version suitable for your Xcode. The local Mac app sets a deployment target of macOS 13. Xcode and the SDK can require a newer system.
- [Full Xcode](https://developer.apple.com/xcode/resources/) with the iPhoneOS 26 or newer SDK. Open it once, accept its terms and finish installing components. The generated app targets iOS or iPadOS 26 or newer.
- Native Python 3.11 or newer, Git, CMake, Ninja and pkg-config. Setup can offer to install missing CLI packages using [Homebrew](https://brew.sh/). Install Homebrew yourself if needed. Node is only required for developer checks.
- Internet access, ample free space, your own authorized game data and your own iOS signing setup. Avoid spaces in the workspace path. The driver script assumes this. Studio warns below 30 GB free. A fresh setup or large title can need substantially more. An existing extraction saves space.

## What runs locally

The installer compiles Studio with Xcode. First setup downloads external components to `~/X360-Toolkit-Workspace-v02`. The automatic host is obtained on first trial. A first build can take much longer than later builds. Parallel jobs affects the final compile. Some upstream preparation steps use their own concurrency. Review the prompts before accepting.

| External project | Selection in this candidate | Role and verification |
| --- | --- | --- |
| [ReXGlue](https://github.com/rexglue/rexglue-sdk) | v0.13.1, source `0834472ee354e10b90555019c89a921dc14369f0` | Static translation and runtime. SDK archive SHA-256 and source revision checked. |
| [MoltenVK](https://github.com/KhronosGroup/MoltenVK) | v1.4.2 iOS static library | Vulkan path. Archive SHA-256 checked. |
| [XeniOS](https://github.com/xenios-jp/XeniOS) | `0761cac73829cbb7dc2b85ba4060fe01e6d4bb27` | Renderer inputs and shader tools. Source revision checked. |
| [WolverineiOS](https://github.com/tikipro7/wolverine-ios) | `284f9e639c8a67b6a092a9ba41ddbc65325723b6` | Host, runtime patches and driver scripts. External checkout on first automatic trial. Review the current permissions before use. |
| [extract-xiso](https://github.com/XboxDev/extract-xiso) | `build-202609111233` | The guided setup builds this tool for eligible ISO inputs. Tag only. Folder imports do not use the extractor. |
| [Slang](https://github.com/shader-slang/slang) | Version read from the XeniOS checkout when needed | Shader tool. Fallback checks the digest supplied by the corresponding release. |

The SDK and MoltenVK digests are in `Engine/toolkit.py`. A pinned revision does not certify an upstream project or verify every file in an existing checkout. Submodules, controller/compatibility data, Homebrew packages and some auxiliary inputs can change or become unavailable. Review the actual downloads on a clean Mac before public release. Setup can execute external scripts and is not sandboxed.

## Failures

- For a stopped setup, read the first error in `reports/Setup.log` and check `reports/SetupResult.json` in the workspace. Resolve it before repeating setup. Do not bypass integrity checks.
- An unavailable upstream revision or a changed format is a release blocker. Do not substitute a random fork or another SDK.
- A cached trial integrity mismatch stops reuse. Back up the affected folder and move that one folder aside with Studio closed. Do not erase your workspace.
- A generic trial cannot handle every title-specific hook, service, secondary executable or GPU feature. Registered adapters are a separate trust decision.
