from __future__ import annotations

import http.server
import hashlib
import hmac
import json
import os
import re
import secrets
import socket
import socketserver
import subprocess
import threading
import time
from typing import Callable
from urllib.parse import parse_qs, urlparse

PHONE_PORT = 17891
FIREWALL_RULE_NAME = "StudyLock Phone Companion"

DEFAULT_ANDROID_SOCIAL_PACKAGES: list[str] = [
    "com.instagram.android",
    "com.instagram.barcelona",
    "com.zhiliaoapp.musically",
    "com.ss.android.ugc.trill",
    "com.google.android.youtube",
    "com.reddit.frontpage",
    "com.twitter.android",
    "com.facebook.katana",
    "com.facebook.orca",
    "com.snapchat.android",
    "com.discord",
    "tv.twitch.android.app",
    "com.netflix.mediaclient",
    "com.pinterest",
    "org.telegram.messenger",
]

_CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
_PKG_RE = re.compile(r"([a-zA-Z0-9_]+(?:\.[a-zA-Z0-9_]+)+)/")


def _run_hidden(cmd: list[str], timeout: float = 6.0) -> tuple[int, str]:
    try:
        p = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
            creationflags=_CREATE_NO_WINDOW,
        )
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except Exception as e:
        return 1, str(e)


def get_lan_ip() -> str:
    """Detect the PC's local Wi-Fi / LAN IPv4 address without sending network traffic."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        try:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
        finally:
            s.close()
    except Exception:
        pass
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    return "127.0.0.1"


def _discovery_mac(token: str, kind: str, nonce: str) -> str:
    return hmac.new(bytes.fromhex(token), f"StudyLock/1/{kind}/{nonce}".encode("ascii"), hashlib.sha256).hexdigest()


def discovery_reply(token: str, request: bytes) -> bytes | None:
    # No session token or address is broadcast. Only a peer with the QR secret
    # can solicit or validate a response. The source address is the new PC IP.
    try:
        prefix, nonce, proof = request.decode("ascii").split(" ")
        if prefix != "SL1" or not re.fullmatch(r"[0-9a-f]{32}", nonce):
            return None
        if not hmac.compare_digest(proof, _discovery_mac(token, "find", nonce)):
            return None
        return f"SL1 {nonce} {_discovery_mac(token, 'here', nonce)}".encode("ascii")
    except (ValueError, UnicodeError):
        return None


def add_firewall_rule(port: int = PHONE_PORT) -> bool:
    """Best-effort inbound TCP firewall rule on Windows so phones on Wi-Fi can connect."""
    if os.name != "nt":
        return False
    remove_firewall_rule()
    code, _ = _run_hidden(
        [
            "netsh",
            "advfirewall",
            "firewall",
            "add",
            "rule",
            f"name={FIREWALL_RULE_NAME}",
            "dir=in",
            "action=allow",
            "protocol=TCP",
            f"localport={port}",
            "remoteip=localsubnet",
        ]
    )
    if code == 0:
        # Same exact rule name so normal and emergency cleanup remove both.
        _run_hidden(["netsh", "advfirewall", "firewall", "add", "rule",
                     f"name={FIREWALL_RULE_NAME}", "dir=in", "action=allow",
                     "protocol=UDP", f"localport={port}", "remoteip=localsubnet"])
    return code == 0


def remove_firewall_rule() -> None:
    if os.name != "nt":
        return
    _run_hidden(
        [
            "netsh",
            "advfirewall",
            "firewall",
            "delete",
            "rule",
            f"name={FIREWALL_RULE_NAME}",
        ]
    )


def make_qr_matrix(data: str) -> list[list[bool]] | None:
    """Return a 2D boolean QR matrix using the lightweight `qrcode` package (no Pillow needed)."""
    try:
        import qrcode

        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=1,
            border=4,
        )
        qr.add_data(data)
        qr.make(fit=True)
        return qr.get_matrix()
    except Exception:
        return None


def draw_qr_on_canvas(
    canvas,
    data: str,
    *,
    size: int = 196,
    fg: str = "#EAE6DF",
    bg: str = "#161920",
) -> bool:
    """Render a crisp QR code directly onto a Tkinter Canvas. Returns False if `qrcode` is missing."""
    matrix = make_qr_matrix(data)
    canvas.delete("all")
    if not matrix:
        canvas.configure(bg=bg)
        canvas.create_rectangle(4, 4, size - 4, size - 4, outline="#D4A373", width=1)
        canvas.create_text(
            size // 2,
            size // 2 - 14,
            text="Install QR support:",
            fill="#EAE6DF",
            font=("Segoe UI", 9, "bold"),
        )
        canvas.create_text(
            size // 2,
            size // 2 + 8,
            text="pip install qrcode",
            fill="#D4A373",
            font=("Consolas", 9, "bold"),
        )
        canvas.create_text(
            size // 2,
            size // 2 + 30,
            text="(or type the URL below)",
            fill="#9AA0A6",
            font=("Segoe UI", 8),
        )
        return False

    n = len(matrix)
    cell = max(2, size // n)
    actual = cell * n
    pad = max(0, (size - actual) // 2)
    # High-contrast light card behind QR for reliable phone camera scanning in dark rooms
    canvas.configure(bg="#EAE6DF")
    canvas.create_rectangle(0, 0, size, size, fill="#EAE6DF", outline="")
    for r, row in enumerate(matrix):
        y0 = pad + r * cell
        y1 = y0 + cell
        for c, val in enumerate(row):
            if val:
                x0 = pad + c * cell
                canvas.create_rectangle(x0, y0, x0 + cell, y1, fill="#0E1014", outline="")
    return True


_MOBILE_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover" />
<meta name="theme-color" content="#0E1014" />
<meta name="apple-mobile-web-app-capable" content="yes" />
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent" />
<title>StudyLock Phone</title>
<style>
  :root {
    --bg: #0E1014;
    --card: #161920;
    --input: #1E222B;
    --fg: #EAE6DF;
    --muted: #9AA0A6;
    --sage: #81B29A;
    --amber: #D4A373;
    --danger: #E07A5F;
  }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  html, body {
    margin: 0; padding: 0; height: 100%; width: 100%;
    background: var(--bg); color: var(--fg);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    overflow: hidden; user-select: none;
  }
  .wrap {
    height: 100%; width: 100%; display: flex; flex-direction: column;
    justify-content: space-between; align-items: center;
    padding: 20px 18px 22px; text-align: center;
  }
  .top { width: 100%; display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .badge {
    font-size: 12px; font-weight: 700; letter-spacing: 0.08em; color: var(--sage);
    display: inline-flex; align-items: center; gap: 6px;
  }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--sage); }
  .badge.warn { color: var(--amber); }
  .badge.warn .dot { background: var(--amber); }
  .btn-sm {
    background: var(--card); color: var(--fg); border: 1px solid #262B36;
    border-radius: 10px; padding: 7px 11px; font-size: 12px; font-weight: 600;
  }
  .center { display: flex; flex-direction: column; align-items: center; width: 100%; max-width: 420px; }
  .title { font-size: 18px; font-weight: 700; margin: 0 0 10px; color: var(--fg); }
  .clock {
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: clamp(48px, 14vw, 72px); font-weight: 700;
    letter-spacing: 0.03em; margin: 6px 0; color: var(--fg);
  }
  .clock.hidden { display: none; }
  .zen-ring {
    width: 170px; height: 170px; border-radius: 50%;
    border: 5px solid var(--sage); background: var(--card);
    display: none; align-items: center; justify-content: center;
    margin: 10px 0; animation: breathe 8s ease-in-out infinite;
    color: var(--muted); font-weight: 700; font-size: 15px;
  }
  .zen-ring.show { display: flex; }
  @keyframes breathe {
    0%, 100% { transform: scale(0.92); border-color: var(--sage); }
    50% { transform: scale(1.05); border-color: var(--amber); }
  }
  .bar-bg { width: 100%; height: 6px; background: var(--input); border-radius: 99px; overflow: hidden; margin: 8px 0 6px; }
  .bar-fg { height: 100%; width: 0%; background: var(--sage); transition: width 0.5s linear; }
  .sub { font-size: 13px; color: var(--muted); margin: 4px 0; }
  .alert {
    margin-top: 10px; padding: 10px 12px; border-radius: 10px; width: 100%;
    background: rgba(224, 122, 95, 0.14); border: 1px solid var(--danger);
    color: var(--danger); font-size: 13px; font-weight: 600; display: none;
  }
  .alert.show { display: block; }
  .plan {
    margin-top: 10px; padding: 10px 12px; border-radius: 10px; width: 100%;
    background: var(--card); color: var(--muted); font-size: 12px; line-height: 1.4;
  }
  .park-row { display: flex; gap: 6px; width: 100%; margin-top: 14px; }
  .park-in {
    flex: 1; background: var(--input); color: var(--fg); border: 1px solid #2A303C;
    border-radius: 10px; padding: 10px 12px; font-size: 14px; outline: none;
  }
  .park-btn {
    background: var(--sage); color: #0E1014; border: none; border-radius: 10px;
    padding: 0 14px; font-weight: 700; font-size: 13px;
  }
  .bottom { width: 100%; max-width: 420px; display: flex; flex-direction: column; gap: 8px; }
  .lock-tip {
    background: var(--card); border-radius: 12px; padding: 10px 12px;
    font-size: 11.5px; color: var(--muted); text-align: left; line-height: 1.45;
  }
  .lock-tip b { color: var(--amber); }
  .row-actions { display: flex; gap: 8px; justify-content: center; flex-wrap: wrap; }
  .done-box {
    display: none; background: var(--card); border: 1px solid var(--sage);
    border-radius: 16px; padding: 24px 18px; width: 100%; max-width: 400px;
  }
  .done-box.show { display: block; }
  .park-list { text-align: left; margin-top: 12px; font-size: 13px; color: var(--fg); max-height: 160px; overflow-y: auto; }
</style>
</head>
<body>
<div class="wrap">
  <div class="top">
    <div id="badge" class="badge"><span class="dot"></span><span id="badgeTxt">PHONE LOCKED</span></div>
    <div style="display:flex;gap:6px;">
      <button class="btn-sm" id="zenBtn">Zen</button>
      <button class="btn-sm" id="fsBtn">Fullscreen</button>
    </div>
  </div>

  <div class="center" id="activeView">
    <p class="title" id="blockTitle">StudyLock</p>
    <div class="clock" id="clock">--:--:--</div>
    <div class="zen-ring" id="zenRing">Deep Focus</div>
    <div class="bar-bg"><div class="bar-fg" id="barFg"></div></div>
    <div class="sub" id="subTxt">Synced with your Windows PC · Keep this screen open</div>
    <div class="alert" id="alertBox"></div>
    <div class="plan" id="planBox" style="display:none;"></div>
    <div class="park-row">
      <input class="park-in" id="parkIn" type="text" placeholder="Park a thought to Windows..." />
      <button class="park-btn" id="parkBtn">Park</button>
    </div>
  </div>

  <div class="done-box" id="doneView">
    <h2 style="margin:0 0 6px;color:var(--sage);">Session Complete</h2>
    <p class="sub" id="doneSub">Your phone & PC are unlocked.</p>
    <div class="park-list" id="donePark"></div>
  </div>

  <div class="bottom">
    <div class="row-actions">
      <button class="btn-sm" id="androidBtn">Open Android companion</button>
      <a class="btn-sm" style="text-decoration:none;color:var(--amber);" href="shortcuts://run-shortcut?name=StudyLockOn">iOS Focus Shortcut</a>
      <button class="btn-sm" id="dimBtn">OLED Dim</button>
    </div>
    <div class="lock-tip">
      <b>Hard-Lock This Phone:</b><br/>
      • <b>Android:</b> Tap Recents → App Icon → <b>Pin</b> (blocks switching apps).<br/>
      • <b>iPhone:</b> Triple-click Side Button → <b>Guided Access</b>.<br/>
      Leaving this screen pauses your Windows study timer immediately.
    </div>
  </div>
</div>

<script>
(function() {
  const params = new URLSearchParams(window.location.search);
  const token = params.get("t") || "";
  const q = "?t=" + encodeURIComponent(token);

  let state = null;
  let serverOffset = 0;
  let zenMode = false;
  let dimmed = false;
  let wakeLock = null;
  let ended = false;

  const clockEl = document.getElementById("clock");
  const zenRing = document.getElementById("zenRing");
  const barFg = document.getElementById("barFg");
  const subTxt = document.getElementById("subTxt");
  const alertBox = document.getElementById("alertBox");
  const planBox = document.getElementById("planBox");
  const titleEl = document.getElementById("blockTitle");
  const badge = document.getElementById("badge");
  const badgeTxt = document.getElementById("badgeTxt");
  const activeView = document.getElementById("activeView");
  const doneView = document.getElementById("doneView");
  const donePark = document.getElementById("donePark");

  async function requestWake() {
    if ("wakeLock" in navigator) {
      try { wakeLock = await navigator.wakeLock.request("screen"); } catch (e) {}
    }
  }
  requestWake();

  function fmt(sec) {
    sec = Math.max(0, Math.floor(sec));
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    const s = sec % 60;
    const p = n => String(n).padStart(2, "0");
    return `${p(h)}:${p(m)}:${p(s)}`;
  }

  function showAlert(msg) {
    if (!msg) { alertBox.classList.remove("show"); return; }
    alertBox.textContent = msg;
    alertBox.classList.add("show");
  }

  function sendBreach(reason) {
    if (ended) return;
    const payload = JSON.stringify({ source: "browser", reason: reason || "Switched away from StudyLock" });
    if (navigator.sendBeacon) {
      navigator.sendBeacon("/api/breach" + q, new Blob([payload], { type: "application/json" }));
    } else {
      fetch("/api/breach" + q, { method: "POST", body: payload, keepalive: true }).catch(() => {});
    }
  }

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      sendBreach("Phone left StudyLock screen");
    } else {
      requestWake();
      sendHeartbeat(true);
    }
  });
  window.addEventListener("pagehide", () => sendBreach("Closed StudyLock phone tab"));

  async function sendHeartbeat(visible) {
    if (ended) return;
    try {
      const r = await fetch("/api/heartbeat" + q, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ visible: !!visible })
      });
      if (r.ok) {
        const data = await r.json();
        applyState(data);
      }
    } catch (e) {
      badge.classList.add("warn");
      badgeTxt.textContent = "RECONNECTING...";
    }
  }

  async function fetchState() {
    try {
      const r = await fetch("/api/state" + q, { cache: "no-store" });
      if (!r.ok) return;
      const data = await r.json();
      applyState(data);
    } catch (e) {}
  }

  function applyState(data) {
    if (!data || !data.ok) return;
    state = data;
    serverOffset = data.now_unix - (Date.now() / 1000);
    titleEl.textContent = data.block_name || "StudyLock";

    if (data.if_then || data.stake_note) {
      planBox.style.display = "block";
      planBox.textContent = (data.if_then ? "Plan: " + data.if_then : "") +
        (data.stake_note ? (data.if_then ? " · " : "") + "Stake: " + data.stake_note : "");
    }

    if (data.ended) {
      ended = true;
      activeView.style.display = "none";
      doneView.classList.add("show");
      badge.classList.remove("warn");
      badgeTxt.textContent = "UNLOCKED";
      if (data.parking_lot && data.parking_lot.length) {
        donePark.innerHTML = "<b style='color:var(--amber)'>Parked thoughts:</b><br/>" +
          data.parking_lot.map(x => "• " + x.replace(/</g, "&lt;")).join("<br/>");
      }
      return;
    }

    if (data.paused) {
      badge.classList.add("warn");
      badgeTxt.textContent = "TIMER PAUSED";
      showAlert("Phone distraction detected — return to this screen to resume the Windows timer.");
    } else if (data.breached) {
      badge.classList.add("warn");
      badgeTxt.textContent = "PHONE ALERT";
      showAlert("Phone distraction detected. The Windows timer is continuing.");
    } else {
      badge.classList.remove("warn");
      badgeTxt.textContent = data.mode === "flowtime" ? "FLOWTIME LOCKED" : "PHONE LOCKED";
      showAlert("");
    }
  }

  function renderClock() {
    if (!state || ended) return;
    const now = (Date.now() / 1000) + serverOffset;
    if (state.mode === "flowtime") {
      const el = Math.max(0, now - state.start_unix);
      clockEl.textContent = fmt(el);
      const pct = Math.min(100, ((el % 3600) / 3600) * 100);
      barFg.style.width = pct.toFixed(1) + "%";
      subTxt.textContent = `Flowtime synced · ${Math.floor(el / 60)} min studied`;
    } else {
      const left = Math.max(0, state.end_unix - now);
      const total = Math.max(1, state.end_unix - state.start_unix);
      const pct = Math.min(100, Math.max(0, (1 - left / total) * 100));
      clockEl.textContent = fmt(left);
      barFg.style.width = pct.toFixed(1) + "%";
      subTxt.textContent = `${Math.floor(pct)}% complete · Keep phone locked here`;
    }
  }

  document.getElementById("zenBtn").addEventListener("click", () => {
    zenMode = !zenMode;
    clockEl.classList.toggle("hidden", zenMode);
    zenRing.classList.toggle("show", zenMode);
  });

  document.getElementById("fsBtn").addEventListener("click", () => {
    const el = document.documentElement;
    if (!document.fullscreenElement && el.requestFullscreen) {
      el.requestFullscreen().catch(() => {});
    } else if (document.exitFullscreen) {
      document.exitFullscreen().catch(() => {});
    }
    requestWake();
  });

  document.getElementById("androidBtn").addEventListener("click", () => {
    const target = "studylock://pair?url=" + encodeURIComponent(window.location.href);
    window.location.href = target;
  });

  document.getElementById("dimBtn").addEventListener("click", () => {
    dimmed = !dimmed;
    document.body.style.opacity = dimmed ? "0.35" : "1";
  });

  async function parkThought() {
    const inp = document.getElementById("parkIn");
    const val = (inp.value || "").trim();
    if (!val) return;
    inp.value = "";
    try {
      await fetch("/api/park" + q, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: val })
      });
      subTxt.textContent = "Parked to your Windows Parking Lot.";
    } catch (e) {}
  }
  document.getElementById("parkBtn").addEventListener("click", parkThought);
  document.getElementById("parkIn").addEventListener("keydown", e => {
    if (e.key === "Enter") parkThought();
  });

  sendHeartbeat(!document.hidden);
  setInterval(() => {
    if (!ended) sendHeartbeat(!document.hidden);
  }, 2000);
  setInterval(renderClock, 500);
  fetchState();
})();
</script>
</body>
</html>
"""


