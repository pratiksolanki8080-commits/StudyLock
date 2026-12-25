"""Write complete recovery records before applying any corresponding restrictions."""
import os
from pathlib import Path
import tempfile


def write_record(path: Path, data: bytes, *, replace: bool = False) -> None:
    """Flush the temporary file before publishing it in the same directory.

    Only the live timer may replace a previous record. A concurrent backup wins
    even if it appears between the caller's existence check and this write.
    """
    stream = tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + ".",
                                         suffix=".tmp", delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            temp.replace(path)
        elif os.name == "nt":
            temp.rename(path)  # Windows refuses to rename over an existing file.
        else:
            os.link(temp, path)  # POSIX rename would overwrite a competing backup.
    finally:
        temp.unlink(missing_ok=True)
