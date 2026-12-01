#include "game.h"

// Edge-triggered touch tap. GetTouchPointCount() stays > 0 for every frame the
// finger is down, so level-triggered checks fired the instant a screen opened.
bool TapPressed() {
    static bool wasDown = false;
    bool down = GetTouchPointCount() > 0;
    bool pressed = down && !wasDown;
    wasDown = down;
    return pressed;
}

float UiScale();

// ---------------------------------------------------------------- narration
void DrawNarration() {
    if (G.sayText.empty()) return;
    float sc = UiScale();
    float W = (float)GetScreenWidth(), H = (float)GetScreenHeight();
    float maxW = std::min(W * 0.78f, 900.0f * sc);
    float size = 30.0f * sc;

    std::vector<std::string> lines;
    Gfx::Wrap(G.sayText, size, Gfx::fNarr, maxW, lines);
    if (lines.empty()) return;

    float lineH = size * 1.45f;
    float boxH = lines.size() * lineH + 56 * sc;
    float boxY = H - boxH - 42 * sc;
    float boxX = (W - maxW) * 0.5f - 26 * sc;

    // a soft dark plate so the words stay readable over any room (0.72: at the
    // 640x360 capture scale the 0.62 plate washed into dark rooms and an
    // isolated reader could not confidently read the line)
    DrawRectangleRounded(Rectangle{ boxX, boxY, maxW + 52 * sc, boxH }, 0.10f, 8,
                         Fade(Color{8, 8, 10, 255}, 0.72f * G.sayAlpha));

    float y = boxY + 26 * sc;
    for (size_t i = 0; i < lines.size(); i++) {
        float w = Gfx::TextW(lines[i].c_str(), size, Gfx::fNarr);
        Gfx::TextC(lines[i].c_str(), Vector2{ (W - w) * 0.5f, y }, size,
                   Fade(Color{236, 230, 216, 255}, G.sayAlpha), Gfx::fNarr);
        y += lineH;
    }

    if (!G.sayWho.empty()) {
        float w = Gfx::TextW(G.sayWho.c_str(), 20 * sc, Gfx::fUI);
        Gfx::TextC(G.sayWho.c_str(), Vector2{ (W - w) * 0.5f, boxY - 26 * sc }, 20 * sc,
                   Fade(Color{190, 170, 140, 255}, G.sayAlpha * 0.9f), Gfx::fUI);
    }

    // tap indicator
    float pulse = 0.35f + 0.35f * sinf((float)GetTime() * 3.0f);
    float w = Gfx::TextW("tap to continue", 18 * sc, Gfx::fUI);
    Gfx::TextC("tap to continue", Vector2{ (W - w) * 0.5f, boxY + boxH + 6 * sc }, 18 * sc,
               Fade(Color{200, 192, 176, 255}, pulse * G.sayAlpha), Gfx::fUI);
}

// ---------------------------------------------------------------- choice
// A choice is a trade, not a branch: A and B move focus and friends in
// opposite directions, so "go play" costs study and pays attention. The deltas
// ride in the Step's existing float fields (f0/f1 for A, i0/target.x for B) so
// Step keeps its size and old saves stay valid.
static void ApplyChoiceCost(const Step& st, int pick) {
    int dFocus   = pick == 0 ? (int)st.f0 : st.i0;
    int dFriends = pick == 0 ? (int)st.f1 : (int)st.target.x;
    G.focus   = std::max(0, std::min(100, G.focus + dFocus));
    G.friends = std::max(0, std::min(100, G.friends + dFriends));
}

