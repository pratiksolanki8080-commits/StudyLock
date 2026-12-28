"""StudyLock bootstrap — expands the embedded application body."""
from __future__ import annotations
import base64, zlib
from pathlib import Path

# Full patched studylock.py (main + Windows hard-session guard wiring), zlib+base64.
_PAYLOAD = open(__file__, 'r', encoding='utf-8').read()  # placeholder replaced below
