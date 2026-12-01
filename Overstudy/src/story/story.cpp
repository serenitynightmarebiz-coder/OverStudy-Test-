// OVERSTUDY - story.cpp : the entire narrative, scene by scene.
// Story by Nightmare. Every block the spec marks STORY (VERBATIM) is reproduced
// word-for-word below. Do not paraphrase, soften, reorder or skip it.
#include "game.h"

// ---------------------------------------------------------------- helpers
static Step Say(const char* t, const char* who = "") {
    Step s; s.kind = ST_SAY; s.text = t; s.who = who; return s;
}
static Step Card(const char* t, float dur = 2.6f) {
    Step s; s.kind = ST_CARD; s.text = t; s.f0 = dur; return s;
}
static Step Fade(float target, float dur) {
    Step s; s.kind = ST_FADE; s.f0 = target; s.f1 = dur; return s;
}
static Step Wait(float sec) { Step s; s.kind = ST_WAIT; s.f0 = sec; return s; }
static Step Room(RoomId r) { Step s; s.kind = ST_ROOM; s.i0 = (int)r; return s; }
static Step Thought(const char* t) { Step s; s.kind = ST_THOUGHT; s.text = t; s.f0 = 6.0f; return s; }
static Step Doodle(int id, float dur = 0.22f) { Step s; s.kind = ST_DOODLE; s.i0 = id; s.f0 = dur; return s; }

// A walkable segment: the player must physically walk to `target`.
static Step WalkTo(Vector3 p, const char* hint) {
    Step s; s.kind = ST_WALK; s.target = p; s.text = hint; return s;
}

// A/B choice. i1 = scene index after A, i2 = scene index after B.
// f0/f1 carry what each option costs: focus and friends. They live in the
// existing float fields so Step stays the same size.
static Step Choice(const char* a, const char* b, int afterA, int afterB, bool forced = false,
                   int dFocusA = 0, int dFriendsA = 0, int dFocusB = 0, int dFriendsB = 0) {
    Step s; s.kind = ST_CHOICE; s.text = a; s.b = b; s.i1 = afterA; s.i2 = afterB; s.flag = forced;
    s.f0 = (float)dFocusA; s.f1 = (float)dFriendsA;
    s.i0 = dFocusB;  // B's focus cost
    s.target.x = (float)dFriendsB;  // B's friends cost
    return s;
}

static Step Study(int questions, int night, bool peaceful, bool gibberish, bool needsFood) {
    Step s; s.kind = ST_STUDY;
    s.i0 = questions; s.i1 = night; s.i2 = needsFood ? 1 : 0;
    s.flag = peaceful; s.f0 = gibberish ? 1.0f : 0.0f;
    return s;
}

static Step Marks(int percent, int lost) {
    Step s; s.kind = ST_MARKS; s.i0 = percent; s.i1 = lost; return s;
}

// Exploration beat: the player must walk the room and look at `required`
// things before the story continues (0 = every item in the room).
static Step Inspect(int required = 0) {
    Step s; s.kind = ST_INTERACT; s.i0 = required; return s;
}

// Three-digit combination. The digits are written on items in the same room,
// so the puzzle can never soft-lock.
static Step Code(int code, const char* prompt) {
    Step s; s.kind = ST_CODE; s.i0 = code; s.text = prompt; return s;
}

