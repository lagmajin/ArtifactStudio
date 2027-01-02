cmake_minimum_required(VERSION 3.30)

project(ArtifactCoreAudioChorusStandalone LANGUAGES CXX)

find_package(Qt6 REQUIRED COMPONENTS Core)
find_package(GTest CONFIG REQUIRED)

include("${CMAKE_CURRENT_LIST_DIR}/../StandaloneTestHelpers.cmake")

set(ARTIFACT_CORE_ROOT "${CMAKE_CURRENT_LIST_DIR}/../../../ArtifactCore")

artifact_add_standalone_module_interface(AudioChorusModuleInterfaces
    BASE_DIRS "${ARTIFACT_CORE_ROOT}"
    MODULES
        "${ARTIFACT_CORE_ROOT}/src/Core/ArtifactOptional.cppm"
        "${ARTIFACT_CORE_ROOT}/include/Audio/AudioSegment.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Audio/AudioEffect.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Core/ArtifactArray.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Core/ArtifactString.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Audio/AudioSpatialEffects.ixx"
    INCLUDE_DIRS "${ARTIFACT_CORE_ROOT}/include"
    LINK_LIBS Qt6::Core
)

# The unified Audio.Effect.Spatial module declares every spatial effect class,
# so its interface object references all of their vtables. Link the whole
# group's implementation units even though the test targets Chorus.
set(_audio_spatial_implementation_sources
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioChorus.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioPhaser.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioStereoMixer.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioStereoWidener.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioTremolo.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioVibrato.cpp"
)

artifact_add_standalone_module_implementation(AudioChorusUnderTest
    SOURCES ${_audio_spatial_implementation_sources}
    LINK_LIBS AudioChorusModuleInterfaces Qt6::Core
    # include/Audio resolves the sources' relative "../Define/DllExportMacro.hpp"
    # to the real include/Define/DllExportMacro.hpp.
    INCLUDE_DIRS
        "${ARTIFACT_CORE_ROOT}/include"
        "${ARTIFACT_CORE_ROOT}/include/Audio"
)

if(MSVC)
    add_dependencies(AudioChorusUnderTest AudioChorusModuleInterfaces)
    if(CMAKE_GENERATOR MATCHES "^Ninja")
        # The helper disables module scanning on implementation sources;
        # re-enable it so Ninja dyndep supplies the Audio.Effect.Spatial BMI.
        set_source_files_properties(${_audio_spatial_implementation_sources}
            PROPERTIES CXX_SCAN_FOR_MODULES ON)
    endif()
endif()

artifact_add_standalone_gtest(ArtifactCoreAudioChorusStandaloneTest
    SOURCES "${CMAKE_CURRENT_LIST_DIR}/../AudioChorusStandaloneTest.cpp"
    LINK_LIBS AudioChorusUnderTest AudioChorusModuleInterfaces Qt6::Core
    LABELS "audio;chorus;effect;cpu;contract;standalone"
)

enable_testing()
