// OVERSTUDY - recorder.cpp : see recorder.h.
#include "recorder.h"
#include "plat.h"

#include "raylib.h"

#include <cstdarg>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <string>
#include <vector>

namespace {
    const int   kFps      = 30;      // capture rate; 15 was enough to spot bugs,
                                     // 30 keeps motion readable when a 4x autoplay
                                     // recording is slowed back to 1x for viewing
    const int   kOutW     = 640;     // stored frame size
    const int   kOutH     = 360;
    const float kFrameDt  = 1.0f / kFps;

    bool  g_active   = false;
    int   g_frameNo  = 0;
    float g_lastCap  = 0;
    char  g_dir[512] = { 0 };
    char  g_lastDir[512] = { 0 };
    char  g_lastMp4[512] = { 0 };
    FILE* g_meta     = nullptr;
    FILE* g_pipe     = nullptr;      // ffmpeg stdin (raw RGB frames)
    int   g_ffmpeg   = -1;           // -1 unknown, 0 no, 1 yes

    // One structured timeline entry, kept in memory and written as JSON at the
    // end so the file is never left half-written if the run is killed.
    struct Ev {
        float t;
        int   scene, step, frame;
        std::string kind, text;
    };
    std::vector<Ev> g_events;
    std::vector<int> g_scenesSeen;

    // Where recordings live. Defaults to ./recordings on desktop. Android has no
    // writable working directory, so android_main calls SetBaseDir() with the
    // app's external files dir before Init().
    //
    // The previous hardcoded /sdcard/Android/data/com.nightmare.overstudy path
    // was wrong twice: the package id is ai.overstudy.game, and Android 11+
    // blocks that directory for anything but the owning app anyway.
    std::string g_baseDir = "recordings";

    const char* RootDir() { return g_baseDir.c_str(); }

    bool HaveFfmpeg() {
        if (g_ffmpeg >= 0) return g_ffmpeg == 1;
        char probe[256];
        snprintf(probe, sizeof(probe), "ffmpeg -version %s", OV_NULL_REDIRECT);
        int rc = system(probe);
        g_ffmpeg = (rc == 0) ? 1 : 0;
        return g_ffmpeg == 1;
    }

    void StampNow(char* out, size_t cap) {
        time_t now = time(nullptr);
        struct tm tmv {};
#if defined(_WIN32)
        localtime_s(&tmv, &now);
#else
        localtime_r(&now, &tmv);
#endif
        snprintf(out, cap, "%04d%02d%02d-%02d%02d%02d",
                 tmv.tm_year + 1900, tmv.tm_mon + 1, tmv.tm_mday,
                 tmv.tm_hour, tmv.tm_min, tmv.tm_sec);
    }

    // Writes a self-contained player so frames are watchable without ffmpeg.
    void WriteViewer(const char* dir, int frames) {
        char path[640];
        snprintf(path, sizeof(path), "%s/viewer.html", dir);
        FILE* f = fopen(path, "w");
        if (!f) return;
        fprintf(f,
            "<!DOCTYPE html><html><head><meta charset='utf-8'>"
            "<title>OVERSTUDY recording</title>"
            "<style>body{margin:0;background:#111;color:#ccc;font:13px system-ui;"
            "text-align:center}#f{max-width:100%%;height:auto;image-rendering:pixelated}"
            "</style></head><body>"
            "<img id='f' src='frame_00001.png'>"
            "<div id='c'>frame 1 / %d</div>"
            "<script>var n=%d,i=1,el=document.getElementById('f'),c=document.getElementById('c');"
            "setInterval(function(){i=i%%n+1;var s=('00000'+i).slice(-5);"
            "el.src='frame_'+s+'.png';c.textContent='frame '+i+' / '+n;},%d);"
            "</script></body></html>\n", frames, frames, 1000 / kFps);
        fclose(f);
    }

    // Escapes a string for JSON. Dialogue contains quotes and newlines.
    std::string JsonEsc(const std::string& in) {
        std::string o;
        o.reserve(in.size() + 8);
        for (unsigned char c : in) {
            switch (c) {
                case '"':  o += "\\\""; break;
                case '\\': o += "\\\\"; break;
                case '\n': o += "\\n";  break;
                case '\r': o += "\\r";  break;
                case '\t': o += "\\t";  break;
                default:
                    if (c < 0x20) { char b[8]; snprintf(b, sizeof(b), "\\u%04x", c); o += b; }
                    else o += (char)c;
            }
        }
        return o;
    }