// ---------------------------------------------------------------- build
void BuildStory(std::vector<Scene>& out) {
    out.clear();
    Scene sc;

    // ============================================================ 0. DISCLAIMER
    sc = Scene(); sc.id = "disclaimer"; sc.room = ROOM_BLACK;
    sc.steps.push_back(Fade(1.0f, 0.8f));
    // Fade(1.0) fades the frame OUT to black. Without this fade back the warning
    // was drawn under a fully opaque black overlay and nobody ever saw it.
    sc.steps.push_back(Fade(0.0f, 0.9f));
    sc.steps.push_back(Say("(Warning my stories tends to go extremely dark and explicit in detail and is designed to make people to cry and feel the fear of someone who has overstudied and overstudy is a medical term too)"));
    sc.steps.push_back(Wait(0.4f));
    sc.steps.push_back(Step{ ST_END, "", "", "", 1, 0, 0 });   // -> devnote
    out.push_back(sc);

    // ============================================================ 1. DEVELOPER NOTE
    // The author's note, in his own words. Not part of the story text.
    sc = Scene(); sc.id = "devnote"; sc.room = ROOM_BLACK;
    sc.steps.push_back(Fade(1.0f, 0.4f));
    sc.steps.push_back(Fade(0.0f, 0.6f));   // same bug as the disclaimer: fade out, never back in
    sc.steps.push_back(Say("A note from the developer.", "Nightmare"));
    sc.steps.push_back(Say("This game is made using AI. It will not match whatever quality you will see when I make my dream game \"Nightmares\" by myself, using my own hands, without AI except for help."));
    sc.steps.push_back(Say("These games will remain free for everyone. They are purely tests of how my story writing is perceived by others."));
    sc.steps.push_back(Say("I am 14.", "Nightmare"));
    sc.steps.push_back(Say("If any of this story feels like your own life, please talk to someone. You are not a grade."));
    sc.steps.push_back(Step{ ST_END, "", "", "", 2, 0, 0 });   // -> title
    out.push_back(sc);

    // ============================================================ 2. TITLE (the book)
    sc = Scene(); sc.id = "title"; sc.room = ROOM_TITLEDESK;
    sc.steps.push_back(Step{ ST_TITLE, "", "", "", 0, 0, 0 });
    out.push_back(sc);

    // ============================================================ 3. PROLOGUE
    sc = Scene(); sc.id = "prologue"; sc.room = ROOM_AUDITORIUM;
    sc.steps.push_back(Fade(1.0f, 1.2f));
    sc.steps.push_back(Room(ROOM_AUDITORIUM));
    sc.steps.push_back(Fade(0.0f, 2.0f));
    sc.steps.push_back(Card("MORNING ASSEMBLY", 2.4f));
    sc.steps.push_back(Say("Simon (the player/protagonist) an honor student of his school again stands on stage with his prizes of being an exemplary student of the school"));
    sc.steps.push_back(WalkTo(Vector3{ 0.10f, 0.80f, -0.35f }, "Walk to the podium"));
    sc.steps.push_back(Say("and Simon gives his speech"));
    sc.steps.push_back(Card("GRADE 10", 2.6f));
    sc.steps.push_back(Say("but now he has been promoted to grade 10"));
    sc.steps.push_back(Say("it's far more tougher in school due to more school pressure and activities"));
    sc.steps.push_back(Say("and school work starts to pile up and extend for even days"));
    sc.steps.push_back(Say("and you begin the start of your overstudy."));
    sc.steps.push_back(Say("The applause sounds like the clock at home. You count it instead of listening."));
    sc.steps.push_back(Doodle(0, 0.20f));
    // The piling-work montage the scene direction asks for: the week collapses
    // into hours, with the pen and the page under it. No new story text - these
    // are the same four weekdays going later and later.
    sc.steps.push_back(Card("MONDAY", 1.5f));
    sc.steps.push_back(Card("TUESDAY", 1.5f));
    sc.steps.push_back(Card("WEDNESDAY  1:40 AM", 1.9f));
    sc.steps.push_back(Card("THURSDAY  2:20 AM", 1.9f));
    sc.steps.push_back(Fade(1.0f, 2.2f));
    sc.steps.push_back(Step{ ST_END, "", "", "", 4, 0, 0 });   // -> day1_home
    out.push_back(sc);

    // ============================================================ DAY 1 - 5.1 THE SCOLDING
    sc = Scene(); sc.id = "day1_home"; sc.room = ROOM_LIVING;
    sc.steps.push_back(Room(ROOM_LIVING));
    sc.steps.push_back(Fade(0.0f, 1.6f));
    sc.steps.push_back(Card("DAY 1", 2.2f));
    sc.steps.push_back(Say("Simon is back home sitting with his parents and they begin to scold him for school work piling up", "Mother"));
    sc.steps.push_back(Say("so you start studying harder than you usually did", "Simon"));
    sc.steps.push_back(Say("often even ignoring your basic necessities that you need", "Simon"));
    sc.steps.push_back(Say("your parents, they see their child work diligently and let him do his thing ignoring the major drawbacks of this problem.", "Father"));
    sc.steps.push_back(Say("Nobody in the room counts the hours. Counting the hours is your job now.", "Simon"));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Say("You know this flat by heart. You just don't remember the last time you looked at it."));
    sc.steps.push_back(Room(ROOM_STUDY));
    sc.steps.push_back(Fade(1.0f, 1.0f));
    sc.steps.push_back(Fade(0.0f, 1.4f));
    sc.steps.push_back(Say("But soon study begins to bore you off and you begin to wander your mind off on having fun with your friends."));
    sc.steps.push_back(Step{ ST_END, "", "", "", 5, 0, 0 });   // -> day1_choice
    out.push_back(sc);

    // ============================================================ DAY 1 - 5.2 THE CHOICE THAT ISN'T
    sc = Scene(); sc.id = "day1_choice"; sc.room = ROOM_STUDY;
    sc.steps.push_back(Room(ROOM_STUDY));
    sc.steps.push_back(Fade(0.0f, 0.6f));
    sc.steps.push_back(Say("Your phone buzzes. They are outside. They are waiting for you."));
    sc.steps.push_back(Say("You can hear them laughing through the window, two floors down."));
    sc.steps.push_back(Choice("A: Skip study and go play with your friends who invited you earlier",
                              "B: Continue studying",
                              6, 6, true,      // forced: A is overridden into B
                              -10, 15,         // A: focus -10, friends +15 (never reached)
                              8, -12));        // B: focus +8, friends -12
    out.push_back(sc);

    // ============================================================ DAY 1 - 5.3 MIDNIGHT STUDY
    sc = Scene(); sc.id = "day1_study"; sc.room = ROOM_STUDY;
    sc.steps.push_back(Room(ROOM_STUDY));
    sc.steps.push_back(Fade(0.0f, 0.6f));
    sc.steps.push_back(Say("The player decides to stay at home and study but he later realises he doesn't have enough time to complete everything so he decides to study midnight too..."));
    sc.steps.push_back(Say("The lamp comes on. The tea goes cold the way it always does. This is the last night that will ever feel like this."));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Study(4, 1, true, false, true));   // night 1: COMPLETELY PEACEFUL
    sc.steps.push_back(Fade(1.0f, 1.4f));
    sc.steps.push_back(Card("??:??", 2.0f));
    sc.steps.push_back(Step{ ST_END, "", "", "", 7, 0, 0 });   // -> day1_morning
    out.push_back(sc);

    // ============================================================ DAY 1 - 5.4 MORNING + SURPRISE TEST
    sc = Scene(); sc.id = "day1_morning"; sc.room = ROOM_STUDY;
    sc.steps.push_back(Room(ROOM_STUDY));
    sc.steps.push_back(Fade(0.0f, 1.2f));
    sc.steps.push_back(Say("Simon wakes up... Fine he gets ready to go to school but he feels slightly fatigued, his head hurts a little bit he decides to ignore it..."));
    sc.steps.push_back(Say("In the mirror his face looks like it has been borrowed from someone older."));
    sc.steps.push_back(Room(ROOM_CLASSROOM));
    sc.steps.push_back(Fade(1.0f, 0.9f));
    sc.steps.push_back(Fade(0.0f, 1.2f));
    sc.steps.push_back(Say("In school a suprise test is done by the professor and you begin to write the paper since you studied for this but you realise something..."));
    sc.steps.push_back(Say("You remember the answers but you have forgotten alot of the points"));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Study(3, 1, true, false, false));   // recall test: answers known, points gone
    sc.steps.push_back(Say("which after being corrected you find out you lost alot but still no one could top your score"));
    sc.steps.push_back(Marks(94, 6));
    sc.steps.push_back(Say("but you realise it's the first time you lost this much marks from forgetting"));
    sc.steps.push_back(Say("and the teachers tells you to come to the teacher's office later."));
    sc.steps.push_back(Step{ ST_END, "", "", "", 8, 0, 0 });   // -> day1_office
    out.push_back(sc);

    // ============================================================ DAY 1 - 5.5 TEACHER'S OFFICE
    sc = Scene(); sc.id = "day1_office"; sc.room = ROOM_STAFF;
    sc.steps.push_back(Room(ROOM_STAFF));
    sc.steps.push_back(Fade(1.0f, 0.9f));
    sc.steps.push_back(Fade(0.0f, 1.2f));
    sc.steps.push_back(Say("After class ends you walk to the teacher's office"));
    sc.steps.push_back(WalkTo(Vector3{ 0.0f, 0.0f, 0.30f }, "Walk into the office"));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Say("the teacher asks you what happened to your marks and you answer truthfully"));
    sc.steps.push_back(Say("the teacher seems impressed by your effort of study but mentions one thing"));
    sc.steps.push_back(Say("do not study too hard to deprive yourself or you'll understand the consequences of it.", "TEACHER"));
    sc.steps.push_back(Say("The word consequence stays behind in the room after you have left it."));
    sc.steps.push_back(Wait(1.6f));
    sc.steps.push_back(Say("You didn't understand what the teacher said since trying hard is the way to succeed in life said by everyone so how can you try too hard"));
    sc.steps.push_back(Say("technically you're probably performing far better than anyone but you decide to put it off and return back to class..."));
    sc.steps.push_back(Step{ ST_END, "", "", "", 9, 0, 0 });   // -> day1_cry
    out.push_back(sc);

    // ============================================================ DAY 1 - 5.6 HOME: CRYING
    sc = Scene(); sc.id = "day1_cry"; sc.room = ROOM_LIVING;
    sc.steps.push_back(Room(ROOM_LIVING));
    sc.steps.push_back(Fade(1.0f, 0.9f));
    sc.steps.push_back(Fade(0.0f, 1.2f));
    sc.steps.push_back(Say("After class ended you go back home and you show your test results"));
    sc.steps.push_back(Say("which eventually your parents ask why you lost this much marks"));
    sc.steps.push_back(Say("but your explanation doesn't satisfy them and they end up scolding you hard"));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Step{ ST_CRY, "", "", "", 0, 0, 0 });

    sc.steps.push_back(Say("and you end up crying..."));
    // Pillar 4: the crayon drawings flash at break moments. This is the child
    // who used to draw his family holding hands, surfacing while he cries.
    sc.steps.push_back(Doodle(3, 0.24f));
    sc.steps.push_back(Doodle(0, 0.20f));
    sc.steps.push_back(Say("The crying has a timetable too. It knows when it is allowed."));
    sc.steps.push_back(Wait(3.2f));
    sc.steps.push_back(Fade(1.0f, 2.6f));
    sc.steps.push_back(Step{ ST_END, "", "", "", 27, 0, 0 });   // -> day1_night
    out.push_back(sc);

    // ============================================================ DAY 2
    sc = Scene(); sc.id = "day2"; sc.room = ROOM_STUDY;
    sc.steps.push_back(Room(ROOM_STUDY));
    sc.steps.push_back(Fade(0.0f, 1.4f));
    sc.steps.push_back(Card("DAY 2", 2.0f));
    sc.steps.push_back(Say("You come back home from school and you decide to study"));
    sc.steps.push_back(Say("but the more harder you try you start to lose focus boredom dwells..."));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Study(4, 2, false, true, false));   // focus drains, text degrades
    sc.steps.push_back(Say("The clock in the hall ticks twice for every minute. You are sure of it. You count to be sure, and lose the count, and start again."));
    sc.steps.push_back(Say("But you force yourself to study longer and longer now losing track of time..."));
    sc.steps.push_back(Card("??:?? AM", 2.4f));
    sc.steps.push_back(Say("It's dark..."));
    sc.steps.push_back(Say("The words in the book don't make sense almost like they're gibberish..."));
    sc.steps.push_back(Doodle(1, 0.22f));   // the house with the sun, right before the dark
    sc.steps.push_back(Step{ ST_FAINT, "", "", "", 0, 0, 0 });
    sc.steps.push_back(Say("You... Faint."));
    sc.steps.push_back(Step{ ST_END, "", "", "", 25, 0, 0 });   // -> day3_school
    out.push_back(sc);

    // ============================================================ DAY 3
    sc = Scene(); sc.id = "day3"; sc.room = ROOM_STUDY;
    sc.steps.push_back(Room(ROOM_STUDY));
    sc.steps.push_back(Fade(1.0f, 0.1f));
    sc.steps.push_back(Fade(0.0f, 2.0f));
    sc.steps.push_back(Card("DAY 3", 2.0f));
    sc.steps.push_back(Say("Day 3 goes back as you decided to not tell what's happening to your parents and say you just fainted"));
    sc.steps.push_back(Say("and the doctors going school tomorrow if nothing happens today so you take rest today..."));
    sc.steps.push_back(Say("Rest, it turns out, is also a subject. You sit at the desk and rest wrong and have to do it again."));
    sc.steps.push_back(Say("By evening the torch is under the blanket with one page, and then three."));
    sc.steps.push_back(Wait(1.8f));
    sc.steps.push_back(Fade(1.0f, 2.0f));
    sc.steps.push_back(Step{ ST_END, "", "", "", 12, 0, 0 });   // -> day4
    out.push_back(sc);

    // ============================================================ DAY 4
    sc = Scene(); sc.id = "day4"; sc.room = ROOM_STUDY;
    sc.steps.push_back(Room(ROOM_STUDY));
    sc.steps.push_back(Fade(0.0f, 1.4f));
    sc.steps.push_back(Card("DAY 4", 2.0f));
    sc.steps.push_back(Say("You're in home studying and you remember your friends who asked you today whether you want to go out and play"));
    sc.steps.push_back(Say("because studying starts to bore you and you are starting to see things..."));
    sc.steps.push_back(Wait(1.2f));
    sc.steps.push_back(Say("Remembering what happened on Tuesday you decide to ask your parents if you can go out, they reject it"));
    sc.steps.push_back(Say("so you sneak out to go play with your friends."));
    sc.steps.push_back(Room(ROOM_STREET));
    sc.steps.push_back(Fade(1.0f, 1.0f));
    sc.steps.push_back(Fade(0.0f, 1.6f));
    sc.steps.push_back(Say("The evening is warm. Sodium light on the pavement. Nobody is watching you."));
    sc.steps.push_back(WalkTo(Vector3{ -1.60f, 0.0f, -2.0f }, "Walk down the street"));
    sc.steps.push_back(Say("You laugh. You are, for a few minutes, a boy again."));
    sc.steps.push_back(Wait(1.4f));
    sc.steps.push_back(Say("You return home and sneak back in but your parents catch you"));
    sc.steps.push_back(Room(ROOM_LIVING));
    sc.steps.push_back(Fade(1.0f, 0.8f));
    sc.steps.push_back(Fade(0.0f, 0.5f));
    sc.steps.push_back(Say("and you get scolded again for sneaking out of the house..."));
    sc.steps.push_back(Say("You sit on the bed and take the scolding like homework, all of it, word for word, in case any of it is on the test."));
    sc.steps.push_back(Wait(1.8f));
    sc.steps.push_back(Fade(1.0f, 2.2f));
    sc.steps.push_back(Step{ ST_END, "", "", "", 24, 0, 0 });   // -> day5to11 (the skipped days)
    out.push_back(sc);

    // ============================================================ DAY 12 - EXAM 1
    sc = Scene(); sc.id = "day12"; sc.room = ROOM_EXAM;
    sc.steps.push_back(Room(ROOM_EXAM));
    sc.steps.push_back(Fade(0.0f, 1.4f));
    sc.steps.push_back(Card("DAY 12", 2.0f));
    sc.steps.push_back(Say("You're in school writing the school exam and you sit with fear..."));
    sc.steps.push_back(Say("The hall is so quiet you can hear nine pens and one clock and your own blood."));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Study(5, 3, false, true, false));   // vignette is born here
    sc.steps.push_back(Say("You realise you're unable to think clearly and you have started seeing and hearing things like someone calling your name or imagining something and you tend to blank out..."));
    sc.steps.push_back(Say("You finish the exam with you missing alot of things but you want to get back home so you go home..."));
    sc.steps.push_back(Room(ROOM_LIVING));
    sc.steps.push_back(Fade(1.0f, 1.0f));
    sc.steps.push_back(Fade(0.0f, 1.2f));
    sc.steps.push_back(Say("Your parents however at home had different plans and they told you that you will now have tution..."));
    sc.steps.push_back(Choice("A: Skip tution", "B: Go to tution", 14, 15, false,
                              -6, 10,    // A: skip — focus down, friends up
                              6, -8));   // B: go  — focus up, friends down
    out.push_back(sc);

    // ============================================================ OPTION A -> DAY 16
    sc = Scene(); sc.id = "day16"; sc.room = ROOM_TUITION;
    sc.steps.push_back(Room(ROOM_TUITION));
    sc.steps.push_back(Fade(1.0f, 0.4f));
    sc.steps.push_back(Card("DAY 16", 2.2f));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Fade(0.0f, 1.2f));
    sc.steps.push_back(Say("Day 16: Your parents found out about you skipping tution and have decided to instead send you to tution by themselves"));
    sc.steps.push_back(Say("and you're in tution and she sends you back home.."));
    sc.steps.push_back(Room(ROOM_STUDY));
    sc.steps.push_back(Fade(1.0f, 1.0f));
    sc.steps.push_back(Fade(0.0f, 1.2f));
    sc.steps.push_back(Say("But in home thoughts like"));
    sc.steps.push_back(Thought("Why am I alive?"));
    sc.steps.push_back(Thought("Why do I have to suffer like this?"));
    sc.steps.push_back(Thought("What is life?"));
    sc.steps.push_back(Thought("Should I end it all?"));
    sc.steps.push_back(Say("You take a leave for some days..."));
    sc.steps.push_back(Study(3, 3, false, false, false));
    sc.steps.push_back(Say("That night the desk holds you like it missed you."));
    sc.steps.push_back(Fade(1.0f, 2.2f));
    sc.steps.push_back(Step{ ST_END, "", "", "", 16, 0, 0 });   // -> day18_results
    out.push_back(sc);

    // ============================================================ OPTION B -> DAY 18
    sc = Scene(); sc.id = "day18_tuition"; sc.room = ROOM_TUITION;
    sc.steps.push_back(Room(ROOM_TUITION));
    sc.steps.push_back(Fade(1.0f, 0.4f));
    sc.steps.push_back(Card("DAY 18", 2.2f));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Fade(0.0f, 1.2f));
    sc.steps.push_back(Say("You go to tution and you can't focus your mind wanders somewhere else and you keep on thinking about something..."));
    sc.steps.push_back(Say("Words are moving in the book but you just want to get over with this..."));
    sc.steps.push_back(Thought("Why am I alive?"));
    sc.steps.push_back(Thought("Why do I have to suffer like this?"));
    sc.steps.push_back(Thought("What is life?"));
    sc.steps.push_back(Thought("Should I end it all?"));
    sc.steps.push_back(Say("The tution teacher scolds you alot but you seem unfazed"));
    sc.steps.push_back(Study(3, 3, false, true, false));
    sc.steps.push_back(Say("At the tuition desk you write your name and for a second you do not recognise it."));
    sc.steps.push_back(Say("and once it's over you go back home you take a leave for some days..."));
    sc.steps.push_back(Fade(1.0f, 2.2f));
    sc.steps.push_back(Step{ ST_END, "", "", "", 16, 0, 0 });   // -> day18_results
    out.push_back(sc);

    // ============================================================ DAY 18 - RESULTS
    sc = Scene(); sc.id = "day18_results"; sc.room = ROOM_STAFF;
    sc.steps.push_back(Room(ROOM_STAFF));
    sc.steps.push_back(Fade(0.0f, 1.4f));
    sc.steps.push_back(Card("DAY 18", 2.2f));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Say("The day has arrived and your parents have come to school to collect your exam results"));
    sc.steps.push_back(Say("however they are more shocked by what the marks were and the teacher said..."));
    sc.steps.push_back(Marks(70, 30));
    sc.steps.push_back(Say("They find out simon has gone down by 30% and he still passed"));
    sc.steps.push_back(Say("but the teacher also remarks simon is acting more unusual and something is happening to him", "TEACHER"));
    sc.steps.push_back(Say("however his parents talk back saying nothing is wrong with him and that it's probably because he has started being mischievous", "PARENTS"));
    sc.steps.push_back(Say("refering to old actions the user has done and scold him infront of the teacher..."));
    sc.steps.push_back(Wait(1.6f));
    // The spec's transition out of Part 1: a hallway walk before home, the desk
    // and the lamp. It is the last walk he takes as an ordinary pupil, so the
    // player walks it rather than watching a cut.
    sc.steps.push_back(Room(ROOM_HALL));
    sc.steps.push_back(Fade(1.0f, 1.0f));
    sc.steps.push_back(Fade(0.0f, 1.4f));
    sc.steps.push_back(Say("The corridor empties around you. Nobody walks you out."));
    // The old target (0,-2.40) pointed up the stair flight, but the hall's walk
    // bounds stop at z=3.20 (the flight is not walkable), so the step never
    // completed and every autoplay run stalled here for the rest of its budget.
    // Walk to the entrance end of the landing instead; the scene cuts home after.
    sc.steps.push_back(WalkTo(Vector3{ 0.0f, 0.0f, 3.10f }, "Walk out of the building"));
    sc.steps.push_back(Room(ROOM_STUDY));
    sc.steps.push_back(Fade(1.0f, 1.2f));
    sc.steps.push_back(Fade(0.0f, 1.6f));
    sc.steps.push_back(Say("You return home deciding you'll dedicate everything to study..."));
    sc.steps.push_back(Card("DAY 20", 1.8f));
    sc.steps.push_back(Say("The timetable is rewritten on proper card now. It has hours you did not know existed. 4:50. 4:51."));
    sc.steps.push_back(Study(4, 3, false, false, false));
    sc.steps.push_back(Card("DAY 22", 1.8f));
    sc.steps.push_back(Say("The house is quiet in a new way. The quiet has walls, and you built them."));
    sc.steps.push_back(Study(4, 4, false, true, false));
    sc.steps.push_back(Wait(1.0f));
    sc.steps.push_back(Card("END OF PART 1", 3.4f));
    sc.steps.push_back(Fade(1.0f, 1.6f));
    sc.steps.push_back(Step{ ST_END, "", "", "", 17, 0, 0 });   // -> part2
    out.push_back(sc);

    // ============================================================ SCENE 6.0 - THE DAILY GRIND, DARKER (i)
    // Days 19-21. The master prompt's Scene 6.0 sanctions exactly this: study
    // nights with the hallucination director at full intensity, forced overrides
    // inside ordinary moments (breakfast, class), no new plot - escalation of
    // the systems Part 1 already built. The silence about the results is the
    // escalation: in Part 1 they shouted; in Part 2 they have stopped asking.
    sc = Scene(); sc.id = "day19"; sc.room = ROOM_STUDY;
    sc.steps.push_back(Room(ROOM_STUDY));
    sc.steps.push_back(Fade(1.0f, 0.6f));
    sc.steps.push_back(Fade(0.0f, 1.8f));
    sc.steps.push_back(Card("DAY 19", 1.8f));
    sc.steps.push_back(Say("Breakfast happens without a word about the results. The silence has a shape, and the shape is a timetable."));
    sc.steps.push_back(Choice("A: Say something about the exam", "B: Eat and go", 19, 19, true));
    sc.steps.push_back(Say("You ate and went. The toast tasted like the page you fell asleep on."));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Study(4, 4, false, true, true));
    sc.steps.push_back(Card("DAY 20", 1.8f));
    sc.steps.push_back(Say("In class the teacher writes an example on the board. You copy it twice: once for the subject, once for you."));
    sc.steps.push_back(Choice("A: Put your hand up", "B: Copy it a third time", 19, 19, true));
    sc.steps.push_back(Say("You copied it a third time. The board waited. The board is patient."));
    sc.steps.push_back(Card("DAY 21", 1.8f));
    sc.steps.push_back(Say("The doorway person is back. You do not look up this time. Looking up is how it learns you."));
    sc.steps.push_back(Wait(1.6f));
    sc.steps.push_back(Say("The whispers have your timetable now. They read it back to you in your own voice, and they do not skip the breaks."));
    sc.steps.push_back(Study(4, 5, false, true, true));
    sc.steps.push_back(Wait(1.2f));
    sc.steps.push_back(Fade(1.0f, 2.0f));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Step{ ST_END, "", "", "", 18, 0, 0 });   // -> day22

    out.push_back(sc);

    // ============================================================ SCENE 6.0 - THE DAILY GRIND, DARKER (ii)
    // Days 22-23. The night before the test that opens Part 2's DAY 24
    // breakfast. The mirror beat is the bathroom doing what the desk does:
    // showing him something he cannot afford to look at properly.
    sc = Scene(); sc.id = "day22"; sc.room = ROOM_STUDY;
    sc.steps.push_back(Room(ROOM_STUDY));
    sc.steps.push_back(Fade(1.0f, 0.6f));
    sc.steps.push_back(Fade(0.0f, 1.8f));
    sc.steps.push_back(Card("DAY 22", 1.8f));
    sc.steps.push_back(Say("The bathroom mirror has started showing you tired even after you slept. You stop turning the light on in there."));
    sc.steps.push_back(Choice("A: Look properly", "B: Rinse your face in the dark", 19, 19, true));
    sc.steps.push_back(Say("You rinsed your face in the dark. It is amazing how much of a day you can do without a mirror."));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Study(4, 5, false, true, true));
    sc.steps.push_back(Card("DAY 23", 1.8f));
    sc.steps.push_back(Say("There is a test tomorrow. You have known for a week. Knowing and studying stopped being the same size days ago."));
    sc.steps.push_back(Choice("A: Sleep", "B: One more hour", 19, 19, true));
    sc.steps.push_back(Say("One more hour became three. The lamp did not flicker once. It is the only thing in the house that never gets tired."));
    sc.steps.push_back(Say("Tomorrow there is a breakfast where nobody will mention the results, and a desk, and the hours in between."));
    sc.steps.push_back(Wait(1.4f));
    sc.steps.push_back(Fade(1.0f, 2.2f));
    sc.steps.push_back(Step{ ST_END, "", "", "", 19, 0, 0 });   // -> part2
    out.push_back(sc);

    // ============================================================ PART 2 - THE GRIND
    sc = Scene(); sc.id = "part2"; sc.room = ROOM_STUDY;
    sc.steps.push_back(Room(ROOM_STUDY));
    sc.steps.push_back(Fade(1.0f, 0.2f));
    sc.steps.push_back(Fade(0.0f, 2.4f));
    sc.steps.push_back(Card("PART 2", 2.6f));
    sc.steps.push_back(Card("THE DOWNFALL OF ONCE GREAT", 3.0f));
    sc.steps.push_back(Say("Part 2 starts the darker turn of the story where forced choices and many dark things happen before he kills himself."));
    sc.steps.push_back(Card("DAY 24", 1.8f));
    sc.steps.push_back(Say("Breakfast. They talk about you while you sit between them."));
    sc.steps.push_back(Choice("A: Tell them you are not okay", "B: Say nothing", 19, 19, true));
    sc.steps.push_back(Say("You said nothing. Saying nothing is a skill, and by now you are good at it."));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Study(3, 4, false, false, true));
    sc.steps.push_back(Card("DAY 28", 1.8f));
    sc.steps.push_back(Study(5, 4, false, true, true));
    // Part 2 overrides A LOT (spec Section 6, global rules): the player keeps
    // choosing and the house keeps taking it back.
    sc.steps.push_back(Say("In the morning there is a test you have not revised for."));
    sc.steps.push_back(Choice("A: Ask for a day to prepare", "B: Say nothing and sit it", 19, 19, true));
    sc.steps.push_back(Say("You asked. Your mother was already on the phone to the school before you finished the sentence."));
    sc.steps.push_back(Say("You wake at the desk with your cheek on the page."));
    sc.steps.push_back(Say("It is 4 in the morning. The page is wet where your mouth was open."));
    sc.steps.push_back(Choice("A: Go to bed", "B: Keep going", 19, 19, true));
    sc.steps.push_back(Card("DAY 30", 1.8f));
    sc.steps.push_back(Say("You eat standing up now, over the sink, so the plate can go straight back to studying."));
    sc.steps.push_back(Choice("A: Sit down and finish the plate", "B: Put it back in the cupboard", 19, 19, true));
    sc.steps.push_back(Say("You sat down. Something about sitting down for a meal felt like being watched."));
    sc.steps.push_back(Study(3, 5, false, true, true));
    sc.steps.push_back(Card("DAY 33", 1.8f));
    sc.steps.push_back(Say("The teacher asks if you are sleeping enough. You say yes."));
    sc.steps.push_back(Choice("A: Tell the truth", "B: Say you are fine", 19, 19, true));
    sc.steps.push_back(Step{ ST_END, "", "", "", 26, 0, 0 });   // -> part2b (the machine phase)
    out.push_back(sc);

    // ============================================================ 6.1 THE CONFESSION
    sc = Scene(); sc.id = "confession"; sc.room = ROOM_HALL;
    sc.steps.push_back(Room(ROOM_HALL));
    sc.steps.push_back(Fade(1.0f, 1.0f));
    sc.steps.push_back(Fade(0.0f, 1.8f));
    sc.steps.push_back(Card("DAY 36", 2.0f));
    sc.steps.push_back(Say("A stairwell after dark. Your best friend is sitting on the step above you."));
    sc.steps.push_back(WalkTo(Vector3{ 0.00f, 0.0f, 1.70f }, "Sit down beside him"));
    sc.steps.push_back(Say("You tell him you want to die."));
    sc.steps.push_back(Wait(2.4f));
    sc.steps.push_back(Say("You say it flat. Quiet. The way you would say you are tired."));
    sc.steps.push_back(Wait(1.6f));
    sc.steps.push_back(Say("He does not know what to say. He is fifteen. He says he is sorry.", "FRIEND"));
    sc.steps.push_back(Say("He asks if you want him to tell someone. You say no.", "FRIEND"));

    sc.steps.push_back(Say("He asks what the tuition teacher is like. You tell him the timetable instead, all of it, from memory."));
    sc.steps.push_back(Say("Then he says he has to go home. He says it twice, the way people do when it is not true."));
    sc.steps.push_back(Wait(2.2f));
    sc.steps.push_back(Fade(1.0f, 2.6f));
    sc.steps.push_back(Step{ ST_END, "", "", "", 21, 0, 0 });   // -> day40
    out.push_back(sc);

    // ============================================================ 6.2 DAY 40 - THE FIRST FAIL
    sc = Scene(); sc.id = "day40"; sc.room = ROOM_STAFF;
    sc.steps.push_back(Room(ROOM_STAFF));
    sc.steps.push_back(Fade(0.0f, 1.6f));
    sc.steps.push_back(Card("DAY 40", 2.2f));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Say("The paper is put down in front of you. One red mark."));
    sc.steps.push_back(Marks(38, 62));
    sc.steps.push_back(Doodle(2, 0.26f));   // 10th grade!! in crayon, over the FAIL
    sc.steps.push_back(Card("FAIL", 3.2f));
    sc.steps.push_back(Say("For the first time in your life, on paper, you fail."));
    // Pillar 2: even the choice of whether to tell them is not his.
    sc.steps.push_back(Choice("A: Show them the paper", "B: Leave it in your bag", 21, 21, true));
    sc.steps.push_back(Room(ROOM_LIVING));
    sc.steps.push_back(Fade(1.0f, 1.2f));
    sc.steps.push_back(Fade(0.0f, 1.4f));
    sc.steps.push_back(Say("At home they shout. You hear it from a long way off."));
    sc.steps.push_back(Say("It does not frighten you anymore."));
    sc.steps.push_back(Say("The date is the only thing you still write neatly."));
    sc.steps.push_back(Wait(2.0f));
    sc.steps.push_back(Fade(1.0f, 2.4f));
    sc.steps.push_back(Step{ ST_END, "", "", "", 22, 0, 0 });   // -> day47
    out.push_back(sc);

    // ============================================================ 6.3 DAY 47 - THE ROOFTOP
    sc = Scene(); sc.id = "day47"; sc.room = ROOM_ROOFTOP;
    sc.steps.push_back(Room(ROOM_ROOFTOP));
    sc.steps.push_back(Fade(0.0f, 2.0f));
    sc.steps.push_back(Card("DAY 47", 2.4f));
    sc.steps.push_back(Say("The rooftop is empty. The sky is the colour of a switched-off screen."));
    sc.steps.push_back(WalkTo(Vector3{ 0.0f, 0.0f, -6.10f }, "Walk to the edge"));
    sc.steps.push_back(Say("The door to the roof was never locked. You checked weeks ago. You told yourself it was for the fresh air."));
    sc.steps.push_back(Say("Wind. The city below, muted, going on without you."));
    sc.steps.push_back(Wait(1.6f));
    sc.steps.push_back(Say("You think about your parents. You think about the lamp on your desk."));
    sc.steps.push_back(Say("You think that nobody ever asked, and the ones who did were talked over."));
    sc.steps.push_back(Say("The lamp will still be on when they find the desk. Somebody should switch it off. It will not be you."));
    sc.steps.push_back(Wait(3.0f));
    // The narration approaches the jump and CUTS MID-WORD. Nothing after this.
    sc.steps.push_back(Doodle(0, 0.24f));   // the smiling boy, on the rooftop
    sc.steps.push_back(Say("You take one step forward, and you jum-"));
    sc.steps.push_back(Step{ ST_CUT, "", "", "", 0, 0, 0 });
    sc.steps.push_back(Step{ ST_END, "", "", "", 23, 0, 0 });   // -> book
    out.push_back(sc);

    // ============================================================ 6.4 THE BOOK
    sc = Scene(); sc.id = "book"; sc.room = ROOM_TITLEDESK;
    sc.steps.push_back(Room(ROOM_TITLEDESK));
    sc.steps.push_back(Wait(4.0f));          // black. silence. hold.
    sc.steps.push_back(Step{ ST_BOOK, "", "", "", 0, 0, 0 });   // the book opens again
    sc.steps.push_back(Wait(1.2f));
    sc.steps.push_back(Step{ ST_TITLE, "", "", "", 0, 0, 0 });
    out.push_back(sc);

    // ============================================================ DAY 5-11 - THE SKIPPED DAYS
    // The canon says days get skipped. This is the week the game skips on
    // purpose: nothing happens, every night, except the desk.
    sc = Scene(); sc.id = "day5to11"; sc.room = ROOM_STUDY;
    sc.steps.push_back(Room(ROOM_STUDY));
    sc.steps.push_back(Fade(1.0f, 0.8f));
    sc.steps.push_back(Fade(0.0f, 1.6f));
    sc.steps.push_back(Card("DAY 5", 2.0f));
    sc.steps.push_back(Say("The schedule is taped to the wall now. Waking, school, desk, bed. Four lines, in that order."));
    sc.steps.push_back(Say("You underline the four lines twice. Underlining feels like work."));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Study(3, 2, false, false, false));
    sc.steps.push_back(Card("DAY 6", 1.8f));
    sc.steps.push_back(Say("At school the board looks sharper than usual. You copy it twice: once for the subject, once for you."));
    sc.steps.push_back(Card("DAY 7", 2.0f));
    sc.steps.push_back(Say("By DAY 7 the pages read like a letter from someone who is angry with you."));
    sc.steps.push_back(Study(3, 3, false, true, false));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Card("DAY 8", 1.8f));
    sc.steps.push_back(Say("Your head hurts in the morning now. It hurts in a shape, one small square, right behind the eyes. The shape of the lamp."));
    sc.steps.push_back(Card("DAY 9", 2.0f));
    sc.steps.push_back(Say("You forget to eat. Then you remember, and eat standing, and the bread tastes like nothing."));
    sc.steps.push_back(Say("The book is still there. The book is always there."));
    sc.steps.push_back(Study(3, 4, false, true, true));
    sc.steps.push_back(Card("DAY 10", 1.8f));
    // Day 10: the first one he catches. Up to here the shape was only ever in
    // the corner of his eye; tonight he looks straight at it, and it is a person
    // standing in his doorway. Then he looks up properly and there is nobody,
    // and he explains it to himself, and the explanation is the scary part.
    sc.steps.push_back(Say("There is someone standing in the corner behind the lamp."));
    sc.steps.push_back(Wait(1.6f));
    sc.steps.push_back(Say("You look up. The doorway is empty. The lamp has not moved."));
    sc.steps.push_back(Say("You decide it was the coat on the hook. You do not get up to check."));
    sc.steps.push_back(Say("Sleep arrives late and leaves early, like a guest who knows he is not welcome."));
    sc.steps.push_back(Study(4, 4, false, true, true));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Card("DAY 11", 2.0f));
    sc.steps.push_back(Say("Your mother says you have grown so disciplined. Your father says the school should see you now."));
    sc.steps.push_back(Say("DAY 11 ends the way every day ends now: with tomorrow already written on the card."));
    sc.steps.push_back(Wait(1.2f));
    sc.steps.push_back(Fade(1.0f, 2.0f));
    sc.steps.push_back(Step{ ST_END, "", "", "", 13, 0, 0 });   // -> day12
    out.push_back(sc);

    // ============================================================ DAY 3 MORNING - SCHOOL, AS PROMISED
    // Canon: he faints on day 2, tells no one, and goes back to school on
    // day 3 "if nothing happens today". This is that day, in between the
    // rest that was not rest.
    sc = Scene(); sc.id = "day3_school"; sc.room = ROOM_CLASSROOM;
    sc.steps.push_back(Room(ROOM_CLASSROOM));
    sc.steps.push_back(Fade(1.0f, 0.8f));
    sc.steps.push_back(Fade(0.0f, 1.4f));
    sc.steps.push_back(Card("DAY 3", 1.8f));
    sc.steps.push_back(Say("School, as promised. You sit very still, in case stillness is what fainting people do not do."));
    sc.steps.push_back(Say("The board is full of today's board, not yesterday's. Nobody looks at you twice."));
    sc.steps.push_back(Say("At lunch you sleep on your arms for nine minutes and wake up sure it was nine hours."));
    sc.steps.push_back(Study(3, 1, true, false, false));
    sc.steps.push_back(Wait(1.4f));
    sc.steps.push_back(Say("You are careful on the stairs, holding the rail, in case the floor does the thing it did yesterday."));
    sc.steps.push_back(Fade(1.0f, 1.6f));
    sc.steps.push_back(Step{ ST_END, "", "", "", 11, 0, 0 });   // -> day3 (evening)
    out.push_back(sc);

    // ============================================================ PART 2B - THE MACHINE PHASE
    // Days 34 and 35: after the forced choices, before the stairwell. No
    // choices here on purpose - the house has already won; there is nothing
    // left to decide.
    sc = Scene(); sc.id = "part2b"; sc.room = ROOM_STUDY;
    sc.steps.push_back(Room(ROOM_STUDY));
    sc.steps.push_back(Fade(1.0f, 0.6f));
    sc.steps.push_back(Fade(0.0f, 2.0f));
    sc.steps.push_back(Card("DAY 34", 1.8f));
    sc.steps.push_back(Say("The lamp stays on so long now that the wall behind the desk has a bright rectangle printed on it."));
    sc.steps.push_back(Say("You touch it with your hand. The paint is warm."));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Study(4, 5, false, true, true));
    sc.steps.push_back(Choice("A: Open the window", "B: Leave it shut", 26, 26, true));
    sc.steps.push_back(Say("You opened it. The air came in and the room got colder and you closed it again yourself."));
    sc.steps.push_back(Card("DAY 35", 1.8f));
    sc.steps.push_back(Say("Your mother knocks. You say studying. Through the door that is the only word she hears, so it is the only word you say."));
    sc.steps.push_back(Say("At night the fridge hums in the kitchen and you know every song it knows."));
    // Pillar 2 through an ordinary moment: this override has no plot importance
    // at all, which is exactly why it belongs here. By Part 2 even dinner is
    // decided by the house.
    sc.steps.push_back(Choice("A: Go and eat something", "B: Stay at the desk", 26, 26, true));
    sc.steps.push_back(Study(4, 5, false, true, true));
    sc.steps.push_back(Say("Tomorrow there is a stairwell, and a friend, and a thing you have been carrying that is too heavy to keep carrying."));
    sc.steps.push_back(Wait(1.4f));
    sc.steps.push_back(Fade(1.0f, 2.2f));
    sc.steps.push_back(Step{ ST_END, "", "", "", 20, 0, 0 });   // -> confession
    out.push_back(sc);

    // ============================================================ DAY 1 NIGHT - THE TIMETABLE IS BORN
    // The evening of the first crying. Nobody intervenes, so the machine
    // starts on its own.
    sc = Scene(); sc.id = "day1_night"; sc.room = ROOM_STUDY;
    sc.steps.push_back(Room(ROOM_STUDY));
    sc.steps.push_back(Fade(1.0f, 0.8f));
    sc.steps.push_back(Fade(0.0f, 1.4f));
    sc.steps.push_back(Say("The crying stops on its own, the way rain does. Nobody came in. The house was quiet about it."));
    sc.steps.push_back(Say("So you dry your face on your sleeve, and you sit back down, and you open the book where you left it."));
    sc.steps.push_back(Inspect());
    sc.steps.push_back(Study(3, 2, false, false, false));
    sc.steps.push_back(Say("You do not feel sad. You feel scheduled."));
    sc.steps.push_back(Wait(1.2f));
    sc.steps.push_back(Fade(1.0f, 1.8f));
    sc.steps.push_back(Step{ ST_END, "", "", "", 10, 0, 0 });   // -> day2
    out.push_back(sc);

    // Section 6.4 of the spec is explicit: "No body. No impact. No sound of
    // anything. The cut IS the ending. Do not show or imply anything after the
    // cut." An aftermath rooftop beat was tried here and removed - the silence
    // is the author's instruction, not a placeholder.
}
