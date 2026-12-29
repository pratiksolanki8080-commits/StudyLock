"""Run on an isolated Windows runner. No session engine, hooks or firewall rules."""
from http.client import HTTPConnection
import os
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk
from unittest.mock import patch


def children(parent):
    for child in parent.winfo_children():
        yield child
        yield from children(child)


def check_links(server, stale):
    for token, expected in [(stale, 403), (server.token, 200)]:
        for route in ["/", "/api/state"]:
            client = HTTPConnection("127.0.0.1", server.port, timeout=3)
            try:
                client.request("GET", route + "?t=" + token)
                reply = client.getresponse()
                assert reply.status == expected
                body = reply.read()
                if expected == 403:
                    assert server.token.encode() not in body
                    if route == "/":
                        assert b"Emergency Restore" in body
            finally:
                client.close()


def check_window(server, address):
    from studylock.overlay import StudyOverlay
    with patch.object(StudyOverlay, "_block_keys"):
        ui = StudyOverlay(time.time() + 600, None, [], [], lambda _: None,
                          phone_lock=server, require_phone_lock=True)
    root = ui.root
    errors = []
    root.report_callback_exception = lambda kind, error, tb: errors.append(error)
    try:
        root.update()
        root.withdraw()
        root.update()
        ui._restore_focus_window()
        root.update()
        assert root.winfo_viewable() and root.winfo_width() >= 900 and root.winfo_height() >= 600
        ui._open_phone_qr_card()
        root.update()
        frame = ui._phone_qr_frame
        refresh = next(c for c in children(frame) if isinstance(c, tk.Button) and c["text"] == "Refresh QR")
        token = server.token
        address.return_value = "192.0.2.100"  # display only
        refresh.invoke()
        root.update()
        assert not frame.winfo_exists()
        assert server.url == f"http://192.0.2.100:{server.port}/?t={token}"
        frame = ui._phone_qr_frame
        assert frame.winfo_y() >= 0 and frame.winfo_y() + frame.winfo_height() <= root.winfo_height()
        canvas = next(c for c in children(frame) if isinstance(c, tk.Canvas))
        assert canvas.winfo_viewable() and len(canvas.find_all()) > 100
        buttons = [c for c in children(frame) if isinstance(c, tk.Button)]
        assert len(buttons) == 4
        for button in buttons:
            assert button.winfo_viewable() and button.winfo_width() >= button.winfo_reqwidth(), button["text"]
        assert not errors, errors
    finally:
        root.destroy()


def main(gui=True):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    with tempfile.TemporaryDirectory() as temp:
        os.environ.update(LOCALAPPDATA=temp, APPDATA=temp, STUDYLOCK_DEMO_MODE="1")
        from studylock import phone_lock as phone
        http_server = phone._ReusableHTTPServer
        with patch.object(phone, "get_lan_ip", return_value="127.0.0.1") as address, \
             patch.object(phone, "add_firewall_rule", return_value=False), \
             patch.object(phone, "_ReusableHTTPServer",
                          lambda addr, handler: http_server(("127.0.0.1", addr[1]), handler)):
            port = 0
            stale = None
            for _ in range(2):
                server = phone.PhoneLockServer(block_name="Test", mode="countdown", port=port,
                                               start_unix=time.time(), end_unix=time.time()+600)
                assert server.start()[0]
                try:
                    port = server._server.server_port
                    if stale is not None:
                        check_links(server, stale)
                        if gui:
                            check_window(server, address)
                    stale = server.token
                finally:
                    # Drop the listener without sending a session-ended event.
                    if server._discovery is not None:
                        server._discovery.shutdown()
                        server._discovery.server_close()
                    server._server.shutdown()
                    server._server.server_close()


if __name__ == "__main__":
    main()
