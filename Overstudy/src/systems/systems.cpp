// OVERSTUDY - systems.cpp : question bank + the gibberish text degradation.
#include "game.h"

// ---------------------------------------------------------------- question bank
// Believable grade-10 material: maths, physics, chemistry, biology, English.
// `recall` questions are the game's central tragedy: the player KNOWS the answer
// but the supporting points are missing, so the mark is lost anyway.
struct QBank { const char* q; const char* a[4]; int correct; bool recall; };

static const QBank kBank[] = {
    // maths
    { "Solve for x:  3x + 7 = 22",                       { "x = 3", "x = 5", "x = 7", "x = 15" }, 1, false },
    { "What is the value of sin 30° ?",                 { "√3/2", "1/2", "1", "√2/2" }, 1, false },
    { "Factorise:  x² - 9",                             { "(x-3)(x+3)", "(x-9)(x+1)", "(x-3)²", "x(x-9)" }, 0, false },
    { "The sum of the interior angles of a pentagon is",{ "360°", "540°", "720°", "180°" }, 1, false },
    { "If f(x) = 2x² - 3, what is f(4)?",               { "13", "29", "32", "61" }, 1, false },
    { "A quadratic has discriminant 0. Its roots are",  { "real and equal", "real and distinct", "imaginary", "undefined" }, 0, false },
    { "Simplify:  (2³)²",                               { "32", "64", "12", "16" }, 1, false },
    // physics
    { "SI unit of electric current is the",             { "volt", "ohm", "ampere", "watt" }, 2, false },
    { "A body moves 10 m in 2 s. Its average speed is", { "2 m/s", "5 m/s", "10 m/s", "20 m/s" }, 1, false },
    { "Light travels fastest in",                       { "water", "glass", "vacuum", "air" }, 2, false },
    { "The device that converts electrical energy to mechanical is a", { "generator", "motor", "transformer", "battery" }, 1, false },
    { "Ohm's law states that V equals",                 { "I/R", "IR", "R/I", "I²R" }, 1, false },
    // chemistry
    { "The chemical symbol for sodium is",              { "S", "So", "Na", "N" }, 2, false },
    { "pH 7 at 25°C means the solution is",             { "acidic", "basic", "neutral", "saturated" }, 2, false },
    { "Which gas is produced when a metal reacts with an acid?", { "oxygen", "hydrogen", "nitrogen", "chlorine" }, 1, false },
    { "The number of electrons in a neutral carbon atom is", { "4", "6", "12", "14" }, 1, false },
    // biology
    { "The powerhouse of the cell is the",              { "nucleus", "mitochondrion", "ribosome", "vacuole" }, 1, false },
    { "Photosynthesis mainly occurs in the",            { "root", "stem", "leaf", "flower" }, 2, false },
    { "Human blood is pumped by the",                   { "lungs", "liver", "heart", "kidney" }, 2, false },
    { "DNA stands for",                                 { "deoxyribonucleic acid", "dinucleic acid", "deoxyribose nucleic atom", "double nucleic acid" }, 0, false },
    // english
    { "Choose the correct form:  She ___ to school every day.", { "go", "goes", "going", "gone" }, 1, false },
    { "The opposite of 'reluctant' is",                 { "unwilling", "eager", "hesitant", "slow" }, 1, false },
    { "Identify the adverb:  He ran quickly.",          { "He", "ran", "quickly", "none" }, 2, false },

    // ---- recall questions: answer known, points missing -------------------
    { "State the three laws of motion and give one example of each.", { "Newton's laws", "Kepler's laws", "Ohm's law", "Boyle's law" }, 0, true },
    { "Explain the process of photosynthesis in detail.", { "light + CO₂ + H₂O → glucose + O₂", "respiration", "osmosis", "transpiration" }, 0, true },
    { "Derive the quadratic formula from ax² + bx + c = 0.", { "x = (-b ± √(b²-4ac)) / 2a", "x = -b/2a", "x = b²-4ac", "x = √(b²+4ac)" }, 0, true },
    { "Describe the structure of an atom, including subatomic particles.", { "protons, neutrons, electrons", "molecules", "ions only", "cells" }, 0, true },
    { "Prove that the sum of angles in a triangle is 180°.", { "draw a parallel line", "measure with a protractor", "assume it", "use Pythagoras" }, 0, true },
    { "Explain why the sky appears blue, with reference to scattering.", { "Rayleigh scattering", "reflection", "refraction", "absorption" }, 0, true },
};

