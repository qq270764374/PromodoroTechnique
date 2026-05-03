"""Configuration management: dataclass model, JSON persistence, CLI parsing."""

import argparse
import json
import os
import sys
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any


def _config_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")
        return Path(base) / "pomodoro"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "pomodoro"
    xdg = os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))
    return Path(xdg) / "pomodoro"


CONFIG_PATH = _config_dir() / "config.json"


@dataclass
class PomodoroConfig:
    work_duration: int = 25
    short_break_duration: int = 5
    long_break_duration: int = 15
    cycles_before_long_break: int = 4
    auto_start_breaks: bool = True
    auto_start_work: bool = False
    notification_sound: bool = True

    @classmethod
    def load(cls, path: Path | None = None) -> "PomodoroConfig":
        """Load config from JSON file, falling back to defaults."""
        path = path or CONFIG_PATH
        values: dict[str, Any] = {}
        try:
            if path.exists():
                data = json.loads(path.read_text())
                valid_keys = {f.name for f in fields(cls)}
                values = {k: v for k, v in data.items() if k in valid_keys}
        except (json.JSONDecodeError, OSError):
            pass
        return cls(**values)

    def save(self, path: Path | None = None) -> None:
        """Persist current config as JSON (atomic write)."""
        path = path or CONFIG_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {f.name: getattr(self, f.name) for f in fields(self)}
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2))
        tmp.replace(path)

    def apply_args(self, args: argparse.Namespace) -> None:
        """Override fields from parsed CLI arguments (non-None values only)."""
        for f in fields(self):
            val = getattr(args, f.name, None)
            if val is not None:
                setattr(self, f.name, val)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Pomodoro Technique Timer")
    p.add_argument("--work", type=int, dest="work_duration", help="Work duration in minutes")
    p.add_argument("--short-break", type=int, dest="short_break_duration", help="Short break in minutes")
    p.add_argument("--long-break", type=int, dest="long_break_duration", help="Long break in minutes")
    p.add_argument("--cycles", type=int, dest="cycles_before_long_break",
                   help="Work cycles before a long break")
    p.add_argument("--no-tray", action="store_true", help="Force CLI mode (no system tray)")
    p.add_argument("--no-sound", action="store_false", dest="notification_sound",
                   help="Disable notification sounds")
    p.add_argument("--config", type=Path, help="Path to config file")
    p.add_argument("--status", action="store_true",
                   help="Print current timer state and exit (not yet implemented)")
    return p.parse_args(argv)
