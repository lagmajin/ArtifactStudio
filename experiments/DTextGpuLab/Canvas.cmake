# Respect explicit presets and existing caches. Probe only for a fresh x64 tree.
set(_canvas_default off)
if(NOT DEFINED ARTIFACT_D_CANVAS AND WIN32 AND CMAKE_SIZEOF_VOID_P EQUAL 8
   AND CMAKE_CXX_COMPILER_ARCHITECTURE_ID STREQUAL "x64")
    find_program(ARTIFACT_CANVAS_LDC ldc2 HINTS "$ENV{LOCALAPPDATA}/Programs/ldc2-1.43.0-windows-x64/bin")
    find_program(ARTIFACT_CANVAS_DXC dxc HINTS "$ENV{VULKAN_SDK}/Bin")
    find_program(ARTIFACT_CANVAS_PY python)
    if(ARTIFACT_CANVAS_LDC AND ARTIFACT_CANVAS_DXC AND ARTIFACT_CANVAS_PY)
        set(_canvas_default dx)
        find_library(ARTIFACT_CANVAS_VK vulkan-1 HINTS "$ENV{VULKAN_SDK}/Lib")
        if(ARTIFACT_CANVAS_VK)
            set(_canvas_default both)
        endif()
    endif()
endif()
set(ARTIFACT_D_CANVAS "${_canvas_default}" CACHE STRING "OffscreenRenderer2D backend: off, dx, vk, both")
unset(_canvas_default)
set_property(CACHE ARTIFACT_D_CANVAS PROPERTY STRINGS off dx vk both)
if(ARTIFACT_D_CANVAS STREQUAL "off")
    return()
endif()
if(NOT WIN32 OR NOT ARTIFACT_D_CANVAS MATCHES "^(dx|vk|both)$")
    message(FATAL_ERROR "D canvas requires Windows x64 and dx, vk or both")