void Sys::BuildQuestions(std::vector<StudyQuestion>& out, int n, bool hard) {
    out.clear();
    int total = (int)(sizeof(kBank) / sizeof(kBank[0]));
    // deterministic-ish shuffle so a replay is not identical but stays stable
    int start = (int)(G.clock * 7.0f) % total;
    int step = 5;
    if (hard) step = 3;

    for (int i = 0; i < n; i++) {
        int idx = (start + i * step) % total;
        // recall questions cluster in the later part of a session
        if (i >= n / 2) {
            int recallStart = 0;
            for (int k = 0; k < total; k++) if (kBank[k].recall) { recallStart = k; break; }
            int span = total - recallStart;
            idx = recallStart + ((start + i * 3) % span);
        }
        StudyQuestion q;
        q.q = kBank[idx].q;
        for (int a = 0; a < 4; a++) q.a[a] = kBank[idx].a[a];
        q.correct = kBank[idx].correct;
        q.recall = kBank[idx].recall;
        out.push_back(q);
    }
}

// ---------------------------------------------------------------- gibberish
// The book's text stops being language. Vowels decay first, then consonants
// collapse into the same few glyphs — the way words look when you are too tired
// to read them.
std::string Sys::Gibberish(const std::string& s, float amount) {
    if (amount <= 0.001f) return s;
    static const char* glyphs = "▚▞▒░▓◆◇▪▫≈≠∞§¶";
    static const char* vowels = "aeiouAEIOU";
    std::string r;
    r.reserve(s.size() + 16);
    for (size_t i = 0; i < s.size(); i++) {
        char c = s[i];
        if (c == ' ' || c == '\n') { r += c; continue; }
        // stable pseudo-random per character
        unsigned h = (unsigned)(i * 2654435761u) ^ (unsigned)((int)(amount * 1000.0f) * 40503u);
        float roll = (float)((h >> 8) % 1000) / 1000.0f;
        if (roll < amount) {
            bool isVowel = false;
            for (int v = 0; v < 10; v++) if (vowels[v] == c) { isVowel = true; break; }
            if (isVowel || roll < amount * 0.55f) {
                // multi-byte glyph: copy all of its UTF-8 bytes. Writing only the
                // lead byte (r[i] = g[0]) produced invalid UTF-8, which raylib's
                // font code renders as garbage/replacement glyphs.
                const char* g = glyphs + (h % 11) * 3;
                r.append(g, 3);
            } else {
                r += (char)('a' + (h % 26));
            }
        } else {
            r += c;
        }
    }
    return r;
}

// ------------------------------------------------------- hallucination director
// Spec 7.4 lists the whole escalation in one sentence: "audio (his name called
// from nowhere, whispers at the edge of hearing, friends' laughter outside);
// visual (corner-of-eye figures, moving words in books, childish doodle
// flashes). Intensity curve: NOTHING on night 1 (verbatim rule), subtle by
// Day 4, heavy by Day 12, constant in Part 2."
//
// The moving words and the doodle flashes already exist (Sys::Gibberish in the
// study page, ST_DOODLE on the breaks). This adds the two that were missing:
// the whispers and the figure in the corner of the eye.

extern bool g_captureMode;   // main.cpp: --shot / --auto runs only

