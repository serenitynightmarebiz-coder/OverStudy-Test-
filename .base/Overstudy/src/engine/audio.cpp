// Procedural audio: every sound in OVERSTUDY is synthesised at startup.
#include "game.h"

namespace {

struct Track {
    Sound snd{};
    bool loop = false;
    float vol = 1.0f;
    bool loaded = false;
};

Track tracks[SND_TOTAL];
float master = 0.85f;
unsigned int rngState = 0x1234567u;

float rnd() {
    rngState = rngState * 1664525u + 1013904223u;
    return (float)((rngState >> 8) & 0xFFFFFF) / 16777215.0f;
}
float rnd2() { return rnd() * 2.0f - 1.0f; }

float noteHz(float midi) { return 440.0f * powf(2.0f, (midi - 69.0f) / 12.0f); }

const int RATE = 22050;

// music-box voice: struck partials with fast decay
void AddBell(std::vector<float>& b, float t0, float dur, float freq, float amp) {
    int start = (int)(t0 * RATE);
    int n = (int)(dur * RATE);
    for (int i = 0; i < n; i++) {
        int idx = start + i;
        if (idx < 0 || idx >= (int)b.size()) continue;
        float t = (float)i / RATE;
        float env = expf(-t * 3.1f) * (1.0f - expf(-t * 400.0f));
        float v = sinf(6.2831853f * freq * t) * 1.0f
                + sinf(6.2831853f * freq * 2.01f * t) * 0.42f
                + sinf(6.2831853f * freq * 3.02f * t) * 0.20f
                + sinf(6.2831853f * freq * 4.13f * t) * 0.09f;
        b[idx] += v * env * amp * 0.28f;
    }
}

void AddSine(std::vector<float>& b, float t0, float dur, float freq, float amp, float decay) {
    int start = (int)(t0 * RATE);
    int n = (int)(dur * RATE);
    for (int i = 0; i < n; i++) {
        int idx = start + i;
        if (idx < 0 || idx >= (int)b.size()) continue;
        float t = (float)i / RATE;
        float env = expf(-t * decay) * (1.0f - expf(-t * 220.0f));
        b[idx] += sinf(6.2831853f * freq * t) * env * amp;
    }
}

void AddNoise(std::vector<float>& b, float t0, float dur, float amp, float lp) {
    int start = (int)(t0 * RATE);
    int n = (int)(dur * RATE);
    float prev = 0;
    for (int i = 0; i < n; i++) {
        int idx = start + i;
        if (idx < 0 || idx >= (int)b.size()) continue;
        float t = (float)i / RATE;
        float env = (1.0f - t / dur);
        float x = rnd2();
        prev = prev + lp * (x - prev);
        b[idx] += prev * env * amp;
    }
}

Sound Bake(std::vector<float>& b, float gain) {
    Wave w{};
    w.frameCount = (unsigned int)b.size();
    w.sampleRate = RATE;
    w.sampleSize = 16;
    w.channels = 1;
    short* data = (short*)MemAlloc(b.size() * sizeof(short));
    for (size_t i = 0; i < b.size(); i++) {
        float v = b[i] * gain;
        if (v > 1.0f) v = 1.0f;
        if (v < -1.0f) v = -1.0f;
        data[i] = (short)(v * 32000.0f);
    }
    w.data = data;
    Sound s = LoadSoundFromWave(w);
    UnloadWave(w);
    return s;
}

// ---------------------------------------------------------------- theme
// Sweet, slightly too-innocent school nostalgia. A minor with a major-7 lift.
void BuildTheme(std::vector<float>& b, float seconds) {
    b.assign((size_t)(seconds * RATE), 0.0f);
    const float beat = 0.8333f;   // 72 bpm
    // {midi, startBeat, dur}
    static const float mel[][3] = {
        {81,0,1.4f},{76,1,0.5f},{72,1.5f,0.5f},{76,2,1.2f},{81,3,1.0f},
        {77,4,1.4f},{72,5,0.5f},{69,5.5f,0.5f},{72,6,1.2f},{77,7,1.0f},
        {76,8,1.4f},{72,9,0.5f},{67,9.5f,0.5f},{72,10,1.2f},{76,11,1.0f},
        {74,12,1.4f},{71,13,0.5f},{67,13.5f,0.5f},{71,14,1.2f},{74,15,1.0f},
        {81,16,1.0f},{84,17,1.0f},{83,18,1.0f},{81,19,1.0f},
        {77,20,1.0f},{81,21,1.0f},{79,22,1.4f},{76,23,1.0f},
        {72,24,1.0f},{76,25,1.0f},{81,26,1.4f},{79,27,0.9f},
        {76,28,1.0f},{72,29,1.0f},{69,30,2.6f},{0,0,0}
    };
    for (int i = 0; mel[i][2] > 0; i++)
        AddBell(b, mel[i][1] * beat, mel[i][2] * beat + 0.9f, noteHz(mel[i][0]), 0.55f);

    // soft left-hand arpeggios
    static const int bass[][2] = {
        {45,0},{52,0},{57,0},{45,2},{52,2},{57,2},
        {41,4},{48,4},{53,4},{41,6},{48,6},{53,6},
        {48,8},{55,8},{60,8},{48,10},{55,10},{60,10},
        {43,12},{50,12},{55,12},{43,14},{50,14},{55,14},
        {45,16},{52,16},{57,16},{45,18},{52,18},{57,18},
        {41,20},{48,20},{53,20},{41,22},{48,22},{53,22},
        {40,24},{47,24},{52,24},{40,26},{47,26},{52,26},
        {45,28},{52,28},{57,28},{45,30},{52,30},{57,30}
    };
    for (int i = 0; i < (int)(sizeof(bass) / sizeof(bass[0])); i++)
        AddBell(b, bass[i][1] * beat, 2.2f, noteHz((float)bass[i][0]), 0.16f);
}

std::vector<float> scratch;

void Make(SndId id, std::vector<float>& b, float gain, bool loop) {
    tracks[id].snd = Bake(b, gain);
    tracks[id].loop = loop;
    tracks[id].loaded = true;
}

} // namespace

