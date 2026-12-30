# Authorized adapter contract, schema 1

For registered adapters, the toolkit expects the adapter to be supplied by its developer or by a user
authorized to use the relevant host/runtime code. The separate automatic trial path stages a generic host and may infer startup addresses. Use the same language-specific conventions as the
original local ReXGlue CMake host. Only reviewable, trusted local adapters
should be registered or built.

Structure (all paths relative, no external symlinks):

    adapter/
      adapter.json
      LICENSE*                          preserve original notices
      host/
        example_manifest.toml            original authorized manifest
        game_fixes.cpp                   authorized developer-supplied host glue
        renderer_options.h
        ios-app/CMakeLists.txt
        ios-app/...                      original local host sources
        ios-cpu/CMakeLists.txt
        templates/codegen/register_cpp.inja
        ...                              needed root headers and manifest includes
      runtime/
        include/rex/ppc/context.h
        thirdparty/sdl3/include/SDL3/SDL_main.h
        out/ios-arm64/librexbase.dylib
        out/ios-arm64/...                full required runtime library set
      driver/
        librexgpu-xenos-metal.dylib

Descriptor (example only, not a working adapter; use the actual SHA-256 of your
authorized executable and known data requirements):

    {
      "schema": 1,
      "layout": "rexglue-cmake-0.13.1",
      "id": "example",
      "title": "Example application",
      "input_sha256": "64 lowercase hex digits",
      "required_data": ["default.xex", "data"],
      "runtime_origin": "describe the exact authorized build and revisions",
      "controls": "describe the actual host implementation",
      "source_rebuild_ready": false
    }

ID is lowercase alphanumeric, starting with a letter, 3–31 characters. The
manifest must use the same project name, 0.13.1 SDK, local templates folder,
input/default.xex and generated/default. Include files must be present inside
the host tree. No guest-specific hooks are guessed. The host is expected to
expose the documented ReXGlue CMake options REXGLUE_SDK and REXGLUE_IOS_SOURCE
and the uppercase profile-specific options for generated directory, driver,
test bundle identifier, shader store and icon catalog. The app target must
produce <id>.app and bundle the listed iOS runtime dylibs plus RemoteIO
and Metal driver in Frameworks. The actual host code can include extra
title-specific configuration only if it works within this explicit contract.
Use a distinct schema/runner for a different host layout.

The kit stages local source/config files, runtime headers and the exact
library set listed in toolkit.py. It doesn't copy original executable/data,
compiled game objects, optional shader data, generated sources, private keys,
or encoded game artwork from the adapter. Compile consumes only the local
user-supplied executable in a fresh private build directory. No generated
game files are sent to a server by the kit. License notices are retained where
supplied; check all third-party rights before any transfer.

For genuine fresh source builds of title-specific runtime/driver libraries,
the adapter owner must also provide the exact upstream commits, ordered
patches, required untracked source files, and tested build commands/options.
The public ReXGlue/XeniOS source bootstrap is not a substitute for these
changes. This release does not attempt to invent missing source code.

## Source-only recipe contract (v0.2)

The new source-adapter installer executes only an explicitly trusted local
recipe. A developer can distribute this independent of any existing compiled
runtime, subject to applicable licences and permissions.

    source-recipe/
      source_recipe.json
      prepare.py
      source/            authorized host/runtime/driver source and patches
      ...                required local recipe inputs and licence notices

Descriptor:

    {
      "schema": 1,
      "entry": "prepare.py",
      "id": "example",
      "input_sha256": "64 lowercase hex digits",
      "requires_public_graphics": false
    }

prepare.py is a developer-supplied build entry point, not included in the
toolkit. It is called with these arguments:

    --dependencies <workspace>/dependencies
    --work <fresh-private-run-directory>
    --output <fresh-private-run-directory>/adapter

The script must prepare the authorized host and build the required runtime
and Metal driver binaries from the pinned public dependencies and its
supplied, redistributable modifications. It must write the schema 1 prepared
adapter layout described above at --output, using the exact same id and
input_sha256. No original game data is passed to this source-preparation
stage. Game input is provided only later for a local build.

The dependencies contain sdk/, moltenvk/, rexglue-source/ and xenios/.
If requires_public_graphics is true, ios-release-build/ is required too.
Do not modify shared upstream source checkouts or assume any paths outside
the explicitly supplied dependencies/work/output and recipe directory. Make
a separate working source copy inside --work before applying any runtime
patches. Preserve all third-party notices and permissions. Do not include
commercial game files, generated game code, keys, signing identities or
shader caches. Use of a recipe entails execution of its local code; review
it before marking it trusted. The toolkit does not fetch or execute arbitrary
remote adapter code.

Install with menu 8 or:

    python3 toolkit.py source-adapter "/path/to/recipe" --trust-local-adapter

The installer validates the output layout/fingerprint, registers it for
matching local game imports, and records Prepare.log and Result.json. Actual
compatibility is determined only by a successful build and device test.
No pre-existing project paths or binaries are assumed by this new interface.
