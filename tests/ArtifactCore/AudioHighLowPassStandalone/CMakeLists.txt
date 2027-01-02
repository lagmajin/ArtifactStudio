cmake_minimum_required(VERSION 3.30)

project(ArtifactCoreAudioHighLowPassStandalone LANGUAGES CXX)

find_package(Qt6 REQUIRED COMPONENTS Core)
find_package(GTest CONFIG REQUIRED)

include("${CMAKE_CURRENT_LIST_DIR}/../StandaloneTestHelpers.cmake")

set(ARTIFACT_CORE_ROOT "${CMAKE_CURRENT_LIST_DIR}/../../../ArtifactCore")

artifact_add_standalone_module_interface(AudioHighLowPassModuleInterfaces
    BASE_DIRS "${ARTIFACT_CORE_ROOT}"
    MODULES
        "${ARTIFACT_CORE_ROOT}/src/Core/ArtifactOptional.cppm"
        "${ARTIFACT_CORE_ROOT}/include/Audio/AudioSegment.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Audio/AudioEffect.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Core/ArtifactArray.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Core/ArtifactString.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Container/ContainerDebug.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Container/ContainerDebugRegistry.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Container/NamedVector.ixx"
        "${ARTIFACT_CORE_ROOT}/include/Audio/AudioFiltersEffects.ixx"
    INCLUDE_DIRS "${ARTIFACT_CORE_ROOT}/include"
    LINK_LIBS Qt6::Core
)

# The unified Audio.Effect.Filters module declares every filter effect class,
# so its interface object references all of their vtables. Link the whole
# group's implementation units even though the test targets HighLowPass.
set(_audio_filters_implementation_sources
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioBassTreble.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioDCBlocker.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioHighLowPass.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioParametricEQ.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioSpectrum.cpp"
    "${ARTIFACT_CORE_ROOT}/src/Audio/AudioTone.cpp"
)

artifact_add_standalone_module_implementation(AudioHighLowPassUnderTest
    SOURCES ${_audio_filters_implementation_sources}
    LINK_LIBS AudioHighLowPassModuleInterfaces Qt6::Core
    # include/Audio resolves the sources' relative "../Define/DllExportMacro.hpp"
    # to the real include/Define/DllExportMacro.hpp.
    INCLUDE_DIRS
        "${ARTIFACT_CORE_ROOT}/include"
        "${ARTIFACT_CORE_ROOT}/include/Audio"
)

if(MSVC)
    add_dependencies(AudioHighLowPassUnderTest AudioHighLowPassModuleInterfaces)
    if(CMAKE_GENERATOR MATCHES "^Ninja")
        # The helper disables module scanning on implementation sources;
        # re-enable it so Ninja dyndep supplies the Audio.Effect.Filters BMI.
        set_source_files_properties(${_audio_filters_implementation_sources}
            PROPERTIES CXX_SCAN_FOR_MODULES ON)
    endif()
endif()

artifact_add_standalone_gtest(ArtifactCoreAudioHighLowPassStandaloneTest
    SOURCES "${CMAKE_CURRENT_LIST_DIR}/../AudioHighLowPassStandaloneTest.cpp"
    LINK_LIBS AudioHighLowPassUnderTest AudioHighLowPassModuleInterfaces Qt6::Core
    LABELS "audio;filter;high-low-pass;cpu;contract;standalone"
)

enable_testing()
