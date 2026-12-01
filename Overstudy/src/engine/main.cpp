// OVERSTUDY - main.cpp : window, interpreter, camera, lighting, walking, save.
// Story by Nightmare.
#include "game.h"
#if defined(__ANDROID__)
#include <filesystem>
#endif
#include "log.h"
#include "recorder.h"

#if defined(__ANDROID__)
#include <android_native_app_glue.h>
#include <cstdio>
#endif

Game G;

// ---------------------------------------------------------------- ui scale
float UiScale() {
    float s = GetScreenHeight() / (float)BASE_H;
    return (s < 0.45f) ? 0.45f : s;
}

// ---------------------------------------------------------------- save
static const char* kSavePath = "overstudy.sav";
bool g_captureMode = false;   // set by --shot/--auto; gates the OV_* hooks
// Autoplay (--auto <secs> [a|b]): the game plays itself, tapping through steps
// and picking choices, for a fixed wall-clock budget. a/b pick between the two
// story branches where choices diverge.
bool g_auto = false;
int g_autoPick = 0;
float g_autoSecs = 0;
static bool g_shot = false;
static int g_shotScene = 0, g_shotFrames = 90;

// Disorientation state (see the update block): a slow swim in the head that
// starts with sleep debt, long before anything is ever seen. `g_headT` counts
// down to the next headache - they are occasional by design, not a constant
// effect, because a constant headache stops being information.
static float g_sway = 0.0f;
static float g_dizzy = 0.0f;
static float g_headT = 26.0f;
static float g_headPulse = 0.0f;

void SaveGame() {
    if (g_captureMode) return;
    FILE* f = fopen(kSavePath, "wb");
    if (!f) return;
    int sc = G.sceneIdx, st = G.stepIdx, day = G.day;
    int p2 = G.part2 ? 1 : 0, done = G.completed ? 1 : 0;
    fwrite("OVST", 1, 4, f);
    fwrite(&sc, sizeof(int), 1, f);
    fwrite(&st, sizeof(int), 1, f);
    fwrite(&day, sizeof(int), 1, f);
    fwrite(&p2, sizeof(int), 1, f);
    fwrite(&done, sizeof(int), 1, f);
    // Accessibility settings, appended after the original fields so saves from
    // before this existed still load (LoadGame treats a short read as default).
    fwrite(&G.brightStep, sizeof(int), 1, f);
    fwrite(&G.volStep, sizeof(int), 1, f);
    fclose(f);
    G.saveExists = true;
    Log::Event("SAVE", "scene=%d step=%d day=%d part2=%d done=%d", sc, st, day, p2, done);
}

void LoadGame() {
    FILE* f = fopen(kSavePath, "rb");
    if (!f) { G.saveExists = false; return; }
    char magic[4] = {0};
    if (fread(magic, 1, 4, f) != 4 || strncmp(magic, "OVST", 4) != 0) { fclose(f); return; }
    int sc = 0, st = 0, day = 1, p2 = 0, done = 0;
    bool valid = fread(&sc, sizeof(int), 1, f) == 1 &&
                 fread(&st, sizeof(int), 1, f) == 1 &&
                 fread(&day, sizeof(int), 1, f) == 1 &&
                 fread(&p2, sizeof(int), 1, f) == 1 &&
                 fread(&done, sizeof(int), 1, f) == 1;
    // Optional tail: absent in saves written before accessibility settings existed.
    int bs = 1, vs = 2;
    if (fread(&bs, sizeof(int), 1, f) != 1 || bs < 0 || bs > 2) bs = 1;
    if (fread(&vs, sizeof(int), 1, f) != 1 || vs < 0 || vs > 2) vs = 2;
    fclose(f);
    if (!valid || sc < 3 || sc >= (int)G.scenes.size() || st < 0 ||
        st >= (int)G.scenes[sc].steps.size() || day < 1 || day > 47 ||
        (p2 != 0 && p2 != 1) || (done != 0 && done != 1)) {
        G.saveExists = false;
        return;
    }
    G.sceneIdx = sc; G.stepIdx = st; G.day = day;
    G.part2 = (p2 != 0); G.completed = (done != 0);
    G.brightStep = bs; G.volStep = vs;
    G.saveExists = true;
    Log::Event("LOAD", "scene=%d step=%d day=%d part2=%d done=%d", sc, st, day, p2, done);
}

void ResetRun() {
    G.day = 1; G.part2 = false; G.ending = false;
    G.vignette = 0.22f; G.bw = 0.0f; G.desat = 0.0f; G.grain = 0.035f;
    G.tilt = 0.0f; G.exposure = 1.0f;
    G.marksLost = 0; G.marksPercent = 100;
    G.inStudy = false; G.choiceActive = false; G.firstPerson = false;
    G.fade = 1.0f; G.fadeTarget = 1.0f;
    G.totalTime = 0;
}

// ---------------------------------------------------------------- recorder hooks
// Declared up here because AdvanceStep (below) logs through them.
static int g_frame = 0;

static const char* StepKindName(StepKind k) {
    switch (k) {
        case ST_SAY:    return "say";
        case ST_WALK:   return "walk";
        case ST_CHOICE: return "choice";
        case ST_STUDY:  return "study";
        case ST_CARD:   return "card";
        case ST_FADE:   return "fade";
        case ST_CUT:    return "cut";
        case ST_TITLE:  return "title";
        case ST_BOOK:   return "book";
        case ST_WAIT:   return "wait";
        case ST_DOODLE: return "doodle";
        case ST_ROOM:   return "room";
        case ST_THOUGHT:return "thought";
        case ST_CRY:    return "cry";
        case ST_MARKS:  return "marks";
        case ST_INTERACT: return "interact";
        case ST_CODE:   return "code";
        default:        return "?";
    }
}

// Metres walked during the current roam beat. The playthrough gate reads the
// per-beat ROAM log lines: a machine that reaches the objectives without
// covering ground is a teleport, not a walk, and this is what proves otherwise.
static float g_roamWalked = 0.0f;

// ---------------------------------------------------------------- scene flow
static void PlacePlayer(RoomId room, bool keepFirstPerson);

// Which escalation tier a scene's inspection text belongs to: 0 = early
// Part 1, 1 = the exam stretch, 2 = Part 2's black-and-white era. Kept as an
// id list (the same pattern the validate gate uses for its Part 1/Part 2
// override rule) so scene renumbering cannot silently shift the phase.
static int InteractPhase(const std::string& id) {
    if (id == "part2" || id == "part2b" || id == "confession" || id == "day40" ||
        id == "day47" || id == "day19" || id == "day22") return 2;
    if (id == "day12" || id == "day16" || id == "day18_tuition" || id == "day18_results") return 1;
    return 0;
}

void StartScene(int idx) {
    if (idx < 0 || idx >= (int)G.scenes.size()) { G.running = false; return; }
    Log::Event("SCENE", "start %d '%s'", idx, G.scenes[idx].id.c_str());
    G.sceneIdx = idx;
    G.stepIdx = -1;
    G.sayText.clear(); G.sayAlpha = 0; G.waitingTap = false;
    G.cardAlpha = 0; G.cardT = 0; G.hintAlpha = 0;
    G.choiceActive = false; G.inStudy = false; G.firstPerson = false;
    G.stepT = 0;
    Sys::HalluReset();
    Aud::SetPitch(SND_THEME, 1.0f);
    Aud::SetVolume(SND_THEME, 1.0f);

    const Scene& s = G.scenes[idx];
    // Part 2 is a story section, not a scene index. These are appended out of
    // story order (day1_night is idx 25, day5to11 is 22), so `idx >= 17` put the
    // Part 2 black-and-white filter on Day 1's timetable evening and on the
    // Day 5-11 loop. Named here, and it is the same list --validate counts
    // overrides with.
    G.part2 = (s.id == "part2" || s.id == "part2b" || s.id == "confession" ||
               s.id == "day40" || s.id == "day47");
    if (s.id == "book") G.completed = true;
    // The final cut stays black until the book reveal; menus start clear.
    G.fade = s.id == "book" ? 1.0f : 0.0f;
    G.fadeTarget = G.fade;
    if (s.room != ROOM_NONE) {
        // a scene's first room is its default backdrop
        PlacePlayer(s.room, true);
    }
    AdvanceStep();
}

// Put the player in a room, facing what the room is about. Used by StartScene and
// by the mid-scene ST_ROOM switch, so a beat that moves from the bedroom to the
// classroom does not leave the camera on the bedroom wall.
static void PlacePlayer(RoomId room, bool keepFirstPerson) {
    G.walk.pos = World::SpawnPoint(room);
    G.walk.yaw = 0.0f;
    World::RoomBounds(room, G.walk.boundsMin, G.walk.boundsMax);
    if (room == ROOM_BLACK || room == ROOM_TITLEDESK) {
        G.firstPerson = false;
        return;
    }
    Vector3 f = World::FocusPoint(room);
    float dx = f.x - G.walk.pos.x;
    float dz = f.z - G.walk.pos.z;
    if (fabsf(dx) > 0.01f || fabsf(dz) > 0.01f) G.walk.yaw = atan2f(dx, dz);
    // Rooms are walkable from the first frame except at the two plates that are
    // deliberately not places (the disclaimer/devnote black screen and the title
    // book). The old rule was "walk only during a WalkTo step", which left the
    // player staring at a locked camera for most of the story.
    if (keepFirstPerson) G.firstPerson = true;
}

