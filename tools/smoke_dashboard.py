"""Run on an isolated Windows runner or a Linux display. Never start the session engine."""
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    with tempfile.TemporaryDirectory() as temp:
        os.environ.update(LOCALAPPDATA=temp, APPDATA=temp, STUDYLOCK_DEMO_MODE="1")
        from studylock.wrapped import seed_demo
        from studylock.pro_ui import StudyLockDesktopApp
        seed_demo()
        app = StudyLockDesktopApp()
        errors = []
        app.root.report_callback_exception = lambda kind, error, tb: errors.append(error)
        try:
            for page in app._pages:
                app.show_page(page)
                app.root.update()
            app._refresh_wrapped("Last week")
            assert app.demo_mode and app.session is None
            assert app.card_png.size == (1080, 1080)
            assert not errors, errors
            # Exercise only configuration assembly. Never import the session runner.
            app._vars["network_off"].set(True)
            app.demo_mode = False
            with patch("studylock.pro_ui.messagebox.askokcancel", return_value=True):
                app.quick_site.set("YouTube")
                app.quick_browser.set("Brave")
                original = app._boxes["custom_blocked_domains"].get("1.0", "end-1c")
                app._quick_add()
                app._undo_rules()
                assert app._boxes["custom_blocked_domains"].get("1.0", "end-1c") == original
                app._quick_add()
            with patch("studylock.pro_ui.simpledialog.askstring", side_effect=["demo-only"]*2):
                app._manage_password()
            from studylock.pro_ui import _read_preferences
            saved = _read_preferences()
            assert "brave.exe" in saved["allowed_apps"] and "youtube.com" in saved["allowed_sites"]
            assert "demo-only" not in str(saved) and saved["exit_record"]
            with patch.object(app, "_save_preferences"), patch.object(app.root, "destroy"), \
                    patch("studylock.pro_ui.messagebox.askokcancel", return_value=True), \
                    patch("studylock.pro_ui.messagebox.showerror", side_effect=AssertionError):
                app._start_session()
            assert app.session["pw_hash"] == saved["exit_record"]
            for name in ("use_family_dns", "use_proxy", "blocked_domains",
                         "custom_blocked_domains", "extra_hosts_lines"):
                assert not app.session[name], name
        finally:
            app.root.destroy()


if __name__ == "__main__":
    main()
