// OVERSTUDY - log.h : session logging (logs/game-YYYYMMDD-HHMMSS.log).
// Every narrative transition, engine warning and capture event lands here with
// a timestamp; the file is flushed per line so a hard crash keeps its tail.
#pragma once

namespace Log {
    void Init();                 // open logs/<stamp>.log, bridge raylib TraceLog
    void Shutdown();             // close; safe to call twice
    void Event(const char* cat, const char* fmt, ...);   // one line, printf-style
    const char* Path();          // current log path, "" before Init
} // namespace Log