    // events.json: what the review skills actually read. A video is opaque to
    // them, so the same information is mirrored here in a parseable form.
    void WriteEventsJson(const char* dir, float duration, bool hasVideo) {
        char path[640];
        snprintf(path, sizeof(path), "%s/events.json", dir);
        FILE* f = fopen(path, "w");
        if (!f) return;

        fprintf(f, "{\n");
        fprintf(f, "  \"game\": \"OVERSTUDY\",\n");
        fprintf(f, "  \"duration_s\": %.2f,\n", duration);
        fprintf(f, "  \"fps\": %d,\n", kFps);
        fprintf(f, "  \"resolution\": \"%dx%d\",\n", kOutW, kOutH);
        fprintf(f, "  \"frames\": %d,\n", g_frameNo);
        fprintf(f, "  \"video\": %s,\n", hasVideo ? "\"recording.mp4\"" : "null");

        fprintf(f, "  \"scenes_visited\": [");
        for (size_t i = 0; i < g_scenesSeen.size(); i++)
            fprintf(f, "%s%d", i ? ", " : "", g_scenesSeen[i]);
        fprintf(f, "],\n");

        fprintf(f, "  \"events\": [\n");
        for (size_t i = 0; i < g_events.size(); i++) {
            const Ev& e = g_events[i];
            fprintf(f,
                "    {\"t\": %.2f, \"kind\": \"%s\", \"scene\": %d, \"step\": %d, "
                "\"frame\": %d, \"text\": \"%s\"}%s\n",
                e.t, JsonEsc(e.kind).c_str(), e.scene, e.step, e.frame,
                JsonEsc(e.text).c_str(), (i + 1 < g_events.size()) ? "," : "");
        }
        fprintf(f, "  ]\n}\n");
        fclose(f);
    }

    void Finalise() {
        if (g_meta) { fclose(g_meta); g_meta = nullptr; }
        if (!g_dir[0]) return;

        bool hasVideo = false;

        // ---- path A: frames were piped into ffmpeg; just close the encoder.
        if (g_pipe) {
            int rc = Plat::Pclose(g_pipe);
            g_pipe = nullptr;
            char mp4[700];
            snprintf(mp4, sizeof(mp4), "%s/recording.mp4", g_dir);
            if (rc == 0 && FileExists(mp4)) {
                hasVideo = true;
                snprintf(g_lastMp4, sizeof(g_lastMp4), "%s", mp4);
            }
        }

        // ---- path B: PNG frames on disk (ffmpeg was missing at start, or the
        // pipe died). Mux now if ffmpeg has since become available.
        if (!hasVideo && g_frameNo > 0) {
            char firstFrame[700];
            snprintf(firstFrame, sizeof(firstFrame), "%s/frame_00001.png", g_dir);
            if (FileExists(firstFrame)) {
                if (HaveFfmpeg()) {
                    char cmd[1200];
                    snprintf(cmd, sizeof(cmd),
                             "cd \"%s\" && ffmpeg -y -loglevel error -framerate %d "
                             "-i frame_%%05d.png -c:v libx264 -preset veryfast "
                             "-pix_fmt yuv420p -crf 23 recording.mp4 && %s frame_*.png",
                             g_dir, kFps,
#if defined(_WIN32)
                             "del /q"
#else
                             "rm -f"
#endif
                             );
                    if (system(cmd) == 0) {
                        char mp4[700];
                        snprintf(mp4, sizeof(mp4), "%s/recording.mp4", g_dir);
                        if (FileExists(mp4)) {
                            hasVideo = true;
                            snprintf(g_lastMp4, sizeof(g_lastMp4), "%s", mp4);
                        }
                    }
                }
                if (!hasVideo) WriteViewer(g_dir, g_frameNo);
            }
        }

        float duration = (float)g_frameNo / (float)kFps;
        WriteEventsJson(g_dir, duration, hasVideo);

        if (hasVideo) TraceLog(LOG_INFO, "REC wrote %s (%.1fs)", g_lastMp4, duration);
        else          TraceLog(LOG_WARNING, "REC no video (ffmpeg unavailable); frames in %s", g_dir);

        snprintf(g_lastDir, sizeof(g_lastDir), "%s", g_dir);
    }
}

