"""Experimental macOS build adapter for a reviewed, installed desktop SDK.
Only use authorized local inputs. No iOS runtime libraries are used here.
"""
import os
import platform
import plistlib
from pathlib import Path
import re
import shutil
import sys
import tempfile
import toolkit as t

def init_argv(sdk,help_text,name,project,source):
    def flag(a,b):
        for opt in (a,b):
            if re.search(r'(?<![\w-])'+re.escape(opt)+r'(?![\w-])',help_text):return opt
        raise RuntimeError('Installed SDK does not advertise '+a+'; inspect Build.log.')
    return [sdk/'bin/rexglue','init',
            flag('--project-name','--project_name'),name,
            flag('--project-root','--project_root'),project,
            flag('--xex-path','--xex_path'),source,
            flag('--game-root','--game_root'),source.parent]

def native_verify(binary,work,log):
    t.run(['xcrun','lipo','-verify_arch','arm64',binary],cwd=work,log=log)
    info=t.run(['xcrun','vtool','-show-build',binary],cwd=work,log=log,capture=True)
    t.need(re.search(r'(?mi)^\s*platform\s+MACOS\s*$',info),'Not a native macOS Mach-O.')
    return info

def native_output(build,name,project=None):
    candidates=sorted({p for root in (build,project) if root for p in root.rglob(name)
                       if p.is_file() and not p.is_symlink() and os.access(p,os.X_OK)
                       and p.resolve().is_relative_to(root.resolve())})
    release=[p for p in candidates if 'Release' in p.parts]
    if len(release)==1:return release[0]
    t.need(len(candidates)==1,'No unambiguous native executable found. Review generated CMake output in Build.log.')
    return candidates[0]

def mac_icon(app,icon,work,log):
    if not icon:return
    p=Path(icon)
    t.need(p.is_file() and p.suffix.lower()=='.png','Select a PNG icon.')
    iconset=work/'Studio.iconset';iconset.mkdir()
    for n in (16,32,128,256,512):
        for scale in (1,2):
            filename=f'icon_{n}x{n}'+('@2x' if scale==2 else '')+'.png'
            t.run(['/usr/bin/sips','-z',str(n*scale),str(n*scale),p,'--out',iconset/filename],cwd=work,log=log)
    t.run(['/usr/bin/iconutil','-c','icns',iconset,'-o',app/'Contents/Resources/AppIcon.icns'],cwd=work,log=log)

def bundle_local(work,binary,data,title,fp,icon,log):
    """A local launcher bundle preserves the SDK's original library layout."""
    app=work/(title+'.app')
    mac=app/'Contents/MacOS';resources=app/'Contents/Resources'
    mac.mkdir(parents=True);resources.mkdir()
    meta=dict(CFBundleName=title,CFBundleDisplayName=title,CFBundleExecutable='StudioLaunch',
              CFBundlePackageType='APPL',CFBundleIdentifier='org.local.x360studio.mac.'+fp[:16],
              CFBundleShortVersionString='0.1',CFBundleVersion='1',NSHighResolutionCapable=True)
    if icon:mac_icon(app,icon,work,log);meta['CFBundleIconFile']='AppIcon.icns'
    (app/'Contents/Info.plist').write_bytes(plistlib.dumps(meta))
    # Keep game data entirely outside of the bundle. Use the SDK's legacy data-root option.
    (resources/'Launch.plist').write_bytes(plistlib.dumps(dict(binary=str(binary),data=str(data),
                 state=str(work/'launch-state'),arguments=['--game_data_root',str(data)])))
    (work/'launch-state').mkdir()
    t.run(['xcrun','--sdk','macosx','clang','-fobjc-arc','-arch','arm64','-framework','Cocoa',
           t.HERE/'MacLaunch.m','-o',mac/'StudioLaunch'],cwd=work,log=log)
    native_verify(mac/'StudioLaunch',work,log)
    t.run(['/usr/bin/codesign','--force','--sign','-',app],cwd=work,log=log)
    t.run(['/usr/bin/codesign','--verify','--strict',app],cwd=work,log=log)
    return app

