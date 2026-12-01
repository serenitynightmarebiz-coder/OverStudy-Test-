// OVERSTUDY — engine contract. Story by Nightmare.
#pragma once
#include "raylib.h"
#include <string>
#include <vector>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <algorithm>

// ---------------------------------------------------------------- constants
static const int BASE_W = 1280;
static const int BASE_H = 720;

// ---------------------------------------------------------------- audio
enum SndId {
    SND_THEME = 0, SND_TICK, SND_HEART, SND_APPLAUSE, SND_WIND, SND_PEN,
    SND_PAGE, SND_CREAK, SND_WHISPER, SND_RING, SND_STEP, SND_THUD,
    SND_CLICK, SND_LAUGH, SND_TOTAL
};

bool TapPressed();   // edge-triggered touch tap (ui.cpp)

namespace Aud {
    void Init();
    void Shutdown();
    void Play(SndId id, float vol = 1.0f);
    void Stop(SndId id);
    void StopAll();
    void SetVolume(SndId id, float v);
    void SetPitch(SndId id, float p);
    bool Playing(SndId id);
    void Update();
    void Master(float v);
}

// ---------------------------------------------------------------- gfx
namespace Gfx {
    extern Font fNarr;   // serif narration
    extern Font fHand;   // handwriting (day counter, crayon)
    extern Font fUI;     // small caps UI

    void Init();
    void Shutdown();

    // 3D pass: lit scene into an offscreen target
    void BeginScene(Camera3D cam);
    void EndScene();
    void SetLight(Vector3 pos, Color col, float range, Color ambient, Color fog, float fogDensity);
    void UseLit(Model& m);   // assign the lit shader to a loaded GLB's materials
    void PushLit();
    Color LitTint();  // per-draw tint for GLB models: the room's light on white           // push lamp/fog/camera state before drawing GLBs
    void SetGrime(float baseY);  // dirt collects at this model's base (world Y)
    void ClearGrime();
    Color Shade(Vector3 at, Color base);

    void EmissiveSphere(Vector3 c, float r, Color col);
    void EmissiveBox(Vector3 c, Vector3 s, Color col);
    // Additive billboard halo around a light. This is the warm accent that
    // reads against a dark field.
    void Glow(Vector3 at, float size, Color col);
    // Flat additive pool of light on the ground under a lamp.
    void LightPool(Vector3 at, float radius, Color col);

    // 2D pass: post-process the scene target, then draw UI on top
    void BeginPost();
    void EndPost();
    void PostUniforms(float vignette, float bw, float desat, float grain, float tilt, float exposure);

    // Surface textures are generated at startup (no asset files ship with the
    // game). They are tiny and point-filtered on purpose: that is what gives
    // surfaces the chunky, hand-made look instead of a smooth photographic one.
    enum TexId {
        TEX_WOOD = 0, TEX_PLASTER, TEX_PAPER, TEX_TILE, TEX_FABRIC, TEX_BOOK,
        TEX_SKIN, TEX_SHOE, TEX_COUNT
    };
    // Textured box: centre + size, tinted by the room lamp and faceted per face.
    void TexBox(Vector3 centre, Vector3 size, TexId t, Color tint, float tilesPerMetre = 1.0f);
    // Textured sphere: DrawSphereEx carries no UVs, so heads and hands would
    // stay flat colour. This emits an rlgl sphere with texture coordinates.
    void TexSphere(Vector3 centre, float radius, TexId t, Color tint, int slices = 10, int rings = 8);
    // Lowest point of a GLB in its own space: callers place props by their base,
    // but not every library asset is authored that way (see gfx.cpp).
    float ModelBaseY(Model& m);
    // Textured quad from four corners (a->b->c->d), for flat surfaces.
    void TexQuad(Vector3 a, Vector3 b, Vector3 c, Vector3 d, TexId t, Color tint,
                 float uRep, float vRep);

    void TextC(const char* txt, Vector2 pos, float size, Color c, Font f);
    float TextW(const char* txt, float size, Font f);
    void Wrap(const std::string& txt, float size, Font f, float maxW, std::vector<std::string>& out);
    void Doodle(int id, float alpha, float scale, Vector2 at);
    void Grain(float amount);
}

