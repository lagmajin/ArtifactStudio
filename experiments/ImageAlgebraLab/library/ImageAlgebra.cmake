include_guard(GLOBAL)
add_library(ArtifactImageAlgebraPlanning INTERFACE)
add_library(ImageAlgebra::Planning ALIAS ArtifactImageAlgebraPlanning)
target_include_directories(ArtifactImageAlgebraPlanning INTERFACE
    "$<BUILD_INTERFACE:${CMAKE_CURRENT_LIST_DIR}/../include>")
target_compile_features(ArtifactImageAlgebraPlanning INTERFACE cxx_std_20)