namespace Aud {

void Init() {
    SetAudioStreamBufferSizeDefault(4096);
    InitAudioDevice();
    if (!IsAudioDeviceReady()) return;

    // --- title theme (loops, warps)
    BuildTheme(scratch, 27.0f);
    Make(SND_THEME, scratch, 0.75f, true);

    // --- clock tick: one tick per second, loops
    scratch.assign(RATE, 0.0f);
    for (int k = 0; k < 2; k++) {
        AddNoise(scratch, 0.0f, 0.012f, 0.9f, 0.9f);
        AddSine(scratch, 0.0f, 0.03f, 2100.0f, 0.35f, 90.0f);
        break;
    }
    Make(SND_TICK, scratch, 0.5f, true);

    // --- heartbeat
    scratch.assign((size_t)(RATE * 1.15f), 0.0f);
    AddSine(scratch, 0.00f, 0.22f, 58.0f, 0.95f, 16.0f);
    AddSine(scratch, 0.00f, 0.10f, 92.0f, 0.30f, 30.0f);
    AddSine(scratch, 0.30f, 0.26f, 52.0f, 0.70f, 14.0f);
    Make(SND_HEART, scratch, 0.9f, true);

    // --- applause
    scratch.assign((size_t)(RATE * 7.0f), 0.0f);
    for (int i = 0; i < 900; i++) {
        float t = rnd() * 6.6f;
        float amp = 0.25f + rnd() * 0.5f;
        AddNoise(scratch, t, 0.05f + rnd() * 0.05f, amp, 0.55f + rnd() * 0.3f);
    }
    Make(SND_APPLAUSE, scratch, 0.55f, true);

    // --- wind
    scratch.assign((size_t)(RATE * 6.0f), 0.0f);
    {
        float lp = 0.0f;
        for (int i = 0; i < (int)scratch.size(); i++) {
            float t = (float)i / RATE;
            float x = rnd2();
            lp = lp + 0.012f * (x - lp);
            float gust = 0.55f + 0.45f * sinf(6.2831853f * 0.13f * t) * sinf(6.2831853f * 0.07f * t + 1.0f);
            scratch[i] = lp * gust * 3.2f;
        }
    }
    Make(SND_WIND, scratch, 0.7f, true);

    // --- pen scratch
    scratch.assign((size_t)(RATE * 2.0f), 0.0f);
    for (int i = 0; i < (int)scratch.size(); i++) {
        float t = (float)i / RATE;
        float burst = (sinf(6.2831853f * 3.1f * t) > 0.2f) ? 1.0f : 0.15f;
        scratch[i] = rnd2() * burst * 0.28f;
    }
    Make(SND_PEN, scratch, 0.35f, true);

    // --- page turn
    scratch.assign((size_t)(RATE * 0.45f), 0.0f);
    AddNoise(scratch, 0.0f, 0.28f, 0.9f, 0.35f);
    AddNoise(scratch, 0.10f, 0.22f, 0.5f, 0.7f);
    Make(SND_PAGE, scratch, 0.45f, false);

    // --- house creak
    scratch.assign((size_t)(RATE * 1.8f), 0.0f);
    for (int i = 0; i < (int)scratch.size(); i++) {
        float t = (float)i / RATE;
        float env = sinf(3.14159f * t / 1.8f);
        float f = 140.0f + 60.0f * sinf(2.1f * t);
        scratch[i] = sinf(6.2831853f * f * t + 2.0f * sinf(9.0f * t)) * env * 0.22f;
    }
    Make(SND_CREAK, scratch, 0.6f, false);

    // --- whisper (breathy, unintelligible)
    scratch.assign((size_t)(RATE * 2.6f), 0.0f);
    {
        float lp = 0, lp2 = 0;
        for (int i = 0; i < (int)scratch.size(); i++) {
            float t = (float)i / RATE;
            float env = sinf(3.14159f * t / 2.6f);
            float x = rnd2();
            lp = lp + 0.06f * (x - lp);
            lp2 = lp2 + 0.02f * (x - lp2);
            float syll = 0.5f + 0.5f * sinf(6.2831853f * 3.4f * t);
            scratch[i] = (lp - lp2) * syll * env * 1.6f;
        }
    }
    Make(SND_WHISPER, scratch, 0.5f, false);

    // --- tinnitus ring
    scratch.assign((size_t)(RATE * 2.2f), 0.0f);
    for (int i = 0; i < (int)scratch.size(); i++) {
        float t = (float)i / RATE;
        float env = sinf(3.14159f * t / 2.2f);
        scratch[i] = sinf(6.2831853f * 3100.0f * t) * env * 0.16f;
    }
    Make(SND_RING, scratch, 0.5f, false);

    // --- footstep
    scratch.assign((size_t)(RATE * 0.18f), 0.0f);
    AddNoise(scratch, 0.0f, 0.10f, 0.8f, 0.25f);
    AddSine(scratch, 0.0f, 0.09f, 120.0f, 0.35f, 40.0f);
    Make(SND_STEP, scratch, 0.35f, false);

    // --- low thud
    scratch.assign((size_t)(RATE * 0.7f), 0.0f);
    AddSine(scratch, 0.0f, 0.6f, 44.0f, 1.0f, 7.0f);
    AddNoise(scratch, 0.0f, 0.12f, 0.4f, 0.1f);
    Make(SND_THUD, scratch, 0.8f, false);

    // --- ui click
    scratch.assign((size_t)(RATE * 0.07f), 0.0f);
    AddNoise(scratch, 0.0f, 0.03f, 0.6f, 0.8f);
    AddSine(scratch, 0.0f, 0.04f, 900.0f, 0.25f, 120.0f);
    Make(SND_CLICK, scratch, 0.35f, false);

    // --- distant children's laughter
    scratch.assign((size_t)(RATE * 3.4f), 0.0f);
    for (int i = 0; i < 9; i++) {
        float t = 0.1f + i * 0.34f + rnd() * 0.08f;
        float f = 420.0f + rnd() * 160.0f;
        AddSine(scratch, t, 0.16f, f, 0.20f, 18.0f);
        AddSine(scratch, t + 0.05f, 0.14f, f * 1.18f, 0.14f, 20.0f);
    }
    Make(SND_LAUGH, scratch, 0.4f, false);

    for (int i = 0; i < SND_TOTAL; i++)
        if (tracks[i].loaded) SetSoundVolume(tracks[i].snd, tracks[i].vol * master);
}

void Shutdown() {
    for (int i = 0; i < SND_TOTAL; i++)
        if (tracks[i].loaded) UnloadSound(tracks[i].snd);
    if (IsAudioDeviceReady()) CloseAudioDevice();
}

void Play(SndId id, float vol) {
    if (id < 0 || id >= SND_TOTAL || !tracks[id].loaded) return;
    tracks[id].vol = vol;
    SetSoundVolume(tracks[id].snd, vol * master);
    if (tracks[id].loop) {
        if (!IsSoundPlaying(tracks[id].snd)) PlaySound(tracks[id].snd);
    } else {
        PlaySound(tracks[id].snd);
    }
}

void Stop(SndId id) {
    if (id < 0 || id >= SND_TOTAL || !tracks[id].loaded) return;
    StopSound(tracks[id].snd);
}

void StopAll() {
    for (int i = 0; i < SND_TOTAL; i++)
        if (tracks[i].loaded) StopSound(tracks[i].snd);
}

void SetVolume(SndId id, float v) {
    if (id < 0 || id >= SND_TOTAL || !tracks[id].loaded) return;
    tracks[id].vol = v;
    SetSoundVolume(tracks[id].snd, v * master);
}

void SetPitch(SndId id, float p) {
    if (id < 0 || id >= SND_TOTAL || !tracks[id].loaded) return;
    SetSoundPitch(tracks[id].snd, p);
}

bool Playing(SndId id) {
    if (id < 0 || id >= SND_TOTAL || !tracks[id].loaded) return false;
    return IsSoundPlaying(tracks[id].snd);
}

void Update() {
    for (int i = 0; i < SND_TOTAL; i++) {
        if (!tracks[i].loaded || !tracks[i].loop) continue;
        if (tracks[i].vol > 0.001f && !IsSoundPlaying(tracks[i].snd))
            PlaySound(tracks[i].snd);
    }
}

void Master(float v) {
    master = v;
    for (int i = 0; i < SND_TOTAL; i++)
        if (tracks[i].loaded) SetSoundVolume(tracks[i].snd, tracks[i].vol * master);
}

} // namespace Aud
