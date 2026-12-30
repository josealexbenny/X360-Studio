import base64,copy,json,tempfile,unittest
from pathlib import Path
import layouts

def example():
    return dict(format='X360Touch1',active=1,wheel=True,sensitivity=1.2,slots=[
        dict(name=name,sprint=(i==0),target='RT+A',enabled=i<2,buttons={'RT':dict(size=1.2,alpha=.75,icon='pedal',pedal=True,name='Gas') } if i==1 else {})
        for i,name in enumerate(('On foot','Car','Bike','Combat'))])

class Designs(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/('a'*64+'.json')
    def test_roundtrip(self):
        obj=example();self.path.write_text(json.dumps(obj))
        self.assertEqual(json.loads(base64.b64decode(layouts.encode_design(self.path))),obj)
    def test_preview_profile(self):
        o=json.loads((Path(__file__).resolve().parent.parent/'Dante-Controls.json').read_text())
        self.path.write_text(json.dumps(o))
        self.assertEqual(json.loads(base64.b64decode(layouts.encode_design(self.path))),o)
    def test_new_invalid(self):
        for k,v in [('shape','triangle'),('hidden','true'),('letter',1),('input','Switch')]:
            o=example();o['slots'][1]['buttons']['RT'][k]=v
            self.path.write_text(json.dumps(o))
            with self.assertRaises(ValueError):layouts.encode_design(self.path)
        o=example();o['slots'][0]['right']='unknown'
        self.path.write_text(json.dumps(o))
        with self.assertRaises(ValueError):layouts.encode_design(self.path)
    def test_invalid(self):
        for k,v in [('x',1.2),('alpha',-1),('pedal','true'),('icon',123),('size',8),('name','z'*34)]:
            o=example();o['slots'][1]['buttons']['RT'][k]=v
            self.path.write_text(json.dumps(o))
            with self.assertRaises(ValueError):layouts.encode_design(self.path)
    def test_no_saved_layout(self):
        self.assertEqual(layouts.encode_design(self.path),'')
    def test_oversize(self):
        self.path.write_text('a'*65537)
        with self.assertRaises(ValueError):layouts.encode_design(self.path)
    def test_unrecognized_overlay_preserved(self):
        root=self.path.parent;ios=root/'ios-app';ios.mkdir()
        mm=ios/'game_overlay.mm';cmake=ios/'CMakeLists.txt'
        mm.write_text('custom overlay');cmake.write_text('"-framework UIKit"')
        self.assertIn('unavailable',layouts.install_slots(root,self.path))
        self.assertEqual(mm.read_text(),'custom overlay')
        self.assertNotIn('WebKit',cmake.read_text())

    def test_text_modes(self):
        obj=example()
        for mode in ['all','custom','off',True,'invalid']:
            obj['labels']=mode
            obj['slots'][1]['buttons']['RT']['icon']='fire'
            obj['slots'][1]['buttons']['A']={'icon':'handbrake'}
            self.path.write_text(json.dumps(obj))
            if mode in ('all','custom','off'):
                self.assertEqual(json.loads(base64.b64decode(layouts.encode_design(self.path))),obj)
            else:
                with self.assertRaises(ValueError):layouts.encode_design(self.path)
