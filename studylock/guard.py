from __future__ import annotations

"""
Network rules are applied once at session start and again on --resume.
Hosts + proxy registry persist on their own — constant checking is unnecessary.
from __future__ import annotations

"""
Lightweight network guard: verifies proxy registry and hosts marker without
heavy polling or overwriting the user's pre-session proxy snapshot.
"""

import threading

from studylock.network import PROXY_PORT, apply_family_dns, is_proxy_intact, set_system_proxy
from studylock.session import HOSTS_MARKER_BEGIN, HOSTS_PATH, apply_hosts_block


def repair_network_once(
    *,
    blocked_domains: list[str],
    extra_hosts_lines: list[str],
    use_family_dns: bool,
    use_proxy: bool,
    proxy_port: int = PROXY_PORT,
) -> None:
    """One-shot repair if proxy or hosts rules were tampered with."""
    if use_proxy and not is_proxy_intact("127.0.0.1", proxy_port):
        set_system_proxy(True, "127.0.0.1", proxy_port, snapshot=False)
    if blocked_domains or extra_hosts_lines:
        try:
            text = HOSTS_PATH.read_text(encoding="utf-8", errors="ignore")
            if HOSTS_MARKER_BEGIN not in text:
                apply_hosts_block(blocked_domains, extra_hosts_lines)
        except Exception:
            apply_hosts_block(blocked_domains, extra_hosts_lines)
    if use_family_dns:
        # Only re-apply if DNS backup was cleared or explicitly requested on repair
        apply_family_dns()


class SessionGuard:
    """Optional low-CPU background watcher that re-enforces proxy/hosts if disabled mid-session."""

    def __init__(
        self,
        *,
        blocked_domains: list[str] | None = None,
        extra_hosts_lines: list[str] | None = None,
        use_family_dns: bool = False,
        use_proxy: bool = False,
        proxy_port: int = PROXY_PORT,
        interval: float = 15.0,
        **_kwargs,
    ) -> None:
        self.blocked_domains = blocked_domains or []
        self.extra_hosts_lines = extra_hosts_lines or []
        self.use_family_dns = use_family_dns
        self.use_proxy = use_proxy
        self.proxy_port = proxy_port
        self.interval = max(5.0, float(interval))
        self._stop_evt = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_evt.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop_evt.wait(self.interval):
            try:
                if self.use_proxy and not is_proxy_intact("127.0.0.1", self.proxy_port):
                    set_system_proxy(True, "127.0.0.1", self.proxy_port, snapshot=False)
                if self.blocked_domains or self.extra_hosts_lines:
                    text = HOSTS_PATH.read_text(encoding="utf-8", errors="ignore")
                    if HOSTS_MARKER_BEGIN not in text:
                        apply_hosts_block(self.blocked_domains, self.extra_hosts_lines)
            except Exception:
                pass

    def stop(self) -> None:
        self._stop_evt.set()
This module keeps a tiny optional helper if we ever need a one-shot repair,
but the default design does NOT run a polling thread for DNS/proxy/hosts.
"""

from studylock.network import apply_family_dns, set_system_proxy
from studylock.session import HOSTS_MARKER_BEGIN, HOSTS_PATH, apply_hosts_block


def repair_network_once(
    *,
    blocked_domains: list[str],
    extra_hosts_lines: list[str],from __future__ import annotations

"""
Lightweight network guard: verifies proxy registry and hosts marker without
heavy polling or overwriting the user's pre-session proxy snapshot.
"""

import threading

from studylock.network import PROXY_PORT, apply_family_dns, is_proxy_intact, set_system_proxy
from studylock.session import HOSTS_MARKER_BEGIN, HOSTS_PATH, apply_hosts_block


def repair_network_once(
    *,
    blocked_domains: list[str],
    extra_hosts_lines: list[str],
    use_family_dns: bool,
    use_proxy: bool,
    proxy_port: int = PROXY_PORT,
) -> None:
    """One-shot repair if proxy or hosts rules were tampered with."""
    if use_proxy and not is_proxy_intact("127.0.0.1", proxy_port):
        set_system_proxy(True, "127.0.0.1", proxy_port, snapshot=False)
    if blocked_domains or extra_hosts_lines:
        try:
            text = HOSTS_PATH.read_text(encoding="utf-8", errors="ignore")
            if HOSTS_MARKER_BEGIN not in text:
                apply_hosts_block(blocked_domains, extra_hosts_lines)
        except Exception:
            apply_hosts_block(blocked_domains, extra_hosts_lines)
    if use_family_dns:
        # Only re-apply if DNS backup was cleared or explicitly requested on repair
        apply_family_dns()


class SessionGuard:
    """Optional low-CPU background watcher that re-enforces proxy/hosts if disabled mid-session."""

    def __init__(
        self,
        *,
        blocked_domains: list[str] | None = None,
        extra_hosts_lines: list[str] | None = None,
        use_family_dns: bool = False,
        use_proxy: bool = False,
        proxy_port: int = PROXY_PORT,
        interval: float = 15.0,
        **_kwargs,
    ) -> None:
        self.blocked_domains = blocked_domains or []
        self.extra_hosts_lines = extra_hosts_lines or []
        self.use_family_dns = use_family_dns
        self.use_proxy = use_proxy
        self.proxy_port = proxy_port
        self.interval = max(5.0, float(interval))
        self._stop_evt = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_evt.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop_evt.wait(self.interval):
            try:
                if self.use_proxy and not is_proxy_intact("127.0.0.1", self.proxy_port):
                    set_system_proxy(True, "127.0.0.1", self.proxy_port, snapshot=False)
                if self.blocked_domains or self.extra_hosts_lines:
                    text = HOSTS_PATH.read_text(encoding="utf-8", errors="ignore")
                    if HOSTS_MARKER_BEGIN not in text:
                        apply_hosts_block(self.blocked_domains, self.extra_hosts_lines)
            except Exception:
                pass

    def stop(self) -> None:
        self._stop_evt.set()
    use_family_dns: bool,
    use_proxy: bool,
    proxy_port: int = 17890,
) -> None:
    """One-shot repair (e.g. after unlock failure recovery). Not a loop."""
    if use_proxy:
        set_system_proxy(True, "127.0.0.1", proxy_port)
    if blocked_domains or extra_hosts_lines:
        try:
            text = HOSTS_PATH.read_text(encoding="utf-8", errors="ignore")
            if HOSTS_MARKER_BEGIN not in text:
                apply_hosts_block(blocked_domains, extra_hosts_lines)
        except Exception:
            apply_hosts_block(blocked_domains, extra_hosts_lines)
    if use_family_dns:
        apply_family_dns()


class SessionGuard:
    """
    Deprecated no-op shell kept so older imports don't break.
    Network enforcement = set once + resume, not background polling.
    """

    def __init__(self, **_kwargs) -> None:
        pass

    def start(self) -> None:
        return

    def stop(self) -> None:
        return
