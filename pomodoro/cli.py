"""Terminal fallback UI for headless/SSH sessions.

Displays an in-place-updating countdown line with keyboard shortcuts.
Non-blocking key reads: p = pause/resume, r = reset, q = quit.
"""

from __future__ import annotations

import os
import sys
import threading
import time
from typing import Callable

from .engine import TimerState, EVENT_NOTIFICATION, NotificationEvent

STATE_LABELS = {
    TimerState.IDLE: "IDLE",
    TimerState.WORK: "WORK",
    TimerState.SHORT_BREAK: "SHORT BREAK",
    TimerState.LONG_BREAK: "LONG BREAK",
    TimerState.PAUSED: "PAUSED",
}


def _read_key(timeout: float = 0.15) -> str | None:
    """Non-blocking single-character read. Returns None if no key pressed."""
    if not sys.stdin.isatty():
        return None

    if os.name == "nt":
        try:
            import msvcrt
            if msvcrt.kbhit():
                ch = msvcrt.getch()
                return ch.decode("utf-8", errors="replace").lower()
        except Exception:
            pass
        return None

    import select
    import termios
    import tty

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        r, _, _ = select.select([sys.stdin], [], [], timeout)
        if r:
            return sys.stdin.read(1).lower()
    except Exception:
        pass
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
    return None


class CliMode:
    def __init__(self, engine):
        self._engine = engine
        self._running = False
        self._last_message: str | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._running = True
        self._thread = threading.Thread(target=self._input_loop, daemon=True)
        self._thread.start()
        # Listen for notification events to print banner messages
        self._engine.on(EVENT_NOTIFICATION, self._on_notification)

    def stop(self) -> None:
        self._running = False
        # Restore terminal cursor
        sys.stderr.write("\n")
        sys.stderr.flush()

    def redraw(self, state: TimerState, remaining_seconds: float) -> None:
        mins = int(remaining_seconds // 60)
        secs = int(remaining_seconds % 60)
        label = STATE_LABELS.get(state, "?")
        cycle = self._engine.cycle_count + 1
        total_cycles = self._engine.config.cycles_before_long_break

        if state == TimerState.IDLE:
            action = "[p] start"
        elif state == TimerState.PAUSED:
            action = "[p] resume"
        else:
            action = "[p] pause"
        line = f"\r[{label}] {mins:02d}:{secs:02d} | Cycle {cycle}/{total_cycles} | {action} [r]eset [q]uit  "

        # If we printed a notification message, reprint it above the countdown
        if self._last_message:
            sys.stderr.write(f"\n{self._last_message}\n")
            self._last_message = None

        sys.stderr.write(line)
        sys.stderr.flush()

    # ------------------------------------------------------------------
    def _input_loop(self) -> None:
        while self._running:
            key = _read_key()
            if key == "p":
                self._engine.toggle_pause()
            elif key == "r":
                self._engine.reset()
            elif key == "q":
                self._engine.reset()
                self._running = False
                os._exit(0)
            time.sleep(0.15)

    def _on_notification(self, event: NotificationEvent, **kw) -> None:
        if event.kind == "work_complete":
            self._last_message = "*** WORK COMPLETE — Time for a break! ***"
        elif event.kind == "break_complete":
            self._last_message = "*** BREAK OVER — Ready to focus! ***"
