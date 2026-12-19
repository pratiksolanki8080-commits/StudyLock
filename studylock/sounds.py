from __future__ import annotations

import math
import os
import random
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

CACHE = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "StudyLock" / "sounds"


def pause_media() -> None:
    """Best-effort pause Spotify / browser / system media before focus."""
    try:
        import keyboard

        keyboard.send("play/pause media")
        return
    except Exception:
        pass
    try:
        # VK_MEDIA_PLAY_PAUSE = 179
        subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "(New-Object -ComObject WScript.Shell).SendKeys([char]179)",
            ],
            capture_output=True,
            check=False,
            timeout=5,
        )
    except Exception:
        pass


def _write_mono_wav(path: Path, samples: list[float], rate: int = 22050) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = b"".join(
            struct.pack("<h", max(-32767, min(32767, int(s * 32767)))) for s in samples
        )
        w.writeframes(frames)


def _rain(seconds: float = 6.0, rate: int = 22050) -> Path:
    path = CACHE / "rain.wav"
    if path.exists() and path.stat().st_size > 1000:
        return path
    n = int(seconds * rate)
    samples: list[float] = []
    # filtered noise ≈ soft rain
    state = 0.0
    for i in range(n):
        white = random.uniform(-1, 1)
        state = 0.92 * state + 0.08 * white
        drip = 0.0
        if random.random() < 0.002:
            drip = random.uniform(0.2, 0.6)
        samples.append(max(-1.0, min(1.0, state * 0.55 + drip * (i % 200) / 200 * 0.3)))
    _write_mono_wav(path, samples, rate)
    return path


def _wind(seconds: float = 6.0, rate: int = 22050) -> Path:
    path = CACHE / "wind.wav"
    if path.exists() and path.stat().st_size > 1000:
        return path
    n = int(seconds * rate)
    samples: list[float] = []
    state = 0.0
    for i in range(n):
        white = random.uniform(-1, 1)
        state = 0.97 * state + 0.03 * white
        slow = 0.15 * math.sin(2 * math.pi * 0.05 * i / rate)
        samples.append(max(-1.0, min(1.0, state * 0.5 + slow)))
    _write_mono_wav(path, samples, rate)
    return path


def _bowl(seconds: float = 4.0, rate: int = 22050) -> Path:
    """Soft meditation bowl-like tone."""
    path = CACHE / "bowl.wav"
    if path.exists() and path.stat().st_size > 1000:
        return path
    n = int(seconds * rate)
    samples: list[float] = []
    for i in range(n):
        t = i / rate
        env = math.exp(-1.2 * t)
        sig = (
            0.5 * math.sin(2 * math.pi * 220 * t)
            + 0.25 * math.sin(2 * math.pi * 440 * t)
            + 0.12 * math.sin(2 * math.pi * 660 * t)
        )
        samples.append(sig * env * 0.4)
    _write_mono_wav(path, samples, rate)
    return path


def ensure_sound_cache() -> None:
    """Generate small loop files once (cheap)."""
    try:
        _rain()
        _wind()
        _bowl()
    except Exception:
        pass


def play_loop(kind: str = "rain") -> bool:
    """Loop nature sound in background. Windows winsound."""
    try:
        import winsound

        path = _rain() if kind == "rain" else _wind() if kind == "wind" else _bowl()
        winsound.PlaySound(
            str(path),
            winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP | winsound.SND_NODEFAULT,
        )
        return True
    except Exception:
        return False


def play_once(kind: str = "bowl") -> bool:
    try:
        import winsound

        path = _bowl() if kind == "bowl" else _rain()
        winsound.PlaySound(
            str(path),
            winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
        )
        return True
    except Exception:
        return False


def stop_sounds() -> None:
    try:
        import winsound

        winsound.PlaySound(None, winsound.SND_PURGE)
    except Exception:
        pass
