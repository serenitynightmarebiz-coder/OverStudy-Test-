// Rendering: lit 3D pass, post-process pass, fonts, crayon doodles.
#include <sstream>
#include "game.h"
#include "log.h"
#include "raymath.h"
#include <array>
#include <unordered_map>
#include <cstdint>
#include "rlgl.h"

namespace Gfx {

Font fNarr{}, fHand{}, fUI{};

namespace gi {

RenderTexture2D rt{};
Shader shLit{}, shPost{}, shSnap{};
// One lit program for GLB models: they are lit from their
// own vertex normals instead of screen-space derivatives.
struct LitLocs {
    int pos = -1, col = -1, range = -1, amb = -1, fog = -1, den = -1, cam = -1, grime = -1, mottle = -1;
};

int locLightPos = -1, locLightCol = -1, locLightRange = -1, locAmbient = -1;
// CPU-baked lighting state (see Gfx::Shade)
Vector3 lampPos = { 0, 3, 0 };
Color lampCol = { 255, 255, 255, 255 };
float lampRange = 10.0f;
Color ambCol = { 40, 40, 40, 255 };
Color drawTint = WHITE;  // set by SetLight, read by LitTint()
Color fogCol = { 0, 0, 0, 255 };
float fogDen = 0.02f;
Vector3 camPosStore = { 0, 0, 0 };
int locFog = -1, locFogDen = -1, locCamPos = -1;
int locVig = -1, locBw = -1, locDesat = -1, locGrain = -1, locTilt = -1, locExp = -1, locTime = -1;
int locRes = -1;
int rtW = 0, rtH = 0;
bool ready = false;

// PSX internal resolution. The console rendered 3D at 320x240 and let the TV
// scale it, so its framebuffer was far coarser than the display. We keep that
// vertical resolution and derive the width from the window aspect (square
// pixels, no stretching). The nearest-neighbour upscale, the 15-bit colour and
// the ordered dither in the post pass are all measured against this grid -
// that combination is what actually reads as "PSX" rather than just "blurry".
const int PSX_H = 240;
Texture2D tex[TEX_COUNT] = {};
Texture2D glowTex = {};                 // radial falloff sprite (MakeGlow)
Camera3D camStore = {};                 // live camera for billboard glows
int locGrime = -1;
int locGamma = -1;

// Radial falloff sprite used for every lamp halo and light pool: a small
// white disc whose alpha falls off smoothly, tinted per call.
Texture2D MakeGlow() {
    const int S = 64;
    Image img = GenImageColor(S, S, Color{ 0, 0, 0, 0 });
    Color* px = (Color*)img.data;
    for (int y = 0; y < S; y++)
        for (int x = 0; x < S; x++) {
            float dx = (x + 0.5f) / S - 0.5f, dy = (y + 0.5f) / S - 0.5f;
            float d = sqrtf(dx * dx + dy * dy) * 2.0f;    // 0 centre, 1 edge
            float a = std::clamp(1.0f - d, 0.0f, 1.0f);
            a = a * a;                                    // soft falloff
            px[y * S + x] = Color{ 255, 255, 255, (unsigned char)(a * 255.0f) };
        }
    Texture2D t = LoadTextureFromImage(img);
    UnloadImage(img);
    return t;
}

// Small deterministic LCG so the generated textures are identical every run.
unsigned int rnd(unsigned int& s) { s = s * 1664525u + 1013904223u; return (s >> 16) & 0x7fff; }

Color Tint(Color c, float f) {
    return Color{ (unsigned char)std::clamp(c.r * f, 0.0f, 255.0f),
                  (unsigned char)std::clamp(c.g * f, 0.0f, 255.0f),
                  (unsigned char)std::clamp(c.b * f, 0.0f, 255.0f), c.a };
}

Color ShadeRGB(int r, int g, int b, int d) {
    return Color{ (unsigned char)std::clamp(r + d, 0, 255),
                  (unsigned char)std::clamp(g + d, 0, 255),
                  (unsigned char)std::clamp(b + d, 0, 255), 255 };
}

// Reference-matched texture pass. Measured off a CC0 PS1 texture set
// (design/refs/textures: 117 files, all 64px, every one carrying exactly 32
// colours at the PS1's 15-bit depth, top colour only 1-5% of pixels). Silently
// shipping a continuous 24-bit gradient is what makes a procedural surface read
// as modern, so every generated surface is quantised into that band here.
//
// Grain is irregular on purpose: the reference textures show speckle, not the
// regular 4x4 checkerboard of an ordered dither (the framebuffer post-pass
// already does that for the screen).
static void PsxQuantise(Image& img) {
    static unsigned char seen[32768];
    memset(seen, 0, sizeof(seen));
    int uniq = 0;
    for (int y = 0; y < img.height; y++) {
        for (int x = 0; x < img.width; x++) {
            Color c = GetImageColor(img, x, y);
            int r = (c.r * 31 + 127) / 255, g = (c.g * 31 + 127) / 255;
            int b = (c.b * 31 + 127) / 255;
            // Two octaves of irregular grain: 1px speckle for the noise the
            // reference textures show, plus a 3px patch so neighbouring pixels
            // share a tone and the surface reads as a few flat shades with
            // speckle rather than as a single flat fill. Together these land the
            // palette at the measured 20-32 colours.
            unsigned h = (unsigned)(x * 73856093u) ^ (unsigned)(y * 19349663u);
            h ^= h >> 13;
            unsigned p = (unsigned)((x / 3) * 83492791u) ^ (unsigned)((y / 3) * 2654435761u);
            p ^= p >> 11;
            int d = 0;
            if ((h & 3u) == 0u) d += (h & 4u) ? 1 : -1;
            d += (int)(p % 3u) - 1;                // -1, 0 or +1 across 3px patches
            if (d) {
                r = std::clamp(r + d, 0, 31);
                g = std::clamp(g + d, 0, 31);
                b = std::clamp(b + d, 0, 31);
            }
            int idx = (r << 10) | (g << 5) | b;
            if (!seen[idx]) { seen[idx] = 1; uniq++; }
            c.r = (unsigned char)(r * 255 / 31);
            c.g = (unsigned char)(g * 255 / 31);
            c.b = (unsigned char)(b * 255 / 31);
            c.a = 255;
            ImageDrawPixel(&img, x, y, c);
        }
    }
    // Printed, not Log::Event: textures are built in Gfx::Init, which runs before
    // Log::Init, so an event here would be dropped.
    printf("TEXQ %dx%d %d colours (15-bit)\n", img.width, img.height, uniq);
}

Texture2D Finish(Image img) {
    PsxQuantise(img);
    Texture2D t = LoadTextureFromImage(img);
    UnloadImage(img);
    SetTextureFilter(t, TEXTURE_FILTER_POINT);
    SetTextureWrap(t, TEXTURE_WRAP_REPEAT);
    return t;
}

// Horizontal planks with a seam and wandering grain lines.
Texture2D MakeWood() {
    const int S = 64, PLANKS = 4, PH = S / PLANKS;
    Image img = GenImageColor(S, S, Color{96, 70, 50, 255});
    unsigned int s = 7u;
    for (int p = 0; p < PLANKS; p++) {
        int base = 96 + (int)(rnd(s) % 25) - 12;
        for (int y = p * PH; y < (p + 1) * PH; y++) {
            for (int x = 0; x < S; x++) {
                float g = sinf((x + p * 13.0f) * 0.55f + sinf(y * 0.9f) * 1.4f);
                int v = base + (int)(g * 9.0f) + (int)(rnd(s) % 7) - 3;
                ImageDrawPixel(&img, x, y, ShadeRGB(v, (int)(v * 0.74f), (int)(v * 0.53f), 0));
            }
        }
        for (int x = 0; x < S; x++) ImageDrawPixel(&img, x, p * PH, Color{38, 26, 18, 255});
    }
    return Finish(img);
}

// Flat wall paint with faint mottling so large walls are not dead flat.
Texture2D MakePlaster() {
    const int S = 64;
    Image img = GenImageColor(S, S, Color{118, 112, 104, 255});
    unsigned int s = 31u;
    for (int i = 0; i < 900; i++)
        ImageDrawPixel(&img, (int)(rnd(s) % S), (int)(rnd(s) % S),
                       ShadeRGB(118, 112, 104, (int)(rnd(s) % 17) - 8));
    return Finish(img);
}

// Off-white paper with ruled lines, for notebooks and the book's pages.
Texture2D MakePaper() {
    const int S = 64;
    Image img = GenImageColor(S, S, Color{238, 234, 222, 255});
    unsigned int s = 91u;
    for (int i = 0; i < 500; i++)
        ImageDrawPixel(&img, (int)(rnd(s) % S), (int)(rnd(s) % S),
                       ShadeRGB(238, 234, 222, (int)(rnd(s) % 13) - 6));
    for (int y = 10; y < S; y += 16)
        for (int x = 0; x < S; x++) ImageDrawPixel(&img, x, y, Color{176, 190, 210, 255});
    return Finish(img);
}

// Square tiles with darker grout, for corridors and bathrooms.
Texture2D MakeTile() {
    const int S = 64, T = 16;
    Image img = GenImageColor(S, S, Color{150, 148, 142, 255});
    unsigned int s = 5u;
    for (int y = 0; y < S; y++)
        for (int x = 0; x < S; x++) {
            int d = (int)(rnd(s) % 11) - 5;
            if (x % T == 0 || y % T == 0) d -= 42;
            ImageDrawPixel(&img, x, y, ShadeRGB(150, 148, 142, d));
        }
    return Finish(img);
}

// Cross-hatched cloth for uniforms and curtains.
Texture2D MakeFabric() {
    const int S = 64;
    Image img = GenImageColor(S, S, Color{92, 96, 110, 255});
    for (int y = 0; y < S; y++)
        for (int x = 0; x < S; x++) {
            int d = ((x + y) % 4 == 0) ? 14 : (((x - y + 64) % 4 == 0) ? -12 : 0);
            ImageDrawPixel(&img, x, y, ShadeRGB(92, 96, 110, d));
        }
    return Finish(img);
}

// Worn leather for book covers.
Texture2D MakeBook() {
    const int S = 64;
    Image img = GenImageColor(S, S, Color{104, 44, 42, 255});
    unsigned int s = 77u;
    for (int i = 0; i < 1200; i++)
        ImageDrawPixel(&img, (int)(rnd(s) % S), (int)(rnd(s) % S),
                       ShadeRGB(104, 44, 42, (int)(rnd(s) % 25) - 12));
    return Finish(img);
}

// Skin and shoe textures are near-white on purpose: the caller's tint supplies
// the actual colour and the texture only adds grain, so one skin map works for
// every character without baking a palette into it.
Texture2D MakeSkin() {
    const int S = 64;
    Image img = GenImageColor(S, S, Color{236, 230, 226, 255});
    unsigned int s = 131u;
    for (int i = 0; i < 900; i++)
        ImageDrawPixel(&img, (int)(rnd(s) % S), (int)(rnd(s) % S),
                       ShadeRGB(236, 230, 226, (int)(rnd(s) % 19) - 9));
    return Finish(img);
}

Texture2D MakeShoe() {
    const int S = 64;
    Image img = GenImageColor(S, S, Color{228, 226, 224, 255});
    unsigned int s = 211u;
    for (int i = 0; i < 700; i++)
        ImageDrawPixel(&img, (int)(rnd(s) % S), (int)(rnd(s) % S),
                       ShadeRGB(228, 226, 224, (int)(rnd(s) % 23) - 11));
    return Finish(img);
}

// Textured sphere. raylib's DrawSphereEx has no UVs, so anything spherical used
// to render as flat colour. Emits triangles through rlgl with texture
// coordinates and per-vertex lamp shading, matching what TexBox does for boxes.
// Defined further down, inside namespace Gfx, so other translation units can
// link against it.


const char* VS_LIT =
"#version 330\n"
"in vec3 vertexPosition;\n"
"in vec2 vertexTexCoord;\n"
"in vec3 vertexNormal;\n"
"in vec4 vertexColor;\n"
"uniform mat4 mvp;\n"
"uniform mat4 matModel;\n"
"uniform mat4 matNormal;\n"
"out vec3 vPos;\n"
"out vec3 vNrm;\n"
"out vec2 vUv;\n"
"out vec4 vCol;\n"
"void main(){\n"
"  vec4 wp = matModel * vec4(vertexPosition, 1.0);\n"
"  vPos = wp.xyz;\n"
"  vNrm = normalize(vec3(matNormal * vec4(vertexNormal, 0.0)));\n"
"  vUv = vertexTexCoord;\n"
"  vCol = vertexColor;\n"
// PSX vertex snapping: the console's rasteriser had no sub-pixel precision, so
// projected vertices landed on whole framebuffer pixels. That quantisation is
// what produces the characteristic geometry wobble as the camera moves. The
// grid is half the render target (NDC spans -1..1) and matches PSX_H=240.
"  vec4 clip = mvp * vec4(vertexPosition, 1.0);\n"
"  if (clip.w > 0.0001) {\n"
"    vec2 grid = vec2(213.0, 120.0);\n"
"    vec2 ndc = clip.xy / clip.w;\n"
"    ndc = floor(ndc * grid + 0.5) / grid;\n"
"    clip.xy = ndc * clip.w;\n"
"  }\n"
"  gl_Position = clip;\n"
"}\n";

const char* FS_LIT =
"#version 330\n"
"in vec3 vPos;\n"
"in vec3 vNrm;\n"
"in vec2 vUv;\n"
"in vec4 vCol;\n"
"uniform sampler2D texture0;\n"
"uniform vec4 colDiffuse;\n"
"uniform float grimeBase;\n"
"uniform vec3 lightPos;\n"
"uniform vec3 lightColor;\n"
"uniform float lightRange;\n"
"uniform vec3 ambientColor;\n"
"uniform vec3 fogColor;\n"
"uniform float fogDensity;\n"
"uniform vec3 camPos;\n"
"uniform float mottleFade;\n"

"uniform float gamma;\n"
"out vec4 finalColor;\n"
"void main(){\n"
// Immediate-mode geometry (DrawCubeV/DrawCylinderEx) does not reliably bind the
// vertexColor attribute for custom shaders, so the surface colour is taken from
// colDiffuse, which rlgl uploads from the current draw colour on every batch.
// Mottling: the reference games' surfaces are dirty and coarse, never a flat
// colour - that flatness is what made clean-palette props still read as modern
// low-poly. A cheap world-position hash breaks each face into ~4cm patches of
// slightly different value, at no texture cost and with no UVs on the meshes.
"  float mh = fract(sin(dot(floor(vPos * 24.0), vec3(12.9898, 78.233, 37.719))) * 43758.5453);\n"
"  float mottle = 0.86 + mh * 0.28;\n"
// Dirt collects at the bottom of things. grimeBase is the model's own base Y,
// set per draw (Gfx::SetGrime); the 1e6 sentinel leaves other geometry alone.
// Alpha cut-out: the nature pack's foliage maps are mostly transparent, and a
// lit shader that ignores alpha renders every leaf card as a black rectangle.
"  float gd = clamp((vPos.y - grimeBase) / 0.55, 0.0, 1.0);\n"
"  float grime = 0.74 + 0.26 * gd;\n"
"  vec4 texel = texture(texture0, vUv);\n"
"  if (texel.a < 0.4) discard;\n"
"  vec3 base = colDiffuse.rgb * mottle * grime * texel.rgb;\n"
// Texture carries the grain, so the mottle above is only a broad tone
// break now; before the GLBs had UVs this was the only variation.

// Immediate-mode geometry (DrawCubeV/DrawCylinderEx) carries no vertex normals,
// so the flat normal is rebuilt from screen-space derivatives of world position.
// A GLB carries real normals, and on a 240-line target a character's thin
// triangles give the derivative path garbage: dFdx/dFdy differ wildly across a
// 2x2 quad that straddles a facet edge, and the camera-facing sign flip then
// flips per quad. That is what sliced the cast into bright/dark wedges that read
// as holes. USE_VNRM is defined for the model shader only.
// Models carry real normals; the derivative path is kept only as a fallback
// for a draw where matNormal did not arrive or the normal is zero (a zero
// normal normalised is NaN, which silently rasterises to nothing).
"  vec3 N;\n"
"  if (dot(vNrm, vNrm) > 0.0001) {\n"
"    N = normalize(vNrm);\n"
// Two-sided: a room shell is authored with outward normals and viewed from
// inside, so the lamp behind the wall's own front face could never light it -
// walls responded to ambient and to nothing else, which is why moving the light
// or changing its range left them at exactly the same value. Flip a normal that
// faces away from the camera. Characters and props keep their normals because
// their visible faces already point at the viewer.
"    if (dot(N, camPos - vPos) < 0.0) N = -N;\n"
"  } else {\n"
"    N = normalize(cross(dFdx(vPos), dFdy(vPos)));\n"
"    if (dot(N, camPos - vPos) < 0.0) N = -N;\n"
"  }\n"
// There used to be an #endif here, left behind when the USE_VNRM variant was
// deleted. With no matching #if the fragment shader could not compile at all
// ("preprocessor error: #endif without #if"), LoadShaderFromMemory fell back to
// raylib's default shader, UseLit() silently no-opped, and every GLB - the room
// shells, the props, the cast - was drawn as texture * tint with no lamp term.
// That is why walls never answered OV_LAMP: they were never lit.
"  vec3 Ld = lightPos - vPos;\n"
"  float dist = length(Ld);\n"
"  vec3 L = Ld / max(dist, 0.0001);\n"
"  float att = clamp(1.0 - dist / max(lightRange, 0.001), 0.0, 1.0);\n"
"  att *= att;\n"
"  float ndl = dot(N, L);\n"
"  float wrap = clamp(ndl * 0.5 + 0.5, 0.0, 1.0);\n"
"  wrap = pow(wrap, 1.25);\n"
// Ambient is not flat: up-facing surfaces catch more of it, and anything turned
// toward the camera gets a soft fill so the room reads without extra lights.
"  vec3 V = normalize(camPos - vPos);\n"
"  float hemi = 0.45 + 0.55 * clamp(N.y * 0.5 + 0.5, 0.0, 1.0);\n"
"  float facing = clamp(dot(N, V), 0.0, 1.0);\n"
"  vec3 amb = ambientColor * (hemi * 0.85 + facing * 0.95);\n"
"  vec3 lit = base * (amb + lightColor * wrap * att * 2.1);\n"
"  float d = length(camPos - vPos);\n"
"  float f = 1.0 - exp(-fogDensity * d);\n"
"  vec3 col = mix(lit, fogColor, clamp(f, 0.0, 1.0));\n"
// The same contrast curve the CPU path ends with (Shade(), OV_GAMMA, default
// 1.45), applied at the same point - after the fog mix. Without it a GLB wall
// was linear while the procedural props standing in front of it were curved, so
// one room showed two different black levels; with it, the ambient values that
// were authored for Shade() mean the same thing on both paths.
"  col = pow(max(col, vec3(0.0)), vec3(gamma));\n"
"  finalColor = vec4(clamp(col, 0.0, 1.0), 1.0);\n"
"}\n";

// PSX vertex-snap pass. The world is lit on the CPU in Shade(), so this shader
// deliberately does no lighting: it reproduces raylib's default textured look
// (texture * vertexColour * colDiffuse) and adds only the vertex quantisation
// that the PS1 rasteriser's lack of sub-pixel precision produced. Binding this
// around the 3D pass is what actually makes geometry wobble - the snapping in
// VS_LIT never ran, because shLit is loaded but never bound.
const char* VS_SNAP =
"#version 330\n"
"in vec3 vertexPosition;\n"
"in vec2 vertexTexCoord;\n"
"in vec4 vertexColor;\n"
"uniform mat4 mvp;\n"
"out vec2 vUv;\n"
"out vec4 vCol;\n"
"void main(){\n"
"  vUv = vertexTexCoord;\n"
"  vCol = vertexColor;\n"
"  vec4 clip = mvp * vec4(vertexPosition, 1.0);\n"
"  if (clip.w > 0.0001) {\n"
"    vec2 grid = vec2(213.0, 120.0);\n"
"    vec2 ndc = clip.xy / clip.w;\n"
"    ndc = floor(ndc * grid + 0.5) / grid;\n"
"    clip.xy = ndc * clip.w;\n"
"  }\n"
"  gl_Position = clip;\n"
"}\n";

const char* FS_SNAP =
"#version 330\n"
"in vec2 vUv;\n"
"in vec4 vCol;\n"
"uniform sampler2D texture0;\n"
"uniform vec4 colDiffuse;\n"
"out vec4 finalColor;\n"
"void main(){\n"
"  finalColor = texture(texture0, vUv) * vCol * colDiffuse;\n"
"}\n";

// The post pass is the only shader actually used for drawing.
const char* VS_POST =
"#version 330\n"
"in vec3 vertexPosition;\n"
"in vec2 vertexTexCoord;\n"
"in vec4 vertexColor;\n"
"uniform mat4 mvp;\n"
"out vec2 fragTexCoord;\n"
"out vec4 fragColor;\n"
"void main(){\n"
"  fragTexCoord = vertexTexCoord;\n"
"  fragColor = vertexColor;\n"
"  gl_Position = mvp * vec4(vertexPosition, 1.0);\n"
"}\n";

const char* FS_POST =
"#version 330\n"
"in vec2 fragTexCoord;\n"
"in vec4 fragColor;\n"
"uniform sampler2D texture0;\n"
"uniform vec4 colDiffuse;\n"
"uniform float vignette;\n"
"uniform float bw;\n"
"uniform float desat;\n"
"uniform float grain;\n"
"uniform float tilt;\n"
"uniform float exposure;\n"
"uniform float time;\n"
"uniform vec2 res;\n"
"out vec4 finalColor;\n"
"float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }\n"
"// 4x4 ordered (Bayer) dither, built arithmetically so it needs no array.\n"
"float bayer2(vec2 a){ a = floor(a); return fract(a.x * 0.5 + a.y * a.y * 0.75); }\n"
"float bayer4(vec2 a){ return bayer2(a * 0.5) * 0.25 + bayer2(a); }\n"
"void main(){\n"
"  vec2 uv = fragTexCoord;\n"
"  vec2 c = uv - 0.5;\n"
"  float a = tilt;\n"
"  vec2 r = vec2(c.x * cos(a) - c.y * sin(a), c.x * sin(a) + c.y * cos(a));\n"
"  uv = r + 0.5;\n"
"  vec4 tex = texture(texture0, uv);\n"
"  vec3 col = tex.rgb * exposure;\n"
"  float lum = dot(col, vec3(0.299, 0.587, 0.114));\n"
"  col = mix(col, vec3(lum), clamp(desat, 0.0, 1.0));\n"
"  vec3 bwcol = vec3(lum);\n"
"  bwcol = clamp((bwcol - 0.5) * 1.28 + 0.5, 0.0, 1.0);\n"
"  col = mix(col, bwcol, clamp(bw, 0.0, 1.0));\n"
"  float d = length(c * vec2(1.0, 0.92));\n"
"  float vig = smoothstep(0.86, 0.20, d);\n"
"  float v = mix(1.0, vig, clamp(vignette, 0.0, 1.0));\n"
"  col *= v;\n"
"  float g = hash(uv * vec2(1024.0, 768.0) + fract(time) * 91.7) - 0.5;\n"
"  col += g * grain;\n"
"  col = clamp(col, 0.0, 1.0);\n"
"  // PSX framebuffer: 15-bit colour (5 bits per channel) with a 4x4 ordered\n"
"  // dither. The console had no true 24-bit output, so it dithered to hide the\n"
"  // banding - the faint checkerboard in flat gradients is period-correct.\n"
"  float dth = bayer4(fragTexCoord * res) - 0.5;\n"
"  col = floor(col * 31.0 + 0.5 + dth) / 31.0;\n"
"  finalColor = vec4(clamp(col, 0.0, 1.0), 1.0);\n"
"}\n";

void EnsureTarget() {
    int w = GetScreenWidth(), h = GetScreenHeight();
    if (w <= 0 || h <= 0) return;
    // Render the 3D pass at PSX height rather than window resolution: the
    // whole effect depends on the framebuffer being much coarser than the
    // display. Width follows the window aspect so the image is not stretched.
    int lh = PSX_H;
    if (getenv("OV_PSX_H")) {
        int h = atoi(getenv("OV_PSX_H"));
        if (h >= 120 && h <= 1440) lh = h;
    }
    int lw = (int)((float)lh * (float)w / (float)h + 0.5f);
    if (lw < 16) lw = 16;
    if (rt.id == 0 || lw != rtW || lh != rtH) {
        if (rt.id != 0) UnloadRenderTexture(rt);
        rt = LoadRenderTexture(lw, lh);
        // POINT, not BILINEAR: a smooth upscale blurs the hard pixel edges and
        // the low resolution then just looks soft instead of period-correct.
        SetTextureFilter(rt.texture, TEXTURE_FILTER_POINT);
        rtW = lw; rtH = lh;
    }
}

float hash1(int x) {
    x = (x << 13) ^ x;
    return (float)(1.0 - ((x * (x * x * 15731 + 789221) + 1376312589) & 0x7fffffff) / 1073741824.0);
}

void CrayonLine(Vector2 a, Vector2 b, Color col, float thick, int seed, float t) {
    const int SEG = 14;
    Vector2 prev = a;
    for (int i = 1; i <= SEG; i++) {
        float f = (float)i / SEG;
        Vector2 p = {a.x + (b.x - a.x) * f, a.y + (b.y - a.y) * f};
        float j = hash1(seed * 37 + i) * 2.4f + sinf(t * 2.0f + seed + i) * 0.7f;
        Vector2 d = {b.x - a.x, b.y - a.y};
        float len = sqrtf(d.x * d.x + d.y * d.y) + 0.001f;
        Vector2 n = {-d.y / len, d.x / len};
        p.x += n.x * j; p.y += n.y * j;
        DrawLineEx(prev, p, thick, col);
        DrawLineEx(prev, p, thick * 0.45f, Fade(col, 0.55f));
        prev = p;
    }
}

} // namespace gi

using namespace gi;

// Every shader in this file is GLSL 330. Android has no GL 3.3 - raylib builds
// there against GLES2 - so on the phone each of these failed to compile and the
// game drew with no valid program. Rather than fork the shaders, the GLSL 330
// text is translated to GLSL ES 100 line by line: in->attribute/varying,
// out->varying, texture()->texture2D(), and the fragment output becomes
// gl_FragColor. The lighting/mottle/fog maths is identical on both.
static std::string EsTranslate(const char* src, bool vertex) {
    std::string out;
    std::istringstream in(src ? src : "");
    std::string line;
    while (std::getline(in, line)) {
        if (line.rfind("#version 330", 0) == 0) {
            out += "#version 100\nprecision highp float;\n";
            out += "#extension GL_OES_standard_derivatives : enable\n";
            continue;
        }
        std::string t = line;
        size_t first = t.find_first_not_of(" \t");
        if (first != std::string::npos) {
            const std::string lead = t.substr(0, first);
            const std::string body = t.substr(first);
            if (body.rfind("in ", 0) == 0)
                t = lead + (vertex ? "attribute " : "varying ") + body.substr(3);
            else if (body.rfind("out vec4 finalColor;", 0) == 0)
                t = lead + "#define finalColor gl_FragColor";
            else if (body.rfind("out ", 0) == 0)
                t = lead + "varying " + body.substr(4);
        }
        size_t p = 0;
        while ((p = t.find("texture(", p)) != std::string::npos) {
            t.replace(p, 8, "texture2D(");
            p += 11;
        }
        out += t;
        out += "\n";
    }
    return out;
}

static Shader LoadProg(const char* vs, const char* fs) {
#if defined(__ANDROID__)
    const std::string v = EsTranslate(vs, true);
    const std::string f = EsTranslate(fs, false);
    Shader sh = LoadShaderFromMemory(v.c_str(), f.c_str());
#else
    Shader sh = LoadShaderFromMemory(vs, fs);
#endif
    return sh;
}

void Init() {
    fNarr = LoadFontEx("assets/fonts/EBGaramond.ttf", 64, nullptr, 0);
    fHand = LoadFontEx("assets/fonts/Caveat.ttf", 64, nullptr, 0);
    fUI = LoadFontEx("assets/fonts/BarlowCondensed-Bold.ttf", 48, nullptr, 0);
    if (fNarr.texture.id == 0) fNarr = GetFontDefault();
    if (fHand.texture.id == 0) fHand = GetFontDefault();
    if (fUI.texture.id == 0) fUI = GetFontDefault();
    SetTextureFilter(fNarr.texture, TEXTURE_FILTER_BILINEAR);
    SetTextureFilter(fHand.texture, TEXTURE_FILTER_BILINEAR);
    SetTextureFilter(fUI.texture, TEXTURE_FILTER_BILINEAR);

    // The lit shader is GLSL 330 and is no longer used for drawing: lighting is
    // baked on the CPU in Shade(). It is loaded only so the uniforms below stay
    // available if the shader path is ever revived.
    shLit = LoadProg(VS_LIT, FS_LIT);
    // There is deliberately only ONE lit program. Two programs (shLit and a
        // USE_VNRM variant, shLitN) shared a single uniform-push path, and the
        // second never received its uniforms: painting them to the screen showed
        // vUv arriving and ambientColor/lightColor arriving as zero, so every
        // model bound to shLitN rendered black - the study went completely dark
        // the moment shLitN started compiling. The normal source is a runtime
        // branch inside the one program now, which has no second push path to
    // fall out of sync.
    shPost = LoadProg(VS_POST, FS_POST);
    shSnap = LoadProg(VS_SNAP, FS_SNAP);
    if (shSnap.id == 0)
        TraceLog(LOG_ERROR, "OV_SNAP shader failed to compile; vertex snapping disabled.");
    if (shLit.id > 0) {
        locLightPos = GetShaderLocation(shLit, "lightPos");
        locLightCol = GetShaderLocation(shLit, "lightColor");
        locLightRange = GetShaderLocation(shLit, "lightRange");
        locAmbient = GetShaderLocation(shLit, "ambientColor");
        locFog = GetShaderLocation(shLit, "fogColor");
        locFogDen = GetShaderLocation(shLit, "fogDensity");
        locCamPos = GetShaderLocation(shLit, "camPos");
        locGrime = GetShaderLocation(shLit, "grimeBase");
        locGamma = GetShaderLocation(shLit, "gamma");
        if (getenv("OV_DEBUG")) {
            TraceLog(LOG_INFO, "LIT locs: pos=%d col=%d range=%d amb=%d fog=%d den=%d cam=%d",
                     locLightPos, locLightCol, locLightRange, locAmbient,
                     locFog, locFogDen, locCamPos);
        }
    }
    if (shPost.id > 0) {
        locVig = GetShaderLocation(shPost, "vignette");
        locBw = GetShaderLocation(shPost, "bw");
        locDesat = GetShaderLocation(shPost, "desat");
        locGrain = GetShaderLocation(shPost, "grain");
        locTilt = GetShaderLocation(shPost, "tilt");
        locExp = GetShaderLocation(shPost, "exposure");
        locTime = GetShaderLocation(shPost, "time");
        locRes = GetShaderLocation(shPost, "res");
    }
    EnsureTarget();
    tex[TEX_WOOD] = MakeWood();
    tex[TEX_PLASTER] = MakePlaster();
    tex[TEX_PAPER] = MakePaper();
    tex[TEX_TILE] = MakeTile();
    tex[TEX_FABRIC] = MakeFabric();
    tex[TEX_BOOK] = MakeBook();
    tex[TEX_SKIN] = MakeSkin();
    tex[TEX_SHOE] = MakeShoe();
    glowTex = MakeGlow();
    ready = true;
}

void Shutdown() {
    for (int i = 0; i < TEX_COUNT; i++)
        if (tex[i].id != 0) UnloadTexture(tex[i]);
    if (rt.id != 0) UnloadRenderTexture(rt);
    if (shLit.id > 0) UnloadShader(shLit);
    if (shSnap.id > 0) UnloadShader(shSnap);
    if (shPost.id > 0) UnloadShader(shPost);
    if (glowTex.id != 0) UnloadTexture(glowTex);
}

void SetLight(Vector3 pos, Color col, float range, Color ambient, Color fog, float fogDensity) {
    lampPos = pos;
    lampCol = col;
    lampRange = range;
    ambCol = ambient;
    fogCol = fog;
    fogDen = fogDensity;
    // Capture-only: OV_FOG scales the density, so an exterior view can be judged
    // without the interior-tuned fog swallowing everything past 25 m.
    if (getenv("OV_FOG")) fogDen *= (float)atof(getenv("OV_FOG"));
    // The per-draw tint used to carry the whole night look: models were drawn
    // with raylib's default shader, so a per-draw tint was the only lever a room
    // had over them, and at night it was dimmed to 0.46 of a warm colour. Once
    // FS_LIT started compiling (an orphan #endif had kept it dead), that tint was
    // multiplied by the shader's own ambient and lamp terms - dimming the room
    // twice and putting the study at luma 6 against the reference's 37. The tint
    // is identity now: warmth and falloff come from lightColor in the shader.
    drawTint = WHITE;
    // Both lit shaders get the room's state here, not in PushLit alone. PushLit is
    // called from the prop/cast/scenery paths, but the study draws its shell on a
    // path that never called it: shLitN (which UseLit prefers when it compiles)
    // then had zeroed lamp, ambient and fog, and every model bound to it rendered
    // black. One writer, always run: the black room cannot come back by call order.
    PushLit();
}

Color LitTint() { return drawTint; }

// Lowest point of a model in its own space. Props are placed by their base - the
// Scenery()/Interact::Add() y is the height of the floor (or shelf, or sill) under
// the object - but a third of the library assets are not authored that way: the
// ALEX chairs sit 7 cm below zero, the bookshelves 11 cm, and the wall clocks and
// coat hooks are pivoted around their middle, so they drew buried in the wall they
// hang on. Measuring the mesh once per upload and offsetting by this keeps every
// caller's y meaning "this is where the object stands".
float ModelBaseY(Model& m) {
    static std::unordered_map<unsigned, float> cache;
    if (m.meshCount <= 0) return 0.0f;
    const unsigned key = (unsigned)(uintptr_t)m.meshes[0].vboId;
    auto it = cache.find(key);
    if (it != cache.end()) return it->second;

    float low = 0.0f;
    bool any = false;
    for (int i = 0; i < m.meshCount; i++) {
        const Mesh& me = m.meshes[i];
        if (!me.vertices || me.vertexCount <= 0) continue;
        for (int v = 0; v < me.vertexCount; v++) {
            const Vector3 p = Vector3Transform(
                Vector3{ me.vertices[v * 3], me.vertices[v * 3 + 1], me.vertices[v * 3 + 2] },
                m.transform);
            if (!any || p.y < low) { low = p.y; any = true; }
        }
    }
    cache[key] = low;
    return low;
}

void UseLit(Model& m) {
    Shader use = shLit;
    if (use.id <= 0) return;
    for (int i = 0; i < m.materialCount; i++) m.materials[i].shader = use;
}

// Per-model dirt: FS_LIT darkens the bottom ~0.55 m of a model toward grimeBase.
// It lives here rather than in the map because a shared ~3 tiles/m tile would
// repeat any painted stain every 33 cm, and the reference frames are dirty in
// specific places (skirting, feet, the low edge of a door). World-space, so it
// costs one uniform per model draw and no texture memory.
static float grimeBaseY = 1e6f;

// One contrast curve for both lighting paths. Shade() bakes it on the CPU for
// immediate-mode geometry; FS_LIT applies it for GLB models. Two constants that
// were meant to be one would drift, and a room holding both a cube and a wall
// would show two black levels.
static float Gamma() {
    static float g = -1.0f;
    if (g < 0.0f) { const char* e = getenv("OV_GAMMA"); g = e ? (float)atof(e) : 1.45f; }
    return g;
}

void SetGrime(float baseY) {
    grimeBaseY = baseY;
    if (shLit.id > 0 && locGrime >= 0)
        SetShaderValue(shLit, locGrime, &grimeBaseY, SHADER_UNIFORM_FLOAT);
}

void ClearGrime() { SetGrime(1e6f); }

// Push the current lamp/fog/camera state into shLit. Call once per frame before
// drawing any UseLit() model; raylib supplies mvp/matModel/matNormal itself.
// Ambient gain, shared by both lighting paths. The rooms' ambient colours were
// authored while FS_LIT could not compile: at night the visible light came from
// drawn LightPools, by day from raylib's default shader (texture * white tint).
// Neither ever multiplied the authored ambient. With real lighting a daytime
// room authored at 80/255 lands at luma 22 instead of the ~110 the old tint path
// gave, so the same number now means something different. This is that factor:
// daytime rooms return to their old brightness, and any room with a different
// intent overrides it in its own SetLight call (the study's night does).
static const float kAmbGain = 2.8f;

void PushLit() {
    if (shLit.id <= 0) return;
    auto col3 = [](Color c) { return std::array<float, 3>{ c.r / 255.0f, c.g / 255.0f, c.b / 255.0f }; };
    auto p3 = [](Vector3 v) { return std::array<float, 3>{ v.x, v.y, v.z }; };
    auto lc = col3(lampCol), ac = col3(ambCol), fc = col3(fogCol);
    for (float& c : ac) c *= kAmbGain;
    auto lp = p3(lampPos), cp = p3(camPosStore);
    if (locLightPos >= 0) SetShaderValue(shLit, locLightPos, lp.data(), SHADER_UNIFORM_VEC3);
    if (locLightCol >= 0) SetShaderValue(shLit, locLightCol, lc.data(), SHADER_UNIFORM_VEC3);
    if (locLightRange >= 0) SetShaderValue(shLit, locLightRange, &lampRange, SHADER_UNIFORM_FLOAT);
    if (locAmbient >= 0) SetShaderValue(shLit, locAmbient, ac.data(), SHADER_UNIFORM_VEC3);
    if (locFog >= 0) SetShaderValue(shLit, locFog, fc.data(), SHADER_UNIFORM_VEC3);
    if (locFogDen >= 0) SetShaderValue(shLit, locFogDen, &fogDen, SHADER_UNIFORM_FLOAT);
    if (locCamPos >= 0) SetShaderValue(shLit, locCamPos, cp.data(), SHADER_UNIFORM_VEC3);
    if (locGamma >= 0) {
        float g = Gamma();
        SetShaderValue(shLit, locGamma, &g, SHADER_UNIFORM_FLOAT);
    }
    // The normal-mapped variant is what every GLB (room shell, props, cast) is
    // drawn with. Its locations were looked up but never written, so all of those
    // objects were lit by whatever defaults the shader shipped with and ignored
    // the room's lamp, ambient and fog entirely: a night scene and a morning
    // scene rendered identically.
}

// Lamp falloff is baked on the CPU per object instead of in a fragment shader:
// immediate-mode geometry has no normals, and this keeps the whole render path
// simple and cheap enough for a mid-range phone.
Color Shade(Vector3 at, Color base) {
    float d = Vector3Distance(at, lampPos);
    float att = 1.0f - d / (lampRange > 0.001f ? lampRange : 0.001f);
    if (att < 0.0f) att = 0.0f;
    att *= att;
    float ar = ambCol.r / 255.0f * kAmbGain, ag = ambCol.g / 255.0f * kAmbGain,
          ab = ambCol.b / 255.0f * kAmbGain;
    float lr = lampCol.r / 255.0f * att * 1.25f;
    float lg = lampCol.g / 255.0f * att * 1.25f;
    float lb = lampCol.b / 255.0f * att * 1.25f;
    float r = base.r / 255.0f * (ar + lr);
    float g = base.g / 255.0f * (ag + lg);
    float b = base.b / 255.0f * (ab + lb);
    // distance fog toward the room's fog colour
    float dc = Vector3Distance(at, camPosStore);
    float f = 1.0f - expf(-fogDen * dc);
    if (f < 0.0f) f = 0.0f;
    if (f > 1.0f) f = 1.0f;
    r = r * (1.0f - f) + (fogCol.r / 255.0f) * f;
    g = g * (1.0f - f) + (fogCol.g / 255.0f) * f;
    b = b * (1.0f - f) + (fogCol.b / 255.0f) * f;
    // Contrast curve. Linear base*(amb+light) put every wall at 70-110, so the
    // rooms read as flat grey boxes with no black level: captures measured 0.0-
    // 0.1%% of pixels under 20. The PSX reference is near-black walls with a
    // small lit pool, which needs the mid-tones pulled down hard while the lamp
    // core keeps its brightness. OV_GAMMA tunes it for capture A/B.
    static float gam = -1.0f;
    if (gam < 0.0f) gam = Gamma();
    if (gam != 1.0f) { r = powf(r, gam); g = powf(g, gam); b = powf(b, gam); }
    if (r > 1.0f) r = 1.0f;
    if (g > 1.0f) g = 1.0f;
    if (b > 1.0f) b = 1.0f;
    return Color{ (unsigned char)(r * 255.0f), (unsigned char)(g * 255.0f),
                  (unsigned char)(b * 255.0f), 255 };
}

// Per-face brightness steps. The lamp falloff in Shade() only varies with
// position, so without these every face of a box would share one flat tone and
// the low-poly facets would disappear.
static const float FACE_TOP = 1.00f, FACE_FRONT = 0.86f, FACE_BACK = 0.78f;
static const float FACE_SIDE = 0.72f, FACE_SIDE2 = 0.66f, FACE_BOTTOM = 0.52f;

// Emits one textured quad (defined below the box helpers).
static void Face(Vector3 a, Vector3 b, Vector3 c, Vector3 d, Vector3 n, Texture2D tx,
                 Color tint, float uRep, float vRep);

void TexBox(Vector3 c, Vector3 s, TexId id, Color tint, float tilesPerMetre) {
    if (id < 0 || id >= TEX_COUNT || tex[id].id == 0) {
        DrawCubeV(c, s, Shade(c, tint));       // safe fallback
        return;
    }
    float hx = s.x * 0.5f, hy = s.y * 0.5f, hz = s.z * 0.5f;
    float k = tilesPerMetre > 0.001f ? tilesPerMetre : 1.0f;
    Texture2D tx = tex[id];

    Vector3 p000 = { c.x - hx, c.y - hy, c.z - hz };
    Vector3 p100 = { c.x + hx, c.y - hy, c.z - hz };
    Vector3 p110 = { c.x + hx, c.y + hy, c.z - hz };
    Vector3 p010 = { c.x - hx, c.y + hy, c.z - hz };
    Vector3 p001 = { c.x - hx, c.y - hy, c.z + hz };
    Vector3 p101 = { c.x + hx, c.y - hy, c.z + hz };
    Vector3 p111 = { c.x + hx, c.y + hy, c.z + hz };
    Vector3 p011 = { c.x - hx, c.y + hy, c.z + hz };

    Color top    = Tint(Shade(Vector3{ c.x, c.y + hy, c.z }, tint), FACE_TOP);
    Color front  = Tint(Shade(Vector3{ c.x, c.y, c.z + hz }, tint), FACE_FRONT);
    Color back   = Tint(Shade(Vector3{ c.x, c.y, c.z - hz }, tint), FACE_BACK);
    Color right  = Tint(Shade(Vector3{ c.x + hx, c.y, c.z }, tint), FACE_SIDE);
    Color left   = Tint(Shade(Vector3{ c.x - hx, c.y, c.z }, tint), FACE_SIDE2);
    Color bottom = Tint(Shade(Vector3{ c.x, c.y - hy, c.z }, tint), FACE_BOTTOM);

    Face(p001, p101, p111, p011, Vector3{ 0, 0, 1 }, tx, front, s.x * k, s.y * k);
    Face(p100, p000, p010, p110, Vector3{ 0, 0, -1 }, tx, back, s.x * k, s.y * k);
    Face(p101, p100, p110, p111, Vector3{ 1, 0, 0 }, tx, right, s.z * k, s.y * k);
    Face(p000, p001, p011, p010, Vector3{ -1, 0, 0 }, tx, left, s.z * k, s.y * k);
    // Top face on the TOP plane. The old quad (p001,p101,p100,p000) sat on the
    // bottom plane, so every box had no lid and two z-fighting bottom quads.
    Face(p011, p111, p110, p010, Vector3{ 0, 1, 0 }, tx, top, s.x * k, s.z * k);
    Face(p000, p100, p101, p001, Vector3{ 0, -1, 0 }, tx, bottom, s.x * k, s.z * k);
}

void TexQuad(Vector3 a, Vector3 b, Vector3 c, Vector3 d, TexId t, Color tint,
             float uRep, float vRep) {
    if (t < 0 || t >= TEX_COUNT || tex[t].id == 0) {
        DrawTriangle3D(a, b, c, Shade(a, tint));
        DrawTriangle3D(a, c, d, Shade(a, tint));
        return;
    }
    Vector3 n = Vector3Normalize(Vector3CrossProduct(Vector3Subtract(b, a),
                                                     Vector3Subtract(c, a)));
    Face(a, b, c, d, n, tex[t], Shade(Vector3{ (a.x + c.x) * 0.5f, (a.y + c.y) * 0.5f,
                                              (a.z + c.z) * 0.5f }, tint), uRep, vRep);
}

// One textured face. Vertices are emitted counter-clockwise as seen from
// outside so the face is correct whether or not culling is enabled.
static void Face(Vector3 a, Vector3 b, Vector3 c, Vector3 d, Vector3 n, Texture2D tx,
                 Color tint, float uRep, float vRep) {
    rlSetTexture(tx.id);
    rlBegin(RL_QUADS);
    rlColor4ub(tint.r, tint.g, tint.b, 255);
    rlNormal3f(n.x, n.y, n.z);
    rlTexCoord2f(0.0f, 0.0f);      rlVertex3f(a.x, a.y, a.z);
    rlTexCoord2f(uRep, 0.0f);      rlVertex3f(b.x, b.y, b.z);
    rlTexCoord2f(uRep, vRep);      rlVertex3f(c.x, c.y, c.z);
    rlTexCoord2f(0.0f, vRep);      rlVertex3f(d.x, d.y, d.z);
    rlEnd();
    rlSetTexture(rlGetTextureIdDefault());
}

// Unlit hot core of a lamp: full colour regardless of the room falloff.
void EmissiveSphere(Vector3 c, float r, Color col) {
    DrawSphereEx(c, r, 8, 6, col);
}

void EmissiveBox(Vector3 c, Vector3 s, Color col) {
    DrawCubeV(c, s, col);
}

// Additive billboard halo. This is what actually sells a light source: the
// emissive bulb gives the hot core, the glow gives the bloom around it. Drawn
// additively so overlapping halos build up instead of occluding each other.
void Glow(Vector3 at, float size, Color col) {
    if (glowTex.id == 0) return;
    float d = Vector3Distance(camStore.position, at);
    // Fade the halo with distance so far lamps do not punch through fog as
    // hard-edged discs. Near lamps keep their full bloom.
    float near = 1.0f - std::clamp(d / 34.0f, 0.0f, 1.0f);
    float a = (col.a / 255.0f) * (0.35f + 0.65f * near);
    if (a <= 0.004f) return;
    Color c = Fade(col, a);
    rlSetBlendMode(RL_BLEND_ADDITIVE);
    DrawBillboardRec(camStore, glowTex, Rectangle{ 0, 0, (float)glowTex.width,
                                                 (float)glowTex.height },
                     at, Vector2{ size, size }, c);
    rlSetBlendMode(RL_BLEND_ALPHA);
}

// A pool of light on the floor beneath a lamp. Same sprite, squashed flat and
// laid on the ground plane, so the lamp lights the pavement instead of only
// floating in the air above it.
void LightPool(Vector3 at, float radius, Color col) {
    if (glowTex.id == 0) return;
    rlSetBlendMode(RL_BLEND_ADDITIVE);
    rlPushMatrix();
    rlTranslatef(at.x, at.y, at.z);
    rlRotatef(90.0f, 1.0f, 0.0f, 0.0f);   // lay the quad flat
    rlColor4ub(col.r, col.g, col.b, col.a);
    rlSetTexture(glowTex.id);
    rlBegin(RL_QUADS);
    rlTexCoord2f(0, 0); rlVertex3f(-radius, -radius, 0);
    rlTexCoord2f(1, 0); rlVertex3f(radius, -radius, 0);
    rlTexCoord2f(1, 1); rlVertex3f(radius, radius, 0);
    rlTexCoord2f(0, 1); rlVertex3f(-radius, radius, 0);
    rlEnd();
    rlSetTexture(rlGetTextureIdDefault());
    rlPopMatrix();
    rlSetBlendMode(RL_BLEND_ALPHA);
}

void BeginScene(Camera3D cam) {
    EnsureTarget();
    if (rt.id == 0) return;
    BeginTextureMode(rt);
    ClearBackground(BLACK);
    BeginMode3D(cam);
    // Snap pass: quantises projected vertices to PSX pixel grid. Only the world
    // is snapped; text and UI are drawn outside this block and stay crisp.
    if (shSnap.id > 0) BeginShaderMode(shSnap);
    camPosStore = cam.position;
}

void EndScene() {
    if (rt.id == 0) return;
    if (shSnap.id > 0) EndShaderMode();
    EndMode3D();
    EndTextureMode();
}

void PostUniforms(float vignette, float bw, float desat, float grain, float tilt, float exposure) {
    if (shPost.id == 0) return;
    SetShaderValue(shPost, locVig, &vignette, SHADER_UNIFORM_FLOAT);
    SetShaderValue(shPost, locBw, &bw, SHADER_UNIFORM_FLOAT);
    SetShaderValue(shPost, locDesat, &desat, SHADER_UNIFORM_FLOAT);
    SetShaderValue(shPost, locGrain, &grain, SHADER_UNIFORM_FLOAT);
    SetShaderValue(shPost, locTilt, &tilt, SHADER_UNIFORM_FLOAT);
    SetShaderValue(shPost, locExp, &exposure, SHADER_UNIFORM_FLOAT);
    float t = (float)GetTime();
    SetShaderValue(shPost, locTime, &t, SHADER_UNIFORM_FLOAT);
}

void BeginPost() {
    BeginDrawing();
    ClearBackground(BLACK);
    if (rt.id == 0) return;
    static int noPost = -1;
    if (noPost < 0) noPost = getenv("OV_NOPOST") ? 1 : 0;
    // The dither is measured in source-framebuffer pixels, so the shader needs
    // the internal resolution, not the window size.
    if (shPost.id > 0 && locRes >= 0) {
        float res[2] = { (float)rtW, (float)rtH };
        SetShaderValue(shPost, locRes, res, SHADER_UNIFORM_VEC2);
    }
    if (shPost.id > 0 && !noPost) BeginShaderMode(shPost);
    Rectangle src = {0, 0, (float)rt.texture.width, (float)-rt.texture.height};
    Rectangle dst = {0, 0, (float)GetScreenWidth(), (float)GetScreenHeight()};
    DrawTexturePro(rt.texture, src, dst, Vector2{0, 0}, 0.0f, WHITE);
    if (shPost.id > 0 && !noPost) EndShaderMode();
}

void EndPost() {
    EndDrawing();
}

void TextC(const char* txt, Vector2 pos, float size, Color c, Font f) {
    if (!txt || !txt[0]) return;
    DrawTextEx(f, txt, pos, size, size * 0.02f, c);
}

float TextW(const char* txt, float size, Font f) {
    if (!txt || !txt[0]) return 0;
    return MeasureTextEx(f, txt, size, size * 0.02f).x;
}

void Wrap(const std::string& txt, float size, Font f, float maxW, std::vector<std::string>& out) {
    out.clear();
    std::string line, word;
    auto flush = [&](bool force) {
        if (!line.empty()) { out.push_back(line); line.clear(); }
        (void)force;
    };
    size_t i = 0;
    while (i <= txt.size()) {
        char ch = (i < txt.size()) ? txt[i] : ' ';
        if (ch == ' ' || ch == '\n' || i == txt.size()) {
            if (!word.empty()) {
                std::string test = line.empty() ? word : line + " " + word;
                if (TextW(test.c_str(), size, f) > maxW && !line.empty()) {
                    out.push_back(line);
                    line = word;
                } else {
                    line = test;
                }
                word.clear();
            }
            if (ch == '\n') flush(true);
            if (i == txt.size()) break;
        } else {
            word += ch;
        }
        i++;
    }
    if (!line.empty()) out.push_back(line);
}

void Doodle(int id, float alpha, float scale, Vector2 at) {
    if (alpha <= 0.001f) return;
    float t = (float)GetTime();
    Color chalk = Fade(Color{226, 226, 214, 255}, alpha);
    Color blue = Fade(Color{96, 150, 205, 255}, alpha);
    Color yellow = Fade(Color{232, 196, 84, 255}, alpha);
    Color red = Fade(Color{198, 92, 84, 255}, alpha);
    Color green = Fade(Color{104, 160, 108, 255}, alpha);

    auto P = [&](float x, float y) { return Vector2{at.x + x * scale, at.y + y * scale}; };
    auto L = [&](float x1, float y1, float x2, float y2, Color c, float th, int sd) {
        CrayonLine(P(x1, y1), P(x2, y2), c, th * scale, sd, t);
    };

    switch (id % 6) {
    case 0: { // smiling stick-figure boy
        L(-30, -70, 30, -70, blue, 4, 1);
        L(0, -70, 0, -20, blue, 4, 2);
        L(0, -20, -22, 30, blue, 4, 3);
        L(0, -20, 22, 30, blue, 4, 4);
        L(0, -55, -30, -30, blue, 4, 5);
        L(0, -55, 30, -30, blue, 4, 6);
        // head
        for (int i = 0; i < 18; i++) {
            float a1 = i * 0.35f, a2 = (i + 1) * 0.35f;
            L(cosf(a1) * 22, -95 + sinf(a1) * 22, cosf(a2) * 22, -95 + sinf(a2) * 22, blue, 3, 10 + i);
        }
        L(-10, -100, -7, -100, chalk, 3, 30);
        L(7, -100, 10, -100, chalk, 3, 31);
        for (int i = 0; i < 5; i++) {
            float a1 = 0.5f + i * 0.22f, a2 = 0.5f + (i + 1) * 0.22f;
            L(cosf(a1) * 12, -90 + sinf(a1) * 10, cosf(a2) * 12, -90 + sinf(a2) * 10, red, 3, 40 + i);
        }
        break;
    }
    case 1: { // house with sun
        L(-45, 10, 45, 10, green, 4, 50);
        L(-35, 10, -35, -35, red, 4, 51);
        L(35, 10, 35, -35, red, 4, 52);
        L(-35, -35, 35, -35, red, 4, 53);
        L(-42, -35, 0, -68, red, 4, 54);
        L(42, -35, 0, -68, red, 4, 55);
        L(-8, 10, -8, -12, blue, 3, 56);
        L(8, 10, 8, -12, blue, 3, 57);
        L(-8, -12, 8, -12, blue, 3, 58);
        L(18, -20, 30, -20, yellow, 3, 59);
        L(18, -14, 30, -14, yellow, 3, 60);
        for (int i = 0; i < 12; i++) {
            float a1 = i * 0.523f, a2 = (i + 1) * 0.523f;
            L(58 + cosf(a1) * 12, -62 + sinf(a1) * 12, 58 + cosf(a2) * 12, -62 + sinf(a2) * 12, yellow, 3, 70 + i);
        }
        for (int i = 0; i < 8; i++) {
            float a = i * 0.785f;
            L(58 + cosf(a) * 17, -62 + sinf(a) * 17, 58 + cosf(a) * 27, -62 + sinf(a) * 27, yellow, 3, 80 + i);
        }
        break;
    }
    case 2: { // "10th grade!!"
        DrawTextEx(fHand, "10th", P(-70, -30), 46 * scale, 1.0f, red);
        DrawTextEx(fHand, "grade!!", P(-70, 14), 46 * scale, 1.0f, blue);
        L(-72, 8, 46, 8, yellow, 3, 90);
        break;
    }
    case 3: { // family holding hands
        for (int k = 0; k < 3; k++) {
            float x = -60 + k * 60;
            float h = (k == 1) ? 0 : 12;
            L(x, -20 + h, x, 25, blue, 3, 100 + k * 10);
            for (int i = 0; i < 14; i++) {
                float a1 = i * 0.45f, a2 = (i + 1) * 0.45f;
                L(x + cosf(a1) * 11, -32 + h + sinf(a1) * 11, x + cosf(a2) * 11, -32 + h + sinf(a2) * 11, blue, 3, 110 + k * 20 + i);
            }
            L(x, -8 + h, x - 16, 8 + h, blue, 3, 150 + k);
            L(x, -8 + h, x + 16, 8 + h, blue, 3, 160 + k);
            if (k < 2) L(x + 8, -6 + h, x + 52, -6 + h, red, 3, 170 + k);
        }
        break;
    }
    case 4: { // trophy / star
        for (int i = 0; i < 10; i++) {
            float a1 = -1.5708f + i * 0.6283f, a2 = -1.5708f + (i + 1) * 0.6283f;
            float r1 = (i % 2 == 0) ? 40.0f : 17.0f;
            float r2 = (i % 2 == 0) ? 17.0f : 40.0f;
            L(cosf(a1) * r1, sinf(a1) * r1, cosf(a2) * r2, sinf(a2) * r2, yellow, 4, 180 + i);
        }
        break;
    }
    default: { // scribble
        for (int i = 0; i < 26; i++) {
            float a1 = i * 0.5f, a2 = (i + 1) * 0.5f;
            float r1 = 30 + sinf(i * 1.7f) * 14;
            float r2 = 30 + sinf((i + 1) * 1.7f) * 14;
            L(cosf(a1) * r1, sinf(a1) * r1, cosf(a2) * r2, sinf(a2) * r2, chalk, 3, 200 + i);
        }
        break;
    }
    }
}

void Grain(float amount) {
    if (amount <= 0) return;
    int n = (int)(amount * 900);
    for (int i = 0; i < n; i++) {
        int x = (int)(hash1(i * 7 + (int)(GetTime() * 60)) * GetScreenWidth());
        int y = (int)(hash1(i * 13 + 5) * GetScreenHeight());
        DrawPixel(x, y, Fade(WHITE, 0.05f));
    }
}

// Textured sphere. raylib's DrawSphereEx has no UVs, so anything spherical used
// to render as flat colour. Emits triangles through rlgl with texture
// coordinates and per-vertex lamp shading, matching what TexBox does for boxes.
void TexSphere(Vector3 centre, float radius, TexId t, Color tint, int slices, int rings) {
    if (t < 0 || t >= TEX_COUNT || tex[t].id == 0 || radius <= 0.0f) {
        DrawSphereEx(centre, radius, slices, rings, tint);
        return;
    }
    if (slices < 3) slices = 3;
    if (rings < 2) rings = 2;
    Texture2D tx = tex[t];
    rlSetTexture(tx.id);
    rlBegin(RL_TRIANGLES);
    for (int i = 0; i < rings; i++) {
        float v0 = (float)i / rings, v1 = (float)(i + 1) / rings;
        float p0 = PI * (v0 - 0.5f), p1 = PI * (v1 - 0.5f);
        for (int j = 0; j < slices; j++) {
            float u0 = (float)j / slices, u1 = (float)(j + 1) / slices;
            float a0 = 2.0f * PI * u0, a1 = 2.0f * PI * u1;
            Vector3 q[4];
            q[0] = { centre.x + radius * cosf(p0) * cosf(a0),
                     centre.y + radius * sinf(p0),
                     centre.z + radius * cosf(p0) * sinf(a0) };
            q[1] = { centre.x + radius * cosf(p1) * cosf(a0),
                     centre.y + radius * sinf(p1),
                     centre.z + radius * cosf(p1) * sinf(a0) };
            q[2] = { centre.x + radius * cosf(p1) * cosf(a1),
                     centre.y + radius * sinf(p1),
                     centre.z + radius * cosf(p1) * sinf(a1) };
            q[3] = { centre.x + radius * cosf(p0) * cosf(a1),
                     centre.y + radius * sinf(p0),
                     centre.z + radius * cosf(p0) * sinf(a1) };
            Vector2 uv[4] = { { u0 * 2.0f, v0 }, { u0 * 2.0f, v1 },
                              { u1 * 2.0f, v1 }, { u1 * 2.0f, v0 } };
            const int idx[6] = { 0, 1, 2, 0, 2, 3 };
            for (int k = 0; k < 6; k++) {
                int m = idx[k];
                Vector3 n = { (q[m].x - centre.x) / radius,
                              (q[m].y - centre.y) / radius,
                              (q[m].z - centre.z) / radius };
                Color c = Shade(q[m], tint);
                rlNormal3f(n.x, n.y, n.z);
                rlTexCoord2f(uv[m].x, uv[m].y);
                rlColor4ub(c.r, c.g, c.b, c.a);
                rlVertex3f(q[m].x, q[m].y, q[m].z);
            }
        }
    }
    rlEnd();
    rlSetTexture(rlGetTextureIdDefault());
}

} // namespace Gfx
