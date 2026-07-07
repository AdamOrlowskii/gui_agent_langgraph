from __future__ import annotations

import platform


def get_active_window_title() -> str | None:
    """
    Returns the current foreground window title on Windows.
    Returns None on failure or unsupported OS.
    """
    if platform.system().lower() != "windows":
        return None

    try:
        import ctypes

        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None

        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return None

        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        title = buffer.value.strip()
        return title or None
    except Exception:
        return None