namespace {
struct HalluCfg { float level; float audioGap; float sightGap; };

// Scene id -> intensity. 0 keeps a beat completely quiet: night 1 of overstudy
// is peaceful by the author's own words, and the days before the first exam are
// supposed to feel normal so that the Day 4 shape lands.
HalluCfg CfgFor(const std::string& id) {
    struct Row { const char* id; float lvl; float ag; float sg; };
    static const Row rows[] = {
        // The curve is sleep deprivation measured in NIGHTS, not in hours or in
        // elapsed story time. One late night is a bad night; hallucinations need
        // an unhealthy pattern - roughly three nights of it - before anything
        // small starts (five hours a night for a week is what does this to a
        // person, and the master prompt puts the first subtle ones at Day 4).
        // So Day 1 through Day 3 stay at zero, including every daytime beat.
        { "prologue",     0.00f, 99.0f, 99.0f },
        { "day1_home",    0.00f, 99.0f, 99.0f },  // nothing. this is still an ordinary day
        { "day1_choice",  0.00f, 99.0f, 99.0f },  // only his friends, really outside
        { "day1_study",   0.00f, 99.0f, 99.0f },  // night 1: completely peaceful
        { "day1_night",   0.00f, 99.0f, 99.0f },  // the timetable evening, still clear
        { "day1_morning", 0.00f, 99.0f, 99.0f },  // one bad night is not deprivation
        { "day1_office",  0.00f, 99.0f, 99.0f },
        { "day1_cry",     0.00f, 99.0f, 99.0f },
        { "day2",         0.00f, 99.0f, 99.0f },  // second sleepless night: the faint
        { "day3",         0.00f, 99.0f, 99.0f },  // rest. still nothing to hear
        { "day3_school",  0.00f, 99.0f, 99.0f },  // school, daytime, still clean
        { "day4",         0.26f, 22.0f, 34.0f },  // third night: the first small shape
        { "day5to11",     0.46f, 15.0f, 26.0f },  // the pattern is established now
        { "day12",        0.80f, 10.0f, 18.0f },  // "someone calling your name"
        { "day16",        0.68f, 12.0f, 22.0f },
        { "day18_tuition",0.72f, 11.0f, 22.0f },
        { "day18_results",0.52f, 16.0f, 34.0f },  // staff room, three adults, daytime
        { "part2",        0.90f,  8.0f, 16.0f },
        { "part2b",       1.00f,  6.0f, 14.0f },
        { "day40",        0.95f,  7.0f, 15.0f },
        { "confession",   0.58f, 14.0f, 99.0f },  // one quiet street, no figure
        { "day47",        1.00f,  6.0f, 12.0f },
    };
    for (const Row& r : rows) if (id == r.id) return HalluCfg{ r.lvl, r.ag, r.sg };
    return HalluCfg{ 0.0f, 99.0f, 99.0f };
}

HalluCfg g_cfg{ 0.0f, 99.0f, 99.0f };
float g_audioIn = 4.0f;      // seconds until the next sound
float g_sightIn = 8.0f;      // seconds until the next figure
float g_sightUp = 0.0f;      // remaining seconds the figure is on screen
Vector3 g_sightPos{ 0, 0, 0 };
float g_sightYaw = 0.0f;
int   g_sightWhich = 3;
int   g_event = 0;
}  // namespace

