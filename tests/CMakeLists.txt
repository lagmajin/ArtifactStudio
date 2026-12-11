# Artifact Suite Test Configuration

enable_testing()

# Common test settings
find_package(Qt6 REQUIRED COMPONENTS Core Widgets)

function(artifact_add_test target_name)
    cmake_parse_arguments(AAT
        "RUN_SERIAL;DISCOVER_CASES"
        "TIMEOUT"
        "SOURCES;LIBS;LABELS;ENVIRONMENT"
        ${ARGN}
    )

    if(NOT AAT_SOURCES)
        message(FATAL_ERROR "${target_name}: SOURCES must list at least one test source")
    endif()

    add_executable(${target_name} ${AAT_SOURCES})

    target_link_libraries(${target_name}
        PRIVATE
            GTest::gtest
            GTest::gtest_main
            Qt6::Core
            Qt6::Widgets
            ${AAT_LIBS}
    )

    set_target_properties(${target_name} PROPERTIES
        CXX_STANDARD 23
        CXX_STANDARD_REQUIRED ON
    )

    if(ARTIFACT_FRONTEND_MSVC)
        target_compile_options(${target_name} PRIVATE
            $<$<BOOL:${ARTIFACT_COMPILER_MSVC_CL}>:/Zf>
            /Zc:__cplusplus
            /utf-8
            $<$<BOOL:${ARTIFACT_COMPILER_MSVC_CL}>:/MP>
            /WX- /wd5050 /permissive- /EHsc
        )
    endif()

    # Qt and other shared dependencies are not in the test's output directory,
    # so CTest would fail before main() with 0xc0000135 on Windows. Copy the
    # runtime DLL list next to the executable. CopyRuntimeDlls.cmake tolerates
    # an empty list.
    if(WIN32)
        set(_aat_runtime_dll_list
            "${CMAKE_CURRENT_BINARY_DIR}/${target_name}-runtime-$<CONFIG>.txt")
        file(GENERATE
            OUTPUT "${_aat_runtime_dll_list}"
            CONTENT "$<JOIN:$<TARGET_RUNTIME_DLLS:${target_name}>,\n>\n"
        )
        add_custom_command(TARGET ${target_name} POST_BUILD
            COMMAND "${CMAKE_COMMAND}"
                "-Ddll_list_file=${_aat_runtime_dll_list}"
                "-Ddestination=$<TARGET_FILE_DIR:${target_name}>"
                -P "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/CopyRuntimeDlls.cmake"
            VERBATIM
        )
    endif()

    # QApplication-based tests run under CTest with QT_QPA_PLATFORM=offscreen,
    # which needs the Qt offscreen platform plugin. Point Qt at the plugin
    # directory shipped by the Qt package instead of copying the DLL: several
    # targets share one output directory, and concurrent copies of the same
    # file race during a parallel build.
    set(_aat_offscreen_plugin_dir "")
    if(WIN32)
        if(NOT TARGET Qt6::QOffscreenIntegrationPlugin AND DEFINED Qt6Gui_DIR)
            find_package(Qt6QOffscreenIntegrationPlugin CONFIG QUIET
                PATHS "${Qt6Gui_DIR}" NO_DEFAULT_PATH)
        endif()
        if(TARGET Qt6::QOffscreenIntegrationPlugin)
            string(TOUPPER "${CMAKE_BUILD_TYPE}" _aat_config_upper)
            get_target_property(_aat_offscreen_location
                Qt6::QOffscreenIntegrationPlugin
                IMPORTED_LOCATION_${_aat_config_upper})
            if(NOT _aat_offscreen_location)
                get_target_property(_aat_offscreen_location
                    Qt6::QOffscreenIntegrationPlugin IMPORTED_LOCATION_RELEASE)
            endif()
            if(_aat_offscreen_location AND EXISTS "${_aat_offscreen_location}")
                get_filename_component(_aat_offscreen_plugin_dir
                    "${_aat_offscreen_location}" DIRECTORY)
            endif()
        endif()
        if(NOT _aat_offscreen_plugin_dir)
            get_property(_aat_offscreen_reported GLOBAL PROPERTY
                ARTIFACT_TEST_OFFSCREEN_PLUGIN_MISSING_REPORTED)
            if(NOT _aat_offscreen_reported)
                set_property(GLOBAL PROPERTY
                    ARTIFACT_TEST_OFFSCREEN_PLUGIN_MISSING_REPORTED TRUE)
                message(WARNING
                    "Qt6::QOffscreenIntegrationPlugin was not found. Tests that "
                    "run with QT_QPA_PLATFORM=offscreen must provide the plugin "
                    "themselves.")
            endif()
        endif()
    endif()

    set(_aat_common_test_properties)
    if(AAT_LABELS)
        # LABELS and ENVIRONMENT are list-valued properties. Escape the
        # separators so packing them into a name/value token list does not
        # split them into separate property entries.
        string(REPLACE ";" "\\;" _aat_labels "${AAT_LABELS}")
        list(APPEND _aat_common_test_properties LABELS "${_aat_labels}")
    endif()
    if(AAT_TIMEOUT)
        list(APPEND _aat_common_test_properties TIMEOUT "${AAT_TIMEOUT}")
    endif()
    if(AAT_RUN_SERIAL)
        list(APPEND _aat_common_test_properties RUN_SERIAL TRUE)
    endif()
    if(AAT_ENVIRONMENT)
        string(REPLACE ";" "\\;" _aat_environment "${AAT_ENVIRONMENT}")
        list(APPEND _aat_common_test_properties ENVIRONMENT "${_aat_environment}")
    endif()

    if(AAT_DISCOVER_CASES)
        # One CTest entry per TEST()/TEST_F() case, selectable with
        # ctest -R "<target>.<Suite>.<Case>". Only literal values can be used
        # here: gtest_discover_tests replays these properties from a generated
        # script, where target-dependent generator expressions are not
        # evaluated. Runtime DLLs sit in <exe dir>, which Windows already
        # searches, so no PATH entry is needed.
        set(_aat_discovered_properties)
        if(AAT_LABELS)
            # gtest_discover_tests() replays properties through one extra CMake
            # string layer before writing them into the generated test file, so
            # list separators need one more level of escaping than usual.
            string(REPLACE ";" "\\\\;" _aat_discovered_labels "${AAT_LABELS}")
            list(APPEND _aat_discovered_properties
                LABELS "${_aat_discovered_labels}")
        endif()
        if(AAT_ENVIRONMENT)
            string(REPLACE ";" "\\\\;" _aat_discovered_environment "${AAT_ENVIRONMENT}")
            list(APPEND _aat_discovered_properties
                ENVIRONMENT "${_aat_discovered_environment}")
        endif()
        if(AAT_TIMEOUT)
            list(APPEND _aat_discovered_properties TIMEOUT "${AAT_TIMEOUT}")
        endif()
        if(AAT_RUN_SERIAL)
            list(APPEND _aat_discovered_properties RUN_SERIAL TRUE)
        endif()
        if(_aat_offscreen_plugin_dir)
            list(APPEND _aat_discovered_properties
                ENVIRONMENT_MODIFICATION
                "QT_QPA_PLATFORM_PLUGIN_PATH=set:${_aat_offscreen_plugin_dir}")
        endif()
        include(GoogleTest)
        gtest_discover_tests(${target_name}
            TEST_PREFIX "${target_name}."
            DISCOVERY_TIMEOUT 30
            PROPERTIES ${_aat_discovered_properties}
        )
    else()
        add_test(NAME ${target_name} COMMAND ${target_name})
        # GTEST_SKIP() exits with 0, so without this CTest would report a
        # skipped run as passed. This is the same expression that
        # gtest_discover_tests() installs (CMake's GoogleTest module).
        set_tests_properties(${target_name} PROPERTIES
            SKIP_REGULAR_EXPRESSION "\\[  SKIPPED \\]")
        if(_aat_common_test_properties)
            set_tests_properties(${target_name} PROPERTIES
                ${_aat_common_test_properties})
        endif()
        set(_aat_environment_modification)
        if(WIN32)
            list(APPEND _aat_environment_modification
                "PATH=path_list_prepend:$<TARGET_FILE_DIR:${target_name}>")
        endif()
        if(_aat_offscreen_plugin_dir)
            list(APPEND _aat_environment_modification
                "QT_QPA_PLATFORM_PLUGIN_PATH=set:${_aat_offscreen_plugin_dir}")
        endif()
        if(_aat_environment_modification)
            set_tests_properties(${target_name} PROPERTIES
                ENVIRONMENT_MODIFICATION "${_aat_environment_modification}")
        endif()
    endif()
