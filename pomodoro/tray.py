"""System tray icon using pystray + Pillow.

Provides a color-coded tray icon with remaining minutes, a right-click menu
(Start/Pause, Reset, Quit), and a tooltip showing MM:SS [STATE].
"""

from __future__ import annotations

import threading
from typing import Callable

from PIL import Image, ImageDraw

from .engine import TimerState
from .platform import has_display, is_wsl

# Color palette for tray icon
COLORS = {
    TimerState.WORK: (231, 76, 60),         # red
    TimerState.SHORT_BREAK: (46, 204, 113), # green
    TimerState.LONG_BREAK: (52, 152, 219),  # blue
    TimerState.PAUSED: (243, 156, 18),      # orange
    TimerState.IDLE: (149, 165, 166),       # gray
}

ICON_SIZE = 64


def _generate_icon(minutes: int, state: TimerState) -> Image.Image:
    """Draw a 64×64 circle with state color and minute number in the center."""
    img = Image.new("RGBA", (ICON_SIZE, ICON_SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    color = COLORS.get(state, COLORS[TimerState.IDLE])

    margin = 2
    draw.ellipse([margin, margin, ICON_SIZE - margin, ICON_SIZE - margin], fill=color)

    if state != TimerState.IDLE:
        text = str(minutes)
        bbox = draw.textbbox((0, 0), text)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x = (ICON_SIZE - tw) // 2
        y = (ICON_SIZE - th) // 2 - 1
        draw.text((x, y), text, fill=(255, 255, 255))

    return img


class TrayManager:
    def __init__(self, engine):
        self._engine = engine
        self._icon = None
        self._thread = None
        self._on_quit: Callable[[], None] | None = None

    def start(self, on_quit: Callable[[], None] | None = None) -> bool:
        """Launch the tray icon. Returns True on success, False if unavailable."""
        # WSLg (Weston compositor) has no system tray implementation.
        # pystray's XEmbed backend cannot dock — fall through to CLI mode.
        if is_wsl():
            return False

        if not has_display():
            return False

        self._on_quit = on_quit

        try:
            import pystray
        except ImportError:
            return False

        icon_img = _generate_icon(0, TimerState.IDLE)

        menu = pystray.Menu(
            pystray.MenuItem("Start / Pause", self._on_toggle, default=True),
            pystray.MenuItem("Reset", self._on_reset),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", self._on_quit_menu),
        )

        self._icon = pystray.Icon(
            "pomodoro", icon_img, "Pomodoro Timer", menu
        )

        self._thread = threading.Thread(target=self._icon.run, daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        if self._icon is not None:
            try:
                self._icon.stop()
            except Exception:
                pass

    def update(self, state: TimerState, remaining_seconds: float) -> None:
        if self._icon is None:
            return
        mins = int(remaining_seconds // 60)
        secs = int(remaining_seconds % 60)
        try:
            self._icon.title = f"Pomodoro: {mins:02d}:{secs:02d} [{state.name}]"
            self._icon.icon = _generate_icon(mins, state)
        except Exception:
            # Tray disconnected (e.g. compositor crash). Disable silently.
            self._icon = None

    # ---- menu callbacks ----

    def _on_toggle(self, icon, item):
        self._engine.toggle_pause()

    def _on_reset(self, icon, item):
        self._engine.reset()

    def _on_quit_menu(self, icon, item):
        if self._on_quit:
            self._on_quit()
        self.stop()