namespace {
// Stand a figure somewhere in the room he is least likely to be looking. Also
// used by the Day 10 beat, where the story says he is looking straight at it.
void SpawnSighting(bool inView = false, Vector3 at = Vector3{ 0, 0, 0 }) {
    // Place it in the corner of the room he is least likely to be facing: far
    // from the camera and well off the view axis. In a small room a relative
    // offset just lands on the furniture, so the corners are the anchor.
    // G.cam is filled by the draw pass, so on the first update of a scene
    // (and on the first frame of a capture) it can still be zeroed. Fall back
    // to where the player stands and what the room is about, which is the same
    // thing the camera will be pointed at a frame later.
    Camera3D c = G.cam;
    if (fabsf(c.target.x - c.position.x) < 0.001f && fabsf(c.target.z - c.position.z) < 0.001f) {
        c.position = Vector3{ G.walk.pos.x, G.walk.pos.y + G.walk.eyeH, G.walk.pos.z };
        c.target = World::FocusPoint(G.scenes[G.sceneIdx].room);
    }
    float fx = c.target.x - c.position.x, fz = c.target.z - c.position.z;
    float fl = sqrtf(fx * fx + fz * fz); if (fl < 0.001f) { fx = 0; fz = 1; fl = 1; }
    fx /= fl; fz /= fl;

    Vector2 mn{ -6, -6 }, mx{ 6, 6 };
    World::RoomBounds(G.scenes[G.sceneIdx].room, mn, mx);
    const float ix = (mx.x - mn.x) * 0.18f, iz = (mx.y - mn.y) * 0.18f;
    const float cx[4] = { mn.x + ix, mx.x - ix, mn.x + ix, mx.x - ix };
    const float cz[4] = { mn.y + iz, mn.y + iz, mx.y - iz, mx.y - iz };
    float px = mx.x, pz = mx.y, best = -1e9f;
    const bool pinned = (at.x != 0.0f || at.z != 0.0f);
    if (pinned) { px = at.x; pz = at.z; }
    for (int i = 0; i < 4 && !pinned; i++) {
        float dx = cx[i] - c.position.x, dz = cz[i] - c.position.z;
        float d = sqrtf(dx * dx + dz * dz);
        if (d < 1.9f) continue;                       // never in his face
        // far away is good; straight ahead is bad; straight behind is worst,
        // because a shape behind him is never seen at all.
        float along = (dx * fx + dz * fz) / std::max(0.001f, d);
        if (inView && (along < 0.25f || along > 0.95f)) continue;   // must be seen
        float score = d * (0.55f + 0.75f * (1.0f - fabsf(along)));
        if (inView) score = d * (1.0f - 0.45f * along);              // favour the edges
        if (score > best) { best = score; px = cx[i]; pz = cz[i]; }
    }
    g_sightPos = Vector3{ px, 0.0f, pz };
    g_sightYaw = atan2f(c.position.x - px, c.position.z - pz);
    g_sightWhich = 3 + (int)(G.clock * 13.0f) % 3;
    g_sightUp = 0.35f + g_cfg.level * 0.55f;
    if (getenv("OV_DEBUG"))
        TraceLog(LOG_INFO, "hallu sight pos=(%.2f,%.2f) campos=(%.2f,%.2f) bounds=(%.1f..%.1f, %.1f..%.1f) inView=%d",
                 px, pz, G.cam.position.x, G.cam.position.z, mn.x, mx.x, mn.y, mx.y, inView ? 1 : 0);
}
}  // namespace

float Sys::HalluLevel(const std::string& sceneId) { return CfgFor(sceneId).level; }

// How far into the story we are, for effects the author ties to a date: the
// vignette is BORN at the Day 12 exam and grows to tunnel vision by the rooftop.
// This lived as an if-chain inside the draw pass, so the study minigame could
// not see it and drove its own floor from night 1 - night 1 ended up more
// closed-in (0.439) than the exam that is supposed to give birth to the effect
// (0.300). One function, two callers, one curve.
float Sys::VignetteProg(const std::string& sceneId, bool part2) {
    if (sceneId == "day12") return 0.30f;
    if (sceneId == "day16" || sceneId == "day18_tuition" || sceneId == "day18_results") return 0.42f;
    if (sceneId == "confession" || sceneId == "day40" || sceneId == "part2b") return 0.70f;
    if (sceneId == "day47") return 1.00f;
    return part2 ? 0.60f : 0.0f;                 // flat before Day 12
}

void Sys::HalluReset() {
    g_cfg = CfgFor(G.sceneIdx >= 0 && G.sceneIdx < (int)G.scenes.size()
                       ? G.scenes[G.sceneIdx].id : std::string());
    // The first sound of a scene arrives a little late, so it never lands on the
    // opening line; the first figure later still, so a room can be read first.
    g_audioIn = 4.5f + (1.0f - g_cfg.level) * 9.0f;
    g_sightIn = g_cfg.sightGap * 0.35f;
    g_sightUp = 0.0f;
}