void AdvanceStep() {
    // The recorder is wired here because every narrative event funnels
    // through AdvanceStep: scene change, choice picked, walk, study, fade.
    // Logging it at the transition point means the timeline stays in sync with
    // the render even if the draw code moves around.
    if (Rec::Active()) {
        const Step& prev = (G.stepIdx >= 0 && G.stepIdx < (int)G.scenes[G.sceneIdx].steps.size())
            ? G.scenes[G.sceneIdx].steps[G.stepIdx] : Step{};
        Rec::LogEvent(StepKindName(prev.kind), prev.text.c_str(), G.sceneIdx, G.stepIdx, g_frame);
    }

    G.stepIdx++;
    G.stepT = 0;
    G.sayAlpha = 0;
    G.waitingTap = false;
    G.cardAlpha = 0;
    G.choiceActive = false;

    const Scene& s = G.scenes[G.sceneIdx];
    if (G.stepIdx < (int)s.steps.size()) {
        const Step& cur = s.steps[G.stepIdx];
        Log::Event("STEP", "scene=%d step=%d kind=%s fp=%d", G.sceneIdx, G.stepIdx,
                   StepKindName(cur.kind), G.firstPerson ? 1 : 0);
    }
    if (G.stepIdx >= (int)s.steps.size()) {
        // fall off the end -> next scene
        if (G.sceneIdx + 1 < (int)G.scenes.size()) StartScene(G.sceneIdx + 1);
        else G.running = false;
        return;
    }

    const Step& st = s.steps[G.stepIdx];
    G.stepT = 0;

    switch (st.kind) {
        case ST_SAY:
            G.sayText = st.text;
            G.sayWho = st.who;
            G.waitingTap = true;
            break;
        case ST_WALK:
            G.firstPerson = true;
            G.hint = st.text;
            G.hintAlpha = 1.0f;
            G.walk.pos = World::SpawnPoint((RoomId)s.room);
            // Face the destination. yaw reset to 0 on every scene start, so every
            // walk beat used to open with the camera looking away from the goal -
            // the game's one navigation affordance (the warm pool on the floor)
            // sat behind the player and the street/rooftop beats began on empty
            // geometry. Same formula the interact step uses to face its props.
            {
                float dx = st.target.x - G.walk.pos.x;
                float dz = st.target.z - G.walk.pos.z;
                if (fabsf(dx) > 0.01f || fabsf(dz) > 0.01f) G.walk.yaw = atan2f(dx, dz);
            }
            break;
        case ST_CHOICE:
            G.choiceActive = true;
            G.choicePick = -1;
            G.choiceOverride = false;
            G.choiceLock = 0;
            break;
        case ST_INTERACT:
            // The search beat, for real this time: the player's own legs and
            // eyes. Spawn where the room puts a player, hand over the camera
            // (WASD / left-side joystick, drag to look), and make them walk to
            // what matters. The first cut of this step kept the cinematic rig
            // and auto-found items from a fixed camera - which is exactly how
            // the game became a visual novel with walking cutscenes.
            G.firstPerson = true;
            PlacePlayer((RoomId)s.room, true);   // spawn + bounds + face the room's focus
            G.hint = st.text.empty() ? "WASD / left side: walk   .   drag: look   .   tap what matters" : st.text;
            G.hintAlpha = 1.0f;
            Interact::BuildRoom((RoomId)s.room, InteractPhase(s.id));
            Interact::ResetFound();
            g_roamWalked = 0.0f;
            break;
        case ST_STUDY: {
            // The desk is a UI overlay, not a place you move: without this the
            // global firstPerson stayed true from the previous walk beat and the
            // control-share telemetry counted the minigame as free movement.
            G.firstPerson = false;
            StudyConfig c;
            c.questions = st.i0 > 0 ? st.i0 : 6;
            c.night = st.i1;
            c.peaceful = st.flag;
            c.gibberish = st.f0 > 0.5f;
            c.needsFood = st.i2 != 0;
            BeginStudy(c);
            break;
        }
        case ST_CARD:
            G.cardText = st.text;
            G.cardT = 0;
            if (st.text.compare(0, 4, "DAY ") == 0) {
                int day = atoi(st.text.c_str() + 4);
                if (day >= 1 && day <= 47) G.day = day;
            }
            break;
        case ST_THOUGHT:
            G.cardText = st.text;
            G.cardT = 0;
            break;
        case ST_FAINT:
            G.tilt = 1.0f;
            Aud::Play(SND_THUD, 0.8f);
            // The sound of the room dropping away, as the spec asks: the theme
            // detunes and sinks instead of stopping, so the cut lands on a
            // fading note rather than silence.
            Aud::SetPitch(SND_THEME, 0.55f);
            Aud::SetVolume(SND_THEME, 0.22f);
            G.fadeTarget = 1.0f;
            break;
        case ST_CUT:
            G.fade = 1.0f; G.fadeTarget = 1.0f;
            Aud::StopAll();
            break;
        case ST_BOOK:
            G.fade = 0.0f; G.fadeTarget = 0.0f;
            Aud::Play(SND_PAGE, 0.7f);
            break;
        case ST_MARKS:
            G.marksPercent = st.i0;
            G.marksLost = st.i1;
            break;
        case ST_END:
            StartScene(st.i0);
            return;
        default: break;
    }
    // Save at safe scene boundaries. Continue replays the scene from its start
    // so study/choice state is reconstructed rather than partially restored.
    if (G.sceneIdx >= 3) SaveGame();
}

// ---------------------------------------------------------------- camera
static Camera3D CinematicCam(RoomId r, float t) {
    Camera3D c = {0};
    c.up = Vector3{0, 1, 0};
    c.fovy = 55.0f;
    c.projection = CAMERA_PERSPECTIVE;
    // a very slow push-in everywhere: the camera is always leaning closer
    float push = 1.0f - 0.035f * (1.0f - cosf(t * 0.06f));

    switch (r) {
            c.position = Vector3{ 0.95f * push, 1.42f, 2.05f * push };
            c.target   = Vector3{ -0.05f, 0.92f, -0.35f };
            break;
        case ROOM_LIVING:
            c.position = Vector3{ 0.10f, 1.48f, 2.30f * push };
            c.target   = Vector3{ 0.0f, 1.15f, -1.20f };
            break;
        case ROOM_AUDITORIUM:
            c.position = Vector3{ 0.15f, 1.62f, 0.85f };
            c.target   = Vector3{ 0.0f, 1.30f, 4.20f };
            break;
        case ROOM_CLASSROOM:
            c.position = Vector3{ 0.0f, 1.50f, 2.75f * push };
            c.target   = Vector3{ 0.0f, 1.20f, -2.20f };
            break;
        case ROOM_EXAM:
            // Look down the rows from the aisle: at 1.46 m with a 1.00 m target
            // the nearest row filled the bottom third and the grid of desks read
            // as clutter rather than rows.
            c.position = Vector3{ 0.0f, 1.55f, 3.45f * push };
            c.target   = Vector3{ 0.0f, 0.95f, -1.90f };
            break;
        case ROOM_STAFF:
            // the window is on the right wall and used to be cut by the frame
            // edge in every shot; the camera now stands off-centre so it fits
            c.position = Vector3{ -0.35f, 1.44f, 1.80f * push };
            c.target   = Vector3{ 1.10f, 1.18f, -0.70f };
            break;
        case ROOM_TUITION:
            c.position = Vector3{ 0.0f, 1.42f, 1.70f * push };
            c.target   = Vector3{ 0.0f, 1.10f, -1.70f };
            break;
        case ROOM_STREET:
            c.position = Vector3{ -1.80f, 1.62f, 9.0f };
            c.target   = Vector3{ -1.20f, 1.40f, -2.0f };
            break;
        case ROOM_ROOFTOP:
            c.position = Vector3{ 0.0f, 1.62f, 4.60f * push };
            c.target   = Vector3{ 0.0f, 1.30f, -6.20f };
            break;
        case ROOM_HALL:
            c.position = Vector3{ 0.0f, 1.58f, 3.60f };
            c.target   = Vector3{ 0.0f, 1.35f, -3.20f };
            break;
        case ROOM_KITCHEN:
            c.position = Vector3{ 0.0f, 1.52f, 1.45f };
            c.target   = Vector3{ 0.0f, 1.05f, -1.50f };
            break;
        case ROOM_TITLEDESK:
            // the slow, almost imperceptible push-in on the closed book
            c.position = Vector3{ 0.0f, 0.99f - 0.02f * sinf(t * 0.10f), 1.05f * push };
            c.target   = Vector3{ 0.0f, 0.80f, 0.0f };
            c.fovy = 42.0f;
            break;
        default:
            c.position = Vector3{ 0, 1.5f, 2 };
            c.target   = Vector3{ 0, 1.2f, 0 };
            break;
    }
    return c;
}

// How far into the night a scene sits. The bedroom is one room with two moods:
// a flat grey morning, and a night where the desk lamp is the only source. With
// one fixed light rig the room read identically at 7 a.m. and 2 a.m., which is
// what made the study nights feel like the daytime scenes.
static float StudyNight() {
    if (G.sceneIdx < 0 || G.sceneIdx >= (int)G.scenes.size()) return 0.0f;
    const std::string& id = G.scenes[G.sceneIdx].id;
    if (id.find("night") != std::string::npos) return 1.0f;
    if (id == "day2" || id == "day3" || id == "day5to11" || id == "part2" ||
        id == "part2b" || id == "day40" || id == "day47") return 0.85f;
    if (id == "day1_study") return 0.30f;
    if (id == "day1_choice") return 0.30f;
    return 0.0f;
}

