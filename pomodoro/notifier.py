"""Cross-platform desktop notification dispatcher.

All paths use non-modal, non-focus-stealing notification mechanisms.
"""

import re
import shutil
import subprocess
import sys

from .platform import get_platform

APP_NAME = "Pomodoro"


def notify(title: str, message: str) -> None:
    plat = get_platform()
    try:
        if plat == "wsl":
            _notify_wsl(title, message)
        elif plat == "linux":
            _notify_linux(title, message)
        elif plat == "windows":
            _notify_windows(title, message)
        elif plat == "darwin":
            _notify_macos(title, message)
    except Exception:
        pass  # Never crash the timer loop for a notification failure


# ---------------------------------------------------------------------------
# WSL2: PowerShell NotifyIcon balloon tip  (non-modal, no focus-steal)
# ---------------------------------------------------------------------------

def _escape_ps(s: str) -> str:
    """Escape a string for use inside a PowerShell double-quoted string."""
    return s.replace("`", "``").replace("$", "`$").replace('"', '`"').replace("\\", "\\\\")


def _notify_wsl(title: str, message: str) -> None:
    # If notify-send is available (WSLg), prefer it — it integrates with Windows Action Center
    if shutil.which("notify-send"):
        _notify_linux(title, message)
        return

    ps_code = (
        'Add-Type -AssemblyName System.Windows.Forms;'
        '$n=New-Object System.Windows.Forms.NotifyIcon;'
        f'$n.BalloonTipTitle="{_escape_ps(title)}";'
        f'$n.BalloonTipText="{_escape_ps(message)}";'
        '$n.Visible=$true;'
        '$n.ShowBalloonTip(10000);'
        'Start-Sleep 5;'
        '$n.Dispose()'
    )
    try:
        subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-Command", ps_code],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        pass


# ---------------------------------------------------------------------------
# Native Linux: notify-send → D-Bus fallback
# ---------------------------------------------------------------------------

def _notify_linux(title: str, message: str) -> None:
    if shutil.which("notify-send"):
        subprocess.Popen(
            ["notify-send", "--app-name", APP_NAME,
             "--urgency", "normal", "--expire-time", "5000",
             title, message],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return

    # Direct D-Bus call as fallback
    try:
        subprocess.Popen(
            ["dbus-send", "--session",
             "--dest=org.freedesktop.Notifications",
             "--type=method_call", "--print-reply",
             "/org/freedesktop/Notifications",
             "org.freedesktop.Notifications.Notify",
             f"string:{APP_NAME}", "uint32:0", "string:",
             f"string:{title}", f"string:{message}",
             "array:string:", "dict:dict:", "int32:5000"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Native Windows: plyer WinRT toast → PowerShell balloon fallback
# ---------------------------------------------------------------------------

def _notify_windows(title: str, message: str) -> None:
    try:
        from plyer import notification
        notification.notify(
            title=title,
            message=message,
            app_name=APP_NAME,
            timeout=5,
            toast=True,
        )
    except Exception:
        # Fall back to the PowerShell technique
        ps_code = (
            'Add-Type -AssemblyName System.Windows.Forms;'
            '$n=New-Object System.Windows.Forms.NotifyIcon;'
            f'$n.BalloonTipTitle="{_escape_ps(title)}";'
            f'$n.BalloonTipText="{_escape_ps(message)}";'
            '$n.Visible=$true;'
            '$n.ShowBalloonTip(10000);'
            'Start-Sleep 5;'
            '$n.Dispose()'
        )
        subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-Command", ps_code],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


# ---------------------------------------------------------------------------
# macOS: plyer Notification Center → osascript fallback
# ---------------------------------------------------------------------------

def _notify_macos(title: str, message: str) -> None:
    try:
        from plyer import notification
        notification.notify(
            title=title,
            message=message,
            app_name=APP_NAME,
            timeout=5,
        )
    except Exception:
        subprocess.Popen(
            ["osascript", "-e",
             f'display notification "{message}" with title "{title}"'],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
