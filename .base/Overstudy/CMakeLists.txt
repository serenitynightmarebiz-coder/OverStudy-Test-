cmake_minimum_required(VERSION 3.16)
project(overstudy CXX C)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

set(SOURCES
    src/engine/main.cpp
    src/ui/ui.cpp
    src/story/story.cpp
    src/systems/systems.cpp
    src/world/rooms.cpp
    src/world/figures.cpp
    src/world/interact.cpp
    src/ui/portraits.cpp
    src/engine/gfx.cpp
    src/engine/audio.cpp
    src/engine/log.cpp
    src/engine/recorder.cpp
)

add_executable(overstudy ${SOURCES})
# Headers (game.h, log.h, recorder.h) live in src/engine; sources include them
# by bare name, so every subsystem dir that needs them gets it on the path.
target_include_directories(overstudy PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src/engine)

# ---- raylib: prefer the system package, fall back to FetchContent
find_package(raylib 4.5 QUIET)
if(raylib_FOUND)
    target_link_libraries(overstudy PRIVATE raylib)
else()
    include(FetchContent)
    set(BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
    FetchContent_Declare(raylib
        GIT_REPOSITORY https://github.com/raysan5/raylib.git
        GIT_TAG 5.0
        GIT_SHALLOW TRUE)
    FetchContent_MakeAvailable(raylib)
    target_link_libraries(overstudy PRIVATE raylib)
endif()

if(UNIX AND NOT APPLE)
    target_link_libraries(overstudy PRIVATE m pthread dl GL)
endif()
if(APPLE)
    target_link_libraries(overstudy PRIVATE "-framework OpenGL" "-framework Cocoa"
        "-framework IOKit" "-framework CoreVideo")
endif()
if(WIN32)
    target_link_libraries(overstudy PRIVATE winmm)
endif()

# Assets are read at runtime from the working directory, so copy them next to
# the binary for desktop builds.
add_custom_command(TARGET overstudy POST_BUILD
    COMMAND ${CMAKE_COMMAND} -E copy_directory
        ${CMAKE_CURRENT_SOURCE_DIR}/assets
        $<TARGET_FILE_DIR:overstudy>/assets)

install(TARGETS overstudy RUNTIME DESTINATION bin)
install(DIRECTORY assets DESTINATION bin)