static void RoomLight(RoomId r, float t) {
    // debug hook: OV_AMBIENT scales every room's ambient so lighting can be
    // tuned without rebuilding the whole game.
    static float amb = -1.0f;
    if (amb < 0) { const char* e = getenv("OV_AMBIENT"); amb = e ? (float)atof(e) : 1.0f; }
    auto A = [&](Color c) {
        return Color{ (unsigned char)std::min(255.0f, c.r * amb),
                      (unsigned char)std::min(255.0f, c.g * amb),
                      (unsigned char)std::min(255.0f, c.b * amb), 255 };
    };
    switch (r) {
        case ROOM_STUDY: {
            // Night: the lamp is not one of two lights, it is the light. Ambient
            // drops to a warm ember, the lamp pulls closer and redder, and fog
            // thickens so the far corner of the room is gone. Morning keeps the
            // flat grey fill it was tuned to.
            const float nf = StudyNight();
            auto mixf = [](float a, float b, float k) { return a + (b - a) * k; };
            auto mixc = [](Color a, Color b, float k) {
                return Color{ (unsigned char)(a.r + (b.r - a.r) * k),
                              (unsigned char)(a.g + (b.g - a.g) * k),
                              (unsigned char)(a.b + (b.b - a.b) * k), 255 };
            };
            // One notch back toward readable: at amb {5,4,3} the furniture was a
            // flat brown void with the shelf niche as the only landmark. The
            // ember ambient still keeps the far wall black, but the desk, chair
            // and lamp return as shapes.
            // The fixture sits a little toward the player and reaches further at
            // night: the owner's reference frame has a lit near foreground (the
            // bed and its sheet read at luma 40) while the far-right corner is
            // gone. Measured against that frame with tools/test_study_light.py,
            // the old centre and 2.30 m reach left the near third at 20.
            // Capture hook: OV_LAMP="x,y,z" moves the room's only light so an art
            // check can prove the surfaces actually answer it. Walls that ignore
            // the lamp are the bug this hook exists to catch.
            // The practical is a bare ceiling bulb over the desk, not the desk lamp:
            // a 1 m table lamp physically cannot light a 4.2 x 4.6 m room, and the
            // owner's reference frame does have a room-wide gradient (bright wall
            // at 49, dark corner at 19). Tuning a table lamp to do that job meant
            // an 8x ambient, which is light with no source. The bulb is drawn, so
            // the light the walls answer has something to come from.
            Vector3 lampAt{ -0.35f, 2.12f, -1.55f };
            if (g_captureMode && getenv("OV_LAMP")) {
                float lx, ly, lz;
                if (sscanf(getenv("OV_LAMP"), "%f,%f,%f", &lx, &ly, &lz) == 3)
                    lampAt = Vector3{ lx, ly, lz };
            }
            // Capture hook: OV_LAMP_RANGE scales the reach. A desk lamp whose
            // falloff dies at 2.3 m cannot light the walls of a 4 m room at all,
            // which was invisible while the lit shader was dead - walls simply
            // took the per-draw tint. Sweeping the reach is how that was found.
            float lampRange = 8.0f;
            if (g_captureMode && getenv("OV_LAMP_RANGE"))
                lampRange = (float)atof(getenv("OV_LAMP_RANGE"));
            // Ambient is 7x the old authored value. That is not a taste change:
            // at {27,25,30} the lit shader gives a wall pow(0.08*0.5, 1.45) = 4/255,
            // which is black. The old value was calibrated while FS_LIT was dead and
            // rooms leaned on drawn LightPools for their light; with real lighting the
            // night ambient has to actually carry the room. Same for every other room
            // - see docs/OVERSTUDY-PROJECT-NOTES.md.
            Gfx::SetLight(lampAt,
                          mixc(Color{255, 226, 178, 255}, Color{255, 166, 98, 255}, nf),
                          lampRange,
                          A(mixc(Color{68, 63, 75, 255}, Color{38, 33, 30, 255}, nf)),
                          mixf(nf, 0.0f, 1.0f) > 0.5f ? Color{3, 3, 5, 255} : Color{7, 7, 10, 255}, mixf(0.044f, 0.098f, nf));
            break;
        }
        // The scolding happens in this room and it measured dark enough that the
        // parents were two silhouettes. The TV keeps the room cold and blue; the
        // ceiling fixture carries the readable warm fill.
        case ROOM_LIVING:
            Gfx::SetLight(Vector3{ 0.10f, 2.40f, 0.20f }, Color{255, 214, 166, 255}, 5.2f,
                          A(Color{44, 40, 44, 255}), Color{9, 9, 12, 255}, 0.030f);
            break;
        case ROOM_AUDITORIUM:
            Gfx::SetLight(Vector3{ 0.0f, 4.2f, 1.4f }, Color{255, 236, 205, 255}, 14.0f,
                          A(Color{40, 36, 34, 255}), Color{10, 9, 9, 255}, 0.020f);
            break;
        // Classroom and exam hall used to share one light, and the pair read
        // badly in opposite directions: the classroom was a black room with
        // people in it and the exam hall was pale and washed out. They are lit
        // separately now - the classroom keeps a wide soft fill so the pupils
        // read, the hall sits dimmer so the fluoro panels stay the brightest
        // thing in it.
        case ROOM_CLASSROOM:
            // Daylight, but not clipped: at 226/234/238 with a pre-gain ambient the
            // room hit 255 across 1% of the frame even after the gain was applied.
            Gfx::SetLight(Vector3{ 0.0f, 2.85f, -0.6f }, Color{204, 212, 216, 255}, 12.0f,
                          A(Color{42, 44, 46, 255}), Color{14, 15, 16, 255}, 0.018f);
            break;
        case ROOM_EXAM:
            Gfx::SetLight(Vector3{ 0.0f, 2.85f, -0.6f }, Color{226, 234, 238, 255}, 10.5f,
                          A(Color{32, 34, 36, 255}), Color{13, 14, 15, 255}, 0.020f);
            break;
        case ROOM_STAFF:
            Gfx::SetLight(Vector3{ 0.0f, 2.55f, -0.4f }, Color{255, 236, 202, 255}, 4.7f,
                          A(Color{34, 31, 28, 255}), Color{10, 9, 8, 255}, 0.030f);
            break;
        case ROOM_TUITION:
            Gfx::SetLight(Vector3{ 0.0f, 2.45f, 0.2f }, Color{236, 238, 232, 255}, 7.0f,
                          A(Color{38, 38, 36, 255}), Color{12, 12, 12, 255}, 0.028f);
            break;
        case ROOM_STREET:
            Gfx::SetLight(Vector3{ -2.62f, 5.10f, -4.0f }, Color{255, 190, 118, 255}, 16.0f,
                          A(Color{26, 28, 36, 255}), Color{10, 12, 18, 255}, 0.030f);
            break;
        // The rooftop is the last thing the player looks at before the cut, and
        // at its old values the whole frame measured a 9.7 mean luminance - the
        // parapet the narration walks him to was not visible at all. Overcast
        // sky light, brighter and cooler than the sodium street below.
        case ROOM_ROOFTOP:
            // The roof was the darkest readable-beat room in the game: the
            // structures on the deck (tank, head-house) dissolved into the
            // parapet and the day-47 walk had no landmarks in front of it. The
            // moon does not move, so the fix is ambient and fog, not a lamp.
            Gfx::SetLight(Vector3{ 0.0f, 12.0f, 0.0f }, Color{190, 194, 204, 255}, 48.0f,
                          A(Color{120, 120, 126, 255}), Color{94, 96, 104, 255}, 0.016f);
            break;
        case ROOM_HALL:
            // the bulkhead beside the flight is the key: the landing bulb alone
            // silhouetted the friend the scene is about
            // Ambient 116 predates kAmbGain: with the gain applied it is 1.27 of
            // white, so the landing clipped (p99 255, mean 120). 52 lands the
            // stairwell at a readable daylight value with the bulb still the
            // brightest thing in it.
            Gfx::SetLight(Vector3{ -0.55f, 2.30f, 0.55f }, Color{255, 236, 202, 255}, 9.5f,
                          A(Color{52, 49, 47, 255}), Color{12, 12, 14, 255}, 0.024f);
            break;
        case ROOM_KITCHEN:
            Gfx::SetLight(Vector3{ 0.0f, 2.20f, -0.8f }, Color{200, 210, 230, 255}, 5.0f,
                          A(Color{14, 14, 18, 255}), Color{5, 5, 7, 255}, 0.050f);
            break;
        case ROOM_TITLEDESK:
            // The title desk is the first frame anybody sees and it measured mean
            // 9 with a p99 of 40: a black rectangle with a lamp dot. The book has
            // to read as a book.
            Gfx::SetLight(Vector3{ -0.69f, 1.05f, -0.42f }, Color{255, 222, 168, 255}, 4.4f,
                          A(Color{58, 52, 47, 255}), Color{4, 4, 5, 255}, 0.045f);
            break;
        default:
            Gfx::SetLight(Vector3{ 0, 3, 0 }, Color{120, 120, 130, 255}, 20.0f,
                          A(Color{30, 30, 32, 255}), Color{10, 10, 12, 255}, 0.03f);
            break;
    }
}

// ---------------------------------------------------------------- walking
static bool TapThisFrame() {
    return IsMouseButtonPressed(MOUSE_LEFT_BUTTON) || GetTouchPointCount() > 0;
}

void UpdateWalk(float dt) {
    const float speed = 2.0f;
    float mx = 0, mz = 0;

    if (IsKeyDown(KEY_W) || IsKeyDown(KEY_UP)) mz += 1;
    if (IsKeyDown(KEY_S) || IsKeyDown(KEY_DOWN)) mz -= 1;
    if (IsKeyDown(KEY_A) || IsKeyDown(KEY_LEFT)) mx -= 1;
    if (IsKeyDown(KEY_D) || IsKeyDown(KEY_RIGHT)) mx += 1;

    // touch: left half is a joystick, right half drags the view
    Vector2 stick = {0, 0};
    bool stickActive = false;
    int touches = GetTouchPointCount();
    for (int i = 0; i < touches; i++) {
        Vector2 p = GetTouchPosition(i);
        if (p.x < GetScreenWidth() * 0.45f) {
            if (!stickActive) {
                stick = Vector2{ (p.x - GetScreenWidth() * 0.20f) / (GetScreenWidth() * 0.10f),
                                 (p.y - GetScreenHeight() * 0.72f) / (GetScreenHeight() * 0.14f) };
                stickActive = true;
            }
        } else {
            // right half of the screen: drag to look
            static Vector2 lastTouch = {0, 0};
            if (i == 0) {
                Vector2 d = { p.x - lastTouch.x, p.y - lastTouch.y };
                if (fabsf(d.x) < 200) G.walk.yaw -= d.x * 0.005f;
            }
            lastTouch = p;
        }
    }
    if (stickActive) {
        mx += stick.x;
        mz -= stick.y;
    }

    // mouse look when dragging
    if (IsMouseButtonDown(MOUSE_LEFT_BUTTON) && GetMouseX() > GetScreenWidth() * 0.45f) {
        Vector2 d = GetMouseDelta();
        G.walk.yaw -= d.x * 0.004f;
    }

    float len = sqrtf(mx * mx + mz * mz);
    if (len > 1.0f) { mx /= len; mz /= len; }

    float sy = sinf(G.walk.yaw), cy = cosf(G.walk.yaw);
    G.walk.pos.x += (mx * cy + mz * sy) * speed * dt;
    G.walk.pos.z += (-mx * sy + mz * cy) * speed * dt;

    // keep inside the room
    G.walk.pos.x = std::max(G.walk.boundsMin.x, std::min(G.walk.boundsMax.x, G.walk.pos.x));
    G.walk.pos.z = std::max(G.walk.boundsMin.y, std::min(G.walk.boundsMax.y, G.walk.pos.z));

    const Scene& s = G.scenes[G.sceneIdx];
    if (G.stepIdx < (int)s.steps.size()) {
        const Step& st = s.steps[G.stepIdx];
        if (st.kind == ST_WALK) {
            float dx = G.walk.pos.x - st.target.x;
            float dz = G.walk.pos.z - st.target.z;
            if (sqrtf(dx * dx + dz * dz) < 1.1f) {
                // Arriving does NOT hand the camera back to the cinematic rig.
                // It did, and the confession beat then framed the seated friend
                // from a fixed wide camera 4 m away: the figure the scene is
                // about was a few pixels of tan on a black stairwell. The player
                // keeps his eyes, and turns them onto what the beat is about.
                const Vector3 fp = World::FocusPoint((RoomId)s.room);
                float fx = fp.x - G.walk.pos.x, fz = fp.z - G.walk.pos.z;
                if (fabsf(fx) > 0.01f || fabsf(fz) > 0.01f) G.walk.yaw = atan2f(fx, fz);
                G.firstPerson = true;
                G.hintAlpha = 0;
                AdvanceStep();
            }
        }
    }
}

