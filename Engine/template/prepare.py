#!/usr/bin/env python3
"""X360 Toolkit v0.2 source recipe: builds a schema 1 adapter from pinned public sources."""
import argparse, json, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOST_URL = "https://github.com/tikipro7/wolverine-ios"
HOST_REV = "284f9e639c8a67b6a092a9ba41ddbc65325723b6"
REX_REV = "0834472ee354e10b90555019c89a921dc14369f0"
LIBS = ("rexbase rexppc rexapp rexkernel rexxam rexxbdm SDL3.0 rexgpu-xenos-vulkan "
        "rexfilesystem rexhid rexapu rexui rexgpu rexapu-sdl3 rexhid-sdl3 rexui-sdl3").split()
TARGETS = ("rexapp rexxam rexxbdm rexfilesystem rexapu rexhid rexui rexgpu-xenos-vulkan "
           "rexapu-sdl3 rexhid-sdl3 rexui-sdl3").split()

def need(ok, msg):
    if not ok: sys.exit("RECIPE ERROR: " + msg)

def run(*cmd, cwd=None, env=None):
    print("+", " ".join(map(str, cmd)), flush=True)
    subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, check=True)

def replace_once(path, pattern, new):
    text, count = re.subn(pattern, lambda m: new, path.read_text(), count=1, flags=re.S)
    need(count == 1, f"patch did not match {path.name}")
    path.write_text(text)

def checkout_host(work, cache=None):
    """Clone a clean worktree from the pinned source. A cached checkout is never edited."""
    source=HOST_URL
    if cache:
        cache.mkdir(parents=True,exist_ok=True)
        repo=cache/(HOST_REV+".git")
        if not repo.exists():
            incoming=work/"fetch-host.git"
            run("git","clone","--bare","-q",HOST_URL,incoming)
            run("git","cat-file","-e",HOST_REV+"^{commit}",cwd=incoming)
            incoming.rename(repo)
        need(repo.is_dir() and not repo.is_symlink(),"unexpected cached host path")
        print("Using pinned host cache",repo,flush=True)
        source=repo
    src = work / "upstream-host"
    run("git", "clone", "--no-checkout", "-q", source, src)
    run("git", "checkout", "-q", HOST_REV, cwd=src)
    need(subprocess.check_output(["git","rev-parse","HEAD"],cwd=src,text=True).strip()==HOST_REV,"Wrong host revision")
    return src

def host_stage(work, out, meta, profile, cache=None):
    src = checkout_host(work,cache)
    name, title = meta["id"], profile["title"]
    host = out / "host"
    for sub in ("ios-app", "ios-cpu", "templates"):
        shutil.copytree(src / sub, host / sub)
    for header in src.glob("*.h"):
        shutil.copy2(header, host)
    (host / "ios-app/AppIcon.png.b64").unlink(missing_ok=True)
    pairs = [("X-Men Origins - Wolverine", title), ("X-Men Origins: Wolverine", title),
             ("WOLVERINE", name.upper()), ("Wolverine", name.title()), ("wolverine", name)]
    for f in [*host.glob("ios-app/*"), *host.glob("ios-cpu/*"), *host.glob("*.h")]:
        text = f.read_text()
        for old, new in pairs:
            text = text.replace(old, new)
        f.write_text(text)
    replace_once(host / "ios-app/main.mm", r"g_shader_store_seeding = shader_store::SeedFromBundle\(\);",
                 "g_shader_store_seeding.clear();")
    replace_once(host / "ios-app/guest_hooks.mm", r"#include <rex/logging/log_category\.h>\n",
                 "#include <rex/logging/log_category.h>\n#undef REXLOG_INFO\n#define REXLOG_INFO(...) ((void)0)\n")
    run(sys.executable, HERE / "source/presets.py", cwd=host)

    man = ('template_dir = "templates"\n\n[project]\n'
           f'name = "{name}"\nsdk_version = "0.13.1"\ngame_root = "input"\n\n[entrypoint]\n'
           'file_path = "input/default.xex"\nout_directory_path = "generated/default"\n')
    jumps = [profile.get("setjmp"), profile.get("longjmp")]
    need(all(jumps) or not any(jumps), "give both setjmp and longjmp, or neither")
    if all(jumps):
        man += f"setjmp_address = {jumps[0]}\nlongjmp_address = {jumps[1]}\n"
    if profile.get("overrides"):
        shutil.copy2(HERE / profile["overrides"], host / "overrides.toml")
        man += 'includes = ["overrides.toml"]\n'
    (host / f"{name}_manifest.toml").write_text(man)
    if profile.get("game_fixes"):
        shutil.copy2(HERE / profile["game_fixes"], host / "game_fixes.cpp")
    else:
        (host / "game_fixes.cpp").write_text(f'#include "{name}_pch.h"\n')
    return src

