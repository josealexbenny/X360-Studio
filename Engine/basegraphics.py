"""Experimental public XeniOS graphics base setup; uses only the fresh toolkit workspace."""
from pathlib import Path
import hashlib, json, os, re, shlex, shutil, subprocess, sys, tempfile, time, platform
cache=None
project=None
log=None
jobs=str(max(1,min(8,int(os.getenv("X360_JOBS","4")))))
MVK = 'b5d947b1660e6e9fed40b9cd2387e160aaab9e80b775c0cef7e14059405178c1'
def check(ok, msg):
    if not ok: raise ValueError(msg)

def say(msg):
    print(msg)
    if log: print(msg, file=log, flush=True)

def stage(name):
    global step
    step=name
    say('\n--- '+name+' ---')

def run(*cmd,cwd=None,env=None,quiet=False,allow=False):
    args=list(map(str,cmd))
    if log: print('$ '+shlex.join(args),file=log,flush=True)
    proc=subprocess.Popen(args,cwd=cwd or project,env=env,stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT,text=True,errors='replace')
    buf=[]
    try:
        for line in proc.stdout:
            if quiet: buf.append(line)
            else: print(line,end='')
            if log: log.write(line)
        result=proc.wait()
    except BaseException:
        proc.terminate()
        proc.wait()
        raise
    if log: log.flush()
    output=''.join(buf).strip()
    if allow: return result
    if result:
        if quiet: print(output[-1800:])
        raise RuntimeError(args[0]+' stopped (exit '+str(result)+').')
    return output

def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1048576),b''): h.update(chunk)
    return h.hexdigest()

def get(url,path,sha=None):
    check(url.startswith('https://'),'Invalid download URL.')
    if path.is_file() and sha and digest(path)==sha: return
    part=path.with_name(path.name+'.partial')
    run('/usr/bin/curl','-fLsS','--proto','=https','--proto-redir','=https','--retry','3',
        '--connect-timeout','25','-o',part,url)
    if sha: check(digest(part)==sha,'Download hash mismatch for '+path.name+'. Stopped before unpacking.')
    part.replace(path)

def unpack(folder,url,name,sha,suffix):
    dest=cache/folder
    if not dest.exists():
        pkg=cache/name
        say('Fetching '+name)
        get(url,pkg,sha)
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            target=Path(tmp)/'unpacked'
            target.mkdir()
            run('/usr/bin/tar','-xf',pkg,'-C',target)
            check(any(target.glob('**/'+suffix)),'Unexpected package layout in '+name)
            target.rename(dest)
    hits=list(dest.glob('**/'+suffix))
    check(len(hits)==1,'Expected one '+suffix+' in '+str(dest))
    return hits[0]

REVISION='0761cac73829cbb7dc2b85ba4060fe01e6d4bb27'

def setup_slang(xe):
    script=(xe/'xenia-build.py').read_text()
    version=re.search(r"""(?m)^SLANG_VERSION\s*=\s*['"]([0-9.]+)['"]""",script)
    check(version,'Could not identify the Slang version for this checkout.')
    ver=version[1]
    target=xe/'.slang'/ver
    check(not target.exists(),'Existing Slang installation needs review.')
    name='slang-'+ver+'-macos-aarch64.zip'
    meta=cache/'slang-release.json'
    get('https://api.github.com/repos/shader-slang/slang/releases/tags/v'+ver,meta)
    assets=json.loads(meta.read_text())['assets']
    matches=[a for a in assets if a['name'] in {name,name.replace('aarch64','arm64')}]
    check(len(matches)==1,'Cannot select a unique macOS arm64 Slang package.')
    asset=matches[0]
    sha=asset.get('digest') or ''
    check(re.fullmatch('sha256:[0-9a-f]{64}',sha),'Slang release has no verifiable checksum.')
    url='https://github.com/shader-slang/slang/releases/download/v'+ver+'/'+asset['name']
    exe=unpack('slang-'+ver,url,asset['name'],sha[7:],'bin/slangc')
    check(os.access(exe,os.X_OK),'Missing executable slangc.')
    target.parent.mkdir(exist_ok=True)
    target.symlink_to(exe.parent.parent,target_is_directory=True)
    os.environ['PATH']=str(exe.parent)+os.pathsep+os.environ['PATH']

