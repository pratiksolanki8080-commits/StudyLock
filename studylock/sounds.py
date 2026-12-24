from __future__ import annotations

import math
import os
import random
import struct
import subprocess
import tempfile
import ctypes
import webbrowser
import wave
from pathlib import Path

from studylock.process_utils import hidden_subprocess_kwargs

CACHE = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "StudyLock" / "sounds"

# (key, human label, requires_headphones)
AUDIO_PRESETS: list[tuple[str, str, bool]] = [
    ("none", "Silence (Default)", False),
    ("gamma40", "40 Hz Gamma Focus", True),
    ("beta16", "16 Hz Beta Alert", True),
    ("alpha10", "10 Hz Alpha Calm", True),
    ("pink", "Pink Noise (1/f)", False),
    ("rain", "Soft Rain", False),
    ("wind", "Gentle Wind", False),
]

_BINAURAL_SPECS: dict[str, tuple[float, float, float]] = {
    # key: (beat_hz, carrier_hz, pink_mix)
    "gamma40": (40.0, 200.0, 0.12),
    "beta16": (16.0, 200.0, 0.12),
    "alpha10": (10.0, 200.0, 0.10),
}


def is_binaural_preset(kind: str) -> bool:
    return kind in _BINAURAL_SPECS


SPOTIFY_URI = "spotify:search:lofi%20focus"
SPOTIFY_WEB_URL = "https://open.spotify.com/search/lofi%20focus"


SPOTIFY_STORE = r"shell:AppsFolder\SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify"


def raise_spotify_window() -> bool:
    """Restore a minimized Spotify player without lowering the focus shield."""
    if os.name != "nt":
        return False
    try:
        import psutil
        import win32gui
        import win32process

        matches = []

        def collect(hwnd, _context):
            if win32gui.IsWindowVisible(hwnd) and win32gui.GetWindowText(hwnd):
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                try:
                    if pid and psutil.Process(pid).name().lower() == "spotify.exe":
                        matches.append(hwnd)
                except psutil.Error:
                    pass
            return True

        win32gui.EnumWindows(collect, None)
        if matches:
            hwnd = matches[0]
            if win32gui.IsIconic(hwnd):
                win32gui.ShowWindow(hwnd, 9)  # SW_RESTORE
            win32gui.SetForegroundWindow(hwnd)
            return win32gui.GetForegroundWindow() == hwnd
    except Exception:
        # Windows may refuse a foreground change or the player may have closed.
        return False
    return False


def launch_spotify(*, prefer_store: bool = False, allow_web: bool = True) -> str:
    """Ask the Windows shell to activate Spotify. Acceptance doesn't guarantee playback."""
    if os.name == "nt":
        targets = (SPOTIFY_STORE, SPOTIFY_URI) if prefer_store else (SPOTIFY_URI, SPOTIFY_STORE)
        for target in targets:
            try:
                execute = ctypes.windll.shell32.ShellExecuteW
                execute.restype = ctypes.c_ssize_t
                if execute(None, "open", target, None, None, 1) > 32:
                    return "desktop"
            except (AttributeError, OSError, ctypes.ArgumentError):
                continue

    if not allow_web:
        return "failed"
    try:
        if webbrowser.open(SPOTIFY_WEB_URL, new=2):
            return "web"
    except Exception:
        pass
    return "failed"


