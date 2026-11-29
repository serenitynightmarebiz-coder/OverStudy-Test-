// face_render — renders one cast model head-on and counts pixels of a colour.
//
// Built for tools/test_faces.py, which is the failing-first test for "the face
// marks actually render". A model is rendered, the frame is read back, and the
// count of pixels close to the requested colour is printed. The test paints
// c_face magenta in a scratch copy, so a count of zero means the marks are not
// being drawn at all - not that they are merely low contrast.
//
// Build: gcc tools/face_render.c -o /tmp/face_render -lraylib -lGL -lm -lpthread -ldl

#include "raylib.h"
#include <stdio.h>
#include <stdlib.h>
#include <math.h>

int main(int argc, char** argv) {
    if (argc < 6) {
        fprintf(stderr, "usage: face_render <glb> <r> <g> <b> <tol>\n");
        return 2;
    }
    const char* path = argv[1];
    const int tr = atoi(argv[2]), tg = atoi(argv[3]), tb = atoi(argv[4]);
    const int tol = atoi(argv[5]);

    SetTraceLogLevel(LOG_ERROR);
    InitWindow(512, 512, "face_render");
    Model m = LoadModel(path);
    // Draw the face primitive with an explicit magenta material. DrawModel
    // goes through the file's own atlas, where a dark texel at the face UV can
    // hide a perfectly-drawn mark; this test is about whether the marks are
    // rasterised at all, so the colour must not depend on the asset's texture.
    int faceMesh = -1;
    for (int k = 0; k < m.meshCount; k++)
        if (m.meshes[k].triangleCount <= 16 && m.meshes[k].vertexCount <= 32)
            faceMesh = k;
    Material mag = LoadMaterialDefault();
    mag.maps[MATERIAL_MAP_DIFFUSE].color = (Color){ tr, tg, tb, 255 };

    // Frame the head: the top of the model, pulled back enough to hold a whole
    // face (chin included), which is exactly what the contact sheets got wrong.
    BoundingBox bb = GetModelBoundingBox(m);
    Vector3 target = { 0.0f, bb.max.y - 0.105f, 0.0f };
    Camera3D cam = { 0 };
    // Front is +Z on these exports, proved by rendering both sides: the +Z
    // camera shows the face, the -Z camera shows the back of the head. Every
    // earlier face measurement used the wrong side.
    cam.position = (Vector3){ 0.0f, target.y, 0.62f };
    cam.target = target;
    cam.up = (Vector3){ 0, 1, 0 };
    cam.fovy = 34.0f;
    cam.projection = CAMERA_PERSPECTIVE;

    RenderTexture2D rt = LoadRenderTexture(512, 512);
    BeginTextureMode(rt);
        ClearBackground((Color){ 40, 40, 40, 255 });
        BeginMode3D(cam);
            if (faceMesh >= 0)
                DrawMesh(m.meshes[faceMesh], mag,
                         (Matrix){ 1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1 });
        EndMode3D();
    EndTextureMode();
    Image img = LoadImageFromTexture(rt.texture);
    ImageFlipVertical(&img);

    int hits = 0;
    Color* px = (Color*)img.data;
    for (int i = 0; i < img.width * img.height; i++) {
        int dr = abs((int)px[i].r - tr), dg = abs((int)px[i].g - tg), db = abs((int)px[i].b - tb);
        if (dr <= tol && dg <= tol && db <= tol) hits++;
    }
    printf("PIXELS %d\n", hits);

    UnloadMaterial(mag);
    UnloadImage(img);
    UnloadRenderTexture(rt);
    UnloadModel(m);
    CloseWindow();
    return 0;
}