// ---------------------------------------------------------------- update
static void UpdateStep(float dt) {
    const Scene& s = G.scenes[G.sceneIdx];
    if (G.stepIdx >= (int)s.steps.size()) return;
    const Step& st = s.steps[G.stepIdx];
    G.stepT += dt;

    // global fade easing
    G.fade += (G.fadeTarget - G.fade) * std::min(1.0f, dt * 2.2f);

    switch (st.kind) {
        case ST_SAY: {
            UpdateWalk(dt);       // free look around the room while it is described
            G.sayAlpha = std::min(1.0f, G.sayAlpha + dt * 3.0f);
            bool tap = TapThisFrame() || IsKeyPressed(KEY_SPACE) || IsKeyPressed(KEY_ENTER);
            // Autoplay has no hands. Without this it sat on the disclaimer for the
            // whole run - a real tap was the only way through ST_SAY - which is
            // why every earlier capture was a frozen first screen. Give each line
            // time to be read, scaled by its length.
            if (g_auto && G.waitingTap && G.stepT >= 1.1f + 0.030f * (float)st.text.size())
                tap = true;
            if (G.waitingTap && tap) {
                G.waitingTap = false;
                AdvanceStep();
            }
            break;
        }
        case ST_CARD:
        case ST_THOUGHT: {
            G.cardT += dt;
            float in = std::min(1.0f, G.cardT * 1.6f);
            float out = std::min(1.0f, (st.f0 - G.cardT) * 1.4f);
            G.cardAlpha = std::max(0.0f, std::min(in, out));
            if (G.cardT >= st.f0) AdvanceStep();
            break;
        }
        case ST_FADE: {
            G.fadeTarget = st.f0;
            if (G.stepT >= st.f1) { G.fade = st.f0; AdvanceStep(); }
            break;
        }
        case ST_WAIT:
            UpdateWalk(dt);
            if (G.stepT >= st.f0) AdvanceStep();
            break;
        case ST_ROOM: {
            PlacePlayer((RoomId)st.i0, true);
            AdvanceStep();
            break;
        }
        case ST_WALK:
            if (g_auto) {          // no hands: step toward the target
                G.walk.pos.x += (st.target.x - G.walk.pos.x) * std::min(1.0f, dt * 3.0f);
                G.walk.pos.z += (st.target.z - G.walk.pos.z) * std::min(1.0f, dt * 3.0f);
            }
            UpdateWalk(dt);
            break;
        case ST_CHOICE:
            UpdateChoice(dt);
            break;
        case ST_STUDY:
            UpdateStudy(dt);
            break;
        case ST_INTERACT: {
            // The player walks (same movement the rest of the game uses) and
            // aims; the ray-pick does the rest. Autoplay must walk TOO - it
            // steers to each objective at the player's own speed and taps only
            // in range, so a green playthrough run is a machine proof that the
            // game is walkable, not a slideshow with a timer.
            const Vector3 roamPrev = G.walk.pos;
            UpdateWalk(dt);
            Interact::Update(dt);
            if (g_auto) {
                static float aimT = 0.0f;
                const auto& items = Interact::Items();
                int best = -1;
                float bd = 1e9f;
                for (int i = 0; i < (int)items.size(); i++) {
                    if (items[i].found) continue;
                    float dx = items[i].pos.x - G.walk.pos.x;
                    float dz = items[i].pos.z - G.walk.pos.z;
                    float d = sqrtf(dx * dx + dz * dz);
                    if (d < bd) { bd = d; best = i; }
                }
                static float stuckT = 0.0f;
                stuckT = (G.stepT > 15.0f) ? stuckT + dt : 0.0f;
                if (stuckT > 5.0f) {
                    stuckT = 0.0f;
                    Log::Event("ROAM", "STUCK scene=%d t=%.0f pos=(%.2f,%.2f) best=%d dist=%.2f found=%d/%d",
                               G.sceneIdx, G.stepT, G.walk.pos.x, G.walk.pos.z, best,
                               best >= 0 ? sqrtf((items[best].pos.x-G.walk.pos.x)*(items[best].pos.x-G.walk.pos.x)
                                                +(items[best].pos.z-G.walk.pos.z)*(items[best].pos.z-G.walk.pos.z)) : -1.0f,
                               Interact::Found(), Interact::Total());
                }
                if (best >= 0) {
                    float dx = items[best].pos.x - G.walk.pos.x;
                    float dz = items[best].pos.z - G.walk.pos.z;
                    G.walk.yaw = atan2f(dx, dz);            // face the objective
                    if (bd > 1.7f) {
                        // walk at the player's own speed, clamped to the room
                        float sy = sinf(G.walk.yaw), cy = cosf(G.walk.yaw);
                        G.walk.pos.x += sy * 2.0f * dt;
                        G.walk.pos.z += cy * 2.0f * dt;
                        G.walk.pos.x = std::max(G.walk.boundsMin.x, std::min(G.walk.boundsMax.x, G.walk.pos.x));
                        G.walk.pos.z = std::max(G.walk.boundsMin.y, std::min(G.walk.boundsMax.y, G.walk.pos.z));
                        aimT = 0.0f;
                    } else {
                        aimT += dt;                          // in range: aim, then inspect
                        if (aimT > 0.8f) { aimT = 0.0f; Interact::AutoFind(); }
                    }
                }
            }
            { float ddx = G.walk.pos.x - roamPrev.x, ddz = G.walk.pos.z - roamPrev.z;
              g_roamWalked += sqrtf(ddx * ddx + ddz * ddz); }
            if (Interact::Complete(st.i0)) {
                Log::Event("ROAM", "scene=%d '%s' walked=%.1f m found=%d/%d",
                           G.sceneIdx, G.scenes[G.sceneIdx].id.c_str(),
                           g_roamWalked, Interact::Found(), Interact::Total());
                AdvanceStep();
            }
            break;
        }
        case ST_MARKS:
            if (G.stepT >= 3.2f) AdvanceStep();
            break;
        case ST_CRY:
            if (G.stepT >= 3.6f) AdvanceStep();
            break;
        case ST_FAINT: {
            G.tilt = std::min(1.0f, G.tilt + dt * 1.6f);
            if (G.stepT >= 1.5f) {
                G.fade = 1.0f; G.fadeTarget = 1.0f;
                G.tilt = 0.0f;
                AdvanceStep();
            }
            break;
        }
        case ST_CUT:
            G.fade = 1.0f; G.fadeTarget = 1.0f;
            if (G.stepT >= 0.05f) AdvanceStep();
            break;
        case ST_DOODLE:
            G.doodleId = st.i0;
            G.doodleT = st.f0;
            if (G.stepT >= st.f0 + 0.05f) AdvanceStep();
            break;
        case ST_BOOK:
            if (G.stepT >= 1.6f) AdvanceStep();
            break;
        case ST_TITLE:
            // handled by the title screen; onTitle short-circuits UpdateStep, so
            // this branch only guards a stray TITLE step inside a scene.
            if (g_auto) G.running = false;
            break;
        case ST_END:
            StartScene(st.i0);
            break;
        default:
            AdvanceStep();
            break;
    }
}

// ---------------------------------------------------------------- draw
static void DrawDayMarker() {
    if (G.day <= 0) return;
    float s = UiScale();
    char buf[32];
    snprintf(buf, sizeof(buf), "DAY %d", G.day);
    Vector2 p = { 28 * s, 22 * s };
    Gfx::TextC(buf, p, 34 * s, Fade(Color{236, 226, 208, 255}, 0.72f), Gfx::fHand);
}

// The room the last draw used, so the OV_DEBUG trace can name it: a --shot
// capture could not be attributed to a room from the picture alone, and a
// framing review of "the street" turned out to be looking at the study.
static RoomId g_drawnRoom = ROOM_NONE;

