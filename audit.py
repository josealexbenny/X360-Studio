"""Read-only check of the Mac's latest local trial per executable and optimization."""
from pathlib import Path
import json, sys, tempfile, re, zipfile, hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent/'Engine'))
import toolkit as t, diagnostics
from flags import read_flags

def inspect_run(folder,obj):
    fp=obj['fingerprint']
    opt=obj.get('opt')
    app=list(folder.glob('*.ipa'))
    result={'executable':fp[:12], 'optimization':opt,'mode':obj.get('mode','standard'),
            'startup':obj.get('startup_detection','unknown'),'archive':'missing or ambiguous',
            'staged_executable':'missing','host':'unavailable','driver':'unavailable'}
    entry=folder/'host/input/default.xex'
    if entry.is_file() and not entry.is_symlink():
        result['staged_executable']='match' if t.sha(entry)==fp else 'MISMATCH'
    config=read_flags(folder).get('compiler_flags',{})
    result['cpu_flags']=config or 'unavailable'
    if len(app)==1 and not app[0].is_symlink() and obj.get('ipa_sha256'):
        result['archive']='match' if t.sha(app[0])==obj['ipa_sha256'] else 'MISMATCH'
        if result['archive']=='match':
            with zipfile.ZipFile(app[0]) as ipa:
                candidates=[p for p in ipa.namelist() if p.endswith('/Frameworks/librexgpu-xenos-metal.dylib')]
                if len(candidates)==1:
                    with ipa.open(candidates[0]) as stream:
                        result['driver']=hashlib.file_digest(stream,'sha256').hexdigest()[:12]
    ui=folder/'host/ios-app'
    if (ui/'game_settings.mm').is_file() and (ui/'main.mm').is_file():
        preferences=(ui/'game_settings.mm').read_text()
        result['preset_forces_background']='[defaults setBool:YES forKey:background_shaders::kKey];' in preferences
        if obj.get('host_changes'):
            result['host']=obj['host_changes']
        else:
            with tempfile.TemporaryDirectory() as scratch:
                host=Path(scratch)
                (host/'ios-app').mkdir()
                for name in ['game_settings.mm','main.mm']:
                    (host/'ios-app'/name).write_bytes((ui/name).read_bytes())
                try:
                    diagnostics.stage(host,'probe')
                    result['host']='diagnostic edits matched in scratch'
                except RuntimeError:
                    result['host']='unexpected layout, review before rebuilding'
    return result

def check(root):
    seen=set()
    for path in sorted((root/'builds').glob('*/Result.json'),key=lambda p:p.stat().st_mtime,reverse=True):
        try:
            if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():continue
            obj=t.read_json(path)
            fp=obj.get('fingerprint','')
            if not obj.get('experimental') or obj.get('status')!='archive-verified' or not re.fullmatch('[0-9a-f]{64}',fp):continue
            key=(fp,obj.get('opt'),obj.get('mode','standard'))
            if key in seen:continue
            seen.add(key)
            print(json.dumps(inspect_run(path.parent,obj),indent=2))
        except (OSError,ValueError,KeyError,TypeError,AttributeError,RuntimeError,zipfile.BadZipFile) as error:
            print('Cannot check one local report. '+type(error).__name__)
    if not seen: print('No completed automatic trial reports found. Keep any original game folders.')
    print('This checks local build artifacts only. Device data and gameplay remain unverified.')

if __name__=='__main__':
    if sys.version_info<(3,11):sys.exit('Use Python 3.11 or newer.')
    check(t.DEFAULT_ROOT)
