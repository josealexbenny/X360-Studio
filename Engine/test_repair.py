import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import repair as r, toolkit as t
class Repair(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.host=Path(self.tmp.name)
        self.gen=self.host/'generated/default';self.gen.mkdir(parents=True)
        self.src=self.gen/'test_recomp.1.cpp'
        self.src.write_text('DEFINE_REX_FUNC(sub_82100000) {\nloc_82100010:\n}\n')
        (self.gen/'sources.cmake').write_text('# fixture')
        (self.host/'test_manifest.toml').write_text('[entrypoint]\nfile_path="input/default.xex"\n')
        self.addr=['0x82100010']
    def test_parse(self):
        self.assertEqual(r.addresses('Call to invalid or unregistered function at guest address 0x82100010'),self.addr)
        self.assertEqual(r.addresses('0x82100010, 0x82100010'),self.addr)
        for bad in ('0x82100011','0x00000000','0x82100010; bad','pc = 0x82100010'):
            with self.assertRaises(RuntimeError):r.addresses(bad)
    def test_unknown_and_existing(self):
        for a in ('0x82100020','0x82100000'):
            with self.assertRaises(RuntimeError):r.apply(self.host,'test',self.host,None,[a])
        self.assertTrue(self.src.exists())
    def test_generate(self):
        def fake(*args,**kw):
            self.gen.mkdir(parents=True)
            (self.gen/'sources.cmake').write_text('# fixture')
            self.src.write_text('DEFINE_REX_FUNC(sub_82100010) {\n}\n')
        with patch.object(t,'run',side_effect=fake):
            self.assertEqual(r.apply(self.host,'test',self.host,None,self.addr)['addresses'],self.addr)
        self.assertEqual((self.host/'studio-repair.toml').read_text(),'[functions]\n0x82100010 = {}\n')
    def test_unresolved(self):
        def fake(*args,**kw):
            self.gen.mkdir(parents=True);(self.gen/'sources.cmake').write_text('# fixture')
        with patch.object(t,'run',side_effect=fake):
            with self.assertRaisesRegex(RuntimeError,'did not define'):r.apply(self.host,'test',self.host,None,self.addr)
    def test_profiles(self):
        a='a'*64;b='b'*64
        r.remember(self.host,a,self.addr)
        self.assertEqual(r.saved(self.host,a),self.addr)
        self.assertEqual(r.saved(self.host,b),[])