void UpdateChoice(float dt) {
    if (!G.choiceActive) return;
    float sc = UiScale();
    float W = (float)GetScreenWidth(), H = (float)GetScreenHeight();
    float bw = std::min(W * 0.80f, 780 * sc);
    float bh = 92 * sc;
    float bx = (W - bw) * 0.5f;
    float byA = H * 0.56f;
    float byB = byA + bh + 22 * sc;

    Vector2 mp = GetMousePosition();
    // Edge-triggered, like TapThisFrame in main.cpp: GetTouchPointCount() stays
    // > 0 for every frame the finger is down, so a held touch picked a choice
    // the instant the step appeared (and again on the other option).
    bool tap = IsMouseButtonPressed(MOUSE_LEFT_BUTTON) || TapPressed();
    Vector2 tp = GetTouchPointCount() > 0 ? GetTouchPosition(0) : mp;

    bool hitA = CheckCollisionPointRec(tp, Rectangle{ bx, byA, bw, bh });
    bool hitB = CheckCollisionPointRec(tp, Rectangle{ bx, byB, bw, bh });

    if (IsKeyPressed(KEY_A)) hitA = true, tap = true;
    if (IsKeyPressed(KEY_B)) hitB = true, tap = true;
    // autoplay picks the configured branch instead of hanging on the choice
    if (g_auto && !G.choiceOverride) {
        if (g_autoPick == 0) hitA = true; else hitB = true;
        tap = true;
    }

    if (G.choiceOverride) {
        // the override is already running: the lock takes over
        G.choiceLock += dt;
        if (G.choiceLock > 1.15f) {
            const Scene& s = G.scenes[G.sceneIdx];
            const Step& st = s.steps[G.stepIdx];
            G.choiceActive = false;
            // forced choice still costs what it costs
            ApplyChoiceCost(st, 1);
            if (st.i2 == G.sceneIdx) AdvanceStep();
            else StartScene(st.i2);
        }
        return;
    }

    if (tap && G.choicePick < 0) {
        const Scene& s = G.scenes[G.sceneIdx];
        const Step& st = s.steps[G.stepIdx];
        if (hitA) {
            if (st.flag) {
                // FORCED: the house decides. Parents' voice first, then the lock.
                G.choicePick = 0;
                G.choiceOverride = true;
                G.choiceLock = 0;
                Aud::Play(SND_WHISPER, 1.0f);
                Aud::Play(SND_THUD, 0.5f);
            } else {
                G.choicePick = 0;
                G.choiceActive = false;
                ApplyChoiceCost(st, 0);
                if (st.i1 == G.sceneIdx) AdvanceStep();
                else StartScene(st.i1);
            }
        } else if (hitB) {
            G.choicePick = 1;
            G.choiceActive = false;
            ApplyChoiceCost(st, 1);
            if (st.i2 == G.sceneIdx) AdvanceStep();
            else StartScene(st.i2);
        }
    }
}

void DrawChoice() {
    const Scene& s = G.scenes[G.sceneIdx];
    if (G.stepIdx >= (int)s.steps.size()) return;
    const Step& st = s.steps[G.stepIdx];

    float sc = UiScale();
    float W = (float)GetScreenWidth(), H = (float)GetScreenHeight();
    float bw = std::min(W * 0.80f, 780 * sc);
    float bh = 92 * sc;
    float bx = (W - bw) * 0.5f;
    float byA = H * 0.56f;
    float byB = byA + bh + 22 * sc;

    Vector2 tp = GetTouchPointCount() > 0 ? GetTouchPosition(0) : GetMousePosition();

    // The trade, shown where it happens: a choice moves focus and friends
    // against each other, so both meters hang over the options. The top of
    // the screen is otherwise empty here (DAY 1 sits far upper-left).
    float mw = 160 * sc, mh = 8 * sc, mgap = 24 * sc;
    float mx0 = (W - (mw * 2 + mgap)) * 0.5f;
    auto meter = [&](float x, const char* label, float v, Color fill) {
        Gfx::TextC(label, Vector2{ x, 26 * sc }, 14 * sc,
                   Fade(Color{180, 172, 156, 255}, 0.6f), Gfx::fUI);
        DrawRectangle(x, 46 * sc, mw, mh, Fade(Color{40, 40, 44, 255}, 0.7f));
        float t = std::max(0.0f, std::min(1.0f, v / 100.0f));
        DrawRectangle(x, 46 * sc, mw * t, mh, Fade(fill, 0.85f));
    };
    meter(mx0, "FOCUS", G.focus, Color{190, 176, 140, 255});
    meter(mx0 + mw + mgap, "FRIENDS", G.friends, Color{186, 148, 132, 255});

    auto btn = [&](const char* label, float yy, bool hov, bool collapsed, float collapse) {
        float shrink = collapsed ? (1.0f - collapse) : 1.0f;
        float h = bh * shrink;
        float y = yy + (bh - h) * 0.5f;
        float x = bx + (bw - bw * shrink) * 0.5f;
        float w = bw * shrink;
        if (h < 2) return;

        Color bg = hov ? Color{58, 50, 42, 225} : Color{24, 22, 22, 200};
        if (collapsed) bg = Fade(Color{30, 20, 20, 255}, 0.55f);
        DrawRectangleRounded(Rectangle{ x, y, w, h }, 0.22f, 8, bg);
        DrawRectangleRoundedLines(Rectangle{ x, y, w, h }, 0.22f, 8, 2.0f,
                                  collapsed ? Color{70, 50, 50, 180} : Color{140, 124, 100, 210});

        float size = 24 * sc;
        std::vector<std::string> lines;
        Gfx::Wrap(label, size, Gfx::fNarr, w - 60 * sc, lines);
        float lh = size * 1.35f;
        float ty = y + (h - lines.size() * lh) * 0.5f;
        for (auto& ln : lines) {
            float tw = Gfx::TextW(ln.c_str(), size, Gfx::fNarr);
            Gfx::TextC(ln.c_str(), Vector2{ x + (w - tw) * 0.5f, ty }, size,
                       collapsed ? Color{110, 96, 92, 255} : Color{238, 232, 218, 255}, Gfx::fNarr);
            ty += lh;
        }
    };

    bool hovA = CheckCollisionPointRec(tp, Rectangle{ bx, byA, bw, bh });
    bool hovB = CheckCollisionPointRec(tp, Rectangle{ bx, byB, bw, bh });

    float collapse = G.choiceOverride ? std::min(1.0f, G.choiceLock / 0.55f) : 0.0f;
    bool aCollapsed = G.choiceOverride && G.choicePick == 0;

    btn(st.text.c_str(), byA, hovA && !G.choiceOverride, aCollapsed, collapse);
    btn(st.b.c_str(), byB, hovB && !G.choiceOverride, false, 0.0f);

    // the forced option locks in with a thin bright edge
    if (G.choiceOverride && G.choiceLock > 0.5f) {
        float a = std::min(1.0f, (G.choiceLock - 0.5f) * 2.0f);
        DrawRectangleRoundedLines(Rectangle{ bx, byB, bw, bh }, 0.22f, 8, 2.0f,
                                  Fade(Color{210, 196, 160, 255}, a));
    }
}

