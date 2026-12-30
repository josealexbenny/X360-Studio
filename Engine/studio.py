"""Local Studio bridge. Calls the CLI with a fixed argument list. No shell or network listener."""
import json, os, sys, shutil, subprocess, datetime, time, re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import toolkit as t
from automatic import MISSING
from flags import read_flags
import repair
root=t.DEFAULT_ROOT
def emit(kind,**data):
    print(json.dumps(dict(event=kind,**data),ensure_ascii=True),flush=True)
def get(file):
    try:
        obj=t.read_json(file)
        return obj if isinstance(obj,dict) else {}
    except (ValueError,OSError):return {}
def snapshot():
    games=[]; history=[]; seen=set()
    for f in sorted((root/'reports').glob('*-Import.json'),key=lambda p:p.stat().st_mtime,reverse=True):
        info=get(f).get('input',{})
        path=info.get('input_folder')
        if not path or path in seen: continue
        seen.add(path)
        fp=info.get('sha256','')
        p=t.match_profile(root,fp)
        profile=p[1] if p else {}
        entries=[]
        for item in info.get("entries",[]):
            if not isinstance(item,dict) or not item.get("path"):continue
            match=t.match_profile(root,item["sha256"]) if item.get("sha256") else None
            entries.append(dict(item,repair=repair.saved(root,item.get("sha256")),registered=bool(match and match[1].get("status")=="adapter_registered")))
        games.append(dict(repair=repair.saved(root,fp), entries=entries,title=info.get('display_title') or profile.get('title') or Path(path).name,path=path,fp=fp,
                          size=round(info.get('data_bytes_excluding_system_update',0)/1e9,2),
                          files=info.get('file_count'),registered=profile.get('status')=='adapter_registered',
                          exists=(Path(path)/info.get('executable','default.xex')).is_file(),adapter=profile.get('adapter'),
                          trial=profile.get('status')=='needs_authorized_adapter' or (bool(info.get('other_executables')) and not profile),multi=bool(info.get('other_executables'))))
    for f in sorted((root/'builds').glob('*/Result.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:45]:
        obj=get(f)
        if not obj:continue
        history.append(dict(title=obj.get('title') or next((g['title'] for g in games if g['fp']==obj.get('fingerprint')), f.parent.name),
            folder=f.parent.name,date=datetime.datetime.fromtimestamp(f.stat().st_mtime).strftime('%d %b %Y · %H:%M'),
            mode=obj.get('mode'),entry=obj.get('entry'),layouts=obj.get('touch_layouts'),status=obj.get('status','unknown'),experimental=obj.get('experimental',False),startup=obj.get('startup_detection'),failed=obj.get('failed_stage'),opt=obj.get('opt'),
            config=obj.get('config') or read_flags(f.parent),target=obj.get('target','ios'),app=bool(obj.get('app') and Path(obj['app']).is_dir()),ipa=bool(list(f.parent.glob('*.ipa')))))
    doc=get(root/'reports/Doctor.json')
    dep=doc.get('dependencies',{})
    emit('state',readiness=t.readiness_issues(doc) if doc else ['Run checks in Setup.'],games=games,history=history,free=round(shutil.disk_usage(root).free/1e9,1),
        checks={'Core tools':bool(doc.get('ready_for_local_adapter_build')),'ReXGlue source':dep.get('rexglue_source',{}).get('revision_verified'),'iPhoneOS SDK':doc.get('xcode_iphoneos_sdk'),'ReXGlue SDK':(doc.get('rexglue_sdk_version') or '').split('\n')[0],
        'MoltenVK':bool(dep.get('moltenvk')),'XeniOS source':dep.get('xenios_source',{}).get('revision_verified'),
        'Graphics base':dep.get('graphics_base',{}).get('built_marker'),'ISO extractor':bool(dep.get('extractor'))},
        profiles=[{k:p.get(k) for k in ('title','id','status')} for p in map(get,t.profile_files(root))])
def main(args):
    action=args[0]
    if action=='state':return snapshot()
    if action=='compare':
        result=read_flags(args[1])
        t.need(result,'Select the earlier project folder or its build-ios folder containing build.ninja or CMakeCache.txt.')
        emit('reference',config=result)
        return
    if action=='doctor':cmd=['doctor']
    elif action=='inspect':cmd=['inspect',str(t.normalize(args[1]))]
    elif action=='recipe':cmd=['source-adapter',str(t.normalize(args[1])),'--trust-local-adapter']
    elif action in ('build','trial'):
        t.need(args[2] in ('O1','O2') and args[3] in ('2','4','6','8'),'Unknown build options')
        cmd=['build',str(t.normalize(args[1])),'--opt',args[2],'--jobs',args[3],'--trust-local-adapter']
        if len(args)>7:
            cmd.append('--app-name='+args[7])
            if len(args)>8 and args[8]:cmd.append('--app-icon='+args[8])
        target=args[12] if len(args)>12 else 'ios'
        t.need(target in ('ios','mac'),'Invalid target')
        cmd.append('--target='+target)
        if action=='trial' and target=='ios':
            cmd.append('--experimental')
            if len(args)>9:
                t.need(args[9] in ('standard','probe','single'),'Invalid diagnostic selection')
                cmd.append('--diagnostic='+args[9])
        if target=='ios' and len(args)>10 and args[10].strip():
            t.need(action=="trial" and len(args)>11 and re.fullmatch("[a-f0-9]{64}",args[11]),"Repair requires a selected executable fingerprint.")
            cmd.extend(["--repair="+",".join(repair.addresses(args[10])),"--repair-sha="+args[11]])
        if len(args)>4 and args[4]:
            t.need(len(args)>5 and re.fullmatch('[a-f0-9]{64}',args[5]),'Reinspect the selected folder.')
            cmd+=['--entry='+args[4],'--entry-sha='+args[5]]
        if target=='ios' and len(args)>6 and args[6]=='slots':cmd.append('--layout-slots')
    else: raise ValueError('Unknown action')
    proc=subprocess.Popen([sys.executable,'-I','-B','-u',str(t.HERE/'cli.py'),*cmd],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace',cwd=root,env=dict(os.environ,X360_STUDIO_BRIDGE='1'))
    stage=''; lines=[]; last=time.monotonic(); folder=''
    for line in proc.stdout:
        line=line.rstrip()
        if line.startswith('Import report: '):
            report=get(Path(line.split(': ',1)[1]))
            blockers=report.get('blockers',[])
            multi=bool(report.get('input',{}).get('other_executables'))
            if multi and action=='inspect':
                blockers=[b for b in blockers if b!=t.MULTIPLE]
            if (multi and action=='inspect') or (report.get('profile') or {}).get('status')=='needs_authorized_adapter':
                blockers=[b for b in blockers if b!=MISSING]
            if action in ('build','trial') and target=='mac':blockers=[]
            emit('imported',blockers=blockers,path=report.get('input',{}).get('input_folder',''))
        if line.startswith('Trial preparation folder: '):emit('preparation',folder=Path(line.split(': ',1)[1]).name)
        if line.startswith('Touch layouts: unavailable'):emit('warning',message=line)
        if line.startswith('No unique startup pair.'):emit('warning',message='No unique startup pair. Launch could fail.')
        if line.startswith('Studio build folder: '):folder=Path(line.split(': ',1)[1]).name
        if line.startswith('Test Mac app: '):
            folder=Path(line.split(': ',1)[1]).parent.name
        if line.startswith('Test IPA: '):
            folder=Path(line.split(': ',1)[1]).parent.name
            if len(args)>4 and args[4] and args[4]!='default.xex':
                emit('warning',message='Use a separate device data copy with '+args[4]+' as Documents/game/default.xex. Keep the original folder intact.')
        if line.startswith('== '):
            stage=line.strip('= ')
            emit('stage',value=stage)
        lines.append(line[:1200])
        if time.monotonic()-last>.15 or len(lines)>100:
            emit('log',lines=lines[-25:]);lines=[];last=time.monotonic()
    if lines:emit('log',lines=lines[-25:])
    code=proc.wait()
    snapshot()
    emit('result',ok=code==0,folder=folder)
    return code
if __name__=='__main__':
    try: sys.exit(main(sys.argv[1:]))
    except Exception as exc:
        emit('error',message=str(exc)); sys.exit(1)
