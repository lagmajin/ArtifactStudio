cmake_minimum_required(VERSION 3.30)

project(Physics3DLab LANGUAGES CXX)

include(FetchContent)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# The lab is intentionally a reduced-closure project: it exercises the pinned
# CPU donor without configuring ArtifactCore, the editor, Diligent, or Qt.
set(JPH_USE_DX12 OFF CACHE BOOL "Disable donor GPU compute in the CPU trial" FORCE)
set(JPH_USE_VK OFF CACHE BOOL "Disable donor GPU compute in the CPU trial" FORCE)
set(JPH_USE_MTL OFF CACHE BOOL "Disable donor GPU compute in the CPU trial" FORCE)
set(JPH_USE_CPU_COMPUTE OFF CACHE BOOL "Rigid-body trial does not use GPU compute" FORCE)
set(TARGET_UNIT_TESTS OFF CACHE BOOL "Only build the isolated lab target" FORCE)
set(TARGET_HELLO_WORLD OFF CACHE BOOL "Only build the isolated lab target" FORCE)
set(TARGET_PERFORMANCE_TEST OFF CACHE BOOL "Only build the isolated lab target" FORCE)
set(TARGET_SAMPLES OFF CACHE BOOL "Only build the isolated lab target" FORCE)
set(TARGET_VIEWER OFF CACHE BOOL "Only build the isolated lab target" FORCE)
set(CROSS_PLATFORM_DETERMINISTIC ON CACHE BOOL "Prefer repeatable physics trials" FORCE)
set(INTERPROCEDURAL_OPTIMIZATION OFF CACHE BOOL "Keep the Debug trial configuration simple" FORCE)
set(GENERATE_DEBUG_SYMBOLS ON CACHE BOOL "Retain symbols for trial diagnostics" FORCE)
set(DISABLE_CUSTOM_ALLOCATOR OFF CACHE BOOL "Keep Jolt allocator hooks available for later profiling" FORCE)
set(USE_STATIC_MSVC_RUNTIME_LIBRARY OFF CACHE BOOL "Match the repository dynamic MSVC runtime" FORCE)

FetchContent_Declare(
    JoltPhysics
    GIT_REPOSITORY https://github.com/jrouwe/JoltPhysics.git
    GIT_TAG v5.7.0
    GIT_SHALLOW TRUE
    SOURCE_SUBDIR Build
)
FetchContent_MakeAvailable(JoltPhysics)

add_executable(Physics3DLabRunner src/Physics3DLab.cpp)
target_link_libraries(Physics3DLabRunner PRIVATE Jolt)

enable_testing()

add_test(NAME Physics3DLab.Freefall
    COMMAND Physics3DLabRunner --scenario freefall --hz 60 --collision-steps 1 --steps 60
        --output "${CMAKE_CURRENT_BINARY_DIR}/captures/freefall.csv")
add_test(NAME Physics3DLab.Drop
    COMMAND Physics3DLabRunner --scenario drop --hz 60 --collision-steps 1 --steps 240
        --output "${CMAKE_CURRENT_BINARY_DIR}/captures/drop.csv")
add_test(NAME Physics3DLab.Stack
    COMMAND Physics3DLabRunner --scenario stack --hz 60 --collision-steps 2 --bodies 12 --steps 240
        --output "${CMAKE_CURRENT_BINARY_DIR}/captures/stack.csv")
add_test(NAME Physics3DLab.CCD
    COMMAND Physics3DLabRunner --scenario ccd --hz 30 --collision-steps 2 --steps 30
        --output "${CMAKE_CURRENT_BINARY_DIR}/captures/ccd.csv")
add_test(NAME Physics3DLab.Stress
    COMMAND Physics3DLabRunner --scenario stress --hz 60 --collision-steps 2 --bodies 64 --steps 240
        --output "${CMAKE_CURRENT_BINARY_DIR}/captures/stress.csv")
add_test(NAME Physics3DLab.Lifecycle
    COMMAND Physics3DLabRunner --scenario stress --hz 60 --collision-steps 2 --bodies 64 --steps 240
        --recreate-count 5 --output "${CMAKE_CURRENT_BINARY_DIR}/captures/lifecycle.csv")

set_tests_properties(
    Physics3DLab.Drop
    Physics3DLab.Freefall
    Physics3DLab.Stack
    Physics3DLab.CCD
    Physics3DLab.Stress
    Physics3DLab.Lifecycle
    PROPERTIES LABELS "physics;3d;headless" TIMEOUT 120
)
