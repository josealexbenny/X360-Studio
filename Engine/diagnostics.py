"""Staged automatic hosts only. No binaries, game code or handles to the user's saves."""
from pathlib import Path
import os, re, stat
import toolkit as t

def inventory(root, entry='default.xex'):
    """Exact relative names. Skip only the update tree and common Finder metadata."""
    root=Path(root)
    t.need(root.is_dir() and not root.is_symlink(), 'Select a real game folder.')
    def fail(e): raise e
    index={}
    for base,dirs,files in os.walk(root,onerror=fail,followlinks=False):
        dirs[:] = sorted(d for d in dirs if d != '$SystemUpdate')
        for name in dirs:
            t.need(not (Path(base)/name).is_symlink(),'Linked folder in data tree')
        for name in sorted(files):
            if name=='.DS_Store' or name.startswith('._'): continue
            path=Path(base)/name
            key=path.relative_to(root).as_posix()
            t.need(stat.S_ISREG(path.lstat().st_mode), 'Linked or special input file')
            index[key]=path
    primary=[key for key in index if key.lower()=='default.xex']
    t.need(len(primary)==1,'Select the folder directly containing default.xex.')
    original=index.pop(primary[0])
    actual=original if entry==primary[0] else index.get(entry)
    t.need(actual is not None,'Selected entry missing from data folder.')
    index['default.xex']=actual
    return index

def manifest(root,entry,expected):
    index=inventory(root,entry)
    hashes={}
    for key,path in sorted(index.items()):
        hashes[key]=t.sha(path)
    t.need(hashes['default.xex']==expected,'Entry changed during data verification.')
    return hashes

def once(source,old,new):
    t.need(source.count(old)==1,'Unexpected host structure at '+old[:52]+'. No IPA produced.')
    return source.replace(old,new)