endfunction()

if(ARTIFACT_ENABLE_FBX_IMPORT_TEST)
    set(_artifact_fbx_animation_fixture "${ARTIFACT_FBX_ANIMATION_TEST_FILE}")
    if(NOT _artifact_fbx_animation_fixture)
        set(_artifact_fbx_animation_fixture "${ARTIFACT_FBX_TEST_FILE}")
    endif()
    set(_artifact_fbx_texture_fixture "${ARTIFACT_FBX_TEXTURE_TEST_FILE}")
    if(NOT _artifact_fbx_texture_fixture)
        set(_artifact_fbx_texture_fixture "${ARTIFACT_FBX_TEST_FILE}")
    endif()
    set(_artifact_fbx_base_color_fixture "${ARTIFACT_FBX_BASE_COLOR_TEST_FILE}")
    if(NOT _artifact_fbx_base_color_fixture)
        set(_artifact_fbx_base_color_fixture "${_artifact_fbx_texture_fixture}")
    endif()
    if(NOT _artifact_fbx_animation_fixture OR
       NOT _artifact_fbx_base_color_fixture OR
       NOT _artifact_fbx_texture_fixture)
        message(FATAL_ERROR
            "ARTIFACT_ENABLE_FBX_IMPORT_TEST requires animation, embedded "
            "base-color, and embedded base-color/normal FBX fixtures. Set "
            "ARTIFACT_FBX_TEST_FILE, or set ARTIFACT_FBX_ANIMATION_TEST_FILE, "
            "ARTIFACT_FBX_BASE_COLOR_TEST_FILE, and "
            "ARTIFACT_FBX_TEXTURE_TEST_FILE as needed.")
    endif()
    get_filename_component(_artifact_fbx_animation_fixture
        "${_artifact_fbx_animation_fixture}" ABSOLUTE
        BASE_DIR "${PROJECT_SOURCE_DIR}")
    get_filename_component(_artifact_fbx_texture_fixture
        "${_artifact_fbx_texture_fixture}" ABSOLUTE
        BASE_DIR "${PROJECT_SOURCE_DIR}")
    get_filename_component(_artifact_fbx_base_color_fixture
        "${_artifact_fbx_base_color_fixture}" ABSOLUTE
        BASE_DIR "${PROJECT_SOURCE_DIR}")
    set(_artifact_fbx_external_texture_fixture
        "${CMAKE_CURRENT_LIST_DIR}/fixtures/fbx-materials/external/FBX/stale-source-path.fbx")

    foreach(_artifact_fbx_fixture IN ITEMS
            _artifact_fbx_animation_fixture _artifact_fbx_base_color_fixture
            _artifact_fbx_texture_fixture)
        if(NOT EXISTS "${${_artifact_fbx_fixture}}" OR
           IS_DIRECTORY "${${_artifact_fbx_fixture}}")
            message(FATAL_ERROR
                "FBX test fixture does not exist or is not a file: "
                "${${_artifact_fbx_fixture}}")
        endif()
    endforeach()
    if(NOT EXISTS "${_artifact_fbx_external_texture_fixture}" OR
       IS_DIRECTORY "${_artifact_fbx_external_texture_fixture}")
        message(FATAL_ERROR
            "External FBX texture-path regression fixture does not exist: "
            "${_artifact_fbx_external_texture_fixture}")
    endif()

    artifact_add_test(ArtifactCoreMeshImporterFbxTest
        SOURCES
            ArtifactCore/MeshImporterFbxTest.cpp
        LIBS
            ArtifactCoreMeshImport
    )
    if(WIN32)
        add_custom_command(TARGET ArtifactCoreMeshImporterFbxTest POST_BUILD
            COMMAND "${CMAKE_COMMAND}" -E copy_if_different
                $<TARGET_RUNTIME_DLLS:ArtifactCoreMeshImporterFbxTest>
                "$<TARGET_FILE_DIR:ArtifactCoreMeshImporterFbxTest>/"
            COMMAND_EXPAND_LISTS
            VERBATIM
        )
    endif()
    set_tests_properties(ArtifactCoreMeshImporterFbxTest PROPERTIES
        LABELS "fbx;animation;textures;import;lod;core"
        TIMEOUT 120
        ENVIRONMENT
            "ARTIFACT_FBX_ANIMATION_TEST_FILE=${_artifact_fbx_animation_fixture};ARTIFACT_FBX_BASE_COLOR_TEST_FILE=${_artifact_fbx_base_color_fixture};ARTIFACT_FBX_TEXTURE_TEST_FILE=${_artifact_fbx_texture_fixture};ARTIFACT_FBX_EXTERNAL_TEXTURE_TEST_FILE=${_artifact_fbx_external_texture_fixture}"
    )
