#pragma once

#include <cstddef>

namespace effect_test {

// The fixture is indexed as RGBA. ImageF32x4_RGBA stores BGRA even when
// the input descriptor specifies RGBA (IMAGE_CHANNEL_ORDER_CONTRACT).
inline float rgbaChannel(const float* bgra, std::size_t channel)
{
    constexpr std::size_t offsets[] = {2, 1, 0, 3};
    return bgra[channel - channel % 4 + offsets[channel % 4]];
}

template<class Descriptor>
Descriptor storedDescriptor(Descriptor input)
{
    input.channelOrder = decltype(input.channelOrder)::BGRA;
    return input;
}

} // namespace effect_test
