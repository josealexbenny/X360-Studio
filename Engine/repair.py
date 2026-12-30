"""Opt-in, fingerprint-bound function-entry experiments. No runtime patches."""
import re, shutil, tomllib
import toolkit as t

def addresses(value):
    t.need(isinstance(value,str) and len(value)<=4096,'Repair input is too long.')
    if not value.strip(): return []
    # Accept a pasted crash message or an explicit list, not arbitrary hex from logs.
    hits=re.findall(r'Call to invalid or unregistered function at guest address\s+(0x[0-9a-fA-F]{8})\b',value,re.I)
    if not hits:
        hits=re.split(r'[,;\s]+',value.strip())
    t.need(all(re.fullmatch(r'0x[0-9a-fA-F]{8}',a,re.I) for a in hits),'Enter 0x followed by eight hex digits, or paste an unresolved-function error.')
    nums=sorted(set(int(a,16) for a in hits))
    t.need(0<len(nums)<=16 and all(a>=0x10000 and a%4==0 for a in nums),'Use at most 16 aligned nonzero function addresses.')
    return [f'0x{a:08X}' for a in nums]

def scan(generated, requested):
    targets={a[2:].lower():a for a in requested}
    labels=set(); defs=set()
    token=re.compile(r'^\s*(?:DEFINE_REX_FUNC\(\s*sub_([0-9a-f]{8})\s*\)|loc_([0-9a-f]{8}):)',re.I)
    for p in generated.glob('*_recomp.*.cpp'):
        with p.open(errors='replace') as stream:
            for line in stream:
                m=token.match(line)
                if not m:continue
                n=(m[1] or m[2]).lower()
                if n in targets:(defs if m[1] else labels).add(targets[n])
    return labels,defs

def apply(host,name,sdk,log,requested):
    generated=host/'generated'
    t.need(generated.is_dir() and not generated.is_symlink() and generated.resolve().parent==host.resolve(),'Unsafe staged generated folder.')
    labels,defs=scan(generated/'default',requested)
    t.need(set(requested)<=labels and not defs,'Repair refused: each address must be an existing internal label, not an already defined or unknown function.')
    manifest=host/(name+'_manifest.toml')
    parsed=tomllib.loads(manifest.read_text())
    t.need('includes' not in parsed['entrypoint'],'Repair refused: manifest already contains includes.')
    override=host/'studio-repair.toml'
    t.need(not override.exists(),'Repair override already exists.')
    override.write_text('[functions]\n'+''.join(a+' = {}\n' for a in requested))
    with manifest.open('a') as f:f.write('\nincludes = ["studio-repair.toml"]\n')
    shutil.rmtree(generated)
    t.run([sdk/'bin/rexglue','codegen',manifest.name],cwd=host,log=log)
    t.is_file(generated/'default/sources.cmake')
    _,defs=scan(generated/'default',requested)
    t.need(set(requested)<=defs,'Repair code generation did not define every requested address.')
    return dict(addresses=requested, status='generated; device unverified', override_sha256=t.sha(override))

def profile_path(root,fp):
    t.need(re.fullmatch(r'[a-f0-9]{64}',fp or ''),'Invalid repair fingerprint.')
    folder=root/'repairs'
    t.need(not folder.is_symlink(),'Unsafe repair folder.')
    return t.child(folder,fp+'.json')

def saved(root,fp):
    if not re.fullmatch(r'[a-f0-9]{64}',fp or ''):return []
    p=profile_path(root,fp)
    if not p.is_file() or p.is_symlink():return []
    try:
        obj=t.read_json(p)
        if obj.get('fingerprint')==fp and obj.get('schema')==1:
            return addresses(' '.join(obj['addresses']))
    except (ValueError,RuntimeError,TypeError,KeyError,AttributeError,OSError):pass
    return []

def remember(root,fp,requested):
    t.write_json(profile_path(root,fp),dict(schema=1,fingerprint=fp,addresses=requested,status='archive verified; device unverified'))