void DrawWorldForStep() {
    const Scene& s = G.scenes[G.sceneIdx];
    RoomId room = s.room;
    // a ST_ROOM step can change the room mid-scene; the interpreter stores it in walk bounds
    for (int i = 0; i <= G.stepIdx && i < (int)s.steps.size(); i++)
        if (s.steps[i].kind == ST_ROOM) room = (RoomId)s.steps[i].i0;
    // OV_ROOM=<id> forces the room drawn in shot mode. Rooms that only appear
    // mid-scene (the street is three steps inside day4, behind two dialogue
    // cards) could not be photographed at all before this, so a layout review of
    // them was guesswork. Capture hook only: g_shot, and never in play.
    if (g_shot && getenv("OV_ROOM")) {
        const int forced = atoi(getenv("OV_ROOM"));
        if (forced > 0 && forced < ROOM_BLACK) room = (RoomId)forced;
    }
    if (room != g_drawnRoom) {
        g_drawnRoom = room;
        // OV_DEBUG only: a shot script can then say which room it photographed
        // instead of guessing from the picture.
        if (getenv("OV_DEBUG")) Log::Event("ROOM", "frame %d draw %d", g_frame, (int)room);
    }

    Camera3D cam;
    if (G.firstPerson) {
        cam.position = Vector3{ G.walk.pos.x, G.walk.eyeH, G.walk.pos.z };
        // Aim at what the room is about, not at the horizon. The target used to
        // be a flat eyeH - 0.10, which (a) ignored the player's own height when
        // he stands on a step and (b) left every seated figure cropped by the
        // bottom of the frame because the camera never looked down. The pitch is
        // clamped to a natural range so this reads as a glance, not a tilt.
        const Vector3 fp = World::FocusPoint(room);
        float aimY = std::clamp(fp.y, cam.position.y - 1.05f, cam.position.y + 0.65f);
        cam.target = Vector3{ G.walk.pos.x + sinf(G.walk.yaw) * 2.0f, aimY,
                              G.walk.pos.z + cosf(G.walk.yaw) * 2.0f };
        // A slow drift in the aim: he is looking at the same thing, his eyes
        // are just taking longer to agree on where it is.
        if (g_dizzy > 0.02f) {
            cam.target.x += sinf(g_sway * 0.73f) * 0.16f * g_dizzy;
            cam.target.y += sinf(g_sway * 1.31f) * 0.09f * g_dizzy;
        }
        cam.up = Vector3{ 0, 1, 0 };
        cam.fovy = 62.0f;
        cam.projection = CAMERA_PERSPECTIVE;
    } else {
        // No camera for this room (ROOM_BLACK text screens: disclaimer, devnote).
        // This used to call StartScene() on EVERY frame, which restarted the
        // scene from step 0 forever - the opening warning and the author's note
        // never drew, and an --auto run sat on scene 0 for the whole recording.
        // The draw path only needs a camera; the story state is not its job.
        static const Camera3D kNoCam = { {0, 0, -1}, {0, 0, 0}, {0, 1, 0}, 62.0f, CAMERA_PERSPECTIVE };
        cam = kNoCam;
    }

    // OV_STEP=<n> jumps the capture into the n-th step of its scene. --shot
    // renders step 0 and never advances, so every walk beat, worksheet and
    // choice in the game was previously uncapturable - which is how "the street
    // is empty" reviews happened on frames that were still on a fade step.
    if (g_shot && getenv("OV_STEP")) {
        int jump = atoi(getenv("OV_STEP"));
        for (int i = 0; i < jump && G.stepIdx + 1 < (int)G.scenes[G.sceneIdx].steps.size(); i++)
            AdvanceStep();
        // A review frame must open the way a player's eyes open: standing where
        // the room puts him, facing what the beat is about. The jump skips the
        // walk arrival that otherwise re-aims the camera, so without this the
        // camera kept the walk's heading and every capture pointed off-subject.
        PlacePlayer(G.scenes[G.sceneIdx].room, true);
    }
    // Development hook: OV_CAM="x,y,z,tx,ty,tz" overrides the capture camera, so
    // an art check can stand in front of a figure instead of a room's spawn
    // point. Only honoured in --shot/--auto runs, never in a normal play session.
    if ((g_captureMode || g_auto) && getenv("OV_CAM")) {
        float v[6] = { 0 };
        if (sscanf(getenv("OV_CAM"), "%f,%f,%f,%f,%f,%f", &v[0], &v[1], &v[2],
                   &v[3], &v[4], &v[5]) == 6) {
            cam.position = Vector3{ v[0], v[1], v[2] };
            cam.target = Vector3{ v[3], v[4], v[5] };
            cam.up = Vector3{ 0, 1, 0 };
        }
    }
    G.cam = cam;

    Gfx::BeginScene(cam);
    RoomLight(room, G.clock);
    World::DrawRoom(room, G.clock);
    // The search beat's in-world layer: item markers and the found flash live
    // in the room's own perspective, so they must draw inside the 3D pass.
    if (G.sceneIdx >= 0 && G.sceneIdx < (int)G.scenes.size() &&
        G.stepIdx >= 0 && G.stepIdx < (int)G.scenes[G.sceneIdx].steps.size() &&
        G.scenes[G.sceneIdx].steps[G.stepIdx].kind == ST_INTERACT) {
        Interact::DrawWorld();
    }

    // the book on the title desk
    if (room == ROOM_TITLEDESK) {
        float open = 0.0f;
        if (G.sceneIdx < (int)G.scenes.size() && G.scenes[G.sceneIdx].id == "book") {
            const Scene& bs = G.scenes[G.sceneIdx];
            if (G.stepIdx < (int)bs.steps.size() && bs.steps[G.stepIdx].kind == ST_BOOK)
                open = std::min(1.0f, G.stepT / 1.4f);
        }
        World::DrawBook(open, G.clock);
    }
    Gfx::EndScene();
}

static void DrawSceneUI() {
    const Scene& s = G.scenes[G.sceneIdx];
    if (G.stepIdx >= (int)s.steps.size()) return;
    const Step& st = s.steps[G.stepIdx];

    if (st.kind == ST_SAY) DrawNarration();
    if (st.kind == ST_CARD || st.kind == ST_THOUGHT) {
        float a = G.cardAlpha;
        float sc = UiScale();
        const char* txt = G.cardText.c_str();
        float size = (st.kind == ST_THOUGHT) ? 40.0f * sc : 64.0f * sc;
        Font f = (st.kind == ST_THOUGHT) ? Gfx::fNarr : Gfx::fUI;
        float w = Gfx::TextW(txt, size, f);
        Vector2 p = { (GetScreenWidth() - w) * 0.5f, GetScreenHeight() * 0.44f };
        Gfx::TextC(txt, p, size, Fade(Color{238, 232, 218, 255}, a), f);
    }
    if (st.kind == ST_CHOICE) DrawChoice();
    if (st.kind == ST_STUDY) DrawStudy();
    if (st.kind == ST_INTERACT) Interact::Draw();
    if (st.kind == ST_MARKS) {
        float sc = UiScale();
        float a = std::min(1.0f, G.stepT * 1.4f);
        char buf[64];
        snprintf(buf, sizeof(buf), "%d%%", G.marksPercent);
        float size = 96 * sc;
        float w = Gfx::TextW(buf, size, Gfx::fUI);
        Gfx::TextC(buf, Vector2{ (GetScreenWidth() - w) * 0.5f, GetScreenHeight() * 0.40f },
                   size, Fade(Color{232, 226, 214, 255}, a), Gfx::fUI);
        snprintf(buf, sizeof(buf), "-%d%%", G.marksLost);
        size = 40 * sc;
        w = Gfx::TextW(buf, size, Gfx::fUI);
        Gfx::TextC(buf, Vector2{ (GetScreenWidth() - w) * 0.5f, GetScreenHeight() * 0.56f },
                   size, Fade(Color{190, 60, 54, 255}, a), Gfx::fUI);
    }
    if (st.kind == ST_WALK || st.kind == ST_INTERACT && G.hintAlpha > 0.01f) {
        float sc = UiScale();
        float w = Gfx::TextW(G.hint.c_str(), 26 * sc, Gfx::fNarr);
        Gfx::TextC(G.hint.c_str(),
                   Vector2{ (GetScreenWidth() - w) * 0.5f, GetScreenHeight() - 70 * sc },
                   26 * sc, Fade(Color{230, 224, 210, 255}, G.hintAlpha * 0.8f), Gfx::fNarr);
        // Controls are taught once, by the first walk they are needed for, and
        // stop showing the moment the player takes a step (bobPhase only moves
        // while they are walking). A permanent list of keys would be HUD clutter
        // in a game whose whole screen is a room.
        if (G.walk.bobPhase < 0.01f) {
            const char* ctl = "WASD / left side: walk    .    drag: look";
            float cw = Gfx::TextW(ctl, 20 * sc, Gfx::fUI);
            Gfx::TextC(ctl,
                       Vector2{ (GetScreenWidth() - cw) * 0.5f, GetScreenHeight() - 40 * sc },
                       20 * sc, Fade(Color{190, 182, 166, 255}, G.hintAlpha * 0.55f), Gfx::fUI);
        }
    }
}

// ---------------------------------------------------------------- title
static float g_bookOpen = 0.0f;
static bool g_titleInit = false;
static int g_titleSel = 0;   // 0 = new game, 1 = continue
static float g_warpT = 0.0f;
static float g_doodleFlash = 0.0f;
static int g_doodleWhich = 0;

