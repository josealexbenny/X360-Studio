import unittest, tempfile, zipfile
from pathlib import Path
from audit import inspect_run, t

class TestAudit(unittest.TestCase):
    def test_archive_and_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'host/input').mkdir(parents=True)
            entry=root/'host/input/default.xex'
            entry.write_bytes(b'XEX2 fixture')
            ipa=root/'test.ipa'
            with zipfile.ZipFile(ipa,'w') as z:
                z.writestr('Payload/example.app/Frameworks/librexgpu-xenos-metal.dylib',b'fixture')
            meta=dict(fingerprint=t.sha(entry),ipa_sha256=t.sha(ipa))
            before=inspect_run(root,meta)
            self.assertEqual(before['archive'],'match')
            self.assertEqual(before['staged_executable'],'match')
            self.assertEqual(len(before['driver']),12)
            ipa.write_bytes(b'different')
            entry.write_bytes(b'new')
            after=inspect_run(root,meta)
            self.assertEqual(after['archive'],'MISMATCH')
            self.assertEqual(after['staged_executable'],'MISMATCH')
