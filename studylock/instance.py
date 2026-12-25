"""One real StudyLock window per Windows logon. Demo mode runs separately."""
import ctypes
import os
from ctypes import wintypes

_event = None
_kernel = None


def claim(*, notify=True):
    global _event, _kernel
    if os.name != "nt":
        return True
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateEventW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR)
    kernel.CreateEventW.restype = wintypes.HANDLE
    kernel.SetEvent.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    ctypes.set_last_error(0)
    handle = kernel.CreateEventW(None, False, False, r"Local\StudyLock.ShowDesktop.v1")
    error = ctypes.get_last_error()
    if not handle:
        raise ctypes.WinError(error)
    if error == 183:  # ERROR_ALREADY_EXISTS
        if notify:
            kernel.SetEvent(handle)
        kernel.CloseHandle(handle)
        return False
    # Hold the handle across the dashboard -> session transition. Windows releases
    # it when the process exits, including after a crash or power failure.
    _kernel, _event = kernel, handle
    return True


def listen(root, restore):
    if _event is None:
        return

    def check():
        if _kernel.WaitForSingleObject(_event, 0) == 0:
            restore()
        root.after(450, check)

    root.after(450, check)
