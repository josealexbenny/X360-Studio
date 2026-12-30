"""Optional early compile check of the touch view against Apple's real headers, without a game."""
from pathlib import Path
import subprocess
def source():
    engine=Path(__file__).parent/'Engine'
    s=(engine/'Touch.inc').read_text().replace('__PAGE__',(engine/'Touch.html').read_text()).replace('__PROFILE__','').replace('__IDENTITY__','probe')
    # This probe supplies the controller constants normally declared by the host and SDL.
    return '''#import <UIKit/UIKit.h>
#include <cmath>
enum : int { SDL_GAMEPAD_BUTTON_SOUTH, SDL_GAMEPAD_BUTTON_EAST, SDL_GAMEPAD_BUTTON_WEST,
SDL_GAMEPAD_BUTTON_NORTH, SDL_GAMEPAD_BUTTON_LEFT_SHOULDER, SDL_GAMEPAD_BUTTON_RIGHT_SHOULDER,
SDL_GAMEPAD_BUTTON_LEFT_STICK, SDL_GAMEPAD_BUTTON_RIGHT_STICK, SDL_GAMEPAD_BUTTON_DPAD_UP,
SDL_GAMEPAD_BUTTON_DPAD_DOWN, SDL_GAMEPAD_BUTTON_DPAD_LEFT, SDL_GAMEPAD_BUTTON_DPAD_RIGHT,
SDL_GAMEPAD_BUTTON_BACK, SDL_GAMEPAD_BUTTON_START, kLeftTrigger, kRightTrigger,
SDL_GAMEPAD_AXIS_LEFTX, SDL_GAMEPAD_AXIS_RIGHTX };
''' +s

if __name__=='__main__':
    sdk=subprocess.check_output(['/usr/bin/xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
    subprocess.run(['/usr/bin/xcrun','--sdk','iphoneos','clang++','-x','objective-c++','-std=c++23','-fobjc-arc','-fblocks','-target','arm64-apple-ios26.0','-isysroot',sdk,'-fsyntax-only','-'],input=source().encode(),check=True)
    print('PASS - Apple SDK parsed the Studio Touch view. Host linking and device behavior still need a real game build.')
