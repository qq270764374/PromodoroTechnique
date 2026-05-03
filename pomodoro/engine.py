"""Timer state machine: state transitions, tick loop, sleep detection, observer events."""

import time
from collections import defaultdict
from dataclasses import dataclass
from enum import Enum, auto
from typing import Callable

from .config import PomodoroConfig


class TimerState(Enum):
    IDLE = auto()
    WORK = auto()
    SHORT_BREAK = auto()
    LONG_BREAK = auto()
    PAUSED = auto()


EVENT_TICK = "tick"
EVENT_STATE_CHANGE = "state_change"
EVENT_SESSION_START = "session_start"
EVENT_SESSION_END = "session_end"
EVENT_NOTIFICATION = "notification"
EVENT_SLEEP_DETECTED = "sleep_detected"

SLEEP_THRESHOLD = 3.0  # seconds — tick gap larger than this = sleep


@dataclass
class NotificationEvent:
    kind: str  # "work_complete", "break_complete"


class PomodoroEngine:
    def __init__(self, config: PomodoroConfig):
        self.config = config
        self.state: TimerState = TimerState.IDLE
        self.cycle_count: int = 0
        self._start_time: float | None = None
        self._paused_remaining: float | None = None
        self._paused_state: TimerState | None = None
        self._last_tick_time: float = time.monotonic()
        self._listeners: dict[str, list[Callable]] = defaultdict(list)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def current_duration(self) -> float:
        """Duration of the current (or last active) phase in seconds."""
        durations = {
            TimerState.WORK: self.config.work_duration * 60,
            TimerState.SHORT_BREAK: self.config.short_break_duration * 60,
            TimerState.LONG_BREAK: self.config.long_break_duration * 60,
        }
        return durations.get(self.state, self.config.work_duration * 60)

    @property
    def remaining(self) -> float:
        """Remaining seconds in the current phase."""
        if self.state == TimerState.PAUSED:
            return self._paused_remaining or 0.0
        if self.state == TimerState.IDLE:
            return 0.0
        if self._start_time is None:
            return float(self.current_duration)
        elapsed = time.monotonic() - self._start_time
        return max(0.0, self.current_duration - elapsed)

    def start(self) -> None:
        if self.state == TimerState.IDLE:
            self.state = TimerState.WORK
            self._start_time = time.monotonic()
            self._emit(EVENT_SESSION_START, state=self.state)
            self._emit(EVENT_STATE_CHANGE, state=self.state)
        elif self.state == TimerState.PAUSED and self._paused_state is not None:
            duration = self._duration_for(self._paused_state)
            self.state = self._paused_state
            self._start_time = time.monotonic() - (duration - (self._paused_remaining or 0))
            self._paused_remaining = None
            self._paused_state = None
            self._emit(EVENT_STATE_CHANGE, state=self.state)

    def pause(self) -> None:
        if self.state in (TimerState.WORK, TimerState.SHORT_BREAK, TimerState.LONG_BREAK):
            self._paused_remaining = self.remaining
            self._paused_state = self.state
            self.state = TimerState.PAUSED
            self._emit(EVENT_STATE_CHANGE, state=self.state)

    def toggle_pause(self) -> None:
        if self.state == TimerState.IDLE:
            self.start()
        elif self.state == TimerState.PAUSED:
            self.start()
        else:
            self.pause()

    def reset(self) -> None:
        self.state = TimerState.IDLE
        self._start_time = None
        self._paused_remaining = None
        self._paused_state = None
        self.cycle_count = 0
        self._emit(EVENT_STATE_CHANGE, state=self.state)

    def on(self, event: str, callback: Callable) -> None:
        self._listeners[event].append(callback)

    def tick(self) -> float:
        """Called every ~1s. Returns remaining seconds. Drives state transitions."""
        now = time.monotonic()
        gap = now - self._last_tick_time
        self._last_tick_time = now

        if gap > SLEEP_THRESHOLD and self.state not in (TimerState.IDLE,):
            self._emit(EVENT_SLEEP_DETECTED, gap_seconds=gap - 1.0)

        if self.state in (TimerState.WORK, TimerState.SHORT_BREAK, TimerState.LONG_BREAK):
            if self.remaining <= 0:
                self._advance_phase()

        remaining = self.remaining
        self._emit(EVENT_TICK, remaining=remaining, state=self.state)
        return remaining

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _advance_phase(self) -> None:
        if self.state == TimerState.WORK:
            self.cycle_count += 1
            if self.cycle_count >= self.config.cycles_before_long_break:
                next_state = TimerState.LONG_BREAK
                self.cycle_count = 0
            else:
                next_state = TimerState.SHORT_BREAK
            self.state = next_state
            self._start_time = time.monotonic()
            self._emit(EVENT_NOTIFICATION, notification_event=NotificationEvent(kind="work_complete"))
            self._emit(EVENT_STATE_CHANGE, state=self.state)
        elif self.state in (TimerState.SHORT_BREAK, TimerState.LONG_BREAK):
            self.state = TimerState.IDLE
            self._start_time = None
            self._emit(EVENT_NOTIFICATION, notification_event=NotificationEvent(kind="break_complete"))
            self._emit(EVENT_STATE_CHANGE, state=self.state)

    def _duration_for(self, state: TimerState) -> float:
        durations = {
            TimerState.WORK: self.config.work_duration * 60,
            TimerState.SHORT_BREAK: self.config.short_break_duration * 60,
            TimerState.LONG_BREAK: self.config.long_break_duration * 60,
        }
        return durations.get(state, self.config.work_duration * 60)

    def _emit(self, event: str, **kwargs: object) -> None:
        for cb in self._listeners.get(event, []):
            try:
                cb(**kwargs)
            except Exception:
                pass