static void DrawTitleScreen() {
    if (!g_titleInit) {
        g_titleInit = true;
        Aud::Play(SND_THEME, 0.55f);
        g_warpT = 0.0f;
    }
    g_warpT += GetFrameTime();

    // the music warps, and with the warp a childish drawing flashes
    if (g_warpT > 20.0f + (float)((int)(G.clock) % 10)) {
        g_warpT = 0.0f;
        g_doodleFlash = 0.22f;
        g_doodleWhich = (int)(G.clock * 3.0f) % 5;
        Aud::SetPitch(SND_THEME, 0.82f);
    }
    if (g_doodleFlash > 0) {
        g_doodleFlash -= GetFrameTime();
        if (g_doodleFlash <= 0) Aud::SetPitch(SND_THEME, 1.0f);
    }

    float sc = UiScale();
    float W = (float)GetScreenWidth(), H = (float)GetScreenHeight();

    // title lettering over the book: OVER | STUDY
    float a = 1.0f;
    float size = 46 * sc;
    const char* left = "OVER";
    const char* right = "STUDY";
    float wl = Gfx::TextW(left, size, Gfx::fUI);
    float wr = Gfx::TextW(right, size, Gfx::fUI);
    float total = wl + wr + 34 * sc;
    float x0 = (W - total) * 0.5f;
    // Over the cover, not floating in the black above it: the title is printed
    // on the book, so it has to sit where the book is.
    float y0 = H * 0.435f;
    Gfx::TextC(left, Vector2{ x0, y0 }, size, Fade(Color{236, 224, 196, 255}, a), Gfx::fUI);
    Gfx::TextC("|", Vector2{ x0 + wl + 13 * sc, y0 }, size, Fade(Color{150, 140, 120, 255}, a), Gfx::fUI);
    Gfx::TextC(right, Vector2{ x0 + wl + 26 * sc, y0 }, size, Fade(Color{236, 224, 196, 255}, a), Gfx::fUI);

    // menu
    float btnW = 260 * sc, btnH = 62 * sc;
    float bx = (W - btnW) * 0.5f;
    float by = H * 0.70f;
    Vector2 mp = GetMousePosition();
    bool hoverNew = CheckCollisionPointRec(mp, Rectangle{ bx, by, btnW, btnH });
    bool hoverCon = G.saveExists && CheckCollisionPointRec(mp, Rectangle{ bx, by + btnH + 16 * sc, btnW, btnH });

    auto drawBtn = [&](const char* label, float yy, bool hov, bool enabled) {
        Color bg = hov && enabled ? Color{52, 44, 38, 220} : Color{26, 22, 20, 190};
        DrawRectangleRounded(Rectangle{ bx, yy, btnW, btnH }, 0.25f, 6, bg);
        DrawRectangleRoundedLines(Rectangle{ bx, yy, btnW, btnH }, 0.25f, 6, 2.0f,
                                  enabled ? Color{120, 106, 86, 200} : Color{60, 56, 52, 140});
        float w = Gfx::TextW(label, 26 * sc, Gfx::fUI);
        Gfx::TextC(label, Vector2{ bx + (btnW - w) * 0.5f, yy + btnH * 0.30f }, 26 * sc,
                   enabled ? Color{236, 228, 210, 255} : Color{96, 92, 86, 255}, Gfx::fUI);
    };
    drawBtn("NEW GAME", by, hoverNew || g_titleSel == 0, true);
    drawBtn(G.completed ? "CONTINUE  (COMPLETE)" : "CONTINUE", by + btnH + 16 * sc,
            hoverCon || g_titleSel == 1, G.saveExists);

    if (g_doodleFlash > 0) {
        Gfx::Doodle(g_doodleWhich, std::min(1.0f, g_doodleFlash * 6.0f), 1.0f,
                    Vector2{ W * 0.5f, H * 0.44f });
    }

    // input
    bool tapped = IsMouseButtonPressed(MOUSE_LEFT_BUTTON) || IsKeyPressed(KEY_ENTER) ||
                  IsKeyPressed(KEY_SPACE) || GetTouchPointCount() > 0;
    if (g_auto) hoverNew = true;      // autoplay starts a new run, not CONTINUE
    if (tapped) {
        if (hoverNew || IsKeyPressed(KEY_ENTER) || IsKeyPressed(KEY_SPACE)) {
            ResetRun();
            g_titleInit = false;
            Aud::Stop(SND_THEME);
            StartScene(3);   // prologue
        } else if (hoverCon) {
            g_titleInit = false;
            Aud::Stop(SND_THEME);
            LoadGame();
            if (G.saveExists) StartScene(G.sceneIdx);
        }
    }
}

// ---------------------------------------------------------------- self-check
// Walks the whole story graph without opening a window: every jump target must
// exist, and every verbatim block must be present in the script.
static int ValidateStory() {
    BuildStory(G.scenes);
    int bad = 0;
    printf("scenes: %d\n", (int)G.scenes.size());
    for (int i = 0; i < (int)G.scenes.size(); i++) {
        const Scene& s = G.scenes[i];
        for (int j = 0; j < (int)s.steps.size(); j++) {
            const Step& st = s.steps[j];
            if (st.kind == ST_END && (st.i0 < 0 || st.i0 >= (int)G.scenes.size())) {
                printf("BAD END  %s[%d] -> %d\n", s.id.c_str(), j, st.i0); bad++;
            }
            if (st.kind == ST_CHOICE) {
                if (st.i1 < 0 || st.i1 >= (int)G.scenes.size()) {
                    printf("BAD A    %s[%d] -> %d\n", s.id.c_str(), j, st.i1); bad++;
                }
                if (st.i2 < 0 || st.i2 >= (int)G.scenes.size()) {
                    printf("BAD B    %s[%d] -> %d\n", s.id.c_str(), j, st.i2); bad++;
                }
            }
        }
        printf("  %2d %-16s room=%2d steps=%d\n", i, s.id.c_str(), (int)s.room,
               (int)s.steps.size());
    }

    static const char* must[] = {
        "(Warning my stories tends to go extremely dark and explicit in detail",
        "you begin the start of your overstudy.",
        "Simon is back home sitting with his parents and they begin to scold him",
        "A: Skip study and go play with your friends who invited you earlier",
        "The player decides to stay at home and study but he later realises he doesn't have enough time",
        "You remember the answers but you have forgotten alot of the points",
        "do not study too hard to deprive yourself or you'll understand the consequences of it.",
        "and you end up crying...",
        "The words in the book don't make sense almost like they're gibberish...",
        "You... Faint.",
        "Day 3 goes back as you decided to not tell what's happening to your parents",
        "you are starting to see things...",
        "and you get scolded again for sneaking out of the house...",
        "You're in school writing the school exam and you sit with fear...",
        "A: Skip tution",
        "B: Go to tution",
        "Day 16: Your parents found out about you skipping tution",
        "The tution teacher scolds you alot but you seem unfazed",
        "They find out simon has gone down by 30% and he still passed",
        "however his parents talk back saying nothing is wrong with him",
        "You return home deciding you'll dedicate everything to study...",
        "Part 2 starts the darker turn of the story where forced choices and many dark things happen before he kills himself.",
        "and you jum-",
        "END OF PART 1",
    };
    int found = 0;
    for (size_t k = 0; k < sizeof(must) / sizeof(must[0]); k++) {
        bool ok = false;
        for (auto& s : G.scenes) {
            for (auto& st : s.steps) {
                if (st.text.find(must[k]) != std::string::npos ||
                    st.b.find(must[k]) != std::string::npos) { ok = true; break; }
            }
            if (ok) break;
        }
        if (!ok) { printf("MISSING VERBATIM: %s\n", must[k]); bad++; }
        else found++;
    }
    printf("verbatim blocks found: %d/%d\n", found, (int)(sizeof(must) / sizeof(must[0])));

    static const char* thoughts[] = { "Why am I alive?", "Why do I have to suffer like this?",
                                      "What is life?", "Should I end it all?" };
    for (int k = 0; k < 4; k++) {
        int n = 0;
        for (auto& s : G.scenes) for (auto& st : s.steps)
            if (st.kind == ST_THOUGHT && st.text == thoughts[k]) n++;
        printf("thought \"%s\" x%d\n", thoughts[k], n);
        if (n < 2) bad++;
    }

    int p1 = 0, p2 = 0;
    for (int i = 0; i < (int)G.scenes.size(); i++) {
        // part2b is the Day 34-35 machine phase: it IS Part 2, so its overrides
        // belong to the Part 2 count (the spec's rule is one override in Part 1).
        bool part2 = (G.scenes[i].id == "part2" || G.scenes[i].id == "part2b" ||
                      G.scenes[i].id == "confession" || G.scenes[i].id == "day40" ||
                      G.scenes[i].id == "day47" ||
                      // Scene 6.0 grind nights (days 19-23): after the END OF
                      // PART 1 card, black-and-white era - Part 2 by every rule.
                      G.scenes[i].id == "day19" || G.scenes[i].id == "day22");
        for (auto& st : G.scenes[i].steps)
            if (st.kind == ST_CHOICE && st.flag) { if (part2) p2++; else p1++; }
    }
    printf("forced overrides: part1=%d part2=%d\n", p1, p2);
    if (p1 != 1) { printf("RULE BROKEN: Part 1 must have exactly one override\n"); bad++; }
    if (p2 < 3) { printf("RULE BROKEN: Part 2 must override a lot\n"); bad++; }

    // ---- reachability. Index bounds above only prove targets exist; they say
    // nothing about whether a scene can actually be entered. A scene nobody can
    // reach is content the player never sees, and a scene that can be entered
    // but never left strands the player mid-story.
    {
        int n = (int)G.scenes.size();
        std::vector<char> seen(n, 0);
        std::vector<int> stack;
        auto push = [&](int t) {
            if (t >= 0 && t < n && !seen[t]) { seen[t] = 1; stack.push_back(t); }
        };
        if (n > 0) { seen[0] = 1; stack.push_back(0); }
        while (!stack.empty()) {
            int i = stack.back();
            stack.pop_back();
            const Scene& s = G.scenes[i];
            bool terminal = false;
            for (auto& st : s.steps) {
                if (st.kind == ST_END) { terminal = true; push(st.i0); }
                if (st.kind == ST_CHOICE) { terminal = true; push(st.i1); push(st.i2); }
            }
            // No choice and no ending: the scene falls through to the next one.
            if (!terminal && i + 1 < n) push(i + 1);
        }

        int unreachable = 0, deadEnds = 0;
        for (int i = 0; i < n; i++) {
            if (!seen[i]) {
                printf("UNREACHABLE %2d %-16s\n", i, G.scenes[i].id.c_str());
                unreachable++;
            }
        }
        for (int i = 0; i < n; i++) {
            if (!seen[i] || i == n - 1) continue;
            const Scene& s = G.scenes[i];
            bool exits = false;
            for (auto& st : s.steps)
                if (st.kind == ST_END || st.kind == ST_CHOICE) { exits = true; break; }
            if (!exits && i + 1 >= n) {
                printf("DEAD END  %2d %-16s\n", i, s.id.c_str());
                deadEnds++;
            }
        }
        int reachable = 0;
        for (int i = 0; i < n; i++) if (seen[i]) reachable++;
        printf("reachable: %d/%d  unreachable=%d deadEnds=%d\n",
               reachable, n, unreachable, deadEnds);
        bad += unreachable + deadEnds;
    }

    printf(bad ? "\nFAILED (%d problems)\n" : "\nOK\n", bad);
    return bad ? 1 : 0;
}

