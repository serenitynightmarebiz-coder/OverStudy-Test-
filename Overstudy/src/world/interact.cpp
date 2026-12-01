// OVERSTUDY interact.cpp - exploration layer: inspectable items + code puzzle.
// The player walks a room, taps things to read fragments of the story, and must
// find every item before the scene continues. A three-digit code (digits are
// always written on items in the same room) gates the next chapter.
#include "game.h"
#include <cstdlib>
#include "log.h"
#include "raymath.h"
#include <cmath>
#include <vector>
#include <string>

namespace {
struct Item {
    Vector3 pos;
    float radius;
    Model model;
    bool hasModel;
    std::string title;
    std::string text;
    bool found;
    int group;
};
static std::vector<Item> g_items;
static int g_focus = -1;
static float g_promptAlpha = 0.0f;
static float g_flash = 0.0f;
static std::string g_flashTitle;
// The consequence text of the item just inspected, shown as a timed narration
// line. The text was authored for every hotspot and then never drawn anywhere -
// the player could tap an object and read nothing but its name.
static std::string g_foundText;
static float g_foundT = 0.0f;
static float g_evidenceT = 0.0f;
static float g_crossA = 0.0f;

static float UiSc() {
    float sx = GetScreenWidth() / (float)BASE_W;
    float sy = GetScreenHeight() / (float)BASE_H;
    return (sx < sy) ? sx : sy;
}
// Keypad geometry shared by Puzzle::Update (hit test) and Puzzle::Draw
// (rendering), so the two can never drift apart. Index layout matches a phone
// dial pad: 0-8 = '1'..'9', 9 = '0', 10 = backspace, 11 = submit.
// The entry box and keypad are laid out as ONE centred block: anchoring the
// keypad below a fixed 0.72H box ran four key rows off the bottom of a
// 720-line desktop window.
struct PuzzleLayout {
    float bx, by, bw, bh;   // entry box
    float kx, ky, ks, gap;  // keypad origin + key size
    float sc;
};
static PuzzleLayout Layout() {
    PuzzleLayout L;
    L.sc = UiSc();
    L.bw = 200 * L.sc; L.bh = 110 * L.sc;
    L.ks = 52 * L.sc; L.gap = 8 * L.sc;
    float kw = 3 * L.ks + 2 * L.gap;
    float kh = 4 * L.ks + 3 * L.gap;
    float total = L.bh + L.gap + kh;
    float top = (GetScreenHeight() - total) * 0.55f;
    L.bx = (GetScreenWidth() - L.bw) * 0.5f;
    L.by = top;
    L.kx = L.bx + L.bw * 0.5f - kw * 0.5f;
    L.ky = L.by + L.bh + L.gap;
    return L;
}
static Rectangle KeyRect(int idx, const PuzzleLayout& L) {
    int row = (idx < 9) ? idx / 3 : 3;
    int col = (idx < 9) ? idx % 3 : (idx == 9 ? 1 : (idx == 10 ? 0 : 2));
    return Rectangle{ L.kx + col * (L.ks + L.gap), L.ky + row * (L.ks + L.gap), L.ks, L.ks };
}
static void Place(Item& it, float x, float y, float z, float r) {
    it.pos = Vector3{x, y, z};
    it.radius = r;
}
// drawModel = false makes the item a hotspot only. Every room that builds its
// own furniture (study, living room, stairwell) needs that: the hotspot used to
// draw a second desk inside the procedural one and a bookshelf standing on the
// bed, which is what "a model poking out above the bed" was.
static void Add(RoomId room, const char* kind, float x, float y, float z,
                float r, const char* title, const char* text, int group,
                bool drawModel = true) {
    (void)room;
    Item it;
    it.hasModel = false;
    char path[128];
    snprintf(path, sizeof(path), "assets/models/%s.glb", kind);
    it.model = LoadModel(path);
    if (it.model.meshCount > 0 && drawModel) {
        it.hasModel = true;
        Gfx::UseLit(it.model);   // real normals -> per-pixel lamp falloff
    }
    Place(it, x, y, z, r);
    it.title = title;
    it.text = text;
    it.found = false;
    it.group = group;
    g_items.push_back(it);
}
}  // namespace