// ---------------------------------------------------------------- study minigame
static std::vector<StudyQuestion> g_qs;
static int g_qi = 0;
static float g_answerFlash = 0;
static bool g_lastRight = false;
static float g_needT = 0;
static int g_needKind = 0;      // 0 none, 1 water, 2 stretch, 3 food
static bool g_needShowing = false;
static float g_needWalk = 0;    // >0 while walking away for the need
static float g_gib = 0.0f;
static float g_blankT = 0;      // blank-out
// How long the current question has been on screen. From night 4 the page text
// fades out while he reads, so the answer has to come from memory: the verb
// changes from "recall" to "read it before it goes".
static float g_qAge = 0.0f;
static float g_halluT = 0;
static float g_penY = 0;        // eased nib position, screen space

// Answers are ruled lines on a worksheet, not buttons. One layout function is
// shared by UpdateStudy (hit test) and DrawStudy (render) so they cannot drift.
struct StudyLayout {
    float sc, bx, bw;
    float pageY, pageH;
    float ansY, lineH, gap;
    Rectangle Line(int i) const {
        return Rectangle{ bx, ansY + i * (lineH + gap), bw, lineH };
    }
    // the sheet the four rules are printed on
    Rectangle Sheet() const {
        return Rectangle{ bx - 14 * sc, ansY - 12 * sc,
                          bw + 28 * sc, 4 * lineH + 3 * gap + 24 * sc };
    }
};
static StudyLayout StudyLay() {
    StudyLayout L;
    float W = (float)GetScreenWidth(), H = (float)GetScreenHeight();
    L.sc = UiScale();
    L.bw = std::min(W * 0.86f, 900 * L.sc);
    L.bx = (W - L.bw) * 0.5f;
    L.pageY = H * 0.12f;
    L.pageH = H * 0.26f;
    L.gap = 10 * L.sc;
    L.ansY = L.pageY + L.pageH + 22 * L.sc;
    float avail = H - L.ansY - 34 * L.sc;
    L.lineH = (avail - 3 * L.gap) / 4.0f;
    if (L.lineH > 54 * L.sc) L.lineH = 54 * L.sc;
    if (L.lineH < 28 * L.sc) L.lineH = 28 * L.sc;
    return L;
}

