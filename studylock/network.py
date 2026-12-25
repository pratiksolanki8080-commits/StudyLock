from __future__ import annotations

from ipaddress import IPv4Address
import json
import os
import re
import select
import socket
import socketserver
import subprocess
import threading
from pathlib import Path
from urllib.parse import urlparse

from studylock.process_utils import hidden_subprocess_kwargs
from studylock.recovery_files import write_record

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

_IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


def _run(cmd: list[str]) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, check=False, **hidden_subprocess_kwargs())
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


def _capture_adapter_dns(name: str) -> dict:
    """Return DNS settings only when netsh clearly identifies the adapter's mode."""
    code, out = _run(["netsh", "interface", "ip", "show", "dns", f"name={name}"])
    if code != 0 or not out:
        return {"mode": "unknown", "servers": []}

    lower = out.lower()
    if "statically configured dns servers" in lower:
        ips = list(dict.fromkeys(_IPV4_RE.findall(out)))
        if ips:
            return {"mode": "static", "servers": ips}
        return {"mode": "unknown", "servers": []}

    if "configured through dhcp" in lower or "dhcp is enabled" in lower:
        return {"mode": "dhcp", "servers": []}

    return {"mode": "unknown", "servers": []}


def _proxy_record() -> dict | None:
    try:
        data = json.loads(PROXY_BACKUP.read_text(encoding="utf-8"))
        if (isinstance(data, dict)
                and type(data.get("ProxyEnable")) is int and data["ProxyEnable"] in (0, 1)
                and isinstance(data.get("ProxyServer"), str)
                and isinstance(data.get("ProxyOverride"), str)):
            return data
    except (OSError, ValueError, TypeError):
        pass
    return None


def snapshot_proxy() -> bool:
    """Save the current proxy settings, refusing to invent defaults after a registry error."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    if PROXY_BACKUP.exists():
        return _proxy_record() is not None

    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
            0,
            winreg.KEY_READ,
        )
        try:
            def read_value(name: str, default):
                try:
                    return winreg.QueryValueEx(key, name)[0]
                except FileNotFoundError:
                    return default
                except OSError as exc:
                    if getattr(exc, "winerror", None) == 2 or getattr(exc, "errno", None) == 2:
                        return default
                    raise

            enabled = int(read_value("ProxyEnable", 0))
            server = str(read_value("ProxyServer", ""))
            override = str(read_value("ProxyOverride", ""))
        finally:
            winreg.CloseKey(key)

        if enabled not in (0, 1):
            return False

        write_record(
            PROXY_BACKUP, json.dumps(
                {
                    "ProxyEnable": enabled,
                    "ProxyServer": server,
                    "ProxyOverride": override,
                },
                indent=2,
            ).encode("utf-8"),
        )
        return True
    except Exception:
        # Without a successful registry read, do not change the user's proxy.
        return False


def restore_proxy_from_snapshot() -> None:
    """Restore the user's proxy only when StudyLock has a valid pre-session snapshot."""
    data = _proxy_record()
    if data is None:
        return
    enabled = data["ProxyEnable"]
    server = data["ProxyServer"]
    override = data["ProxyOverride"]

    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
            0,
            winreg.KEY_SET_VALUE,
        )
        try:
            winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, enabled)
            winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, server)
            winreg.SetValueEx(key, "ProxyOverride", 0, winreg.REG_SZ, override)
        finally:
            winreg.CloseKey(key)
    except Exception:
        # Keep the snapshot so restoration can be retried; never disable an unknown proxy.
        return

    try:
        PROXY_BACKUP.unlink()
    except OSError:
        pass


def is_proxy_intact(host: str = "127.0.0.1", port: int = PROXY_PORT) -> bool:
    """Verify the Windows user proxy registry still points to StudyLock."""
    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
            0,
            winreg.KEY_READ,
        )
        enabled = int(winreg.QueryValueEx(key, "ProxyEnable")[0])
        server = str(winreg.QueryValueEx(key, "ProxyServer")[0])
        winreg.CloseKey(key)
        return enabled == 1 and server.strip() == f"{host}:{port}"
    except Exception:
        return False