class _ReusableHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class PhoneLockServer:
    """Local Wi-Fi companion server providing QR pairing, synced black timer & anti-cheat heartbeat."""

    def __init__(
        self,
        *,
        block_name: str,
        mode: str,
        start_unix: float,
        end_unix: float,
        if_then: str = "",
        stake_note: str = "",
        port: int = PHONE_PORT,
        on_park: Callable[[str], None] | None = None,
        android_companion: dict | None = None,
        token: str | None = None,
    ) -> None:
        self.port = port
        self.token = token if token and re.fullmatch(r"[0-9a-f]{32}", token) else secrets.token_hex(16)
        self.lan_ip = get_lan_ip()
        self.url = f"http://{self.lan_ip}:{self.port}/?t={self.token}"
        self._on_park = on_park
        self._lock = threading.Lock()
        self._server: _ReusableHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._firewall_added = False
        self._discovery: socketserver.UDPServer | None = None

        self._state = {
            "block_name": block_name or "StudyLock",
            "mode": mode or "countdown",
            "start_unix": float(start_unix),
            "end_unix": float(end_unix),
            "if_then": if_then or "",
            "stake_note": stake_note or "",
            "android_companion": dict(android_companion or {}),
            "paired": False,
            "connected": False,
            "breached": False,
            "breach_count": 0,
            "breach_reason": "",
            "last_seen": 0.0,
            "native_last_seen": 0.0,
            "native_connected": False,
            "paused": False,
            "ended": False,
            "held": True,
            "parking_lot": [],
        }

    def refresh_pairing_address(self) -> None:
        # The listener already uses all interfaces. Re-read DHCP after sleep
        # without changing the token and disconnecting a valid APK.
        address = get_lan_ip()
        if address != "127.0.0.1":
            self.lan_ip = address
            self.url = f"http://{address}:{self.port}/?t={self.token}"

    def start(self) -> tuple[bool, str]:
        try:
            self._firewall_added = add_firewall_rule(self.port)
            parent = self

            class Handler(http.server.BaseHTTPRequestHandler):
                def log_message(self, _fmt, *_args) -> None:
                    return

                def _check_token(self) -> bool:
                    qs = parse_qs(urlparse(self.path).query)
                    tok = (qs.get("t") or [""])[0]
                    return hmac.compare_digest(tok.encode("utf-8"), parent.token.encode("ascii"))

                def _send_json(self, code: int, payload: dict) -> None:
                    raw = json.dumps(payload).encode("utf-8")
                    self.send_response(code)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)

                def _read_json(self) -> dict:
                    try:
                        n = int(self.headers.get("Content-Length", "0") or 0)
                        if n <= 0 or n > 65536:
                            return {}
                        body = self.rfile.read(n)
                        data = json.loads(body.decode("utf-8", errors="ignore"))
                        return data if isinstance(data, dict) else {}
                    except Exception:
                        return {}

                def do_GET(self) -> None:
                    parsed = urlparse(self.path)
                    if parsed.path in ("/", "/index.html"):
                        if not self._check_token():
                            self.send_response(403)
                            self.send_header("Content-Type", "text/plain; charset=utf-8")
                            self.send_header("Cache-Control", "no-store")
                            self.end_headers()
                            self.wfile.write(
                                b"This pairing link has expired. Close this tab. On the PC, reopen "
                                b"StudyLock, click Phone QR and scan the code now displayed. "
                                b"If the desktop is stuck, use StudyLock Emergency Restore from Start."
                            )
                            return
                        raw = _MOBILE_HTML.encode("utf-8")
                        self.send_response(200)
                        self.send_header("Content-Type", "text/html; charset=utf-8")
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("Content-Length", str(len(raw)))
                        self.end_headers()
                        self.wfile.write(raw)
                        return

                    if parsed.path == "/api/state":
                        if not self._check_token():
                            self._send_json(403, {"ok": False})
                            return
                        self._send_json(200, parent.snapshot_payload())
                        return

                    self.send_response(404)
                    self.end_headers()

                def do_POST(self) -> None:
                    parsed = urlparse(self.path)
                    if not self._check_token():
                        self._send_json(403, {"ok": False})
                        return

                    data = self._read_json()
                    if parsed.path == "/api/heartbeat":
                        visible = bool(data.get("visible", True))
                        parent._handle_heartbeat(visible)
                        self._send_json(200, parent.snapshot_payload())
                        return

                    if parsed.path == "/api/native_heartbeat":
                        visible = bool(data.get("visible", True))
                        parent._handle_native_heartbeat(visible)
                        self._send_json(200, parent.snapshot_payload())
                        return

                    if parsed.path == "/api/breach":
                        reason = str(data.get("reason") or "Phone left StudyLock screen")
                        parent._handle_breach(reason, browser=data.get("source") == "browser")
                        self._send_json(200, {"ok": True})
                        return

                    if parsed.path == "/api/park":
                        text = str(data.get("text") or "").strip()
                        if text:
                            parent._handle_park(text)
                        self._send_json(200, {"ok": True})
                        return

                    self.send_response(404)
                    self.end_headers()

            self._server = _ReusableHTTPServer(("0.0.0.0", self.port), Handler)
            self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
            self._thread.start()
            # DHCP discovery is optional: an existing address still works if
            # UDP is blocked by the router or an enterprise firewall.
            if self.port:
                try:
                    class DiscoveryHandler(socketserver.BaseRequestHandler):
                        def handle(self) -> None:
                            data, sock = self.request
                            if len(data) != 101 or parent.snapshot_payload()["ended"]:
                                return
                            reply = discovery_reply(parent.token, data)
                            if reply is not None:
                                sock.sendto(reply, self.client_address)

                    self._discovery = socketserver.UDPServer(("0.0.0.0", self.port), DiscoveryHandler)
                    threading.Thread(target=self._discovery.serve_forever, daemon=True).start()
                except OSError:
                    self._discovery = None
            return True, self.url
        except Exception as e:
            if self._server is not None:
                try:
                    self._server.server_close()
                except Exception:
                    pass
                self._server = None
            if self._firewall_added:
                remove_firewall_rule()
                self._firewall_added = False
            return False, str(e)

    def _handle_heartbeat(self, visible: bool) -> None:
        """Accept browser heartbeats without letting a hidden tab override an active APK."""
        now = time.time()
        with self._lock:
            # Once the APK takes over, a background QR tab must neither trigger
            # a false alarm nor conceal a stopped or removed companion.
            if self._state["native_last_seen"]:
                return
            self._state["paired"] = True
            self._state["last_seen"] = now
            if visible:
                self._state["connected"] = True
            else:
                if not self._state["breached"]:
                    self._state["breach_count"] += 1
                self._state["connected"] = False
                self._state["breached"] = True
                self._state["breach_reason"] = "Phone switched away from StudyLock"

    def _handle_native_heartbeat(self, visible: bool) -> None:
        """The APK reports its own foreground/standby state independently of the QR tab."""
        now = time.time()
        with self._lock:
            self._state["paired"] = True
            self._state["last_seen"] = now
            self._state["native_last_seen"] = now
            self._state["native_connected"] = bool(visible)
            if visible:
                self._state["connected"] = True
            else:
                if not self._state["breached"]:
                    self._state["breach_count"] += 1
                self._state["connected"] = False
                self._state["breached"] = True
                self._state["breach_reason"] = "Phone left the StudyLock Android companion"

    def _handle_breach(self, reason: str, *, browser: bool = False) -> None:
        with self._lock:
            if browser and self._state["native_last_seen"]:
                return
            if not self._state["paired"]:
                return
            if not self._state["breached"]:
                self._state["breach_count"] += 1
            self._state["connected"] = False
            self._state["breached"] = True
            self._state["breach_reason"] = reason

    def _handle_park(self, text: str) -> None:
        with self._lock:
            items = list(self._state.get("parking_lot") or [])
            items.append(text)
            self._state["parking_lot"] = items
        if self._on_park:
            try:
                self._on_park(text)
            except Exception:
                pass

    def snapshot_payload(self) -> dict:
        with self._lock:
            out = dict(self._state)
        out["ok"] = True
        out["now_unix"] = time.time()
        return out

    def update_session(
        self,
        *,
        start_unix: float | None = None,
        end_unix: float | None = None,
        mode: str | None = None,
        paused: bool | None = None,
        clear_breach: bool = False,
        parking_lot: list[str] | None = None,
    ) -> None:
        with self._lock:
            if start_unix is not None:
                self._state["start_unix"] = float(start_unix)
            if end_unix is not None:
                self._state["end_unix"] = float(end_unix)
            if mode is not None:
                self._state["mode"] = mode
            if paused is not None:
                self._state["paused"] = bool(paused)
            if clear_breach:
                self._state["breached"] = False
                self._state["breach_reason"] = ""
            if parking_lot is not None:
                self._state["parking_lot"] = list(parking_lot)

    def check_status(self, timeout_sec: float = 8.0) -> dict:
        """Evaluate connection & detect silent disconnects (airplane mode / killed tab)."""
        now = time.time()
        with self._lock:
            if self._state["paired"] and not self._state["ended"]:
                age = now - float(self._state["last_seen"] or 0.0)
                if age > timeout_sec:
                    if not self._state["breached"]:
                        self._state["breach_count"] += 1
                    self._state["connected"] = False
                    self._state["breached"] = True
                    self._state["breach_reason"] = (
                        "Android monitoring lost. Reopen StudyLock and check Wi-Fi"
                        if self._state["native_last_seen"] else "Phone disconnected or Wi-Fi turned off"
                    )
            return {
                "native_active": bool(self._state["native_last_seen"] and self._state["native_connected"] and self._state["connected"]),
                "paired": bool(self._state["paired"]),
                "connected": bool(self._state["connected"]),
                "breached": bool(self._state["breached"]),
                "breach_count": int(self._state["breach_count"]),
                "breach_reason": str(self._state["breach_reason"]),
                "url": self.url,
            }

    def mark_ended(self, *, held: bool = True, parking_lot: list[str] | None = None) -> None:
        with self._lock:
            self._state["ended"] = True
            self._state["held"] = bool(held)
            self._state["paused"] = False
            if parking_lot is not None:
                self._state["parking_lot"] = list(parking_lot)

    def stop(self) -> None:
        self.mark_ended(held=True)
        if self._discovery is not None:
            self._discovery.shutdown()
            self._discovery.server_close()
            self._discovery = None
        # Brief grace window so the phone receives the "unlocked" state on its next poll
        if self._server:
            srv = self._server
            self._server = None

            def _delayed_close() -> None:
                time.sleep(2.2)
                try:
                    srv.shutdown()
                    srv.server_close()
                except Exception:
                    pass
                if self._firewall_added:
                    remove_firewall_rule()

            threading.Thread(target=_delayed_close, daemon=True).start()
        elif self._firewall_added:
            remove_firewall_rule()