void BeginStudy(const StudyConfig& cfg) {
    G.study = cfg;
    Sys::BuildQuestions(g_qs, cfg.questions, cfg.night >= 3);
    g_qi = 0;
    G.focus = 100;
    G.clockMin = cfg.startMin;
    G.lightOn = true;
    G.inStudy = true;
    G.studyRes = StudyResult();
    G.studyCursor = 0;
    g_penY = 0;
    g_answerFlash = 0;
    g_needT = 12.0f;
    g_needKind = 0;
    g_needShowing = false;
    g_needWalk = 0;
    g_gib = 0;
    g_blankT = 0;
    g_qAge = 0;
    g_halluT = 6.0f;
    // Friends quiet the room: every 40 points of friendship damp one level of
    // hallucination (whispers, gibberish) - the meter's first real read.
    // The intensity is a property of the evening AND of the point in the story:
    // a "night 3" study beat has to be as bad on Day 12 as it is in Part 2, so
    // the scene's own director level (Sys::HalluLevel) sets a floor under the
    // night counter.
    const float sceneLvl = (G.sceneIdx >= 0 && G.sceneIdx < (int)G.scenes.size())
                         ? Sys::HalluLevel(G.scenes[G.sceneIdx].id) : 0.0f;
    const int fromScene = (int)(sceneLvl * 3.0f + 0.5f);
    G.halluc = cfg.peaceful ? 0
                           : std::max(fromScene,
                                      std::max(0, std::min(3, cfg.night - G.friends / 40)));
    Aud::Play(SND_TICK, 0.5f);
}

static void AnswerQuestion(int pick) {
    if (g_qi >= (int)g_qs.size()) return;
    const StudyQuestion& q = g_qs[g_qi];
    bool right = (pick == q.correct);
    g_lastRight = right;
    g_answerFlash = 0.55f;
    // small-tier confirmation: a pen scratch, because answering IS writing
    Aud::Play(SND_PEN, 0.45f);

    G.studyRes.answered++;
    if (right) G.studyRes.correct++;

    // every question costs time; wrong answers cost more
    G.clockMin += right ? 3.0f : 5.0f;
    G.focus -= right ? 4 : 11;
    if (q.recall) {
        // you remembered the answer but lost the points
        G.marksLost += 2;
        G.focus -= 6;
    }
    if (G.focus < 0) G.focus = 0;

    g_qi++;
    g_qAge = 0.0f;   // the next question gets a fresh reading window
    if (g_qi >= (int)g_qs.size()) {
        G.studyRes.finished = true;
    }
}

