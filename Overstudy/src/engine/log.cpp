// OVERSTUDY - log.cpp : see log.h.
#include "log.h"
#include "plat.h"

#include "raylib.h"

#include <chrono>
#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <ctime>
#include <string>

namespace {
    FILE* g_file = nullptr;
    char g_path[512] = { 0 };

    // raylib's TraceLog callback. Mirrors engine messages into our log so a
    // shader compile failure or GL warning is not lost to stdout.
    void TraceBridge(int level, const char* text, va_list args) {
        char buf[1024];
        vsnprintf(buf, sizeof(buf), text, args);
        // trim raylib's trailing newline
        size_t n = strlen(buf);
        while (n > 0 && (buf[n-1] == '\n' || buf[n-1] == '\r')) buf[--n] = 0;
        const char* tag = (level == LOG_ERROR) ? "ERR"
                        : (level == LOG_WARNING) ? "WARN"
                        : (level == LOG_DEBUG) ? "DBG" : "ENG";
        Log::Event(tag, "%s", buf);
    }

    // std::chrono, not clock_gettime: the latter does not exist on Windows.
    void Stamp(char* out, size_t cap) {
        using namespace std::chrono;
        const auto now = system_clock::now();
        const auto secs = system_clock::to_time_t(now);
        const auto ms = duration_cast<milliseconds>(now.time_since_epoch()).count() % 1000;
        struct tm tmv {};
#if defined(_WIN32)
        localtime_s(&tmv, &secs);
#else
        localtime_r(&secs, &tmv);
#endif
        snprintf(out, cap, "%02d:%02d:%02d.%03d",
                 tmv.tm_hour, tmv.tm_min, tmv.tm_sec, (int)ms);
    }
}

namespace Log {

void Init() {
    if (g_file) return;

    // logs/ next to the executable's working dir. Created on demand.
    // On Android this resolves inside the app's private files area.
    const char* dir = "logs";
#if defined(__ANDROID__)
    // Must match applicationId in app/build.gradle. It said com.nightmare.overstudy,
    // which is not this app's directory: since Android 11 nothing may write into
    // another package's Android/data tree, so every log line went nowhere and a
    // crash on the phone left no trace to read.
    dir = "/sdcard/Android/data/ai.overstudy.game/files/logs";
#endif
    Plat::MakeDirs(dir);   // mkdir -p equivalent on every platform

    time_t now = time(nullptr);
    struct tm tmv {};
#if defined(_WIN32)
    localtime_s(&tmv, &now);
#else
    localtime_r(&now, &tmv);
#endif
    snprintf(g_path, sizeof(g_path), "%s/game-%04d%02d%02d-%02d%02d%02d.log",
             dir, tmv.tm_year + 1900, tmv.tm_mon + 1, tmv.tm_mday,
             tmv.tm_hour, tmv.tm_min, tmv.tm_sec);

    g_file = fopen(g_path, "w");
    if (!g_file) {
        // Fall back to the working directory so logging never silently dies.
        snprintf(g_path, sizeof(g_path), "game-%04d%02d%02d-%02d%02d%02d.log",
                 tmv.tm_year + 1900, tmv.tm_mon + 1, tmv.tm_mday,
                 tmv.tm_hour, tmv.tm_min, tmv.tm_sec);
        g_file = fopen(g_path, "w");
    }
    if (!g_file) return;

    Event("BOOT", "OVERSTUDY session start");
    Event("BOOT", "build %s %s", __DATE__, __TIME__);
    SetTraceLogCallback(TraceBridge);
}

void Shutdown() {
    if (!g_file) return;
    Event("BOOT", "session end");
    fclose(g_file);
    g_file = nullptr;
}

void Event(const char* cat, const char* fmt, ...) {
    if (!g_file) return;
    char msg[1024];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(msg, sizeof(msg), fmt, ap);
    va_end(ap);

    char ts[32];
    Stamp(ts, sizeof(ts));
    fprintf(g_file, "%s [%s] %s\n", ts, cat, msg);
    // Flush every line: a hard crash must not swallow the last events.
    fflush(g_file);
}

const char* Path() {
    return g_file ? g_path : "";
}

} // namespace Log