def stage(host, mode):
    folder=host/'ios-app'
    main=folder/'main.mm'
    prefs=folder/'game_settings.mm'
    if not main.exists() or not prefs.exists():
        raise RuntimeError('Automatic host files missing. Recheck the pinned host before building.')
    app=main.read_text()
    settings=prefs.read_text()
    # RC3 opt-in sustained-load experiment. The prepared RC2 template already
    # uses these exact choices; never change default preset values or GPU code.
    settings=once(settings,'{"Unlimited", "0"}, {"30", "30"}, {"40", "40"}, {"45", "45"}, {"60", "60"}',
        '{"No cap", "0"}, {"25", "25"}, {"30", "30"}, {"40", "40"}, {"45", "45"}, {"60", "60"}')

    # Metal has a separate options parser. Avoid pushing the four keys rejected on
    # this driver into the ReXGlue command line. Do not guess replacement cvars.
    settings=once(settings,'arguments.emplace_back(std::string("--") + option.setting + "=" + choice->value);',
        '''const std::string_view key(option.setting);
      if (std::find(arguments.begin(), arguments.end(), "--gpu.driver=metal") != arguments.end() &&
          (key == "gpu.xenos.readback_resolve" || key == "gpu.xenos.swap_post_effect" ||
           key == "gpu.xenos.gamma_render_target_as_unorm16" || key == "gpu.xenos.allow_invalid_fetch_constants")) {
        continue;
      }
      arguments.emplace_back(std::string("--") + option.setting + "=" + choice->value);''')
    settings=once(settings,'[defaults setBool:YES forKey:background_shaders::kKey];',
        '// Keep the independent shader switch and honor the renderer default on first launch.')
    settings=once(settings,'backgroundToggle.on = YES;', '// The graphics preset leaves shader compilation unchanged.')
    # Keep the stock driver branch and add a persistent per-app preference.
    t.need('--gpu.driver=metal' in app and '"--gpu.driver=vulkan"' in app,
           'Host lacks the expected renderer branches.')
    # The recipe renames the original host class and its environment key per title.
    envs=re.findall(r'(?m)^  const char\* choice = std::getenv\("([A-Z][A-Z0-9_]*_GPU)"\);$',app)
    t.need(len(envs)==1,'Unexpected renderer environment declaration.')
    env_key=envs[0]
    launches=re.findall(r'(?m)^    [A-Za-z_][A-Za-z0-9_]*App game;$',app)
    t.need(len(launches)==1,'Unexpected host application declaration.')
    launch=launches[0]
    include='#define STUDIO_RENDERER_ENV "'+env_key+'"\n#import "StudioProbe.h"\n'
    app=include+app
    app=once(app,'const bool vulkan = choice && std::string(choice) == "vulkan";',
             'const bool vulkan = StudioRendererDecision().renderer == studio::Choice::Vulkan;')
    app=once(app,'const char* choice = std::getenv("'+env_key+'");',
             '// StudioRendererDecision handles saved preferences and recovery overrides.')
    # Report after CLI arguments have been added, so the last explicit request is visible.
    app=once(app,launch,
             '    StudioStartProbe(documents.path, settings, '+('false' if mode=='standard' else 'true')+');\n'+launch)
    settings=include+settings
    settings=once(settings,'  AddSettingRow(rows, @"Graphics Preset", presetControl);',
        """  AddSettingRow(rows, @"Graphics Preset", presetControl);
  UILabel* studioPerfHelp = [UILabel new];
  studioPerfHelp.font = [UIFont preferredFontForTextStyle:UIFontTextStyleFootnote];
  studioPerfHelp.textColor = UIColor.secondaryLabelColor;
  studioPerfHelp.numberOfLines = 0;
  studioPerfHelp.text = @"For heat or driving frame drops: choose Low, then 25 FPS (experimental). Keep 1× render and Reduced output; restart after changes. If timing or audio suffers, return to 30 FPS.";
  [rows addArrangedSubview:studioPerfHelp];
  NSUserDefaults* studioDefaults = NSUserDefaults.standardUserDefaults;
  UISegmentedControl* studioRenderer = [[UISegmentedControl alloc] initWithItems:@[@"Metal", @"Vulkan"]];
  studioRenderer.selectedSegmentIndex =
      [[studioDefaults stringForKey:StudioRendererKey] isEqualToString:@"vulkan"] ? 1 : 0;
  [studioRenderer addAction:[UIAction actionWithHandler:^(UIAction* action) {
    NSInteger choice = ((UISegmentedControl*)action.sender).selectedSegmentIndex;
    if (choice == 0 || choice == 1)
      [NSUserDefaults.standardUserDefaults setObject:choice == 1 ? @"vulkan" : @"metal"
                                             forKey:StudioRendererKey];
  }] forControlEvents:UIControlEventValueChanged];
  AddSettingRow(rows, @"Renderer (Next Launch)", studioRenderer);
  UILabel* studioHelp = [UILabel new];
  studioHelp.font = [UIFont preferredFontForTextStyle:UIFontTextStyleFootnote];
  studioHelp.textColor = UIColor.secondaryLabelColor;
  studioHelp.numberOfLines = 0;
  studio::Decision decision = StudioRendererDecision();
  studioHelp.text = decision.origin == studio::Origin::Preference
      ? @"Metal recommended. Try Vulkan only for startup or rendering issues. Fully quit and reopen to apply. If the app stalls, create StudioMetal or StudioVulkan in Documents to recover."
      : [NSString stringWithFormat:@"Override: %@. This takes precedence over the saved choice. Remove the override and fully reopen to apply your choice.", StudioOrigin(decision.origin)];
  [rows addArrangedSubview:studioHelp];

  if (StudioHasManifest()) {
    UISwitch* checkNext = [UISwitch new];
    checkNext.on = [studioDefaults boolForKey:StudioCheckKey];
    [checkNext addAction:[UIAction actionWithHandler:^(UIAction* action) {
      [NSUserDefaults.standardUserDefaults setBool:((UISwitch*)action.sender).isOn forKey:StudioCheckKey];
    }] forControlEvents:UIControlEventValueChanged];
    AddSettingRow(rows, @"Verify data (Next Launch)", checkNext);
    UILabel* checkHelp = [UILabel new];
    checkHelp.font = [UIFont preferredFontForTextStyle:UIFontTextStyleFootnote];
    checkHelp.textColor = UIColor.secondaryLabelColor;
    checkHelp.numberOfLines = 0;
    checkHelp.text = @"One-time local file check. Keep the app open until Studio-Transfer.txt is complete. Do not benchmark during verification.";
    [rows addArrangedSubview:checkHelp];
  }""")
    settings=once(settings,'AddSettingRow(rows, @"Background shader compilation", backgroundToggle);',
             'AddSettingRow(rows, @"Background shaders (Metal)", backgroundToggle);')
    if mode!='standard':
        app=once(app,'if (game.LaunchTitle()) {',"""REXLOG_INFO("Studio diagnostic: host initialized, requesting title launch");
      if (game.LaunchTitle()) {
        REXLOG_INFO("Studio diagnostic: title launch returned success");""")
    for header in ('StudioProbe.h','StudioRendererChoice.h'):
        (folder/header).write_bytes((Path(__file__).parent/header).read_bytes())
    prefs.write_text(settings)
    main.write_text(app)
    return 'renderer selection, launch report, independent Metal shader switch, Metal preference filter'