void UpdateStudy(float dt) {
    if (!G.inStudy) return;

    g_qAge += dt;

    // clock: one real second is two minutes of his night, and the hours go
    // faster the deeper he is in — from night 3 the night stops being his.
    G.clockMin += dt * (2.0f + std::max(0, G.study.night - 2) * 0.9f);

    // focus drains; night 1 is gentle, later nights are not. Accumulated as a
    // float: the old per-frame (int) cast truncated to 0 at normal frame rates,
    // so time-based drain (and the light-off penalty) never applied at all.
    // Having people on your side makes the hours pass lighter: up to 25%
    // less focus drain at friends = 100.
    // The drain was tuned when a night was 6-9 questions (~60-90 s); the Scene
    // 6.0 grind nights run 16-18 questions (~150-200 s), and at the old rate
    // focus died in the first quarter - every long night became a blank-out
    // storm that skipped half its questions in seconds. The arc the spec wants
    // is focus dying ACROSS the night, so the base rate scales for the longer
    // sittings and the arc lands where it always read: breaking near the end.
    float drain = (0.25f + G.study.night * 0.06f) * (1.0f - 0.25f * G.friends / 100.0f);
    if (!G.lightOn) drain *= 1.6f;
    static float drainAcc = 0.0f;
    drainAcc += drain * dt;
    while (drainAcc >= 1.0f) { G.focus -= 1; drainAcc -= 1.0f; }
    if (G.focus < 0) G.focus = 0;

    // the book stops being language as focus dies
    float target = 0.0f;
    if (G.study.gibberish) target = std::max(0.0f, 1.0f - G.focus / 70.0f);
    g_gib += (target - g_gib) * std::min(1.0f, dt * 1.5f);

    if (g_answerFlash > 0) g_answerFlash -= dt;

    // needs: the body interrupts the study
    if (!G.study.peaceful || G.study.needsFood) {
        g_needT -= dt;
        if (g_needT <= 0 && !g_needShowing && g_needWalk <= 0) {
            g_needShowing = true;
            g_needKind = 1 + (int)(G.clock * 3.0f) % 3;
            g_needT = 22.0f;
        }
    }
    if (g_needWalk > 0) {
        g_needWalk -= dt;
        if (g_needWalk <= 0) {
            // he came back. the body was fed; the night was not.
            G.focus = std::min(100, G.focus + 18);
            g_needShowing = false;
            g_needT = 26.0f;
        }
    }

    // hallucination director: NOTHING on night 1 (verbatim rule)
    if (!G.study.peaceful) {
        // The lamp is the safety: with the light off the room gets to talk more
        // often, which is what makes the toggle a decision and not a decoration.
        g_halluT -= dt * (G.lightOn ? 1.0f : 1.7f);
        if (g_halluT <= 0) {
            g_halluT = 9.0f + (float)((int)(G.clock) % 7);
            int r = (int)(G.clock * 5.0f) % 100;
            if (r < 45) Aud::Play(SND_WHISPER, 0.35f + 0.15f * G.halluc);
            else if (r < 70) Aud::Play(SND_CREAK, 0.6f);
            else if (r < 88) Aud::Play(SND_LAUGH, 0.25f);
            else Aud::Play(SND_RING, 0.3f);
        }
        // blank-outs get longer as the night goes on, and the pen loses its
        // place: the cursor snaps back to the first line, so the answer he was
        // about to write is gone. Loss of control, not just a black frame.
        if (G.focus < 25 && g_blankT <= 0 && ((int)(G.clock * 10.0f) % 97) == 0) {
            // blank-outs lengthen as the nights go on (0.9s -> ~2.3s by night 5)
            g_blankT = 0.9f + 0.35f * (G.study.night - 1);
            G.studyCursor = 0;
            // Spec 5.8: "He blanks out - the paper skips forward in time,
            // showing lost minutes as skipped questions." The question he was
            // writing is gone when he comes back to himself: it counts as
            // answered-but-wrong rather than staying open for him.
            if (g_qi < (int)g_qs.size() && !G.studyRes.finished) {
                g_qi++;
                g_qAge = 0.0f;
                G.studyRes.answered++;
                G.marksLost += 3;
                if (g_qi >= (int)g_qs.size()) G.studyRes.finished = true;
            }
        }
    }
    if (g_blankT > 0) g_blankT -= dt;

    // vignette tightens with panic - and only once the effect exists. The floor
    // here used to be 0.24 from night 1, which made the first study night read
    // darker at the edges than the Day 12 exam where the author gives birth to
    // it (0.439 against 0.300, measured). It now scales in on the story curve.
    const std::string sid = (G.sceneIdx >= 0 && G.sceneIdx < (int)G.scenes.size())
                          ? G.scenes[G.sceneIdx].id : std::string();
    const float prog = Sys::VignetteProg(sid, G.part2);
    float vig = 0.10f + prog * (0.14f + (1.0f - G.focus / 100.0f) * 0.45f
                                + G.study.night * 0.03f);
    G.vignette += (vig - G.vignette) * std::min(1.0f, dt * 1.2f);

    // the clock tick grows louder as focus dies
    Aud::SetVolume(SND_TICK, 0.25f + (1.0f - G.focus / 100.0f) * 0.55f);

    // input
    if (G.studyRes.finished) {
        if (G.stepT > 0.8f) {
            Aud::Stop(SND_TICK);
            G.inStudy = false;
            G.studyRes.finished = false;
            AdvanceStep();
        }
        return;
    }

    float sc = UiScale();
    float W = (float)GetScreenWidth(), H = (float)GetScreenHeight();
    // Same edge-trigger rule as the choice: a held finger must not answer one
    // question per frame.
    Vector2 tp = GetTouchPointCount() > 0 ? GetTouchPosition(0) : GetMousePosition();
    bool tap = IsMouseButtonPressed(MOUSE_LEFT_BUTTON) || TapPressed();

    // light toggle (top right)
    Rectangle lightR = { W - 120 * sc, 24 * sc, 96 * sc, 44 * sc };
    if (tap && CheckCollisionPointRec(tp, lightR)) {
        G.lightOn = !G.lightOn;
        Aud::Play(SND_CLICK, 0.6f);
        tap = false;
    }

    // the need prompt
    if (g_needShowing && g_needWalk <= 0) {
        Rectangle needR = { (W - 340 * sc) * 0.5f, H * 0.30f, 340 * sc, 76 * sc };
        // autoplay cannot tap the prompt away, and while it is up it blocks every
        // answer: the study step then never ends (it sat there for 8 minutes of
        // game time with the panel open).
        if (g_auto || (tap && CheckCollisionPointRec(tp, needR))) {
            g_needWalk = 3.2f;
            Aud::Play(SND_STEP, 0.5f);
            tap = false;
        }
    }

    // answers: the pen rests on a ruled line; tapping it (or Enter) writes.
    // Gated exactly as before: nothing while a need prompt owns the screen or
    // he is walking away for water/food/air.
    if (g_needWalk <= 0 && !g_needShowing && g_qi < (int)g_qs.size()) {
        StudyLayout L = StudyLay();

        // the pointer parks the pen on the line it is over
        for (int i = 0; i < 4; i++) {
            if (CheckCollisionPointRec(tp, L.Line(i))) G.studyCursor = i;
        }
        if (IsKeyPressed(KEY_DOWN)) G.studyCursor = (G.studyCursor + 1) % 4;
        if (IsKeyPressed(KEY_UP)) G.studyCursor = (G.studyCursor + 3) % 4;

        bool confirm = IsKeyPressed(KEY_ENTER) || IsKeyPressed(KEY_SPACE);
        for (int i = 0; i < 4; i++) {
            if (tap && CheckCollisionPointRec(tp, L.Line(i))) {
                G.studyCursor = i;
                confirm = true;
                tap = false;
                break;
            }
        }
        // number keys still answer directly, for anyone who prefers them
        if (IsKeyPressed(KEY_ONE)) { G.studyCursor = 0; confirm = true; }
        if (IsKeyPressed(KEY_TWO)) { G.studyCursor = 1; confirm = true; }
        if (IsKeyPressed(KEY_THREE)) { G.studyCursor = 2; confirm = true; }
        if (IsKeyPressed(KEY_FOUR)) { G.studyCursor = 3; confirm = true; }

        // autoplay reads like a person: the question and its four options get a
        // reading window on the same terms the Say steps give prose. The old
        // fixed 0.45 s answered ~25x faster than a human reads, which made every
        // playthrough-length estimate from an autoplay run a lie - and the
        // estimate is what the playthrough gate asserts on. The window advances
        // by dt (game time), so the estimate is independent of OV_SPEED.
        if (g_auto && g_qi < (int)g_qs.size()) {
            static float autoT = 0.0f;
            const StudyQuestion& q = g_qs[g_qi];
            float chars = (float)q.q.size();
            for (int a = 0; a < 4; a++) chars += (float)q.a[a].size();
            autoT += dt;
            // Nights 1-3 keep the text on the page: a human reads the question
            // and its four options and works the answer out. From night 4 the
            // words leave the page while he is still reading (the DrawStudy
            // fade), so a human answers sooner, from what he got - the pressure
            // is the mechanic, and the window models it.
            // Quiz pace, not novel pace: the desk is a spike, not the game
            // (owner's directive). Nights 1-3 keep the text on the page; from
            // night 4 the words leave while he is still reading (the DrawStudy
            // fade), so a human answers sooner, from what he got.
            const float window = G.study.night >= 4
                ? std::clamp(5.5f + 0.04f * chars, 6.5f, 10.0f)
                : std::clamp(6.5f + 0.05f * chars, 7.5f, 12.0f);
            if (autoT > window) {
                autoT = 0.0f;
                confirm = true;
            }
        }
        if (confirm) AnswerQuestion(G.studyCursor);
    }
    if (IsKeyPressed(KEY_L)) G.lightOn = !G.lightOn;
}

