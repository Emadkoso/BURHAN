# Portable build for the BURHAN native core (C ABI shared library).
#
# Produces, by platform:
#   Linux    libburhan_core.so
#   macOS    libburhan_core.dylib   (universal with -DCMAKE_OSX_ARCHITECTURES="arm64;x86_64")
#   Windows  burhan_core.dll        (+ burhan_core.lib import library)
#
# These names match DllImport("burhan_core") in the Unity bridge and the
# candidates searched by burhan/native_bridge.py.
#
#   cmake -S burhan/core/native -B burhan/core/native/build -DCMAKE_BUILD_TYPE=Release
#   cmake --build burhan/core/native/build --config Release
#   ctest --test-dir burhan/core/native/build -C Release --output-on-failure
#
# The existing Makefile remains the Linux/GCC path used by `make test`.

cmake_minimum_required(VERSION 3.18)

# Static MSVC runtime (/MT): the DLL does not need the VC++ redistributable.
if(POLICY CMP0091)
  cmake_policy(SET CMP0091 NEW)
endif()
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>" CACHE STRING "")

project(burhan_core LANGUAGES C CXX)

option(BURHAN_BUILD_TESTS "Build the C ABI consumer test" ON)

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()

# Put every artifact directly in the build directory (no per-config
# subfolder), so the test finds the DLL on Windows and native_bridge.py finds
# the library at burhan/core/native/build/.
foreach(kind RUNTIME LIBRARY ARCHIVE)
  set(CMAKE_${kind}_OUTPUT_DIRECTORY "$<1:${CMAKE_BINARY_DIR}>")
endforeach()

add_library(burhan_core SHARED
  src/burhan_core.cpp
  src/burhan_core.hpp
  include/burhan_c_api.h)

target_include_directories(burhan_core PUBLIC
  "${CMAKE_CURRENT_SOURCE_DIR}/include")
target_compile_features(burhan_core PRIVATE cxx_std_17)
target_compile_definitions(burhan_core PRIVATE BURHAN_EXPORTS=1)

set_target_properties(burhan_core PROPERTIES
  CXX_EXTENSIONS OFF
  CXX_VISIBILITY_PRESET hidden
  VISIBILITY_INLINES_HIDDEN ON
  POSITION_INDEPENDENT_CODE ON)

if(WIN32)
  # Windows DLLs are not prefixed with "lib"; DllImport("burhan_core")
  # resolves to burhan_core.dll.
  set_target_properties(burhan_core PROPERTIES PREFIX "")
endif()

if(MSVC)
  target_compile_options(burhan_core PRIVATE /W4 /permissive- /utf-8 /EHsc
    /wd4100 /wd4127)
else()
  target_compile_options(burhan_core PRIVATE -Wall -Wextra -Werror=return-type)
endif()

if(APPLE)
  # Load from the directory of the host (Unity plug-in folder, Python build dir).
  set_target_properties(burhan_core PROPERTIES
    INSTALL_NAME_DIR "@rpath"
    BUILD_WITH_INSTALL_NAME_DIR ON)
endif()

if(BURHAN_BUILD_TESTS)
  enable_testing()
  find_package(Threads REQUIRED)
  add_executable(adapter_consumer tests/adapter_consumer.c)
  set_target_properties(adapter_consumer PROPERTIES
    C_STANDARD 11
    C_STANDARD_REQUIRED ON
    C_EXTENSIONS OFF)
  target_link_libraries(adapter_consumer PRIVATE burhan_core Threads::Threads)
  if(NOT MSVC)
    target_link_libraries(adapter_consumer PRIVATE m)
  endif()
  if(APPLE)
    set_target_properties(adapter_consumer PROPERTIES BUILD_RPATH "@loader_path")
  elseif(UNIX)
    set_target_properties(adapter_consumer PROPERTIES BUILD_RPATH "$ORIGIN")
  endif()
  add_test(NAME adapter_consumer COMMAND adapter_consumer)
endif()
