// sheet.c - render every .glb in a directory into ONE contact sheet PNG.
//
// tools/glbsheet.c renders all models with everything resident at once and OOMs
// in this sandbox past ~64 models. This loads exactly one model, draws it into a
// cell, unloads it, and moves on, so peak memory is a single prop regardless of
// how many files there are. That is what makes a full-set sheet possible.
//
// Build: gcc Overstudy/tools/sheet.c -o /tmp/sheet -lraylib -lGL -lm -lpthread -ldl
// Run:   /tmp/sheet <glbdir> <out.png> [cell_px] [cols]
#include "raylib.h"
#include "raymath.h"
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <dirent.h>

static const char *VS =
    "#version 330\n"
    "in vec3 vertexPosition;\n"
    "in vec3 vertexNormal;\n"
    "in vec2 vertexTexCoord;\n"
    "uniform mat4 mvp;\n"
    "uniform mat4 matModel;\n"
    "uniform mat4 matNormal;\n"
    "out vec3 fragNormal;\n"
    "out vec2 fragTexCoord;\n"
    "void main() {\n"
    "  fragNormal = normalize(vec3(matNormal * vec4(vertexNormal, 0.0)));\n"
    "  fragTexCoord = vertexTexCoord;\n"
    "  gl_Position = mvp * vec4(vertexPosition, 1.0);\n"
    "}\n";

static const char *FS =
    "#version 330\n"
    "in vec3 fragNormal;\n"
    "in vec2 fragTexCoord;\n"
    // The colour of every generated prop lives in its map, not in colDiffuse
    // (baseColorFactor is white), so a sheet that ignores texture0 draws the
    // whole set in grey and cannot be reviewed.
    "uniform sampler2D texture0;\n"
    "uniform vec4 colDiffuse;\n"
    "uniform vec3 lightDir;\n"
    "uniform float ambient;\n"
    "out vec4 finalColor;\n"
    "void main() {\n"
    "  vec3 N = normalize(fragNormal);\n"
    "  float d = max(dot(N, normalize(-lightDir)), 0.0);\n"
    "  float rim = max(dot(N, normalize(vec3(0.4, 0.3, 1.0))), 0.0) * 0.18;\n"
    "  vec4 texel = texture(texture0, fragTexCoord);\n"
    "  finalColor = vec4(colDiffuse.rgb * texel.rgb * (ambient + 0.78 * d + rim), 1.0);\n"
    "}\n";

typedef struct { char names[512][96]; int n; } List;

static int cmpHits(const void *a, const void *b) { return strcmp((const char *)a, (const char *)b); }

