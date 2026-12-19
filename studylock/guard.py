from __future__ import annotations

import threading
import time
from typing import Callable

from studylock.network import apply_family_dns, set_system_proxy
from studylock.session import HOSTS_MARKER_BEGIN, HOSTS_PATH, apply_hosts_block


class SessionGuard:
    """
    Background enforcer while a study session is active.

    Every few seconds:
    - Re-apply Family DNS on all adapters (survives Wi-Fi / adapter switches)
    - Re-enable system proxy if the user turned it off
    - Re-write hosts block if someone edited/removed the StudyLock section
    """

    def __init__(
        self,
        *,
        blocked_domains: list[str],
        extra_hosts_lines: list[str],
        use_family_dns: bool,
        use_proxy: bool,
        proxy_port: int = 17890,
        interval_sec: float = 8.0,
    ):
        self.blocked_domains = list(blocked_domains or [])
        self.extra_hosts_lines = list(extra_hosts_lines or [])
        self.use_family_dns = use_family_dns
        self.use_proxy = use_proxy
        self.proxy_port = proxy_port
        self.interval_sec = interval_sec
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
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
            self._stop.wait(self.interval_sec)

    def _tick(self) -> None:
        if self.use_family_dns:
            apply_family_dns()

        if self.use_proxy:
            # If user disabled proxy in settings, turn it back on
            set_system_proxy(True, "127.0.0.1", self.proxy_port)

        if self.blocked_domains or self.extra_hosts_lines:
            if not self._hosts_section_present():
                apply_hosts_block(self.blocked_domains, self.extra_hosts_lines)

    def _hosts_section_present(self) -> bool:
        try:
            text = HOSTS_PATH.read_text(encoding="utf-8", errors="ignore")
            return HOSTS_MARKER_BEGIN in text
        except Exception:
            return False