// ---------------------------------------------------------------- main
// One frame of the game, kept as its own function so the recorder and the
// capture harness can drive exactly one frame at a time.
static void Frame() {
    // Shot mode runs on a fixed 60 Hz step for the same reason it runs on a
    // frame-count clock: a capture that depends on host render speed cannot be
    // diffed against another capture of the same scene.
    float dt = g_shot ? (1.0f / 60.0f) : GetFrameTime();
    if (dt > 0.1f) dt = 0.1f;
    // OV_SPEED=<n> runs an autoplay pass at n times speed. Capture-only hook:
    // a 56-minute playthrough cannot be measured by sitting through it, and the
    // recorder/dwell logic must see the same step times it would at 1x.
    if (g_auto && !g_shot) {
        if (const char* sp = getenv("OV_SPEED")) {
            float k = (float)atof(sp);
            if (k > 0.0f) dt *= k;
        }
    }
    G.clock += dt;
    // A capture is a measurement, so it must not depend on how fast the host
    // machine happens to render: lamp pulse and TV flicker are driven by this
    // clock, which made every --shot frame differ run to run and any A/B frame
    // diff meaningless. In shot mode time comes from the frame counter instead.
    if (g_shot) G.clock = (float)g_frame / 60.0f;
    G.totalTime += dt;
    Aud::Update();
    Sys::HalluUpdate(dt);

    // ---- accessibility: brightness and volume, fixed steps.
    // Deliberately no pause menu, no quit-to-title and no restart: the
    // court ruled those are narrative escape hatches this story refuses.
    if (IsKeyPressed(KEY_F1) && G.brightStep > 0) {
        G.brightStep--; Aud::Play(SND_CLICK, 0.5f); SaveGame();
    }
    if (IsKeyPressed(KEY_F2) && G.brightStep < 2) {
        G.brightStep++; Aud::Play(SND_CLICK, 0.5f); SaveGame();
    }
    if (IsKeyPressed(KEY_F3) && G.volStep > 0) {
        G.volStep--; Aud::Master(Game::VolMul(G.volStep)); Aud::Play(SND_CLICK, 0.6f); SaveGame();
    }
    if (IsKeyPressed(KEY_F4) && G.volStep < 2) {
        G.volStep++; Aud::Master(Game::VolMul(G.volStep)); Aud::Play(SND_CLICK, 0.6f); SaveGame();
    }

    // ---- update
    const Scene& s = G.scenes[G.sceneIdx];
    bool onTitle = false;
    if (G.stepIdx < (int)s.steps.size() && s.steps[G.stepIdx].kind == ST_TITLE) onTitle = true;

    // An autoplay run has no hands to press start with. ST_TITLE is handled by
    // the menu, not by UpdateStep, so this is the only place that can do it.
    if (g_auto && onTitle) {
        // A save from an earlier session sets G.completed on boot, so the run
        // has to track its own progress: first menu = press start, any menu
        // after that = the story is over.
        static bool autoStarted = false;
        if (autoStarted) G.running = false;
        else { autoStarted = true; StartScene(3); }
    }

    if (!onTitle) {
        // part 2 is black and white, always
        if (G.part2) G.bw = std::min(1.0f, G.bw + dt * 1.5f);
        UpdateStep(dt);

        const std::string sceneId = (G.sceneIdx >= 0 && G.sceneIdx < (int)G.scenes.size())
                                  ? G.scenes[G.sceneIdx].id : std::string();

        // DISORIENTATION BEFORE HALLUCINATION. The swim in his head is driven
        // by how far into the overstudy he is - the story's own escalation
        // ladder, the same one the whispers read - and NOT by the focus meter.
        // Low focus is a bad minute at the desk; this is the week of five hours
        // a night, so a scene with no escalation has a perfectly steady frame.
        // Nights get worse within a session too: night 5 at the desk is a
        // different body from night 2.
        // Disorientation rides the same ladder but steeply: it is close to
        // nothing while the hallucinations are still occasional, and by Part 2
        // it is a room that will not settle. The curve is convex on purpose -
        // doubling the level more than doubles the swim, which is what a person
        // with a week of five-hour nights actually feels.
        float lvl = Sys::HalluLevel(sceneId);
        float wantDizzy = powf(lvl, 0.70f) * (G.inStudy ? 0.85f : 0.58f);
        if (G.inStudy) wantDizzy *= 0.60f + 0.40f * std::min(1.0f, (float)G.study.night / 5.0f);
        wantDizzy = std::min(0.92f, wantDizzy);
        g_dizzy += (wantDizzy - g_dizzy) * std::min(1.0f, dt * 1.1f);
        g_sway += dt * (0.85f + 3.2f * g_dizzy);

        // Headaches: rare. A single throb - the frame pinches in and the
        // grain spikes for about a second - then nothing for half a minute
        // or more. Only once he is actually tired.
        g_headT -= dt;
        if (g_headT <= 0.0f) {
            g_headT = 32.0f + (float)((int)(G.clock * 7.0f) % 26);
            if (g_dizzy > 0.28f) {
                g_headPulse = 1.0f;
                Aud::Play(SND_HEART, 0.5f);
            }
        }
        if (g_headPulse > 0.0f) g_headPulse = std::max(0.0f, g_headPulse - dt * 0.85f);

        // THE VIGNETTE SYSTEM (spec Section 7.5, born at the Day 12 exam on the
        // author's instruction). The darkness presses in from the screen edges,
        // breathes, and tightens as the story goes on until Part 2 is tunnel
        // vision. The study minigame drives its own tighter curve, so this only
        // runs outside it, and panic (the faint tilt, blank-outs) pushes it in.
        if (!G.inStudy) {
            const std::string id = (G.sceneIdx >= 0 && G.sceneIdx < (int)G.scenes.size())
                                 ? G.scenes[G.sceneIdx].id : std::string();
            // The author's instruction is literal: the vignette is BORN at the
            // Day 12 exam and grows from there, and it must be flat before that.
            const float prog = Sys::VignetteProg(id, G.part2);
            // Colour drains before it goes: the same per-scene intensity that
            // drives the whispers also desaturates the frame, a touch at Day 1's
            // boredom beat and steadily more until Part 2 removes colour
            // entirely. Night 1 keeps its colour - the first night is peaceful.
            float des = std::min(0.42f, Sys::HalluLevel(id) * 0.45f);
            if (id == "day1_home" || id == "day1_choice") des = 0.12f;
            G.desat += (des - G.desat) * std::min(1.0f, dt * 0.8f);
            const float breath = 0.020f * sinf(G.clock * 0.55f) + 0.010f * sinf(G.clock * 1.7f);
            // A living vignette is BORN at the Day 12 exam (0.10 is only the
            // frame's resting shade, not the effect the story asks for).
            float vig = 0.10f + 0.58f * prog + breath + G.tilt * 0.20f
                      + g_dizzy * 0.05f + g_headPulse * 0.09f;
            if (vig > G.vignette) G.vignette += (vig - G.vignette) * std::min(1.0f, dt * 1.1f);
            else G.vignette += (vig - G.vignette) * std::min(1.0f, dt * 0.5f);
        }
    }

    // ---- draw
    // room= is in the trace because a --shot capture could not be attributed to
    // a room from the picture alone: two rooms share a palette and a camera in
    // the same place, and a framing review of "the street" turned out to be the
    // study. Now every capture says which room it is.
    if (getenv("OV_DEBUG") && g_frame < 40) TraceLog(LOG_INFO, "frame %d room=%d scene=%d step=%d fade=%.2f kind=%s text=%.48s", g_frame, (int)g_drawnRoom, G.sceneIdx, G.stepIdx,
                 G.fade, StepKindName(G.stepIdx >= 0 && G.stepIdx < (int)G.scenes[G.sceneIdx].steps.size()
                                          ? G.scenes[G.sceneIdx].steps[G.stepIdx].kind : ST_SAY),
                 G.stepIdx >= 0 && G.stepIdx < (int)G.scenes[G.sceneIdx].steps.size()
                     ? G.scenes[G.sceneIdx].steps[G.stepIdx].text.c_str() : "");
    // QA readout for the escalation: focus, the swim in his head and the tilt it
    // produces. Only with OV_DEBUG, so a normal run prints nothing extra.
    // The effect values themselves, once a second, for exactly the same reason
    // the room is logged: a vignette can be judged from a still only if the
    // still is not full of a bright board, and the B&W filter is disabled while
    // OV_COLOR=1 is set - so a capture cannot settle it. This prints what the
    // shader is actually being handed.
    if (getenv("OV_DEBUG") && (g_frame % 60) == 0)
        Log::Event("FX", "frame %d vignette=%.3f bw=%.3f desat=%.3f tilt=%.3f part2=%d hallu=%.2f",
                   g_frame, G.vignette, G.bw, G.desat, G.tilt, G.part2 ? 1 : 0, Sys::HalluLevel(
                       (G.sceneIdx >= 0 && G.sceneIdx < (int)G.scenes.size())
                           ? G.scenes[G.sceneIdx].id : std::string()));
    // which room the frame being captured is really showing, every second
    if (getenv("OV_DEBUG") && (g_frame % 60) == 0)
        Log::Event("ROOM", "frame %d now %d", g_frame, (int)g_drawnRoom);
    if (getenv("OV_DEBUG") && (g_frame % 90) == 0)
        TraceLog(LOG_INFO, "esc frame=%d step=%d kind=%s text=%.40s dizzy=%.2f inStudy=%d",
                 g_frame, G.stepIdx,
                 G.stepIdx >= 0 && G.stepIdx < (int)G.scenes[G.sceneIdx].steps.size()
                     ? StepKindName(G.scenes[G.sceneIdx].steps[G.stepIdx].kind) : "-",
                 G.stepIdx >= 0 && G.stepIdx < (int)G.scenes[G.sceneIdx].steps.size()
                     ? G.scenes[G.sceneIdx].steps[G.stepIdx].text.c_str() : "",
                 g_dizzy, G.inStudy ? 1 : 0);
    // Finish the offscreen 3D pass before sampling its texture onscreen.
    if (G.fade < 0.995f) DrawWorldForStep();
    else {
        // still need a frame of the scene target for the post pass
        Gfx::BeginScene(CinematicCam(ROOM_STUDY, G.clock));
        Gfx::EndScene();
    }

    // Capture-only: part 2 of the story drains colour to black and white by
    // design (G.bw ramps to 1), and --shot forces part 2 so every scene is
    // reachable. OV_COLOR=1 keeps the colour so art reviews judge the palette
    // that early scenes actually render.
    float capBw = G.bw;
    if ((g_captureMode || g_auto) && getenv("OV_COLOR")) capBw = 0.0f;
    // The dizzy sway rides on top of the faint's tilt rather than replacing it:
    // the faint owns G.tilt, the swim in his head owns this added term.
    float postTilt = G.tilt + sinf(g_sway) * (0.018f * g_dizzy + 0.016f * g_dizzy * g_dizzy)
                   + sinf(g_sway * 1.7f) * 0.010f * g_headPulse;
    float postGrain = G.grain + g_dizzy * 0.010f + g_headPulse * 0.020f;
    Gfx::PostUniforms(G.vignette, capBw, G.desat, postGrain, postTilt,
                      G.exposure * G.BrightMul(G.brightStep));
    Gfx::BeginPost();
    // Fade the world, not narration: the disclaimer and several cards
    // deliberately appear over a fully black backdrop.
    if (G.fade > 0.001f) DrawRectangle(0, 0, GetScreenWidth(), GetScreenHeight(),
                                       Fade(BLACK, G.fade));
    // OV_NOHUD=1 hides every overlay (narration, day marker, prompts) so a
    // capture shows the frame a player sees when nothing is being said. The
    // visual-direction rule is that protagonist, threat and place must read in
    // one still frame WITHOUT HUD text; this is the hook that tests it.
    static const bool noHud = getenv("OV_NOHUD") != nullptr;
    // PILLAR 4: the childish crayon drawings. They are the only stylised art in
    // the game and they land over the realistic frame at break moments (Day 1's
    // crying, the Day 2 faint, the Day 40 FAIL, the rooftop). ST_DOODLE sets the
    // drawing and its duration; this is the code that actually flashes it.
    if (!onTitle && !noHud && G.stepIdx < (int)s.steps.size() &&
        s.steps[G.stepIdx].kind == ST_DOODLE) {
        const float dur = std::max(0.05f, s.steps[G.stepIdx].f0);
        const float k = std::min(1.0f, G.stepT / dur);
        const float a = std::min(1.0f, std::min(k * 5.0f, (1.0f - k) * 5.0f));
        Gfx::Doodle(G.doodleId, a, 1.15f,
                    Vector2{ GetScreenWidth() * 0.5f, GetScreenHeight() * 0.46f });
    }
    // The title menu is not HUD: OV_NOHUD must not disable it, or a capture run
    // sits on the title screen forever with no way to start (that is exactly how
    // an --auto --record playthrough stalled).
    if (onTitle) DrawTitleScreen();
    if (!noHud) {
        if (!onTitle) DrawSceneUI();
        if (!onTitle && G.sceneIdx >= 3 && G.fade < 0.995f) DrawDayMarker();
    }

    Gfx::EndPost();

    // ---- recorder: capture this frame plus a once-per-second state summary.
    // Separate module, so the game behaves identically with it off.
    if (Rec::Active()) {
        Rec::LogFrame(G.sceneIdx, G.stepIdx, G.clock, G.firstPerson ? 1 : 0, G.fade);
        Rec::Update();
    }
    ++g_frame;
    if (g_auto && getenv("OV_DEBUG") && (g_frame % 120) == 0)
        fprintf(stderr, "AUTO frame=%d scene=%d step=%d/%d kind=%s stepT=%.2f wait=%d say=%d\n",
                g_frame, G.sceneIdx, G.stepIdx, (int)G.scenes[G.sceneIdx].steps.size(),
                StepKindName(G.scenes[G.sceneIdx].steps[G.stepIdx].kind), G.stepT, (int)G.waitingTap, (int)G.sayText.size());

    if (g_shot && g_frame >= g_shotFrames) {
            char name[64];
            snprintf(name, sizeof(name), "shot_%d.png", g_shotScene);
            if (getenv("OV_DEBUG"))
                TraceLog(LOG_INFO, "SHOT scene=%d room=%d fade=%.2f fp=%d cam=(%.2f,%.2f,%.2f) target=(%.2f,%.2f,%.2f)",
                         G.sceneIdx, (int)G.scenes[G.sceneIdx].room, G.fade, (int)G.firstPerson,
                         G.cam.position.x, G.cam.position.y, G.cam.position.z,
                         G.cam.target.x, G.cam.target.y, G.cam.target.z);
            TakeScreenshot(name);
            // exit straight away: tearing down the GLFW/audio context headless
            // can block indefinitely under Xvfb, and the PNG is already on disk
            fflush(stdout);
            _Exit(0);
        }
}

