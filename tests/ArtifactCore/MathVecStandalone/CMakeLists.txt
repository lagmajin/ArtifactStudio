cmake_minimum_required(VERSION 3.30)

project(ArtifactCoreMathVecStandalone LANGUAGES CXX)

find_package(Qt6 CONFIG REQUIRED COMPONENTS Core Gui)
find_package(GTest CONFIG REQUIRED)

include("${CMAKE_CURRENT_LIST_DIR}/../StandaloneTestHelpers.cmake")

set(ARTIFACT_CORE_ROOT "${CMAKE_CURRENT_LIST_DIR}/../../../ArtifactCore")

artifact_add_standalone_module_interface(MathVecModuleInterfaces
    BASE_DIRS "${ARTIFACT_CORE_ROOT}/include"
    MODULES "${ARTIFACT_CORE_ROOT}/include/Math/Vec.ixx"
            "${ARTIFACT_CORE_ROOT}/include/Geometry/Float3.ixx"
            "${ARTIFACT_CORE_ROOT}/include/Transform/Camera.ixx"
    LINK_LIBS Qt6::Core Qt6::Gui
)

target_sources(MathVecModuleInterfaces PRIVATE "${ARTIFACT_CORE_ROOT}/src/Transform/Camera.cpp")
include("${ARTIFACT_CORE_ROOT}/cmake/Mat4Kernel.cmake")
artifact_add_mat4_kernel(MathVecModuleInterfaces)

artifact_add_standalone_gtest(ArtifactCoreMathVecStandaloneTest
    SOURCES "${CMAKE_CURRENT_LIST_DIR}/../MathVecStandaloneTest.cpp" "${CMAKE_CURRENT_LIST_DIR}/../MathVecTest.cpp"
            "${CMAKE_CURRENT_LIST_DIR}/../CameraContractTest.cpp"
    LINK_LIBS MathVecModuleInterfaces Qt6::Core Qt6::Gui
    LABELS "core;math;coordinates;native;cpu;contract;standalone"
)

enable_testing()
