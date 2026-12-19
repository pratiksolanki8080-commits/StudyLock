from __future__ import annotations

import subprocess
import threading
import time

from studylock.network import FAMILY_DNS, apply_family_dns, set_system_proxy
from studylock.session import HOSTS_MARKER_BEGIN, HOSTS_PATH, apply_hosts_block


def _run(cmd: list[str]) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, check=False)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except Exception as e:
        return 1, str(e)


def _proxy_enabled() -> bool:
    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
            0,
            winreg.KEY_READ,
        )
        val, _ = winreg.QueryValueEx(key, "ProxyEnable")
        winreg.CloseKey(key)
        return int(val) == 1
    except Exception:
        return False


def _hosts_ok() -> bool:
    try:
        return HOSTS_MARKER_BEGIN in HOSTS_PATH.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return False


def _interface_fingerprint() -> str:
    """Cheap signal for Wi-Fi / adapter changes (no DNS rewrite by itself)."""
    code, out = _run(["netsh", "interface", "show", "interface"])
    if code != 0:
        return ""
    return out.strip()


def _family_dns_present_on_any() -> bool:
    """True if at least one adapter already shows Family DNS — avoid constant netsh."""
    code, out = _run(["netsh", "interface", "ip", "show", "dns"])
    if code != 0:
        return False
    text = out or ""
    return FAMILY_DNS[0] in text or FAMILY_DNS[1] in text


class SessionGuard:
    """
    Lightweight enforcer: check often, change rarely.

    - Does NOT rewrite DNS/proxy/hosts every loop (that drains battery and flaps network).
    - Only repairs when a check says something is actually broken or the network set changed.
    """

    def __init__(
        self,
        *,
        blocked_domains: list[str],
        extra_hosts_lines: list[str],
        use_family_dns: bool,
        use_proxy: bool,
        proxy_port: int = 17890,
        check_interval_sec: float = 30.0,
    ):
        self.blocked_domains = list(blocked_domains or [])
        self.extra_hosts_lines = list(extra_hosts_lines or [])
        self.use_family_dns = use_family_dns
        self.use_proxy = use_proxy
        self.proxy_port = proxy_port
        self.check_interval_sec = check_interval_sec
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_ifaces = ""

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._last_ifaces = _interface_fingerprint()
        self._thread = threading.Thread(target=self._loop, name="StudyLockGuard", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._thread = None

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self._tick()
            except Exception:
                pass
            self._stop.wait(self.check_interval_sec)

    def _tick(self) -> None:
        # Proxy: only re-enable if someone turned it off
        if self.use_proxy and not _proxy_enabled():
            set_system_proxy(True, "127.0.0.1", self.proxy_port)

        # Hosts: only rewrite if our section disappeared
        if (self.blocked_domains or self.extra_hosts_lines) and not _hosts_ok():
            apply_hosts_block(self.blocked_domains, self.extra_hosts_lines)

        # DNS: only if interfaces changed OR family DNS missing
        if self.use_family_dns:
            fp = _interface_fingerprint()
            ifaces_changed = fp and fp != self._last_ifaces
            if ifaces_changed:
                self._last_ifaces = fp
            if ifaces_changed or not _family_dns_present_on_any():
                apply_family_dns()