// ---------------------------------------------------------------- run
// The whole game, minus command-line parsing, so the desktop entry point and
// Android's android_main can share exactly one code path.
static void RunGame(bool recMode, float recSecs) {
    SetConfigFlags(FLAG_MSAA_4X_HINT | FLAG_WINDOW_RESIZABLE | FLAG_VSYNC_HINT);
    // Capture hook: a smaller window renders faster under software GL, and the
    // in-process recorder writes 640x360 regardless, so a gameplay film taken
    // at OV_WIN=640x360 is the same picture for a fraction of the frame cost.
    int winW = 1280, winH = 720;
    if (const char* w = getenv("OV_WIN")) sscanf(w, "%dx%d", &winW, &winH);
    InitWindow(winW, winH, "OVERSTUDY");
    SetExitKey(KEY_NULL);
    SetTargetFPS(60);

    Gfx::Init();
    Aud::Init();
    Log::Init();
    Log::Event("BOOT", "OVERSTUDY starting");
    BuildStory(G.scenes);
    ResetRun();
    // A capture is a fresh deterministic run of one scene. Loading the save here
    // made every --shot inherit whatever part of the story the save had reached:
    // a save from Part 2 set G.part2, which sets the black-and-white filter and
    // the tunnel vignette, so early scenes were measured - and reviewed - through
    // an effect they never see in play.
    if (!g_shot) LoadGame();
    Aud::Master(Game::VolMul(G.volStep));
    StartScene(g_shot ? g_shotScene : 0);

    Rec::Init();
    if (recMode && !g_shot) Rec::Start();

    // Seed the timeline with the scene the run began in. StartScene() already
    // fired before the recorder existed, so without this every recording would
    // open with no scene marker at all.
    if (Rec::Active()) {
        Rec::LogEvent("scene", G.scenes[G.sceneIdx].id.c_str(),
                      G.sceneIdx, G.stepIdx, 0);
    }

    while (!WindowShouldClose() && G.running) {
        if (g_auto) {
            static int shotScene = -1;
            static int holdFrames = 0;
            if (G.sceneIdx != shotScene) {
                shotScene = G.sceneIdx;
                holdFrames = 40;   // let the fade-in finish before the grab
            }
            if (holdFrames > 0 && --holdFrames == 0) {
                char nm[64];
                snprintf(nm, sizeof(nm), "auto_%02d_%s.png", G.sceneIdx,
                         G.scenes[G.sceneIdx].id.c_str());
                TakeScreenshot(nm);
                fprintf(stderr, "SHOT %s\n", nm);
            }
        }
        // F9 toggles recording at any point in a playthrough.
        if (IsKeyPressed(KEY_F9) && !g_shot) Rec::Toggle();
        // A timed recording stops itself so the clip is finalised (muxed) and
        // headless runs exit on their own instead of being killed mid-write.
        if (recSecs > 0 && Rec::Active() && GetTime() >= recSecs) {
            Rec::Toggle();
            break;
        }
        // autoplay stops itself (it can also be filmed: --auto <s> a --record)
        if (g_auto && g_autoSecs > 0 && GetTime() >= g_autoSecs) break;
        Frame();
    }

    if (getenv("OV_DEBUG")) fprintf(stderr, "END clock=%.1f scene=%d\n", G.clock, G.sceneIdx);
    Rec::Shutdown();
    Log::Event("EXIT", "clean shutdown");
    Log::Shutdown();
    Gfx::Shutdown();
    Aud::Shutdown();
    // Closing the window crashes inside GLFW on this Alpine build (musl glibc
    // regex mismatch in regfree(), SIGSEGV after the game has already exited).
    // It also truncated --record clips: the signal arrived before ffmpeg could
    // write the moov atom, so the mp4 was unplayable. Everything is shut down
    // by this point, so let the OS reclaim the window and exit 0.
    fflush(nullptr);
    _Exit(0);
}

#if defined(__ANDROID__)
static void AndroidRecordingsDir();   // defined below main, next to the comment
#endif

int main(int argc, char** argv) {
#if defined(__ANDROID__)
    AndroidRecordingsDir();
#endif
    if (argc > 1 && strcmp(argv[1], "--validate") == 0) return ValidateStory();

    g_shot = (argc > 3 && strcmp(argv[1], "--shot") == 0);
    g_shotScene = g_shot ? atoi(argv[2]) : 0;
    g_shotFrames = g_shot ? std::max(1, atoi(argv[3])) : 90;
    g_captureMode = g_shot;

    // Recorder: --record [seconds] starts capturing immediately; without a
    // duration it records until F9 is pressed again. Pressing F9 toggles it at
    // any time. Capture mode is excluded because it already writes its own PNGs.
    // --record may sit anywhere in the command line, so --auto <s> a --record
    // films a hands-free playthrough (the recorder used to require argv[1]).
    bool recMode = false;
    float recSecs = 0.0f;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--record") != 0) continue;
        recMode = true;
        if (i + 1 < argc && (argv[i + 1][0] >= '0' && argv[i + 1][0] <= '9'))
            recSecs = (float)atof(argv[i + 1]);
    }
    // --auto <seconds> [a|b]: record a whole playthrough with no hands.
    if (argc > 2 && strcmp(argv[1], "--auto") == 0) {
        g_auto = true;
        g_autoSecs = std::max(1.0f, (float)atof(argv[2]));
        g_autoPick = (argc > 3 && (argv[3][0] == 'b' || argv[3][0] == 'B')) ? 1 : 0;
    }

    RunGame(recMode, recSecs);
    return 0;
}

#if defined(__ANDROID__)
// raylib's own Android backend defines android_main and calls main(), so a
// second android_main here is a duplicate symbol at link time - the APK never
// linked. Everything this block used to do is the recordings directory, which
// main() can set up itself: the package id is fixed, so the per-device files
// path is known without an android_app handle.
static void AndroidRecordingsDir() {
    const char* base = "/sdcard/Android/data/ai.overstudy.game/files/recordings";
    std::error_code ec;
    std::filesystem::create_directories(base, ec);
    Rec::SetBaseDir(base);
}
#endif
