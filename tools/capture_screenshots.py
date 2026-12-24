from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "assets" / "screenshots"


def main() -> int:
    if sys.platform != "win32" and not os.environ.get("DISPLAY"):
        raise SystemExit(
            "Screenshot capture needs a desktop display. "
            "Run: py tools\\capture_screenshots.py"
        )

    # Put all StudyLock preferences, plans, and session statistics in a
    # disposable directory before importing any module that reads LOCALAPPDATA.
    sys.path.insert(0, str(ROOT))
    os.environ["STUDYLOCK_DEMO_MODE"] = "1"

    with tempfile.TemporaryDirectory(prefix="studylock-screenshot-demo-") as demo_home:
        os.environ["LOCALAPPDATA"] = demo_home
        os.environ["APPDATA"] = demo_home
        from studylock.wrapped import seed_demo
        seed_demo()

        try:
            from PIL import ImageGrab
            from studylock.pro_ui import StudyLockDesktopApp
        except Exception as exc:
            raise SystemExit(f"Could not load the StudyLock desktop UI: {exc}") from exc

        app = None
        try:
            app = StudyLockDesktopApp()
            window = app.root
            window.title("StudyLock · Screenshot Demo")
            try:
                window.state("zoomed") if sys.platform == "win32" else window.geometry("1340x860+0+0")
            except Exception:
                window.geometry("1440x900")
            window.update_idletasks()
            window.update()
            # Let Tk process its initial layout and the dashboard maximise callbacks.
            time.sleep(1.0)
            window.update()

            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            pages = (
                ("Home", "home-dashboard.png"),
                ("Focus", "focus-session.png"),
                ("Phone companion", "phone-companion.png"),
                ("Protection", "protection.png"),
                ("Statistics", "statistics.png"),
            )

            for page_name, filename in pages:
                app.show_page(page_name)
                window.update_idletasks()
                window.update()
                time.sleep(0.7)
                window.update()

                x = window.winfo_rootx()
                y = window.winfo_rooty()
                width = window.winfo_width()
                height = window.winfo_height()
                if width < 500 or height < 350:
                    raise RuntimeError(
                        f"StudyLock window is too small to capture ({width}x{height}). "
                        "Maximise the window and try again."
                    )

                destination = OUTPUT_DIR / filename
                image = ImageGrab.grab(bbox=(x, y, x + width, y + height), xdisplay=os.environ.get("DISPLAY") if sys.platform != "win32" else None)
                image.convert("RGB").save(destination, format="PNG", optimize=True)
                print(f"Saved {destination.relative_to(ROOT)}")

        except Exception as exc:
            raise SystemExit(f"Screenshot capture failed: {exc}") from exc
        finally:
            if app is not None:
                try:
                    app._stop_tray_icon()
                except Exception:
                    pass
                try:
                    app.root.destroy()
                except Exception:
                    pass

    print("\nDone. Review the images before committing them to the repository.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
