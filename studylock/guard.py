from __future__ import annotations

"""
Network rules are applied once at session start and again on --resume.
Hosts + proxy registry persist on their own — constant checking is unnecessary.

This module keeps a tiny optional helper if we ever need a one-shot repair,
but the default design does NOT run a polling thread for DNS/proxy/hosts.
"""

from studylock.network import apply_family_dns, set_system_proxy
from studylock.session import HOSTS_MARKER_BEGIN, HOSTS_PATH, apply_hosts_block


def repair_network_once(
    *,
    blocked_domains: list[str],
    extra_hosts_lines: list[str],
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
