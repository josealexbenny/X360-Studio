#pragma once
#import <Foundation/Foundation.h>
#import <dispatch/dispatch.h>
#import <CommonCrypto/CommonDigest.h>
#include <array>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include "StudioRendererChoice.h"
#ifndef STUDIO_RENDERER_ENV
#define STUDIO_RENDERER_ENV "WOLVERINE_GPU"
#endif
#include <string>
#include <vector>

// Recovery marker: selection happens at process startup.
static bool StudioMarker(NSString *name) {
  NSURL *docs = [NSFileManager.defaultManager URLsForDirectory:NSDocumentDirectory
                                                 inDomains:NSUserDomainMask].firstObject;
  BOOL directory = NO;
  return docs && [NSFileManager.defaultManager fileExistsAtPath:[docs.path stringByAppendingPathComponent:name]
                                                   isDirectory:&directory] && directory;
}

static NSString *const StudioRendererKey = @"Studio.Renderer";
static NSString *const StudioCheckKey = @"Studio.CheckNextLaunch";

static studio::Decision StudioRendererDecision() {
  NSString *metal = [NSBundle.mainBundle.privateFrameworksPath
      stringByAppendingPathComponent:@"librexgpu-xenos-metal.dylib"];
  const char *env = std::getenv(STUDIO_RENDERER_ENV);
  return studio::SelectRenderer(
      metal && [NSFileManager.defaultManager fileExistsAtPath:metal],
      StudioMarker(@"StudioMetal"), StudioMarker(@"StudioVulkan"),
      env && std::string(env) == "vulkan",
      [[NSUserDefaults.standardUserDefaults stringForKey:StudioRendererKey] isEqualToString:@"vulkan"]);
}

static NSString *StudioOrigin(studio::Origin origin) {
  switch (origin) {
    case studio::Origin::MetalMarker: return @"StudioMetal recovery folder";
    case studio::Origin::VulkanMarker: return @"StudioVulkan recovery folder";
    case studio::Origin::Environment: return @"host GPU environment override";
    case studio::Origin::MissingMetal: return @"Metal library absent";
    default: return @"saved preference (Metal by default)";
  }
}

static bool StudioHasManifest() {
  return [NSBundle.mainBundle URLForResource:@"StudioData" withExtension:@"json"] != nil;
}

static NSString *StudioDigest(NSString *path) {
  FILE *stream = std::fopen(path.fileSystemRepresentation, "rb");
  if (!stream) return nil;
  CC_SHA256_CTX ctx;
  CC_SHA256_Init(&ctx);
  std::array<unsigned char, 32768> block;
  while (size_t n = std::fread(block.data(), 1, block.size(), stream)) {
    CC_SHA256_Update(&ctx, block.data(), (CC_LONG)n);
  }
  bool failed = std::ferror(stream);
  std::fclose(stream);
  if (failed) return nil;
  unsigned char result[CC_SHA256_DIGEST_LENGTH];
  CC_SHA256_Final(result, &ctx);
  NSMutableString *hex = [NSMutableString stringWithCapacity:64];
  for (unsigned char b : result) [hex appendFormat:@"%02x", (unsigned)b];
  return hex;
}

