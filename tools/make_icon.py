from __future__ import annotations

import base64
import io
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
SOURCE = ASSETS / "studylock-logo.webp.b64"


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    raw = base64.b64decode(SOURCE.read_text(encoding="ascii"))
    with Image.open(io.BytesIO(raw)) as image:
        logo = image.convert("RGBA")
        logo.thumbnail((512, 512), Image.Resampling.LANCZOS)
        logo.save(ASSETS / "studylock-logo.webp", format="WEBP", quality=94, method=6)
        icon = logo.resize((256, 256), Image.Resampling.LANCZOS)
        icon.save(
            ASSETS / "StudyLock.ico",
            format="ICO",
            sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
        )
        icon.save(ASSETS / "StudyLock.png", format="PNG")


if __name__ == "__main__":
    main()
