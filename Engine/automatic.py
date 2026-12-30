"""Local first attempt for single-executable projects. No changes to the registered adapter list."""
import hashlib, re, shutil, sys, tempfile, json
from pathlib import Path
import toolkit as t

TEMPLATE=Path(__file__).resolve().parent/'template'
MISSING="No authorized, matching host/runtime adapter registered."

def eligible(report):
    info=report["input"]; env=report["environment"]; deps=env["dependencies"]
    t.need(not info["other_executables"] or info.get("selected_entry")==info["executable"],
           "Multiple executables found. Choose one for a trial.")
    t.need(report["blockers"]==[MISSING] and (report.get("profile") or {}).get("status")=="needs_authorized_adapter",
           "Choose an unregistered input with a complete setup. Registered games use Build test IPA.")
    t.need(deps["moltenvk"] and deps["graphics_base"]["built_marker"] and
           all(deps[k]["revision_verified"] for k in ("rexglue_source","xenios_source")),
           "Finish dependency setup including the graphics base, then retry.")
    t.need(re.fullmatch("[a-f0-9]{64}",info["sha256"]),"Bad executable fingerprint.")
    t.need(info["sha256"]==report["profile"]["input_sha256"],"Draft fingerprint mismatch.")

def write_recipe(dest,report):
    eligible(report)
    fp=report["input"]["sha256"]
    name="trial"+fp[:16]
    title=re.sub(r"[^a-zA-Z0-9 ._-]+"," ",report["profile"]["title"]).strip(" ._-")[:58] or name
    meta=dict(schema=1,entry="prepare.py",id=name,input_sha256=fp,requires_public_graphics=True)
    profile=dict(title=title,required_data=["default.xex"],setjmp="",longjmp="",game_fixes="",overrides="")
    dest.mkdir()
    (dest/"source").mkdir()
    for f in ("prepare.py","source/presets.py"):
        shutil.copy2(TEMPLATE/f,dest/f)
    t.write_json(dest/"source_recipe.json",meta)
    t.write_json(dest/"profile.json",profile)
    return meta

def checksum(report):
    env=report['environment']
    return hashlib.sha256('|'.join([t.sha(TEMPLATE/x) for x in ('prepare.py','source/presets.py')]+
        [t.XE_REV,t.REX_REV,t.MVK_SHA,t.SDK_SHA,str(env.get('xcode_iphoneos_sdk'))]).encode()).hexdigest()[:20]

def prepare(root,report,trust):
    t.need(trust,"Explicit confirmation required for the experimental template.")
    eligible(report)
    info=report["input"]; fp=info["sha256"]
    t.need(t.sha(Path(info["input_folder"])/info["executable"])==fp,"The selected file changed. Reimport it.")
    base=t.child(root/"recipe-work","studio-"+checksum(report))
    base.mkdir(exist_ok=True)
    # New receipts for title-specific files, with the same shared driver cache.
    dest=t.child(base,"checked-"+fp)
    def check(path):
        desc=t.validate_adapter(path)
        t.need(desc["id"]=="trial"+fp[:16] and desc["input_sha256"]==fp,"Unexpected experimental build identity.")
        return desc
    if dest.exists():
        check(dest)
        t.need(t.read_json(dest/"studio-integrity.json")==trial_hashes(dest),
               f"Prepared trial cache changed. Quit Studio, move {dest} aside and retry.")
        print("Reusing this executable's prepared trial files.",flush=True)
        return dest
    work=Path(tempfile.mkdtemp(dir=root/"recipe-work",prefix="trial-"+fp[:12]+"-"))
    print("Trial preparation folder:",work,flush=True)
    src=work/"recipe"
    meta=write_recipe(src,report)
    logpath=work/"Prepare.log"
    cache=t.child(base,'shared')
    record={"input_sha256":fp,"status":"preparing","id":meta["id"]}
    try:
        with tempfile.TemporaryDirectory(prefix="stage-",dir=work) as scratch:
            scratch=Path(scratch); out=scratch/"adapter"
            command=[sys.executable,"-I","-B","-u",src/"prepare.py","--dependencies",root/"dependencies",
                     "--work",scratch,"--output",out,"--host-cache",root/"recipe-work"/"pinned-host"]
            if cache.exists():
                t.need(t.read_json(cache/"hashes.json")==shared_hashes(cache),f"Shared runtime cache changed. Move {cache} aside and retry.")
                command.extend(["--shared",cache])
            with logpath.open("w") as log:
                t.run(command,cwd=scratch,log=log)
            check(out)
            if not cache.exists():
                shared=scratch/"shared";shared.mkdir()
                for sub in ("runtime","driver"):shutil.copytree(out/sub,shared/sub)
                for f in out.glob("LICENSE*"):shutil.copy2(f,shared/f.name)
                t.write_json(shared/"hashes.json",shared_hashes(shared))
                shared.rename(cache)
            t.write_json(out/"studio-integrity.json",trial_hashes(out))
            out.rename(dest)
        record.update(status="prepared",folder=str(dest))
    except Exception as exc:
        record.update(status="failed",error=str(exc))
        raise RuntimeError(f"Preparation failed. See {logpath} — {exc}") from exc
    finally:
        t.write_json(work/"Result.json",record)
    return dest

