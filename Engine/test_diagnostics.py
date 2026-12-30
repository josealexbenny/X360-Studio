import tempfile,unittest
from unittest.mock import patch
from pathlib import Path
import toolkit as t, diagnostics as d, automatic, test_auto, studio

def fixture(host):
    folder=host/'ios-app'
    folder.mkdir(parents=True,exist_ok=True)
    (folder/'main.mm').write_text('''  const char* choice = std::getenv("TRIAL123_GPU");
const bool vulkan = choice && std::string(choice) == "vulkan";
settings.emplace_back("--gpu.driver=metal");
"--gpu.driver=vulkan"
AppendGraphicsPreferences(settings);
    Trial123App game;
if (game.LaunchTitle()) {''')
    (folder/'game_settings.mm').write_text('''constexpr Choice kFrameRate[] = {{"Unlimited", "0"}, {"30", "30"}, {"40", "40"}, {"45", "45"}, {"60", "60"}};
[defaults setBool:YES forKey:background_shaders::kKey];
backgroundToggle.on = YES;
  AddSettingRow(rows, @"Graphics Preset", presetControl);
AddSettingRow(rows, @"Background shader compilation", backgroundToggle);
arguments.emplace_back(std::string("--") + option.setting + "=" + choice->value);''')

class Checks(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.entry=self.base/'default.xex'
        self.entry.write_bytes(b'XEX2test')
        self.fp=t.sha(self.entry)
    def test_nested_data(self):
        (self.base/'$SystemUpdate').mkdir()
        (self.base/'$SystemUpdate/skip').touch()
        (self.base/'.DS_Store').touch()
        (self.base/'Cooked').mkdir()
        f=self.base/'Cooked/misc.tfc'
        f.write_bytes(b'abc')
        before=d.manifest(self.base,'default.xex',self.fp)
        self.assertEqual(set(before),{'Cooked/misc.tfc','default.xex'})
        f.write_bytes(b'abd')
        self.assertNotEqual(before,d.manifest(self.base,'default.xex',self.fp))
    def test_secondary_maps_to_default(self):
        other=self.base/'entry.xex'
        other.write_bytes(b'XEX2other')
        self.assertEqual(d.manifest(self.base,other.name,t.sha(other)),{other.name:t.sha(other),'default.xex':t.sha(other)})
        with self.assertRaisesRegex(RuntimeError,'changed'):d.manifest(self.base,other.name,self.fp)
    def test_link_rejected(self):
        (self.base/'alias').symlink_to(self.entry)
        with self.assertRaises(RuntimeError):d.inventory(self.base)
    def test_standard(self):
        fixture(self.base)
        d.stage(self.base,'standard')
        s=(self.base/'ios-app/game_settings.mm').read_text()
        self.assertNotIn('setBool:YES',s)
        self.assertNotIn('backgroundToggle.on = YES',s)
        self.assertIn('--gpu.driver=metal',s)
        self.assertEqual(s.count('key == "gpu.xenos.'),4)
        self.assertTrue((self.base/'ios-app/StudioProbe.h').exists())
        self.assertIn('StudioStartProbe(documents.path, settings, false)', (self.base/'ios-app/main.mm').read_text())
        self.assertIn('Renderer (Next Launch)',s)
        self.assertIn('{"25", "25"}',s)
        self.assertIn('25 FPS (experimental)',s)
        self.assertIn('#define STUDIO_RENDERER_ENV "TRIAL123_GPU"',s)
        self.assertIn('StudioHasManifest()',s)
    def test_probe(self):
        fixture(self.base)
        d.stage(self.base,'probe')
        self.assertIn('StudioRendererDecision()', (self.base/'ios-app/main.mm').read_text())
        self.assertIn('StudioStartProbe(documents.path, settings, true)', (self.base/'ios-app/main.mm').read_text())
        self.assertIn('StudioVulkan',(self.base/'ios-app/StudioProbe.h').read_text())
        self.assertIn('StudioCheck',(self.base/'ios-app/StudioProbe.h').read_text())
    def test_unexpected_host_fails_closed(self):
        fixture(self.base)
        p=self.base/'ios-app/main.mm'
        p.write_text(p.read_text()*2)
        with self.assertRaises(RuntimeError):d.stage(self.base,'probe')
        self.assertNotIn('StudioProbe',p.read_text())
    def test_cache_recheck(self):
        tr=test_auto.Trials('test_reuse')
        tr.setUp()
        self.addCleanup(tr.doCleanups)
        tr.fx.fixture_adapter()
        with patch.object(t,'run',side_effect=lambda cmd,**kw:tr.trial_fixture(cmd)):
            dst=tr.fx.quiet(automatic.prepare,tr.root,tr.rep,True)
            (dst/'driver/librexgpu-xenos-metal.dylib').write_text('changed')
            with self.assertRaisesRegex(RuntimeError,'cache changed'):tr.fx.quiet(automatic.prepare,tr.root,tr.rep,True)
    def test_probe_argument(self):
        with patch.object(studio.subprocess,'Popen',side_effect=RuntimeError('stop')) as proc:
            with self.assertRaisesRegex(RuntimeError,'stop'):
                studio.main(['trial',str(self.base),'O2','4','','','slots','Sample','','probe'])
            self.assertIn('--diagnostic=probe',proc.call_args.args[0])
