if(NOT WIN32 OR NOT MSVC)
    message(FATAL_ERROR "The Agility SDK neural irradiance lab currently requires Windows and MSVC")
endif()

set(_niv_agility_include "${ARTIFACT_NIV_AGILITY_SDK_DIR}/build/native/include")
set(_niv_agility_runtime "${ARTIFACT_NIV_AGILITY_SDK_DIR}/build/native/bin/x64/D3D12Core.dll")
set(_niv_dxc_bin "${ARTIFACT_NIV_DXC_DIR}/build/native/bin/x64")
set(_niv_dxc_exe "${_niv_dxc_bin}/dxc.exe")
set(_niv_dxc_include "${ARTIFACT_NIV_DXC_DIR}/build/native/include/hlsl")

foreach(_niv_required_path IN ITEMS
        "${_niv_agility_include}/d3d12.h"
        "${_niv_agility_runtime}"
        "${_niv_dxc_exe}"
        "${_niv_dxc_include}/dx/linalg.h")
    if(NOT EXISTS "${_niv_required_path}")
        message(FATAL_ERROR "Neural irradiance lab prerequisite not found: ${_niv_required_path}")
    endif()
endforeach()

set(_niv_shader_output "${CMAKE_CURRENT_BINARY_DIR}/niv_linalg_smoke.dxil")
add_custom_command(
    OUTPUT "${_niv_shader_output}"
    COMMAND "${_niv_dxc_exe}"
        -HV 2021
        -T cs_6_10
        -E main
        -I "${_niv_dxc_include}"
        "${CMAKE_CURRENT_SOURCE_DIR}/niv_linalg_smoke.hlsl"
        -Fo "${_niv_shader_output}"
    DEPENDS
        "${CMAKE_CURRENT_SOURCE_DIR}/niv_linalg_smoke.hlsl"
        "${_niv_dxc_include}/dx/linalg.h"
    VERBATIM
)
add_custom_target(NeuralIrradianceLinalgShaderCompile DEPENDS "${_niv_shader_output}")

add_executable(NeuralIrradianceAgilityProbe d3d12_agility_probe.cpp)
add_dependencies(NeuralIrradianceAgilityProbe NeuralIrradianceLinalgShaderCompile)
target_include_directories(NeuralIrradianceAgilityProbe SYSTEM BEFORE PRIVATE
    "${_niv_agility_include}")
target_include_directories(NeuralIrradianceAgilityProbe PRIVATE
    "${CMAKE_SOURCE_DIR}/libs/DiligentEngine")
target_compile_definitions(NeuralIrradianceAgilityProbe PRIVATE
    WIN32_LEAN_AND_MEAN
    NOMINMAX
    PLATFORM_WIN32
    _WIN32_WINNT=0x0A00
)
target_link_libraries(NeuralIrradianceAgilityProbe PRIVATE
    Diligent-GraphicsEngineD3D12-static
    dxgi
    version
)
set_target_properties(NeuralIrradianceAgilityProbe PROPERTIES
    CXX_STANDARD 23
    CXX_STANDARD_REQUIRED ON
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/bin/$<CONFIG>"
)
add_custom_command(TARGET NeuralIrradianceAgilityProbe POST_BUILD
    COMMAND "${CMAKE_COMMAND}" -E copy_if_different
        "${_niv_agility_runtime}" "$<TARGET_FILE_DIR:NeuralIrradianceAgilityProbe>/D3D12Core.dll"
    COMMAND "${CMAKE_COMMAND}" -E copy_if_different
        "${_niv_dxc_bin}/dxcompiler.dll" "$<TARGET_FILE_DIR:NeuralIrradianceAgilityProbe>/dxcompiler.dll"
    COMMAND "${CMAKE_COMMAND}" -E copy_if_different
        "${_niv_dxc_bin}/dxil.dll" "$<TARGET_FILE_DIR:NeuralIrradianceAgilityProbe>/dxil.dll"
    VERBATIM
)