namespace Rec {

void SetBaseDir(const char* dir) {
    if (dir && *dir) g_baseDir = dir;
}

void Init() {
    char cmd[600];
    Plat::MakeDirs(RootDir());
}

void Shutdown() {
    if (g_active) Toggle();
}

void Toggle() {
    if (!g_active) {
        // ---- start
        char stamp[64];
        StampNow(stamp, sizeof(stamp));
        snprintf(g_dir, sizeof(g_dir), "%s/rec-%s", RootDir(), stamp);
        char cmd[700];
        Plat::MakeDirs(g_dir);

        char metaPath[700];
        snprintf(metaPath, sizeof(metaPath), "%s/timeline.txt", g_dir);
        g_meta = fopen(metaPath, "w");
        g_frameNo = 0;
        g_lastCap = 0;
        g_events.clear();
        g_scenesSeen.clear();
        g_lastMp4[0] = 0;

        // ---- open the encoder. Raw RGB in, H.264 out: no intermediate files,
        // so capture costs one pipe write per frame instead of a PNG encode.
        if (HaveFfmpeg()) {
            char out[700];
            snprintf(out, sizeof(out), "%s/recording.mp4", g_dir);
            char ff[1400];
            snprintf(ff, sizeof(ff),
                     "ffmpeg -y -loglevel error "
                     "-f rawvideo -pixel_format rgb24 -video_size %dx%d -framerate %d "
                     "-i - -c:v libx264 -preset veryfast -pix_fmt yuv420p -crf 23 "
                     "-movflags +faststart \"%s\"",
                     kOutW, kOutH, kFps, out);
            g_pipe = Plat::Popen(ff, "w");
            if (g_pipe) {
                // A dead pipe would otherwise SIGPIPE the game.
#if !defined(_WIN32)
                signal(SIGPIPE, SIG_IGN);   // no SIGPIPE on Windows
#endif
            }
        }

        g_active = true;
        if (g_meta) {
            fprintf(g_meta, "OVERSTUDY recording %s @ %d fps, %dx%d\n",
                    stamp, kFps, kOutW, kOutH);
            fflush(g_meta);
        }
        TraceLog(LOG_INFO, "REC start -> %s (%s)", g_dir, g_pipe ? "mp4" : "png");
    } else {
        // ---- stop
        g_active = false;
        TraceLog(LOG_INFO, "REC stop, %d frames", g_frameNo);
        Finalise();
        g_dir[0] = 0;
    }
}

bool Active() { return g_active; }

void Start() { if (!g_active) Toggle(); }

void Update() {
    if (!g_active) return;
    float now = GetTime();
    if (now - g_lastCap < kFrameDt) return;
    g_lastCap = now;

    Image img = LoadImageFromScreen();
    if (img.data == nullptr) return;
    // Downscale before encoding: full-window frames are needlessly large and
    // slow to convert at 15x/sec.
    ImageResize(&img, kOutW, kOutH);
    ImageFormat(&img, PIXELFORMAT_UNCOMPRESSED_R8G8B8);

    ++g_frameNo;
    if (g_pipe) {
        size_t bytes = (size_t)kOutW * kOutH * 3;
        if (fwrite(img.data, 1, bytes, g_pipe) != bytes) {
            // Encoder died mid-run: stop piping and fall back to PNGs so the
            // rest of the session is not silently lost.
            Plat::Pclose(g_pipe);
            g_pipe = nullptr;
        }
    } else {
        char path[700];
        snprintf(path, sizeof(path), "%s/frame_%05d.png", g_dir, g_frameNo);
        ExportImage(img, path);
    }
    UnloadImage(img);
}

void Mark(const char* fmt, ...) {
    if (!g_active || !g_meta) return;
    char msg[512];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(msg, sizeof(msg), fmt, ap);
    va_end(ap);
    // Timeline offsets are in seconds of capture, matching the MP4 timeline.
    float t = (float)g_frameNo / (float)kFps;
    fprintf(g_meta, "%7.2fs  %s\n", t, msg);
    fflush(g_meta);
}

void LogEvent(const char* kind, const char* text, int scene, int step, int frame) {
    if (!g_active) return;
    float t = (float)g_frameNo / (float)kFps;

    // Trim dialogue to one line: a full ST_SAY text can be long and would make
    // the timeline unreadable.
    char buf[256];
    if (text) {
        snprintf(buf, sizeof(buf), "%s", text);
        buf[255] = 0;
        for (char* p = buf; *p; p++)
            if (*p == '\n' || *p == '\r') { *p = 0; break; }
    } else {
        buf[0] = 0;
    }

    if (g_meta) {
        fprintf(g_meta, "%7.2fs  EV %-12s scene=%d step=%d frame=%d  %s\n",
                t, kind ? kind : "?", scene, step, frame, buf);
        fflush(g_meta);
    }

    Ev e;
    e.t = t; e.scene = scene; e.step = step; e.frame = frame;
    e.kind = kind ? kind : "?";
    e.text = buf;
    g_events.push_back(e);

    bool seen = false;
    for (int s : g_scenesSeen) if (s == scene) { seen = true; break; }
    if (!seen) g_scenesSeen.push_back(scene);
}

void LogFrame(int scene, int step, float clock, int firstPerson, float fade) {
    if (!g_active || !g_meta) return;
    // One summary line per second: enough to walk a timeline without drowning
    // in per-frame noise.
    static int lastSec = -999;
    int sec = (int)clock;
    if (sec == lastSec) return;
    lastSec = sec;
    fprintf(g_meta, "%7.2fs  FR scene=%d step=%d t=%.1fs fp=%d fade=%.2f\n",
            (float)g_frameNo / (float)kFps, scene, step, clock, firstPerson, fade);
    fflush(g_meta);
}

const char* LastDir()   { return g_lastDir; }
const char* LastVideo() { return g_lastMp4; }

} // namespace Rec