// ---------------------------------------------------------------- world
enum RoomId {
    ROOM_NONE = 0, ROOM_AUDITORIUM, ROOM_LIVING, ROOM_STUDY, ROOM_CLASSROOM,
    ROOM_EXAM, ROOM_STAFF, ROOM_TUITION, ROOM_STREET, ROOM_ROOFTOP,
    ROOM_HALL, ROOM_KITCHEN, ROOM_TITLEDESK, ROOM_BLACK,
    ROOM_COURTYARD, ROOM_PLAYGROUND, ROOM_BUSSTOP
};

enum Pose { POSE_STAND = 0, POSE_SIT, POSE_WALK, POSE_HEAD_DOWN, POSE_CRY, POSE_TALK,
            POSE_FALL };   // appended: saves store pose indices, never reorder

struct Person {
    Vector3 pos;
    float yaw = 0;
    int pose = POSE_STAND;
    float anim = 0;
    Color shirt = {60, 70, 90, 255};
    Color skin = {214, 176, 148, 255};
    Color hair = {30, 24, 22, 255};
    float scale = 1.0f;
    bool visible = true;
    bool adult = true;
    const char* glb = nullptr;   // assets/models/<glb>.glb; null = procedural
};

struct Walker {
    Vector3 pos = {0, 0, 0};
    float yaw = 0;
    bool active = false;
    Vector2 boundsMin = {-5, -5};
    Vector2 boundsMax = {5, 5};
    float eyeH = 1.62f;
    float bobPhase = 0;       // advances only while walking (drives head bob
                              // and the "has taken a step" hint test)
};

struct Interactable {
    std::string id;
    std::string label;    // "the desk" - shown in the prompt
    std::string text;     // what the player learns
    Vector3 pos = {0, 0, 0};
    float radius = 1.6f;
    bool found = false;
};

namespace Interact {
    void Init();
    void Clear();
    int Found();
    int Total();
    bool Complete(int required);
    const char* Prompt();
    const std::vector<Interactable>& Items();
    void ResetFound();
    void Update(float dt);
    void DrawWorld();
    void Draw();
    void BuildRoom(RoomId r, int phase);
    void DebugFindAll();
    void AutoFind();          // autoplay: inspect one item at reading pace
}

namespace World {
    void DrawRoom(RoomId r, float t);
    void DrawPerson(const Person& p, float t);
    void RoomBounds(RoomId r, Vector2& mn, Vector2& mx);
    Vector3 SpawnPoint(RoomId r);
    Vector3 FocusPoint(RoomId r);               // what the beat looks at
    void WalkBounds(RoomId r, Vector2& mn, Vector2& mx);
    void DrawBook(float openAmount, float t);   // the title book
}

// ---------------------------------------------------------------- systems
struct StudyQuestion {
    std::string q;
    std::string a[4];
    int correct = 0;
    bool recall = false;      // "you remembered the answer but lost the points"
};

struct StudyConfig {
    int questions = 6;
    int night = 1;
    bool peaceful = true;
    bool gibberish = false;
    float startMin = 0;       // minutes past 23:00
    bool needsFood = false;
};

struct StudyResult {
    int answered = 0;
    int correct = 0;
    bool finished = false;
};

namespace Sys {
    void BuildQuestions(std::vector<StudyQuestion>& out, int n, bool hard);
    std::string Gibberish(const std::string& s, float amount);

    // Hallucination director (spec 7.4). Intensity is a property of the scene,
    // not of the night: night 1 must stay completely silent (verbatim rule),
    // Day 4 gets the first corner-of-the-eye shape, the Day 12 exam hears its
    // name called, Part 2 never stops. Everything it does - whispers, laughter
    // from outside, a creak, a figure standing where nobody should be - is
    // drawn from sounds and models that already ship, so escalation costs
    // nothing and can be retuned in one table below.
    float HalluLevel(const std::string& sceneId);
    float VignetteProg(const std::string& sceneId, bool part2);
    void HalluReset();
    void HalluUpdate(float dt);
    void HalluDraw(float t);
}

