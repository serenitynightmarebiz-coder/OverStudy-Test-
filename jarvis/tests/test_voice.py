"""Voice layer tests: speech cleanup, TTS invocation, wake word, hands-free loop."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jarvis import shims  # noqa: E402
from jarvis.config import Config  # noqa: E402
from jarvis.mockdevice import calls, reset  # noqa: E402
from jarvis.voice import Voice, clean_for_speech  # noqa: E402

shims.MOCK = True


class TestSpeechCleanup(unittest.TestCase):
    def test_strips_markdown_and_urls(self):
        text = "**Done**, sir. See [the docs](https://x.dev/a) and `code`."
        out = clean_for_speech(text)
        self.assertNotIn("*", out)
        self.assertNotIn("http", out)
        self.assertNotIn("`", out)
        self.assertIn("Done", out)
        self.assertIn("the docs", out)

    def test_strips_code_blocks_and_emoji(self):
        out = clean_for_speech("```\nprint(1)\n```\nAll good 🔥👍")
        self.assertNotIn("print", out)
        self.assertNotIn("🔥", out)
        self.assertIn("All good", out)

    def test_empty_input(self):
        self.assertEqual(clean_for_speech(""), "")


class TestVoice(unittest.TestCase):
    def setUp(self):
        reset()
        self.cfg = Config()
        self.cfg.voice_output = True
        self.voice = Voice(self.cfg)

    def test_speak_calls_termux_tts(self):
        self.assertTrue(self.voice.speak("At once, sir."))
        cmds = [c[0] for c in calls()]
        self.assertTrue(any("termux-tts-speak" in c for c in cmds))

    def test_long_text_is_truncated_for_tts(self):
        self.voice.speak("word " * 400)
        spoken = [c for c in calls() if "termux-tts-speak" in c[0]][-1]
        self.assertLess(len(spoken[-1]), 760)

    def test_speak_disabled_returns_false(self):
        silent = Voice(Config())
        silent.enabled = False
        self.assertFalse(silent.speak("nothing"))

    def test_wake_word_extracts_request(self):
        heard = iter(["background chatter", "jarvis, what is my battery"])
        self.voice.listen = lambda *a, **k: next(heard)  # type: ignore[assignment]
        self.assertEqual(self.voice.wait_for_wake_word(), "what is my battery")

    def test_wake_word_without_request(self):
        self.voice.listen = lambda *a, **k: "hey jarvis"  # type: ignore[assignment]
        self.assertEqual(self.voice.wait_for_wake_word(), "")

    def test_converse_one_turn_then_stop(self):
        class FakeAgent:
            def __init__(self):
                self.asked = []

            def ask(self, text):
                self.asked.append(text)
                return "Battery at 76%, sir."

        agent = FakeAgent()
        answers = iter(["jarvis, battery"])
        self.voice.listen = lambda *a, **k: next(answers)  # type: ignore[assignment]

        def boom():
            raise KeyboardInterrupt

        spoken = []
        self.voice.speak = lambda text, blocking=True: spoken.append(text) or True  # type: ignore[assignment]
        self.voice.wait_for_wake_word = lambda *a, **k: "battery"  # type: ignore[assignment]

        original = self.voice.converse

        # Run exactly one iteration by making the second listen call raise.
        def listen_then_interrupt(*a, **k):
            raise KeyboardInterrupt

        self.voice.listen = listen_then_interrupt  # type: ignore[assignment]
        self.voice.converse(agent)
        self.assertEqual(agent.asked, ["battery"])
        self.assertIn("76", spoken[0])

    def test_converse_stops_cleanly(self):
        class FakeAgent:
            def ask(self, text):
                raise KeyboardInterrupt

        self.voice.wait_for_wake_word = lambda *a, **k: "do something"  # type: ignore[assignment]
        self.voice.speak = lambda *a, **k: True  # type: ignore[assignment]
        self.voice.converse(FakeAgent())  # must not raise


if __name__ == "__main__":
    unittest.main()
