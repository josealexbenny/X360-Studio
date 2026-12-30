#include "StudioRendererChoice.h"
#include <cassert>
#include <initializer_list>
using namespace studio;
int main() {
    for (bool present : {false, true}) {
        for (bool metal : {false, true}) {
            for (bool vulkan : {false, true}) {
                for (bool env : {false, true}) {
                    for (bool saved : {false, true}) {
                        auto d = SelectRenderer(present,metal,vulkan,env,saved);
                        bool wantsMetal = present && (metal || !(vulkan || env || saved));
                        assert((d.renderer == Choice::Metal) == wantsMetal);
                        assert(d.origin == (!present ? Origin::MissingMetal :
                            metal ? Origin::MetalMarker : vulkan ? Origin::VulkanMarker :
                            env ? Origin::Environment : Origin::Preference));
                    }
                }
            }
        }
    }
}
