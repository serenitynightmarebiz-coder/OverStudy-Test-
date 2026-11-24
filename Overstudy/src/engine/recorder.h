// OVERSTUDY - recorder.h : F9 gameplay recorder.
// Pipes 640x360 RGB frames into ffmpeg (libx264) when available, otherwise
// falls back to PNG frames + viewer.html. events.json + timeline.txt capture
// every narrative transition alongside the video.
#pragma once

namespace Rec {
    void SetBaseDir(const char* dir);   // override output root (Android files dir)
    void Init();                        // create recordings/rec-<stamp>/
    void Shutdown();                    // finalise mp4/events.json
    void Toggle();                      // F9: start/stop a recording
    void Update();                      // per-frame: capture + ffmpeg pump
    bool Active();
    void Start();                       // programmatic start (--record)
    void Mark(const char* fmt, ...);    // marker line in the timeline
    void LogEvent(const char* kind, const char* text, int scene, int step, int frame);
    void LogFrame(int scene, int step, float clock, int firstPerson, float fade);
    const char* LastDir();              // most recent recordings/rec-*/ path
    const char* LastVideo();            // its recording.mp4, "" if none
} // namespace Rec
