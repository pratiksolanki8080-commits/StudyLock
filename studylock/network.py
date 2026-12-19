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
PROXY_BACKUP = STATE_DIR / "proxy_backup.json"
PROXY_PORT = 17890

FAMILY_DNS = ("185.228.168.168", "185.228.169.168")

SAFESEARCH_HOST_LINES = [
    "216.239.38.120 forcesafesearch.google.com",
    "216.239.38.120 www.google.com",
    "216.239.38.120 google.com",
    "204.79.197.220 www.bing.com",
    "204.79.197.220 bing.com",
    "52.250.42.109 safe.duckduckgo.com",
]

# Common VPN / tunnel clients — blocked by process killer during session
DEFAULT_VPN_PROCESSES = [
    "nordvpn.exe",
    "nordvpn-service.exe",
    "expressvpn.exe",
    "expressvpn.systemservice.exe",
    "surfshark.exe",
    "protonvpn.exe",
    "protonvpn.service.exe",
    "mullvad.exe",
    "mullvad-daemon.exe",
    "mullvad-gui.exe",
    "openvpn.exe",
    "openvpn-gui.exe",
    "ovpnhelper_service.exe",
    "wireguard.exe",
    "tunnelblick.exe",
    "windscribe.exe",
    "windscribe.exe",
    "cyberghost.exe",
    "pia-client.exe",
    "privateinternetaccess.exe",
    "hotspotshield.exe",
    "ipvanish.exe",
    "tunnelbear.exe",
    "psiphon3.exe",
    "psiphon.exe",
    "outline.exe",
    "v2ray.exe",
    "xray.exe",
    "clash.exe",
    "clash-windows.exe",
    "clashverity.exe",
    "ssr-windows.exe",
    "shadowsocks.exe",
    "warp-svc.exe",
    "cloudflare-warp.exe",
    "warp.exe",
    "tailscale.exe",
    "tailscaled.exe",
    "zerotier-one_x64.exe",
    "hamachi-2-ui.exe",
    "h2service.exe",
]


def _run(cmd: list[str]) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, check=False)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except Exception as e:
        return 1, str(e)


def _interface_names() -> list[str]:
    code, out = _run(["netsh", "interface", "show", "interface"])
    names: list[str] = []
    if code == 0:
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 4 and parts[0] in ("Enabled", "Disabled"):
                name = " ".join(parts[3:])
                if name and name.lower() not in ("interface name", "name"):
                    names.append(name)
    if not names:
        names = ["Wi-Fi", "Ethernet", "Wi-Fi 2", "Local Area Connection"]
    return names


def snapshot_proxy() -> None:
    """Save current user proxy settings before we change them."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    data = {"ProxyEnable": 0, "ProxyServer": "", "ProxyOverride": ""}
    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
            0,
            winreg.KEY_READ,
        )
        try:
            data["ProxyEnable"] = int(winreg.QueryValueEx(key, "ProxyEnable")[0])
        except Exception:
            pass
        try:
            data["ProxyServer"] = str(winreg.QueryValueEx(key, "ProxyServer")[0])
        except Exception:
            pass
        try:
            data["ProxyOverride"] = str(winreg.QueryValueEx(key, "ProxyOverride")[0])
        except Exception:
            pass
        winreg.CloseKey(key)
    except Exception:
        pass
    PROXY_BACKUP.write_text(json.dumps(data), encoding="utf-8")


def restore_proxy_from_snapshot() -> None:
    """Restore exact proxy registry values from snapshot, or disable if none."""
    data = {"ProxyEnable": 0, "ProxyServer": "", "ProxyOverride": ""}
    if PROXY_BACKUP.exists():
        try:
            data = json.loads(PROXY_BACKUP.read_text(encoding="utf-8"))
        except Exception:
            pass
    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
            0,
            winreg.KEY_SET_VALUE,
        )
        winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, int(data.get("ProxyEnable", 0)))
        winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, str(data.get("ProxyServer", "")))
        winreg.SetValueEx(key, "ProxyOverride", 0, winreg.REG_SZ, str(data.get("ProxyOverride", "")))
        winreg.CloseKey(key)
    except Exception:
        set_system_proxy(False)
    try:
        if PROXY_BACKUP.exists():
            PROXY_BACKUP.unlink()
    except Exception:
        pass


def apply_family_dns() -> tuple[bool, str]:
    """Snapshot that we switched to family DNS, then apply on all adapters."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    names = _interface_names()
    DNS_BACKUP.write_text(
        json.dumps(
            {
                "mode": "dhcp_restore",
                "interfaces": names,
                "family_dns": list(FAMILY_DNS),
            }
        ),
        encoding="utf-8",
    )
    ok_any = False
    for name in names:
        c1, _ = _run(
            ["netsh", "interface", "ip", "set", "dns", f"name={name}", "static", FAMILY_DNS[0], "primary"]
        )
        _run(["netsh", "interface", "ip", "add", "dns", f"name={name}", FAMILY_DNS[1], "index=2"])
        if c1 == 0:
            ok_any = True
    _run(["ipconfig", "/flushdns"])
    if ok_any:
        return True, "Family DNS applied (CleanBrowsing Family)."
    return False, "Family DNS failed — run as Administrator."


def restore_dns_to_normal() -> None:
    """
    Put DNS back to automatic (DHCP) on every interface we know about.
    This is the standard 'absolute normal' for home Wi-Fi / router DNS.
    """
    names = _interface_names()
    if DNS_BACKUP.exists():
        try:
            data = json.loads(DNS_BACKUP.read_text(encoding="utf-8"))
            for n in data.get("interfaces") or []:
                if n not in names:
                    names.append(n)
        except Exception:
            pass
    for name in names:
        _run(["netsh", "interface", "ip", "set", "dns", f"name={name}", "dhcp"])
    _run(["ipconfig", "/flushdns"])
    try:
        if DNS_BACKUP.exists():
            DNS_BACKUP.unlink()
    except Exception:
        pass


def set_system_proxy(enable: bool, host: str = "127.0.0.1", port: int = PROXY_PORT) -> tuple[bool, str]:
    try:
        import winreg

        if enable:
            snapshot_proxy()
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
            0,
            winreg.KEY_SET_VALUE,
        )
        if enable:
            winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, f"{host}:{port}")
            winreg.SetValueEx(key, "ProxyOverride", 0, winreg.REG_SZ, "localhost;127.0.0.1;<local>")
        else:
            winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 0)
        winreg.CloseKey(key)
        return True, "Proxy updated."
    except Exception as e:
        return False, f"Proxy registry failed: {e}"


def restore_all_network() -> None:
    """
    Full cleanup when a study session ends:
    1) stop forcing our proxy (restore previous user proxy)
    2) DNS back to DHCP on all adapters
    3) flush DNS cache
    Hosts file is restored separately in session.remove_hosts_block().
    """
    restore_proxy_from_snapshot()
    restore_dns_to_normal()
    _run(["ipconfig", "/flushdns"])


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
                self.wfile.write(
                    b"HTTP/1.1 403 Forbidden\r\nContent-Type: text/plain\r\nConnection: close\r\n\r\n"
                    b"Blocked by StudyLock — site not on your allow list.\r\n"
                )
                return

            if method == "CONNECT":
                self._tunnel(host, port)
            else:
                self.wfile.write(b"HTTP/1.1 501 Not Implemented\r\nConnection: close\r\n\r\n")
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
            handler = type("Handler", (_AllowlistProxyHandler,), {"allowed": self.allowed})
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
        # Prefer full snapshot restore over blind disable
        restore_proxy_from_snapshot()
        if self._server:
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception:
                pass
        self._server = None