class AdbPhoneBlocker:
    """
    Optional Android hard-blocker over USB or Wireless ADB:
    - Enables Do Not Disturb during the session (restores on unlock)
    - Force-stops Instagram/YouTube/TikTok/Reddit/X/custom packages if opened
    - Immediately re-opens the black StudyLock phone timer screen
    """

    def __init__(
        self,
        *,
        blocked_packages: list[str] | None = None,
        wireless_addr: str = "",
        companion_url: str = "",
        on_block: Callable[[str], None] | None = None,
    ) -> None:
        self.blocked_packages = {
            p.strip().lower() for p in (blocked_packages or DEFAULT_ANDROID_SOCIAL_PACKAGES) if p.strip()
        }
        self.wireless_addr = wireless_addr.strip()
        self.companion_url = companion_url.strip()
        self._on_block = on_block
        self._stop_evt = threading.Event()
        self._thread: threading.Thread | None = None
        self.serial: str = ""
        self.active: bool = False
        self.status_msg: str = "ADB not connected"
        self.blocks_count: int = 0
        self._previous_zen_mode: int | None = None

    def _adb(self, args: list[str], timeout: float = 5.0) -> tuple[int, str]:
        base = ["adb"]
        if self.serial:
            base += ["-s", self.serial]
        return _run_hidden(base + args, timeout=timeout)

    def start(self) -> tuple[bool, str]:
        code, _ = _run_hidden(["adb", "version"], timeout=4.0)
        if code != 0:
            self.status_msg = "ADB not installed on PATH (QR lock still active)"
            return False, self.status_msg

        if self.wireless_addr:
            _run_hidden(["adb", "connect", self.wireless_addr], timeout=6.0)

        code, out = _run_hidden(["adb", "devices"], timeout=5.0)
        if code == 0:
            for line in out.splitlines()[1:]:
                parts = line.strip().split()
                if len(parts) >= 2 and parts[1] == "device":
                    self.serial = parts[0]
                    break

        if not self.serial:
            self.status_msg = "No Android ADB device found (connect USB or Wireless ADB)"
            return False, self.status_msg

        # Preserve the user's existing Android Do Not Disturb mode before changing it.
        dnd_code, dnd_output = self._adb(["shell", "settings", "get", "global", "zen_mode"])
        try:
            previous_mode = int(dnd_output.strip())
            if dnd_code == 0 and previous_mode in (0, 1, 2, 3):
                self._previous_zen_mode = previous_mode
                self._adb(["shell", "cmd", "notification", "set_dnd", "priority"])
        except (TypeError, ValueError):
            self._previous_zen_mode = None

        if self.companion_url:
            self._adb(
                [
                    "shell",
                    "am",
                    "start",
                    "-a",
                    "android.intent.action.VIEW",
                    "-d",
                    self.companion_url,
                ]
            )

        self.active = True
        dnd_note = "" if self._previous_zen_mode is not None else " · existing DND mode left unchanged"
        self.status_msg = f"ADB Hard-Block active ({self.serial}){dnd_note}"
        self._stop_evt.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return True, self.status_msg

    def _foreground_package(self) -> str:
        code, out = self._adb(["shell", "dumpsys", "activity", "activities"], timeout=4.0)
        if code != 0 or not out:
            return ""
        for line in out.splitlines():
            if "topResumedActivity" in line or "mResumedActivity" in line:
                m = _PKG_RE.search(line)
                if m:
                    return m.group(1).lower()
        return ""

    def _loop(self) -> None:
        while not self._stop_evt.wait(2.5):
            pkg = self._foreground_package()
            if pkg and pkg in self.blocked_packages:
                self._adb(["shell", "am", "force-stop", pkg])
                self.blocks_count += 1
                if self.companion_url:
                    self._adb(
                        [
                            "shell",
                            "am",
                            "start",
                            "-a",
                            "android.intent.action.VIEW",
                            "-d",
                            self.companion_url,
                        ]
                    )
                if self._on_block:
                    try:
                        self._on_block(pkg)
                    except Exception:
                        pass

    def stop(self) -> None:
        self._stop_evt.set()
        if self.active and self.serial and self._previous_zen_mode is not None:
            dnd_mode = {0: "off", 1: "priority", 2: "none", 3: "alarms"}[self._previous_zen_mode]
            self._adb(["shell", "cmd", "notification", "set_dnd", dnd_mode])
        self._previous_zen_mode = None
        self.active = False
