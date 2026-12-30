from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
import toolkit as core

class TestInstall(unittest.TestCase):
    def setUp(self):
        self.doc=dict(native_apple_silicon=True,ios_26_sdk_present=True,
            tools={name:'installed' for name in core.TOOL_NAMES},
            rexglue_sdk_usable=True,ready_for_local_adapter_build=True,
            dependencies=dict(moltenvk=True,graphics_base=dict(built_marker=True),
                rexglue_source=dict(revision_verified=True),xenios_source=dict(revision_verified=True)))
    def preflight(self):
        with tempfile.TemporaryDirectory() as tmp:
            report=Path(tmp)/'Doctor.json'
            self.doc['trial_issues']=core.readiness_issues(self.doc)
            report.write_text(json.dumps(self.doc))
            return subprocess.run([sys.executable,'-I','-B',str(Path(__file__).resolve().parents[1]/'verify_engine.py'),'readiness',str(report)],capture_output=True,text=True)
    def test_complete_except_extractor(self):
        self.assertEqual(core.readiness_issues(self.doc),[])
        result=self.preflight()
        self.assertEqual(result.returncode,0)
        self.assertIn('ISO extraction unavailable',result.stdout)
    def test_partial(self):
        self.doc['dependencies']['graphics_base']['built_marker']=False
        self.assertTrue(core.readiness_issues(self.doc))
        self.assertFalse(core.readiness_issues(self.doc,automatic=False))
        result=self.preflight()
        self.assertEqual(result.returncode,0)
        self.assertIn('limited functionality',result.stdout)
    def test_missing_core(self):
        self.doc['dependencies']['moltenvk']=None
        result=self.preflight()
        self.assertNotEqual(result.returncode,0)
        self.assertIn('MoltenVK',result.stdout)
    def test_bad_sdk(self):
        self.doc.update(ios_26_sdk_present=False,ready_for_local_adapter_build=False)
        self.assertNotEqual(self.preflight().returncode,0)
    def test_stale_tools(self):
        self.doc['tools']['cmake']=None
        self.assertIn('cmake',' '.join(core.readiness_issues(self.doc)))
    def test_designer_parity(self):
        root=Path(__file__).resolve().parents[1]
        self.assertEqual((root/'Touch-Designer.html').read_text(),(root/'Engine/Touch.html').read_text().replace('// SCENE',(root/'scene.js').read_text()))
