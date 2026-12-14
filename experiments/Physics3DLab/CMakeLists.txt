cmake_minimum_required(VERSION 4.4.4)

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

# Clang 24's lifetime analyzer reports several suggestions in established
# Jolt v5.7.0 APIs and one possible pointer-lifetime issue in ConvexHullBuilder.
# Keep those suggestion groups from blocking this pinned donor build, but
# retain the pointer-lifetime diagnostic as a warning for review. Other
# diagnostics remain errors as configured by Jolt.
if(CMAKE_CXX_COMPILER_ID STREQUAL "Clang")
    target_compile_options(Jolt PRIVATE
        -Wno-lifetime-safety-intra-tu-suggestions
        -Wno-lifetime-safety-cross-tu-constructor-suggestions
        -Wno-lifetime-safety-cross-tu-suggestions
        -Wno-lifetime-safety-invalidation
        -Wno-experimental-lifetime-safety-field-origin-escape
        -Wno-error=lifetime-safety-use-after-free
    )
endif()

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
        --ccd on
        --output "${CMAKE_CURRENT_BINARY_DIR}/captures/ccd.csv")
add_test(NAME Physics3DLab.CCDDiscreteControl
    COMMAND Physics3DLabRunner --scenario ccd --hz 15 --collision-steps 1 --steps 15
        --ccd off --expect-tunnel on
        --output "${CMAKE_CURRENT_BINARY_DIR}/captures/ccd_discrete.csv")
add_test(NAME Physics3DLab.Stress
    COMMAND Physics3DLabRunner --scenario stress --hz 60 --collision-steps 2 --bodies 64 --steps 240
        --output "${CMAKE_CURRENT_BINARY_DIR}/captures/stress.csv")
add_test(NAME Physics3DLab.Lifecycle
    COMMAND Physics3DLabRunner --scenario stress --hz 60 --collision-steps 2 --bodies 64 --steps 240
        --recreate-count 5 --output "${CMAKE_CURRENT_BINARY_DIR}/captures/lifecycle.csv")
add_test(NAME Physics3DLab.BodyModes
    COMMAND Physics3DLabRunner --scenario body_modes --hz 60 --collision-steps 2 --steps 240
        --output "${CMAKE_CURRENT_BINARY_DIR}/captures/body_modes.csv")
add_test(NAME Physics3DLab.MaterialSlide
    COMMAND Physics3DLabRunner --scenario material_slide --hz 60 --collision-steps 2 --steps 240
        --friction 0.35 --restitution 0.0
        --output "${CMAKE_CURRENT_BINARY_DIR}/captures/material_slide.csv")
add_test(NAME Physics3DLab.MaterialBounce
    COMMAND Physics3DLabRunner --scenario material_bounce --hz 60 --collision-steps 2 --steps 240
        --friction 0.7 --restitution 0.3
        --output "${CMAKE_CURRENT_BINARY_DIR}/captures/material_bounce.csv")
add_test(NAME Physics3DLab.Damping
    COMMAND Physics3DLabRunner --scenario damping --hz 60 --collision-steps 2 --steps 120
        --gravity-factor 0 --linear-damping 0.1 --angular-damping 0.1
        --output "${CMAKE_CURRENT_BINARY_DIR}/captures/damping.csv")
add_test(NAME Physics3DLab.DensityImpact
    COMMAND Physics3DLabRunner --scenario density_impact --hz 60 --collision-steps 2 --steps 120
        --density 1000 --gravity-factor 0 --output "${CMAKE_CURRENT_BINARY_DIR}/captures/density_impact.csv")
add_test(NAME Physics3DLab.CollisionFilterAllowed
    COMMAND Physics3DLabRunner --scenario collision_filter --hz 60 --collision-steps 2 --steps 60
        --filter-pair on --output "${CMAKE_CURRENT_BINARY_DIR}/captures/collision_filter_allowed.csv")
add_test(NAME Physics3DLab.CollisionFilterBlocked
    COMMAND Physics3DLabRunner --scenario collision_filter --hz 60 --collision-steps 2 --steps 60
        --filter-pair off --output "${CMAKE_CURRENT_BINARY_DIR}/captures/collision_filter_blocked.csv")
add_test(NAME Physics3DLab.SensorTrigger
    COMMAND Physics3DLabRunner --scenario sensor_trigger --hz 60 --collision-steps 2 --steps 60
        --output "${CMAKE_CURRENT_BINARY_DIR}/captures/sensor_trigger.csv")
add_test(NAME Physics3DLab.FractureDrop
    COMMAND Physics3DLabRunner --scenario fracture_drop --hz 60 --collision-steps 2 --steps 240
        --fracture-seed 1 --fragments 27
        --output "${CMAKE_CURRENT_BINARY_DIR}/captures/fracture_drop.csv")
add_test(NAME Physics3DLab.FractureBurst
    COMMAND Physics3DLabRunner --scenario fracture_burst --hz 60 --collision-steps 2 --steps 240
        --fracture-seed 1 --fragments 27 --burst-speed 3
        --output "${CMAKE_CURRENT_BINARY_DIR}/captures/fracture_burst.csv")
add_test(NAME Physics3DLab.FractureStress
    COMMAND Physics3DLabRunner --scenario fracture_drop --hz 60 --collision-steps 2 --steps 240
        --fracture-seed 7 --fragments 125
        --output "${CMAKE_CURRENT_BINARY_DIR}/captures/fracture_stress.csv")

set_tests_properties(
    Physics3DLab.Drop
    Physics3DLab.Freefall
    Physics3DLab.Stack
    Physics3DLab.CCD
    Physics3DLab.Stress
    Physics3DLab.Lifecycle
    Physics3DLab.BodyModes
    Physics3DLab.MaterialSlide
    Physics3DLab.MaterialBounce
    Physics3DLab.CCDDiscreteControl
    Physics3DLab.Damping
    Physics3DLab.DensityImpact
    Physics3DLab.CollisionFilterAllowed
    Physics3DLab.CollisionFilterBlocked
    Physics3DLab.SensorTrigger
    Physics3DLab.FractureDrop
    Physics3DLab.FractureBurst
    Physics3DLab.FractureStress
    PROPERTIES LABELS "physics;3d;headless" TIMEOUT 120
)
