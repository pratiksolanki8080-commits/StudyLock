"""StudyLock entry — assembles patched body from part files shipped beside this script."""
from __future__ import annotations
from pathlib import Path

def _run():
    root = Path(__file__).resolve().parent
    code = "".join((root / f"studylock_part_{i}.py").read_text(encoding="utf-8") for i in range(4))
    ns = {"__name__": "__main__", "__file__": str(Path(__file__).resolve())}
    exec(compile(code, str(Path(__file__).resolve()), "exec"), ns)

if __name__ == "__main__":
    _run()
