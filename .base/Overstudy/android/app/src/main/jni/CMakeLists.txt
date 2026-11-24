// Android build for OVERSTUDY.
//
// The desktop build links the system raylib; Android has no such package, so
// raylib 5.0 is fetched and built for GLES2 as part of this project. The game
// sources are the same files the desktop build uses (no forked copies), so the
// APK cannot drift from the version that was tested on desktop.
cmake_minimum_required(VERSION 3.18)
project(overstudy C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# raylib must be told the platform before it is added to the build.
set(PLATFORM "Android" CACHE STRING "" FORCE)
set(GRAPHICS "GRAPHICS_API_OPENGL_ES2" CACHE STRING "" FORCE)
set(BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
set(BUILD_GAMES OFF CACHE BOOL "" FORCE)

include(FetchContent)
FetchContent_Declare(
    raylib
    URL https://github.com/raysan5/raylib/archive/refs/tags/5.0.tar.gz
)
FetchContent_MakeAvailable(raylib)

# NDK glue that turns the NativeActivity into an android_main() call.
add_library(native_app_glue STATIC
    ${ANDROID_NDK}/sources/android/native_app_glue/android_native_app_glue.c)
target_include_directories(native_app_glue PUBLIC
    ${ANDROID_NDK}/sources/android/native_app_glue)

set(GAME_SRC ${CMAKE_CURRENT_SOURCE_DIR}/../../../../../src)

add_library(overstudy SHARED
    ${GAME_SRC}/engine/main.cpp
    ${GAME_SRC}/ui/ui.cpp
    ${GAME_SRC}/ui/portraits.cpp
    ${GAME_SRC}/story/story.cpp
    ${GAME_SRC}/systems/systems.cpp
    ${GAME_SRC}/world/rooms.cpp
    ${GAME_SRC}/world/figures.cpp
    ${GAME_SRC}/world/interact.cpp
    ${GAME_SRC}/engine/gfx.cpp
    ${GAME_SRC}/engine/audio.cpp
    ${GAME_SRC}/engine/log.cpp
    ${GAME_SRC}/engine/recorder.cpp
)

target_include_directories(overstudy PRIVATE ${GAME_SRC}/engine)
target_link_libraries(overstudy raylib native_app_glue android log EGL GLESv2 m)
