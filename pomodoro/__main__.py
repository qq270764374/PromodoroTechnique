"""Entry point: wires engine → notifier → tray/cli, runs the main tick loop."""

from __future__ import annotations

import sys
import time

from ._single_instance import acquire_lock, release_lock
from .cli import CliMode
from .config import PomodoroConfig, parse_args
from .engine import (
    EVENT_NOTIFICATION,
    EVENT_SLEEP_DETECTED,
    EVENT_STATE_CHANGE,
    EVENT_TICK,
    PomodoroEngine,
    TimerState,
)
from .notifier import notify
from .tray import TrayManager

TICK_INTERVAL = 0.25  # seconds


def main() -> None:
    args = parse_args()

    # Config
    config = PomodoroConfig.load(args.config)
    config.apply_args(args)

    # Single instance
    lock = acquire_lock()
    if lock is None:
        print("Pomodoro is already running.", file=sys.stderr)
        sys.exit(1)

    engine = PomodoroEngine(config)

    # --- Quit handling ---
    quit_flag = False

    def do_quit():
        nonlocal quit_flag
        quit_flag = True

    # --- Display: try tray, fallback to CLI ---
    cli: CliMode | None = None
    tray_active = False

    if not args.no_tray:
        tray = TrayManager(engine)
        tray_active = tray.start(on_quit=do_quit)

    if not tray_active:
        cli = CliMode(engine)
        cli.start()

    # --- Wire engine events ---

    def on_notification(notification_event, **kw):
        if notification_event.kind == "work_complete":
            notify("Work Complete!", "Time for a break — great focus session!")
        elif notification_event.kind == "break_complete":
            notify("Break Over", "Ready to start the next focus session.")

    def on_tick(remaining, state, **kw):
        if tray_active:
            tray.update(state, remaining)
        if cli:
            cli.redraw(state, remaining)

    def on_sleep(gap_seconds, **kw):
        engine.pause()
        notify("System Sleep Detected", f"Timer paused. Missed {gap_seconds:.0f}s — press Start to resume.")

    engine.on(EVENT_NOTIFICATION, on_notification)
    engine.on(EVENT_TICK, on_tick)
    engine.on(EVENT_SLEEP_DETECTED, on_sleep)

    # --- Print startup info ---
    print(f"Pomodoro started — {config.work_duration}min work / "
          f"{config.short_break_duration}min short break / "
          f"{config.long_break_duration}min long break")
    if not tray_active:
        print("[p] pause/resume  [r] reset  [q] quit")

    # --- Main loop ---
    try:
        while not quit_flag:
            time.sleep(TICK_INTERVAL)
            engine.tick()
    except KeyboardInterrupt:
        pass
    finally:
        if tray_active:
            tray.stop()
        release_lock(lock)
        if cli:
            cli.stop()
        print("\nPomodoro stopped.")


if __name__ == "__main__":
    main()
