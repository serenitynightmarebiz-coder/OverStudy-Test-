// Procedural painterly portraits, cached per speaker. Reconstructed after the
// 2026-11-24 workspace purge from call sites and commit-message evidence:
// "ui/portraits.cpp + Gfx::DrawPortrait/ClearPortraits: procedural painterly
// portraits cached per speaker, fallback to plain label".
#include "game.h"
#include "gfx_internal.h"

namespace Gfx {

namespace {

struct PortraitEntry {
    const char* who;
    RenderTexture2D tex;
    bool valid;
};

// A handful of cached slots is enough: the story never shows more than a few
// speakers per scene.
PortraitEntry g_portraits[8];
int g_portraitCount = 0;

PortraitEntry* FindPortrait(const char* who) {
    for (int i = 0; i < g_portraitCount; i++)
        if (strcmp(g_portraits[i].who, who) == 0) return &g_portraits[i];
    return nullptr;
}

// Painterly bust: layered translucent ellipses over a flat background, PSX
// palette, one accent. Deterministic per name so a speaker always looks the
// same across scenes.
RenderTexture2D PaintPortrait(const char* who) {
    RenderTexture2D tex = LoadRenderTexture(96, 96);
    BeginTextureMode(tex);
    ClearBackground(BLANK);
    unsigned h = 0;
    for (const char* c = who; *c; c++) h = h * 31 + (unsigned)*c;
    float hueJitter = (float)(h % 7) - 3.0f;
    // backdrop
    DrawRectangle(0, 0, 96, 96, Color{ 34, 30, 36, 255 });
    DrawCircle(48, 40, 34, Color{ 46, 40, 44, 255 });
    // shoulders
    DrawEllipse(48, 92, 30, 16, Color{ 58, 52, 50, 255 });
    // head: layered ellipses give the painted look without texture work
    Color skin = Color{ (unsigned char)(196 + (int)hueJitter), 178, 158, 255 };
    DrawEllipse(48, 44, 17, 21, skin);
    DrawEllipse(48, 40, 15, 17, Color{ 208, 190, 170, 255 });
    // hair block
    DrawEllipse(48, 30, 18, 12, Color{ 42, 34, 30, 255 });
    // eyes + mouth: minimal, uncanny
    DrawRectangle(41, 44, 4, 3, Color{ 24, 22, 24, 255 });
    DrawRectangle(53, 44, 4, 3, Color{ 24, 22, 24, 255 });
    DrawRectangle(44, 55, 9, 2, Color{ 120, 84, 78, 255 });
    EndTextureMode();
    return tex;
}

}  // namespace

void DrawPortrait(const char* who, Vector2 at, float size) {
    if (!who || !who[0]) return;
    PortraitEntry* e = FindPortrait(who);
    if (!e) {
        if (g_portraitCount >= (int)(sizeof(g_portraits) / sizeof(g_portraits[0])))
            return;  // cache full: fall back to the plain label
        e = &g_portraits[g_portraitCount++];
        e->who = who;
        e->tex = PaintPortrait(who);
        e->valid = true;
    }
    if (!e->valid) return;
    Rectangle src{ 0, 0, (float)e->tex.texture.width, -(float)e->tex.texture.height };
    Rectangle dst{ at.x, at.y, size, size };
    DrawTexturePro(e->tex.texture, src, dst, Vector2{ 0, 0 }, 0.0f, WHITE);
}

void ClearPortraits() {
    for (int i = 0; i < g_portraitCount; i++) {
        if (g_portraits[i].valid) UnloadRenderTexture(g_portraits[i].tex);
        g_portraits[i].valid = false;
    }
    g_portraitCount = 0;
}

}  // namespace Gfx
