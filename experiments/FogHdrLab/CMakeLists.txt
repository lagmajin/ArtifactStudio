find_package(Qt6 REQUIRED COMPONENTS Core Gui)

add_executable(ArtifactFogHdrLab EXCLUDE_FROM_ALL main.cpp)
target_link_libraries(ArtifactFogHdrLab PRIVATE ArtifactRender ArtifactGpuFoundation ArtifactHeightFogShader Qt6::Core Qt6::Gui)
set_target_properties(ArtifactFogHdrLab PROPERTIES
    CXX_STANDARD 23
    CXX_STANDARD_REQUIRED ON
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin/$<CONFIG>"
)

if(ARTIFACT_FRONTEND_MSVC)
    target_compile_options(ArtifactFogHdrLab PRIVATE /Zf /Zc:__cplusplus /utf-8 /WX- /wd5050 /permissive- /EHsc $<$<BOOL:${ARTIFACT_COMPILER_MSVC_CL}>:/std:c++latest> $<$<BOOL:${ARTIFACT_COMPILER_MSVC_CL}>:/experimental:module> $<$<BOOL:${ARTIFACT_COMPILER_MSVC_CL}>:/FI${CMAKE_SOURCE_DIR}/ArtifactCore/include/Compat/QtListForward.h>)
endif()

if(MSVC AND _artifact_std_ifc)
    target_compile_options(ArtifactFogHdrLab PRIVATE "/reference;std=${_artifact_std_ifc}")
endif()