def spotify_pause_powershell_command() -> str:
    """Build a PowerShell command that pauses only a playing Spotify media session."""
    return (
        "Add-Type -AssemblyName System.Runtime.WindowsRuntime; "
        "$null = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager,"
        "Windows.Media.Control,ContentType=WindowsRuntime]; "
        "$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | "
        "Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 "
        "-and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]; "
        "$mgrOp = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]::RequestAsync(); "
        "$mgr = $asTask.MakeGenericMethod([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]).Invoke($null, @($mgrOp)).GetAwaiter().GetResult(); "
        "$matched = $false; "
        "if ($mgr) { foreach ($s in $mgr.GetSessions()) { "
        "$app = [string]$s.SourceAppUserModelId; "
        "if ($app -match '(?i)spotify') { "
        "$matched = $true; "
        "$info = $s.GetPlaybackInfo(); "
        "if ($info -and $info.PlaybackStatus.ToString() -eq 'Playing') { "
        "$pauseOp = $s.TryPauseAsync(); "
        "$paused = $asTask.MakeGenericMethod([bool]).Invoke($null, @($pauseOp)).GetAwaiter().GetResult(); "
        "if ($paused) { Write-Output 'PAUSED_SPOTIFY'; } "
        "else { Write-Output 'SPOTIFY_PAUSE_FAILED'; } "
        "} else { Write-Output 'SPOTIFY_ALREADY_STOPPED'; } "
        "} } }; "
        "if (-not $matched) { Write-Output 'SPOTIFY_SESSION_NOT_FOUND'; }"
    )


def pause_spotify_media(timeout: float = 6.0) -> bool:
    """Pause only Spotify's native Windows media session and wait for its result.

    Spotify in a browser tab is reported under the browser's app identity, so it
    cannot be distinguished safely from other tabs and is not paused by this helper.
    """
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", spotify_pause_powershell_command()],
            capture_output=True,
            text=True,
            check=False,
            timeout=max(1.0, float(timeout)),
            **hidden_subprocess_kwargs(),
        )
        output = result.stdout or ""
        return any(
            marker in output
            for marker in (
                "PAUSED_SPOTIFY",
                "SPOTIFY_ALREADY_STOPPED",
                "SPOTIFY_SESSION_NOT_FOUND",
            )
        )
    except Exception:
        return False


def pause_media(only_if_playing: bool = True) -> None:
    """Pause active Windows media safely without accidentally resuming paused music."""
    if only_if_playing:
        ps = (
            "Add-Type -AssemblyName System.Runtime.WindowsRuntime; "
            "$null = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager,"
            "Windows.Media.Control,ContentType=WindowsRuntime]; "
            "$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | "
            "Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 "
            "-and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]; "
            "$mgrOp = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]::RequestAsync(); "
            "$mgr = $asTask.MakeGenericMethod([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]).Invoke($null, @($mgrOp)).GetAwaiter().GetResult(); "
            "if ($mgr) { "
            "foreach ($s in $mgr.GetSessions()) { "
            "$info = $s.GetPlaybackInfo(); "
            "if ($info -and $info.PlaybackStatus.ToString() -eq 'Playing') { "
            "$null = $s.TryPauseAsync(); "
            "} } }"
        )
        try:
            subprocess.run(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
                capture_output=True,
                check=False,
                timeout=4,
                **hidden_subprocess_kwargs(),
            )
        except Exception:
            pass
        return

    try:
        import keyboard

        keyboard.send("play/pause media")
        return
    except Exception:
        pass
    try:
        subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-WindowStyle",
                "Hidden",
                "-Command",
                "(New-Object -ComObject WScript.Shell).SendKeys([char]179)",
            ],
            capture_output=True,
            check=False,
            timeout=5,
            **hidden_subprocess_kwargs(),
        )
    except Exception:
        pass


def _next_pink(b: list[float]) -> float:
    w = random.uniform(-1.0, 1.0)
    b[0] = 0.99886 * b[0] + w * 0.0555179
    b[1] = 0.99332 * b[1] + w * 0.0750759
    b[2] = 0.96900 * b[2] + w * 0.1538520
    b[3] = 0.86650 * b[3] + w * 0.3104856
    b[4] = 0.55000 * b[4] + w * 0.5329522
    b[5] = -0.7616 * b[5] - w * 0.0168980
    out = (b[0] + b[1] + b[2] + b[3] + b[4] + b[5] + b[6] + w * 0.5362) * 0.05
    b[6] = w * 0.115926
    return out