void Sys::HalluUpdate(float dt) {
    // Capture hook: OV_HALLU=1 pins the next figure on screen so an art check
    // can see what the player only ever catches for half a second. OV_HALLU=2
    // keeps it there for framing. Never set in a normal run.
    if (g_captureMode && getenv("OV_HALLU")) {
        if (g_cfg.level <= 0.005f) g_cfg = HalluCfg{ 0.6f, 99.0f, 99.0f };
        g_sightIn = 0.0f;
        if (g_sightUp > 0.0f && getenv("OV_HALLU")[0] == '2') g_sightUp = 999.0f;
        if (g_sightUp <= 0.0f) { SpawnSighting(true); g_sightUp = 999.0f; }
    }
    if (g_cfg.level <= 0.005f) return;

    // Day 10 is the first hallucination he catches himself having. The beat owns
    // its own figure: while the line says someone is standing in the doorway, one
    // is; the next line is him looking up to nothing, so it is removed. Keyed to
    // the step text so the picture and the sentence cannot drift apart.
    if (G.sceneIdx >= 0 && G.sceneIdx < (int)G.scenes.size() &&
        G.scenes[G.sceneIdx].id == "day5to11" &&
        G.stepIdx >= 0 && G.stepIdx < (int)G.scenes[G.sceneIdx].steps.size()) {
        const std::string& txt = G.scenes[G.sceneIdx].steps[G.stepIdx].text;
        if (txt.rfind("There is someone standing", 0) == 0) {
                        // The study is small and the desk chair sits between camera and far
            // corner, so this beat names its spot: the gap between the bed and
            // the desk, which the camera actually sees.
            if (g_sightUp <= 0.0f) { SpawnSighting(true, Vector3{ -1.25f, 0.0f, -1.38f }); g_sightUp = 6.0f; }
        } else if (txt.rfind("You look up", 0) == 0) {
            g_sightUp = 0.0f;
            g_sightIn = 45.0f;   // and not one for the rest of the evening
        }
    }

    // ---- hearing things
    g_audioIn -= dt;
    if (g_audioIn <= 0.0f) {
        g_audioIn = g_cfg.audioGap * (0.62f + 0.76f * ((int)(G.clock * 91.0f) % 100) / 100.0f);
        const float v = 0.22f + g_cfg.level * 0.34f;
        g_event = (g_event + 1) % 3;
        if (g_event == 0) {
            // his name, called from a direction that does not exist
            Aud::Play(SND_WHISPER, v);
        } else if (g_event == 1 && G.sceneIdx >= 0 && G.sceneIdx < (int)G.scenes.size() &&
                   (G.scenes[G.sceneIdx].room == ROOM_STREET ||
                    G.scenes[G.sceneIdx].room == ROOM_STUDY ||
                    G.scenes[G.sceneIdx].room == ROOM_LIVING ||
                    G.scenes[G.sceneIdx].room == ROOM_EXAM ||
                    G.scenes[G.sceneIdx].room == ROOM_CLASSROOM ||
                    G.scenes[G.sceneIdx].room == ROOM_TUITION ||
                    G.scenes[G.sceneIdx].room == ROOM_AUDITORIUM) &&
                   g_cfg.level >= 0.25f) {
            // friends outside, still laughing at something he is not part of
            Aud::Play(SND_LAUGH, v * 0.7f);
        } else {
            // the house settling. Or not settling.
            Aud::Play(SND_CREAK, v * 0.8f);
        }
    }

    // ---- seeing things
    if (g_sightUp > 0.0f) {
        g_sightUp -= dt;
        return;
    }
    g_sightIn -= dt;
    if (g_sightIn > 0.0f) return;
    g_sightIn = g_cfg.sightGap * (0.7f + 0.9f * ((int)(G.clock * 57.0f) % 100) / 100.0f);

    SpawnSighting();
}

void Sys::HalluDraw(float t) {
    if (g_sightUp <= 0.0f) return;
    if (getenv("OV_DEBUG") && (int)(G.clock * 60.0f) % 30 == 0)
        TraceLog(LOG_INFO, "hallu draw pos=(%.2f,%.2f) which=%d up=%.2f", g_sightPos.x, g_sightPos.z, g_sightWhich, g_sightUp);
    Person p;
    p.pos = g_sightPos;
    p.yaw = g_sightYaw;
    p.pose = POSE_STAND;
    p.anim = t;
    p.scale = 1.0f;
    p.visible = true;
    static char buf[40];
    // The picker used to ask for person_crowd_5, which build_cast.py never wrote
    // (the files on disk are the base model and _3/_4). PersonModel() remembers a
    // miss and returns null, so the figure silently vanished for a third of its
    // appearances. Cycle the three files that exist.
    static const char* const kCrowd[3] = { "person_crowd", "person_crowd_3", "person_crowd_4" };
    snprintf(buf, sizeof(buf), "%s", kCrowd[g_sightWhich % 3]);
    p.glb = buf;
    World::DrawPerson(p, t);
}