// ---------------------------------------------------------------- story
enum StepKind {
    ST_SAY = 0, ST_WALK, ST_CHOICE, ST_STUDY, ST_CARD, ST_FADE, ST_CUT,
    ST_WAIT, ST_DOODLE, ST_FAINT, ST_ROOM, ST_END, ST_THOUGHT, ST_CRY,
    ST_MARKS, ST_BOOK, ST_TITLE, ST_INTERACT, ST_CODE
};

struct Step {
    StepKind kind = ST_SAY;
    std::string text;      // narration / card / hint / option A
    std::string who;       // speaker label (optional)
    std::string b;         // option B text
    int i0 = 0, i1 = 0, i2 = 0;
    float f0 = 0, f1 = 0;
    Vector3 target = {0, 0, 0};
    bool flag = false;
};

struct Scene {
    std::string id;
    RoomId room = ROOM_NONE;
    std::vector<Step> steps;
};

void BuildStory(std::vector<Scene>& out);

// ---------------------------------------------------------------- game state
struct Game {
    std::vector<Scene> scenes;
    int sceneIdx = 0;
    int stepIdx = 0;
    float stepT = 0;
    bool running = true;
    bool paused = false;

    int day = 1;
    bool part2 = false;
    bool ending = false;

    // post-process state
    float vignette = 0.22f, bw = 0.0f, desat = 0.0f, grain = 0.035f, tilt = 0.0f, exposure = 1.0f;

    // Accessibility controls. Court verdict: brightness and volume only, as
    // fixed steps. No pause menu, no quit-to-title, no restart scene - those
    // are narrative escape hatches and this story has no exit.
    int brightStep = 1;      // 0..2 -> 0.75 / 1.00 / 1.30
    int friends = 0;         // 0..100 friends meter (choice screen trades)
    int studyCursor = 0;     // highlighted answer in the study question UI

    int volStep = 2;         // 0..2 -> 0.45 / 0.85 / 1.00
    static float BrightMul(int s) { return s == 0 ? 0.75f : (s == 2 ? 1.30f : 1.00f); }
    static float VolMul(int s) { return s == 0 ? 0.45f : (s == 2 ? 1.00f : 0.85f); }

    // study state
    StudyConfig study;
    StudyResult studyRes;
    bool inStudy = false;
    int focus = 100;
    float clockMin = 0;
    bool lightOn = true;
    int halluc = 0;          // 0..3 director intensity

    // choice state
    bool choiceActive = false;
    int choicePick = -1;
    bool choiceOverride = false;
    float choiceLock = 0;

    // walk state
    Walker walk;
    Camera3D cam;
    bool firstPerson = false;

    // ui
    float fade = 0;          // 0 clear, 1 black
    float fadeTarget = 0;
    bool waitingTap = false;
    std::string sayText, sayWho;
    float sayAlpha = 0;
    std::vector<std::string> sayLines;
    std::string hint;
    float hintAlpha = 0;
    float cardAlpha = 0;
    std::string cardText;
    float cardT = 0;

    // doodles
    float doodleT = 0;
    int doodleId = 0;

    // marks
    int marksLost = 0;
    int marksPercent = 100;

    bool saveExists = false;
    bool completed = false;
    float totalTime = 0;
    float clock = 0;         // global time
};

extern Game G;

// Development-only autoplay: a headless run that taps through dialogue, picks a
// choice and answers every worksheet line, so a full playthrough can be recorded
// and reviewed without a hand on the keyboard. Always false for a normal run.
extern bool g_auto;
extern int g_autoPick;
extern float g_autoSecs;

// main.cpp helpers
void SaveGame();
void LoadGame();
void ResetRun();
void StartScene(int idx);
void AdvanceStep();

// scenes.cpp helpers used by the interpreter
void DrawWorldForStep();
void UpdateWalk(float dt);
void UpdateStudy(float dt);
void DrawStudy();
void DrawChoice();
void DrawNarration();
void UpdateChoice(float dt);
void BeginStudy(const StudyConfig& cfg);
