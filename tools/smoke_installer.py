"""Exercise the built installer on a disposable hosted Windows runner only."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import time


def main():
    assert os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
    user = ctypes.WinDLL("user32")
    user.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user.FindWindowW.restype = wintypes.HWND
    user.IsWindowVisible.argtypes = [wintypes.HWND]
    user.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    folder = Path(os.environ["RUNNER_TEMP"]) / "StudyLockInstallTest"
    folder.mkdir()
    setup = Path("installer/Output/StudyLockSetup.exe").resolve()
    silent = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]
    subprocess.run([setup, *silent, f"/DIR={folder}"], check=True, timeout=90)
    assert (folder / "Recovery/StudyLock-Emergency-Restore.ps1").is_file()
    exe = folder / "StudyLock.exe"
    assert exe.read_bytes() == Path("dist/StudyLock.exe").read_bytes()
    env = dict(os.environ, LOCALAPPDATA=str(folder / "TestLocal"), APPDATA=str(folder / "TestRoaming"))
    state = Path(env["LOCALAPPDATA"]) / "StudyLock/session.json"
    state.parent.mkdir(parents=True)
    hosts = Path(os.environ["WINDIR"]) / "System32/drivers/etc/hosts"
    before = hosts.read_bytes()
    assert b"BEGIN STUDYLOCK" not in before

    def window(title, width, height):
        for _ in range(120):
            hwnd = user.FindWindowW(None, title)
            rect = wintypes.RECT()
            if hwnd and user.IsWindowVisible(hwnd) and user.GetWindowRect(hwnd, ctypes.byref(rect)):
                if rect.right-rect.left >= width and rect.bottom-rect.top >= height:
                    print("Visible:", title, rect.right-rect.left, rect.bottom-rect.top, flush=True)
                    return hwnd
            time.sleep(.25)
        raise AssertionError("Missing or undersized window: " + title)

    state.write_text(json.dumps(dict(start_unix=time.time(), end_unix=time.time()+600,
        enable_phone_lock=False, use_proxy=False, use_family_dns=False,
        pause_music=False, ultimate=False)), encoding="utf-8")
    for attempt in range(3):
        proc = subprocess.Popen([exe, "--resume"] if attempt == 0 else [exe], env=env)
        try:
            if attempt == 2:
                window("StudyLock", 800, 500)
                break
            dialog = window("StudyLock · Interrupted session", 200, 80)
            # WM_COMMAND with IDNO resumes. IDYES restores without needing a phone.
            assert user.PostMessageW(dialog, 0x111, 7 if attempt == 0 else 6, 0)
            if attempt == 0:
                window("StudyLock · Focus session", 900, 600)
                assert state.exists()
                # Simulate a process crash while the session is active.
            else:
                assert proc.wait(timeout=45) == 0 and not state.exists()
        finally:
            if proc.poll() is None:
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], check=True, timeout=15)
                proc.wait(timeout=10)
    assert hosts.read_bytes() == before
    subprocess.run([folder / "unins000.exe", *silent], check=True, timeout=90)
    assert not exe.exists()


if __name__ == "__main__":
    main()