endif()

if(ARTIFACT_ENABLE_SCRIPT_LAYER_INTEGRATION_TEST)
    set(_artifact_script_layer_fixture "${ARTIFACT_SCRIPT_LAYER_TEST_FILE}")
    if(NOT _artifact_script_layer_fixture)
        set(_artifact_script_layer_fixture
            "${CMAKE_CURRENT_LIST_DIR}/fixtures/artifact-script-layer/write-target.layer-script")
    endif()
    get_filename_component(_artifact_script_layer_fixture
        "${_artifact_script_layer_fixture}" ABSOLUTE
        BASE_DIR "${PROJECT_SOURCE_DIR}")
    if(NOT EXISTS "${_artifact_script_layer_fixture}" OR
       IS_DIRECTORY "${_artifact_script_layer_fixture}")
        message(FATAL_ERROR
            "ArtifactScript layer test fixture does not exist or is not a file: "
            "${_artifact_script_layer_fixture}")
    endif()
endif()

if(ARTIFACT_ENABLE_IMAGE_IO_TEST)
    artifact_add_test(ArtifactCoreImageIoContractTest
        SOURCES
            ArtifactCore/ImageIoContractTest.cpp
        LIBS
            ArtifactCore
    )
    if(WIN32)
        file(GENERATE
            OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/ArtifactCoreImageIoContractTest-runtime-$<CONFIG>.txt"
            CONTENT "$<JOIN:$<TARGET_RUNTIME_DLLS:ArtifactCoreImageIoContractTest>,\n>\n"
        )
        add_custom_command(TARGET ArtifactCoreImageIoContractTest POST_BUILD
            COMMAND "${CMAKE_COMMAND}"
                "-Ddll_list_file=${CMAKE_CURRENT_BINARY_DIR}/ArtifactCoreImageIoContractTest-runtime-$<CONFIG>.txt"
                "-Ddestination=$<TARGET_FILE_DIR:ArtifactCoreImageIoContractTest>"
                -P "${CMAKE_CURRENT_SOURCE_DIR}/CopyRuntimeDlls.cmake"
            VERBATIM
        )
    endif()
    set_tests_properties(ArtifactCoreImageIoContractTest PROPERTIES
        LABELS "image;import;export;color;cpu;contract;core;standalone"
        TIMEOUT 60
        ENVIRONMENT "QT_QPA_PLATFORM=offscreen"
    )
