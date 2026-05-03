# Pomodoro Timer

Cross-platform Pomodoro Technique timer with system tray integration and non-intrusive desktop notifications. Runs silently in the background — notifications appear as toasts without stealing focus.

## Installation

### Recommended: virtual environment

```bash
# Debian/Ubuntu prerequisite
sudo apt install python3.12-venv

# Create and activate venv
python3 -m venv .venv
.venv/bin/pip install pystray pillow plyer

# Run
.venv/bin/python main.py
```

### Alternative: system-wide install

```bash
pip install pystray pillow plyer
# or
pip install -e .
```

## Usage

```bash
python main.py                  # Start with defaults (25/5/15 min)
python main.py --work 30        # 30 min work sessions
python main.py --short-break 3  # 3 min short breaks
python main.py --no-tray        # Force terminal mode (headless/SSH)
pomodoro                        # If installed via pip
```

Default cycle: 25 min work → 5 min short break → repeat 4× → 15 min long break.

### Controls

| Context | Pause/Resume | Reset | Quit |
|---------|-------------|-------|------|
| System tray | Right-click → Start/Pause | Right-click → Reset | Right-click → Quit |
| Terminal (CLI) | `p` | `r` | `q` |

### Configuration

CLI arguments override saved config. Persistent config is stored at:

- Linux: `~/.config/pomodoro/config.json`
- macOS: `~/Library/Application Support/pomodoro/config.json`
- Windows: `%APPDATA%/pomodoro/config.json`

```json
{
  "work_duration": 25,
  "short_break_duration": 5,
  "long_break_duration": 15,
  "cycles_before_long_break": 4,
  "auto_start_breaks": true,
  "auto_start_work": false,
  "notification_sound": true
}
```

## Platform Notes

| Platform | Tray Icon | Notifications |
|----------|-----------|---------------|
| Native Linux | GTK/Qt tray | `notify-send` (D-Bus fallback) |
| WSL2 | CLI mode (auto-detected) | `notify-send` → PowerShell balloon fallback |
| Native Windows | Windows tray | WinRT toast |
| macOS | Menu bar | Notification Center |

WSLg (Weston compositor) does not support the XEmbed system tray protocol, so WSL always uses terminal mode. On headless systems or SSH sessions, the tool also falls back to terminal mode.
