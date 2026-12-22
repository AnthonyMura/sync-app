from pathlib import Path
import os
import stat

from blake3 import blake3

from sync_app.storage import unsupported_entry


class FileChangedError(OSError):
    pass


def fingerprint(info: os.stat_result) -> tuple[int, int, int, int, int]:
    # Windows path and descriptor stat can disagree about the legacy st_ctime.
    # Python 3.13 exposes creation time explicitly on both.
    identity_time = info.st_birthtime_ns if os.name == "nt" else info.st_ctime_ns
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, identity_time


def hash_file(path: Path, observed: os.stat_result, *, chunk_size: int = 1024 * 1024) -> str:
    """Hash a regular local file, rejecting detected changes since observation."""
    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive")
    current = path.lstat()
    if unsupported_entry(current) or not stat.S_ISREG(current.st_mode):
        raise FileChangedError("File was replaced with an unsupported entry")
    expected = fingerprint(observed)
    if fingerprint(current) != expected:
        raise FileChangedError("File changed before hashing")

    digest = blake3()
    with path.open("rb") as stream:
        if fingerprint(os.fstat(stream.fileno())) != expected:
            raise FileChangedError("File changed before opening")
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
        if fingerprint(os.fstat(stream.fileno())) != expected:
            raise FileChangedError("File changed during hashing")

    current = path.lstat()
    if unsupported_entry(current) or fingerprint(current) != expected:
        raise FileChangedError("File changed after hashing")
    return digest.hexdigest()