endif()

# ArtifactCore tests, including the isolated MotionTracker video test.
if(ARTIFACT_BUILD_TESTS OR ARTIFACT_ENABLE_FBX_IMPORT_TEST
   OR ARTIFACT_ENABLE_TRACKING_VIDEO_TEST
   OR ARTIFACT_ENABLE_KEYING_VIDEO_TEST OR ARTIFACT_ENABLE_RAY_TRACING_TEST
   OR ARTIFACT_ENABLE_MESH_SHADER_LOD_TEST
   OR ARTIFACT_BUILD_TRANSITION_TEST)
    add_subdirectory(ArtifactCore)
endif()

# Keep the broad CPU creative-effect contract suite independently selectable
# without registering the rest of ArtifactCore's tests.
if(ARTIFACT_ENABLE_IMAGE_EFFECT_TESTS AND NOT ARTIFACT_BUILD_TESTS)
    artifact_add_test(ArtifactCoreCreativeEffectTest
        SOURCES
            "${CMAKE_CURRENT_SOURCE_DIR}/ArtifactCore/ColorVibranceEffectTest.cpp"
        LIBS
            ArtifactCoreVideo
    )
    set_tests_properties(ArtifactCoreCreativeEffectTest PROPERTIES
        LABELS "effect;image-effect;cpu;contract;core"
    )
