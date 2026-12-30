#import <Cocoa/Cocoa.h>
#import <WebKit/WebKit.h>
@interface Studio : NSObject <NSApplicationDelegate,WKScriptMessageHandler,WKNavigationDelegate,NSWindowDelegate>
@property(strong) NSWindow *window;
@property(strong) NSWindow *designer;
@property(strong) WKWebView *designerWeb;
@property(copy) NSString *layoutPath;
@property(copy) NSString *iconFile;
@property(strong) WKWebView *web;
@property(strong) NSTask *task;
@property(copy) NSString *root;
@property(copy) NSString *resources;
@property(copy) NSString *python;
@end
@implementation Studio
- (void)applicationDidFinishLaunching:(NSNotification *)note {
    self.root=[NSHomeDirectory() stringByAppendingPathComponent:@"X360-Toolkit-Workspace-v02"];
    self.resources=NSBundle.mainBundle.resourcePath;
    self.python=[[NSString stringWithContentsOfFile:[self.root stringByAppendingPathComponent:@"python-path.txt"] encoding:NSUTF8StringEncoding error:nil] stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet];
    WKWebViewConfiguration *cfg=[WKWebViewConfiguration new];
    [cfg.userContentController addScriptMessageHandler:self name:@"studio"];
    cfg.websiteDataStore=WKWebsiteDataStore.nonPersistentDataStore;
    NSRect rect=NSMakeRect(0,0,MIN(1180,NSScreen.mainScreen.visibleFrame.size.width-46),MIN(810,NSScreen.mainScreen.visibleFrame.size.height-62));
    self.window=[[NSWindow alloc] initWithContentRect:rect styleMask:NSWindowStyleMaskTitled|NSWindowStyleMaskClosable|NSWindowStyleMaskMiniaturizable|NSWindowStyleMaskResizable backing:NSBackingStoreBuffered defer:NO];
    self.window.appearance=[NSAppearance appearanceNamed:NSAppearanceNameDarkAqua];
    self.window.releasedWhenClosed=NO;self.window.title=@"X360 Studio 0.8.0-rc2";
    self.window.delegate=self;self.window.contentMinSize=NSMakeSize(890,595);
    self.web=[[WKWebView alloc] initWithFrame:rect configuration:cfg];
    self.web.navigationDelegate=self;
    self.window.contentView=self.web;
    NSURL *page=[NSBundle.mainBundle URLForResource:@"studio" withExtension:@"html"];
    [self.web loadFileURL:page allowingReadAccessToURL:page];
    [self.window center];[self.window makeKeyAndOrderFront:nil];
    NSMenu *menu=[NSMenu new];NSMenuItem *main=[NSMenuItem new];[menu addItem:main];main.submenu=[NSMenu new];
    [main.submenu addItemWithTitle:@"Quit X360 Studio" action:@selector(terminate:) keyEquivalent:@"q"];
    NSMenuItem *edit=[NSMenuItem new];[menu addItem:edit];edit.submenu=[[NSMenu alloc] initWithTitle:@"Edit"];
    [edit.submenu addItemWithTitle:@"Cut" action:@selector(cut:) keyEquivalent:@"x"];
    [edit.submenu addItemWithTitle:@"Paste" action:@selector(paste:) keyEquivalent:@"v"];
    [edit.submenu addItemWithTitle:@"Copy" action:@selector(copy:) keyEquivalent:@"c"];
    [edit.submenu addItemWithTitle:@"Select All" action:@selector(selectAll:) keyEquivalent:@"a"];
    NSApp.mainMenu=menu;[NSApp activateIgnoringOtherApps:YES];
}
- (void)webView:(WKWebView *)webView decidePolicyForNavigationAction:(WKNavigationAction *)a decisionHandler:(void (^)(WKNavigationActionPolicy))decide {
    NSURL *u=[NSBundle.mainBundle URLForResource:@"studio" withExtension:@"html"];
    decide([a.request.URL.path isEqual:u.path] && a.request.URL.isFileURL ? WKNavigationActionPolicyAllow:WKNavigationActionPolicyCancel);
}
- (void)chooseIcon {
    NSOpenPanel *panel=[NSOpenPanel openPanel];
    panel.allowedFileTypes=@[@"png",@"jpg",@"jpeg"];
    panel.message=@"Choose an icon. It will be cropped to a square with a dark background.";
    if([panel runModal]!=NSModalResponseOK)return;
    NSImage *image=[[NSImage alloc] initWithContentsOfURL:panel.URL];
    NSSize sz=image.size;
    if(!image.isValid||sz.width<=0||sz.height<=0){[self fail:@"Choose a valid PNG or JPEG."];return;}
    NSBitmapImageRep *bitmap=[[NSBitmapImageRep alloc] initWithBitmapDataPlanes:NULL pixelsWide:1024 pixelsHigh:1024 bitsPerSample:8 samplesPerPixel:4 hasAlpha:YES isPlanar:NO colorSpaceName:NSDeviceRGBColorSpace bytesPerRow:0 bitsPerPixel:0];
    NSGraphicsContext *ctx=bitmap?[NSGraphicsContext graphicsContextWithBitmapImageRep:bitmap]:nil;
    if(!ctx){[self fail:@"Could not create icon canvas."];return;}
    [NSGraphicsContext saveGraphicsState];
    NSGraphicsContext.currentContext=ctx;
    ctx.imageInterpolation=NSImageInterpolationHigh;
    NSRect box=NSMakeRect(0,0,1024,1024);
    [[NSColor colorWithWhite:.07 alpha:1] setFill]; NSRectFill(box);
    CGFloat side=MIN(sz.width,sz.height);
    [image drawInRect:box fromRect:NSMakeRect((sz.width-side)/2,(sz.height-side)/2,side,side) operation:NSCompositingOperationSourceOver fraction:1];
    [NSGraphicsContext restoreGraphicsState];
    NSData *png=[bitmap representationUsingType:NSBitmapImageFileTypePNG properties:@{}];
    NSString *file=[NSTemporaryDirectory() stringByAppendingPathComponent:[NSUUID.UUID.UUIDString stringByAppendingString:@".png"]];
    if(![png writeToFile:file atomically:YES]){[self fail:@"Cannot stage icon."];return;}
    if(self.iconFile)[NSFileManager.defaultManager removeItemAtPath:self.iconFile error:nil];
    self.iconFile=file;
    NSData *preview=png;
    [self send:@{@"event":@"icon",@"url":[@"data:image/png;base64," stringByAppendingString:[preview base64EncodedStringWithOptions:0]]}];
}
- (void)applicationWillTerminate:(NSNotification*)n {
    if(self.iconFile)[NSFileManager.defaultManager removeItemAtPath:self.iconFile error:nil];
}
- (void)send:(NSDictionary *)value {
    NSData *data=[NSJSONSerialization dataWithJSONObject:value options:0 error:nil];
    if(!data)return;
    NSString *json=[[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding];
    [self.web evaluateJavaScript:[NSString stringWithFormat:@"window.receive(%@)",json] completionHandler:nil];
}
- (void)fail:(NSString *)message {
    [self send:@{@"event":@"error",@"message":message}];
    [self send:@{@"event":@"done",@"code":@1}];
}
- (void)start:(NSArray *)args {
    if(!self.python.length || ![NSFileManager.defaultManager isExecutableFileAtPath:self.python]){
        [self fail:@"Python is missing. Run Engine/Fresh-Setup.command, then reopen Studio."];return;
    }
    NSTask *p=[NSTask new];self.task=p;
    p.executableURL=[NSURL fileURLWithPath:self.python];
    NSString *entry=[NSBundle.mainBundle objectForInfoDictionaryKey:@"StudioEngineFolder"];
    if(![entry isKindOfClass:NSString.class] || ![entry hasPrefix:@"Studio-0.8.0-rc2-"] || ![entry isEqualToString:entry.lastPathComponent]){
        self.task=nil;[self fail:@"Studio installation metadata is missing. Reinstall 0.8.0-rc2."];return;
    }
    NSString *engine=[[self.root stringByAppendingPathComponent:@"program"] stringByAppendingPathComponent:entry];
    NSString *script=[engine stringByAppendingPathComponent:@"studio.py"];
    if(![NSFileManager.defaultManager isReadableFileAtPath:script]){
        self.task=nil;[self fail:[NSString stringWithFormat:@"Cannot read %@. Reinstall Studio 0.8.0-rc2. Your game folder is unchanged.",script]];return;
    }
    p.arguments=[@[@"-I",@"-B",@"-u",script] arrayByAddingObjectsFromArray:args];
    p.currentDirectoryURL=[NSURL fileURLWithPath:self.root isDirectory:YES];
    NSMutableDictionary *env=[NSProcessInfo.processInfo.environment mutableCopy];
    env[@"PATH"]=@"/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin";
    p.environment=env;
    NSPipe *pipe=[NSPipe pipe];p.standardOutput=pipe;p.standardError=pipe;
    NSError *err=nil;
    if(![p launchAndReturnError:&err]){self.task=nil;[self fail:err.localizedDescription];return;}
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^{
        NSMutableData *pending=[NSMutableData data];
        while(YES){@autoreleasepool{
            NSData *part=pipe.fileHandleForReading.availableData;if(!part.length)break;
            [pending appendData:part];const unsigned char *bytes=pending.bytes;NSUInteger start=0;
            for(NSUInteger i=0;i<pending.length;i++) if(bytes[i]=='\n'){
                NSData *one=[pending subdataWithRange:NSMakeRange(start,i-start)];start=i+1;
                id obj=[NSJSONSerialization JSONObjectWithData:one options:0 error:nil];
                if(![obj isKindOfClass:NSDictionary.class])obj=@{@"event":@"log",@"lines":@[([[NSString alloc] initWithData:one encoding:NSUTF8StringEncoding]?:@"") ]};
                dispatch_async(dispatch_get_main_queue(),^{[self send:obj];});
            }
            if(start)[pending replaceBytesInRange:NSMakeRange(0,start) withBytes:NULL length:0];
        }}
        [p waitUntilExit];
        dispatch_async(dispatch_get_main_queue(),^{self.task=nil;[self send:@{@"event":@"done",@"code":@(p.terminationStatus)}];});
    });
}
- (void)design:(NSString*)fingerprint {
    if(![fingerprint isKindOfClass:NSString.class] || fingerprint.length!=64 ||
       [fingerprint rangeOfCharacterFromSet:[[NSCharacterSet characterSetWithCharactersInString:@"0123456789abcdef"] invertedSet]].location!=NSNotFound)return;
    if(self.designer.isVisible){[self.designer makeKeyAndOrderFront:nil];return;}
    NSString *dir=[self.root stringByAppendingPathComponent:@"layouts-touch1"];
    NSError *err=nil;
    if(![NSFileManager.defaultManager createDirectoryAtPath:dir withIntermediateDirectories:YES attributes:nil error:&err]){
        [self fail:err.localizedDescription];return;
    }
    self.layoutPath=[dir stringByAppendingPathComponent:[fingerprint stringByAppendingString:@".json"]];
    NSData *previous=[NSData dataWithContentsOfFile:self.layoutPath];
    NSString *b64=previous.length&&previous.length<=65536?[previous base64EncodedStringWithOptions:0]:@"";
    NSString *file=[self.resources stringByAppendingPathComponent:@"Touch-Designer.html"];
    NSString *html=[NSString stringWithContentsOfFile:file encoding:NSUTF8StringEncoding error:&err];
    if(!html){[self fail:err.localizedDescription];return;}
    NSString *init=[NSString stringWithFormat:@"<script>window.macLayout='%@';",b64];
    html=[html stringByReplacingOccurrencesOfString:@"<script>" withString:init];
    CGFloat w=MIN(1180.,MIN(NSScreen.mainScreen.visibleFrame.size.width-50,(NSScreen.mainScreen.visibleFrame.size.height-75)*1.5));
    NSRect rect=NSMakeRect(0,0,w,w/1.5);
    self.designer=[[NSWindow alloc] initWithContentRect:rect styleMask:NSWindowStyleMaskTitled|NSWindowStyleMaskResizable backing:NSBackingStoreBuffered defer:NO];
    self.designer.title=[@"Touch designer  ·  " stringByAppendingString:[fingerprint substringToIndex:12]];
    self.designer.releasedWhenClosed=NO;
    self.designer.contentMinSize=NSMakeSize(800,490);
    WKWebViewConfiguration *cfg=[WKWebViewConfiguration new];
    cfg.websiteDataStore=WKWebsiteDataStore.nonPersistentDataStore;
    [cfg.userContentController addScriptMessageHandler:self name:@"layout"];
    self.designerWeb=[[WKWebView alloc] initWithFrame:rect configuration:cfg];
    self.designer.contentView=self.designerWeb;
    [self.designerWeb loadHTMLString:html baseURL:nil];
    [self.designer center];[self.window beginSheet:self.designer completionHandler:^(NSModalResponse result){
        [self.designerWeb.configuration.userContentController removeScriptMessageHandlerForName:@"layout"];
        self.designerWeb=nil;self.designer=nil;
    }];
}
- (void)layoutMessage:(NSDictionary*)data {
    NSString *action=data[@"action"];
    if([action isEqual:@"close"]){[self.window endSheet:self.designer];return;}
    if([action isEqual:@"import"]){
        NSOpenPanel *p=[NSOpenPanel openPanel];p.canChooseDirectories=NO;p.allowsMultipleSelection=NO;
        if([p runModal]!=NSModalResponseOK)return;
        NSNumber *size=nil;[p.URL getResourceValue:&size forKey:NSURLFileSizeKey error:nil];
        NSData *json=size&&size.unsignedLongLongValue<=65536?[NSData dataWithContentsOfURL:p.URL]:nil;
        NSString *encoded=json?[json base64EncodedStringWithOptions:0]:@"";
        [self.designerWeb evaluateJavaScript:[NSString stringWithFormat:@"importB64('%@')",encoded] completionHandler:nil];return;
    }
    if(![action isEqual:@"save"]&&![action isEqual:@"export"])return;
    NSDictionary *config=data[@"config"];
    if(![config isKindOfClass:NSDictionary.class]||![config[@"format"] isEqual:@"X360Touch1"])return;
    NSData *file=[NSJSONSerialization dataWithJSONObject:config options:NSJSONWritingPrettyPrinted error:nil];
    NSString *path=self.layoutPath;
    if([action isEqual:@"export"]){
        NSSavePanel *p=[NSSavePanel savePanel];p.nameFieldStringValue=@"Touch-layout.json";
        if([p runModal]!=NSModalResponseOK)return;
        path=p.URL.path;
    }
    BOOL ok=file.length&&file.length<=65536&&[file writeToFile:path atomically:YES];
    [self.designerWeb evaluateJavaScript:ok?@"toast('Layout saved.')":@"toast('Save failed. Check the folder.')" completionHandler:nil];
}