static void StudioStartProbe(NSString *docs, const std::vector<std::string>& args, bool diagnostics) {
  NSString *requested = @"Unspecified";
  for (const auto& arg : args) {
    if (arg.rfind("--gpu.driver=", 0) == 0)
      requested = [NSString stringWithUTF8String:arg.substr(13).c_str()] ?: @"Unspecified";
  }
  if ([requested isEqualToString:@"metal"]) requested = @"Metal";
  if ([requested isEqualToString:@"vulkan"]) requested = @"Vulkan";
  NSUserDefaults *defaults = NSUserDefaults.standardUserDefaults;
  NSString *diagnostic = [docs stringByAppendingPathComponent:@"Studio-Launch.txt"];
  NSString *summary = [NSString stringWithFormat:
      @"%@\nRequested renderer = %@\nSelection source = %@\nBundle = %@\nGraphics preset = %@\nBackground shader preference (Metal) = %@\n",
      NSDate.date, requested, StudioOrigin(StudioRendererDecision().origin),
      NSBundle.mainBundle.bundleIdentifier,
      [defaults stringForKey:@"Graphics.Preset"] ?: @"default",
      [defaults boolForKey:@"Metal.BackgroundShaderCompilation"] ? @"On" : @"Off"];
  NSMutableString *performance = [NSMutableString stringWithString:summary];
  [performance appendFormat:@"Thermal state at launch (0 nominal, 1 fair, 2 serious, 3 critical) = %ld\n",
      (long)NSProcessInfo.processInfo.thermalState];
  for (const auto& arg : args) {
    if (arg.rfind("--gpu.frame_limit=", 0) == 0 ||
        arg.rfind("--gpu.resolution_scale_", 0) == 0 ||
        arg.rfind("--ui.sdl.high_pixel_density=", 0) == 0 ||
        arg.rfind("--gpu.anisotropic_override=", 0) == 0 ||
        arg.rfind("--gpu.xenos.swap_post_effect=", 0) == 0) {
      [performance appendFormat:@"Requested: %s\n", arg.c_str()];
    }
  }
  summary = performance;
  // Records arguments, not actual driver initialization. Environment/CLI can override.
  [summary writeToFile:diagnostic atomically:YES encoding:NSUTF8StringEncoding error:nil];
  if (!diagnostics) return;
  BOOL checkNext = [defaults boolForKey:StudioCheckKey];
  [defaults removeObjectForKey:StudioCheckKey];
  if (!checkNext && !StudioMarker(@"StudioCheck")) return;
  NSString *output = [docs stringByAppendingPathComponent:@"Studio-Transfer.txt"];
  [@"Checking files. Keep the app open." writeToFile:output atomically:YES encoding:NSUTF8StringEncoding error:nil];
  dispatch_async(dispatch_get_global_queue(QOS_CLASS_UTILITY, 0), ^{
    @autoreleasepool {
      NSURL *url = [NSBundle.mainBundle URLForResource:@"StudioData" withExtension:@"json"];
      NSData *raw = url ? [NSData dataWithContentsOfURL:url] : nil;
      NSDictionary *table = raw ? [NSJSONSerialization JSONObjectWithData:raw options:0 error:nil] : nil;
      if (![table isKindOfClass:NSDictionary.class] || !table[@"default.xex"]) {
        [@"INCOMPLETE - missing manifest" writeToFile:output atomically:YES encoding:NSUTF8StringEncoding error:nil];
        return;
      }
      NSString *base = [[docs stringByAppendingPathComponent:@"game"] stringByResolvingSymlinksInPath];
      NSString *prefix = [base stringByAppendingString:@"/"];
      NSUInteger checked = 0, bad = 0;
      NSMutableString *examples = [NSMutableString string];
      for (NSString *key in table) {
        @autoreleasepool {
          NSString *path = [[base stringByAppendingPathComponent:key] stringByResolvingSymlinksInPath];
          NSString *hash = [path hasPrefix:prefix] ? StudioDigest(path) : nil;
          if (!hash || ![hash isEqual:table[key]]) {
            ++bad;
            if (bad <= 15) [examples appendFormat:@"%@  %@\n",hash ? @"Mismatch" : @"Missing or unreadable",key];
          }
          if (++checked % 250 == 0) {
            NSString *progress = [NSString stringWithFormat:@"Checking %lu / %lu", (unsigned long)checked, (unsigned long)table.count];
            [progress writeToFile:output atomically:YES encoding:NSUTF8StringEncoding error:nil];
          }
        }
      }
      NSString *report = [NSString stringWithFormat:@"%@\n%@  Expected files checked = %lu  Issues = %lu\n%@",
                          summary, bad ? @"FAIL" : @"MATCH", (unsigned long)checked, (unsigned long)bad, examples];
      [report writeToFile:output atomically:YES encoding:NSUTF8StringEncoding error:nil];
    }
  });
}