def build(root,report,args):
    t.need(args.trust_local_adapter,'Explicit local SDK build consent is required.')
    t.need(sys.platform=='darwin' and platform.machine()=='arm64','Mac build requires Apple Silicon macOS.')
    t.need(1<=args.jobs<=8 and args.opt in ('O1','O2'),'Invalid compile options.')
    t.need(not getattr(args,'repair','') and getattr(args,'diagnostic','standard')=='standard',
           'iOS repair and diagnostic options do not apply to the desktop SDK.')
    env=report['environment'];info=report['input']
    t.need(env.get('rexglue_sdk_usable'),'Pinned ReXGlue macOS SDK is unavailable. Run Setup/Doctor.')
    t.need(info['executable'].lower()=='default.xex','Mac preview only accepts the original default.xex entry.')
    t.need(not info['other_executables'] or info.get('selected_entry'),'Choose the original default.xex explicitly; secondary modules are untested.')
    t.need(shutil.which('cmake') and shutil.which('ninja'),'Install CMake and Ninja before a Mac build.')
    data=Path(info['input_folder'])
    source=t.child(data,info['executable'])
    fp=info['sha256']
    t.need(source.is_file() and t.sha(source)==fp,'Source executable changed. Reimport.')
    t.need(not (data/info['executable']).is_symlink(),'Source executable must not be a link.')
    sdk=Path(env['dependencies']['sdk'])
    title=t.package_title(getattr(args,'app_name',None) or info.get('display_title') or (report.get('profile') or {}).get('title'),data)
    name='studio'+fp[:16]
    work=Path(tempfile.mkdtemp(prefix=name+'-mac-',dir=root/'builds'))
    print('Studio build folder:',work,flush=True)
    record=dict(target='mac',title=title,fingerprint=fp,entry=info['executable'],experimental=True,
        data_folder=str(data),status='staging',device_tested=False,mac_launch_tested=False,opt=args.opt,jobs=args.jobs,
        renderer='Desktop SDK default (Vulkan on macOS)',packaging='local launcher; keep build folder and SDK')
    rp=work/'Result.json'
    def stage(label):
        record['status']=label;t.write_json(rp,record);print('== '+label+' ==',flush=True)
    try:
        stage('staging')
        project=work/'project';project.mkdir()
        out=work/'native-build'
        with (work/'Build.log').open('w') as log:
            stage('verify-adapter-binaries')
            helptext=t.run([sdk/'bin/rexglue','init','--help'],cwd=project,log=log,capture=True)
            stage('codegen')
            t.run(init_argv(sdk,helptext,name,project,source),cwd=project,log=log)
            t.is_file(project/'CMakeLists.txt')
            manifest=t.is_file(project/(name+'_manifest.toml'))
            t.run([sdk/'bin/rexglue','codegen',manifest.name],cwd=project,log=log)
            t.need(t.sha(source)==fp,'Source executable changed during code generation.')
            stage('configure')
            cc=t.run(['xcrun','--sdk','macosx','--find','clang'],cwd=project,log=log,capture=True)
            cxx=t.run(['xcrun','--sdk','macosx','--find','clang++'],cwd=project,log=log,capture=True)
            t.run(['cmake','-S',project,'-B',out,'-G','Ninja','-DCMAKE_BUILD_TYPE=Release',
                   '-DCMAKE_OSX_ARCHITECTURES=arm64','-DCMAKE_OSX_SYSROOT=macosx',
                   '-DCMAKE_PREFIX_PATH='+str(sdk),'-DCMAKE_RUNTIME_OUTPUT_DIRECTORY='+str(out/'bin'),'-DCMAKE_C_COMPILER='+cc,
                   '-DCMAKE_CXX_COMPILER='+cxx,'-DCMAKE_CXX_FLAGS_RELEASE=-'+args.opt+' -DNDEBUG',
                   '-DCMAKE_C_FLAGS_RELEASE=-'+args.opt+' -DNDEBUG'],cwd=project,log=log)
            stage('compile')
            t.run(['cmake','--build',out,'--config','Release','--parallel',str(args.jobs)],cwd=project,log=log)
            binary=native_output(out,name,project)
            record['mach_o']=native_verify(binary,work,log)
            record['native_binary']=str(binary)
            record['dynamic_libraries']=t.run(['xcrun','otool','-L',binary],cwd=work,log=log,capture=True)
            stage('package')
            app=bundle_local(work,binary,data,title,fp,getattr(args,'app_icon',None),log)
            record['app']=str(app)
            stage('archive-verified')
        print('Test Mac app:',app,flush=True)
        print('Keep the build directory, installed SDK, and extracted data in place. Launch and Metal/Vulkan compatibility are unverified.',flush=True)
    except BaseException as e:
        record.update(failed_stage=record['status'],error=str(e));stage('failed')
        print('Build report:',rp,flush=True);raise
