#!/usr/bin/env python3
"""X360 Toolkit — portable local project/compatibility manager, not a universal converter."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import plistlib
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import zipfile

VERSION = "0.8.0-rc2"
HERE = Path(__file__).resolve().parent
HOME = Path.home()
DEFAULT_ROOT = HOME / "X360-Toolkit-Workspace-v02"
SDK_TAG = "v0.13.1"
REX_REV = "0834472ee354e10b90555019c89a921dc14369f0"
EXTRACT_TAG = "build-202609111233"
SDK_NAME = "rexglue-sdk-0.13.1-mac-arm64.zip"
SDK_SHA = "95f16657b5299140a8aabea1524bca9f0f6a8df6d97a002842225e958ac03578"
SDK_URL = "https://github.com/rexglue/rexglue-sdk/releases/download/v0.13.1/" + SDK_NAME
MVK_NAME = "MoltenVK-ios.tar"
MVK_SHA = "b5d947b1660e6e9fed40b9cd2387e160aaab9e80b775c0cef7e14059405178c1"
MVK_URL = "https://github.com/KhronosGroup/MoltenVK/releases/download/v1.4.2/" + MVK_NAME
XE_REV = "0761cac73829cbb7dc2b85ba4060fe01e6d4bb27"
SDK_HEADERS = "include/rex/ppc/context.h"
MVK_SUFFIX = "static/MoltenVK.xcframework/ios-arm64/libMoltenVK.a"
SOURCE_SUFFIXES = {".h", ".hh", ".hpp", ".hxx", ".c", ".cc", ".cpp", ".cxx",
                   ".m", ".mm", ".in", ".entitlements", ".cmake", ".inc", ".txt", ".plist", ".inja",
                   ".jinja", ".toml", ".json", ".S", ".s"}
LIBS = ("rexbase rexppc rexapp rexkernel rexxam rexxbdm SDL3.0 rexgpu-xenos-vulkan "
        "rexfilesystem rexhid rexapu rexui rexgpu rexapu-sdl3 rexhid-sdl3 rexui-sdl3").split()
TOOL_NAMES = ("xcrun", "xcodebuild", "git", "cmake", "ninja", "ditto")
DEVICE_PROFILES = {
    "low_memory": {"target_device_ram_gb": 6, "fps_goal": 30, "initial_render_height": 540,
                   "max_render_height": 720, "note": "Benchmark goals only; adapter must implement and report settings."},
    "balanced": {"target_device_ram_gb": 8, "fps_goal": 30, "initial_render_height": 720,
                 "max_render_height": 900, "note": "Benchmark goals only; adapter must implement and report settings."},
}

def need(ok, msg):
    if not ok:
        raise RuntimeError(str(msg))

def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def normalize(p):
    return Path(p).expanduser().resolve()

def name_ok(n):
    return isinstance(n, str) and bool(re.fullmatch(r"[a-z][a-z0-9_\-]{2,47}", n))

def rel(s):
    need(isinstance(s, str) and s and "\\" not in s and "\x00" not in s, "Invalid relative path")
    p = PurePosixPath(s)
    need(p.parts and not p.is_absolute() and ".." not in p.parts and ":" not in p.parts[0],
         "Unsafe relative path: " + s)
    return Path(*p.parts)

def child(root, name):
    p = root / rel(name)
    need(p.resolve().is_relative_to(root.resolve()), "Path escapes workspace: " + str(p))
    return p

def write_json(path, val):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, prefix=".tmp-", delete=False) as f:
        tmp = Path(f.name)
        json.dump(val, f, indent=2, ensure_ascii=False)
        f.write("\n")
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)

def read_json(p):
    return json.loads(p.read_text(encoding="utf-8"))

def is_file(path):
    need(path.is_file() and path.stat().st_size > 0, "Required file missing: " + str(path))
    return path

def run(cmd, cwd=None, log=None, capture=False):
    args = [str(x) for x in cmd]
    print("+ " + shlex.join(args), flush=True)
    if log:
        log.write("\n+ " + shlex.join(args) + "\n")
        log.flush()
    with subprocess.Popen(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, errors="replace") as p:
        output = []
        try:
            for line in p.stdout:
                if capture:
                    output.append(line)
                else:
                    print(line, end="", flush=True)
                if log:
                    log.write(line)
                    log.flush()
            code = p.wait()
        except BaseException:
            p.terminate()
            p.wait()
            raise
    need(code == 0, f"Command failed ({code}): {args[0]}" + ("\n" + "".join(output[-15:]) if capture else ""))
    return "".join(output).strip()

def capture_check(cmd):
    try:
        p = subprocess.run([str(x) for x in cmd], capture_output=True, text=True, timeout=60)
        return p.returncode == 0, (p.stdout + p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)

def paths(root):
    return {"root": root, "dependencies": root / "dependencies",
            "archives": root / "downloads", "profiles": root / "profiles",
            "reports": root / "reports", "builds": root / "builds", "adapters": root / "adapters",
            "extracted": root / "extracted", "tools": root / "tools", "recipe_work": root / "recipe-work"}

def init(root):
    need(not root.is_symlink(), "Workspace cannot be a symlink")
    for p in paths(root).values():
        p.mkdir(parents=True, exist_ok=True)
        need(p.resolve().is_relative_to(root.resolve()) and not p.is_symlink(),
             "Unsafe workspace subfolder: " + str(p))
    os.chmod(root, 0o700)
    marker = root / "workspace.json"
    if not marker.exists():
        write_json(marker, {"schema": 1, "created_with": VERSION, "target_minimum_ios": "26.0"})

def source_checks(root):
    d = paths(root)["dependencies"]
    sdks = list((d / "sdk").glob("**/bin/rexglue")) if (d / "sdk").is_dir() else []
    valid = [p for p in sdks if p.is_file() and (p.parent.parent / SDK_HEADERS).is_file()]
    mvks = list((d / "moltenvk").glob("**/" + MVK_SUFFIX)) if (d / "moltenvk").is_dir() else []
    result = {"sdk": str(valid[0].parent.parent) if len(valid) == 1 else None,
              "moltenvk": str(mvks[0]) if len(mvks) == 1 and mvks[0].is_file() else None}
    for key, folder, revision in [("rexglue_source", d / "rexglue-source", REX_REV),
                                  ("xenios_source", d / "xenios", XE_REV)]:
        state = {"path": str(folder), "present": False, "revision_verified": False}
        if (folder / ".git").exists() and shutil.which("git"):
            ok, head = capture_check(["git", "-C", folder, "rev-parse", "HEAD"])
            ok2, target = capture_check(["git", "-C", folder, "rev-parse", revision + "^{commit}"])
            state.update(present=True, revision_verified=ok and ok2 and head == target, head=head if ok else None)
        result[key] = state
    extractor = root/"tools/extract-xiso"
    result["extractor"] = str(extractor) if extractor.is_file() and os.access(extractor,os.X_OK) else None
    graphics = d/"ios-release-build"
    marker=graphics/".x360-graphics-ready"
    names="xenia-ui-metal xenia-ui xenia-base spirv2air airbc mtlb glslang-spirv fmt snappy xxhash zlib-ng".split()
    result["graphics_base"] = {"path": str(graphics),
                               "built_marker": marker.is_file() and marker.read_text().strip()==XE_REV
                               and all((graphics/"obj/iOS"/("lib"+n+".a")).is_file() for n in names)}
    return result

def environment_report(root):
    native = sys.platform == "darwin" and platform.machine() == "arm64"
    tools = {c: shutil.which(c) for c in TOOL_NAMES}
    sdk_version = None
    ios_ok = False
    if native and tools["xcrun"]:
        ok, output = capture_check(["xcrun", "--sdk", "iphoneos", "--show-sdk-version"])
        if ok:
            sdk_version = output
            m = re.match(r"^(\d+)", output)
            ios_ok = bool(m and int(m[1]) >= 26)
    dependencies = source_checks(root)
    sdk_usable = False
    sdk_version_report = None
    sdk_capabilities = {}
    if native and dependencies["sdk"]:
        ok, output = capture_check([Path(dependencies["sdk"]) / "bin/rexglue", "--version"])
        sdk_version_report = output
        sdk_usable = ok and bool(re.search(r"\b0\.13\.1\b", output))
        if sdk_usable:
            executable = Path(dependencies["sdk"]) / "bin/rexglue"
            for label, flags in (("commands", ["--help"]), ("codegen", ["codegen", "--help"])):
                success, help_text = capture_check([executable, *flags])
                sdk_capabilities[label] = {"ok": success, "output": help_text[:12000]}
    root_existing = root if root.exists() else next((p for p in root.parents if p.exists()), HOME)
    return {"toolkit": VERSION, "native_apple_silicon": native, "python": platform.python_version(),
            "xcode_iphoneos_sdk": sdk_version, "ios_26_sdk_present": ios_ok, "tools": tools,
            "dependencies": dependencies, "rexglue_sdk_usable": sdk_usable,
            "rexglue_sdk_version": sdk_version_report, "rexglue_cli_capabilities": sdk_capabilities,
            "free_disk_gb": round(shutil.disk_usage(root_existing).free / 10**9, 1),
            "ready_for_local_adapter_build": bool(native and ios_ok and all(tools.values()) and sdk_usable),
            "minimum_ios": "26.0"}

def readiness_issues(report, automatic=True):
    """Summarize the same prerequisites checked for local builds and trials."""
    issues=[]
    if not report.get('native_apple_silicon'):
        issues.append('Run on an Apple Silicon Mac in native mode.')
    if not report.get('ios_26_sdk_present'):
        issues.append('Select full Xcode with iPhoneOS SDK 26 or newer.')
    missing=[name for name in TOOL_NAMES if not report.get('tools',{}).get(name)]
    if missing:
        issues.append('Missing tools: '+', '.join(missing)+'.')
    if not report.get('rexglue_sdk_usable'):
        issues.append('ReXGlue SDK 0.13.1 is missing or could not start.')
    deps=report.get('dependencies',{})
    if not deps.get('moltenvk'):
        issues.append('Missing MoltenVK iOS library.')
    if automatic:
        for key,title in [('rexglue_source','ReXGlue'),('xenios_source','XeniOS')]:
            if not deps.get(key,{}).get('revision_verified'):
                issues.append('Check the pinned '+title+' source revision.')
        if not deps.get('graphics_base',{}).get('built_marker'):
            issues.append('Build the XeniOS graphics base with guided setup.')
    return issues

def doctor(root):
    rep = environment_report(root)
    rep["trial_issues"]=readiness_issues(rep)
    print(json.dumps(rep, indent=2))
    init(root)
    out = root / "reports/Doctor.json"
    write_json(out, rep)
    print("Report:", out)
    return rep

def download(url, dst, expected):
    need(url.startswith("https://"), "HTTPS required")
    part = dst.with_name(dst.name + ".partial")
    need(not part.is_symlink(), "Unsafe download destination")
    run(["/usr/bin/curl", "--fail", "--location", "--silent", "--show-error",
         "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "25",
         "--retry", "3", "-o", part, url])
    if expected:
        need(sha(part) == expected, "Checksum mismatch: " + dst.name + ". No extraction performed.")
    part.replace(dst)

def find_archive(root, filename, checksum, extra, offline, url_fn):
    dst = root / "downloads" / filename
    if dst.is_file():
        need(not dst.is_symlink() and sha(dst) == checksum,
             "Cached archive checksum mismatch. Move the incorrect file aside: " + str(dst))
        return dst
    roots = list(extra)
    # Only use an explicitly selected offline source or the toolkit cache; no previous project paths.
    for b in roots:
        for p in [b / filename, b / "archives" / filename, b / "downloads" / filename]:
            if p.is_file() and sha(p) == checksum:
                print("Reusing checksum-verified archive:", p)
                with tempfile.NamedTemporaryFile(dir=dst.parent, delete=False) as f:
                    tmp = Path(f.name)
                try:
                    shutil.copyfile(p, tmp)
                    need(sha(tmp) == checksum, "Archive changed during copy")
                    tmp.replace(dst)
                finally:
                    tmp.unlink(missing_ok=True)
                return dst
    need(not offline, "Offline install needs the verified archive: " + filename)
    download(url_fn(), dst, checksum)
    return dst

def unpack_verified(archive, dest, checksum, marker, fmt):
    # Only unpack an archive with the exact hash pinned by the handoff.
    need(sha(archive) == checksum, "Archive verification failed")
    if dest.exists():
        need(not dest.is_symlink() and (dest / ".x360-archive.sha256").is_file() and
             (dest / ".x360-archive.sha256").read_text().strip() == checksum,
             "Existing dependency not managed by this installer. Move it aside: " + str(dest))
        hits = list(dest.glob("**/" + marker))
        need(len(hits) == 1 and hits[0].is_file(), "Existing dependency appears incomplete: " + str(dest))
        return hits[0]
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".install-") as temp:
        stage = Path(temp) / "contents"
        stage.mkdir()
        if fmt == "zip":
            run(["ditto", "-x", "-k", archive, stage])
        else:
            run(["/usr/bin/tar", "-xf", archive, "-C", stage])
        hits = list(stage.glob("**/" + marker))
        need(len(hits) == 1 and hits[0].is_file() and hits[0].resolve().is_relative_to(stage.resolve()),
             "Unexpected dependency archive structure")
        hit = hits[0].relative_to(stage)
        (stage / ".x360-archive.sha256").write_text(checksum + "\n")
        stage.rename(dest)
        return dest / hit

def system_gate():
    need(sys.platform == "darwin" and platform.machine() == "arm64",
         "Requires a native Apple Silicon Mac, not this host or a Rosetta terminal.")
    need(sys.version_info >= (3, 11), "Python 3.11+ required.")
    for c in ("xcrun", "xcodebuild", "git", "ditto"):
        need(shutil.which(c), "Missing " + c + "; install full Xcode and its command line tools.")
    ok, v = capture_check(["xcrun", "--sdk", "iphoneos", "--show-sdk-version"])
    need(ok and re.match(r"^\d+", v) and int(v.split(".")[0]) >= 26,
         "Install/select Xcode with iPhoneOS SDK 26 or newer, then complete Xcode's initial setup.")

def fetch_source(dest, url, revision, offline, expected_sha=None):
    if dest.exists():
        need((dest / ".git").exists() and not dest.is_symlink(), "Unexpected existing source directory")
        head = run(["git", "-C", dest, "rev-parse", "HEAD"], capture=True)
        target = run(["git", "-C", dest, "rev-parse", revision + "^{commit}"], capture=True)
        need(head == target and (not expected_sha or head == expected_sha), "Checkout is not pinned revision " + revision)
        if not offline:
            run(["git", "-C", dest, "submodule", "update", "--init", "--recursive", "--jobs", "4"])
        else:
            status = run(["git", "-C", dest, "submodule", "status", "--recursive"], capture=True)
            need(all(not line.startswith(("-", "+", "U")) for line in status.splitlines()),
                 "Offline source checkout has missing/mismatched submodules")
        return
    need(not offline, "Source missing in offline mode: " + dest.name)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".clone-") as temp:
        stage = Path(temp) / "source"
        args = ["git", "clone", "--no-checkout", "--filter=blob:none"]
        if revision.startswith(("v","build-")):
            args.extend(["--branch", revision, "--depth", "1"])
        run([*args, url, stage])
        run(["git", "-C", stage, "checkout", "--detach", revision])
        head = run(["git", "-C", stage, "rev-parse", "HEAD"], capture=True)
        need(not expected_sha or head == expected_sha, "Upstream tag resolves to an unexpected commit")
        run(["git", "-C", stage, "submodule", "update", "--init", "--recursive", "--jobs", "4"])
        stage.rename(dest)

def install_extractor(root, offline):
    deps=root/"dependencies"
    src=deps/"extract-xiso-source"
    fetch_source(src,"https://github.com/XboxDev/extract-xiso.git",EXTRACT_TAG,offline)
    out=deps/"extract-xiso-build"
    run(["cmake","-S",src,"-B",out,"-G","Ninja","-DCMAKE_BUILD_TYPE=Release"])
    run(["cmake","--build",out,"--parallel","4"])
    f=is_file(out/"extract-xiso")
    dest=root/"tools/extract-xiso"
    tmp=dest.with_suffix(".partial")
    shutil.copy2(f,tmp)
    os.chmod(tmp,0o755)
    tmp.replace(dest)
    run([dest,"-v"])
    return dest

def install(root,args):
    init(root)
    state={"version":VERSION,"status":"started","stage":"system-check","fresh_workspace":str(root),"device_tested":False}
    status_path=root/"reports/SetupResult.json"
    def phase(label):
        state.update(stage=label)
        write_json(status_path,state)
        print("\n== "+label+" ==\n",flush=True)
    try:
        phase("system-check")
        install_impl(root,args,phase)
        state.update(status="public-setup-complete",stage="complete")
    except BaseException as e:
        state.update(status="stopped",error=str(e))
        raise
    finally:
        write_json(status_path,state)
        print("Setup report:",status_path,flush=True)

def install_impl(root, args, phase):
    system_gate()
    init(root)
    missing = [c for c in ("cmake", "ninja") if not shutil.which(c)]
    if missing:
        need(args.brew_tools, "Missing " + ", ".join(missing) + "; rerun setup with --brew-tools after installing Homebrew.")
        brew = shutil.which("brew") or ("/opt/homebrew/bin/brew" if Path("/opt/homebrew/bin/brew").is_file() else None)
        need(brew, "Install Homebrew from https://brew.sh/ first; this installer does not run its installer automatically.")
        need(not args.offline, "Homebrew install requires network access.")
        run([brew, "install", *missing])
        os.environ["PATH"] = str(Path(brew).parent) + os.pathsep + os.environ["PATH"]
    need(all(shutil.which(c) for c in ("cmake", "ninja")), "Required build tools still missing")
    if shutil.disk_usage(root).free < 30_000_000_000:
        print("WARNING: less than 30 GB free. Source clones/builds may need much more.")
    deps = root / "dependencies"
    extras = [normalize(x) for x in args.archives]
    phase("ReXGlue SDK")
    sdk_archive = find_archive(root, SDK_NAME, SDK_SHA, extras, args.offline, lambda: SDK_URL)
    sdk = unpack_verified(sdk_archive, deps / "sdk", SDK_SHA, "bin/rexglue", "zip")
    is_file(sdk.parent.parent / SDK_HEADERS)
    need(os.access(sdk, os.X_OK), "SDK executable permission missing")
    version = run([sdk, "--version"], capture=True)
    need(re.search(r"\b0\.13\.1\b", version), "Unexpected ReXGlue version")
    phase("MoltenVK iOS")
    mvk_archive = find_archive(root, MVK_NAME, MVK_SHA, extras, args.offline, lambda: MVK_URL)
    is_file(unpack_verified(mvk_archive, deps / "moltenvk", MVK_SHA, MVK_SUFFIX, "tar"))
    if args.sources or getattr(args,"graphics",False):
        phase("Pinned public source checkouts")
        fetch_source(deps / "rexglue-source", "https://github.com/rexglue/rexglue-sdk.git", SDK_TAG, args.offline, REX_REV)
        fetch_source(deps / "xenios", "https://github.com/xenios-jp/XeniOS.git", XE_REV, args.offline)
        print("Base source checkouts available. They are NOT title-patched.")
    if getattr(args,"extractor",False):
        phase("Local ISO extraction utility")
        install_extractor(root,args.offline)
    if getattr(args,"graphics",False):
        need(not args.offline,"Public graphics build may fetch pinned shader tools and public compatibility metadata; use online setup.")
        phase("Public XeniOS graphics libraries")
        import basegraphics
        basegraphics.install_graphics(root)
    print("Requested public dependency setup finished. Title-specific runtime and host integration are not included.")
    return doctor(root)

def safe_extracted(path):
    p = normalize(path)
    if p.is_file() and p.name.lower() == "default.xex":
        p = p.parent
    need(p.is_dir(), "Select an extracted folder, default.xex, or a local ISO.")
    matches = [x for x in p.iterdir() if x.name.lower() == "default.xex" and x.is_file()]
    need(len(matches) == 1, "Expected one default.xex directly inside the folder.")
    need(not matches[0].is_symlink(), "Executable must not be a symlink.")
    return p, matches[0]

MULTIPLE = "Choose one executable for a trial. Running multiple executables requires a dedicated integration."

def scan(path):
    folder, exe = safe_extracted(path)
    found = []
    total = 0
    count = 0
    errors = []
    def on_error(error):
        errors.append(str(error))
    for current, dirs, files in os.walk(folder, followlinks=False, onerror=on_error):
        dirs[:] = sorted(d for d in dirs if d != "$SystemUpdate" and not (Path(current)/d).is_symlink())
        for f in files:
            p = Path(current) / f
            if p.is_symlink():
                continue
            try:
                s = p.stat()
                if not stat.S_ISREG(s.st_mode):
                    continue
                total += s.st_size
                count += 1
                if f.lower().endswith(".xex"):
                    found.append(str(p.relative_to(folder)))
            except OSError as e:
                errors.append(str(e))
    need(not errors, "Cannot fully read selected game folder: " + "; ".join(errors[:3]))
    with exe.open("rb") as f:
        magic = f.read(4)
    need(magic == b"XEX2", "Expected Xbox 360 XEX2 header (not a supported executable).")
    extras = sorted(x for x in found if x != exe.name)
    entries = []
    for name in [exe.name, *extras]:
        target = folder/name
        valid = name.isprintable() and "\\" not in name and ":" not in name
        with target.open("rb") as stream:
            valid = valid and stream.read(4)==b"XEX2"
        entries.append(dict(path=name, size=target.stat().st_size, sha256=sha(target) if valid else None))
    need(entries[0]["sha256"],"Invalid primary executable name.")
    roots = sorted(p.name for p in folder.iterdir()
                   if p.name != "$SystemUpdate" and not p.name.startswith(".") and not p.is_symlink())
    return {"input_folder": str(folder), "executable": exe.name, "sha256": entries[0]["sha256"], "entries": entries,
            "executable_bytes": exe.stat().st_size, "executable_magic": "XEX2",
            "other_executables": extras,
            "top_level_data": roots, "file_count": count, "data_bytes_excluding_system_update": total,
            "system_update_excluded": (folder / "$SystemUpdate").exists()}

def profile_files(root):
    return sorted((root / "profiles").glob("*.json"))

def match_profile(root, fingerprint):
    matches = []
    for f in profile_files(root):
        obj = read_json(f)
        if obj.get("input_sha256") == fingerprint:
            matches.append((f, obj))
    need(len(matches) <= 1, "Multiple profiles match the same executable. Review profiles.")
    return matches[0] if matches else None

def make_draft(root, info):
    fp = info["sha256"]
    name = "draft_" + fp[:12]
    f = root / "profiles" / (name + ".json")
    if not f.exists():
        write_json(f, {"schema": 1, "id": name, "title": Path(info["input_folder"]).name,
                       "input_sha256": fp, "status": "needs_authorized_adapter",
                       "observed_data_roots": info["top_level_data"], "required_data": None,
                       "minimum_ios": "26.0", "device_presets": DEVICE_PROFILES,
                       "notes": "Input fingerprint only; no compiler hooks, host, or runtime guessed."})
    return f

def choose_entry(info, entry, expected):
    need(info['other_executables'], "Executable list changed. Choose the game folder again.")
    item = next((x for x in info['entries'] if x['path']==entry), None)
    need(item and item['sha256'], "Choose an available XEX2 executable from this folder.")
    need(item['sha256']==expected, "Selected executable changed. Choose the game folder again.")
    target = child(Path(info['input_folder']),entry)
    need(target.is_file() and not target.is_symlink(),"Selected executable unavailable.")
    return dict(info, executable=entry, executable_bytes=item['size'],sha256=expected,
                selected_entry=entry, other_executables=[x["path"] for x in info["entries"] if x['path']!=entry])

def inspect_input(root, selected, extractor=None, entry=None, expected=None):
    init(root)
    path = normalize(selected)
    original_path=path
    if path.is_file() and path.suffix.lower() == ".iso":
        extractor = extractor or (root/"tools/extract-xiso" if (root/"tools/extract-xiso").is_file() else None)
        from extractions import import_iso
        path=import_iso(root,path,extractor)
    info = scan(path)
    from extractions import info_for
    receipt=info_for(root,path)
    if receipt:
        info.update(display_title=receipt["display_title"],iso_sha256=receipt["iso_sha256"])
    if entry is not None:
        info = choose_entry(info,entry,expected)
        print("Selected only:",entry,"(staged as input/default.xex). Other executables will not be compiled.",flush=True)
    matching = match_profile(root, info["sha256"])
    draft = make_draft(root, info) if not matching and (entry or not info["other_executables"]) else None
    if draft and info.get("display_title"):
        draft_data=read_json(draft)
        draft_data["title"]=info["display_title"]
        write_json(draft,draft_data)
    matching = match_profile(root, info["sha256"])
    profile = matching[1] if matching else None
    env = environment_report(root)
    reasons = []
    if info["other_executables"] and not entry:
        reasons.append(MULTIPLE)
    if not profile or profile.get("status") != "adapter_registered":
        reasons.append("No authorized, matching host/runtime adapter registered.")
    if not env["ready_for_local_adapter_build"]:
        reasons.append("Core build prerequisites are not ready; use setup/doctor.")
    if profile and profile.get("status") == "adapter_registered":
        try:
            candidate = validate_adapter(child(root/"adapters", profile["adapter"]))
            need(candidate["input_sha256"] == info["sha256"], "Adapter fingerprint differs")
        except (RuntimeError, OSError, KeyError, ValueError) as error:
            reasons.append("Adapter incomplete: " + str(error))
        missing = [x for x in profile["required_data"] if not (Path(info["input_folder"]) / rel(x)).exists()]
        if missing:
            reasons.append("Missing required game-data roots: " + ", ".join(missing))
    report = {"toolkit": VERSION, "input": info, "profile": profile,
              "status": "adapter_build_candidate" if not reasons else "needs_setup_or_compatibility",
              "blockers": reasons, "environment": env, "build_attempted": False,
              "device_tested": False, "six_gb_optimized": False}
    out = root / "reports" / (info["sha256"][:12] + ("-"+info["iso_sha256"][:16] if info.get("iso_sha256") else "") + ("-Selection.json" if entry else "-Import.json"))
    write_json(out, report)
    if not os.environ.get('X360_STUDIO_BRIDGE'):
        print(json.dumps(report, indent=2))
    else:
        print("Inspected",info["file_count"],"files and",len(info["entries"]),"executable candidates.")
        if info["other_executables"] and not entry:
            print("Choose one launch executable. Only that entry will be compiled.")
        elif not profile or profile.get("status")!="adapter_registered":
            print("No registered adapter. Using the experimental single-entry workflow.")
    print("Import report:", out)
    if draft:
        print("Draft profile created:", draft)
    return report

def copy_tree_sources(source, dest):
    need(source.is_dir() and not source.is_symlink(), "Expected source folder: " + str(source))
    dest.mkdir(parents=True, exist_ok=True)
    for current, dirs, files in os.walk(source, followlinks=False):
        p = Path(current)
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in
                   {"local", "build", "out", "input", "generated", "shader-store", "AppIcon.xcassets"}]
        need(all(not (p/d).is_symlink() for d in dirs), "Unexpected linked directory in source tree.")
        for f in files:
            a = p / f
            if a.suffix not in SOURCE_SUFFIXES and a.name != "CMakeLists.txt":
                continue
            need(not a.is_symlink(), "Unexpected linked source: " + str(a))
            b = dest / a.relative_to(source)
            b.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(a, b)

def copy_header_tree(source, dest):
    # Local authorized runtime headers are needed for the original host's include paths.
    need(source.is_dir(), "Missing header tree: " + str(source))
    for current, dirs, files in os.walk(source, followlinks=False):
        p = Path(current)
        need(all(not (p/d).is_symlink() for d in dirs), "Unexpected symlinked runtime header directory")
        for f in files:
            a = p/f
            if a.suffix.lower() not in {".h", ".hpp", ".hh", ".hxx", ".inc", ".inl", ".ipp", ".def", ".c", ".cxx"}:
                continue
            need(not a.is_symlink(), "Unexpected symlinked runtime header")
            b = dest / a.relative_to(source)
            b.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(a, b)

def adapter_manifest_check(manifest, name):
    import tomllib
    obj = tomllib.loads(manifest.read_text())
    need(obj["project"]["name"] == name and obj["project"]["sdk_version"] == "0.13.1",
         "Adapter manifest must match this name and SDK version.")
    e = obj["entrypoint"]
    need(obj["project"]["game_root"] == "input" and obj["template_dir"] == "templates" and
         e["file_path"] == "input/default.xex" and e["out_directory_path"] == "generated/default",
         "This generic build runner supports only the recorded single-XEX host layout.")
    includes = obj.get("includes", []) + e.get("includes", [])
    for f in includes:
        rel(f)
    return includes

def validate_adapter(folder):
    descriptor = read_json(is_file(folder / "adapter.json"))
    name = descriptor["id"]
    need(isinstance(name,str) and re.fullmatch(r"[a-z][a-z0-9]{2,30}",name), "Bad adapter/CMake target ID")
    need(descriptor["schema"] == 1 and descriptor["layout"] == "rexglue-cmake-0.13.1",
         "Unsupported adapter schema/layout.")
    need(re.fullmatch(r"[a-f0-9]{64}", descriptor["input_sha256"]), "Bad executable fingerprint")
    need(isinstance(descriptor["required_data"], list) and descriptor["required_data"], "Required data list missing")
    for p in descriptor["required_data"]:
        rel(p)
    manifest = child(folder, "host/" + name + "_manifest.toml")
    is_file(manifest)
    for f in adapter_manifest_check(manifest, name):
        is_file(child(folder, "host/" + f))
    for f in ("host/ios-app/CMakeLists.txt", "host/ios-cpu/CMakeLists.txt", "host/game_fixes.cpp",
              "host/renderer_options.h", "host/templates/codegen/register_cpp.inja",
              "runtime/include/rex/ppc/context.h", "runtime/thirdparty/sdl3/include/SDL3/SDL_main.h",
              "driver/librexgpu-xenos-metal.dylib"):
        is_file(child(folder, f))
    for n in LIBS:
        is_file(child(folder, "runtime/out/ios-arm64/lib" + n + ".dylib"))
    return descriptor

def register(root, folder, trust):
    need(trust, "Review the local adapter, then explicitly pass --trust-local-adapter. Adapters contain executable build instructions.")
    init(root)
    folder = normalize(folder)
    obj = validate_adapter(folder)
    name = obj["id"]
    existing = match_profile(root, obj["input_sha256"])
    if existing and existing[1].get("status") == "adapter_registered":
        need(existing[1]["id"] == name, "A different adapter already handles this fingerprint.")
    out = root / "profiles" / (name + ".json")
    if out.exists():
        prior = read_json(out)
        need(prior.get("input_sha256") == obj["input_sha256"], "Profile ID belongs to another executable.")
    dest = root / "adapters" / name
    need(not dest.exists() or dest.resolve() == folder, "Adapter ID already registered; use another workspace or back it up manually.")
    if dest.resolve() != folder:
        with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".adapter-") as temp:
            stage = Path(temp) / "adapter"
            # Private adapter copies are strictly local. Refuse arbitrary binaries, game input, caches, and links.
            stage.mkdir()
            shutil.copy2(folder / "adapter.json", stage / "adapter.json")
            copy_tree_sources(folder / "host", stage / "host")
            copy_header_tree(folder / "runtime/include", stage / "runtime/include")
            copy_header_tree(folder / "runtime/thirdparty/sdl3/include", stage / "runtime/thirdparty/sdl3/include")
            (stage / "runtime/out/ios-arm64").mkdir(parents=True)
            for name_lib in LIBS:
                lib = "lib" + name_lib + ".dylib"
                f = child(folder, "runtime/out/ios-arm64/" + lib)
                shutil.copy2(f, stage / "runtime/out/ios-arm64" / lib)
            (stage / "driver").mkdir()
            shutil.copy2(child(folder, "driver/librexgpu-xenos-metal.dylib"), stage / "driver/librexgpu-xenos-metal.dylib")
            for license_file in folder.glob("LICENSE*"):
                if license_file.is_file() and not license_file.is_symlink():
                    shutil.copy2(license_file, stage / license_file.name)
            validate_adapter(stage)
            stage.rename(dest)
    profile = dict(obj, status="adapter_registered", adapter=name, minimum_ios="26.0",
                   device_tested=False, six_gb_optimized=False,
                   device_presets=DEVICE_PROFILES)
    write_json(out, profile)
    if existing and existing[0] != out and existing[1].get("status") == "needs_authorized_adapter":
        backup = root / "reports" / (existing[0].stem + "-replaced-draft.json")
        if not backup.exists():
            shutil.copy2(existing[0], backup)
        existing[0].unlink()
    print("Registered private local adapter:", dest)
    print("Registration is not a build or device test.")

def install_source_adapter(root, source, trust):
    need(trust,"Source adapter preparation executes reviewed local build code; explicit trust is required.")
    init(root)
    source=normalize(source)
    meta=read_json(is_file(source/"source_recipe.json"))
    need(meta.get("schema")==1 and meta.get("entry")=="prepare.py" and name_ok(meta.get("id")),
         "Unsupported source recipe schema.")
    need(re.fullmatch(r"[a-f0-9]{64}",meta.get("input_sha256","")),"Invalid recipe fingerprint")
    program=is_file(child(source,"prepare.py"))
    env=environment_report(root)
    need(env["ready_for_local_adapter_build"] and env["dependencies"]["moltenvk"],
         "Run fresh dependency setup first.")
    for key in ("rexglue_source","xenios_source"):
        need(env["dependencies"][key]["revision_verified"],"Pinned public source missing: "+key)
    if meta.get("requires_public_graphics",False):
        need(env["dependencies"]["graphics_base"]["built_marker"],
             "This source recipe requires the public graphics libraries; run setup with --graphics.")
    work=Path(tempfile.mkdtemp(prefix=meta["id"]+"-",dir=root/"recipe-work"))
    result={"id":meta["id"],"status":"preparing","device_tested":False}
    rp=work/"Result.json"
    def progress():
        write_json(rp,result)
    progress()
    try:
        out=work/"adapter"
        with (work/"Prepare.log").open("w") as log:
            run([sys.executable,program,"--dependencies",root/"dependencies","--work",work,"--output",out],
                cwd=work,log=log)
        desc=validate_adapter(out)
        need(desc["id"]==meta["id"] and desc["input_sha256"]==meta["input_sha256"],
             "Source recipe output doesn't match its declared adapter identity.")
        register(root,out,True)
        result.update(status="registered")
    except BaseException as e:
        result.update(status="failed",error=str(e))
        raise
    finally:
        progress()
        print("Source recipe report:",rp)

def verify_ios_binary(binary, cwd, log):
    run(["xcrun", "lipo", "-verify_arch", "arm64", binary], cwd=cwd, log=log)
    info = run(["xcrun", "vtool", "-show-build", binary], cwd=cwd, log=log, capture=True)
    need(re.search(r"(?m)^\s*platform\s+IOS\s*$",info), "Not an iOS device Mach-O: "+str(binary))
    versions=re.findall(r"(?m)^\s*minos\s+(\d+(?:\.\d+){0,2})\s*$",info)
    need(versions and all(tuple(map(int,(v+".0.0").split(".")[:3])) <= (26,0,0) for v in versions),
         "Binary requires an OS newer than 26.0 or lacks deployment metadata: "+str(binary))
    links=run(["xcrun","otool","-L",binary],cwd=cwd,log=log,capture=True)
    for line in links.splitlines()[1:]:
        dep=line.strip().split(" (compatibility version",1)[0]
        if dep.startswith("/") and not dep.startswith(("/usr/lib/","/System/Library/")):
            raise RuntimeError("Nonportable absolute library link in "+str(binary)+": "+dep)

def package_title(value,folder):
    raw=(value or '').strip() or Path(folder).name
    title=re.sub(r'[\\/:*?"<>|\x00-\x1f\x7f]', '-',raw).strip(' .')[:80]
    while len(title.encode())>220:title=title[:-1]
    return title.strip(' .') or "Game"

def apply_identity(app,title,icon,work,log):
    info=is_file(app/"Info.plist")
    meta=plistlib.loads(info.read_bytes())
    meta.update(CFBundleName=title,CFBundleDisplayName=title)
    if icon:
        src=is_file(Path(icon))
        if src.suffix.lower()!='.png': raise ValueError('Select a PNG icon.')
        icons={}
        for base,scale,pixels in [('Studio60','2x',120),('Studio60','3x',180),('Studio76','1x',76),('Studio76','2x',152),('Studio83','2x',167)]:
            filename=base+('@'+scale if scale!='1x' else '')+'.png'
            dest=app/filename
            need(not dest.exists() and not dest.is_symlink(),'Icon filename already used.')
            run(['/usr/bin/sips','-z',str(pixels),str(pixels),src,'--out',dest],cwd=work,log=log)
            data=is_file(dest).read_bytes()
            need(data[:8]==b'\x89PNG\r\n\x1a\n' and data[16:24]==pixels.to_bytes(4,'big')*2,'Invalid resized icon')
            icons[filename]=pixels
        for key,bases in [('CFBundleIcons',['Studio60']),('CFBundleIcons~ipad',['Studio76','Studio83'])]:
            group=meta.get(key,{})
            group['CFBundlePrimaryIcon']={'CFBundleIconFiles':bases}
            meta[key]=group
        for key in ('CFBundleIconName','CFBundleIconFile','CFBundleIconFiles','CFBundleIconFiles~ipad'):
            meta.pop(key,None)
    info.write_bytes(plistlib.dumps(meta))
    return list(icons) if icon else []

def compile_adapter(root, report, args):
    need(args.trust_local_adapter, "Build executes authorized local adapter CMake code; use --trust-local-adapter.")
    trial = getattr(args, "experimental",False)
    mode=getattr(args,'diagnostic','standard')
    need(mode in ('standard','probe','single') and (trial or mode=='standard'), 'Diagnostics require an automatic trial.')
    import repair
    requested=repair.addresses(getattr(args,"repair",""))
    if requested:
        need(trial and getattr(args,"repair_sha",None)==report["input"]["sha256"], "Repair requires an automatic trial and the exact selected executable fingerprint.")
    if trial:
        from automatic import prepare
        print("== template ==",flush=True)
        folder=prepare(root,report,args.trust_local_adapter)
    else:
        need(report["status"] == "adapter_build_candidate", "No supported build can be attempted. See import report blockers.")
        folder = child(root/"adapters", report["profile"]["adapter"])
    pr = validate_adapter(folder)
    need(pr["input_sha256"] == report["input"]["sha256"], "Adapter executable fingerprint mismatch")
    name = pr["id"]
    up = name.upper()
    # Current runner's CMake contract uses a plain lowercase alphanumeric target.
    need(re.fullmatch("[a-z][a-z0-9]{2,30}", name), "Use a CMake target/profile with lowercase alphanumerics for this runner.")
    opt = getattr(args, "opt", "O1")
    need(opt in ("O1","O2"), "Choose O1 or O2.")
    jobs = args.jobs
    need(1 <= jobs <= 8, "Use 1–8 Mac compile jobs.")
    sdk = Path(report["environment"]["dependencies"]["sdk"])
    runtime = folder/"runtime"
    driver = folder/"driver/librexgpu-xenos-metal.dylib"
    work = Path(tempfile.mkdtemp(prefix=name+"-", dir=root/"builds"))
    print("Studio build folder:",work,flush=True)
    result = {"experimental":trial,"opt":opt, "jobs":jobs, "title":pr.get("title",name), "status":"staging", "build_folder":str(work), "minimum_ios":"26.0",
              "fingerprint":pr["input_sha256"], "runtime":"imported existing binary libraries",
              "device_tested":False, "six_gb_optimized":False, "signing":"not attempted"}
    result.update(studio_version=VERSION, mode=mode, data_files_at_import=report["input"]["file_count"],
                  graphics_binary_sha256=sha(driver), runtime_sha256=sha(runtime/"out/ios-arm64/librexkernel.dylib"))
    result.update(entry=report["input"]["executable"], uncompiled_entries=report["input"]["other_executables"])
    if result["entry"]!="default.xex":
        result["device_data_note"]="Use a separate data copy with "+result["entry"]+" as Documents/game/default.xex. Keep the original folder intact."
    rp = work/"Result.json"
    def stage(label):
        result["status"] = label
        write_json(rp,result)
        print("\n== "+label+" ==\n", flush=True)
    try:
        stage("staging")
        copy_tree_sources(folder/"host", work/"host")
        host = work/"host"
        if trial:
            import diagnostics
            result["host_changes"]=diagnostics.stage(host,mode)
            result["runtime_origin"]=pr.get("runtime_origin")
            result["renderer_selector"]="in-app persisted preference; Documents/StudioMetal or StudioVulkan recovery"
            if mode!='standard':
                print("Hashing local data for the optional iPad check. Keep the source unchanged.",flush=True)
                table=diagnostics.manifest(Path(report["input"]["input_folder"]),result["entry"],pr["input_sha256"])
                write_json(work/"StudioData.json",table)
                result["data_manifest_sha256"]=sha(work/"StudioData.json")
                result["expected_files"]=len(table)
                print("Diagnostic build. On device, create Documents/StudioCheck for a transfer check.",flush=True)
        if getattr(args,"layout_slots",False):
            from layouts import install_slots
            design = root/"layouts-touch1"/(pr["input_sha256"]+".json")
            result['touch_layouts']=install_slots(host,design)
            print("Touch layouts:",result['touch_layouts'],flush=True)
        (host/"input").mkdir()
        source = child(Path(report["input"]["input_folder"]),report["input"]["executable"])
        need(source.is_file() and not source.is_symlink(),"Input changed during staging.")
        shutil.copy2(source, host/"input/default.xex")
        need(sha(host/"input/default.xex") == pr["input_sha256"], "Input changed during staging.")
        (work/"empty-assets").mkdir()
        (work/"empty-shaders").mkdir()
        bundle = "org.local.x360test."+name+(".o2" if opt=="O2" else "")
        if mode!='standard':bundle+='.'+mode
        if requested:bundle+='.repair'+hashlib.sha256(' '.join(requested).encode()).hexdigest()[:8]
        bundle+='.touch080rc2'
        result["bundle_id_requested"]=bundle
        build = work/"build"
        with (work/"Build.log").open("w") as log:
            stage("verify-adapter-binaries")
            for lib in LIBS:
                verify_ios_binary(runtime/"out/ios-arm64"/("lib"+lib+".dylib"),work,log)
            verify_ios_binary(driver,work,log)
            stage("codegen")
            run([sdk/"bin/rexglue", "codegen", name+"_manifest.toml"], cwd=host, log=log)
            generated = host/"generated/default"
            is_file(generated/"sources.cmake")
            if trial:
                from automatic import second_pass
                if mode=='single':
                    result["startup_detection"]="diagnostic, automatic pair disabled"
                else:
                    result["startup_detection"]=second_pass(host,name,sdk,log)
                if requested:
                    result["repair"]=repair.apply(host,name,sdk,log,requested)
                result["manifest_sha256"]=sha(host/(name+"_manifest.toml"))
            stage("configure")
            run(["cmake","-S",host/"ios-app","-B",build,"-G","Ninja",
                 "-DCMAKE_BUILD_TYPE=Release","-DCMAKE_SYSTEM_NAME=iOS","-DCMAKE_OSX_SYSROOT=iphoneos",
                 "-DCMAKE_OSX_ARCHITECTURES=arm64","-DCMAKE_OSX_DEPLOYMENT_TARGET=26.0",
                 "-DREXGLUE_SDK="+str(sdk),"-DREXGLUE_IOS_SOURCE="+str(runtime),
                 "-DREXGLUE_RECOMP_OPTIMIZATION="+opt,"-DREXGLUE_RECOMP_DEBUG_INFO=",
                 f"-D{up}_GENERATED_DIR={generated}",f"-D{up}_METAL_DRIVER={driver}",
                 f"-D{up}_APP_ICON_ASSETS={work/'empty-assets'}",
                 f"-D{up}_SHADER_STORE={work/'empty-shaders'}",
                 f"-D{up}_BUNDLE_IDENTIFIER={bundle}"], cwd=work, log=log)
            from flags import read_flags
            result["config"] = read_flags(build)
            actual = result["config"].get("compiler_flags",{})
            print("Generated CPU optimization flags:", actual or "unconfirmed", flush=True)
            if opt == "O2":
                need(set(actual)=={"O2"}, "Could not confirm O2 across generated CPU compile rules. Check Result.json and build/build.ninja. No test IPA packaged.")
            stage("compile")
            run(["cmake","--build",build,"--target",name,"--parallel",str(jobs)],cwd=work,log=log)
            app = build/(name+".app")
            meta = plistlib.loads(is_file(app/"Info.plist").read_bytes())
            need(meta["CFBundleIdentifier"] == bundle, "Separate test bundle ID did not take effect.")
            binary = is_file(app/meta["CFBundleExecutable"])
            verify_ios_binary(binary,work,log)
            for lib in LIBS+["rexgpu-xenos-metal","rexapu-remoteio"]:
                f = is_file(app/"Frameworks"/("lib"+lib+".dylib"))
                verify_ios_binary(f,work,log)
            stage("package")
            payload = work/"Pack/Payload"
            payload.mkdir(parents=True)
            run(["ditto",app,payload/app.name],cwd=work,log=log)
            if mode!='standard':
                shutil.copyfile(work/"StudioData.json",payload/app.name/"StudioData.json")
            custom=getattr(args,'app_name',None) or report["input"].get("display_title")
            icon=getattr(args,'app_icon',None)
            files=[]
            if custom is not None or icon:
                title=package_title(custom,report['input']['input_folder'])
                files=apply_identity(payload/app.name,title,icon,work,log)
                result.update(title=title,custom_icon=bool(icon))
                ipa=work/(title+".ipa")
            else:
                ipa = work/(name+("-O2-TEST.ipa" if opt=="O2" else "-TEST.ipa"))
            run(["ditto","-c","-k","--keepParent",payload,ipa],cwd=work,log=log)
            with zipfile.ZipFile(ipa) as z:
                need(z.testzip() is None and "Payload/"+app.name+"/"+meta["CFBundleExecutable"] in z.namelist(),
                     "IPA failed integrity checks.")
                if mode!='standard':
                    path='Payload/'+app.name+'/StudioData.json'
                    need(hashlib.sha256(z.read(path)).hexdigest()==result['data_manifest_sha256'],
                         'Missing or changed diagnostic data manifest.')
                if custom is not None or icon:
                    prefix='Payload/'+app.name+'/'
                    check=plistlib.loads(z.read(prefix+'Info.plist'))
                    need(check.get('CFBundleDisplayName')==title and check['CFBundleIdentifier']==bundle and all(prefix+x in z.namelist() for x in files),'IPA branding verification failed.')
            result.update(ipa=str(ipa),ipa_sha256=sha(ipa),bundle_identifier=bundle,target="ios",data_folder=report["input"]["input_folder"])
            stage("archive-verified")
            if requested:
                try:repair.remember(root,pr["input_sha256"],requested)
                except (OSError,RuntimeError) as exc:print("Repair profile not saved:",exc,flush=True)
        print("Test IPA:", ipa)
        print("Use your own signing workflow and authorized separate game data. Not device tested.")
    except BaseException as e:
        result.update(failed_stage=result["status"],error=str(e))
        stage("failed")
        print("Build report:",rp)
        raise

def install_launcher(root):
    system_gate()
    init(root)
    installed = root/"program"/VERSION
    installed.mkdir(parents=True,exist_ok=True)
    target = installed/"toolkit.py"
    for filename in ("toolkit.py","basegraphics.py","flags.py","automatic.py","diagnostics.py","StudioProbe.h","StudioRendererChoice.h","repair.py"):
        dst=installed/filename
        if not dst.exists():
            shutil.copy2(HERE/filename,dst)
        else:
            need(sha(dst)==sha(HERE/filename),"Existing installed program version differs.")
    dest = root/"X360 Toolkit.app"
    need(not dest.exists(), "Launcher already exists. Move it aside to recreate.")
    launch = shlex.join([sys.executable,str(target),"--root",str(root),"menu"])
    drop = shlex.join([sys.executable,str(target),"--root",str(root),"inspect"])+" "
    # For security, a Finder drop performs import/inspection only. Building requires explicit adapter trust.
    script = """on run
 tell application "Terminal"
  activate
  do script """+json.dumps(launch,ensure_ascii=False)+"""
 end tell
