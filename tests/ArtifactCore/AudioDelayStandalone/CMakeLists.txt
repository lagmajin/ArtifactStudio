cmake_minimum_required(VERSION 3.30)

project(ArtifactCoreAudioDelayStandalone LANGUAGES CXX)

find_package(Qt6 REQUIRED COMPONENTS Core)
find_package(GTest CONFIG REQUIRED)

include("${CMAKE_CURRENT_LIST_DIR}/../StandaloneTestHelpers.cmake")

set(ARTIFACT_CORE_ROOT "${CMAKE_CURRENT_LIST_DIR}/../../../ArtifactCore")

artifact_add_standalone_module_interface(AudioDelayModuleInterfaces
    BASE_DIRS "${ARTIFACT_CORE_ROOT}"
    MODULES
        "${ARTIFACT_CORE_ROOT}/src/Core/ArtifactOptional.cppm"
        "${ARTIFACT_CORE_ROOT}/include/Audio/AudioSegment.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Audio/AudioRingBuffer.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Audio/AudioEffect.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Core/ArtifactArray.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Core/ArtifactString.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Audio/AudioTimeFXEffects.ixx"
    INCLUDE_DIRS "${ARTIFACT_CORE_ROOT}/include"
    LINK_LIBS Qt6::Core
)

# The unified Audio.Effect.TimeFX module declares every time-domain effect
# class, so its interface object references all of their vtables. Link the
# whole group's implementation units even though the test targets Delay.
set(_audio_timefx_implementation_sources
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioDelay.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioPingPongDelay.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioPlateReverb.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioReverb.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioSpringReverb.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioWaveform.cpp"
)

artifact_add_standalone_module_implementation(AudioDelayUnderTest
    SOURCES ${_audio_timefx_implementation_sources}
    LINK_LIBS AudioDelayModuleInterfaces Qt6::Core
    # include/Audio resolves the sources' relative "../Define/DllExportMacro.hpp"
    # to the real include/Define/DllExportMacro.hpp.
    INCLUDE_DIRS
        "${ARTIFACT_CORE_ROOT}/include"
        "${ARTIFACT_CORE_ROOT}/include/Audio"
)

if(MSVC)
    add_dependencies(AudioDelayUnderTest AudioDelayModuleInterfaces)
    if(CMAKE_GENERATOR MATCHES "^Ninja")
        # The helper disables module scanning on implementation sources;
        # re-enable it so Ninja dyndep supplies the Audio.Effect.TimeFX BMI.
        set_source_files_properties(${_audio_timefx_implementation_sources}
            PROPERTIES CXX_SCAN_FOR_MODULES ON)
    endif()
endif()

artifact_add_standalone_gtest(ArtifactCoreAudioDelayStandaloneTest
    SOURCES "${CMAKE_CURRENT_LIST_DIR}/../AudioDelayStandaloneTest.cpp"
    LINK_LIBS AudioDelayUnderTest AudioDelayModuleInterfaces Qt6::Core
    LABELS "audio;delay;effect;cpu;contract;standalone"
)

enable_testing()
