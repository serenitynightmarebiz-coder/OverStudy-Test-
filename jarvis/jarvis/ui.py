"""Terminal presentation. Light ANSI, no dependencies, degrades when piped."""

from __future__ import annotations

import os
import shutil
import sys
import threading
import time

ENABLED = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def _c(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if ENABLED else text


def cyan(t: str) -> str:
    return _c("36", t)


def gold(t: str) -> str:
    return _c("33", t)


def dim(t: str) -> str:
    return _c("2", t)


def red(t: str) -> str:
    return _c("31", t)


def green(t: str) -> str:
    return _c("32", t)


def bold(t: str) -> str:
    return _c("1", t)


def width() -> int:
    return shutil.get_terminal_size((80, 24)).columns


RULE = "─"


def banner(model: str, provider: str, voice: bool) -> None:
    w = min(width(), 64)
    print()
    print(gold("  ╔" + "═" * (w - 4) + "╗"))
    title = "J.A.R.V.I.S."
    sub = f"{provider} · {model}"
    pad = w - 4 - len(title) - 10
    print(gold("  ║") + bold(f"  {title}") + " " * max(1, pad) + gold(" ║"))
    print(gold("  ║") + dim(f"  {sub[: w - 6]}".ljust(w - 4)) + gold(" ║"))
    print(gold("  ║") + dim(f"  Just A Rather Very Intelligent System".ljust(w - 4)) + gold("  ║"))
    if voice:
        print(gold("  ║") + dim("  voice: on".ljust(w - 4)) + gold("  ║"))
    print(gold("  ╚" + "═" * (w - 4) + "╝"))
    print(dim("  /help for commands · Ctrl-C to interrupt · /quit to exit"))
    print()


def jarvis(text: str) -> None:
    print(f"{gold('JARVIS')} {dim('›')} {text}")


def user_prompt() -> str:
    return f"\n{cyan('you')} {dim('›')} "


def tool_line(name: str, preview: str = "") -> None:
    tail = f" {dim(preview)}" if preview else ""
    print(dim(f"  ⚙ {name}") + tail)


def warn(text: str) -> None:
    print(red(f"  ! {text}"))


def info(text: str) -> None:
    print(dim(f"  · {text}"))


def ok(text: str) -> None:
    print(green(f"  ✓ {text}"))


class Spinner:
    """Tiny thinking indicator; silent when not a TTY."""

    FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

    def __init__(self, label: str = "thinking"):
        self.label = label
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def __enter__(self):
        if not ENABLED:
            return self
        self._thread = threading.Thread(target=self._spin, daemon=True)
        self._thread.start()
        return self

    def _spin(self) -> None:
        i = 0
        while not self._stop.is_set():
            frame = self.FRAMES[i % len(self.FRAMES)]
            sys.stdout.write(f"\r  {dim(frame)} {dim(self.label)}  ")
            sys.stdout.flush()
            i += 1
            time.sleep(0.08)

    def __exit__(self, *exc):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=0.3)
        if ENABLED:
            sys.stdout.write("\r" + " " * (len(self.label) + 8) + "\r")
            sys.stdout.flush()


def wrap(text: str, indent: int = 9) -> str:
    """Soft-wrap long replies for narrow phone terminals."""
    import textwrap

    w = max(40, width() - indent)
    out = []
    for para in text.split("\n"):
        out.extend(textwrap.wrap(para, w) or [""])
    return ("\n" + " " * indent).join(out)
