"""Verify the installed engine, then test a dummy folder and the status bridge in a disposable HOME."""
import hashlib, json, os, pathlib, shutil, subprocess, sys, tempfile, plistlib
Path=pathlib.Path
src=Path(__file__).resolve().parent
def check(ok,message):
    if not ok:raise SystemExit("Studio installation stopped. "+message)
def run():
    if sys.argv[1]=='readiness':
        doc=json.loads(Path(sys.argv[2]).read_text())
        issues=doc['trial_issues']
        if issues:
            print('Automatic iOS trials are unavailable:')
            for message in issues:print('  - '+message)
            print('Run bash "Install Studio.command" --repair and include graphics for automatic builds.')
            check(doc.get('ready_for_local_adapter_build') and doc['dependencies'].get('moltenvk'), 'Core iOS dependencies are incomplete. See reports/Doctor.json.')
            print('Installing with limited functionality for existing adapters only.')
        else:print('Automatic trial prerequisites checked.')
        if not doc['dependencies'].get('extractor'):print('ISO extraction unavailable. Choose an extracted folder or repair setup.')
        return
    folder=Path(sys.argv[1]).resolve()
    plist=Path(sys.argv[2])
    files=json.loads((src/'EngineFiles.json').read_text())
    if sys.argv[3]=='copy':
        check(folder.name.startswith("Studio-0.8.0-rc2-") and not any(folder.iterdir()),"Expected a new engine folder.")
        for rel in files:
            check(not Path(rel).is_absolute() and '..' not in Path(rel).parts,"Unexpected path in manifest.")
            target=folder/rel
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src/'Engine'/rel,target)
        info=plistlib.loads((src/'Info.plist').read_bytes())
        info['StudioEngineFolder']=folder.name
        plist.write_bytes(plistlib.dumps(info))
    info=plistlib.loads(plist.read_bytes())
    check(info['StudioEngineFolder']==folder.name,"The app points to a different engine.")
    for rel,expected in files.items():
        path=folder/rel
        check(path.is_file() and not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest()==expected,
              "Missing or changed engine file: "+rel+". Re-extract the entire archive.")
        if path.suffix=='.py':compile(path.read_bytes(),str(path),'exec')
    if sys.argv[3]=='copy':return
    with tempfile.TemporaryDirectory(prefix='studio-test-') as scratch:
        test=Path(scratch)
        home=test/'Home'
        workspace=home/'X360-Toolkit-Workspace-v02'
        workspace.mkdir(parents=True)
        sample=test/'Folder with spaces'
        sample.mkdir()
        exe=b'XEX2 synthetic import check, no game code'
        (sample/'default.xex').write_bytes(exe)
        env=dict(os.environ,HOME=str(home))
        cmd=[sys.executable,'-I','-B','-u',str(folder/'studio.py')]
        def call(*args):
            child=subprocess.run([*cmd,*args],cwd=workspace,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
            check(child.returncode==0,child.stdout[-1200:])
            return [json.loads(line) for line in child.stdout.splitlines() if line.startswith('{')]
        out=call('inspect',str(sample))
        check(any(m.get('event')=='imported' for m in out),"Folder inspection did not report a result.")
        snapshot=call('state')
        check(any(g.get('fp')==hashlib.sha256(exe).hexdigest() and g.get('trial') for m in snapshot for g in m.get('games',[])),"Sample import check failed.")
        (sample/'extra.xex').write_bytes(b'XEX2 second sample')
        call('inspect',str(sample))
        projects=next(m for m in call('state') if m['event']=='state')['games']
        check(len(projects)==1 and projects[0]['multi'] and [e["path"] for e in projects[0]['entries']]==['default.xex','extra.xex'],"Executable selection check failed.")
    print('PASS - Engine and both sample folder imports verified.')
if __name__=='__main__':run()
