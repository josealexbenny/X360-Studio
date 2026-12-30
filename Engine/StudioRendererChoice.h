#pragma once

// Pure selection policy, independently tested without the Apple SDK.
namespace studio {
enum class Choice { Metal, Vulkan };
enum class Origin { Preference, MetalMarker, VulkanMarker, Environment, MissingMetal };
struct Decision { Choice renderer; Origin origin; };

constexpr Decision SelectRenderer(bool metalAvailable, bool metalMarker,
                                  bool vulkanMarker, bool environmentVulkan,
                                  bool preferVulkan) {
    if (!metalAvailable) return {Choice::Vulkan, Origin::MissingMetal};
    if (metalMarker) return {Choice::Metal, Origin::MetalMarker};
    if (vulkanMarker) return {Choice::Vulkan, Origin::VulkanMarker};
    if (environmentVulkan) return {Choice::Vulkan, Origin::Environment};
    return {preferVulkan ? Choice::Vulkan : Choice::Metal, Origin::Preference};
}
}
