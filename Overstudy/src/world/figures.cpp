#include <cstdlib>
// OVERSTUDY - figures.cpp : jointed human figures built from primitives.
// Everything is real-world scale (1 unit = 1 metre). No capsules, no boxes-as-people:
// each figure has a head with a face plate and eyes, neck, chest, pelvis, two-segment
// arms with hands, two-segment legs with feet, and idle breathing / walk swing.
#include "game.h"
#include "rlgl.h"
#include <unordered_map>

static Color Shade(Color c, float f) {
    return Color{ (unsigned char)std::min(255.0f, c.r * f),
                  (unsigned char)std::min(255.0f, c.g * f),
                  (unsigned char)std::min(255.0f, c.b * f), c.a };
}

static void Seg(Vector3 a, Vector3 b, float r, Color c) {
    if (r < 0.004f) return;
    Color lit = Gfx::Shade(Vector3{ (a.x + b.x) * 0.5f, (a.y + b.y) * 0.5f, (a.z + b.z) * 0.5f }, c);
    DrawCylinderEx(a, b, r, r * 0.92f, 7, lit);
    DrawSphereEx(b, r * 0.92f, 6, 5, lit);
}

// Every part of a figure is lit by the room lamp at its own position, so a
// person standing at the desk edge falls off into darkness like everything else.
static void CubeV(Vector3 c, Vector3 s, Color col) {
    DrawCubeV(c, s, Gfx::Shade(c, col));
}

// Draws a person. `t` is global time (breathing), pose changes the silhouette.
// Character GLBs (assets/models/person_*.glb) are cached per kind. A single
// cache slot is not enough: a room that draws a crowd, a mother, a father and a
// guard alternates four kinds every frame, and the old single slot unloaded and
// re-read the GLB from disk for each switch - four file loads plus texture
// uploads per frame, which measured 4 fps in the auditorium. One entry per kind
// loads each file once for the life of the process.
static std::unordered_map<std::string, Model> g_personModels;

static Model* PersonModel(const char* kind) {
    auto it = g_personModels.find(kind);
    if (it != g_personModels.end()) return it->second.meshCount ? &it->second : nullptr;
    Model m = LoadModel(TextFormat("assets/models/%s.glb", kind));
    if (m.meshCount == 0) {
        g_personModels[kind] = Model{};      // remember the miss, do not retry
        return nullptr;
    }
    if (!getenv("OV_NOLIT")) Gfx::UseLit(m);   // lit per-pixel, same as the props
    // The cast is the only geometry in the game carrying a baked vertex ramp
    // (0.55..1.0 per face, the PS1 facet look). Every prop is shaded once by the
    // lamp, so the cast came out about 22% darker than the furniture it stands
    // next to - which is a large part of why the people looked pasted into the
    // room. Scaling the diffuse colour back up keeps the facet ramp and puts the
    // average brightness back on the same footing as everything else.
    for (int mi = 0; mi < m.materialCount; mi++) {
        Color* d = &m.materials[mi].maps[MATERIAL_MAP_DIFFUSE].color;
        d->r = (unsigned char)std::min(255, (int)(d->r * 1.28f));
        d->g = (unsigned char)std::min(255, (int)(d->g * 1.28f));
        d->b = (unsigned char)std::min(255, (int)(d->b * 1.28f));
    }
    g_personModels[kind] = m;
    return &g_personModels[kind];
}

// Debug hook: OV_FLATFIG=1 draws the cast with a 1x1 white map, so the figure
// is flat-shaded and any hole in the body is a hole in the geometry rather than
// a dark texel. Used to separate "the mesh is broken" from "the map is wrong".
static Texture2D FlatMap() {
    static Texture2D w = { 0 };
    if (w.id == 0) {
        Image img = GenImageColor(2, 2, WHITE);
        w = LoadTextureFromImage(img);
        UnloadImage(img);
    }
    return w;
}

// Animation clips per kind, loaded once. raylib's glTF animation loader is
// fine here - the earlier "LoadModelAnimations segfaults" read came from a test
// harness that called it without a window, so the rig is evaluated at runtime
// rather than baked into one mesh per pose.
struct PersonClips { ModelAnimation* clips = nullptr; int count = 0; };
static std::unordered_map<std::string, PersonClips> g_clips;

static ModelAnimation* ClipForPose(const char* kind, Pose pose, int* frameOut) {
    auto it = g_clips.find(kind);
    if (it == g_clips.end()) {
        PersonClips pc;
        pc.clips = LoadModelAnimations(TextFormat("assets/models/%s.glb", kind), &pc.count);
        it = g_clips.emplace(kind, pc).first;
    }
    if (!it->second.clips || it->second.count <= 0) return nullptr;
    const char* want = "Idle";
    float rate = 24.0f;
    switch (pose) {
        case POSE_WALK:      want = "Walk"; rate = 50.0f; break;
        case POSE_SIT:       want = "Sit"; break;
        case POSE_HEAD_DOWN: want = "HeadDown"; break;
        case POSE_CRY:       want = "Cry"; break;
        case POSE_FALL:      want = "Fall"; rate = 25.0f; break;
        default:             want = "Idle"; break;
    }
    for (int i = 0; i < it->second.count; i++) {
        ModelAnimation& a = it->second.clips[i];
        if (strcmp(a.name, want) != 0) continue;
        *frameOut = (a.frameCount > 1) ? (int)fmodf(rate * 0.0f, (float)a.frameCount) : 0;
        return &a;
    }
    *frameOut = 0;
    return &it->second.clips[0];
}

