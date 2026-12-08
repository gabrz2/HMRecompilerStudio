cmake_minimum_required(VERSION 3.21)
project(HMAWLR36SPort LANGUAGES C CXX ASM)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

if(NOT DEFINED GC_RECOMP_DIR OR NOT EXISTS "${GC_RECOMP_DIR}/CMakeLists.txt")
    message(FATAL_ERROR "Set GC_RECOMP_DIR to a gc-recomp checkout with submodules.")
endif()

# Build the upstream AArch64 translator, runtime and GLES frontend as dependencies.
set(GC_BUILD_RECOMPILER ON CACHE BOOL "" FORCE)
set(GC_BACKEND ON CACHE BOOL "" FORCE)
set(GC_FRONTEND ON CACHE BOOL "" FORCE)
set(GC_TESTS OFF CACHE BOOL "" FORCE)
set(STARLET_GLES ON CACHE BOOL "" FORCE)
set(STARLET_HOST ON CACHE BOOL "" FORCE)
set(STARLET_TESTS OFF CACHE BOOL "" FORCE)

add_subdirectory("${GC_RECOMP_DIR}" gc-recomp)

# The pinned upstream loader.cpp uses std::uint*_t without including <cstdint> itself.
# Force that standard header for this one target when building with strict Clang.
if(TARGET gcbe_loader)
    target_compile_options(gcbe_loader PRIVATE -include cstdint)
endif()

if(NOT TARGET gcrt_frontend)
    message(FATAL_ERROR "gc-recomp did not create gcrt_frontend; check SDL2 and GLES 3.1 development packages.")
endif()

add_executable(hmawl_port port_main.cpp)
target_link_libraries(hmawl_port PRIVATE gcrt_frontend)
target_compile_features(hmawl_port PRIVATE cxx_std_17)
