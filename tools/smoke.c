#include "raylib.h"
#include <stdio.h>
int main(void){
  SetTraceLogLevel(LOG_WARNING);
  InitWindow(320,240,"t");
  const char* vs = "#version 330\n"
    "in vec3 vertexPosition; in vec3 vertexNormal; uniform mat4 mvp; uniform mat4 matModel;\n"
    "out vec3 n; out vec3 w;\n"
    "void main(){ vec4 wp = matModel*vec4(vertexPosition,1.0); w=wp.xyz; n=mat3(matModel)*vertexNormal; gl_Position = mvp*vec4(vertexPosition,1.0);}";
  const char* fs = "#version 330\n"
    "in vec3 n; in vec3 w; out vec4 f; uniform vec3 lightPos;\n"
    "void main(){ vec3 L=normalize(lightPos-w); float d=max(dot(normalize(n),L),0.0); f=vec4(vec3(d),1.0);}";
  Shader s = LoadShaderFromMemory(vs, fs);
  printf("shader ok=%d\n", s.id>0);
  RenderTexture2D rt = LoadRenderTexture(320,240);
  printf("rt ok=%d\n", rt.id>0);
  BeginTextureMode(rt);
  ClearBackground(BLACK);
  Camera3D cam = {0};
  cam.position = (Vector3){0,2,5}; cam.target = (Vector3){0,0,0}; cam.up = (Vector3){0,1,0};
  cam.fovy = 45; cam.projection = CAMERA_PERSPECTIVE;
  BeginMode3D(cam);
  DrawCube((Vector3){0,0,0},1,1,1,WHITE);
  EndMode3D();
  EndTextureMode();
  BeginDrawing(); ClearBackground(BLACK); EndDrawing();
  CloseWindow(); return 0;
}
