// OVERSTUDY - plat.h : the few OS calls the game makes outside raylib.
//
// The game ships on Linux, Windows and Android from one source tree, so the
// places that used to call POSIX directly (system("mkdir -p"), popen/pclose,
// clock_gettime) go through here instead. Anything that only exists on POSIX is
// marked, so a Windows build fails here rather than in a linker error.
#pragma once

#include <cstdio>
#include <filesystem>
#include <system_error>

#if defined(_WIN32)
#  include <io.h>
#  define OV_POPEN _popen
#  define OV_PCLOSE _pclose
#  define OV_NULL_REDIRECT ">nul 2>&1"
#else
#  include <unistd.h>
#  define OV_POPEN popen
#  define OV_PCLOSE pclose
#  define OV_NULL_REDIRECT ">/dev/null 2>&1"
#endif

namespace Plat {

// mkdir -p. std::filesystem so the separator and recursion rules are the
// platform's own; the old shell call silently did nothing on Windows.
inline void MakeDirs(const char* path) {
    if (!path || !path[0]) return;
    std::error_code ec;
    std::filesystem::create_directories(path, ec);
    (void)ec;   // a failure is not fatal: the file open that follows decides
}

// A pipe to a child process (the ffmpeg recorder).
inline FILE* Popen(const char* cmd, const char* mode) {
    return OV_POPEN(cmd, mode);
}

inline int Pclose(FILE* f) {
    if (!f) return -1;
    return OV_PCLOSE(f);
}

}  // namespace Plat
