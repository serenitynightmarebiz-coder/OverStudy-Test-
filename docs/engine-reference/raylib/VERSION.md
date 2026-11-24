# raylib Engine Reference (version-pinned)

- **Version**: raylib 5.0 (Alpine `raylib-dev` on desktop; the Android CMake fetches 5.0 from
  source so the APK can never use an untested build).
- **Language**: C++17, no engine layer between the code and raylib.
- **Pinned facts that have already caused bugs here**
  - `LoadModelAnimationsGLTF` only reads animation channels whose interpolation is `LINEAR`.
    Blender exports constant channels as `STEP`, so rigged GLBs must be exported with
    `export_force_sampling=True, export_optimize_animation_size=False, export_frame_step=1`.
  - `model.bindPose[]` and `anim.framePoses[]` are built in **skin.joints order**, so a raw
    glTF `JOINTS_0` slot index is what raylib expects. Never remap it to node indices.
  - A channel with a single keyframe divides by `keyCount - 1`; every clip needs at least two.
  - `LoadModel`/`LoadModelAnimations` segfault with no window; any model-inspection tool must
    call `InitWindow` first.
  - This build has no JPEG support: `LoadImage` fails on `.jpg`.
  - `UpdateModelAnimation` is CPU skinning and re-uploads every primitive.
  - Immediate-mode `DrawCubeV` carries no texture coordinates; textured boxes go through rlgl
    quads (`Gfx::TexBox`/`TexQuad`).
  - `DrawModelEx` takes degrees for rotation; radian literals mis-rotate props by a few degrees.
  - `CloseWindow()` segfaults in this Alpine build (GLFW regex free against musl libc);
    `RunGame()` exits with `_Exit(0)` after every subsystem shutdown.
- **Verification commands**: `./build/overstudy --validate`, `python3 tools/roomcheck.py`,
  headless captures `xvfb-run -a -s '-screen 0 1280x720x24' ./build/overstudy --shot <scene> <frames>`.
