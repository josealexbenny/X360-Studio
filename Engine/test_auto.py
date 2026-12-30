import unittest, tempfile, shutil, contextlib, io, json, sys, argparse, plistlib, zipfile
from pathlib import Path
from unittest.mock import patch
import automatic as a
import toolkit as t
import test_toolkit
class Trials(unittest.TestCase):
    def setUp(self):
        self.fx=test_toolkit.ToolTests("test_bad_header")
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.root=self.fx.root
        self.env=t.environment_report(self.root)
        self.env.update(ready_for_local_adapter_build=True)
        dep=self.env["dependencies"]
        dep.update(sdk="/sdk",moltenvk="/vk")
        for k in ("rexglue_source","xenios_source"):dep[k]["revision_verified"]=True
        dep["graphics_base"]["built_marker"]=True
        self.rep=self.report()
    def report(self):
        with patch.object(t,"environment_report",return_value=self.env):
            return self.fx.quiet(t.inspect_input,self.root,self.fx.source)
    def test_empty_profile(self):
        dst=self.fx.base/'recipe'
        a.write_recipe(dst,self.rep)
        pr=t.read_json(dst/"profile.json")
        self.assertFalse(any(pr[x] for x in ['setjmp','longjmp','overrides','game_fixes']))
        self.assertEqual(t.read_json(dst/'source_recipe.json')['input_sha256'],self.fx.fp)
    def test_multiple(self):
        (self.fx.source/'another.xex').write_bytes(b'XEX2')
        with self.assertRaisesRegex(RuntimeError,'Multiple'):a.eligible(self.report())
    def test_registered(self):
        self.fx.quiet(t.register,self.root,self.fx.fixture_adapter(),True)
        with self.assertRaisesRegex(RuntimeError,'unregistered'):a.eligible(self.report())
    def test_changed(self):
        (self.fx.source/'default.xex').write_bytes(b'XEX2 changed')
        with self.assertRaisesRegex(RuntimeError,'changed'):a.prepare(self.root,self.rep,True)
    def test_missing_graphics(self):
        self.env['dependencies']['graphics_base']['built_marker']=False
        with self.assertRaisesRegex(RuntimeError,'graphics'):a.eligible(self.rep)
    def test_no_trust(self):
        with self.assertRaisesRegex(RuntimeError,'confirmation'):a.prepare(self.root,self.rep,False)
    def test_prepare_failure(self):
        with patch.object(t,'run',side_effect=RuntimeError('test error')):
            with self.assertRaisesRegex(RuntimeError,'Prepare.log'):self.fx.quiet(a.prepare,self.root,self.rep,True)
        self.assertEqual(t.read_json(next((self.root/'recipe-work').glob('trial-*/Result.json')))['status'],'failed')
        self.assertFalse(list((self.root/'adapters').iterdir()))
    def test_candidates(self):
        f=self.fx.base/'abc_recomp.1.cpp'
        f.write_text('DEFINE_REX_FUNC(sub_00010000) {\n// std r13,152(r3)\n}\nDEFINE_REX_FUNC(sub_00020000) {\n// ld r13,152(r8)\n}\n')
        self.assertEqual(a.startup_pair(self.fx.base),(65536,131072))
        f.write_text(f.read_text()+'DEFINE_REX_FUNC(sub_00030000)\n// ld r13,152(r8)\n')
        self.assertIsNone(a.startup_pair(self.fx.base))
    def trial_fixture(self,cmd):
        dest=Path(cmd[cmd.index('--output')+1])
        meta=t.read_json(Path(cmd[4]).parent/'source_recipe.json')
        identifier=meta['id']
        shutil.copytree(self.fx.base/'adapter',dest)
        old=dest/'host/example_manifest.toml'
        (dest/'host'/(identifier+'_manifest.toml')).write_text(old.read_text().replace('example',identifier))
        old.unlink()
        desc=t.read_json(dest/'adapter.json')
        desc.update(id=identifier,input_sha256=meta['input_sha256'])
        t.write_json(dest/'adapter.json',desc)
    def test_reuse(self):
        self.fx.fixture_adapter()
        with patch.object(t,'run',side_effect=lambda cmd,**kwargs:self.trial_fixture(cmd)) as runner:
            folder=self.fx.quiet(a.prepare,self.root,self.rep,True)
            self.assertEqual(folder,self.fx.quiet(a.prepare,self.root,self.rep,True))
            self.assertEqual(runner.call_count,1)
            (self.fx.source/'default.xex').write_bytes(b'XEX2 second')
            folder2=self.fx.quiet(a.prepare,self.root,self.report(),True)
            self.assertNotEqual(folder,folder2)
            self.assertIn('--shared',runner.call_args.args[0])
            (folder.parent/'shared/driver/librexgpu-xenos-metal.dylib').write_text("changed")
            (self.fx.source/'default.xex').write_bytes(b'XEX2 third')
            with self.assertRaisesRegex(RuntimeError,'cache changed'):self.fx.quiet(a.prepare,self.root,self.report(),True)
    def test_diagnostic_trial(self):
        self.test_full_trial('probe')
    def test_single_trial(self):
        self.test_full_trial('single')
    def test_repaired_trial(self):
        self.test_full_trial('probe',True)
    def test_full_trial(self,mode='standard',repair=False):
        import test_diagnostics
        self.fx.fixture_adapter()
        ident='trial'+self.fx.fp[:16]
        import hashlib
        suffix=('.repair'+hashlib.sha256(b'0x82100010').hexdigest()[:8] if repair else '')+'.touch080rc2'
        def fake(cmd,cwd=None,log=None,capture=False):
            args=list(map(str,cmd))
            if '--output' in args:
                self.trial_fixture(args)
                test_diagnostics.fixture(Path(args[args.index('--output')+1])/'host')
            elif args[1]=='codegen':
                out=cwd/'generated/default';out.mkdir(parents=True)
                (out/'sources.cmake').write_text('# fixture')
                (out/'abc_recomp.1.cpp').write_text('DEFINE_REX_FUNC(sub_00010000)\n// std r13,152(r3)\nDEFINE_REX_FUNC(sub_00020000)\n// ld r13,152(r8)\n'+('DEFINE_REX_FUNC(sub_82100010)\n' if (cwd/'studio-repair.toml').exists() else 'loc_82100010:\n'))
            elif args[1]=='-S':
                build=Path(args[args.index('-B')+1]);build.mkdir()
                (build/'build.ninja').write_text('build x/abc_recomp.1.cpp.o: CXX_COMPILER abc.cpp\n  FLAGS = -O2\n')
            elif args[1]=='--build':
                app=Path(args[2])/(ident+'.app');fw=app/'Frameworks';fw.mkdir(parents=True)
                (app/'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleIdentifier='org.local.x360test.'+ident+'.o2'+('' if mode=='standard' else '.'+mode)+suffix,CFBundleExecutable=ident)))
                (app/ident).write_text('fixture')
                for lib in t.LIBS+['rexgpu-xenos-metal','rexapu-remoteio']:(fw/('lib'+lib+'.dylib')).write_text('fixture')
            elif args[0]=='ditto' and args[1]!='-c':shutil.copytree(args[1],args[2])
            elif args[0]=='ditto':
                with zipfile.ZipFile(args[-1],'w') as z:
                    for item in Path(args[-2]).rglob('*'):
                        if item.is_file():z.write(item,item.relative_to(Path(args[-2]).parent))
            elif args[1]=='vtool':return 'platform IOS\nminos 26.0'
            return ''
        with patch.object(t,'run',side_effect=fake):
            self.fx.quiet(t.compile_adapter,self.root,self.rep,argparse.Namespace(trust_local_adapter=True,experimental=True,opt='O2',jobs=4,diagnostic=mode,repair='0x82100010' if repair else '',repair_sha=self.fx.fp))
        result=t.read_json(next((self.root/'builds').glob('*/Result.json')))
        self.assertEqual(result['startup_detection'],'heuristic pair, unverified' if mode!='single' else 'diagnostic, automatic pair disabled')
        self.assertEqual(result['mode'],mode)
        if repair:
            self.assertEqual(result['repair']['addresses'],['0x82100010'])
            self.assertTrue((self.root/'repairs'/(self.fx.fp+'.json')).is_file())
        self.assertTrue(result['bundle_id_requested'].endswith('.touch080rc2'))
        self.assertIn('in-app persisted', result['renderer_selector'])
        with zipfile.ZipFile(result['ipa']) as archive:
            self.assertEqual(any(k.endswith('StudioData.json') for k in archive.namelist()),mode!='standard')
            self.assertFalse(any(k.endswith('.xex') for k in archive.namelist()))
        self.assertEqual(result['status'],'archive-verified')
        self.assertTrue(result['experimental'])
        self.assertEqual(t.match_profile(self.root,self.fx.fp)[1]['status'],'needs_authorized_adapter')
        self.assertFalse(list((self.root/'adapters').iterdir()))