def trial_hashes(folder):
    items=shared_hashes(folder)
    items['adapter.json']=t.sha(folder/'adapter.json')
    for f in (folder/'host').rglob('*'):
        t.need(not f.is_symlink(),'Linked file in prepared host.')
        if f.is_file():items[str(f.relative_to(folder))]=t.sha(f)
    return items

def shared_hashes(folder):
    result={}
    for sub in ('runtime','driver'):
        for f in (folder/sub).rglob('*'):
            t.need(not f.is_symlink(),"Invalid runtime cache link.")
            if f.is_file():result[str(f.relative_to(folder))]=t.sha(f)
    t.need(result,"Missing runtime or graphics files.")
    return result

def startup_pair(directory):
    # A port of the supplied builder's heuristic. Scope each finding to one defined function.
    marks=[set(),set()]
    defs=re.compile(r"^\s*DEFINE_REX_FUNC\(\s*sub_([A-Fa-f0-9]{8})\s*\)")
    store=re.compile(r"//\s*std\s+r13,\s*152\(r3\)")
    load=re.compile(r"//\s*ld\s+r13,\s*152\(r\d+\)")
    for f in directory.glob("*_recomp.*.cpp"):
        current=None
        with f.open(errors="replace") as lines:
            for line in lines:
                if "DEFINE_REX_FUNC(" in line:
                    match=defs.match(line)
                    current=int(match[1],16) if match else None
                if not current or "152(" not in line: continue
                if store.search(line):marks[0].add(current)
                if load.search(line):marks[1].add(current)
    if not all(len(m)==1 for m in marks):return None
    a,b=[next(iter(m)) for m in marks]
    return (a,b) if a!=b and not (a%4 or b%4) else None

def second_pass(host,name,sdk,log):
    generated=host/'generated'
    pair=startup_pair(generated/'default')
    if pair is None:
        note="No unique startup pair. Continuing with the generic manifest. Device launch may fail."
        print(note,flush=True);log.write(note+"\n");return "unresolved"
    path=host/(name+"_manifest.toml")
    import tomllib
    parsed=tomllib.loads(path.read_text())
    t.need(not any(k in parsed["entrypoint"] for k in ("setjmp_address","longjmp_address")),"Unexpected existing startup entries")
    with path.open("a") as f:f.write("setjmp_address = 0x%08X\nlongjmp_address = 0x%08X\n"%pair)
    print("Candidate startup pair found. Regenerating this build only.",flush=True)
    t.need(not generated.is_symlink() and generated.resolve().parent==host.resolve(),"Invalid staging folder.")
    shutil.rmtree(generated)
    t.run([sdk/"bin/rexglue","codegen",path.name],cwd=host,log=log)
    t.is_file(generated/"default/sources.cmake")
    return "heuristic pair, unverified"
