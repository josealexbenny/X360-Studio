"""Checks use generated text fixtures and a disposable Git repo. No outside services."""
import argparse,contextlib,io,json,shutil,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import automatic, toolkit as t, studio, test_auto, layouts
from template import prepare

class Selection(unittest.TestCase):
    def setUp(self):
        self.trial=test_auto.Trials('test_multiple')
        self.trial.setUp()
        self.addCleanup(self.trial.doCleanups)
        self.fx=self.trial.fx
        self.root=self.fx.root
        self.folder=self.fx.source
        self.other="data/Second entry's file.XEX"
        (self.folder/self.other).write_bytes(b'XEX2 fixture alternate')
        self.fp=t.sha(self.folder/self.other)
        self.report=self.trial.report()

    def select(self,name,fp):
        with patch.object(t,'environment_report',return_value=self.trial.env):
            return self.fx.quiet(t.inspect_input,self.root,self.folder,None,name,fp)

    def test_ui_bridge_inventory(self):
        with patch.object(studio,'root',self.root),patch.object(studio,'emit') as events:
            studio.snapshot()
            game=events.call_args.kwargs['games'][0]
            self.assertTrue(game['multi'])
            self.assertEqual(game['entries'][1]['path'],self.other)
            self.assertEqual(game['entries'][1]['sha256'],self.fp)
    def test_cli_argument_boundary(self):
        with patch.object(studio,'root',self.root),patch.object(studio.subprocess,'Popen',side_effect=RuntimeError('stop')) as p:
            with self.assertRaisesRegex(RuntimeError,'stop'):
                studio.main(['trial',str(self.folder),'O2','4',self.other,self.fp,'slots'])
            cmd=p.call_args.args[0]
            self.assertIn('--entry='+self.other,cmd)
            self.assertIn('--entry-sha='+self.fp,cmd)
            self.assertIn('--layout-slots',cmd)
            self.assertIn('--experimental',cmd)
    def test_explicit_main(self):
        picked=self.select('default.xex',self.fx.fp)
        automatic.eligible(picked)
        self.assertEqual(picked['input']['other_executables'],[self.other])
        self.assertEqual(t.read_json(self.root/'reports'/(self.fx.fp[:12]+'-Import.json')),self.report)
        self.assertTrue((self.root/'reports'/(self.fx.fp[:12]+'-Selection.json')).exists())
    def test_full_secondary_trial(self):
        self.trial.rep=self.select(self.other,self.fp)
        self.assertEqual(self.trial.rep['input']['other_executables'],['default.xex'])
        self.assertEqual(self.trial.rep['profile']['input_sha256'],self.fp)
        # Reuse the complete mocked build with the selected fingerprint.
        before=(self.folder/'default.xex').read_bytes()
        self.fx.fp=self.fp
        self.trial.test_full_trial()
        folder=next((self.root/'builds').iterdir())
        self.assertEqual(t.sha(folder/'host/input/default.xex'),self.fp)
        self.assertEqual((self.folder/'default.xex').read_bytes(),before)
        self.assertEqual(t.read_json(folder/'Result.json')['entry'],self.other)
    def test_stale_input(self):
        (self.folder/self.other).write_bytes(b'XEX2 changed')
        with self.assertRaisesRegex(RuntimeError,'changed'):self.select(self.other,self.fp)
    def test_outside_link_and_bad_header(self):
        (self.folder/'outside.xex').symlink_to(self.folder/'default.xex')
        (self.folder/'bad.xex').write_bytes(b'BAD')
        (self.folder/'$SystemUpdate/update.xex').write_bytes(b'XEX2')
        for name in ('outside.xex','bad.xex','../default.xex','/etc/passwd','$SystemUpdate/update.xex'):
            with self.subTest(name=name),self.assertRaisesRegex(RuntimeError,'available XEX2'):
                self.select(name,self.fp)
    def test_registered_primary(self):
        self.fx.quiet(t.register,self.root,self.fx.fixture_adapter(),True)
        report=self.select('default.xex',self.fx.fp)
        self.assertEqual(report['status'],'adapter_build_candidate')
        with self.assertRaises(RuntimeError):automatic.eligible(report)
    def test_incomplete_environment(self):
        self.trial.env['ready_for_local_adapter_build']=False
        with self.assertRaises(RuntimeError):automatic.eligible(self.select('default.xex',self.fx.fp))
    def test_incompatible_overlay(self):
        file=self.folder/'ios-app/game_overlay.mm'
        file.parent.mkdir()
        file.write_text('custom overlay')
        self.assertIn('unavailable',layouts.install_slots(self.folder))
        self.assertEqual(file.read_text(),'custom overlay')

class HostCache(unittest.TestCase):
    @unittest.skipUnless(shutil.which('git'),'Git missing')
    def test_local_pin_and_reuse_after_origin_removed(self):
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            base=Path(tmp);repo=base/'repo';repo.mkdir()
            def git(*args):
                return subprocess.check_output(['git',*args],cwd=repo,text=True).strip()
            git('init','-q')
            (repo/'example').write_text('fixture')
            git('add','example')
            git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','-c','commit.gpgsign=false','commit','-qm','local test')
            rev=git('rev-parse','HEAD')
            with patch.object(prepare,'HOST_REV',rev),patch.object(prepare,'HOST_URL',str(repo)):
                for name in ('a','b'):
                    work=base/name;work.mkdir()
                    source=prepare.checkout_host(work,base/'cache')
                    self.assertEqual((source/'example').read_text(),'fixture')
                    if name=='a':repo.rename(base/'offline')
