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
    if (Tap() && hit >= 0 && !g_items[hit].found) {
        g_items[hit].found = true;
        g_crossA = 1.0f;
        Flash(g_items[hit].title);
        Aud::Play(SND_PAGE, 0.55f);
        Log::Event("EVID", "found %d/%d %s", Found(), Total(), g_items[hit].title.c_str());
    }
}
//CHUNK6
void DrawWorld() {
    if (getenv("OV_NOITEMS")) return;
    Gfx::PushLit();   // lamp/fog/camera state for every lit GLB this frame
    for (int i = 0; i < (int)g_items.size(); i++) {
        Item& it = g_items[i];
        if (!it.hasModel) continue;
        float s = it.radius * 2.2f;
        Gfx::SetGrime(it.pos.y);
        // the hotspot's y is the floor under the prop, not its origin
        const float base = Gfx::ModelBaseY(it.model) * s;
        DrawModelEx(it.model, Vector3{ it.pos.x, it.pos.y - base, it.pos.z },
                    Vector3{0,1,0}, 0.0f, Vector3{s,s,s}, Gfx::LitTint());
    }
}

void Draw() {
    if (g_items.empty()) return;
    float sc = UiSc();
    Vector3 o = CamPos();
    Vector3 fwd = Vector3Subtract(G.cam.target, o);
    fwd = Vector3Normalize(fwd);
    for (int i = 0; i < (int)g_items.size(); i++) {
        Item& it = g_items[i];
        Vector3 dv = Vector3Subtract(it.pos, o);
        float dist = Vector3Length(dv);
        if (dist > 14.0f) continue;
        Vector3 dir = Vector3Normalize(dv);
        if (Vector3DotProduct(fwd, dir) < 0.86f) continue;
        float r = it.radius * std::max(0.35f, 1.0f - dist * 0.05f);
        Color c = it.found ? Color{120, 180, 140, 255} : Color{232, 206, 140, 255};
        if (i == g_focus && !it.found) c = Color{255, 236, 180, 255};
        if (!it.hasModel) {
            DrawSphereWires(it.pos, r, 8, 8, c);
        }
        if (i == g_focus && !it.found) {
            Vector2 s = GetWorldToScreen(it.pos, G.cam);
            DrawCircleLines((int)s.x, (int)s.y, 14 * sc, Color{255,236,180,255});
        }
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
    int n = Total();
    if (n > 0) {
        char buf[32];
        snprintf(buf, sizeof(buf), "%d/%d", Found(), n);
        float w = Gfx::TextW(buf, 22 * sc, Gfx::fUI);
        Gfx::TextC(buf, Vector2{GetScreenWidth() - w - 24 * sc, 24 * sc}, 22 * sc, Color{200,190,170,255}, Gfx::fUI);
    }
}
//CHUNK7
void BuildRoom(RoomId r) {
    Clear();
    g_focus = -1;
    switch (r) {
        case ROOM_STUDY:
            Add(r, "desk",     0.00f, 0.72f, -1.85f, 0.30f, "the desk",  "The desk is empty except for a single sheet of paper.", 0, false);
            Add(r, "bookshelf", 1.30f, 1.55f, -2.10f, 0.26f, "the shelf", "Three books. One of them has a page dog-eared at day twelve.", 0, false);
            Add(r, "lamp",    -0.50f, 0.80f, 0.06f, 0.20f, "the lamp",  "The lamp hums. It has been on since yesterday.", 0, false);
            Add(r, "clock",    2.02f, 1.70f, -1.35f, 0.22f, "the clock", "The clock reads 03:17 and has stopped.", 0, false);
            break;
        case ROOM_LIVING:
            Add(r, "bed",      0.00f, 0.45f, 1.00f, 0.45f, "the couch", "You have not sat on it since the evening they told you.", 0, false);
            Add(r, "plant",    -1.85f, 1.62f, 1.15f, 0.30f, "the lamp",  "The floor lamp has been on all evening.", 0, false);
            Add(r, "chair",    1.42f, 0.45f, 0.92f, 0.24f, "the chair", "A chair pulled out from the table. You have not sat in it for days.", 0, false);
            break;
        case ROOM_HALL:
            Add(r, "bookshelf", -1.16f, 1.60f, -0.10f, 0.26f, "the cupboard", "Meter cupboard. The door does not shut.", 0, false);
            Add(r, "lamp",     -1.10f, 2.68f, 0.30f, 0.20f, "the lamp",  "The bulkhead lamp has been on for weeks.", 0, false);
            Add(r, "clock",     0.00f, 1.60f, -1.55f, 0.22f, "the notice", "A notice about the fire door, taped at eye height.", 0, false);
            break;
        case ROOM_KITCHEN:
            Add(r, "chair",     0.30f, 0.45f, 0.90f, 0.24f, "the chair", "One chair. The table is set for one.", 0);
            Add(r, "plant",     -1.30f, 0.30f, -1.10f, 0.28f, "the plant", "A small plant on the windowsill. It is turning towards the glass.", 0);
            Add(r, "lamp",      1.25f, 1.00f, 0.20f, 0.20f, "the lamp",  "The kitchen bulb buzzes louder than the study lamp.", 0);
            break;
        default: break;
    }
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