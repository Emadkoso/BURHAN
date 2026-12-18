# Portable build for the SENTIENCE native core (C ABI shared library).
#
# Produces, by platform:
#   Linux    libsentience_core.so
#   macOS    libsentience_core.dylib   (universal with -DCMAKE_OSX_ARCHITECTURES="arm64;x86_64")
#   Windows  sentience_core.dll        (+ sentience_core.lib import library)
#
# These names match DllImport("sentience_core") in the Unity bridge and the
# candidates searched by sentience/native_bridge.py.
#
#   cmake -S sentience/core/native -B sentience/core/native/build -DCMAKE_BUILD_TYPE=Release
#   cmake --build sentience/core/native/build --config Release
#   ctest --test-dir sentience/core/native/build -C Release --output-on-failure
#
# The existing Makefile remains the Linux/GCC path used by `make test`.

cmake_minimum_required(VERSION 3.18)

# Static MSVC runtime (/MT): the DLL does not need the VC++ redistributable.
if(POLICY CMP0091)
  cmake_policy(SET CMP0091 NEW)
endif()
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>" CACHE STRING "")

project(sentience_core LANGUAGES C CXX)

option(SENTIENCE_BUILD_TESTS "Build the C ABI consumer test" ON)

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()

# Put every artifact directly in the build directory (no per-config
# subfolder), so the test finds the DLL on Windows and native_bridge.py finds
# the library at sentience/core/native/build/.
foreach(kind RUNTIME LIBRARY ARCHIVE)
  set(CMAKE_${kind}_OUTPUT_DIRECTORY "$<1:${CMAKE_BINARY_DIR}>")
endforeach()

add_library(sentience_core SHARED
  src/sentience_core.cpp
  src/sentience_core.hpp
  include/sentience_c_api.h)

target_include_directories(sentience_core PUBLIC
  "${CMAKE_CURRENT_SOURCE_DIR}/include")
target_compile_features(sentience_core PRIVATE cxx_std_17)
target_compile_definitions(sentience_core PRIVATE SENTIENCE_EXPORTS=1)

set_target_properties(sentience_core PROPERTIES
  CXX_EXTENSIONS OFF
  CXX_VISIBILITY_PRESET hidden
  VISIBILITY_INLINES_HIDDEN ON
  POSITION_INDEPENDENT_CODE ON)

if(WIN32)
  # Windows DLLs are not prefixed with "lib"; DllImport("sentience_core")
  # resolves to sentience_core.dll.
  set_target_properties(sentience_core PROPERTIES PREFIX "")
endif()

if(MSVC)
  target_compile_options(sentience_core PRIVATE /W4 /permissive- /utf-8 /EHsc
    /wd4100 /wd4127)
else()
  target_compile_options(sentience_core PRIVATE -Wall -Wextra -Werror=return-type)
endif()

if(APPLE)
  # Load from the directory of the host (Unity plug-in folder, Python build dir).
  set_target_properties(sentience_core PROPERTIES
    INSTALL_NAME_DIR "@rpath"
    BUILD_WITH_INSTALL_NAME_DIR ON)
endif()

if(SENTIENCE_BUILD_TESTS)
  enable_testing()
  find_package(Threads REQUIRED)
  add_executable(adapter_consumer tests/adapter_consumer.c)
  set_target_properties(adapter_consumer PROPERTIES
    C_STANDARD 11
    C_STANDARD_REQUIRED ON
    C_EXTENSIONS OFF)
  target_link_libraries(adapter_consumer PRIVATE sentience_core Threads::Threads)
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
