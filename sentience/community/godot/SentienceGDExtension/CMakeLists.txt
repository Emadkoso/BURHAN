cmake_minimum_required(VERSION 3.18)
project(sentience_gdext LANGUAGES CXX)

if(NOT DEFINED GODOT_CPP_PATH)
    message(FATAL_ERROR "Set GODOT_CPP_PATH to a godot-cpp checkout matching Godot 4.3+.")
endif()

# Defaults follow the host so one CMake command works on Linux, Windows and
# macOS. On macOS pass -DCMAKE_OSX_ARCHITECTURES="arm64;x86_64" for the
# universal library named in sentience_native.gdextension.
if(WIN32)
    set(_sentience_default_platform "windows")
    set(_sentience_default_arch "x86_64")
elseif(APPLE)
    set(_sentience_default_platform "macos")
    set(_sentience_default_arch "universal")
else()
    set(_sentience_default_platform "linux")
    set(_sentience_default_arch "x86_64")
endif()
set(GODOT_PLATFORM "${_sentience_default_platform}" CACHE STRING "Godot platform suffix")
set(GODOT_ARCH "${_sentience_default_arch}" CACHE STRING "Godot architecture suffix")
add_subdirectory("${GODOT_CPP_PATH}" "${CMAKE_BINARY_DIR}/godot-cpp")

set(NATIVE_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../../../core/native")
set(EXTENSION_OUTPUT_DIR
    "${CMAKE_CURRENT_SOURCE_DIR}/../SentienceDemo/addons/sentience_ai/bin")
file(MAKE_DIRECTORY "${EXTENSION_OUTPUT_DIR}")
add_library(sentience_gdext SHARED
    src/sentience_gdextension.cpp
    src/register_types.cpp
    src/sentience_npc_adapter.cpp
    "${NATIVE_ROOT}/src/sentience_core.cpp")
target_compile_features(sentience_gdext PRIVATE cxx_std_17)
target_include_directories(sentience_gdext PRIVATE "${NATIVE_ROOT}/include")
target_compile_definitions(sentience_gdext PRIVATE SENTIENCE_EXPORTS=1)
target_link_libraries(sentience_gdext PRIVATE godot-cpp)
if(WIN32)
    # Godot looks for sentience_gdext.windows.*.dll (no "lib" prefix), also with MinGW.
    set_target_properties(sentience_gdext PROPERTIES PREFIX "")
endif()
set_target_properties(sentience_gdext PROPERTIES
    OUTPUT_NAME "sentience_gdext.${GODOT_PLATFORM}.$<LOWER_CASE:$<CONFIG>>.${GODOT_ARCH}"
    # $<1:...> stops multi-config generators (Visual Studio, Xcode) from
    # adding a Release/ or Debug/ subfolder the .gdextension file can't see.
    LIBRARY_OUTPUT_DIRECTORY "$<1:${EXTENSION_OUTPUT_DIR}>"
    RUNTIME_OUTPUT_DIRECTORY "$<1:${EXTENSION_OUTPUT_DIR}>")
