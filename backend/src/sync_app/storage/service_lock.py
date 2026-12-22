from contextlib import contextmanager
from pathlib import Path
import os


@contextmanager
def exclusive_service(database_path: Path):
    """Keep one backend process responsible for a local metadata database."""
    database_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = database_path.with_suffix(database_path.suffix + ".lock")
    with lock_path.open("a+b") as handle:
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError("Another Sync App backend is using this database") from error
        yield