def configure_with_retry(*args,**kw):
    checkpoint=log.tell() if log else None
    try:
        run(*args,**kw)
    except RuntimeError:
        if checkpoint is None: raise
        with open(log.name,'rb') as f:
            f.seek(checkpoint)
            messages=f.read().decode(errors='replace')
        if not re.search(r'(?i)(slangc|slang compiler)',messages): raise
        xe=cache/'xenios'
        if any((xe/'.slang').glob('*/bin/slangc')): raise
        say('CMake reported Slang. Checking the pinned macOS shader tool release.')
        setup_slang(xe)
        run(*args,**kw)

def version_header(xe,folder):
    folder.mkdir(exist_ok=True,parents=True)
    header=folder/'version.h'
    check(not header.is_symlink(),'Unexpected symlink at '+str(header))
    # Use the checkout's own metadata generator without running the full xb build.
    run(sys.executable,'-c',
        "import runpy,sys; ns=runpy.run_path('xenia-build.py',run_name='sd_version'); "
        "ns['generate_version_h'](sys.argv[1])",folder,cwd=xe)
    check(header.is_file() and REVISION in header.read_text(errors='replace'),
          'The version header does not identify the expected XeniOS revision in '+str(folder))
    say('Verified '+str(header))

def host_compiler(xe):
    stage('Build the native Mac shader compiler')
    host=cache/'mac-shader-build'
    version_header(xe,host)
    version_header(xe,cache/'ios-release-build')
    slang=sorted((xe/'.slang').glob('*/bin/slangc'))
    if slang: os.environ['PATH']=str(slang[-1].parent)+os.pathsep+os.environ['PATH']
    mac_sdk=run('xcrun','--sdk','macosx','--show-sdk-path',quiet=True)
    configure_with_retry('cmake','-S',xe,'-B',host,'-G','Ninja','-DCMAKE_BUILD_TYPE=Release',
        '-DXENIA_BUILD_MISC=ON','-DXENIA_BUILD_TESTS=OFF','-DXENIA_ENABLE_LTO=OFF',
        '-DCMAKE_OSX_ARCHITECTURES=arm64','-DCMAKE_OSX_SYSROOT='+mac_sdk,cwd=xe)
    build(host,'--target','xenia-shader-cc')
    tool=host/'host_tools/xenia-shader-cc'
    check(tool.is_file() and os.access(tool,os.X_OK),'Missing native xenia-shader-cc')
    return tool

# XeniOS fetch_data_repos cleans its output tree. Only invoke it on a private,
# temporary copy of the script, never against the user's real build directory.
DATA_PATHS = ('SDL_GameControllerDB/gamecontrollerdb.txt','game-patches/patches',
              'x360db/games.json','game-compatibility/master.json',
              'game-compatibility/compatibility_data.json')

def data_missing(base,required):
    missing=[]
    for name in required:
        p=base/name
        if name=='game-patches/patches':
            ok=p.is_dir() and any(f.is_file() and f.stat().st_size for f in p.rglob('*.toml'))
        else:
            ok=p.is_file() and p.stat().st_size>0
            if ok and name.endswith('.json'):
                try:
                    ok=isinstance(json.loads(p.read_bytes()),(dict,list))
                except (ValueError,UnicodeError):
                    ok=False
            if ok and name.endswith('.txt'):
                ok=bool(re.search(rb'(?im)^[0-9a-f]{32},',p.read_bytes()))
        if not ok: missing.append(name)
    return missing

