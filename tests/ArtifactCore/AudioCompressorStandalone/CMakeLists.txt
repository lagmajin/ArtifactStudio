cmake_minimum_required(VERSION 3.30)

project(ArtifactCoreAudioCompressorStandalone LANGUAGES CXX)

find_package(Qt6 REQUIRED COMPONENTS Core)
find_package(GTest CONFIG REQUIRED)

include("${CMAKE_CURRENT_LIST_DIR}/../StandaloneTestHelpers.cmake")

set(ARTIFACT_CORE_ROOT "${CMAKE_CURRENT_LIST_DIR}/../../../ArtifactCore")

artifact_add_standalone_module_interface(AudioCompressorModuleInterfaces
    BASE_DIRS "${ARTIFACT_CORE_ROOT}"
    MODULES
        "${ARTIFACT_CORE_ROOT}/src/Core/ArtifactOptional.cppm"
        "${ARTIFACT_CORE_ROOT}/include/Audio/AudioSegment.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Audio/AudioEffect.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Core/ArtifactArray.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Core/ArtifactString.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Audio/AudioDynamicsEffects.ixx"
    INCLUDE_DIRS "${ARTIFACT_CORE_ROOT}/include"
    LINK_LIBS Qt6::Core
)

# The unified Audio.Effect.Dynamics module declares every Dynamics effect
# class, so its interface object references all of their vtables. Link the
# whole group's implementation units even though the test targets Compressor.
set(_audio_dynamics_implementation_sources
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioBitCrusher.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioCompressor.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioDeEsser.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioExpander.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioTapeSaturation.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioTransientShaper.cpp"
)

artifact_add_standalone_module_implementation(AudioCompressorUnderTest
    SOURCES ${_audio_dynamics_implementation_sources}
    LINK_LIBS AudioCompressorModuleInterfaces Qt6::Core
    # include/Audio resolves the sources' relative "../Define/DllExportMacro.hpp"
    # to the real include/Define/DllExportMacro.hpp.
    INCLUDE_DIRS
        "${ARTIFACT_CORE_ROOT}/include"
        "${ARTIFACT_CORE_ROOT}/include/Audio"
)

if(MSVC)
    add_dependencies(AudioCompressorUnderTest AudioCompressorModuleInterfaces)
    if(CMAKE_GENERATOR MATCHES "^Ninja")
        # The helper disables module scanning on implementation sources;
        # re-enable it so Ninja dyndep supplies the Audio.Effect.Dynamics BMI.
        set_source_files_properties(${_audio_dynamics_implementation_sources}
            PROPERTIES CXX_SCAN_FOR_MODULES ON)
    endif()
endif()

artifact_add_standalone_gtest(ArtifactCoreAudioCompressorStandaloneTest
    SOURCES "${CMAKE_CURRENT_LIST_DIR}/../AudioCompressorStandaloneTest.cpp"
    LINK_LIBS AudioCompressorUnderTest AudioCompressorModuleInterfaces Qt6::Core
    LABELS "audio;compressor;effect;cpu;contract;standalone"
)

enable_testing()