namespace PuzzleState {
    bool active = false;
    bool solved = false;
    int target = 0;
    std::string prompt;
    std::string entry;
    float alpha = 0.0f;
    float flash = 0.0f;
    void Init(int code, const std::string& p) {
        target = code;
        prompt = p;
        entry.clear();
        solved = false;
        active = true;
        alpha = 0.0f;
        flash = 0.0f;
    }
    void End() { active = false; solved = false; }
    bool Active() { return active; }
    bool Solved() { return solved; }
}
//CHUNK3
namespace Interact {
void Init() { g_items.clear(); g_focus = -1; g_promptAlpha = 0; g_flash = 0; g_evidenceT = 0; g_crossA = 0; }
void Clear() { for (auto& i : g_items) if (i.hasModel) UnloadModel(i.model); g_items.clear(); g_focus = -1; }
int Found() { int n = 0; for (auto& i : g_items) if (i.found) n++; return n; }
int Total() { return (int)g_items.size(); }
bool Complete(int required) { return required <= 0 ? Found() == Total() : Found() >= required; }
const char* Prompt() { return g_focus >= 0 ? g_items[g_focus].title.c_str() : ""; }
const std::vector<Interactable>& Items() { static std::vector<Interactable> v; v.clear(); for (auto& i : g_items) { Interactable it; it.id = i.title; it.label = i.title; it.text = i.text; it.pos = i.pos; it.radius = i.radius; it.found = i.found; v.push_back(it); } return v; }
void ResetFound() { for (auto& i : g_items) i.found = false; }
// Capture-mode hook: headless shots cannot aim and tap, so --shot would sit
// on the search beat forever. Gated entirely behind g_captureMode.
void DebugFindAll() { for (auto& i : g_items) i.found = true; }
//CHUNK4
static Vector3 CamPos() { return G.cam.position; }
// The comment in game.h promises "close AND in front": without the distance
// cap the ray silently hit items on the far side of walls, so the player could
// inspect the study desk from the corridor and skip the search beat.
static constexpr float RAY_MAX = 3.2f;
static int RayItem(const Vector3& o, const Vector3& d) {
    int best = -1; float bd = RAY_MAX;
    for (int i = 0; i < (int)g_items.size(); i++) {
        Vector3 dv = Vector3Subtract(g_items[i].pos, o);
        float b = Vector3DotProduct(d, dv);
        if (b <= 0 || b > RAY_MAX) continue;
        float hh = Vector3DotProduct(dv, dv) - b * b;
        float rr = g_items[i].radius * g_items[i].radius;
        if (hh < rr && b < bd) { bd = b; best = i; }
    }
    return best;
}
static bool Tap() {
    return IsMouseButtonPressed(MOUSE_LEFT_BUTTON) || TapPressed();
}
static void Flash(const std::string& t) { g_flash = 1.0f; g_flashTitle = t; }
static void Reveal(const Item& it) { g_foundText = it.text; g_foundT = 4.5f; }
//CHUNK5
static void Pop(float& v, float d, float max) { v += (d - v) * std::min(1.0f, GetFrameTime() * 8.0f); if (v < 0) v = 0; if (v > max) v = max; }
void Update(float dt) {
    (void)dt;
    if (g_items.empty()) return;
    Vector3 o = CamPos();
    Vector3 fwd = Vector3Subtract(G.cam.target, o);
    fwd = Vector3Normalize(fwd);
    int hit = RayItem(o, fwd);
    g_focus = hit;
    g_promptAlpha = 0.0f;
    if (hit >= 0 && !g_items[hit].found) g_promptAlpha = 0.85f;
    if (g_flash > 0.01f) g_flash -= GetFrameTime() * 3.0f;
    if (g_crossA > 0.01f) g_crossA -= GetFrameTime() * 2.0f;
    if (g_foundT > 0) g_foundT -= dt;
    if (Tap() && hit >= 0 && !g_items[hit].found) {
        g_items[hit].found = true;
        g_crossA = 1.0f;
        Flash(g_items[hit].title);
        Reveal(g_items[hit]);
        Aud::Play(SND_PAGE, 0.55f);
        Log::Event("EVID", "found %d/%d %s", Found(), Total(), g_items[hit].title.c_str());
    }
}
// Autoplay inspects like a person: one item per call, with the same feedback a
// real tap gives, so the playthrough estimate counts the reading time. The
// caller paces the calls; this just performs one inspection.
// The distance/facing guard is not cosmetic: without it the autoplay marked
// items found in list order from wherever it stood, and the ROAM log showed
// beats completed with walked=0.0 m - a teleport wearing a walk's clothes.
void AutoFind() {
    // The PLAYER's position and facing, not the camera's: in autoplay the camera
    // is rebuilt from walk.pos/yaw a frame later (and can lag a whole metre), so
    // a camera-based test rejected an objective the machine was standing on.
    const Vector3 o = G.firstPerson ? G.walk.pos : G.cam.position;
    // The player's facing, not the camera's: in autoplay the camera is rebuilt
    // from walk.yaw one frame later, so a camera-dot test rejected an item the
    // machine was standing 0.65 m away from and facing - the tuition beat stalled
    // for 1400 game-seconds with every objective in reach.
    float fx = sinf(G.walk.yaw), fz = cosf(G.walk.yaw);
    for (auto& i : g_items) {
        if (i.found) continue;
        const float dx = i.pos.x - o.x, dz = i.pos.z - o.z;
        const float d = sqrtf(dx * dx + dz * dz);
        if (d > 2.2f) continue;                    // must be walked to
        if (d > 0.001f && (dx * fx + dz * fz) / d < 0.35f) continue;  // and looked at
        i.found = true;
        g_crossA = 1.0f;
        Flash(i.title);
        Reveal(i);
        Aud::Play(SND_PAGE, 0.55f);
        Log::Event("EVID", "found %d/%d %s", Found(), Total(), i.title.c_str());
        return;
    }
}
//CHUNK6
void DrawWorld() {
    if (getenv("OV_NOITEMS")) return;
    Gfx::PushLit();   // lamp/fog/camera state for every lit GLB this frame
    for (int i = 0; i < (int)g_items.size(); i++) {
        Item& it = g_items[i];
        if (it.hasModel) {
            float s = it.radius * 2.2f;
            Gfx::SetGrime(it.pos.y);
            // the hotspot's y is the floor under the prop, not its origin
            const float base = Gfx::ModelBaseY(it.model) * s;
            DrawModelEx(it.model, Vector3{ it.pos.x, it.pos.y - base, it.pos.z },
                        Vector3{0,1,0}, 0.0f, Vector3{s,s,s}, Gfx::LitTint());
        } else {
            // Hotspot-only items are invisible furniture: a wire sphere marks
            // where the consequence lives. World-space, so it must draw inside
            // the 3D pass - the old single Draw() mixed 3D and 2D calls, which
            // projected the spheres through the 2D matrix into the wrong place.
            Vector3 dv = Vector3Subtract(it.pos, CamPos());
            if (Vector3Length(dv) > 14.0f) continue;
            Color c = it.found ? Color{120, 180, 140, 90} : Color{232, 206, 140, 140};
            if (i == g_focus && !it.found) c = Color{255, 236, 180, 200};
            DrawSphereWires(it.pos, it.radius * 1.15f, 8, 8, c);
        }
    }
}

void Draw() {
    if (g_items.empty()) return;
    float sc = UiSc();
    // Screen-space layer only: the focus ring, the prompt, the found flash and
    // the counter. The world-space markers live in DrawWorld() (3D pass).
    Vector3 o = CamPos();
    Vector3 fwd = Vector3Normalize(Vector3Subtract(G.cam.target, o));
    if (g_focus >= 0 && !g_items[g_focus].found) {
        Vector2 s = GetWorldToScreen(g_items[g_focus].pos, G.cam);
        DrawCircleLines((int)s.x, (int)s.y, (int)(14 * sc), Color{255,236,180,255});
    }
    if (g_focus >= 0 && !g_items[g_focus].found && g_promptAlpha > 0.01f) {
        const char* t = g_items[g_focus].title.c_str();
        float w = Gfx::TextW(t, 26 * sc, Gfx::fNarr);
        float cx = GetScreenWidth() * 0.5f, cy = GetScreenHeight() * 0.86f;
        Gfx::TextC(t, Vector2{cx - w * 0.5f, cy}, 26 * sc, Fade(Color{230,224,210,255}, g_promptAlpha), Gfx::fNarr);
    }
    if (g_flash > 0.01f) {
        float w = Gfx::TextW(g_flashTitle.c_str(), 30 * sc, Gfx::fUI);
        float cx = GetScreenWidth() * 0.5f, cy = GetScreenHeight() * 0.78f;
        Gfx::TextC(g_flashTitle.c_str(), Vector2{cx - w * 0.5f, cy}, 30 * sc, Fade(Color{150,220,170,255}, g_flash), Gfx::fUI);
    }
    if (g_foundT > 0 && !g_foundText.empty()) {
        // The consequence, read at narration pace: alpha in fast, out slow,
        // same colour family as the Say box so inspection and dialogue read
        // as the same voice.
        float a = std::min(1.0f, g_foundT * 2.0f);
        float sc2 = UiSc();
        std::vector<std::string> lines;
        Gfx::Wrap(g_foundText, 30 * sc2, Gfx::fNarr,
                  GetScreenWidth() * 0.72f, lines);
        float lh = 30 * sc2 * 1.35f;
        float y = GetScreenHeight() * 0.62f;
        for (auto& ln : lines) {
            float w = Gfx::TextW(ln.c_str(), 30 * sc2, Gfx::fNarr);
            Gfx::TextC(ln.c_str(), Vector2{(GetScreenWidth() - w) * 0.5f, y},
                       30 * sc2, Fade(Color{232, 226, 214, 255}, a * 0.92f), Gfx::fNarr);
            y += lh;
        }
    }
    int n = Total();
    if (n > 0) {
        char buf[32];
        snprintf(buf, sizeof(buf), "%d/%d", Found(), n);
        float w = Gfx::TextW(buf, 22 * sc, Gfx::fUI);
        Gfx::TextC(buf, Vector2{GetScreenWidth() - w - 24 * sc, 24 * sc}, 22 * sc, Color{200,190,170,255}, Gfx::fUI);
    }
}
//CHUNK7
void BuildRoom(RoomId r, int phase) {
    Clear();
    g_focus = -1;
    // The room's own furniture is the story's consequence ledger. The same
    // objects read differently as the story darkens: phase 0 is Part 1's early
    // days, phase 1 is the exam stretch, phase 2 is Part 2's black-and-white
    // era. The escalation is the point - the player walks the same room and
    // watches it stop being a bedroom.
    auto pick = [](int p, const char* t0, const char* t1, const char* t2) {
        return p == 0 ? t0 : (p == 1 ? t1 : t2);
    };
    switch (r) {
        case ROOM_STUDY:
            Add(r, "desk",     0.00f, 0.72f, -1.85f, 0.30f, "the desk",
                pick(phase,
                     "The desk is empty except for a single sheet of paper.",
                     "The desk holds three pens, a ruler and a stack of worksheets. None of it is yours. It is the schedule's.",
                     "Today's sheet is on the desk. Yesterday's is underneath it. Under that is the timetable. Under that, there is no desk."),
                0, false);
            Add(r, "bookshelf", 1.30f, 1.55f, -2.10f, 0.26f, "the shelf",
                pick(phase,
                     "Three books. One of them has a page dog-eared at day twelve.",
                     "The dog-eared page is day twelve. You have read past it four times since.",
                     "Three books. You could recite two of them from memory. The third one is winning."),
                0, false);
            Add(r, "lamp",    -0.50f, 0.80f, 0.06f, 0.20f, "the lamp",
                pick(phase,
                     "The lamp hums. It has been on since yesterday.",
                     "The lamp hums. You stopped hearing it, the way you stopped hearing the fridge.",
                     "The lamp hums at the same pitch as the fridge. The whole house hums back."),
                0, false);
            Add(r, "clock",    2.02f, 1.70f, -1.35f, 0.22f, "the clock",
                pick(phase,
                     "The clock reads 03:17 and has stopped.",
                     "The clock reads 03:17. It has read 03:17 for nine days.",
                     "You stopped winding the clock. The timetable keeps the time now."),
                0, false);
            Add(r, "radio",   0.26f, 0.74f, -1.68f, 0.18f, "the radio",
                pick(phase,
                     "A radio on the desk. It is off. Nobody has turned it on since the ceremony.",
                     "The radio is off. The news would only be about exams anyway.",
                     "The radio stays off. Quiet is one less thing to think about."),
                0);
            Add(r, "window",   1.95f, 1.50f, 0.60f, 0.35f, "the window",
                pick(phase,
                     "The window shows the streetlight. You are not in it.",
                     "The streetlight is on. You check it the way other people check the weather.",
                     "The streetlight goes off at dawn. That is how the window tells you what kind of day it will be."),
                0, false);
            Add(r, "door",     0.00f, 1.10f, 2.20f, 0.30f, "the door",
                pick(phase,
                     "The door is shut. Nobody has knocked today.",
                     "The door stays shut. A knock would be a question, and questions cost hours.",
                     "The door knows one word: studying. Through the door, it is the only word you say."),
                0, false);
            break;
        case ROOM_LIVING:
            Add(r, "bed",      0.00f, 0.45f, 1.00f, 0.45f, "the couch",
                pick(phase,
                     "You have not sat on it since the evening they told you.",
                     "The couch keeps your shape. You sit on its edge anyway.",
                     "You sit on the edge of the couch. Sitting properly would mean staying."),
                0, false);
            Add(r, "plant",    -1.85f, 1.62f, 1.15f, 0.30f, "the lamp",
                pick(phase,
                     "The floor lamp has been on all evening.",
                     "The floor lamp has been on all evening. Nobody switched it off.",
                     "The floor lamp is on. It is daytime. Nobody has noticed, including you."),
                0, false);
            Add(r, "chair",    1.42f, 0.45f, 0.92f, 0.24f, "the chair",
                pick(phase,
                     "A chair pulled out from the table. You have not sat in it for days.",
                     "The chair is still pulled out. Nobody has pushed it back in.",
                     "The chair is still pulled out from the table. It has been weeks. Nobody mentions it."),
                0, false);
            Add(r, "door",     0.00f, 1.10f, 2.40f, 0.30f, "their door",
                pick(phase,
                     "Their door is shut. The television murmurs through it, laughing at something.",
                     "Their door is shut. The television laughs at something. It is not with you.",
                     "Their door is shut. You are grateful. You hate that you are grateful."),
                0, false);
            Add(r, "window",  -2.85f, 1.60f, 0.00f, 0.35f, "the window",
                pick(phase,
                     "The window is getting dark. You did not see it happen.",
                     "The window is dark. The streetlight came on without you noticing.",
                     "The window is dark. Days end now without asking you first."),
                0, false);
            break;
        case ROOM_STAFF:
            // The teacher's room: the desk the paper is put down on, the notice
            // board, the chair that is never pulled out for you.
            Add(r, "desk",      0.00f, 0.80f, -0.60f, 0.42f, "the desk",
                pick(phase,
                     "A stack of papers, squared off. Yours is not on top.",
                     "Your paper is on this desk somewhere. You can see the corner of it.",
                     "The desk has a single red pen on it, capped, waiting."), 0, false);
            Add(r, "notice",   -2.30f, 1.30f, -0.40f, 0.30f, "the shelf",
                pick(phase,
                     "A shelf of past papers, older than you.",
                     "Past papers in dated piles. Somebody else's name on every top one.",
                     "The shelf is dusty where the papers used to be pulled from."), 0, false);
            Add(r, "chair",     1.85f, 0.50f, 1.55f, 0.26f, "the chair",
                pick(phase,
                     "A chair for visitors. Nobody is sitting in it.",
                     "The visitor chair. You have stood next to it twice this term.",
                     "The visitor chair is turned to the wall."), 0, false);
            break;
        case ROOM_TUITION:
            // The tuition room: the table, the board, the clock that is two
            // minutes ahead because the teacher sets it that way.
            Add(r, "table",     0.00f, 0.44f, -1.05f, 0.40f, "the table",
                pick(phase,
                     "A table with one chair at it. The other students sit on the floor.",
                     "The table is covered in other people's worksheets. Yours is under them.",
                     "The table is clear. You are the last student left at it."), 0, false);
            Add(r, "clock",     0.55f, 1.70f, -2.02f, 0.24f, "the clock",
                pick(phase,
                     "The clock is two minutes fast. The teacher says it is discipline.",
                     "Two minutes fast, as always. Two minutes is the whole difference now.",
                     "The clock is two minutes fast and you have stopped correcting for it."), 0, false);
            Add(r, "board",     0.00f, 1.60f, -2.04f, 0.40f, "the board",
                pick(phase,
                     "The board is full of worked examples. You have copied all of them.",
                     "The board's examples are the ones you saw at school, worked slower.",
                     "The board is half erased, like the lesson gave up."), 0, false);
            break;
        case ROOM_EXAM:
            // The exam hall: rows of desks, the invigilator's clock, the board.
            Add(r, "desk",      0.00f, 0.74f, -1.20f, 0.46f, "the desks",
                pick(phase,
                     "Rows of desks, each with a printed sheet face down on it.",
                     "Thirty desks. One of them will have your name on the sheet.",
                     "The desks are empty. The sheets are face down anyway."), 0, false);
            Add(r, "clock",     0.00f, 1.75f, -2.20f, 0.30f, "the clock",
                pick(phase,
                     "The clock over the board. It is the only thing everybody watches.",
                     "The clock is still the only thing everybody watches.",
                     "The clock has been checked so many times it has stopped being a clock."), 0, false);
            Add(r, "board",     0.00f, 1.55f, -2.24f, 0.44f, "the board",
                pick(phase,
                     "The board is blank for the exam. The blankness is organised.",
                     "The board says the paper is two hours. Yours will take four.",
                     "The board still says two hours."), 0, false);
            break;
        case ROOM_HALL:
            Add(r, "bookshelf", -1.16f, 1.60f, -0.10f, 0.26f, "the cupboard", "Meter cupboard. The door does not shut.", 0, false);
            Add(r, "lamp",     -1.10f, 2.68f, 0.30f, 0.20f, "the lamp",  "The bulkhead lamp has been on for weeks.", 0, false);
            Add(r, "clock",     0.00f, 1.60f, -1.55f, 0.22f, "the notice", "A notice about the fire door, taped at eye height.", 0, false);
            break;
        case ROOM_KITCHEN:
            Add(r, "chair",     0.30f, 0.45f, 0.90f, 0.24f, "the chair",
                pick(phase,
                     "One chair. The table is set for one.",
                     "One chair. The table is set for one, and the setting has stopped being for guests.",
                     "One chair. The table has been set for one for a month."), 0);
            Add(r, "plant",     -1.30f, 0.30f, -1.10f, 0.28f, "the plant",
                pick(phase,
                     "A small plant on the windowsill. It is turning towards the glass.",
                     "The plant on the windowsill has turned fully towards the glass. There is nothing out there.",
                     "The plant on the windowsill is dead. You keep watering it. Ritual is a kind of hope."), 0);
            Add(r, "lamp",      1.25f, 1.00f, 0.20f, 0.20f, "the lamp",
                pick(phase,
                     "The kitchen bulb buzzes louder than the study lamp.",
                     "The kitchen bulb buzzes. It is the loudest thing in the house after midnight.",
                     "The kitchen bulb buzzes. You eat under it standing up, so the plate can go straight back."), 0);
            break;
        default: break;
    }
    Log::Event("ROAM", "room=%d phase=%d items=%d", (int)r, phase, (int)g_items.size());
}
}  // namespace Interact
//CHUNK8
static void Submit() {
    if ((int)PuzzleState::entry.size() != 3) return;
    int v = atoi(PuzzleState::entry.c_str());
    if (v == PuzzleState::target) {
        PuzzleState::solved = true;
        PuzzleState::alpha = 1.0f;
        PuzzleState::flash = 1.0f;
        Aud::Play(SND_PAGE, 0.7f);
        Log::Event("PUZZLE", "code solved");
    } else {
        PuzzleState::entry.clear();
        PuzzleState::flash = 1.0f;
        Aud::Play(SND_THUD, 0.5f);
    }
}
// One key press, from either the keyboard or the on-screen keypad. The keypad
// exists because phones have no KEY_ZERO..KEY_NINE: without it a ST_CODE step
// is a hard dead end on Android.
static void PressKey(int idx) {
    if (idx <= 9) {
        char c = (idx < 9) ? (char)('1' + idx) : '0';
        if ((int)PuzzleState::entry.size() < 3) {
            PuzzleState::entry.push_back(c);
            Aud::Play(SND_PAGE, 0.30f);
        }
    } else if (idx == 10) {
        if (!PuzzleState::entry.empty()) PuzzleState::entry.pop_back();
    } else {
        Submit();
    }
}
namespace Puzzle {
void Init(int code, const std::string& prompt) { PuzzleState::Init(code, prompt); }
void Begin(int code, const std::string& prompt) { PuzzleState::Init(code, prompt); }
void End() { PuzzleState::End(); }
void Update(float dt) {
    (void)dt;
    if (!PuzzleState::active) return;
    if (PuzzleState::flash > 0.01f) PuzzleState::flash -= GetFrameTime() * 3.0f;
    if (PuzzleState::alpha < 1.0f) PuzzleState::alpha = std::min(1.0f, PuzzleState::alpha + GetFrameTime() * 3.0f);
    for (int k = 0; k < 10; k++) {
        if (IsKeyPressed((KeyboardKey)(KEY_ZERO + k))) PressKey(k == 0 ? 9 : k - 1);
    }
    if (IsKeyPressed(KEY_BACKSPACE)) PressKey(10);
    if (IsKeyPressed(KEY_ENTER) || IsKeyPressed(KEY_KP_ENTER)) PressKey(11);
    // Keypad taps. Gated on alpha so a tap meant for the fading-in plate
    // cannot enter a digit the player has not seen yet.
    if (PuzzleState::alpha > 0.5f &&
        (IsMouseButtonPressed(MOUSE_LEFT_BUTTON) || TapPressed())) {
        PuzzleLayout L = Layout();
        Vector2 p = (GetTouchPointCount() > 0) ? GetTouchPosition(0) : GetMousePosition();
        for (int i = 0; i < 12; i++) {
            Rectangle r = KeyRect(i, L);
            if (p.x >= r.x && p.x < r.x + r.width && p.y >= r.y && p.y < r.y + r.height) {
                PressKey(i);
                break;
            }
        }
    }
}
void Draw() {
    if (!PuzzleState::active) return;
    PuzzleLayout L = Layout();
    float sc = L.sc, bw = L.bw, bh = L.bh, bx = L.bx, by = L.by;
    float a = PuzzleState::alpha;
    if (a < 0.01f) return;
    DrawRectangleRounded(Rectangle{bx, by, bw, bh}, 0.12f, 24 * sc, Fade(Color{30, 28, 34, 230}, a));
    Gfx::TextC(PuzzleState::prompt.c_str(), Vector2{bx + 16 * sc, by + 14 * sc}, 22 * sc, Fade(Color{210, 200, 180, 255}, a), Gfx::fUI);
    char slots[8];
    const std::string& e = PuzzleState::entry;
    slots[0] = e.size() > 0 ? e[0] : '_';
    slots[1] = ' ';
    slots[2] = e.size() > 1 ? e[1] : '_';
    slots[3] = ' ';
    slots[4] = e.size() > 2 ? e[2] : '_';
    slots[5] = 0;
    float sw = Gfx::TextW(slots, 48 * sc, Gfx::fUI);
    Gfx::TextC(slots, Vector2{bx + bw * 0.5f - sw * 0.5f, by + 44 * sc}, 48 * sc, Fade(Color{240, 230, 200, 255}, a), Gfx::fUI);
    if (a > 0.5f) {
        // On-screen keypad: the only digit input on a phone.
        static const char* labels[12] = {"1","2","3","4","5","6","7","8","9","0","<-","OK"};
        for (int i = 0; i < 12; i++) {
            Rectangle r = KeyRect(i, L);
            Color plate = (i == 11) ? Color{46, 62, 48, 235} : Color{38, 36, 44, 235};
            DrawRectangleRounded(r, 0.18f, 6, Fade(plate, a));
            Color tc = (i == 11) ? Color{150, 220, 170, 255} : Color{226, 216, 196, 255};
            float lw = Gfx::TextW(labels[i], 24 * sc, Gfx::fUI);
            Gfx::TextC(labels[i], Vector2{r.x + r.width * 0.5f - lw * 0.5f,
                           r.y + r.height * 0.5f - 14 * sc}, 24 * sc, Fade(tc, a), Gfx::fUI);
        }
    }
    if (PuzzleState::flash > 0.01f) {
        const char* m = PuzzleState::solved ? "unlocked" : "wrong";
        Color mc = PuzzleState::solved ? Color{140, 200, 150, 255} : Color{200, 90, 80, 255};
        Gfx::TextC(m, Vector2{bx + bw * 0.5f - 36 * sc, by + 80 * sc}, 20 * sc, Fade(mc, PuzzleState::flash), Gfx::fUI);
    }
}
bool Active() { return PuzzleState::Active(); }
bool Solved() { return PuzzleState::Solved(); }
}  // namespace Puzzle