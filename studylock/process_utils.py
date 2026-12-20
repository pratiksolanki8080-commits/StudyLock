"""Helpers for launching Windows maintenance commands without flashing console windows."""

from __future__ import annotations

import os
import subprocess


def hidden_subprocess_kwargs() -> dict:
    """Return subprocess options that keep utility commands out of the user's desktop."""
    if os.name != "nt":
        return {}

    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = subprocess.SW_HIDE
    return {
        "startupinfo": startupinfo,
        "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0),
    }