endif()
find_program(ARTIFACT_CANVAS_LDC ldc2 HINTS "$ENV{LOCALAPPDATA}/Programs/ldc2-1.43.0-windows-x64/bin" REQUIRED)
find_program(ARTIFACT_CANVAS_DXC dxc HINTS "$ENV{VULKAN_SDK}/Bin" REQUIRED)
find_program(ARTIFACT_CANVAS_PY python REQUIRED)
set(_lab "${CMAKE_CURRENT_LIST_DIR}")
function(artifact_add_native_canvas _api)
    set(_dir "${CMAKE_CURRENT_BINARY_DIR}/Artifact/dcanvas/${_api}")
    set(_deps canvas.d texture_upload.d canvas.hlsl particle_cull.hlsl build_canvas.py drawcommands.d compute.d resident_shaders.py
        ../../Artifact/include/Render/ViewerHelperShaders.ixx
        ../../ArtifactCore/src/Graphics/ParticleRenderer.cpp
        ${_api}.d tex${_api}.d draw${_api}.d graphics${_api}.d)
    if(_api STREQUAL "vk")
        list(APPEND _deps vkoptions.d gridvk.d drawqueuevk.d windowvk.d ../../Artifact/include/Render/ClonerGridShader.hpp
            ../../Artifact/include/Render/ThickLineShaders.ixx
            ../../ArtifactCore/src/Graphics/Shader/BasicShaders.cpp)
        find_library(ARTIFACT_CANVAS_VK vulkan-1 HINTS "$ENV{VULKAN_SDK}/Lib" REQUIRED)

    else()
        list(APPEND _deps residentdx.d native_device.d
            ../../Artifact/include/Render/ThickLineShaders.ixx
            ../../Artifact/include/Render/ClonerGridShader.hpp
            ../../ArtifactCore/src/Graphics/Shader/BasicShaders.cpp
            ../../ArtifactCore/include/Graphics/Shader/Compute/LayerBlendComputeShader.ixx
            ../../ArtifactCore/include/Layer/LayerBlend.ixx)
        set_property(SOURCE
            "${CMAKE_SOURCE_DIR}/Artifact/src/Render/DiligentDeviceManager.cpp"
            "${CMAKE_SOURCE_DIR}/Artifact/src/Render/ShaderManager.cpp"
            "${CMAKE_SOURCE_DIR}/Artifact/src/Render/ArtifactIRenderer.cpp"
            "${CMAKE_SOURCE_DIR}/Artifact/src/Render/DiligentImmediateSubmitter.cpp"
            "${CMAKE_SOURCE_DIR}/Artifact/src/Render/PrimitiveRenderer2D.cpp"
            "${CMAKE_SOURCE_DIR}/Artifact/src/Widgets/Timeline/ArtifactDiligentTimelineRenderWindow.cpp"
            TARGET_DIRECTORY ArtifactRender APPEND PROPERTY COMPILE_DEFINITIONS ARTIFACT_D_GRID_DX=1)
        option(ARTIFACT_D_ASYNC_COMPUTE "Use native D3D12 D compute queue for layer blends" OFF)
        if(ARTIFACT_D_ASYNC_COMPUTE)
            if(ARTIFACT_BUILD_COMPOSITION_PLAYBACK_STRESS_TEST)
                set_property(SOURCE "${CMAKE_SOURCE_DIR}/Artifact/src/AppMain.cpp"
                    TARGET_DIRECTORY Artifact APPEND PROPERTY COMPILE_DEFINITIONS ARTIFACT_D_PLAYBACK_PROBE=1)
            endif()
            set_property(SOURCE "${CMAKE_SOURCE_DIR}/Artifact/src/Render/ArtifactIRenderer.cpp"
                "${CMAKE_SOURCE_DIR}/Artifact/src/Render/ShaderManager.cpp"
                "${CMAKE_SOURCE_DIR}/Artifact/src/Render/DiligentImmediateSubmitter.cpp"
                "${CMAKE_SOURCE_DIR}/Artifact/src/Render/DiligentDeviceManager.cpp"
                TARGET_DIRECTORY ArtifactRender APPEND PROPERTY COMPILE_DEFINITIONS ARTIFACT_D_ASYNC_COMPUTE=1)
        endif()
        set_property(SOURCE "${CMAKE_SOURCE_DIR}/Artifact/src/Render/DiligentUploadCoordinator.cpp"
            "${CMAKE_SOURCE_DIR}/Artifact/src/Render/GPUTextureCacheManager.cpp"
            TARGET_DIRECTORY ArtifactRender APPEND PROPERTY COMPILE_DEFINITIONS ARTIFACT_D_CANVAS_DX=1)
        target_link_libraries(ArtifactRender PRIVATE d3d12 dxgi)
    endif()
    list(TRANSFORM _deps PREPEND "${_lab}/")
    add_custom_command(OUTPUT "${_dir}/canvas.obj"
        COMMAND "${ARTIFACT_CANVAS_PY}" "${_lab}/build_canvas.py" "${_api}" "${_dir}"
                "${ARTIFACT_CANVAS_LDC}" "${ARTIFACT_CANVAS_DXC}"
        DEPENDS ${_deps} VERBATIM)
    set_source_files_properties("${_dir}/canvas.obj" PROPERTIES GENERATED TRUE EXTERNAL_OBJECT TRUE)
    if(_api STREQUAL "vk")
        # Diligent also provides Vulkan dispatch symbols. Resolve direct API calls
        # inside a separate DLL against the system loader.
        add_library(ArtifactDCanvasVk SHARED "${_dir}/canvas.obj")
        target_link_options(ArtifactDCanvasVk PRIVATE /EXPORT:dg_vk_window_open /EXPORT:dg_vk_window_close /EXPORT:dg_vk_window_acquire /EXPORT:dg_vk_window_present
            /EXPORT:dg_vk_timeline_prepare /EXPORT:dg_vk_timeline_image
            /EXPORT:dg_vk_readback_open /EXPORT:dg_vk_readback_copy_state /EXPORT:dg_vk_copy_outside /EXPORT:dg_vk_readback_close /EXPORT:dg_vk_readback_sync
            /EXPORT:dg_vk_marker_create /EXPORT:dg_vk_marker_destroy /EXPORT:dg_vk_marker_signal /EXPORT:dg_vk_marker_poll
            /EXPORT:dg_vk_timeline_upload /EXPORT:dg_vk_timeline_glyph
            /EXPORT:dg_vk_timeline_open /EXPORT:dg_vk_timeline_close /EXPORT:dg_vk_timeline_begin /EXPORT:dg_vk_timeline_shapes /EXPORT:dg_vk_timeline_end
            /EXPORT:dg_vk_display_create /EXPORT:dg_vk_display_open /EXPORT:dg_vk_display_close
            /EXPORT:dg_vk_display_idle /EXPORT:dg_vk_display_resize /EXPORT:dg_vk_display_begin /EXPORT:dg_vk_display_end
            /EXPORT:dg_vk_open_graphics /EXPORT:dg_vk_canvas_devices /EXPORT:dg_vk_adapters /EXPORT:dg_vk_quad_geometry /EXPORT:dg_vk_grid_create /EXPORT:dg_vk_grid_drop
            /EXPORT:dg_vk_grid_begin /EXPORT:dg_vk_grid_dispatch /EXPORT:dg_vk_grid_end
            /EXPORT:dg_vk_lists_open /EXPORT:dg_vk_lists_begin /EXPORT:dg_vk_lists_finish
            /EXPORT:dg_vk_lists_open_shared /EXPORT:dg_vk_lists_open_native /EXPORT:dg_vk_lists_drop /EXPORT:dg_vk_direct_lists
            /EXPORT:dg_vk_gizmo_runs /EXPORT:dg_vk_primitive_init /EXPORT:dg_vk_primitive_draw_image /EXPORT:dg_vk_primitive_draws
            /EXPORT:dg_vk_cache_descriptor_writes /EXPORT:dg_vk_quad_init /EXPORT:dg_vk_quad_draws
            /EXPORT:dg_vk_projected_init /EXPORT:dg_vk_projected_write_init /EXPORT:dg_vk_card_init /EXPORT:dg_vk_card_write_init /EXPORT:dg_vk_billboard_init /EXPORT:dg_vk_masked_init /EXPORT:dg_vk_particles_init /EXPORT:dg_vk_glyph_init /EXPORT:dg_vk_atlas_init /EXPORT:dg_vk_plain_init_v2 /EXPORT:dg_vk_sprites_init
            /EXPORT:dg_vk_target_view_writes
            /EXPORT:dg_vk_sample_barriers
            /EXPORT:dg_vk_sprites_draw_layout /EXPORT:dg_vk_sprite_view_writes /EXPORT:dg_vk_sprite_draws)
        set_property(SOURCE
            "${CMAKE_SOURCE_DIR}/Artifact/src/Render/DiligentDeviceManager.cpp"
            "${CMAKE_SOURCE_DIR}/Artifact/src/Render/ShaderManager.cpp"
            "${CMAKE_SOURCE_DIR}/Artifact/src/Render/ArtifactIRenderer.cpp"
            "${CMAKE_SOURCE_DIR}/Artifact/src/Render/DiligentImmediateSubmitter.cpp"
            "${CMAKE_SOURCE_DIR}/Artifact/src/Render/PrimitiveRenderer2D.cpp"
            TARGET_DIRECTORY ArtifactRender APPEND PROPERTY COMPILE_DEFINITIONS ARTIFACT_D_GRID_VK=1)
        set_property(SOURCE
            "${CMAKE_SOURCE_DIR}/Artifact/src/Widgets/Timeline/ArtifactDiligentTimelineRenderWindow.cpp"
            TARGET_DIRECTORY ArtifactRender APPEND PROPERTY COMPILE_DEFINITIONS ARTIFACT_D_GRID_VK=1)
        set_target_properties(ArtifactDCanvasVk PROPERTIES LINKER_LANGUAGE CXX
            RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin/$<CONFIG>")
        if(ARTIFACT_D_CANVAS STREQUAL "both")
            target_link_options(ArtifactDCanvasVk PRIVATE
                /EXPORT:dg_vk_resize=dg_resize /EXPORT:dg_vk_release=dg_release
                /EXPORT:dg_vk_over=dg_over /EXPORT:dg_vk_canvas_frames=dg_canvas_frames)
        else()
            target_link_options(ArtifactDCanvasVk PRIVATE /EXPORT:dg_resize /EXPORT:dg_release
                /EXPORT:dg_over /EXPORT:dg_canvas_frames /EXPORT:dg_canvas_span /EXPORT:dg_upload_extent
                /EXPORT:dg_circle_vertices /EXPORT:dg_quad_geometry_data /EXPORT:dg_sprite_strip /EXPORT:dg_rect_matrix /EXPORT:dg_quad_indices /EXPORT:dg_quad_vertices /EXPORT:dg_encode_batch
                /EXPORT:dg_particle_stream /EXPORT:dg_glyph_instance /EXPORT:dg_projected_card /EXPORT:dg_card_matrix /EXPORT:dg_sprite_billboard /EXPORT:dg_sprite_triangle /EXPORT:dg_grid_pack /EXPORT:dg_grid_extend /EXPORT:dg_upload_plan /EXPORT:dg_upload_pack /EXPORT:dg_upload_vk
                /EXPORT:dg_upload_vk_page /EXPORT:dg_upload_vk_drop
                /EXPORT:dg_vk_commands_submit /EXPORT:dg_vk_commands_ready /EXPORT:dg_vk_commands_drain
                /EXPORT:dg_vk_commands_open /EXPORT:dg_vk_commands_drop /EXPORT:dg_vk_commands_copy
                /EXPORT:dg_vk_retire_open /EXPORT:dg_vk_retire_submit /EXPORT:dg_vk_retire_collect /EXPORT:dg_vk_retire_drop
                /EXPORT:dg_vk_image_prepare /EXPORT:dg_vk_image_drop)
        endif()
        add_dependencies(ArtifactGpuFoundation ArtifactDCanvasVk)
        target_link_libraries(ArtifactDCanvasVk PRIVATE "${ARTIFACT_CANVAS_VK}"
            libcmt libvcruntime libucrt)
        if(ARTIFACT_D_CANVAS STREQUAL "both")
            add_dependencies(ArtifactRender ArtifactDCanvasVk)
        else()
            target_link_libraries(ArtifactRender PRIVATE ArtifactDCanvasVk)
        endif()
    else()
        add_custom_target(ArtifactDCanvasObject DEPENDS "${_dir}/canvas.obj")
        # The device manager lives in the foundation library, which also has
        # consumers that do not link ArtifactRender.
        # Native device creation is also used without asynchronous compute.
        set(_owner ArtifactGpuFoundation)
        target_link_libraries(${_owner} PRIVATE d3d12 dxgi)
        add_dependencies(${_owner} ArtifactDCanvasObject)
        set_source_files_properties("${_dir}/canvas.obj" TARGET_DIRECTORY ${_owner}
            PROPERTIES GENERATED TRUE EXTERNAL_OBJECT TRUE)
        target_sources(${_owner} PRIVATE "${_dir}/canvas.obj")
    endif()
endfunction()

if(ARTIFACT_D_CANVAS STREQUAL "both")
    artifact_add_native_canvas(dx)
    artifact_add_native_canvas(vk)
    set_property(SOURCE "${CMAKE_SOURCE_DIR}/Artifact/src/Render/ArtifactOffscreenRenderer2D.cpp"
        TARGET_DIRECTORY ArtifactRender APPEND PROPERTY COMPILE_DEFINITIONS ARTIFACT_D_CANVAS_BOTH=1)
else()
    artifact_add_native_canvas("${ARTIFACT_D_CANVAS}")
endif()
set_property(SOURCE "${CMAKE_SOURCE_DIR}/Artifact/src/Render/ArtifactOffscreenRenderer2D.cpp"
    "${CMAKE_SOURCE_DIR}/Artifact/src/Render/DiligentUploadCoordinator.cpp"
    TARGET_DIRECTORY ArtifactRender APPEND PROPERTY COMPILE_DEFINITIONS ARTIFACT_D_CANVAS=1)