int main(int argc, char **argv) {
    if (argc < 3) { printf("usage: %s <glbdir> <out.png> [cell] [cols]\n", argv[0]); return 1; }
    const char *dir = argv[1], *out = argv[2];
    int cell = (argc > 3) ? atoi(argv[3]) : 210;
    int cols = (argc > 4) ? atoi(argv[4]) : 12;

    static List list;
    DIR *d = opendir(dir);
    if (!d) { printf("cannot open %s\n", dir); return 1; }
    struct dirent *e;
    while ((e = readdir(d)) && list.n < 512) {
        size_t n = strlen(e->d_name);
        if (n > 4 && TextIsEqual(TextSubtext(e->d_name, (int)n - 4, 4), ".glb"))
            snprintf(list.names[list.n++], 96, "%s", e->d_name);
    }
    closedir(d);
    qsort(list.names, list.n, sizeof(list.names[0]), cmpHits);
    int rows = (list.n + cols - 1) / cols;
    printf("%d models -> %dx%d grid, cell %d\n", list.n, cols, rows, cell);

    int W = cell * cols, H = cell * rows;
    SetTraceLogLevel(LOG_WARNING);
    InitWindow(64, 64, "sheet");
    Shader sh = LoadShaderFromMemory(VS, FS);
    float light[3] = { -0.45f, -0.75f, -0.34f };
    SetShaderValue(sh, GetShaderLocation(sh, "lightDir"), light, SHADER_UNIFORM_VEC3);
    float ambient = 0.42f;
    SetShaderValue(sh, GetShaderLocation(sh, "ambient"), &ambient, SHADER_UNIFORM_FLOAT);

    RenderTexture2D rt = LoadRenderTexture(W, H);
    BeginTextureMode(rt);
    ClearBackground((Color){ 232, 228, 218, 255 });
    EndTextureMode();

    for (int i = 0; i < list.n; i++) {
        char path[512];
        snprintf(path, sizeof(path), "%s/%s", dir, list.names[i]);
        Model m = LoadModel(path);
        if (m.meshCount <= 0) { printf("  ! %s failed\n", list.names[i]); continue; }
        for (int mi = 0; mi < m.materialCount; mi++) m.materials[mi].shader = sh;
        BoundingBox bb = GetModelBoundingBox(m);
        Vector3 c = { (bb.min.x + bb.max.x) * 0.5f, (bb.min.y + bb.max.y) * 0.5f,
                      (bb.min.z + bb.max.z) * 0.5f };
        float r = Vector3Distance(bb.min, bb.max) * 0.5f;
        if (r <= 0.0f) r = 1.0f;
        float dist = r * 3.0f;
        // Per-model framing (the default) is right for props. A CAST needs the
        // opposite: one fixed distance for everyone, so a 1.18 m child is
        // visibly shorter than a 1.80 m adult instead of being magnified to the
        // same size. SHEET_CY/SHEET_DIST set that, SHEET_HEAD crops to the head
        // (faces are 2 px at full-body scale and cannot be judged there).
        const char* sdist = getenv("SHEET_DIST");
        const char* scy   = getenv("SHEET_CY");
        const char* sfront = getenv("SHEET_FRONT");
        if (sdist) dist = (float)atof(sdist);
        if (scy) { c.x = 0; c.z = 0; c.y = (float)atof(scy); }
        // SHEET_HEAD crops to the head at a fixed radius measured from each
        // model's own top, so a child's face is framed like an adult's.
        // 0.42 framed eye-line to nose: on a 0.24 m head the chin sits at
        // max.y - 0.24, outside that view's 0.128 m half-height, so every face
        // sheet was missing the mouth. SHEET_HEAD_D widens it.
        if (getenv("SHEET_HEAD")) {
            c.x = 0; c.z = 0; c.y = bb.max.y - 0.105f;
            const char* hd = getenv("SHEET_HEAD_D");
            dist = hd ? (float)atof(hd) : 0.42f;
        }
        Camera3D cam = { 0 };
        cam.position = (Vector3){ c.x + dist * 0.62f, c.y + dist * 0.52f, c.z + dist * 0.70f };
        if (sfront)   // front-on, eye level: for faces and silhouette symmetry
            cam.position = (Vector3){ c.x, c.y + dist * 0.04f, c.z + dist };
        cam.target = c;
        cam.up = (Vector3){ 0, 1, 0 };
        cam.fovy = 34.0f;
        cam.projection = CAMERA_PERSPECTIVE;

        static RenderTexture2D cellrt = { 0 };
        if (cellrt.id == 0) cellrt = LoadRenderTexture(cell, cell);
        BeginTextureMode(cellrt);
        ClearBackground((Color){ 240, 237, 228, 255 });
        BeginMode3D(cam);
        // Model.meshMaterial maps a mesh to its material slot; Mesh itself has
        // no materialIndex in this raylib build.
        for (int mi = 0; mi < m.meshCount; mi++)
            DrawMesh(m.meshes[mi], m.materials[m.meshMaterial[mi]], MatrixIdentity());
        EndMode3D();
        DrawLine(6, cell - 22, cell - 6, cell - 22, (Color){ 206, 201, 190, 255 });
        EndTextureMode();

        int cx = (i % cols) * cell, cy = (i / cols) * cell;
        BeginTextureMode(rt);
        Rectangle src = { 0, 0, (float)cell, -(float)cell };   // flip: RT is bottom-up
        DrawTextureRec(cellrt.texture, src, (Vector2){ (float)cx, (float)cy }, WHITE);
        Font f = GetFontDefault();
        char label[80];
        snprintf(label, sizeof(label), "%s", list.names[i]);
        DrawTextEx(f, label, (Vector2){ (float)cx + 5, (float)cy + cell - 18 }, 11, 0,
                   (Color){ 68, 64, 56, 255 });
        EndTextureMode();
        UnloadModel(m);
    }

    Image img = LoadImageFromTexture(rt.texture);
    ImageFlipVertical(&img);
    ExportImage(img, out);
    UnloadImage(img);
    UnloadRenderTexture(rt);
    printf("wrote %s (%dx%d)\n", out, W, H);
    _Exit(0);   // CloseWindow segfaults under Xvfb/llvmpipe
}
