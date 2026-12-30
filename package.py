"""Build a reproducible source-only release candidate from an explicit file list."""
from pathlib import Path
import hashlib, io, json, zipfile, sys
root=Path(__file__).resolve().parent
name="X360-Studio-0.8.0-rc2"
paths="""Dante-Controls.json
README.md
Touch-preview.png
PUBLISH.md
RELEASE-NOTES.md
CONTRIBUTING.md
Use.md
Testing.md
Performance.md
Compatibility.md
Guide.md
Dependencies.md
ADAPTER.md
Check Builds.command
Install Studio.command
Studio.m
Studio.icns
Info.plist
studio.html
Touch-Designer.html
scene.js
EngineFiles.json
audit.py
verify_engine.py
check-touch.py
verify.sh
package.py
test-ui.js
test-touch.js
test_audit.py
.gitignore
.github/workflows/checks.yml
.github/ISSUE_TEMPLATE/compatibility.md
Engine/Fresh-Setup.command
Engine/test_auto.py
Engine/test_diagnostics.py
Engine/test_repair.py
Engine/test_selection.py
Engine/test_toolkit.py
Engine/test_touch.py
Engine/Touch.html
Engine/Touch.inc
Engine/StudioProbe.h
Engine/StudioRendererChoice.h
Engine/test_renderer.cpp
Engine/automatic.py
Engine/basegraphics.py
Engine/diagnostics.py
Engine/repair.py
Engine/flags.py
Engine/cli.py
Engine/layouts.py
Engine/studio.py
Engine/toolkit.py
Engine/extractions.py
Engine/macbuild.py
Engine/MacLaunch.m
Engine/test_dual.py
Engine/test_testbuild.py
Engine/template/prepare.py
Engine/template/source/presets.py""".splitlines()
def build(dest):
    dest.mkdir(parents=True,exist_ok=True)
    archive=dest/(name+'.zip')
    hashes=json.loads((root/'EngineFiles.json').read_text())
    contents={}
    extras=[n for n in ('LICENSE','NOTICE','THIRD-PARTY-NOTICES.md') if (root/n).is_file()]
    for rel in sorted(paths+extras):
        p=root/rel
        if not p.is_file() or p.is_symlink() or p.resolve()!=p:sys.exit('Unexpected file '+rel)
        data=p.read_bytes()
        if p.suffix not in ('.icns','.png'):
            data.decode('utf8')
            for key in (b'-----BEGIN '+b'PRIVATE KEY-----',b'ghp_',b'github_'+b'pat_'):
                if key in data and rel!='package.py':sys.exit('Review credentials in '+rel)
        contents[rel]=data
    for rel,digest in hashes.items():
        if hashlib.sha256(contents['Engine/'+rel]).hexdigest()!=digest:sys.exit('Check the manifest for '+rel)
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as out:
        for rel,data in contents.items():
            info=zipfile.ZipInfo(name+'/'+rel)
            info.create_system=3
            info.external_attr=(0o100755 if rel.endswith(('.sh','.command')) else 0o100644)<<16
            out.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert len(z.namelist())==len(contents)
        for rel,data in contents.items():
            assert z.read(name+'/'+rel)==data
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    line=f'{digest}  {archive.name}\n'
    archive.with_suffix('.zip.sha256').write_text(line)
    print(line,end='')
if __name__=='__main__':build(Path(sys.argv[1]) if len(sys.argv)>1 else root/'dist')