static bool DrawPersonGlb(const Person& p) {
    if (!p.glb || !p.glb[0]) return false;
    Model* m = PersonModel(p.glb);
    if (!m) return false;
    Gfx::PushLit();
    if (getenv("OV_DEBUG"))
        TraceLog(LOG_INFO, "PERSDRAW %s meshes=%d mats=%d scale=%.2f pos=%.2f,%.2f,%.2f",
                 p.glb, m->meshCount, m->materialCount, p.scale, p.pos.x, p.pos.y, p.pos.z);
    // The body is skinned, so the pose is a clip the rig evaluates: real hip,
    // knee and elbow bends instead of one rigid mesh leaning as a block. That is
    // the whole reason the cast is rigged - a rigid body cannot fold at a joint,
    // so every seated pose had to be faked by dropping the figure into its chair
    // and every stride was a whole-body bob. There is no rigid path any more: a
    // model without a clip draws in its rest pose rather than being faked.
    int clipFrame = 0;
    ModelAnimation* clip = ClipForPose(p.glb, (Pose)p.pose, &clipFrame);
    const float atY = p.pos.y;
    Gfx::SetGrime(atY);                 // trouser hems, shoes
    if (clip) {
        // Every clip is 58-147 frames at 24 fps. Held poses (sit, cry, head
        // down) are two identical keyframes, so any frame renders the pose.
        int f = 0;
        if (clip->frameCount > 1) {
            const float rate = (p.pose == POSE_WALK) ? 50.0f
                             : (p.pose == POSE_FALL) ? 25.0f : 24.0f;
            f = (int)fmodf(p.anim * rate, (float)clip->frameCount);
            if (f < 0) f = 0;
        }
        // Skinning is evaluated on the CPU and re-uploads every primitive of the
        // body (six of them), so a 45-person audience cost ~0.35 s a frame under
        // software rasterisation. Two cuts without touching the look: bodies
        // past 8 m keep whatever pose the shared mesh already has (at 240 lines
        // a sway three rooms away is invisible), and a frame that is already
        // uploaded is not re-uploaded.
        if (getenv("OV_DEBUG"))
            TraceLog(LOG_INFO, "PERSANIM %s clip=%s frames=%d bones=%d mesh0bones=%d f=%d dist=%.1f",
                     p.glb, clip->name, clip->frameCount, clip->boneCount,
                     m->meshCount && m->meshes[0].boneIds ? 1 : 0, f,
                     sqrtf((p.pos.x - G.cam.position.x) * (p.pos.x - G.cam.position.x) +
                           (p.pos.z - G.cam.position.z) * (p.pos.z - G.cam.position.z)));
        const float dx = p.pos.x - G.cam.position.x, dz = p.pos.z - G.cam.position.z;
        const bool nearby = (dx * dx + dz * dz) < 64.0f;
        // The cache starts EMPTY, not at frame 0: comparing a default-initialised
        // entry against frame 0 made the first upload a no-op, so every figure
        // that holds a still pose drew in its glTF rest pose - which is the
        // T-pose that showed up across the cast in game.
        static std::unordered_map<Model*, int> uploaded;
        auto seen = uploaded.find(m);
        const bool first = (seen == uploaded.end());
        const bool moving = (p.pose == POSE_WALK || p.pose == POSE_FALL);
        if (first || (nearby && (moving || seen->second != f))) {
            UpdateModelAnimation(*m, *clip, f);
            uploaded[m] = f;
        }
    }
    // The cast is dressed with garment plates that are single-sided (a cardigan
    // front, a backpack strap, an apron bib). With backface culling on, every
    // plate you see from behind is transparent, so the body shows through as
    // black wedges - which is what read as "wireframe" figures. A body is a few
    // hundred triangles, so drawing both sides costs almost nothing: measured
    // in tools/figshot, the jagged gaps disappear completely with culling off.
    rlDisableBackfaceCulling();
    rlPushMatrix();
    rlTranslatef(p.pos.x, p.pos.y, p.pos.z);
    rlRotatef(p.yaw * RAD2DEG, 0.0f, 1.0f, 0.0f);
    rlScalef(p.scale, p.scale, p.scale);
    const bool flat = getenv("OV_FLATFIG") != nullptr;
    if (flat) {
        for (int i = 0; i < m->materialCount; i++)
            m->materials[i].maps[MATERIAL_MAP_DIFFUSE].texture = FlatMap();
    }
    DrawModel(*m, Vector3{ 0.0f, 0.0f, 0.0f }, 1.0f, Gfx::LitTint());
    rlPopMatrix();
    rlEnableBackfaceCulling();
    return true;
}

void World::DrawPerson(const Person& p, float t) {
    (void)t;
    if (!p.visible) return;
    // GLB or nothing. The old primitive-built person was the last rigid body in
    // the game - a stack of boxes that could not bend, so it clipped the moment
    // a beat asked it to sit or fall. Every role now has a skinned model, and a
    // missing one is a content bug worth seeing rather than papering over.
    DrawPersonGlb(p);
}