def runtime_stage(deps, work, src, moltenvk):
    rex = work / "rexglue"
    shutil.copytree(deps / "rexglue-source", rex, symlinks=True)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=rex, text=True).strip()
    need(head == REX_REV, "unexpected ReXGlue revision " + head)
    run("git", "submodule", "update", "--init", "--recursive", cwd=rex)
    for patch in sorted((src / "runtime-patches").glob("*.patch")):
        run("git", "apply", patch, cwd=rex)
    # LiveContainer compatibility: system allocator and a fixed executable-path buffer.
    (rex / "cmake/rexglue_host_alloc_stub.cpp").write_text("// System allocator.\n")
    replace_once(rex / "src/base/platform/file_posix.cpp",
                 r"  u32 size = 0;\n.*?(?=  std::error_code ec;)",
                 "  u32 size = 4096;\n  std::string path(size, '\\0');\n"
                 "  if (_NSGetExecutablePath(path.data(), &size) != 0) {\n    return {};\n  }\n"
                 "  path = std::string(path.c_str());\n")
    build = rex / "out/build/ios-arm64"
    sdk = subprocess.check_output(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"], text=True).strip()
    run("cmake", "-S", rex, "-B", build, "-G", "Ninja", "-DCMAKE_SYSTEM_NAME=iOS",
        "-DCMAKE_OSX_SYSROOT=iphoneos", "-DCMAKE_OSX_ARCHITECTURES=arm64",
        "-DCMAKE_OSX_DEPLOYMENT_TARGET=18.0", "-DCMAKE_BUILD_TYPE=Release",
        "-DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY", "-DCMAKE_MACOSX_BUNDLE=OFF",
        "-DREXGLUE_BUILD_TESTS=OFF", "-DREXGLUE_ENABLE_TRACY=OFF", "-DIconv_IS_BUILT_IN=OFF",
        f"-DIconv_LIBRARY={sdk}/usr/lib/libiconv.tbd", f"-DREXGLUE_IOS_MOLTENVK_LIBRARY={moltenvk}")
    run("cmake", "--build", build, "--parallel", "8", "--target", *TARGETS)
    return rex

def driver_stage(deps, work, src, rex):
    import os
    root = work / "driver-build"
    shutil.copytree(src / "metal-driver", root / "metal-driver")
    xb = deps / "ios-release-build"
    env = dict(os.environ, XENIOS_SOURCE=str(deps / "xenios"), XENIOS_BUILD=str(xb),
               REXGLUE_SDK=str(deps / "sdk/mac-arm64"), REXGLUE_SOURCE=str(rex))
    slang = sorted((deps / "xenios/.slang").glob("*/bin"))
    if slang:
        env["PATH"] = str(slang[-1]) + os.pathsep + env["PATH"]
    # Generates any headers the public graphics base has not produced yet.
    run("cmake", "--build", xb, "--parallel", "8", "--target", "xenia-gpu", "xenia-gpu-metal", env=env)
    run("bash", root / "metal-driver/build-ios.sh", env=env)
    return root / "local/xenios-gpu/ios/librexgpu-xenos-metal.dylib"

def main():
    ap = argparse.ArgumentParser()
    for flag in ("--dependencies", "--work", "--output"):
        ap.add_argument(flag, required=True, type=Path)
    ap.add_argument("--shared",type=Path)
    ap.add_argument("--host-cache",type=Path)
    a = ap.parse_args()
    deps, work, out = a.dependencies.resolve(), a.work.resolve(), a.output.resolve()
    need(" " not in str(work) + str(deps), "the driver script cannot handle spaces in workspace paths")
    meta = json.loads((HERE / "source_recipe.json").read_text())
    profile = json.loads((HERE / "profile.json").read_text())
    found = list((deps / "moltenvk").glob("**/static/MoltenVK.xcframework/ios-arm64/libMoltenVK.a"))
    need(len(found) == 1, "MoltenVK iOS static library not found")
    out.mkdir(parents=True)
    src = host_stage(work, out, meta, profile, a.host_cache)
    if a.shared:
        print("Reusing verified Studio runtime and graphics files",flush=True)
        for sub in ("runtime","driver"):
            shutil.copytree(a.shared/sub,out/sub)
        for f in a.shared.glob("LICENSE*"):shutil.copy2(f,out/f.name)
    else:
        rex = runtime_stage(deps, work, src, found[0])
        driver = driver_stage(deps, work, src, rex)

        shutil.copytree(rex / "include", out / "runtime/include")
        shutil.copytree(rex / "thirdparty/sdl3/include", out / "runtime/thirdparty/sdl3/include")
        (out / "runtime/out/ios-arm64").mkdir(parents=True)
        for lib in LIBS:
            shutil.copy2(rex / f"out/ios-arm64/lib{lib}.dylib", out / "runtime/out/ios-arm64")
        (out / "driver").mkdir()
        shutil.copy2(driver, out / "driver")
        for i, licence in enumerate([rex / "LICENSE", *sorted((src / "third-party").glob("*"))]):
            if licence.is_file():
                shutil.copy2(licence, out / f"LICENSE-{i}-{licence.name}")
    (out / "adapter.json").write_text(json.dumps({
        "schema": 1, "layout": "rexglue-cmake-0.13.1", "id": meta["id"], "title": profile["title"],
        "input_sha256": meta["input_sha256"], "required_data": profile["required_data"],
        "runtime_origin": f"ReXGlue {REX_REV}; patches and host from {HOST_URL} {HOST_REV}; XeniOS graphics base",
        "controls": "Upstream template touch overlay; graphics presets added",
        "source_rebuild_ready": True}, indent=2))
    print("Adapter prepared:", out)

if __name__ == "__main__":
    main()