def _valid_static_servers(servers):
    if not isinstance(servers, list) or not servers:
        return False
    try:
        return all(isinstance(ip, str) and str(IPv4Address(ip)) == ip for ip in servers)
    except ValueError:
        return False


def apply_family_dns() -> tuple[bool, str]:
    """Apply Family DNS only to adapters with a reliable, restorable pre-session snapshot."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)

    if DNS_BACKUP.exists():
        try:
            snapshot = json.loads(DNS_BACKUP.read_text(encoding="utf-8"))
            if not isinstance(snapshot, dict) or snapshot.get("version") != 2:
                return False, "Existing DNS backup is legacy or invalid; refusing to overwrite unknown settings."
            names = snapshot.get("interfaces")
            adapters = snapshot.get("adapters")
            if not isinstance(names, list) or not isinstance(adapters, dict):
                return False, "Existing DNS backup is incomplete; refusing to change network settings."
            if not names or not all(isinstance(n, str) and n.strip() for n in names):
                return False, "Invalid adapter list. Original DNS backup retained."
            for name in names:
                entry = adapters.get(name)
                if not isinstance(entry, dict):
                    return False, "Existing DNS backup is incomplete; refusing to change network settings."
                if entry.get("mode") not in ("dhcp", "static"):
                    return False, "Original DNS mode is unknown for at least one adapter."
                if entry.get("mode") == "static" and not _valid_static_servers(entry.get("servers")):
                    return False, "Original static DNS servers are missing from the backup."
        except (OSError, TypeError, json.JSONDecodeError):
            return False, "Could not read the existing DNS backup; refusing to change network settings."
    else:
        names = _interface_names()
        captured = {name: _capture_adapter_dns(name) for name in names}
        adapters = {
            name: state
            for name, state in captured.items()
            if state.get("mode") in ("dhcp", "static")
            and (state.get("mode") != "static" or _valid_static_servers(state.get("servers")))
        }
        names = list(adapters)
        if not names:
            return False, "Could not safely identify any adapter's original DNS settings."

        snapshot = {
            "version": 2,
            "mode": "per_adapter_restore",
            "interfaces": names,
            "adapters": adapters,
            "family_dns": list(FAMILY_DNS),
        }
        try:
            write_record(DNS_BACKUP, json.dumps(snapshot, indent=2).encode("utf-8"))
        except OSError as exc:
            return False, f"Could not save DNS backup; network settings were not changed: {exc}"

    ok_any = False
    for name in names:
        c1, _ = _run(
            ["netsh", "interface", "ip", "set", "dns", f"name={name}", "static", FAMILY_DNS[0], "primary"]
        )
        if c1 != 0:
            continue
        c2, _ = _run(
            ["netsh", "interface", "ip", "add", "dns", f"name={name}", FAMILY_DNS[1], "index=2"]
        )
        ok_any = True
        if c2 != 0:
            # Keep the snapshot; cleanup will restore the original config.
            continue

    _run(["ipconfig", "/flushdns"])
    if ok_any:
        return True, "Family DNS applied (CleanBrowsing Family)."
    return False, "Family DNS failed - run as Administrator."


def restore_dns_to_normal() -> None:
    """Restore only adapters whose original DNS settings were captured by StudyLock."""
    if not DNS_BACKUP.exists():
        return

    try:
        data = json.loads(DNS_BACKUP.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return
        names = data.get("interfaces")
        adapters = data.get("adapters")
        if not isinstance(names, list) or not isinstance(adapters, dict):
            return
        if not names or not all(isinstance(n, str) and n.strip() for n in names):
            return
        if any(name not in adapters or not isinstance(adapters[name], dict) for name in names):
            return
        version = data.get("version")
        for name in names:
            entry = adapters[name]
            mode = entry.get("mode")
            servers = entry.get("servers") or []
            if mode == "static" and _valid_static_servers(servers):
                continue
            if mode == "dhcp" and version == 2:
                continue
            # Legacy snapshots used "dhcp" as a fallback when inspection failed.
            # That is ambiguous, so keep the backup rather than resetting the adapter.
            return
    except (OSError, TypeError, json.JSONDecodeError):
        # A corrupt or incomplete snapshot must not reset adapters to DHCP.
        return

    restore_ok = True

    def restore_command(args: list[str]) -> None:
        nonlocal restore_ok
        try:
            code, _ = _run(args)
            if code != 0:
                restore_ok = False
        except Exception:
            restore_ok = False

    for name in names:
        prev = adapters[name]
        servers = prev.get("servers") or []
        if prev.get("mode") == "static" and servers:
            restore_command(
                ["netsh", "interface", "ip", "set", "dns", f"name={name}", "static", servers[0], "primary"]
            )
            for idx, ip in enumerate(servers[1:], start=2):
                restore_command(
                    ["netsh", "interface", "ip", "add", "dns", f"name={name}", ip, f"index={idx}"]
                )
        else:
            restore_command(["netsh", "interface", "ip", "set", "dns", f"name={name}", "dhcp"])

    if not restore_ok:
        # Keep the original snapshot so a later cleanup/manual recovery can retry.
        return

    _run(["ipconfig", "/flushdns"])
    try:
        DNS_BACKUP.unlink()
    except OSError:
        pass


def set_system_proxy(
    enable: bool,
    host: str = "127.0.0.1",
    port: int = PROXY_PORT,
    *,
    snapshot: bool = True,
) -> tuple[bool, str]:
    try:
        import winreg

        if enable and not snapshot and _proxy_record() is None:
            return False, "Cannot repair the proxy without the original StudyLock backup."
        if enable and snapshot and not snapshot_proxy():
            return False, "Could not safely save your existing proxy settings; proxy was not changed."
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
    """Full cleanup when a study session ends."""
    try:
        restore_proxy_from_snapshot()
    finally:
        restore_dns_to_normal()
    _run(["ipconfig", "/flushdns"])


class _ReusableThreadingTCPServer(socketserver.ThreadingTCPServer):
    request_queue_size = 64
    allow_reuse_address = True
    daemon_threads = True


class _AllowlistProxyHandler(socketserver.StreamRequestHandler):
    # The relay reads from the socket directly. Never prefetch the start of
    # a prompt body or TLS handshake into a separate buffered header reader.
    rbufsize = 0
    allowed: set[str] = set()
    blocked_domains: set[str] = set()
    blocked_keywords: list[str] = []
    allowlist_mode: bool = True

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

            raw_headers: list[bytes] = []
            while True:
                h = self.rfile.readline(65537)
                if not h or h in (b"\r\n", b"\n"):
                    break
                if not h.lower().startswith(b"proxy-connection:"):
                    raw_headers.append(h)

            host = ""
            port = 80
            path = "/"
            if method == "CONNECT":
                hostport = target.split(":")
                host = hostport[0].lower()
                port = int(hostport[1]) if len(hostport) > 1 else 443
            else:
                parsed = urlparse(target)
                host = (parsed.hostname or "").lower()
                port = parsed.port or (443 if parsed.scheme == "https" else 80)
                path = parsed.path or "/"
                if parsed.query:
                    path += "?" + parsed.query

            reason = self._block_reason(host, target)
            if reason:
                body = f"Blocked by StudyLock - {reason}\r\n".encode("utf-8", errors="ignore")
                self.wfile.write(
                    b"HTTP/1.1 403 Forbidden\r\nContent-Type: text/plain; charset=utf-8\r\n"
                    b"Connection: close\r\n\r\n" + body
                )
                return

            if method == "CONNECT":
                self._tunnel(host, port)
            else:
                self._forward_http(method, host, port, path, raw_headers)
        except Exception:
            return

    def _matches_domain(self, host: str, domain_set: set[str]) -> bool:
        host = host.lower().strip(".")
        for d in domain_set:
            d = d.lower().strip(".")
            if host == d or host.endswith("." + d):
                return True
        return False

    def _block_reason(self, host: str, target: str) -> str | None:
        if not host:
            return "missing host"
        if host in ("localhost", "127.0.0.1"):
            return None
        # 1) Explicit custom blocked domains always win
        if self.blocked_domains and self._matches_domain(host, self.blocked_domains):
            return f"domain blocked ({host})"
        # 2) Custom blocked keywords in host or URL target always win
        haystack = f"{host} {target}".lower()
        for kw in self.blocked_keywords:
            if kw and kw in haystack:
                return f"keyword blocked ({kw})"
        # 3) Allowlist check when enabled
        if self.allowlist_mode and not self._matches_domain(host, self.allowed):
            return "site not on your allow list"
        return None

    def _tunnel(self, host: str, port: int) -> None:
        try:
            remote = socket.create_connection((host, port), timeout=12)
        except Exception:
            self.wfile.write(b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n")
            return
        self.wfile.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
        self.wfile.flush()
        self._relay(self.connection, remote)

    def _forward_http(
        self,
        method: str,
        host: str,
        port: int,
        path: str,
        headers: list[bytes],
    ) -> None:
        try:
            remote = socket.create_connection((host, port), timeout=12)
        except Exception:
            self.wfile.write(b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n")
            return
        req_head = f"{method} {path} HTTP/1.1\r\n".encode("iso-8859-1")
        has_host = any(h.lower().startswith(b"host:") for h in headers)
        if not has_host:
            headers.insert(0, f"Host: {host}\r\n".encode("iso-8859-1"))
        payload = req_head + b"".join(headers) + b"Connection: close\r\n\r\n"
        try:
            remote.sendall(payload)
        except Exception:
            remote.close()
            return
        self._relay(self.connection, remote)

    def _relay(self, client: socket.socket, remote: socket.socket) -> None:
        """Non-blocking buffered relay so heavy PDFs/videos never fail on BlockingIOError."""
        client.setblocking(False)
        remote.setblocking(False)
        buf_to_remote = bytearray()
        buf_to_client = bytearray()
        max_buf = 262144
        client_eof = remote_eof = sent_fin = False
        try:
            while True:
                rlist: list[socket.socket] = []
                wlist: list[socket.socket] = []
                # EOF means no more incoming bytes. Bytes read on the previous
                # iteration still have to reach their destination before closing.
                if remote_eof and not buf_to_client:
                    break
                if client_eof and not buf_to_remote and not sent_fin and not remote_eof:
                    try:
                        remote.shutdown(socket.SHUT_WR)
                    except OSError:
                        break
                    sent_fin = True
                if not client_eof and not remote_eof and len(buf_to_remote) < max_buf:
                    rlist.append(client)
                if not remote_eof and len(buf_to_client) < max_buf:
                    rlist.append(remote)
                if buf_to_remote and not remote_eof:
                    wlist.append(remote)
                if buf_to_client:
                    wlist.append(client)

                r, w, x = select.select(rlist, wlist, [client, remote], 900)
                if x or (not r and not w):
                    break

                if client in r:
                    try:
                        chunk = client.recv(65536)
                        if not chunk:
                            client_eof = True
                        else:
                            buf_to_remote.extend(chunk)
                    except BlockingIOError:
                        pass
                    except OSError:
                        break

                if remote in r:
                    try:
                        chunk = remote.recv(65536)
                        if not chunk:
                            remote_eof = True
                        else:
                            buf_to_client.extend(chunk)
                    except BlockingIOError:
                        pass
                    except OSError:
                        break

                if not remote_eof and remote in w and buf_to_remote:
                    try:
                        sent = remote.send(buf_to_remote)
                        if sent > 0:
                            del buf_to_remote[:sent]
                    except BlockingIOError:
                        pass
                    except OSError:
                        break

                if client in w and buf_to_client:
                    try:
                        sent = client.send(buf_to_client)
                        if sent > 0:
                            del buf_to_client[:sent]
                    except BlockingIOError:
                        pass
                    except OSError:
                        break
        finally:
            try:
                remote.close()
            except Exception:
                pass


def study_service_hosts(sites: set[str]) -> set[str]:
    """Companion endpoints for an explicitly selected chat service.

    Work on the user's choices before adding the proxy's baseline domains.
    A dependency must never recursively enable another service.
    """
    hosts = set()
    if "youtube.com" in sites:
        hosts.update({"googlevideo.com", "ytimg.com", "yt3.ggpht.com",
                      "yt3.googleusercontent.com", "accounts.google.com"})
    if "gemini.google.com" in sites:
        hosts.update({
            "accounts.google.com", "apis.google.com", "ogs.google.com",
            "bard.google.com", "clients1.google.com", "clients4.google.com",
            "content.google.com",
            "clients6.google.com", "upload.google.com", "push.google.com",
            "lh3.google.com", "googleusercontent.com", "usercontent.google.com",
        })
    if sites & {"chatgpt.com", "chat.openai.com", "openai.com"}:
        hosts.update({
            "chatgpt.com", "chat.openai.com", "auth.openai.com", "auth0.openai.com",
            "api.openai.com", "oaistatic.com", "oaiusercontent.com", "oaistatsig.com",
            "cdn.openaimerge.com", "challenges.cloudflare.com", "workos.imgix.net",
            "lh3.googleusercontent.com", "avatars.githubusercontent.com", "gravatar.com",
        })
    return hosts


class AllowlistProxy:
    def __init__(
        self,
        allowed_domains: list[str],
        port: int = PROXY_PORT,
        *,
        blocked_domains: list[str] | None = None,
        blocked_keywords: list[str] | None = None,
        allowlist_mode: bool = True,
    ):
        self.port = port
        self.allowlist_mode = allowlist_mode
        self.allowed = {d.lower().strip().strip(".") for d in allowed_domains if d.strip()}
        self.allowed.update(study_service_hosts(self.allowed))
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
        self._base_allowed = set(self.allowed)
        self._rest_music_domains = {
            "spotify.com",
            "scdn.co",
            "spotifycdn.com",
            "spotifycdn.net",
            "spotifycdn.co",
            "pscdn.co",
            "spotify.link",
        }
        self.blocked_domains = {
            d.lower().strip().removeprefix("http://").removeprefix("https://").split("/")[0]
            for d in (blocked_domains or [])
            if d.strip()
        }
        self.blocked_keywords = [
            k.lower().strip() for k in (blocked_keywords or []) if k.strip()
        ]
        self._server: _ReusableThreadingTCPServer | None = None
        self._thread: threading.Thread | None = None

    def set_rest_music_access(self, enabled: bool) -> None:
        """Temporarily allow Spotify delivery domains while the protected break is active.

        Explicit user-blocked domains still take precedence in the proxy handler.
        Domains already present in the user's allowlist are never removed.
        """
        if not self.allowlist_mode:
            return
        if enabled:
            self.allowed.update(self._rest_music_domains)
        else:
            self.allowed.difference_update(self._rest_music_domains - self._base_allowed)

    def start(self) -> tuple[bool, str]:
        try:
            handler = type(
                "Handler",
                (_AllowlistProxyHandler,),
                {
                    "allowed": self.allowed,
                    "blocked_domains": self.blocked_domains,
                    "blocked_keywords": self.blocked_keywords,
                    "allowlist_mode": self.allowlist_mode,
                },
            )
            self._server = _ReusableThreadingTCPServer(("127.0.0.1", self.port), handler)
            self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
            self._thread.start()
            ok, msg = set_system_proxy(True, "127.0.0.1", self.port, snapshot=True)
            if not ok:
                self.stop()
                return False, msg
            return True, f"StudyLock proxy on 127.0.0.1:{self.port}"
        except Exception as e:
            return False, f"Proxy start failed: {e}"

    def stop(self) -> None:
        restore_proxy_from_snapshot()
        if self._server:
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception:
                pass
            self._server = None