- (void)userContentController:(WKUserContentController *)cc didReceiveScriptMessage:(WKScriptMessage *)msg {
    if(!msg.frameInfo.mainFrame || ![msg.body isKindOfClass:NSDictionary.class])return;
    NSDictionary *data=msg.body;
    if(msg.webView==self.designerWeb && [msg.name isEqual:@"layout"]){[self layoutMessage:data];return;}
    if(msg.webView!=self.web)return;
    NSString *action=data[@"action"];
    if([action isEqual:@"pickIcon"]&&!self.task){[self chooseIcon];return;}
    if([action isEqual:@"designer"]&&!self.task){[self design:data[@"fingerprint"]];return;}
    if([action isEqual:@"showData"]){
        NSString *path=data[@"path"];
        BOOL dir=NO;
        if(![path isKindOfClass:NSString.class] || !path.isAbsolutePath || ![NSFileManager.defaultManager fileExistsAtPath:path isDirectory:&dir] || !dir)return;
        NSArray *contents=[NSFileManager.defaultManager contentsOfDirectoryAtPath:path error:nil];
        for(NSString *name in contents)if([name.lowercaseString isEqual:@"default.xex"]){
            [NSWorkspace.sharedWorkspace openURL:[NSURL fileURLWithPath:path isDirectory:YES]];return;
        }
        return;
    }
    if([action isEqual:@"show"]){
        NSString *item=data[@"item"];
        if(![@[@"builds",@"reports",@"recipe-work",@"adapters",@"extracted"] containsObject:item])return;
        NSString *path=[self.root stringByAppendingPathComponent:item];
        NSString *sub=data[@"sub"];
        if([sub isKindOfClass:NSString.class] && sub.length && [sub isEqual:sub.lastPathComponent] && ![sub hasPrefix:@"."])
            path=[path stringByAppendingPathComponent:sub];
        if([NSFileManager.defaultManager fileExistsAtPath:path]){
            NSURL *folder=[NSURL fileURLWithPath:path isDirectory:YES];
            [NSWorkspace.sharedWorkspace openURL:folder];
        }return;
    }
    if(self.task)return;
    if([action isEqual:@"state"] || [action isEqual:@"doctor"]){[self start:@[action]];return;}
    NSString *path=nil;
    if([@[@"inspect",@"compare",@"recipe"] containsObject:action]){
        NSOpenPanel *panel=[NSOpenPanel openPanel];panel.canChooseDirectories=YES;panel.allowsMultipleSelection=NO;
        panel.canChooseFiles=[action isEqual:@"inspect"];
        panel.message=[action isEqual:@"inspect"]?@"Select a game folder, default.xex or ISO":([action isEqual:@"recipe"]?@"Select a reviewed source recipe folder":@"Select a previous CMake project or build folder");
        if([panel runModal]!=NSModalResponseOK){[self send:@{@"event":@"cancel"}];return;}
        path=panel.URL.path;
    }else if(([action isEqual:@"build"] || [action isEqual:@"trial"])){
        path=data[@"path"];
        if(![data[@"repair"] isKindOfClass:NSString.class] || [data[@"repair"] length]>4096 || ![data[@"repairFingerprint"] isKindOfClass:NSString.class]){[self fail:@"Invalid repair selection."];return;}
        if(![data[@"target"] isEqual:@"ios"] || ![@[@"standard",@"probe",@"single"] containsObject:data[@"diagnostic"]]){
            [self fail:@"Invalid build mode."];return;
        }
        if(![data[@"entry"] isKindOfClass:NSString.class] || ![data[@"fingerprint"] isKindOfClass:NSString.class] || ![data[@"layout"] isKindOfClass:NSString.class] || ![path isKindOfClass:NSString.class] || !path.isAbsolutePath || ![@[@"O1",@"O2"] containsObject:data[@"opt"]] || ![@[@"2",@"4",@"6",@"8"] containsObject:data[@"jobs"]]){
            [self fail:@"Invalid build selection."];return;
        }
    }else return;
    if([action isEqual:@"recipe"] || ([action isEqual:@"build"] || [action isEqual:@"trial"])){
        NSAlert *alert=[NSAlert new];alert.messageText=[action isEqual:@"recipe"]?@"Install this source recipe?":@"Run this project's registered build code?";
        alert.informativeText=[NSString stringWithFormat:@"%@\n\nProceed only with trusted code. Recipes and build scripts run with your Mac account permissions and may download dependencies.",path];
        if([action isEqual:@"trial"]){
            alert.messageText=@"Try the generic build template?";
            alert.informativeText=[NSString stringWithFormat:@"%@\n\nThis experimental build uses the bundled recipe and may download and run build scripts from tikipro7/wolverine-ios at commit 284f9e6. Only proceed if you trust the source. The selected game stays local. A build can fail or produce an app that does not launch. Existing registered adapters are kept.",path];
        }
        if([data[@"entry"] length] && ![action isEqual:@"recipe"]){
            alert.informativeText=[alert.informativeText stringByAppendingFormat:@"\n\nCompile only %@ as default.xex. A switch to any other executable may fail.",data[@"entry"]];
        }
        if([data[@"repair"] isKindOfClass:NSString.class] && [data[@"repair"] length]) alert.informativeText=[alert.informativeText stringByAppendingString:@"\n\nAn experimental function-entry override will be checked and applied to the selected executable only. Test it separately."];
        [alert addButtonWithTitle:@"Cancel"];[alert addButtonWithTitle:@"Continue"];
        if([alert runModal]!=NSAlertSecondButtonReturn){[self send:@{@"event":@"cancel"}];return;}
    }
    if(([action isEqual:@"build"] || [action isEqual:@"trial"]))[self start:@[action,path,data[@"opt"],data[@"jobs"],data[@"entry"],data[@"fingerprint"],data[@"layout"],data[@"appName"]?:@"",[data[@"customIcon"] boolValue]?(self.iconFile?:@""):@"",data[@"diagnostic"],data[@"repair"],data[@"repairFingerprint"],data[@"target"]]];
    else [self start:@[action,path]];
}
- (BOOL)windowShouldClose:(NSWindow *)sender {if(self.task){NSBeep();return NO;}return YES;}
- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication *)sender {return YES;}
- (NSApplicationTerminateReply)applicationShouldTerminate:(NSApplication *)sender {return self.task?NSTerminateCancel:NSTerminateNow;}
@end
int main(int argc,const char *argv[]){@autoreleasepool{
    NSApplication *app=NSApplication.sharedApplication;
    [app setActivationPolicy:NSApplicationActivationPolicyRegular];
    Studio *delegate=[Studio new];app.delegate=delegate;[app run];
    return 0;
}}
