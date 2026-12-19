from __future__ import annotations

import json
import os
import select
import socket
import socketserver
import subprocess
import threading
from pathlib import Path
from urllib.parse import urlparse

STATE_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "StudyLock"
DNS_BACKUP = STATE_DIR / "dns_backup.json"
PROXY_PORT = 17890

# CleanBrowsing Family Filter (blocks adult + mixed content categories)
FAMILY_DNS = ("185.228.168.168", "185.228.169.168")

# Force SafeSearch / restricted modes via hosts-style names (used inside hosts block)
SAFESEARCH_HOST_LINES = [
    "216.239.38.120 forcesafesearch.google.com",
    "216.239.38.120 www.google.com",
    "216.239.38.120 google.com",
    "204.79.197.220 www.bing.com",
    "204.79.197.220 bing.com",
    "52.250.42.109 safe.duckduckgo.com",
]


def _run(cmd: list[str]) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, check=False)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except Exception as e:
        return 1, str(e)


def apply_family_dns() -> tuple[bool, str]:
    """Point active adapters at Family DNS. Requires admin."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    # Best-effort backup note
    DNS_BACKUP.write_text(
        json.dumps({"family_dns": list(FAMILY_DNS), "note": "restore via DHCP on unlock"}),
        encoding="utf-8",
    )
    # Set on all interfaces that look connected (netsh)
    code, out = _run(["netsh", "interface", "show", "interface"])
    if code != 0:
        return False, "Could not list network interfaces (need admin)."

    names: list[str] = []
    for line in out.splitlines():
        # Connected / Disconnected  Dedicated  ... Name
        parts = line.split()
        if len(parts) >= 4 and parts[0] in ("Enabled", "Disabled"):
            # last token(s) are interface name — netsh columns vary; take from index 3
            name = " ".join(parts[3:])
            if name and name.lower() not in ("interface name", "name"):
                names.append(name)

    if not names:
        # Fallback common names
        names = ["Wi-Fi", "Ethernet", "Wi-Fi 2", "Local Area Connection"]

    ok_any = False
    for name in names:
        c1, _ = _run(
            ["netsh", "interface", "ip", "set", "dns", f"name={name}", "static", FAMILY_DNS[0], "primary"]
        )
        c2, _ = _run(
            ["netsh", "interface", "ip", "add", "dns", f"name={name}", FAMILY_DNS[1], "index=2"]
        )
        if c1 == 0:
            ok_any = True

    _run(["ipconfig", "/flushdns"])
    if ok_any:
        return True, "Family DNS applied (CleanBrowsing Family)."
    return False, "Family DNS failed — run as Administrator."


def restore_dns_dhcp() -> None:
    """Reset adapters to DHCP DNS (best effort)."""
    code, out = _run(["netsh", "interface", "show", "interface"])
    names: list[str] = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[0] in ("Enabled", "Disabled"):
            names.append(" ".join(parts[3:]))
    if not names:
        names = ["Wi-Fi", "Ethernet"]
    for name in names:
        _run(["netsh", "interface", "ip", "set", "dns", f"name={name}", "dhcp"])
    _run(["ipconfig", "/flushdns"])


def set_system_proxy(enable: bool, host: str = "127.0.0.1", port: int = PROXY_PORT) -> tuple[bool, str]:
    """Enable/disable WinINET proxy for current user."""
    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
            0,
            winreg.KEY_SET_VALUE,
        )
        if enable:
            winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, f"{host}:{port}")
            # Bypass local
            winreg.SetValueEx(key, "ProxyOverride", 0, winreg.REG_SZ, "localhost;127.0.0.1;<local>")
        else:
            winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 0)
        winreg.CloseKey(key)
        return True, "Proxy updated."
    except Exception as e:
        return False, f"Proxy registry failed: {e}"


class _AllowlistProxyHandler(socketserver.StreamRequestHandler):
    allowed: set[str] = set()

    def handle(self) -> None:
        try:
            req = self.rfile.readline(65537)
            if not req:
                return
            line = req.decode("iso-8859-1", errors="ignore").strip()
            parts = line.split()
            if len(parts) < 2:
                return
            method, target = parts[0].upper(), parts[1]

            # Read and discard remaining headers
            while True:
                h = self.rfile.readline(65537)
                if not h or h in (b"\r\n", b"\n"):
                    break

            host = ""
            port = 80
            if method == "CONNECT":
                hostport = target.split(":")
                host = hostport[0].lower()
                port = int(hostport[1]) if len(hostport) > 1 else 443
            else:
                parsed = urlparse(target)
                host = (parsed.hostname or "").lower()
                port = parsed.port or (443 if parsed.scheme == "https" else 80)

            if not self._is_allowed(host):
                body = b"HTTP/1.1 403 Forbidden\r\nContent-Type: text/plain\r\nConnection: close\r\n\r\nBlocked by StudyLock — site not on your allow list.\r\n"
                self.wfile.write(body)
                return

            if method == "CONNECT":
                self._tunnel(host, port)
            else:
                # Absolute-form HTTP — rare with modern browsers using CONNECT for HTTPS
                self.wfile.write(
                    b"HTTP/1.1 501 Not Implemented\r\nConnection: close\r\n\r\n"
                )
        except Exception:
            return

    def _is_allowed(self, host: str) -> bool:
        if not host:
            return False
        if host in ("localhost", "127.0.0.1"):
            return True
        host = host.lower().strip(".")
        for a in self.allowed:
            a = a.lower().strip(".")
            if host == a or host.endswith("." + a):
                return True
        return False

    def _tunnel(self, host: str, port: int) -> None:
        try:
            remote = socket.create_connection((host, port), timeout=10)
        except Exception:
            self.wfile.write(b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n")
            return
        self.wfile.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
        self._relay(self.connection, remote)

    def _relay(self, client: socket.socket, remote: socket.socket) -> None:
        client.setblocking(False)
        remote.setblocking(False)
        sockets = [client, remote]
        try:
            while True:
                r, _, x = select.select(sockets, [], sockets, 30)
                if x or not r:
                    break
                for s in r:
                    other = remote if s is client else client
                    try:
                        data = s.recv(65536)
                    except Exception:
                        return
                    if not data:
                        return
                    try:
                        other.sendall(data)
                    except Exception:
                        return
        finally:
            try:
                remote.close()
            except Exception:
                pass


class AllowlistProxy:
    def __init__(self, allowed_domains: list[str], port: int = PROXY_PORT):
        self.port = port
        self.allowed = {d.lower().strip() for d in allowed_domains if d.strip()}
        # Always allow basic infrastructure hosts browsers need lightly
        self.allowed |= {
            "googleapis.com",
            "gstatic.com",
            "microsoft.com",
            "windows.com",
            "live.com",
            "office.com",
            "mozilla.org",
            "firefox.com",
            "brave.com",
            "cloudflare.com",
        }
        self._server: socketserver.ThreadingTCPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> tuple[bool, str]:
        try:
            handler = type(
                "Handler",
                (_AllowlistProxyHandler,),
                {"allowed": self.allowed},
            )
            self._server = socketserver.ThreadingTCPServer(("127.0.0.1", self.port), handler)
            self._server.daemon_threads = True
            self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
            self._thread.start()
            ok, msg = set_system_proxy(True, "127.0.0.1", self.port)
            if not ok:
                self.stop()
                return False, msg
            return True, f"Allowlist proxy on 127.0.0.1:{self.port}"
        except Exception as e:
            return False, f"Proxy start failed: {e}"

    def stop(self) -> None:
        set_system_proxy(False)
        if self._server:
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception:
                pass
        self._server = None
