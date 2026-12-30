"""Private local extraction catalog; one source for both target backends."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import unicodedata
import toolkit as t

def index(root):
    p=root/'reports'/'extractions'
    p.mkdir(exist_ok=True)
    t.need(not p.is_symlink() and p.resolve().is_relative_to(root.resolve()),'Unsafe extraction catalog')
    return p

def inventory(folder):
    """Track paths, size and mtime; verify all XEX contents separately."""
    h=hashlib.sha256()
    def fail(e): raise e
    for current,dirs,files in os.walk(folder,followlinks=False,onerror=fail):
        dirs.sort(); files.sort()
        for n in dirs+files:
            p=Path(current)/n
            s=p.lstat()
            t.need(stat.S_ISDIR(s.st_mode) or stat.S_ISREG(s.st_mode),'Extraction contains a link or special file: '+str(p))
            row=[p.relative_to(folder).as_posix(), 'dir' if p.is_dir() else 'file']
            if p.is_file(): row.extend([s.st_size,s.st_mtime_ns])
            h.update(json.dumps(row,ensure_ascii=True).encode()+b'\n')
    return h.hexdigest()

def key(s): return unicodedata.normalize('NFC',s).casefold()
def name_for(parent,title,digest):
    used={key(x.name) for x in parent.iterdir()}
    if key(title) not in used:return title
    for n in (8,16,32,64):
        base=title[:65]
        while len(base.encode())+n+3>220:base=base[:-1]
        name=base+' ['+digest[:n]+']'
        if key(name) not in used:return name
    raise RuntimeError('A folder already exists for that disc; select it manually or move it to a backup.')

def info_for(root,folder):
    # macOS may spell the same temporary parent /var or /private/var.
    # Compare resolved parents but retain the exact catalog leaf name.
    if folder.parent.resolve() != (root/'extracted').resolve():
        return None
    for p in index(root).glob('*.json'):
        try:
            r=t.read_json(p)
            if r.get('folder')==folder.name:
                return r
        except (ValueError,OSError): continue
    return None

def import_iso(root,iso,extractor):
    with (root/'.extract.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        print('Checking source ISO fingerprint (no additional data copy)…',flush=True)
        before=iso.stat()
        digest=t.sha(iso)
        after=iso.stat()
        t.need((after.st_size,after.st_mtime_ns)==(before.st_size,before.st_mtime_ns),'ISO changed while fingerprinting.')
        recfile=index(root)/(digest+'.json')
        if recfile.exists():
            r=t.read_json(recfile)
            t.need(r.get('iso_sha256')==digest,'Extraction receipt mismatch.')
            name=r['folder']
            t.need(isinstance(name,str) and Path(name).name==name,'Invalid extraction receipt.')
            p=root/'extracted'/name
            t.need(p.is_dir() and not p.is_symlink(),'Previously extracted folder missing. Restore it or move the receipt to a backup before re-extracting.')
            s=t.scan(p)
            t.need(s['entries']==r['entries'] and inventory(p)==r['inventory'],'Extracted data changed. Select the folder manually if intentional, or restore it. No overwrite attempted.')
            print('Reusing extracted data:',p,flush=True)
            return p
        t.need(extractor,'ISO selected. Use --extractor /path/to/your/authorized/extract-xiso, or select an already-extracted folder. No extraction tool is bundled.')
        tool=t.normalize(extractor)
        t.need(tool.is_file() and os.access(tool,os.X_OK),'Extractor is not executable.')
        title=t.package_title(iso.stem,iso)
        parent=root/'extracted'
        name=name_for(parent,title,digest)
        # Only rename our own new extraction after validation. Never overwrite prior data.
        stage=Path(tempfile.mkdtemp(prefix='.studio-extract-',dir=parent))
        try:
            t.run([tool,'-d',stage,'-s','-x',iso])
            data=stage
            if not any(x.name.lower()=='default.xex' and x.is_file() for x in stage.iterdir()):
                children=[x for x in stage.iterdir() if x.is_dir() and not x.is_symlink() and any(y.name.lower()=='default.xex' and y.is_file() for y in x.iterdir())]
                t.need(len(children)==1,'Extractor output has no unambiguous data root.')
                data=children[0]
            inv=inventory(data)
            s=t.scan(data)
            now=iso.stat()
            t.need((now.st_size,now.st_mtime_ns)==(after.st_size,after.st_mtime_ns),'ISO changed during extraction.')
            dest=parent/name
            t.need(not dest.exists() and not dest.is_symlink(),'Destination appeared during extraction; retry.')
            data.rename(dest)
            t.write_json(recfile,dict(schema=1,iso_sha256=digest,display_title=title,folder=name,entries=s['entries'],inventory=inv))
            print('Extracted shared data:',dest,flush=True)
            return dest
        finally:
            if stage.exists():shutil.rmtree(stage)
