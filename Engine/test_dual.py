"""Synthetic fixtures only; no game data, no SDK execution or Apple hardware."""
import argparse,contextlib,io,json,os,plistlib,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import toolkit as t
import extractions as e
import macbuild as m
import studio

class Dual(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);self.root=self.base/'workspace';t.init(self.root)
        self.a=self.base/'Example Demo.iso';self.a.write_bytes(b'first synthetic iso')
        self.tool=self.base/'extractor';self.tool.write_text('mock');self.tool.chmod(0o700)
    def mock_extract(self,args,**kwargs):
        p=Path(args[2]);(p/'default.xex').write_bytes(b'XEX2 synthetic only')
        (p/'test.dat').write_bytes(b'fixture')
    def quiet(self,f,*args,**kwargs):
        with contextlib.redirect_stdout(io.StringIO()):return f(*args,**kwargs)
    def test_named_reuse(self):
        with patch.object(t,'run',side_effect=self.mock_extract) as calls:
            p=self.quiet(t.inspect_input,self.root,self.a,self.tool)
            q=self.quiet(t.inspect_input,self.root,self.a,self.tool)
            self.assertEqual(calls.call_count,1)
        data=Path(p['input']['input_folder'])
        self.assertEqual(data.name,'Example Demo');self.assertEqual(p['input'],q['input'])
        self.assertEqual(self.quiet(t.inspect_input,self.root,data)['input']['display_title'],'Example Demo')
        self.assertEqual(len(list((self.root/'extracted').iterdir())),1)
    def test_reopen_via_aliased_workspace_parent(self):
        alias=self.base/'parent-alias'
        alias.symlink_to(self.base.resolve(),target_is_directory=True)
        root=alias/self.root.name
        with patch.object(t,'run',side_effect=self.mock_extract) as calls:
            first=self.quiet(t.inspect_input,root,self.a,self.tool)['input']
            data=Path(first['input_folder']).resolve()
            again=self.quiet(t.inspect_input,root,data)['input']
            self.assertEqual(calls.call_count,1)
        self.assertEqual(again['display_title'],'Example Demo')
        self.assertEqual(again['iso_sha256'],t.sha(self.a))
        other=self.base/'other'/data.name
        other.mkdir(parents=True)
        self.assertIsNone(e.info_for(root,other))
    def test_same_name_other_iso_distinct(self):
        b=self.base/'other';b.mkdir();iso=b/self.a.name;iso.write_bytes(b'second synthetic iso')
        with patch.object(t,'run',side_effect=self.mock_extract):
            a=self.quiet(t.inspect_input,self.root,self.a,self.tool)
            b=self.quiet(t.inspect_input,self.root,iso,self.tool)
        self.assertNotEqual(a['input']['input_folder'],b['input']['input_folder'])
        self.assertEqual(b['input']['display_title'],'Example Demo')
        self.assertEqual(len(list((self.root/'reports').glob('*-Import.json'))),2)
    def test_changed_data_no_overwrite(self):
        with patch.object(t,'run',side_effect=self.mock_extract) as calls:
            a=self.quiet(t.inspect_input,self.root,self.a,self.tool)
            folder=Path(a['input']['input_folder']);(folder/'test.dat').write_bytes(b'user edited')
            with self.assertRaisesRegex(RuntimeError,'changed'):self.quiet(t.inspect_input,self.root,self.a,self.tool)
            self.assertEqual(calls.call_count,1);self.assertEqual((folder/'test.dat').read_bytes(),b'user edited')
    def test_failed_extraction_no_final_folder(self):
        def bad(args,**kw):(Path(args[2])/'default.xex').write_bytes(b'not xex')
        with patch.object(t,'run',side_effect=bad),self.assertRaises(RuntimeError):
            self.quiet(t.inspect_input,self.root,self.a,self.tool)
        self.assertFalse(list((self.root/'extracted').iterdir()))
    def test_case_collision(self):
        (self.root/'extracted'/'example demo').mkdir()
        with patch.object(t,'run',side_effect=self.mock_extract):
            a=self.quiet(t.inspect_input,self.root,self.a,self.tool)
        self.assertTrue(Path(a['input']['input_folder']).name.startswith('Example Demo ['))
    def test_mac_command(self):
        args=m.init_argv(self.base,'--project-name --project-root --xex-path --game-root','sample',self.base/'proj',self.base/'game/default.xex')
        self.assertEqual(args[-1],self.base/'game')
        with self.assertRaisesRegex(RuntimeError,'does not advertise'):m.init_argv(self.base,'--project-name','a',self.base,self.a)
    def test_native_package_pipeline_mock(self):
        data=self.base/'Shared Demo';data.mkdir();exe=data/'default.xex';exe.write_bytes(b'XEX2 fixture only')
        fp=t.sha(exe);report=dict(input=t.scan(data),environment=dict(rexglue_sdk_usable=True,dependencies=dict(sdk=str(self.base/'sdk'))),profile=None)
        args=argparse.Namespace(trust_local_adapter=True,opt='O2',jobs=2,app_name="Example Demo",app_icon=None)
        def fake(cmd,cwd=None,log=None,capture=False):
            cmd=list(map(str,cmd))
            if 'init' in cmd and '--help' in cmd:return '--project-name --project-root --xex-path --game-root'
            if 'init' in cmd:
                (cwd/'CMakeLists.txt').write_text('synthetic fixture')
                (cwd/('studio'+fp[:16]+'_manifest.toml')).write_text('mock')
            if cmd[:2]==['cmake','--build']:
                p=Path(cmd[2]);p.mkdir();exe=p/('studio'+fp[:16]);exe.write_text('synthetic compiled fixture');exe.chmod(0o700)
            if 'vtool' in cmd:return 'platform MACOS'
            if 'otool' in cmd:return 'fixture'
            if '--find' in cmd:return '/usr/bin/clang'
            if '-framework' in cmd:
                f=Path(cmd[-1]);f.write_text('synthetic launcher');f.chmod(0o700)
            return ''
        with patch.object(m.sys,'platform','darwin'),patch.object(m.platform,'machine',return_value='arm64'),patch.object(m.shutil,'which',return_value='/mock'),patch.object(t,'run',side_effect=fake):
            self.quiet(m.build,self.root,report,args)
        folder=next((self.root/'builds').iterdir())
        r=t.read_json(folder/'Result.json');self.assertEqual(r['target'],'mac');self.assertFalse(r['mac_launch_tested'])
        app=Path(r['app']);self.assertEqual(app.name,'Example Demo.app')
        launch=plistlib.loads((app/'Contents/Resources/Launch.plist').read_bytes())
        self.assertEqual(launch['data'],str(data.resolve()));self.assertEqual(t.sha(exe),fp)
        self.assertFalse(list(folder.rglob('default.xex')))
    def test_bridge_target_boundary(self):
        with patch.object(studio.subprocess,'Popen',side_effect=RuntimeError('stop')) as proc:
            with self.assertRaisesRegex(RuntimeError,'stop'):
                studio.main(['build',str(self.base),'O2','4','','','slots','Demo','','standard','','','mac'])
            cmd=proc.call_args.args[0]
            self.assertIn('--target=mac',cmd);self.assertNotIn('--layout-slots',cmd)
if __name__=='__main__':unittest.main()