def prepare_data(xe):
    stage('Prepare XeniOS controller, patch and compatibility data')
    base=xe/'build/data_repos'
    script=xe/'xenia-build.py'
    master=Path('assets/game-compatibility/master.json')
    source=script.read_text()
    required=DATA_PATHS
    missing=data_missing(base,required)
    if not missing:
        say('Verified cached XeniOS data. No download needed.')
        return base
    say('Missing or incomplete: '+', '.join(missing))
    check('def fetch_data_repos(' in source,'Cannot locate the XeniOS data setup helper.')
    check(not base.is_symlink() and not base.parent.is_symlink(),'Unexpected symlink in XeniOS build data path.')
    base.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='sd-data-',dir=base.parent) as td:
        tmp=Path(td)
        shutil.copy2(script,tmp/script.name)
        if (xe/master).is_file():
            (tmp/master).parent.mkdir(parents=True)
            shutil.copy2(xe/master,tmp/master)
        env=dict(os.environ,GIT_TERMINAL_PROMPT='0')
        count=int(env.get('GIT_CONFIG_COUNT','0'))
        env.update({'GIT_CONFIG_COUNT':str(count+1),'GIT_CONFIG_KEY_'+str(count):'http.version',
                    'GIT_CONFIG_VALUE_'+str(count):'HTTP/1.1'})
        say('Fetching XeniOS data in a separate folder. Existing downloads stay in place.')
        command="import runpy; runpy.run_path('xenia-build.py',run_name='sd_data')['fetch_data_repos']()"
        staged=tmp/'build/data_repos'
        for attempt in range(2):
            result=run(sys.executable,'-u','-c',command,cwd=tmp,env=env,allow=True)
            incomplete=data_missing(staged,required)
            if not incomplete: break
            if attempt==0:
                say('Retrying the data setup once after an incomplete download.')
                time.sleep(2)
        check(not incomplete,'Data setup failed (exit '+str(result)+'). Missing '+', '.join(incomplete))
        if not base.exists():
            staged.rename(base)
        else:
            # Swap only missing data groups. Retain any old partial group for recovery.
            groups=sorted({Path(n).parts[0] for n in missing})
            backup=None
            for name in groups:
                dest=base/name
                check(not dest.is_symlink(),'Unexpected data symlink '+str(dest))
                if dest.exists():
                    if backup is None:
                        backup=Path(tempfile.mkdtemp(prefix='previous-data-',dir=base.parent))
                        say('Saving incomplete data in '+str(backup))
                    dest.rename(backup/name)
                try:
                    (staged/name).rename(dest)
                except BaseException:
                    if backup and (backup/name).exists() and not dest.exists():
                        (backup/name).rename(dest)
                    raise
    check(not data_missing(base,required),'Data check failed after installation.')
    say('Verified XeniOS data at '+str(base))
    return base


GAMMA='xenia/gpu/shaders/bytecode/metal/apply_gamma_pwl_cs.h'

