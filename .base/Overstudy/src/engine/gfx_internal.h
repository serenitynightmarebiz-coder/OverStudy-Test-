// Shared state of the graphics layer, split across gfx.cpp (lifetime),
// gfx_tex.cpp (generated surfaces), gfx_shaders.cpp (GLSL and its uniforms) and
// gfx_draw.cpp (primitives). Not part of the public API: game code includes
// game.h and calls Gfx::, never this header.
#pragma once
#include "game.h"
#include "raymath.h"
#include "rlgl.h"
#include <array>

namespace Gfx {
namespace gi {

// The model variant of the lit shader (USE_VNRM) carries the same uniform set as
// the immediate-mode one but is looked up separately, because a missing uniform
// in one program must not silently disable the other.
struct LitLocs {
    int pos = -1, col = -1, range = -1, amb = -1, fog = -1, den = -1, cam = -1, grime = -1;
};

extern RenderTexture2D rt;
extern Shader shLit, shLitN, shPost, shSnap;
extern LitLocs g_litN;

extern int locLightPos, locLightCol, locLightRange, locAmbient;
extern int locFog, locFogDen, locCamPos, locGrime;
extern int locVig, locBw, locDesat, locGrain, locTilt, locExp, locTime, locRes;

// CPU-baked lighting state (see Gfx::Shade).
extern Vector3 lampPos;
extern Color lampCol;
extern float lampRange;
extern Color ambCol, fogCol;
extern float fogDen;
extern Vector3 camPosStore;

extern int rtW, rtH;
extern bool ready;
extern const int PSX_H;

extern Texture2D tex[TEX_COUNT];
// Camera captured for billboard glows: DrawBillboardRec needs the live camera to
// build its basis, and the 3D pass runs inside BeginMode3D.
extern Camera3D camStore;
// Radial falloff sprite used for every lamp halo and light pool.
extern Texture2D glowTex;

extern const char* VS_LIT;
extern const char* FS_LIT;
extern const char* VS_SNAP;
extern const char* FS_SNAP;
extern const char* VS_POST;
extern const char* FS_POST;

Texture2D Finish(Image img);
Texture2D FinishClamp(Image img);
Texture2D MakeGlow();
void EnsureTarget();

}  // namespace gi
}  // namespace Gfx