end run
on open filesToImport
 if (count of filesToImport) is not 1 then
  display alert "Drop one extracted game folder at a time."
  return
 end if
 set selectedPath to POSIX path of (item 1 of filesToImport)
 tell application "Terminal"
  activate
  do script """+json.dumps(drop,ensure_ascii=False)+""" & quoted form of selectedPath
 end tell
end open
"""
    subprocess.run(["osacompile","-o",str(dest),"-"],input=script,text=True,check=True)
    print("Finder launcher:",dest)
    return dest

def menu(root):
    init(root)
    print("\nX360 Toolkit "+VERSION+"\nWorkspace: "+str(root))
    print("1. Install public dependencies from official sources")
    print("2. Inspect/import a local game folder or ISO")
    print("3. Check toolkit and dependencies")
    print("4. Create Finder drag-and-drop launcher")
    print("5. List registered profiles")
    print("6. Build a matching registered local adapter")
    print("7. Import an existing authorized adapter folder")
    print("8. Install a reviewed source adapter (build its runtime/driver locally)")
    print("9. Exit")
    while True:
        try:
            action = input("\nChoose 1–9: ").strip()
            if action == "9" or not action: return
            if action == "1":
                if input("Allow downloads and install missing CMake/Ninja via existing Homebrew? [y/N] ").strip().lower()=="y":
                    graphics=input("Also compile the public XeniOS graphics base (can take a long time)? [y/N] ").strip().lower()=="y"
                    install(root,argparse.Namespace(archives=[],offline=False,brew_tools=True,sources=True,extractor=True,graphics=graphics))
            elif action in ("2","6","7"):
                value = input("Folder path (paste or drag into Terminal): ").strip()
                if not value: continue
                # Dragging into Terminal can insert shell quotes/escapes. Never execute them.
                if Path(value).expanduser().exists():
                    picked = value
                else:
                    parts = shlex.split(value)
                    need(len(parts)==1,"Please enter one folder path.")
                    picked = parts[0]
                if action == "7":
                    need(input("Import only if you are authorized to use this local adapter. Continue? [y/N] ").strip().lower()=="y","Cancelled.")
                    register(root,picked,True)
                else:
                    report = inspect_input(root,picked)
                    if action=="6" and report["status"]=="adapter_build_candidate":
                        if input("Build using the trusted local adapter? [y/N] ").strip().lower()=="y":
                            compile_adapter(root,report,argparse.Namespace(trust_local_adapter=True,jobs=4))
            elif action=="3": doctor(root)
            elif action=="4": install_launcher(root)
            elif action=="5":
                for f in profile_files(root):
                    obj=read_json(f)
                    print(obj["id"],obj["status"],obj["title"])
            elif action=="8":
                value=input("Authorized source adapter recipe folder: ").strip()
                parts=shlex.split(value) if not Path(value).expanduser().exists() else [value]
                need(len(parts)==1,"Choose one folder.")
                need(input("Reviewed this recipe and authorize running its local build code? [y/N] ").lower().strip()=="y","Cancelled.")
                install_source_adapter(root,parts[0],True)
            else: print("Choose a number from 1 to 9.")
        except (ValueError,RuntimeError,OSError,KeyError,zipfile.BadZipFile,subprocess.CalledProcessError) as e:
            print("Stopped:",e)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",default=str(DEFAULT_ROOT))
    sub = parser.add_subparsers(dest="command",required=True)
    for c in ("doctor","menu","make-app","list"): sub.add_parser(c)
    s=sub.add_parser("setup")
    s.add_argument("--archives",action="append",default=[],help="Directory containing the exact verified archives")
    s.add_argument("--offline",action="store_true")
    s.add_argument("--brew-tools",action="store_true")
    s.add_argument("--sources",action="store_true",help="Also obtain pinned base source checkouts; no title-specific patches applied")
    s.add_argument("--extractor",action="store_true",help="Build the pinned open-source local ISO extraction utility")
    s.add_argument("--graphics",action="store_true",help="Build the pinned public XeniOS graphics base (experimental)")
    for c in ("inspect","build"):
        s=sub.add_parser(c)
        s.add_argument("input")
        s.add_argument("--extractor",help="Authorized existing local ISO extraction tool")
        if c=="build":
            s.add_argument("--entry")
            s.add_argument("--entry-sha")
            s.add_argument("--app-name")
            s.add_argument("--target",choices=["ios","mac"],default="ios")
            s.add_argument("--app-icon")
            s.add_argument("--layout-slots",action="store_true")
            s.add_argument("--diagnostic",choices=["standard","probe","single"],default="standard")
            s.add_argument("--repair",default="")
            s.add_argument("--repair-sha",default="")
            s.add_argument("--experimental",action="store_true")
            s.add_argument("--opt",choices=["O1","O2"],default="O1")
            s.add_argument("--jobs",type=int,default=4)
            s.add_argument("--trust-local-adapter",action="store_true")
    s=sub.add_parser("register")
    s.add_argument("adapter")
    s.add_argument("--trust-local-adapter",action="store_true")
    s=sub.add_parser("source-adapter")
    s.add_argument("source")
    s.add_argument("--trust-local-adapter",action="store_true")
    args=parser.parse_args()
    root=normalize(args.root)
    # Prefer native Homebrew binaries when shell PATH from Finder is minimal.
    os.environ["PATH"]="/opt/homebrew/bin:/usr/local/bin:"+os.environ.get("PATH","")
    selected=root/"developer-dir.txt"
    if selected.is_file():
        dev=Path(selected.read_text().strip())
        if (dev/"usr/bin/xcodebuild").is_file():
            os.environ["DEVELOPER_DIR"]=str(dev)
    if args.command=="setup": install(root,args)
    elif args.command=="doctor": doctor(root)
    elif args.command=="menu": menu(root)
    elif args.command=="make-app": install_launcher(root)
    elif args.command=="register": register(root,args.adapter,args.trust_local_adapter)
    elif args.command=="source-adapter": install_source_adapter(root,args.source,args.trust_local_adapter)
    elif args.command=="list":
        for f in profile_files(root):
            obj=read_json(f)
            print(obj["id"],obj["status"],obj["title"])
    else:
        entry=getattr(args,"entry",None)
        expected=getattr(args,"entry_sha",None)
        need(bool(entry)==bool(expected),"Select both entry and fingerprint.")
        report=inspect_input(root,args.input,args.extractor,entry,expected)
        if args.command=="build":
            import fcntl
            with (root/".build.lock").open("a") as lock:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                if args.target=="mac":
                    from macbuild import build
                    build(root,report,args)
                else:compile_adapter(root,report,args)

if __name__=="__main__":
    if sys.version_info < (3,11):
        sys.exit("Python 3.11+ required.")
    try:
        main()
    except (ValueError,RuntimeError,OSError,KeyError,zipfile.BadZipFile,subprocess.CalledProcessError) as e:
        sys.exit("Stopped: "+str(e))