void DrawStudy() {
    if (!G.inStudy) return;
    float sc = UiScale();
    float W = (float)GetScreenWidth(), H = (float)GetScreenHeight();

    if (g_blankT > 0) {
        // a blank-out: the room is gone for a moment
        DrawRectangle(0, 0, W, H, Fade(BLACK, std::min(0.92f, g_blankT * 1.6f)));
        return;
    }

    // ---- clock
    char clockBuf[32];
    if (G.study.night >= 2 && G.focus < 30) snprintf(clockBuf, sizeof(clockBuf), "??:?? AM");
    else {
        float m = fmodf(23.0f * 60.0f + G.clockMin, 24.0f * 60.0f);
        int hh = (int)(m / 60.0f);
        int mm = (int)m % 60;
        int h12 = hh % 12; if (h12 == 0) h12 = 12;
        // 12-hour suffix: hours 0-11 are AM, hours 12-23 are PM. The old
        // inverted test rendered 23:30 as "11:30 AM" and 00:30 as "12:30 PM".
        snprintf(clockBuf, sizeof(clockBuf), "%d:%02d %s", h12, mm, hh >= 12 ? "PM" : "AM");
    }
    Gfx::TextC(clockBuf, Vector2{ 28 * sc, 64 * sc }, 30 * sc,
               Fade(Color{226, 220, 206, 255}, 0.75f), Gfx::fUI);

    // ---- focus bar
    float fw = 200 * sc, fh = 8 * sc;
    float fx = 28 * sc, fy = 108 * sc;
    DrawRectangle(fx, fy, fw, fh, Fade(Color{40, 40, 44, 255}, 0.7f));
    float f = std::max(0.0f, std::min(1.0f, G.focus / 100.0f));
    DrawRectangle(fx, fy, fw * f, fh, Fade(Color{190, 176, 140, 255}, 0.85f));
    Gfx::TextC("FOCUS", Vector2{ fx, fy - 22 * sc }, 16 * sc,
               Fade(Color{180, 172, 156, 255}, 0.6f), Gfx::fUI);

    // ---- light toggle
    Rectangle lightR = { W - 120 * sc, 24 * sc, 96 * sc, 44 * sc };
    DrawRectangleRounded(lightR, 0.3f, 6, Fade(Color{24, 22, 20, 255}, 0.75f));
    DrawRectangleRoundedLines(lightR, 0.3f, 6, 2.0f,
                              G.lightOn ? Color{210, 190, 140, 255} : Color{80, 76, 72, 255});
    float lw = Gfx::TextW(G.lightOn ? "LIGHT ON" : "LIGHT OFF", 16 * sc, Gfx::fUI);
    Gfx::TextC(G.lightOn ? "LIGHT ON" : "LIGHT OFF",
               Vector2{ lightR.x + (lightR.width - lw) * 0.5f, lightR.y + 14 * sc }, 16 * sc,
               G.lightOn ? Color{236, 224, 190, 255} : Color{120, 116, 110, 255}, Gfx::fUI);

    // ---- the need prompt
    if (g_needShowing && g_needWalk <= 0) {
        Rectangle needR = { (W - 340 * sc) * 0.5f, H * 0.30f, 340 * sc, 76 * sc };
        DrawRectangleRounded(needR, 0.2f, 6, Fade(Color{20, 18, 18, 255}, 0.82f));
        DrawRectangleRoundedLines(needR, 0.2f, 6, 2.0f, Color{150, 132, 104, 255});
        const char* msg = g_needKind == 1 ? "Your throat is dry. Get water."
                        : g_needKind == 2 ? "Your back aches. Stand up."
                                          : "You have not eaten. Go to the kitchen.";
        float mw = Gfx::TextW(msg, 20 * sc, Gfx::fNarr);
        Gfx::TextC(msg, Vector2{ needR.x + (needR.width - mw) * 0.5f, needR.y + 16 * sc }, 20 * sc,
                   Color{234, 228, 214, 255}, Gfx::fNarr);
        float tw = Gfx::TextW("tap to go", 16 * sc, Gfx::fUI);
        Gfx::TextC("tap to go", Vector2{ needR.x + (needR.width - tw) * 0.5f, needR.y + 46 * sc },
                   16 * sc, Fade(Color{190, 170, 140, 255}, 0.85f), Gfx::fUI);
    }

    if (g_needWalk > 0) {
        // the dark house, briefly. nothing happens.
        DrawRectangle(0, 0, W, H, Fade(BLACK, 0.85f));
        float a = 0.55f + 0.25f * sinf((float)GetTime() * 2.0f);
        float w = Gfx::TextW("...", 40 * sc, Gfx::fNarr);
        Gfx::TextC("...", Vector2{ (W - w) * 0.5f, H * 0.46f }, 40 * sc,
                   Fade(Color{200, 194, 180, 255}, a), Gfx::fNarr);
        return;
    }

    // ---- question
    if (g_qi < (int)g_qs.size()) {
        const StudyQuestion& q = g_qs[g_qi];
        // The page is laid out by the SAME StudyLayout the input uses; the old
        // draw-side constants (0.14H/0.30H vs 0.12H/0.26H) made the painted page
        // run under the answer sheet.
        StudyLayout L = StudyLay();
        float bw = L.bw, bx = L.bx;

        // the page itself, with text that decays
        float pageY = L.pageY;
        float pageH = L.pageH;
        DrawRectangleRounded(Rectangle{ bx, pageY, bw, pageH }, 0.03f, 4,
                             Fade(Color{228, 222, 206, 255}, 0.93f));
        DrawRectangleRoundedLines(Rectangle{ bx, pageY, bw, pageH }, 0.03f, 4, 2.0f,
                                  Color{170, 162, 146, 255});

        std::string shown = q.recall ? Sys::Gibberish(q.q, g_gib * 0.85f) : Sys::Gibberish(q.q, g_gib * 0.35f);
        std::vector<std::string> lines;
        Gfx::Wrap(shown, 26 * sc, Gfx::fNarr, bw - 60 * sc, lines);

        // From night 4 the words leave the page while he is still reading them.
        // The paper stays, the writing goes: the verb changes from "recall" to
        // "get it before it disappears", which is a different thing to do.
        float textFade = 1.0f;
        if (G.study.night >= 4) {
            const float window = 6.0f;   // seconds of legible text
            const float gone   = 2.5f;   // then it goes
            textFade = 1.0f - std::max(0.0f, std::min(1.0f, (g_qAge - window) / gone));
        }

        float lh = 26 * sc * 1.4f;
        float ty = pageY + 26 * sc;
        for (auto& ln : lines) {
            Gfx::TextC(ln.c_str(), Vector2{ bx + 30 * sc, ty }, 26 * sc,
                       Fade(Color{40, 38, 34, 255}, textFade), Gfx::fNarr);
            ty += lh;
        }
        if (q.recall) {
            Gfx::TextC("(you know this one. the points will not come.)",
                       Vector2{ bx + 30 * sc, pageY + pageH - 30 * sc }, 17 * sc,
                       Fade(Color{120, 60, 54, 255}, 0.8f), Gfx::fNarr);
        }

        // ---- the answer sheet: four ruled lines, the pen rests on one
        Rectangle sheet = L.Sheet();
        DrawRectangleRounded(sheet, 0.03f, 4, Fade(Color{228, 222, 206, 255}, 0.95f));
        DrawRectangleRoundedLines(sheet, 0.03f, 4, 2.0f, Color{170, 162, 146, 255});

        Rectangle curR = L.Line(G.studyCursor);
        float targetY = curR.y + curR.height * 0.5f;
        g_penY += (targetY - g_penY) * std::min(1.0f, GetFrameTime() * 14.0f);

        for (int i = 0; i < 4; i++) {
            Rectangle r = L.Line(i);
            bool cur = (i == G.studyCursor);
            float ruleY = r.y + r.height - 5 * L.sc;
            DrawRectangle((int)r.x, (int)ruleY, (int)r.width,
                          (int)std::max(1.0f, 1.5f * L.sc),
                          Fade(Color{120, 112, 98, 255}, cur ? 0.90f : 0.45f));
            if (cur) {
                DrawRectangleRounded(Rectangle{ r.x - 6 * L.sc, r.y,
                                                r.width + 12 * L.sc, r.height - 4 * L.sc },
                                     0.22f, 6, Fade(Color{150, 132, 96, 255}, 0.16f));
            }
            std::string opt = Sys::Gibberish(q.a[i], g_gib * 0.55f);
            Gfx::TextC(opt.c_str(), Vector2{ r.x + 36 * L.sc, r.y + r.height * 0.5f - 11 * sc },
                       21 * sc, cur ? Color{30, 26, 22, 255} : Color{64, 58, 50, 255}, Gfx::fNarr);
        }

        // the nib sits on the current line
        DrawTriangle(Vector2{ L.bx - 30 * L.sc, g_penY - 9 * L.sc },
                     Vector2{ L.bx - 30 * L.sc, g_penY + 9 * L.sc },
                     Vector2{ L.bx - 13 * L.sc, g_penY },
                     Color{38, 32, 28, 255});
    }

    // feedback flash
    if (g_answerFlash > 0) {
        float a = std::min(1.0f, g_answerFlash * 2.0f);
        const char* msg = g_lastRight ? "correct" : "the points are gone";
        float w = Gfx::TextW(msg, 22 * sc, Gfx::fNarr);
        Gfx::TextC(msg, Vector2{ (W - w) * 0.5f, H * 0.50f }, 22 * sc,
                   Fade(g_lastRight ? Color{210, 200, 176, 255} : Color{178, 92, 84, 255}, a),
                   Gfx::fNarr);
    }
}