endif()

if(ARTIFACT_BUILD_TESTS OR ARTIFACT_ENABLE_IMAGE_EFFECT_TESTS
   OR ARTIFACT_ENABLE_KEYING_EFFECT_TEST
   OR ARTIFACT_ENABLE_OFFLINE_RENDER_TEST OR ARTIFACT_ENABLE_LAYER_TEST
   OR ARTIFACT_ENABLE_SCRIPT_LAYER_INTEGRATION_TEST
   OR ARTIFACT_ENABLE_LAYER_MASK_TEST
   OR ARTIFACT_ENABLE_COMPOSITION_LAYER_MASK_GPU_TEST
   OR ARTIFACT_BUILD_EFFECT_SEQUENCE_STANDALONE_TEST
   OR ARTIFACT_BUILD_FX_STUDIO_TEST)
    add_subdirectory(Artifact)
endif()

if(ARTIFACT_BUILD_TESTS OR ARTIFACT_ENABLE_LAYER_MASK_TEST)
    # Standalone visual contract (own main(), no GTest): link the runtime
    # OBJECT library, never the Artifact executable.
    add_executable(ArtifactMaskVisualTest
        "${CMAKE_CURRENT_SOURCE_DIR}/mask_visual/MaskVisualTest.cpp"
    )
    target_link_libraries(ArtifactMaskVisualTest
        PRIVATE
            ArtifactAppRuntime
            ${OpenCV_LIBS}
    )
    target_include_directories(ArtifactMaskVisualTest PRIVATE ${OpenCV_INCLUDE_DIRS})
    set_target_properties(ArtifactMaskVisualTest PROPERTIES
        CXX_STANDARD 23
        CXX_STANDARD_REQUIRED ON
    )
    if(ARTIFACT_FRONTEND_MSVC)
        target_compile_options(ArtifactMaskVisualTest PRIVATE
            $<$<BOOL:${ARTIFACT_COMPILER_MSVC_CL}>:/Zf>
            /Zc:__cplusplus
            /utf-8
            $<$<BOOL:${ARTIFACT_COMPILER_MSVC_CL}>:/MP>
            /WX- /wd5050 /permissive- /EHsc
        )
    endif()
    add_test(NAME ArtifactMaskVisualTest
        COMMAND ArtifactMaskVisualTest "${CMAKE_BINARY_DIR}/mask-visual-output/$<CONFIG>"
    )
    set_tests_properties(ArtifactMaskVisualTest PROPERTIES
        LABELS "mask;image;cpu;visual;contract;standalone"
        RUN_SERIAL TRUE
        TIMEOUT 60
    )
endif()

# ArtifactPr tests link the ArtifactPrApp static library, so they can only be
# registered once the ArtifactPr application target is configured.
if(ARTIFACT_BUILD_PR_TESTS AND NOT TARGET ArtifactPrApp)
    message(FATAL_ERROR
        "ARTIFACT_BUILD_PR_TESTS requires ARTIFACT_BUILD_PR=ON so that the "
        "ArtifactPrApp target exists.")
endif()
if(TARGET ArtifactPrApp)
    add_subdirectory(ArtifactPr)
endif()

# ArtifactWidgets tests (later)
# add_subdirectory(ArtifactWidgets)
