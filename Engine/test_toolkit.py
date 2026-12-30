"""Synthetic fixtures only. No commercial title, toolchain downloads or iOS compilation."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import plistlib
import shutil
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import toolkit as t

class ToolTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.root=self.base/"workspace"
        self.source=self.base/"input"
        self.source.mkdir()
        (self.source/"default.xex").write_bytes(b"XEX2"+b"synthetic test fixture; not an executable")
        (self.source/"data").mkdir()
        (self.source/"data/example.bin").write_bytes(b"fixture")
        (self.source/"$SystemUpdate").mkdir()
        (self.source/"$SystemUpdate/update.bin").write_bytes(b"ignored")
        self.fp=t.sha(self.source/"default.xex")
    def quiet(self, func, *args, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()):
            return func(*args, **kwargs)
    def test_import_and_repeat_without_duplicate(self):
        first=self.quiet(t.inspect_input,self.root,self.source)
        self.assertEqual(first["status"],"needs_setup_or_compatibility")
        self.assertEqual(first["input"]["sha256"],self.fp)
        self.assertTrue(first["input"]["system_update_excluded"])
        self.assertEqual(first["input"]["top_level_data"],["data","default.xex"])
        self.assertFalse(first["build_attempted"])
        second=self.quiet(t.inspect_input,self.root,self.source)
        self.assertEqual(first["profile"],second["profile"])
        self.assertEqual(len(t.profile_files(self.root)),1)
        self.assertTrue((self.root/"reports"/(self.fp[:12]+"-Import.json")).is_file())
        self.assertEqual(list((self.root/"builds").iterdir()),[])
    def test_other_xex_requires_manual_support(self):
        (self.source/"extra.xex").write_bytes(b"XEX2fixture")
        p=self.quiet(t.inspect_input,self.root,self.source)
        self.assertEqual(p["input"]["other_executables"],["extra.xex"])
        self.assertIsNone(p["profile"])
        self.assertFalse(t.profile_files(self.root))
    def test_bad_header(self):
        (self.source/"default.xex").write_bytes(b"NOPE")
        with self.assertRaisesRegex(RuntimeError,"XEX2"): t.scan(self.source)
    def test_bad_iso_requires_extractor(self):
        f=self.base/"sample.iso";f.touch()
        with self.assertRaisesRegex(RuntimeError,"--extractor"): t.inspect_input(self.root,f)
    def test_offline_archive_and_refuse_bad_cache(self):
        t.init(self.root)
        name="fixture.zip"
        ar=self.base/name
        ar.write_bytes(b"fictional dependency")
        c=t.sha(ar)
        p=self.quiet(t.find_archive,self.root,name,c,[self.base],True,lambda: self.fail("network forbidden"))
        self.assertEqual(p,self.root/"downloads"/name)
        self.assertEqual(t.sha(p),c)
        p.write_bytes(b"wrong")
        with self.assertRaisesRegex(RuntimeError,"checksum"): t.find_archive(self.root,name,c,[self.base],True,lambda:None)
    def test_offline_missing_does_not_download(self):
        t.init(self.root)
        with self.assertRaisesRegex(RuntimeError,"Offline"): t.find_archive(self.root,"nonexistent-example.zip","0"*64,[],True,lambda:self.fail("network forbidden"))
    def fixture_adapter(self):
        a=self.base/"adapter"
        def write(r,data="fixture"):
            p=a/r;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(data)
        write("adapter.json",json.dumps({"schema":1,"layout":"rexglue-cmake-0.13.1","id":"example",
            "title":"Original fixture","input_sha256":self.fp,"required_data":["default.xex","data"]}))
        write("host/example_manifest.toml",'''template_dir = "templates"
[project]
name = "example"
sdk_version = "0.13.1"
game_root = "input"
[entrypoint]
file_path = "input/default.xex"
out_directory_path = "generated/default"
''')
        for f in ("host/ios-app/CMakeLists.txt","host/ios-cpu/CMakeLists.txt","host/game_fixes.cpp",
          "host/renderer_options.h","host/templates/codegen/register_cpp.inja",
          "runtime/include/rex/ppc/context.h","runtime/thirdparty/sdl3/include/SDL3/SDL_main.h",
          "driver/librexgpu-xenos-metal.dylib"):
            write(f)
        for lib in t.LIBS: write("runtime/out/ios-arm64/lib"+lib+".dylib")
        write("host/input/default.xex","not for transfer")
        write("host/local/shader-store/private.cpp","not for transfer")
        write("host/ios-app/AppIcon.png.b64","not for transfer")
        write("LICENSE-fixture","example")
        return a
    def test_adapter_requires_trust_and_replaces_draft(self):
        a=self.fixture_adapter()
        self.quiet(t.inspect_input,self.root,self.source)
        with self.assertRaisesRegex(RuntimeError,"trust"): t.register(self.root,a,False)
        self.quiet(t.register,self.root,a,True)
        self.assertEqual(len(t.profile_files(self.root)),1)
        dest=self.root/"adapters/example"
        self.assertTrue((dest/"LICENSE-fixture").is_file())
        self.assertFalse((dest/"host/input").exists())
        self.assertFalse((dest/"host/local").exists())
        self.assertFalse((dest/"host/ios-app/AppIcon.png.b64").exists())
        self.assertTrue((a/"host/input/default.xex").is_file())
        self.assertEqual(t.validate_adapter(dest)["input_sha256"],self.fp)
        rep=self.quiet(t.inspect_input,self.root,self.source)
        self.assertEqual(rep["profile"]["status"],"adapter_registered")
        self.assertFalse(rep["device_tested"])
    def test_duplicate_adapter_id_refused(self):
        a=self.fixture_adapter()
        self.quiet(t.register,self.root,a,True)
        obj=t.read_json(a/"adapter.json")
        obj["input_sha256"]="1"*64
        t.write_json(a/"adapter.json",obj)
        with self.assertRaisesRegex(RuntimeError,"another executable"): t.register(self.root,a,True)
    def test_path_refusal(self):
        for bad in ("../x","/x","a/../../x","",r"a\b"):
            with self.subTest(bad=bad), self.assertRaises(RuntimeError): t.rel(bad)
    def test_fake_build_stages(self):
        self.fake_build("O1")
    def test_o2(self):
        self.fake_build("O2")
    def test_wrong_flag(self):
        with self.assertRaisesRegex(RuntimeError,"Could not confirm O2"):
            self.fake_build("O2","O1")
    def test_branded_ipa(self):
        self.fake_build('O2',branded=True)
    def test_folder_default_and_safety(self):
        self.assertEqual(t.package_title('', '/Games/Space Run'), 'Space Run')
        self.assertEqual(t.package_title('../A:B','X'),'-A-B')
        self.assertEqual(t.package_title('..','X'),'Game')
        self.assertLessEqual(len(t.package_title('🎮'*80,'X').encode()),220)
    def fake_build(self,opt,actual=None,branded=False):
        a=self.fixture_adapter()
        self.quiet(t.register,self.root,a,True)
        # The fake commands produce dummy files solely to validate orchestration and packaging.
        base_report=t.environment_report(self.root)
        base_report["ready_for_local_adapter_build"]=True
        base_report["dependencies"]["sdk"]=str(self.base/"fake-sdk")
        with patch.object(t,"environment_report",return_value=base_report):
            report=self.quiet(t.inspect_input,self.root,self.source)
        self.assertEqual(report["status"],"adapter_build_candidate")
        commands=[]
        def fake_run(cmd,cwd=None,log=None,capture=False):
            args=list(map(str,cmd));commands.append(args)
            if len(args)>1 and args[1]=="codegen":
                target=Path(cwd)/"generated/default/sources.cmake"
                target.parent.mkdir(parents=True)
                target.write_text("# fixture")
            elif args[:2]==["cmake","-S"]:
                build=Path(args[args.index("-B")+1])
                build.mkdir()
                self.assertIn("-DREXGLUE_RECOMP_OPTIMIZATION="+opt,args)
                (build/"build.ninja").write_text("build ios-cpu/CMakeFiles/example_ios_cpu.dir/generated/default/example_recomp.1.cpp.o: CXX_COMPILER__x abc.cpp\n  FLAGS = -O3 -fno-strict-aliasing -"+(actual or opt)+"\n")
            elif args[:2]==["cmake","--build"]:
                app=Path(args[2])/"example.app";fw=app/"Frameworks";fw.mkdir(parents=True)
                (app/"Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier":"org.local.x360test.example"+(".o2" if opt=="O2" else "")+".touch080rc2","CFBundleExecutable":"example"}))
                (app/"example").write_text("fixture")
                for lib in t.LIBS+["rexgpu-xenos-metal","rexapu-remoteio"]:
                    (fw/("lib"+lib+".dylib")).write_text("fixture")
            elif args[0]=='/usr/bin/sips':
                dim=int(args[2]).to_bytes(4,'big')
                Path(args[-1]).write_bytes(b'\x89PNG\r\n\x1a\n'+bytes(8)+dim*2)
            elif args[0]=="ditto" and args[1]!="-c":
                shutil.copytree(args[1],args[2])
            elif args[:2]==["ditto","-c"]:
                payload=Path(args[-2])
                with zipfile.ZipFile(args[-1],"w") as z:
                    for f in payload.rglob("*"):
                        if f.is_file(): z.write(f,"Payload/"+str(f.relative_to(payload)))
            if args[:3]==["xcrun","vtool","-show-build"]:
                return "platform IOS\nminos 26.0\nsdk 26.0"
            if args[:3]==["xcrun","otool","-L"]:
                return args[-1]+":\n  @rpath/libexample.dylib (compatibility version 1.0.0, current version 1.0.0)"
            return ""
        with patch.object(t,"run",side_effect=fake_run):
            icon=self.base/'test.png'
            icon.write_bytes(b'icon fixture')
            extra=dict(app_name='My Game',app_icon=str(icon)) if branded else {}
            self.quiet(t.compile_adapter,self.root,report,argparse.Namespace(trust_local_adapter=True,jobs=4,opt=opt,**extra))
        w=next((self.root/"builds").iterdir())
        result=t.read_json(w/"Result.json")
        self.assertEqual(result["status"],"archive-verified")
        self.assertEqual(result["minimum_ios"],"26.0")
        self.assertFalse(result["device_tested"])
        self.assertTrue(any("-DCMAKE_OSX_DEPLOYMENT_TARGET=26.0" in c for c in commands))
        if branded:
            with zipfile.ZipFile(w/'My Game.ipa') as z:
                info=plistlib.loads(z.read('Payload/example.app/Info.plist'))
                self.assertEqual(info["CFBundleDisplayName"],'My Game')
                self.assertEqual(info["CFBundleIdentifier"],'org.local.x360test.example.o2.touch080rc2')
                self.assertEqual(info["CFBundleExecutable"],'example')
                self.assertIn("CFBundleIcons~ipad",info)
                self.assertEqual(len([x for x in z.namelist() if x.endswith('.png')]),5)
            self.assertNotIn("CFBundleDisplayName",plistlib.loads((w/'build/example.app/Info.plist').read_bytes()))
            return
        self.assertTrue((w/("example-O2-TEST.ipa" if opt=="O2" else "example-TEST.ipa")).is_file())
    def test_nonportable_binary_rejected(self):
        with patch.object(t,"run",side_effect=["","platform IOS\nminos 26.0","sample:\n  /Users/old/path/lib.dylib (compatibility version 1.0.0)"]):
            with self.assertRaisesRegex(RuntimeError,"Nonportable"): t.verify_ios_binary("fixture",self.base,None)
    def test_source_recipe_registration(self):
        a=self.fixture_adapter()
        recipe=self.base/"source-recipe";recipe.mkdir()
        (recipe/"prepare.py").write_text("# fixture only")
        (recipe/"source_recipe.json").write_text(json.dumps({"schema":1,"entry":"prepare.py",
              "id":"example","input_sha256":self.fp}))
        env=t.environment_report(self.root)
        env["ready_for_local_adapter_build"]=True
        env["dependencies"]["moltenvk"]="fixture"
        for key in ("rexglue_source","xenios_source"):
            env["dependencies"][key]["revision_verified"]=True
        def fake_run(cmd,cwd=None,log=None,capture=False):
            shutil.copytree(a,Path(cmd[-1]))
            return ""
        with patch.object(t,"environment_report",return_value=env), patch.object(t,"run",side_effect=fake_run):
            with self.assertRaisesRegex(RuntimeError,"explicit trust"):
                t.install_source_adapter(self.root,recipe,False)
            self.quiet(t.install_source_adapter,self.root,recipe,True)
        self.assertEqual(t.match_profile(self.root,self.fp)[1]["status"],"adapter_registered")
    def test_setup_records_failure_stage(self):
        def fake_install(root,args,phase):
            phase("fixture stage")
            raise RuntimeError("fixture failure")
        with patch.object(t,"install_impl",side_effect=fake_install):
            with self.assertRaisesRegex(RuntimeError,"fixture failure"):
                self.quiet(t.install,self.root,argparse.Namespace())
        result=t.read_json(self.root/"reports/SetupResult.json")
        self.assertEqual(result["status"],"stopped")
        self.assertEqual(result["stage"],"fixture stage")
    def test_no_implicit_previous_cache(self):
        t.init(self.root)
        home=self.base/"home";download=home/"Downloads";download.mkdir(parents=True)
        f=download/"fixture.zip";f.write_text("fixture")
        with patch.object(t,"HOME",home):
            with self.assertRaisesRegex(RuntimeError,"Offline"):
                t.find_archive(self.root,"fixture.zip",t.sha(f),[],True,lambda:self.fail("network prohibited"))
    def test_missing_required_data(self):
        a=self.fixture_adapter()
        self.quiet(t.register,self.root,a,True)
        shutil.rmtree(self.source/"data")
        rep=self.quiet(t.inspect_input,self.root,self.source)
        self.assertTrue(any("Missing required game-data roots" in x for x in rep["blockers"]))

if __name__=="__main__":
    unittest.main()