def synth_binaural_wav(
    path: Path,
    beat_hz: float = 40.0,
    carrier_hz: float = 200.0,
    duration_sec: int = 6,
    pink_mix: float = 0.12,
    sample_rate: int = 44100,
    tone_gain: float = 0.16,
) -> Path:
    """Zero-dep seamless stereo binaural beat + optional 1/f pink noise WAV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    n_samples = int(sample_rate * duration_sec)
    f_left = round(carrier_hz * duration_sec) / duration_sec
    f_right = round((carrier_hz + beat_hz) * duration_sec) / duration_sec

    b_l = [0.0] * 7
    b_r = [0.0] * 7
    pink_l: list[float] = []
    pink_r: list[float] = []
    if pink_mix > 0:
        for _ in range(n_samples):
            pink_l.append(_next_pink(b_l))
            pink_r.append(_next_pink(b_r))
        # Short loop crossfade on noise layer for click-free repeat
        fade = min(2048, n_samples // 10)
        for i in range(fade):
            alpha = i / fade
            j = n_samples - fade + i
            pink_l[i] = pink_l[i] * alpha + pink_l[j] * (1.0 - alpha)
            pink_r[i] = pink_r[i] * alpha + pink_r[j] * (1.0 - alpha)

    frames = bytearray(n_samples * 4)
    two_pi = 2.0 * math.pi
    pack_into = struct.pack_into

    for i in range(n_samples):
        if tone_gain > 0 and carrier_hz > 0:
            t = i / sample_rate
            l_val = tone_gain * math.sin(two_pi * f_left * t)
            r_val = tone_gain * math.sin(two_pi * f_right * t)
        else:
            l_val = 0.0
            r_val = 0.0
        if pink_mix > 0:
            l_val += pink_mix * pink_l[i]
            r_val += pink_mix * pink_r[i]
        l_int = max(-32767, min(32767, int(l_val * 32767)))
        r_int = max(-32767, min(32767, int(r_val * 32767)))
        pack_into("<hh", frames, i * 4, l_int, r_int)

    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(frames)
    return path


def _binaural(kind: str) -> Path:
    beat_hz, carrier_hz, pink_mix = _BINAURAL_SPECS[kind]
    path = CACHE / f"binaural_{kind}_v1.wav"
    if path.exists() and path.stat().st_size > 10000:
        return path
    return synth_binaural_wav(path, beat_hz=beat_hz, carrier_hz=carrier_hz, pink_mix=pink_mix)


def _pink() -> Path:
    path = CACHE / "pink_stereo_v1.wav"
    if path.exists() and path.stat().st_size > 10000:
        return path
    return synth_binaural_wav(path, beat_hz=0.0, carrier_hz=0.0, pink_mix=0.28, tone_gain=0.0)


def _write_mono_wav(path: Path, samples: list[float], rate: int = 22050) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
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
    state = 0.0
    for i in range(n):
        white = random.uniform(-1, 1)
        state = 0.92 * state + 0.08 * white
        drip = random.uniform(0.2, 0.6) if random.random() < 0.002 else 0.0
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


def _resolve_path(kind: str) -> Path | None:
    if kind == "none":
        return None
    if kind in _BINAURAL_SPECS:
        return _binaural(kind)
    if kind == "pink":
        return _pink()
    if kind == "rain":
        return _rain()
    if kind == "wind":
        return _wind()
    if kind == "bowl":
        return _bowl()
    return _rain()


def ensure_sound_cache() -> None:
    """Generate small loop files once."""
    try:
        _rain()
        _wind()
        _bowl()
        _pink()
        _binaural("gamma40")
        _binaural("alpha10")
    except Exception:
        pass


def play_loop(kind: str = "rain") -> bool:
    """Loop nature, pink noise, or stereo binaural beat in background."""
    if not kind or kind == "none":
        stop_sounds()
        return True
    try:
        import winsound

        path = _resolve_path(kind)
        if not path:
            stop_sounds()
            return True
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

        path = _resolve_path(kind) or _bowl()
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