def ninja_outputs(xb):
    result=subprocess.run(['ninja','-t','targets','all'],cwd=xb,text=True,
                          errors='replace',stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    check(result.returncode==0,'Cannot inspect Ninja outputs. '+result.stderr[-1500:])
    return {row.rsplit(': ',1)[0] for row in result.stdout.splitlines() if ': ' in row}

def metal_headers(xe,xb):
    stage('Generate Metal shader headers before compiling the presenter')
    outputs=ninja_outputs(xb)
    roots=[xb/'generated',xe,xe/'src',xb]
    def present():
        return next((root/GAMMA for root in roots if (root/GAMMA).is_file()
                     and (root/GAMMA).stat().st_size>0),None)
    # CMake lists both relative and absolute aliases for the same Ninja output.
    headers={}
    for name in sorted(outputs,key=len):
        if name.endswith(('.h','.hpp','.inc')) and '/shaders/bytecode/metal/' in '/'+name:
            headers.setdefault((xb/name).resolve(),name)
    if log:
        for name in sorted(outputs):
            if 'apply_gamma' in name or ('shader' in name.lower() and '/' not in name):
                print('Ninja shader target',name,file=log)
    if headers:
        targets=sorted(headers.values(),key=lambda n:(not n.endswith(GAMMA),n))
        say('Generating '+str(len(targets))+' Metal header targets using the configured iOS build.')
        for i in range(0,len(targets),100):
            build(xb,'--target',*targets[i:i+100])
    # Some CMake versions declare generated files only as side effects.
    for target in ['cmake_object_order_depends_target_xenia-gpu-metal','xenia-gpu-metal']:
        if present(): break
        if target in outputs:
            say('Requesting Metal dependencies through '+target)
            build(xb,'--target',target)
    path=present()
    if not path:
        paths=[p for p in xb.rglob('apply_gamma_pwl_cs.h') if p.is_file()]
        say('Other header locations: '+str(paths))
        raise ValueError('No usable '+GAMMA+' in the presenter include paths. See Ninja shader targets in Build.log.')
    say('Verified Metal header '+str(path))
    stage('Resume XeniOS iOS libraries')

def ios_libraries(xe,xb,tool):
    data=prepare_data(xe)
    stage('XeniOS for iPad')
    compatibility=data/'game-compatibility'
    check(compatibility.is_dir(),'Missing verified game-compatibility folder')
    say('Using iOS compatibility data from '+str(compatibility))
    configure(xe,xb,'26.0','-DCMAKE_EXPORT_COMPILE_COMMANDS=ON','-DXENIA_ENABLE_LTO=OFF',
              '-DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY',
              '-DXENIA_DATA_REPOS_DIR:PATH='+str(data),
              '-DXENIA_IOS_COMPATIBILITY_DATA_DIR:PATH='+str(compatibility),
              '-DXENIA_IOS_HOST_SHADER_COMPILER:FILEPATH='+str(tool))
    cachefile=xb/'CMakeCache.txt'
    if cachefile.exists():
        entries=cachefile.read_text(errors='replace').splitlines()
        for key,value in [('XENIA_IOS_COMPATIBILITY_DATA_DIR',compatibility),
                          ('XENIA_DATA_REPOS_DIR',data),('XENIA_IOS_HOST_SHADER_COMPILER',tool)]:
            cached=next((line.split('=',1)[1] for line in entries if line.startswith(key+':') and '=' in line),'')
            check(cached and Path(cached).resolve()==value.resolve(),'Unexpected CMake cache path for '+key+' '+cached)
        say('Verified all three CMake data and compiler paths.')
    if not (xb/'version.h').is_file():
        version_header(xe,xb)
    metal_headers(xe,xb)
    # Request the Metal link inputs directly, avoiding unrelated apps and signing.
    libs=['obj/iOS/lib'+s+'.a' for s in GRAPHICS_LIBS]
    graph=(xb/'build.ninja').read_text(errors='replace')
    if libs and all('build '+s+':' in graph for s in libs):
        if 'build xenia-gpu: phony' in graph: libs.append('xenia-gpu')
        build(xb,'--target',*libs)
    else:
        raise ValueError('Could not identify the expected XeniOS targets. See setup.log.')

def configure(src,out,version,*args):
    configure_with_retry('cmake','-S',src,'-B',out,'-G','Ninja','-DCMAKE_SYSTEM_NAME=iOS',
        '-DCMAKE_OSX_SYSROOT=iphoneos','-DCMAKE_OSX_ARCHITECTURES=arm64',
        '-DCMAKE_OSX_DEPLOYMENT_TARGET='+version,'-DCMAKE_BUILD_TYPE=Release',*args)

def build(directory,*args):
    run('cmake','--build',directory,'--parallel',jobs,*args)

CACHE_TARGET='xenia-gpu-metal-shader-cache-version'
CACHE_INCLUDE='xenia/gpu/metal/shader_cache_version.h'


GRAPHICS_LIBS="xenia-ui-metal xenia-ui xenia-base spirv2air airbc mtlb glslang-spirv fmt snappy xxhash zlib-ng".split()

def install_graphics(root):
    global cache,project,log
    cache=Path(root)/"dependencies"
    project=cache
    xe=cache/"xenios"
    xb=cache/"ios-release-build"
    check(sys.platform=="darwin" and platform.machine()=="arm64","Apple Silicon Mac required.")
    check((xe/".git").exists(),"Run source checkout stage first.")
    check(run("git","rev-parse","HEAD",cwd=xe,quiet=True)==REVISION,"Unexpected XeniOS revision.")
    cache.mkdir(parents=True,exist_ok=True)
    with (Path(root)/"reports/GraphicsBuild.log").open("a") as log:
        stage("Public XeniOS host shader compiler and iOS libraries")
        tool=host_compiler(xe)
        ios_libraries(xe,xb,tool)
        build(xb,"--target",CACHE_TARGET)
        check((xb/"src/xenia/gpu/metal/generated"/CACHE_INCLUDE).is_file(),"Missing generated Metal cache header")
        for name in GRAPHICS_LIBS:
            f=xb/"obj/iOS"/("lib"+name+".a")
            check(f.is_file() and f.stat().st_size>0,"Missing public graphics library "+str(f))
        (xb/".x360-graphics-ready").write_text(REVISION+"\n")
        say("Public graphics base built; title-specific Metal driver still requires its source adapter.")
