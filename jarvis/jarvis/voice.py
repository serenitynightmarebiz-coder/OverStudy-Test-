"""Voice: text-to-speech, speech-to-text and a wake-word loop, via Termux:API."""

from __future__ import annotations

import json
import re
import time

from . import shims, ui
from .config import Config


def clean_for_speech(text: str) -> str:
    """Strip markdown, code and emoji so TTS does not read punctuation aloud."""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[*_#>|]+", " ", text)
    text = re.sub(r"https?://\S+", "link", text)
    text = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


class Voice:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.enabled = cfg.voice_output and shims.has("termux-tts-speak")
        self.last_spoken = 0.0

    # ------------------------------------------------------------------ output
    def speak(self, text: str, blocking: bool = True) -> bool:
        if not self.enabled:
            return False
        phrase = clean_for_speech(text)
        if not phrase:
            return False
        if len(phrase) > 700:
            cut = phrase[:700].rsplit(". ", 1)[0]
            phrase = (cut or phrase[:700]) + "."
        args = ["-r", "1.0"]
        if self.cfg.tts_engine:
            args = ["-e", self.cfg.tts_engine, *args]
        args.append(phrase)
        if blocking:
            rc, _, err = shims.run(["termux-tts-speak", *args], timeout=180)
            self.last_spoken = time.time()
            if rc != 0 and err:
                ui.warn(f"TTS failed: {err.strip()}")
            return rc == 0
        import subprocess

        subprocess.Popen(["termux-tts-speak", *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.last_spoken = time.time()
        return True

    def engines(self) -> list[str]:
        ok, data, _ = shims.termux_json("termux-tts-engines")
        if ok and isinstance(data, list):
            return [e.get("name", "") for e in data if e.get("name")]
        return []

    # ------------------------------------------------------------------- input
    def listen(self, language: str = "en-US", prompt: str = "") -> str:
        """One utterance. termux-speech-to-text shows its own listening dialog."""
        if shims.has("termux-toast") and prompt:
            shims.run(["termux-toast", "-g", "middle", prompt[:120]])
        ok, data, err = shims.termux_json("termux-speech-to-text", "-l", language, timeout=90)
        if not ok:
            ui.warn(f"speech-to-text failed: {err}")
            return ""
        if isinstance(data, dict):
            return str(data.get("text", "")).strip()
        if isinstance(data, str):
            return data.strip()
        return ""

    # -------------------------------------------------------------- wake word
    def wait_for_wake_word(self, language: str = "en-US") -> str:
        """Block until the wake word is heard; return the request that followed it."""
        word = self.cfg.wake_word.lower().strip()
        ui.info(f'listening for the wake word "{word}" — say "{word}, what is my battery level"')
        while True:
            heard = self.listen(language).lower()
            if not heard:
                time.sleep(0.5)
                continue
            if word in heard:
                request = heard.split(word, 1)[1].strip(" ,.:;!?")
                return request or ""
            ui.info(f'heard "{heard[:60]}" — not addressed to me')

    def converse(self, agent, language: str = "en-US") -> None:
        """Hands-free loop: wake word → answer → speak → listen again."""
        ui.ok("Voice mode. Say the wake word to begin; Ctrl-C to stop.")
        while True:
            try:
                request = self.wait_for_wake_word(language)
                if not request:
                    self.speak("Yes, sir?")
                    request = self.listen(language)
                    if not request:
                        continue
                ui.jarvis(f"{ui.dim('(heard)')} {request}")
                answer = agent.ask(request)
                print(f"{ui.gold('JARVIS')} {ui.dim('›')} {answer}")
                self.speak(answer)
            except KeyboardInterrupt:
                self.speak("Standing by.")
                ui.info("voice mode stopped")
                return


def stt_available() -> bool:
    return shims.has("termux-speech-to-text")


def describe_devices() -> str:
    status = {
        "tts": "ok" if shims.has("termux-tts-speak") else "missing",
        "stt": "ok" if stt_available() else "missing",
        "toast": "ok" if shims.has("termux-toast") else "missing",
    }
    return json.dumps(status)
