"""OS and environment detection for platform-specific behavior."""

import os
import platform as _platform


def is_wsl() -> bool:
    """Detect WSL1 or WSL2 by checking /proc/sys/kernel/osrelease."""
    try:
        with open("/proc/sys/kernel/osrelease", "r") as f:
            return "microsoft" in f.read().lower()
    except (FileNotFoundError, PermissionError):
        return False


def has_display() -> bool:
    """Check if a graphical display is available (X11 or Wayland)."""
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def get_platform() -> str:
    """Return platform identifier: 'wsl', 'linux', 'windows', or 'darwin'."""
    if is_wsl():
        return "wsl"
    system = _platform.system()
    if system == "Windows":
        return "windows"
    if system == "Darwin":
        return "darwin"
    return "linux"
